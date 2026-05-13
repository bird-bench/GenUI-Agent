"""
GRPO Coder Batch: Reward function with GT code comparison evaluation.

Based on V5 batch reward function with same 4 dimensions and weights.
Only difference: imports EVALUATION_PROMPT from prompt.py (which has
2 targeted additions from meta_reward_incorrect.txt corrections).

Dimensions (same as V5):
- functional_equivalence (0.35)
- feature_completeness (0.35)
- implementation_correctness (0.15)
- task_alignment (0.15)

CRITICAL DESIGN PRINCIPLE: Index Alignment
===========================================
This module processes batches of instances through multiple stages:
1. Extract codes (all indices) - both predicted and GT
2. Check completeness (all indices) -> filter to complete_indices
3. Execute codes (complete_indices only) -> filter to valid_indices
4. Load GT ARIA snapshots (valid_indices only)
5. LLM as judge (valid_indices with GT only)

At each stage, we maintain explicit index tracking to ensure:
- results[i] always corresponds to solution_strs[i]
- No matter which stage an instance fails, it gets the correct result at the correct position
"""

import re
import time
import json
import sys
import os
import hashlib
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, Tuple, Optional, List

# Add current directory to Python path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from call_api import call_api_model
from prompt import EVALUATION_PROMPT

# Import batch execution utilities
from code_exec.code_checker_batch import CodeCheckerBatch
from code_exec.tsx_executor_batch import TSXExecutorBatch
from code_exec.code_checker import CodeChecker

# Get output directory from environment variable
REWARD_OUTPUT_DIR = os.environ.get('REWARD_OUTPUT_DIR', '/tmp/reward_fn_rl_coder_batch_execution')
SNAPSHOT_DIR = os.path.join(REWARD_OUTPUT_DIR, 'snapshot')
os.makedirs(SNAPSHOT_DIR, exist_ok=True)
RENDER_WS_URL = os.environ.get("UX_RENDER_WS_URL", os.environ.get("UX_TRAIN_WS_URL", "ws://localhost:8765"))
RENDER_APP_URL = os.environ.get("UX_RENDER_APP_URL", os.environ.get("UX_TRAIN_APP_URL", "http://localhost:5173"))
REWARD_EVAL_MODEL = os.environ.get("UX_REWARD_MODEL", os.environ.get("REWARD_EVAL_MODEL", "claude-4-5-haiku"))

# Initialize global executors (reused across batches)
EXECUTOR_BATCH = TSXExecutorBatch(
    ws_url=RENDER_WS_URL,
    app_url=RENDER_APP_URL,
    timeout=15,
    max_parallel=16,
    output_dir=SNAPSHOT_DIR
)

CODE_CHECKER_BATCH = CodeCheckerBatch()


def _safe_get_extra(extra_info: Any, key: str, default=""):
    """Safely get a field from extra_info."""
    if not isinstance(extra_info, dict):
        return default
    value = extra_info.get(key, default)
    if value is None:
        return default
    if isinstance(value, str):
        return value
    return str(value)


def _set_judge_error(result: dict, code: str, msg: str):
    """Set judge_error only if it has not been set yet."""
    if not result.get("judge_error"):
        result["judge_error"] = code
        result["judge_error_msg"] = msg


# =========================================
# Helper functions
# =========================================
def extract_typescript_code(solution_str: str) -> str:
    """Extract TypeScript code from a model response."""
    patterns = [
        r"```tsx\n(.*?)\n```",
        r"```typescript\n(.*?)\n```",
        r"```ts\n(.*?)\n```",
        r"```javascript\n(.*?)\n```",
        r"```js\n(.*?)\n```",
        r"```\n(.*?)\n```",
    ]
    for pattern in patterns:
        match = re.search(pattern, solution_str, re.DOTALL)
        if match:
            return match.group(1).strip()

    export_match = re.search(r'(export function Component.*)', solution_str, re.DOTALL)
    if export_match:
        return export_match.group(1).strip()

    return ""


def extract_json_object(text: str) -> Optional[str]:
    """Extract JSON object from text."""
    if not isinstance(text, str):
        return None
    s = text.strip()
    if s.startswith("{") and s.endswith("}"):
        return s
    m = re.search(r'\{.*?\}', s, re.DOTALL)
    if m:
        return m.group(0).strip()
    return None


def call_llm_gt_evaluator(
    user_task: str,
    ground_truth_code: str,
    predicted_code: str,
    gt_aria_snapshot: str = "",
    pred_aria_snapshot: str = "",
    max_retries: int = 6,
) -> Tuple[Dict[str, int], str, str]:
    """
    Call LLM to evaluate predicted code against ground truth.

    Returns:
        Tuple of (dimension_scores, reasoning, raw_response)
        - dimension_scores: Dict mapping dimension names to integer scores (0-5)
        - reasoning: String explanation
        - raw_response: Raw LLM response
    """
    if not gt_aria_snapshot or not gt_aria_snapshot.strip():
        gt_aria_snapshot = "(Empty - component rendered but produced no accessibility tree)"
    if not pred_aria_snapshot or not pred_aria_snapshot.strip():
        pred_aria_snapshot = "(Empty - component rendered but produced no accessibility tree)"

    prompt = EVALUATION_PROMPT.format(
        user_task=user_task,
        ground_truth_code=ground_truth_code,
        gt_aria_snapshot=gt_aria_snapshot,
        predicted_code=predicted_code,
        pred_aria_snapshot=pred_aria_snapshot
    )
    messages = [{"role": "user", "content": prompt}]
    last_raw = ""

    for attempt in range(max_retries):
        try:
            response, _ = call_api_model(
                messages=messages,
                model_name=REWARD_EVAL_MODEL,
                temperature=0,
                max_tokens=2000,
            )
            last_raw = response

            json_str = extract_json_object(response)
            if not json_str:
                raise ValueError("No JSON object found in evaluator response")

            obj = json.loads(json_str)
            if not isinstance(obj, dict):
                raise ValueError("Evaluator JSON is not an object")

            reasoning = obj.get("reasoning", "")

            # Extract dimension scores (integers 0-5)
            dimension_scores = {
                "functional_equivalence": obj.get("functional_equivalence", 0),
                "feature_completeness": obj.get("feature_completeness", 0),
                "implementation_correctness": obj.get("implementation_correctness", 0),
                "task_alignment": obj.get("task_alignment", 0),
            }

            # Validate types and ranges
            if not isinstance(reasoning, str):
                raise ValueError("Reasoning is not a string")

            for key, val in dimension_scores.items():
                if not isinstance(val, int):
                    # Try to convert to int if it's a float
                    if isinstance(val, float):
                        dimension_scores[key] = int(round(val))
                    else:
                        raise ValueError(f"Dimension score {key} is not an integer")

                # Clamp to [0, 5]
                dimension_scores[key] = max(0, min(5, dimension_scores[key]))

            return dimension_scores, reasoning, response

        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(min(2 ** attempt, 15))

    # All retries failed
    return {
        "functional_equivalence": 0,
        "feature_completeness": 0,
        "implementation_correctness": 0,
        "task_alignment": 0,
    }, "", last_raw


def compute_weighted_score(
    dimension_scores: Dict[str, int],
    weights: Optional[Dict[str, float]] = None
) -> float:
    """
    Compute weighted final score from dimension scores.

    Args:
        dimension_scores: Dict mapping dimension names to integer scores (0-5)
        weights: Optional dict of weights for each dimension (must sum to 1.0)
                 If None, uses default weights.

    Returns:
        Float score in range [0.0, 1.0]
    """
    if weights is None:
        # Default weights - same as V5
        weights = {
            "functional_equivalence": 0.35,      # Most important
            "feature_completeness": 0.35,        # Most important
            "implementation_correctness": 0.15,  # Important
            "task_alignment": 0.15,              # Important
        }

    # Normalize each dimension score to [0, 1] and compute weighted sum
    score = 0.0
    for dim, weight in weights.items():
        dim_score = dimension_scores.get(dim, 0)
        normalized = dim_score / 5.0  # Convert 0-5 to 0.0-1.0
        score += weight * normalized

    return max(0.0, min(1.0, score))


def call_llm_gt_evaluator_worker(
    global_idx: int,
    user_task: str,
    gt_code: str,
    pred_code: str,
    gt_aria: str,
    pred_aria: str,
) -> Tuple[int, Dict[str, int], str, str]:
    """
    Worker function for parallel LLM GT evaluation.

    Args:
        global_idx: Global index of the instance
        user_task: User task description
        gt_code: Ground truth code
        pred_code: Predicted code
        gt_aria: GT ARIA snapshot
        pred_aria: Predicted ARIA snapshot

    Returns:
        Tuple of (global_idx, dimension_scores, reasoning, raw_response)
    """
    try:
        dimension_scores, reasoning, raw_response = call_llm_gt_evaluator(
            user_task=user_task,
            ground_truth_code=gt_code,
            predicted_code=pred_code,
            gt_aria_snapshot=gt_aria,
            pred_aria_snapshot=pred_aria
        )
        return global_idx, dimension_scores, reasoning, raw_response
    except Exception as e:
        # Return error result
        return global_idx, {
            "functional_equivalence": 0,
            "feature_completeness": 0,
            "implementation_correctness": 0,
            "task_alignment": 0,
        }, "", f"Error: {str(e)}"


def call_llm_gt_evaluator_batch(
    indices: List[int],
    user_tasks: List[str],
    gt_codes: List[str],
    pred_codes: List[str],
    gt_arias: List[str],
    pred_arias: List[str],
    num_threads: int = 8
) -> Dict[int, Tuple[Dict[str, int], str, str]]:
    """
    Call LLM GT evaluator in parallel for multiple instances.

    Args:
        indices: List of global indices
        user_tasks: List of user tasks (corresponding to indices)
        gt_codes: List of GT codes (corresponding to indices)
        pred_codes: List of predicted codes (corresponding to indices)
        gt_arias: List of GT ARIA snapshots (corresponding to indices)
        pred_arias: List of predicted ARIA snapshots (corresponding to indices)
        num_threads: Number of parallel threads

    Returns:
        Dict mapping global_idx to (dimension_scores, reasoning, raw_response)
    """
    results = {}

    # Create tasks
    tasks = []
    for i, global_idx in enumerate(indices):
        tasks.append((global_idx, user_tasks[i], gt_codes[i], pred_codes[i], gt_arias[i], pred_arias[i]))

    # Execute in parallel
    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        futures = {
            executor.submit(
                call_llm_gt_evaluator_worker,
                global_idx,
                user_task,
                gt_code,
                pred_code,
                gt_aria,
                pred_aria
            ): global_idx
            for global_idx, user_task, gt_code, pred_code, gt_aria, pred_aria in tasks
        }

        for future in as_completed(futures):
            global_idx = futures[future]
            try:
                result_idx, dimension_scores, reasoning, raw_response = future.result()
                results[result_idx] = (dimension_scores, reasoning, raw_response)
            except Exception as e:
                # Create empty result on exception
                print(f"Exception in parallel LLM call for index {global_idx}: {e}")
                results[global_idx] = ({
                    "functional_equivalence": 0,
                    "feature_completeness": 0,
                    "implementation_correctness": 0,
                    "task_alignment": 0,
                }, "", f"Error: {str(e)}")

    return results


# =========================================
# Batch reward function
# =========================================
try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False


def _to_python(x):
    if HAS_NUMPY and isinstance(x, np.generic):
        return x.item()
    if isinstance(x, dict):
        return {str(k): _to_python(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_to_python(v) for v in x]
    return x


def create_empty_result() -> dict:
    """Create an empty result dict with all fields initialized."""
    return {
        "score": 0.0,
        "judge_score": 0.0,

        # Dimension scores (integers 0-5)
        "functional_equivalence": 0,
        "feature_completeness": 0,
        "implementation_correctness": 0,
        "task_alignment": 0,
        "reasoning": "",

        # Execution metadata
        "execution_attempted": False,
        "execution_status": "",
        "execution_error_type": "",
        "execution_error_message": "",
        "pred_aria_snapshot": "",
        "gt_aria_snapshot": "",
        "gt_execution_status": "",

        # Code quality metadata
        "code_completeness_check": "",
        "truncation_type": "",

        "judge_error": "",
        "judge_error_msg": "",
        "raw_response": "",
    }


def compute_score_batch(
    data_sources: List[str],
    solution_strs: List[str],
    ground_truths: List[Any],
    extra_infos: List[dict],
    **kwargs
) -> List[dict]:
    """
    GRPO Coder Batch: Compute rewards for a batch of instances with GT comparison evaluation.

    CRITICAL: This function maintains strict index alignment across all processing stages.

    Args:
        data_sources: List of data source identifiers (length=N)
        solution_strs: List of generated solutions (length=N)
        ground_truths: List of ground truth codes (length=N)
        extra_infos: List of extra info dicts containing 'task' (length=N)
        **kwargs: Additional keyword arguments

    Returns:
        List of result dicts (length=N), one per input instance, in same order
    """
    batch_size = len(solution_strs)

    # Sanity check: all inputs must have same length
    assert len(data_sources) == batch_size, \
        f"ALIGNMENT ERROR: data_sources length {len(data_sources)} != batch_size {batch_size}"
    assert len(ground_truths) == batch_size, \
        f"ALIGNMENT ERROR: ground_truths length {len(ground_truths)} != batch_size {batch_size}"
    assert len(extra_infos) == batch_size, \
        f"ALIGNMENT ERROR: extra_infos length {len(extra_infos)} != batch_size {batch_size}"

    # Initialize results for all instances (maintains alignment)
    results = [create_empty_result() for _ in range(batch_size)]
    missing_pred_code_count = 0
    missing_gt_code_count = 0
    missing_task_count = 0
    missing_gt_aria_count = 0

    print(f"[GRPO Coder Batch Reward] Processing batch of {batch_size} instances")

    # ==========================================
    # STEP 1: Extract codes for all instances (both predicted and GT)
    # ==========================================
    pred_codes = []
    gt_codes = []

    for i in range(batch_size):
        # Extract predicted code
        pred_code = extract_typescript_code(solution_strs[i])
        pred_codes.append(pred_code)

        if not pred_code:
            _set_judge_error(results[i], "no_typescript_code_extracted", "Unable to extract TypeScript code from prediction")
            results[i]["code_completeness_check"] = "empty"
            missing_pred_code_count += 1

        # Extract GT code
        if not ground_truths[i] or not isinstance(ground_truths[i], str):
            _set_judge_error(results[i], "no_ground_truth_code", "ground_truth is missing or not a string")
            gt_codes.append("")
            missing_gt_code_count += 1
            continue

        gt_code = extract_typescript_code(ground_truths[i])
        gt_codes.append(gt_code)

        if not gt_code:
            _set_judge_error(results[i], "no_gt_code_extracted", "Failed to extract TypeScript code from ground_truth")
            missing_gt_code_count += 1

        # Extract user task
        user_task = _safe_get_extra(extra_infos[i], 'task', '').strip()
        if not user_task:
            _set_judge_error(results[i], "no_user_task", "extra_info['task'] is missing")
            missing_task_count += 1

    # Count how many have both codes
    has_both_codes_indices = [i for i in range(batch_size) if pred_codes[i] and gt_codes[i] and _safe_get_extra(extra_infos[i], 'task', '').strip()]
    print(f"[GRPO Coder Batch Reward] Step 1: {len(has_both_codes_indices)}/{batch_size} instances have both predicted and GT code")

    if not has_both_codes_indices:
        print(f"[GRPO Coder Batch Reward] No instances with both codes, returning all zeros")
        return [_to_python(r) for r in results]

    # ==========================================
    # STEP 2: Batch completeness check (predicted codes only)
    # ==========================================
    codes_to_check = [pred_codes[i] for i in has_both_codes_indices]
    completeness_checks = CODE_CHECKER_BATCH.check_completeness_batch(codes_to_check)

    # CRITICAL: Map results back to original indices
    complete_indices = []
    for local_idx, global_idx in enumerate(has_both_codes_indices):
        check = completeness_checks[local_idx]
        results[global_idx]["code_completeness_check"] = "complete" if check['is_complete'] else check['issue_type']

        if check['is_complete']:
            complete_indices.append(global_idx)
        else:
            # Code is incomplete -> score = 0
            results[global_idx]["score"] = 0.0
            results[global_idx]["execution_status"] = "skipped"
            _set_judge_error(results[global_idx], "code_incomplete", check['issue_details'])

            if check['issue_type'] == 'truncated':
                results[global_idx]["truncation_type"] = CodeChecker.detect_truncation_type(pred_codes[global_idx])

    # Get statistics
    check_stats = CODE_CHECKER_BATCH.get_statistics(completeness_checks)
    print(f"[GRPO Coder Batch Reward] Step 2: {check_stats['complete']}/{len(has_both_codes_indices)} predicted codes are complete ({check_stats['complete_rate']:.1%})")
    if check_stats['issue_types']:
        print(f"[GRPO Coder Batch Reward]   Issue types: {check_stats['issue_types']}")

    if not complete_indices:
        print(f"[GRPO Coder Batch Reward] No complete predicted code, returning results")
        return [_to_python(r) for r in results]

    # ==========================================
    # STEP 3: Batch execute predicted codes
    # ==========================================
    pred_codes_to_execute = [pred_codes[i] for i in complete_indices]
    component_ids = [f"grpo_batch_{hashlib.md5(pred_codes[i].encode()).hexdigest()[:8]}" for i in complete_indices]

    # Create metadata for meaningful screenshot naming
    metadata_list = [
        {
            'domain': 'rl_training',
            'user_id': 'grpo_batch',
            'sequence_id': f'idx{global_idx}',
            'action_id': component_ids[local_idx]
        }
        for local_idx, global_idx in enumerate(complete_indices)
    ]

    print(f"[GRPO Coder Batch Reward] Step 3: Executing {len(pred_codes_to_execute)} predicted codes...")
    pred_exec_results = EXECUTOR_BATCH.execute_batch_sync(pred_codes_to_execute, component_ids, metadata_list)

    # CRITICAL: Map execution results back to original indices
    valid_indices = []
    for local_idx, global_idx in enumerate(complete_indices):
        exec_result = pred_exec_results[local_idx]

        results[global_idx]["execution_attempted"] = True
        results[global_idx]["execution_status"] = exec_result['status']

        if exec_result['status'] == 'valid':
            results[global_idx]["pred_aria_snapshot"] = exec_result.get('aria_snapshot', '')
            valid_indices.append(global_idx)
        else:
            # Execution failed -> score = 0
            results[global_idx]["score"] = 0.0
            error_info = exec_result.get('error', {})
            results[global_idx]["execution_error_type"] = error_info.get('error_type', 'UnknownError')
            results[global_idx]["execution_error_message"] = str(error_info.get('error_message', ''))
            _set_judge_error(
                results[global_idx],
                "execution_failed",
                f"Predicted code failed to execute: {results[global_idx]['execution_error_type']}"
            )

    # Get execution statistics
    pred_exec_stats = EXECUTOR_BATCH.get_statistics(pred_exec_results)
    print(f"[GRPO Coder Batch Reward] Step 3: {pred_exec_stats['valid']}/{len(pred_codes_to_execute)} predicted executions succeeded ({pred_exec_stats['valid_rate']:.1%})")
    if pred_exec_stats['error_types']:
        print(f"[GRPO Coder Batch Reward]   Error types: {pred_exec_stats['error_types']}")

    if not valid_indices:
        print(f"[GRPO Coder Batch Reward] No valid predicted executions, returning results")
        return [_to_python(r) for r in results]

    # ==========================================
    # STEP 4: Load precomputed GT ARIA snapshots
    # ==========================================
    print(f"[GRPO Coder Batch Reward] Step 4: Loading precomputed GT ARIA snapshots for {len(valid_indices)} instances...")

    # Load precomputed GT ARIA from extra_info
    gt_valid_indices = []
    for global_idx in valid_indices:
        gt_aria_snapshot = _safe_get_extra(extra_infos[global_idx], 'gt_aria_snapshot', '')
        gt_execution_status = _safe_get_extra(extra_infos[global_idx], 'gt_execution_status', 'unknown')

        results[global_idx]["gt_aria_snapshot"] = gt_aria_snapshot
        results[global_idx]["gt_execution_status"] = gt_execution_status

        if not str(gt_aria_snapshot).strip():
            _set_judge_error(
                results[global_idx],
                "no_gt_aria_snapshot",
                "GT ARIA snapshot not found in extra_info. Please run precompute_gt_aria.py first."
            )
            missing_gt_aria_count += 1
            print(f"[GRPO Coder Batch Reward]   Instance {global_idx}: x Missing GT ARIA snapshot")
        else:
            gt_valid_indices.append(global_idx)

    print(f"[GRPO Coder Batch Reward] Step 4: Loaded GT ARIA for {len(gt_valid_indices)}/{len(valid_indices)} instances")
    if missing_gt_aria_count > 0:
        print(f"[GRPO Coder Batch Reward]   Warning: {missing_gt_aria_count} instances missing GT ARIA snapshots")

    # ==========================================
    # STEP 5: LLM as judge for valid codes (PARALLEL)
    # ==========================================
    print(f"[GRPO Coder Batch Reward] Step 5: Running LLM as judge for {len(gt_valid_indices)} instances (parallel)...")

    # Prepare data for parallel LLM calls
    llm_indices = []
    llm_user_tasks = []
    llm_gt_codes = []
    llm_pred_codes = []
    llm_gt_arias = []
    llm_pred_arias = []

    for global_idx in gt_valid_indices:
        user_task = _safe_get_extra(extra_infos[global_idx], 'task', '')
        if not user_task:
            _set_judge_error(results[global_idx], "no_user_task", "extra_info['task'] is missing")
            print(f"[GRPO Coder Batch Reward]   Instance {global_idx}: x No user task")
            continue

        # Add to parallel processing queue
        llm_indices.append(global_idx)
        llm_user_tasks.append(user_task)
        llm_gt_codes.append(gt_codes[global_idx])
        llm_pred_codes.append(pred_codes[global_idx])
        llm_gt_arias.append(results[global_idx]["gt_aria_snapshot"])
        llm_pred_arias.append(results[global_idx]["pred_aria_snapshot"])

    # Execute LLM calls in parallel
    if llm_indices:
        print(f"[GRPO Coder Batch Reward] Step 5: Calling LLM in parallel for {len(llm_indices)} instances with 8 threads...")
        llm_results = call_llm_gt_evaluator_batch(
            indices=llm_indices,
            user_tasks=llm_user_tasks,
            gt_codes=llm_gt_codes,
            pred_codes=llm_pred_codes,
            gt_arias=llm_gt_arias,
            pred_arias=llm_pred_arias,
            num_threads=8
        )

        # Process LLM results
        for idx, global_idx in enumerate(llm_indices, start=1):
            if global_idx not in llm_results:
                _set_judge_error(results[global_idx], "llm_result_missing", "LLM result not found in parallel results")
                print(f"[GRPO Coder Batch Reward]   [{idx}/{len(llm_indices)}] Instance {global_idx}: x Result missing")
                continue

            dimension_scores, reasoning, raw_response = llm_results[global_idx]

            # Check for errors in LLM response
            if isinstance(raw_response, str) and raw_response.startswith("Error:"):
                _set_judge_error(results[global_idx], "llm_call_error", raw_response)
                print(f"[GRPO Coder Batch Reward]   [{idx}/{len(llm_indices)}] Instance {global_idx}: x LLM Error")
                continue

            # Store integer dimension scores (0-5)
            results[global_idx]["functional_equivalence"] = dimension_scores["functional_equivalence"]
            results[global_idx]["feature_completeness"] = dimension_scores["feature_completeness"]
            results[global_idx]["implementation_correctness"] = dimension_scores["implementation_correctness"]
            results[global_idx]["task_alignment"] = dimension_scores["task_alignment"]
            results[global_idx]["reasoning"] = reasoning
            results[global_idx]["raw_response"] = raw_response

            # Compute weighted final score (0.0-1.0) from dimension scores
            weighted_score = compute_weighted_score(dimension_scores)
            results[global_idx]["score"] = weighted_score
            results[global_idx]["judge_score"] = weighted_score

            # Print progress with details
            response_len = len(raw_response) if raw_response else 0
            print(f"[GRPO Coder Batch Reward]   [{idx}/{len(llm_indices)}] Instance {global_idx}: "
                  f"Score={weighted_score:.2f} "
                  f"(FE={dimension_scores['functional_equivalence']}, "
                  f"FC={dimension_scores['feature_completeness']}, "
                  f"IC={dimension_scores['implementation_correctness']}, "
                  f"TA={dimension_scores['task_alignment']}), "
                  f"Response={response_len}chars")

    print(f"[GRPO Coder Batch Reward] Step 5: Completed parallel LLM as judge for {len(llm_indices)} instances")

    # ==========================================
    # FINAL: Return results in original order
    # ==========================================
    # Sanity check: ensure we return exactly batch_size results
    assert len(results) == batch_size, \
        f"ALIGNMENT ERROR: Expected {batch_size} results, got {len(results)}"

    # Print summary statistics
    avg_score = sum(r["score"] for r in results) / batch_size
    scores_with_values = [r["score"] for r in results if r["score"] > 0]
    avg_nonzero_score = sum(scores_with_values) / len(scores_with_values) if scores_with_values else 0.0
    judge_error_counts = {}
    for item in results:
        if item.get("judge_error"):
            judge_error_counts[item["judge_error"]] = judge_error_counts.get(item["judge_error"], 0) + 1

    print(f"[GRPO Coder Batch Reward] Summary:")
    print(f"  - Config: ws_url={RENDER_WS_URL}, app_url={RENDER_APP_URL}, evaluator_model={REWARD_EVAL_MODEL}")
    print(f"  - Total instances: {batch_size}")
    print(f"  - Missing counts: pred_code={missing_pred_code_count}, gt_code={missing_gt_code_count}, task={missing_task_count}, gt_aria={missing_gt_aria_count}")
    print(f"  - Complete predicted codes: {len(complete_indices)} ({len(complete_indices)/batch_size:.1%})")
    print(f"  - Valid predicted executions: {len(valid_indices)} ({len(valid_indices)/batch_size:.1%})")
    print(f"  - Valid GT ARIA snapshots: {len(gt_valid_indices)}/{len(valid_indices)}")
    print(f"  - LLM evaluations completed: {len(llm_indices)}")
    print(f"  - Average score (all): {avg_score:.3f}")
    print(f"  - Average score (non-zero): {avg_nonzero_score:.3f}")
    if judge_error_counts:
        print(f"  - Judge errors: {judge_error_counts}")

    return [_to_python(r) for r in results]
