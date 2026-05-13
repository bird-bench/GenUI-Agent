#!/usr/bin/env python3
"""
Action Tool Calling Exact Match Evaluation

This script evaluates the predicted action tool calling against ground truth,
comparing the tool name and arguments with flexible tolerance for order and
descriptive/comment differences. Provides comprehensive analysis across multiple
dimensions including difficulty distribution, domain breakdown, and user acceptance rates.

IMPORTANT: For interaction-based tasks, samples without valid interaction_json data
are automatically considered as failures to prevent false positives. This ensures
that evaluations only pass for samples that actually have meaningful interaction data.
"""

import json
import argparse
import sys
import re
import math
from typing import Dict, Any, List, Union, Tuple
from pathlib import Path
from collections import defaultdict, Counter
import statistics


def normalize_value(value: Any) -> Any:
    """Normalize values for comparison by handling different types."""
    if isinstance(value, str):
        return value.strip()
    elif isinstance(value, list):
        # For lists, sort them if they contain comparable items
        try:
            if all(isinstance(item, (str, int, float)) for item in value):
                return sorted(value)
        except:
            pass
        return value
    return value


def calculate_schema_complexity(tool_schema: Dict[str, Any]) -> Dict[str, Any]:
    """
    Calculate schema complexity based on tool schema parameters.
    """
    if not tool_schema:
        return {"param_count": 0, "required_count": 0, "nested_count": 0, "max_depth": 0}
    
    # Get the argments section which contains the actual parameters
    argments = tool_schema.get("argments", {})
    if not isinstance(argments, dict):
        return {"param_count": 0, "required_count": 0, "nested_count": 0, "max_depth": 0}
    
    # Get required parameters
    required_params = tool_schema.get("required", [])
    if not isinstance(required_params, list):
        required_params = []
    
    def count_nested_objects(obj: Dict[str, Any], depth: int = 1) -> tuple:
        """Count nested objects and calculate max depth."""
        if not isinstance(obj, dict):
            return 0, depth
        
        nested_count = 0
        max_depth = depth
        
        for key, value in obj.items():
            if isinstance(value, dict):
                if value.get("type") == "object" or "properties" in value:
                    nested_count += 1
                    sub_nested, sub_depth = count_nested_objects(value.get("properties", {}), depth + 1)
                    nested_count += sub_nested
                    max_depth = max(max_depth, sub_depth)
                elif "items" in value and isinstance(value["items"], dict):
                    if value["items"].get("type") == "object":
                        nested_count += 1
                        sub_nested, sub_depth = count_nested_objects(value["items"].get("properties", {}), depth + 1)
                        nested_count += sub_nested
                        max_depth = max(max_depth, sub_depth)
        
        return nested_count, max_depth
    
    param_count = len(argments) if isinstance(argments, dict) else 0
    required_count = len(required_params)
    nested_count, max_depth = count_nested_objects(argments)
    
    return {
        "param_count": param_count,
        "required_count": required_count,
        "nested_count": nested_count,
        "max_depth": max_depth
    }


def normalize_difficulty_label(difficulty: str) -> str:
    """
    Normalize difficulty labels to standard format.
    Maps: simple -> easy, moderate -> medium, challenging -> hard
    """
    difficulty_mapping = {
        "simple": "easy",
        "moderate": "medium", 
        "challenging": "hard",
        "easy": "easy",
        "medium": "medium",
        "hard": "hard"
    }
    return difficulty_mapping.get(difficulty.lower(), "medium")


def calculate_overall_difficulty(difficulty: str, ambiguity_degree: int, schema_complexity: Dict[str, Any]) -> float:
    """
    Calculate overall difficulty score by combining:
    - Base difficulty (easy=1, medium=2, hard=3)
    - Ambiguity degree (normalized)
    - Schema complexity (parameter count, nesting, required params)
    """
    # Base difficulty mapping
    difficulty_scores = {"easy": 1.0, "medium": 2.0, "hard": 3.0}
    base_difficulty = difficulty_scores.get(difficulty.lower(), 2.0)
    
    # Normalize ambiguity degree (typically 1-5 range)
    ambiguity_factor = min(ambiguity_degree / 5.0, 1.0) if ambiguity_degree else 0
    
    # Schema complexity factor
    param_factor = min(schema_complexity["param_count"] / 10.0, 1.0)  # Normalize to max 10 params
    nested_factor = min(schema_complexity["nested_count"] / 5.0, 1.0)  # Normalize to max 5 nested objects
    required_factor = min(schema_complexity["required_count"] / 8.0, 1.0)  # Normalize to max 8 required
    depth_factor = min(schema_complexity["max_depth"] / 3.0, 1.0)  # Normalize to max 3 levels deep
    
    # Combined complexity score
    complexity_score = (param_factor + nested_factor + required_factor + depth_factor) / 4.0
    
    # Overall difficulty is weighted combination
    overall_difficulty = (
        base_difficulty * 0.4 +  # 40% base difficulty
        ambiguity_factor * 3.0 * 0.3 +  # 30% ambiguity (scaled to 0-3 range)
        complexity_score * 3.0 * 0.3   # 30% schema complexity (scaled to 0-3 range)
    )
    
    return min(overall_difficulty, 5.0)  # Cap at 5.0


def categorize_difficulty(overall_difficulty: float) -> str:
    """Categorize overall difficulty into easy/medium/hard buckets"""
    if overall_difficulty <= 2.0:
        return "easy"
    elif overall_difficulty <= 3.5:
        return "medium"
    else:
        return "hard"


def has_valid_interaction_json(data: Dict[str, Any]) -> bool:
    """
    Check if the sample has valid interaction JSON data.
    Returns False if interaction_json is missing, null, empty string, empty dict, or empty list.
    """
    interaction_json = data.get("interaction_json")
    
    # Check if interaction_json exists and is not None
    if interaction_json is None:
        return False
    
    # Check if it's an empty string
    if isinstance(interaction_json, str) and interaction_json.strip() == "":
        return False
    
    # Check if it's an empty dict
    if isinstance(interaction_json, dict) and len(interaction_json) == 0:
        return False
    
    # Check if it's an empty list
    if isinstance(interaction_json, list) and len(interaction_json) == 0:
        return False
    
    # If it's a string, try to parse it as JSON to check if it's valid
    if isinstance(interaction_json, str):
        try:
            parsed = json.loads(interaction_json)
            # Check if parsed result is empty
            if isinstance(parsed, dict) and len(parsed) == 0:
                return False
            if isinstance(parsed, list) and len(parsed) == 0:
                return False
        except json.JSONDecodeError:
            return False
    
    return True


def normalize_value(value):
    if isinstance(value, str):
        return value.strip()
    elif isinstance(value, list):
        # For lists, sort them if they contain comparable items
        try:
            if all(isinstance(item, (str, int, float)) for item in value):
                return sorted(value)
        except:
            pass
        return value
    return value


def compare_arguments(predicted_args: Dict[str, Any], 
                     gt_args: Dict[str, Any], 
                     tool_schema: Dict[str, Any]) -> tuple[int, List[str]]:
    """
    Compare predicted arguments with ground truth arguments.
    
    Returns:
        Tuple of (mismatch_count, list_of_mismatch_descriptions)
    """
    # Ensure both arguments are dictionaries
    if not isinstance(predicted_args, dict):
        predicted_args = {}
    if not isinstance(gt_args, dict):
        gt_args = {}
        
    if not predicted_args and not gt_args:
        return 0, []
    
    if not predicted_args or not gt_args:
        missing_count = abs(len(predicted_args or {}) - len(gt_args or {}))
        if not predicted_args:
            return missing_count, [f"Missing all {len(gt_args)} arguments"]
        else:
            return missing_count, [f"Extra {len(predicted_args)} arguments not in ground truth"]
    
    mismatches = 0
    mismatch_details = []
    all_keys = set(predicted_args.keys()) | set(gt_args.keys())
    
    for key in all_keys:
        if key not in predicted_args:
            mismatches += 1
            mismatch_details.append(f"Missing argument '{key}' (GT: {gt_args[key]})")
            continue
        
        if key not in gt_args:
            mismatches += 1
            mismatch_details.append(f"Extra argument '{key}' (predicted: {predicted_args[key]})")
            continue
        
        pred_val = normalize_value(predicted_args[key])
        gt_val = normalize_value(gt_args[key])
        
        # Exact match
        if pred_val == gt_val:
            continue
        
        # For string values, check if GT keywords are in predicted value
        if isinstance(pred_val, str) and isinstance(gt_val, str):
            # Check if all important keywords from GT are present in prediction
            gt_words = set(gt_val.lower().split())
            pred_words = set(pred_val.lower().split())
            
            # If GT has few words and they're all in prediction, consider it a match
            if len(gt_words) <= 3 and gt_words.issubset(pred_words):
                continue
            
            # Check for partial matches in longer strings
            if len(gt_val) > 10 and gt_val.lower() in pred_val.lower():
                continue
        
        # For lists, check if they have the same elements (order doesn't matter)
        if isinstance(pred_val, list) and isinstance(gt_val, list):
            if set(str(x) for x in pred_val) == set(str(x) for x in gt_val):
                continue
        
        # For dictionaries, recursively compare
        if isinstance(pred_val, dict) and isinstance(gt_val, dict):
            dict_mismatches, dict_details = compare_arguments(pred_val, gt_val, {})
            if dict_mismatches == 0:
                continue
            mismatches += dict_mismatches
            mismatch_details.extend([f"{key}.{detail}" for detail in dict_details])
            continue
        
        mismatches += 1
        mismatch_details.append(f"Argument '{key}' mismatch: predicted='{pred_val}' vs GT='{gt_val}'")
    
    return mismatches, mismatch_details


def extract_action_from_string(action_str: str) -> Dict[str, Any]:
    """Extract action tool calling from string format with robust parsing."""
    if not action_str or not isinstance(action_str, str):
        return {}
    
    # Clean the string: remove comments and extra whitespace
    cleaned = action_str.strip()
    
    # Remove single-line comments (// ...)
    lines = cleaned.split('\n')
    cleaned_lines = []
    for line in lines:
        line = line.strip()
        if line.startswith('//'):
            continue
        # Remove inline comments
        if '//' in line:
            line = line[:line.find('//')].strip()
        if line:
            cleaned_lines.append(line)
    cleaned = '\n'.join(cleaned_lines)
    
    # Skip obvious non-JSON responses
    if (cleaned.startswith('[Inform user:') or 
        cleaned.startswith('No further') or 
        cleaned.startswith('User is not') or
        'No safe repeat action' in cleaned or
        'No further data queries' in cleaned):
        return {"name": "no_action", "argments": {}}
    
    # Try parsing as-is first
    try:
        parsed_action = json.loads(cleaned)
        if isinstance(parsed_action, dict):
            return parsed_action
        elif isinstance(parsed_action, list) and len(parsed_action) > 0:
            # If it's a list, try to get the first element if it's a dict
            if isinstance(parsed_action[0], dict):
                return parsed_action[0]
        return {}
    except json.JSONDecodeError:
        pass
    
    # Try to extract multiple JSON objects if present
    if cleaned.count('{') > 1:
        try:
            # Find the first complete JSON object
            import re
            # Look for patterns like {"type": "action", "name": "...", ...}
            action_pattern = r'\{\s*"type":\s*"action"[^}]*"name":\s*"[^"]*"[^}]*\}'
            matches = re.findall(action_pattern, cleaned, re.DOTALL)
            if matches:
                try:
                    return json.loads(matches[0])
                except:
                    pass
            
            # Try to find any JSON object with "name" field
            brace_level = 0
            start_idx = -1
            for i, char in enumerate(cleaned):
                if char == '{':
                    if brace_level == 0:
                        start_idx = i
                    brace_level += 1
                elif char == '}':
                    brace_level -= 1
                    if brace_level == 0 and start_idx >= 0:
                        try:
                            obj = json.loads(cleaned[start_idx:i+1])
                            if isinstance(obj, dict) and ('name' in obj or 'type' in obj):
                                return obj
                        except:
                            pass
                        start_idx = -1
        except:
            pass
    
    # Try to fix common JSON issues
    try:
        # Remove trailing commas
        fixed = re.sub(r',(\s*[}\]])', r'\1', cleaned)
        # Add missing commas between properties
        fixed = re.sub(r'"\s*\n\s*"', '",\n  "', fixed)
        return json.loads(fixed)
    except:
        pass
    
    # Last resort: try to extract just the name if it's a simple malformed action
    try:
        import re
        name_match = re.search(r'"name":\s*"([^"]*)"', cleaned)
        if name_match:
            # Try to extract arguments too
            args_match = re.search(r'"arg(?:u?)ments?":\s*({[^}]*})', cleaned)
            args = {}
            if args_match:
                try:
                    args = json.loads(args_match.group(1))
                except:
                    pass
            return {"name": name_match.group(1), "argments": args}
    except:
        pass
    
    print(f"Warning: Failed to parse action string as JSON: {action_str[:200]}...")
    return {}


def evaluate_action_tool_calling(predicted_action: str, 
                                gt_action: Dict[str, Any], 
                                tolerance: int = 1) -> Dict[str, Any]:
    """
    Evaluate predicted action tool calling against ground truth.
    
    Args:
        predicted_action: String containing the predicted action (from agent_history[-1]["action"])
        gt_action: Ground truth action tool calling dictionary
        tolerance: Maximum number of argument mismatches to still consider as pass
    
    Returns:
        Dictionary containing evaluation results
    """
    # Extract predicted action from string
    try:
        pred_dict = extract_action_from_string(predicted_action)
    except Exception as e:
        return {
            "pass": 0,
            "tool_name_match": False,
            "argument_mismatches": float('inf'),
            "error": f"Failed to parse predicted action: {str(e)}",
            "mismatch": f"Failed to parse predicted action: {str(e)}"
        }
    
    if not pred_dict or not isinstance(pred_dict, dict):
        return {
            "pass": 0,
            "tool_name_match": False,
            "argument_mismatches": float('inf'),
            "error": f"Invalid predicted action format: {type(pred_dict)}",
            "mismatch": f"Invalid predicted action format: {type(pred_dict)}"
        }
    
    # Extract tool names
    pred_tool_name = pred_dict.get("name", "")
    gt_tool_name = gt_action.get("name", "")
    
    # Special case: if prediction is "no_action" but GT expects an action
    if pred_tool_name == "no_action":
        mismatch_description = f"Agent decided not to take action, but GT expects '{gt_tool_name}'"
        return {
            "pass": 0,
            "tool_name_match": False,
            "argument_mismatches": float('inf'),
            "error": mismatch_description,
            "mismatch": mismatch_description,
            "predicted_tool": "no_action",
            "gt_tool": gt_tool_name
        }
    
    # Check tool name match
    tool_name_match = pred_tool_name == gt_tool_name
    
    if not tool_name_match:
        mismatch_description = f"Tool name mismatch: predicted '{pred_tool_name}' vs GT '{gt_tool_name}'"
        return {
            "pass": 0,
            "tool_name_match": False,
            "argument_mismatches": float('inf'),
            "error": mismatch_description,
            "mismatch": mismatch_description,
            "predicted_tool": pred_tool_name,
            "gt_tool": gt_tool_name
        }
    
    # Compare arguments
    # Handle both 'arguments' and 'argments' (typo) and ensure we get a dict
    pred_args = pred_dict.get("arguments") or pred_dict.get("argments") or {}
    gt_args = gt_action.get("arguments") or gt_action.get("argments") or {}
    
    # Ensure both are dictionaries
    if not isinstance(pred_args, dict):
        pred_args = {}
    if not isinstance(gt_args, dict):
        gt_args = {}
    
    # Get tool schema if available for better comparison
    tool_schema = {}  # Could be passed in if needed
    
    argument_mismatches, mismatch_details = compare_arguments(pred_args, gt_args, tool_schema)
    
    # Determine pass/fail based on tolerance
    passes = 1 if argument_mismatches <= tolerance else 0
    
    result = {
        "pass": passes,
        "tool_name_match": tool_name_match,
        "argument_mismatches": argument_mismatches,
        "tolerance_used": tolerance,
        "predicted_tool": pred_tool_name,
        "gt_tool": gt_tool_name
    }
    
    # Add mismatch details if there are failures
    if passes == 0 and mismatch_details:
        result["mismatch"] = "; ".join(mismatch_details)
    
    return result


def process_jsonl_file(input_file: Path, output_file: Path, tolerance: int = 1):
    """Process a JSONL file and evaluate action tool calling for each line with comprehensive analysis."""
    
    results = []
    total_count = 0
    pass_count = 0
    
    # Comprehensive tracking
    difficulty_stats = {"easy": {"total": 0, "pass": 0}, "medium": {"total": 0, "pass": 0}, "hard": {"total": 0, "pass": 0}}
    domain_stats = defaultdict(lambda: {"total": 0, "pass": 0, "user_acceptable": 0})
    user_acceptable_count = 0
    
    difficulty_scores = []
    schema_complexities = []
    ambiguity_degrees = []
    
    with open(input_file, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
                
            try:
                data = json.loads(line)
            except json.JSONDecodeError as e:
                print(f"Warning: Failed to parse line {line_num}: {e}")
                continue
            
            # Extract required data
            agent_history = data.get("agent_history", [])
            if not agent_history:
                print(f"Warning: No agent_history found in line {line_num}")
                continue
            
            # Get predicted action from last step
            last_step = agent_history[-1]
            predicted_action = last_step.get("action", "")
            
            # Get ground truth
            gt_action_tool_calling = data.get("original_action_tool_calling", {})
            gt_action = gt_action_tool_calling.get("tool_calling", {})
            
            if not gt_action:
                print(f"Warning: No ground truth action found in line {line_num}")
                continue
            
            # Extract metadata for comprehensive analysis
            domain = data.get("domain", "unknown")
            difficulty = normalize_difficulty_label(data.get("difficulty", "medium"))
            ambiguity_degree = data.get("ambiguity_degree", 1)
            tool_schema = data.get("tool_schema", {})
            
            # Calculate schema complexity
            schema_complexity = calculate_schema_complexity(tool_schema)
            schema_complexities.append(schema_complexity)
            
            # Calculate overall difficulty
            overall_difficulty = calculate_overall_difficulty(difficulty, ambiguity_degree, schema_complexity)
            difficulty_scores.append(overall_difficulty)
            ambiguity_degrees.append(ambiguity_degree)
            
            # Categorize by refined difficulty
            refined_difficulty = categorize_difficulty(overall_difficulty)
            
            # Check user acceptability
            user_acceptable = has_valid_interaction_json(data)
            if user_acceptable:
                user_acceptable_count += 1
                domain_stats[domain]["user_acceptable"] += 1
            
            # IMPORTANT: For interaction-based tasks, samples without valid interaction_json
            # are considered failures to avoid false positives. This ensures that only
            # samples with actual interaction data can pass the evaluation.
            if not user_acceptable:
                # Force failure for samples without interaction_json
                eval_result = {
                    "pass": 0,
                    "tool_name_match": False,
                    "argument_mismatches": float('inf'),
                    "error": "No valid interaction_json - task requires interaction data",
                    "mismatch": "Missing interaction_json field or empty interaction data",
                    "predicted_tool": "unknown",
                    "gt_tool": gt_action.get("name", "unknown")
                }
            else:
                eval_result = evaluate_action_tool_calling(
                    predicted_action, gt_action, tolerance
                )
            
            # Add comprehensive metadata to result
            result_data = data.copy()
            result_data["pass"] = eval_result["pass"]
            result_data["evaluation_details"] = eval_result
            result_data["overall_difficulty"] = overall_difficulty
            result_data["refined_difficulty"] = refined_difficulty
            result_data["schema_complexity"] = schema_complexity
            result_data["user_acceptable"] = user_acceptable
            
            results.append(result_data)
            total_count += 1
            pass_count += eval_result["pass"]
            
            # Update difficulty tracking
            difficulty_stats[refined_difficulty]["total"] += 1
            if eval_result["pass"]:
                difficulty_stats[refined_difficulty]["pass"] += 1
            
            # Update domain tracking
            domain_stats[domain]["total"] += 1
            if eval_result["pass"]:
                domain_stats[domain]["pass"] += 1
            
            if line_num % 100 == 0:
                print(f"Processed {line_num} lines...")
    
    # Write results
    with open(output_file, 'w', encoding='utf-8') as f:
        for result in results:
            f.write(json.dumps(result, ensure_ascii=False) + '\n')
    
    # Generate comprehensive table-based report
    print_comprehensive_results_table(results, total_count, pass_count, tolerance)
    
    # Basic summary for backward compatibility
    pass_rate = pass_count / total_count if total_count > 0 else 0
    print(f"\n📋 BASIC SUMMARY:")
    print(f"Total samples: {total_count}")
    print(f"Passed: {pass_count}")
    print(f"Pass rate: {pass_rate:.3f} ({pass_rate*100:.1f}%)")
    print(f"Tolerance used: {tolerance}")
    print(f"Results saved to: {output_file}")


def print_comprehensive_report(total_count: int, pass_count: int, user_acceptable_count: int,
                             difficulty_stats: Dict, domain_stats: Dict, difficulty_scores: List[float],
                             schema_complexities: List[Dict], ambiguity_degrees: List[int],
                             tolerance: int, output_file: Path, results: List[Dict]):
    """Print comprehensive evaluation report with all requested dimensions."""
    
    print(f"\n{'='*80}")
    print(f"COMPREHENSIVE ACTION TOOL CALLING EVALUATION REPORT")
    print(f"{'='*80}")
    
    pass_rate = pass_count / total_count if total_count > 0 else 0
    user_acceptable_rate = user_acceptable_count / total_count if total_count > 0 else 0
    
    print(f"📊 OVERALL RESULTS")
    print(f"   Total samples: {total_count:,}")
    print(f"   Passed: {pass_count:,}")
    print(f"   Overall pass rate: {pass_rate:.3f} ({pass_rate*100:.1f}%)")
    print(f"   User acceptable rate: {user_acceptable_rate:.3f} ({user_acceptable_rate*100:.1f}%)")
    print(f"   Tolerance used: {tolerance}")
    print(f"   Results saved to: {output_file}")
    
    print(f"\n📈 DIFFICULTY DISTRIBUTION ANALYSIS")
    print(f"   (Considering difficulty × ambiguity × schema complexity)")
    
    # Calculate target distribution (30% easy, 50% medium, 20% hard)
    target_dist = {"easy": 0.30, "medium": 0.50, "hard": 0.20}
    actual_dist = {k: v["total"]/total_count for k, v in difficulty_stats.items() if total_count > 0}
    
    print(f"   Target distribution: Easy 30%, Medium 50%, Hard 20%")
    print(f"   Actual distribution:")
    for difficulty in ["easy", "medium", "hard"]:
        stats = difficulty_stats[difficulty]
        total_diff = stats["total"]
        pass_diff = stats["pass"]
        pass_rate_diff = pass_diff / total_diff if total_diff > 0 else 0
        actual_pct = actual_dist.get(difficulty, 0) * 100
        target_pct = target_dist[difficulty] * 100
        
        print(f"     {difficulty.capitalize()}: {total_diff:,} samples ({actual_pct:.1f}%, target: {target_pct:.1f}%)")
        print(f"       Pass rate: {pass_rate_diff:.3f} ({pass_rate_diff*100:.1f}%)")
    
    print(f"\n📋 SCHEMA COMPLEXITY ANALYSIS")
    if schema_complexities:
        avg_params = statistics.mean([sc["param_count"] for sc in schema_complexities])
        avg_required = statistics.mean([sc["required_count"] for sc in schema_complexities])
        avg_nested = statistics.mean([sc["nested_count"] for sc in schema_complexities])
        avg_depth = statistics.mean([sc["max_depth"] for sc in schema_complexities])
        
        print(f"   Average parameters per tool: {avg_params:.1f}")
        print(f"   Average required parameters: {avg_required:.1f}")
        print(f"   Average nested objects: {avg_nested:.1f}")
        print(f"   Average nesting depth: {avg_depth:.1f}")
        
        # Complexity distribution
        complex_tools = sum(1 for sc in schema_complexities if sc["param_count"] >= 7 or sc["nested_count"] >= 3)
        simple_tools = sum(1 for sc in schema_complexities if sc["param_count"] <= 3 and sc["nested_count"] == 0)
        
        print(f"   Complex tools (≥7 params or ≥3 nested): {complex_tools} ({complex_tools/len(schema_complexities)*100:.1f}%)")
        print(f"   Simple tools (≤3 params, no nesting): {simple_tools} ({simple_tools/len(schema_complexities)*100:.1f}%)")
    
    print(f"\n🎯 DIFFICULTY SCORE DISTRIBUTION")
    if difficulty_scores:
        print(f"   Mean overall difficulty: {statistics.mean(difficulty_scores):.2f} (scale: 1.0-5.0)")
        print(f"   Median overall difficulty: {statistics.median(difficulty_scores):.2f}")
        print(f"   Standard deviation: {statistics.stdev(difficulty_scores):.2f}" if len(difficulty_scores) > 1 else "   Standard deviation: N/A")
        
        # Difficulty score bins
        bins = [0, 2.0, 3.5, 5.0]
        bin_labels = ["Easy (≤2.0)", "Medium (2.0-3.5)", "Hard (>3.5)"]
        bin_counts = [0, 0, 0]
        
        for score in difficulty_scores:
            if score <= 2.0:
                bin_counts[0] += 1
            elif score <= 3.5:
                bin_counts[1] += 1
            else:
                bin_counts[2] += 1
        
        for i, (label, count) in enumerate(zip(bin_labels, bin_counts)):
            pct = count / len(difficulty_scores) * 100
            print(f"   {label}: {count} samples ({pct:.1f}%)")
    
    print(f"\n🌐 DOMAIN BREAKDOWN")
    print(f"   Results by domain:")
    
    # Sort domains by total samples
    sorted_domains = sorted(domain_stats.items(), key=lambda x: x[1]["total"], reverse=True)
    
    for domain, stats in sorted_domains:
        total_domain = stats["total"]
        pass_domain = stats["pass"]
        user_acc_domain = stats["user_acceptable"]
        
        pass_rate_domain = pass_domain / total_domain if total_domain > 0 else 0
        user_acc_rate_domain = user_acc_domain / total_domain if total_domain > 0 else 0
        
        print(f"     {domain}: {total_domain:,} samples")
        print(f"       Pass rate: {pass_rate_domain:.3f} ({pass_rate_domain*100:.1f}%)")
        print(f"       User acceptable: {user_acc_rate_domain:.3f} ({user_acc_rate_domain*100:.1f}%)")
    
    print(f"\n💡 AMBIGUITY ANALYSIS")
    if ambiguity_degrees:
        avg_ambiguity = statistics.mean(ambiguity_degrees)
        print(f"   Average ambiguity degree: {avg_ambiguity:.1f}")
        
        # Ambiguity distribution
        ambiguity_counter = Counter(ambiguity_degrees)
        for degree in sorted(ambiguity_counter.keys()):
            count = ambiguity_counter[degree]
            pct = count / len(ambiguity_degrees) * 100
            print(f"   Ambiguity level {degree}: {count} samples ({pct:.1f}%)")
    
    print(f"\n🔍 KEY INSIGHTS")
    
    # Performance vs difficulty correlation
    if len(difficulty_scores) > 1:
        # Calculate correlation between difficulty and pass rate by binning
        easy_passes = [1 for i, score in enumerate(difficulty_scores) if score <= 2.0 and i < len(results) and results[i]["pass"]]
        medium_passes = [1 for i, score in enumerate(difficulty_scores) if 2.0 < score <= 3.5 and i < len(results) and results[i]["pass"]]
        hard_passes = [1 for i, score in enumerate(difficulty_scores) if score > 3.5 and i < len(results) and results[i]["pass"]]
        
        easy_total = sum(1 for score in difficulty_scores if score <= 2.0)
        medium_total = sum(1 for score in difficulty_scores if 2.0 < score <= 3.5)
        hard_total = sum(1 for score in difficulty_scores if score > 3.5)
        
        if easy_total > 0 and hard_total > 0:
            easy_rate = len(easy_passes) / easy_total
            hard_rate = len(hard_passes) / hard_total
            print(f"   Performance degradation: {easy_rate:.3f} (easy) → {hard_rate:.3f} (hard)")
            print(f"   Difficulty impact: {(easy_rate - hard_rate)*100:.1f} percentage point difference")
    
    # User acceptance insights
    print(f"   User acceptance represents {user_acceptable_rate*100:.1f}% of all interactions")
    if user_acceptable_rate < 0.8:
        print(f"   ⚠️  Low user acceptance rate suggests interaction quality issues")
    
    # Domain performance variance
    if len(sorted_domains) > 1:
        domain_rates = [stats["pass"] / stats["total"] for _, stats in sorted_domains if stats["total"] > 0]
        if domain_rates:
            max_rate = max(domain_rates)
            min_rate = min(domain_rates)
            print(f"   Domain performance variance: {(max_rate - min_rate)*100:.1f} percentage points")
            
            best_domain = max(sorted_domains, key=lambda x: x[1]["pass"] / x[1]["total"] if x[1]["total"] > 0 else 0)
            worst_domain = min(sorted_domains, key=lambda x: x[1]["pass"] / x[1]["total"] if x[1]["total"] > 0 else 1)
            
            print(f"   Best performing domain: {best_domain[0]} ({best_domain[1]['pass'] / best_domain[1]['total'] * 100:.1f}%)")
            print(f"   Challenging domain: {worst_domain[0]} ({worst_domain[1]['pass'] / worst_domain[1]['total'] * 100:.1f}%)")
    
    print(f"\n{'='*80}")
    print(f"END OF COMPREHENSIVE REPORT")
    print(f"{'='*80}\n")


def format_table(headers: List[str], rows: List[List[str]], title: str = None) -> str:
    """
    Format data into a nice ASCII table with proper alignment and borders.
    """
    if not rows:
        return f"\n{title}\n(No data available)\n" if title else "(No data available)"
    
    # Calculate column widths
    col_widths = [len(header) for header in headers]
    for row in rows:
        for i, cell in enumerate(row):
            if i < len(col_widths):
                col_widths[i] = max(col_widths[i], len(str(cell)))
    
    # Create separator line
    separator = "+" + "+".join("-" * (w + 2) for w in col_widths) + "+"
    
    # Format header
    header_row = "|" + "|".join(f" {headers[i]:<{col_widths[i]}} " for i in range(len(headers))) + "|"
    
    # Format data rows
    data_rows = []
    for row in rows:
        formatted_row = "|"
        for i, cell in enumerate(row):
            if i < len(col_widths):
                # Right-align numbers, left-align text
                cell_str = str(cell)
                if cell_str.replace('.', '').replace('%', '').replace('-', '').isdigit():
                    formatted_row += f" {cell_str:>{col_widths[i]}} |"
                else:
                    formatted_row += f" {cell_str:<{col_widths[i]}} |"
        data_rows.append(formatted_row)
    
    # Combine everything
    table_lines = [separator, header_row, separator] + data_rows + [separator]
    table = "\n".join(table_lines)
    
    if title:
        title_line = f"\n{title}"
        return f"{title_line}\n{table}\n"
    else:
        return f"\n{table}\n"


def print_comprehensive_results_table(results: List[Dict[str, Any]], total_count: int, pass_count: int, tolerance: int):
    """
    Print comprehensive evaluation results in nicely formatted tables.
    """
    print(f"\n{'='*100}")
    print(f"COMPREHENSIVE ACTION TOOL CALLING EVALUATION REPORT")
    print(f"{'='*100}")
    
    # Overall summary table
    overall_pass_rate = pass_count / total_count if total_count > 0 else 0
    summary_headers = ["Metric", "Value", "Details"]
    summary_rows = [
        ["Total Samples", f"{total_count:,}", "Number of evaluated samples"],
        ["Passed", f"{pass_count:,}", f"Samples within tolerance ({tolerance})"],
        ["Overall Pass Rate", f"{overall_pass_rate:.1%}", "Percentage of successful evaluations"],
        ["Tolerance Used", str(tolerance), "Max argument mismatches allowed"]
    ]
    print(format_table(summary_headers, summary_rows, "📊 OVERALL PERFORMANCE SUMMARY"))
    
    # Calculate various statistics
    difficulty_stats = defaultdict(lambda: {"total": 0, "pass": 0})
    domain_stats = defaultdict(lambda: {"total": 0, "pass": 0})
    complexity_data = []
    user_acceptable_count = 0
    
    for result in results:
        # Use original difficulty label directly (not calculated)
        difficulty = result.get("difficulty", "unknown")
        ambiguity_degree = result.get("ambiguity_degree", 0)
        schema_complexity = calculate_schema_complexity(result.get("tool_schema", {}))
        
        # Use original difficulty label for statistics
        difficulty_stats[difficulty]["total"] += 1
        if result.get("pass", 0):
            difficulty_stats[difficulty]["pass"] += 1
        
        # Domain analysis
        domain = result.get("domain", "unknown")
        domain_stats[domain]["total"] += 1
        if result.get("pass", 0):
            domain_stats[domain]["pass"] += 1
        
        # User acceptance
        if has_valid_interaction_json(result):
            user_acceptable_count += 1
        
        # Complexity data (keep separate difficulty and ambiguity)
        complexity_data.append({
            "difficulty": difficulty,
            "ambiguity_degree": ambiguity_degree,
            "param_count": schema_complexity["param_count"],
            "nested_count": schema_complexity["nested_count"],
            "required_count": schema_complexity["required_count"],
            "pass": result.get("pass", 0)
        })
    
    # Difficulty distribution table (30% easy, 50% medium, 20% hard target)
    difficulty_headers = ["Difficulty", "Count", "Target %", "Actual %", "Pass Rate"]
    difficulty_rows = []
    
    target_distribution = {"easy": 30, "medium": 50, "hard": 20}
    
    for difficulty in ["easy", "medium", "hard"]:
        stats = difficulty_stats[difficulty]
        count = stats["total"]
        pass_rate = stats["pass"] / count if count > 0 else 0
        target_pct = target_distribution[difficulty]
        actual_pct = (count / total_count * 100) if total_count > 0 else 0
        
        difficulty_rows.append([
            difficulty.capitalize(),
            f"{count:,}",
            f"{target_pct}%",
            f"{actual_pct:.1f}%",
            f"{pass_rate:.1%}"
        ])
    
    # Add overall difficulty row
    total_difficulty_pass = sum(difficulty_stats[d]["pass"] for d in ["easy", "medium", "hard"])
    overall_pass_rate = total_difficulty_pass / total_count if total_count > 0 else 0
    
    difficulty_rows.append([
        "─" * 10,  # Separator
        "─" * 8,
        "─" * 8,
        "─" * 8,
        "─" * 10
    ])
    difficulty_rows.append([
        "Overall",
        f"{total_count:,}",
        "100%",
        "100.0%",
        f"{overall_pass_rate:.1%}"
    ])
    
    print(format_table(difficulty_headers, difficulty_rows, "🎯 DIFFICULTY DISTRIBUTION ANALYSIS"))
    
    # Domain performance table (top 10 domains by volume)
    sorted_domains = sorted(domain_stats.items(), key=lambda x: x[1]["total"], reverse=True)[:10]
    
    domain_headers = ["Domain", "Total", "Passed", "Pass Rate"]
    domain_rows = []
    
    for domain, stats in sorted_domains:
        count = stats["total"]
        passed = stats["pass"]
        pass_rate = passed / count if count > 0 else 0
        
        domain_rows.append([
            domain[:25] + "..." if len(domain) > 25 else domain,
            f"{count:,}",
            f"{passed:,}",
            f"{pass_rate:.1%}"
        ])
    
    # Add overall domain row
    total_domain_count = sum(stats["total"] for stats in domain_stats.values())
    total_domain_passed = sum(stats["pass"] for stats in domain_stats.values())
    overall_domain_pass_rate = total_domain_passed / total_domain_count if total_domain_count > 0 else 0
    
    domain_rows.append([
        "─" * 25,  # Separator
        "─" * 8,
        "─" * 8,
        "─" * 10
    ])
    domain_rows.append([
        "Overall (All Domains)",
        f"{total_domain_count:,}",
        f"{total_domain_passed:,}",
        f"{overall_domain_pass_rate:.1%}"
    ])
    
    print(format_table(domain_headers, domain_rows, "🏗️  DOMAIN PERFORMANCE (Top 10 by Volume)"))
    
    # Schema complexity analysis
    if complexity_data:
        complexity_stats = []
        
        # Find max parameter count to create proper ranges
        max_params = max(d["param_count"] for d in complexity_data) if complexity_data else 0
        
        # Create dynamic parameter ranges based on actual data
        if max_params <= 2:
            param_ranges = [(0, 2)]
        elif max_params <= 5:
            param_ranges = [(0, 2), (3, 5)]
        elif max_params <= 10:
            param_ranges = [(0, 2), (3, 5), (6, 10)]
        else:
            param_ranges = [(0, 2), (3, 5), (6, 10), (11, max_params)]
        
        for min_params, max_params_range in param_ranges:
            range_data = [d for d in complexity_data if min_params <= d["param_count"] <= max_params_range]
            if range_data:
                count = len(range_data)
                avg_pass_rate = statistics.mean(d["pass"] for d in range_data)
                avg_ambiguity = statistics.mean(d["ambiguity_degree"] for d in range_data)
                
                range_label = f"{min_params}-{max_params_range} params"
                complexity_level = "🔴 High" if avg_ambiguity > 3 else "🟡 Medium" if avg_ambiguity > 1.5 else "🟢 Low"
                
                complexity_stats.append([
                    range_label,
                    f"{count:,}",
                    f"{avg_ambiguity:.2f}",
                    f"{avg_pass_rate:.1%}"
                ])
        
        # Add overall statistics
        if complexity_data:
            total_samples = len(complexity_data)
            overall_pass_rate = statistics.mean(d["pass"] for d in complexity_data)
            overall_ambiguity = statistics.mean(d["ambiguity_degree"] for d in complexity_data)
            max_param_count = max(d["param_count"] for d in complexity_data)
            
            complexity_stats.append([
                "─" * 15,  # Separator
                "─" * 8,
                "─" * 12,
                "─" * 10
            ])
            complexity_stats.append([
                f"Overall (Max: {max_param_count})",
                f"{total_samples:,}",
                f"{overall_ambiguity:.2f}",
                f"{overall_pass_rate:.1%}"
            ])

        complexity_headers = ["Param Range", "Count", "Avg Ambiguity", "Pass Rate"]
        print(format_table(complexity_headers, complexity_stats, "⚙️  SCHEMA COMPLEXITY ANALYSIS"))
    
    # User acceptance analysis
    user_acceptable_rate = user_acceptable_count / total_count if total_count > 0 else 0
    
    acceptance_headers = ["Metric", "Count", "Rate"]
    acceptance_rows = [
        ["Valid Interactions", f"{user_acceptable_count:,}", f"{user_acceptable_rate:.1%}"],
        ["Invalid/Empty", f"{total_count - user_acceptable_count:,}", f"{(1-user_acceptable_rate):.1%}"]
    ]
    
    # Add overall user interaction row
    acceptance_rows.append([
        "─" * 18,  # Separator
        "─" * 8,
        "─" * 8
    ])
    acceptance_rows.append([
        "Total Samples",
        f"{total_count:,}",
        "100.0%"
    ])
    
    print(format_table(acceptance_headers, acceptance_rows, "👤 USER INTERACTION QUALITY"))
    
    # Key insights and recommendations
    print("\n🔍 KEY INSIGHTS & RECOMMENDATIONS")
    print("-" * 50)
    
    insights = []
    
    # Difficulty distribution insights
    easy_pct = (difficulty_stats["easy"]["total"] / total_count * 100) if total_count > 0 else 0
    medium_pct = (difficulty_stats["medium"]["total"] / total_count * 100) if total_count > 0 else 0
    hard_pct = (difficulty_stats["hard"]["total"] / total_count * 100) if total_count > 0 else 0
    
    if abs(easy_pct - 30) > 10:
        insights.append(f"⚠️  Easy samples: {easy_pct:.1f}% (target: 30%) - Consider rebalancing dataset")
    if abs(medium_pct - 50) > 10:
        insights.append(f"⚠️  Medium samples: {medium_pct:.1f}% (target: 50%) - Adjust medium difficulty cases")
    if abs(hard_pct - 20) > 10:
        insights.append(f"⚠️  Hard samples: {hard_pct:.1f}% (target: 20%) - Review hard case distribution")
    
    # Performance insights
    if overall_pass_rate < 0.6:
        insights.append("🔴 Low overall pass rate suggests fundamental issues with tool calling")
    elif overall_pass_rate > 0.9:
        insights.append("✅ Excellent pass rate indicates strong tool calling capabilities")
    
    # User acceptance insights
    if user_acceptable_rate < 0.7:
        insights.append("⚠️  Low user acceptance rate indicates interaction quality issues")
    
    # Domain variance insights
    if len(sorted_domains) > 1:
        domain_rates = [stats["pass"] / stats["total"] for _, stats in sorted_domains[:5] if stats["total"] > 0]
        if domain_rates and (max(domain_rates) - min(domain_rates)) > 0.3:
            insights.append("⚠️  High domain performance variance - some domains need targeted improvement")
    
    if not insights:
        insights.append("✅ Overall performance looks good across all measured dimensions")
    
    for insight in insights:
        print(f"  • {insight}")
    
    print(f"\n{'='*100}")
    print(f"END OF COMPREHENSIVE REPORT")
    print(f"{'='*100}\n")


def main():
    parser = argparse.ArgumentParser(description="Evaluate action tool calling")
    parser.add_argument("--input", 
                        default="/path/to/output/post_agent/tao_results_post_step_5_with_obs.jsonl",
                        help="Input JSONL file")
    parser.add_argument("--output", 
                        help="Output JSONL file (default: auto-generated based on input)")
    parser.add_argument("--tolerance", type=int, default=1,
                        help="Maximum number of argument mismatches to consider as pass (default: 1)")
    
    args = parser.parse_args()
    
    input_file = Path(args.input)
    if not input_file.exists():
        print(f"Error: Input file {input_file} does not exist")
        sys.exit(1)
    
    # Generate output filename if not provided
    if args.output:
        output_file = Path(args.output)
    else:
        # Extract model name from input path
        model_name = "GPT_4_1"  # default fallback
        path_parts = input_file.parts
        for part in path_parts:
            if "GPT" in part or "gpt" in part:
                model_name = part
                break
        
        output_dir = Path("/path/to/output/evaluation") / model_name
        output_dir.mkdir(parents=True, exist_ok=True)
        output_file = output_dir / "pass_rate.jsonl"
    
    print(f"Input: {input_file}")
    print(f"Output: {output_file}")
    print(f"Tolerance: {args.tolerance}")
    
    process_jsonl_file(input_file, output_file, args.tolerance)


if __name__ == "__main__":
    main()
