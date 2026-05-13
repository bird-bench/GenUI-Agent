#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Parallel Playwright function generation with ordered output."""
import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
import argparse
import json
from tqdm import tqdm
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import partial
from utils.cloud_api import call_model, Models
import threading
import time


def wrap_up_user_sim_prompt(data, prompt_template):
    """
    Wrap up the prompt with data placeholders for user sim gym task.
    """
    typescript = data.get('typescript', '')
    aria_snapshot = data.get('aria_snapshot', [])
    tool_calling = data.get('original_action_tool_calling', {}).get('tool_calling', {})

    if isinstance(aria_snapshot, list) and len(aria_snapshot) > 0:
        aria_snapshot_text = aria_snapshot[0]
    elif isinstance(aria_snapshot, str):
        aria_snapshot_text = aria_snapshot
    else:
        aria_snapshot_text = str(aria_snapshot)

    tool_calling_str = json.dumps(tool_calling, indent=2)

    prompt = prompt_template.replace('[[tsx_code]]', typescript)
    prompt = prompt.replace('[[aria_snapshot]]', aria_snapshot_text)
    prompt = prompt.replace('[[original_action_tool_calling]]', tool_calling_str)

    return prompt


def extract_playwright_function(response):
    """
    Extract all Python code blocks from the model response using regex patterns.
    """
    result = {}

    python_pattern = r'```python\s*(.*?)```'
    python_matches = re.findall(python_pattern, response, re.DOTALL)

    if python_matches:
        all_python_code = '\n\n'.join(match.strip() for match in python_matches)
        result['playwright_function'] = all_python_code
    else:
        result['playwright_function'] = ''

    return result


def process_single_line_return(data, idx, model, prompt_template, max_retries):
    """
    Process a single line and return the result with its index.
    """
    print(f"============== Processing #{idx} ==============")

    if '_index' not in data:
        data['_index'] = idx

    prompt_string = wrap_up_user_sim_prompt(data, prompt_template)
    print(f"Prompt preview: {prompt_string[:200]}...")

    retry_count = 0
    max_extraction_retries = 3

    while retry_count < max_extraction_retries:
        try:
            response = call_model(
                model=model,
                prompt_content=prompt_string,
                max_retries=max_retries
            )

            extracted = extract_playwright_function(response)

            if extracted['playwright_function'] and extracted['playwright_function'].strip():
                data['playwright_function'] = extracted['playwright_function']
                data['processing_status'] = 'success'
                break
            else:
                retry_count += 1
                print(f"Empty playwright function extracted, retry {retry_count}/{max_extraction_retries}")
                if retry_count >= max_extraction_retries:
                    data['playwright_function'] = ""
                    data['processing_status'] = 'extraction_failed'

        except Exception as e:
            retry_count += 1
            print(f"Error processing prompt #{idx}, retry {retry_count}/{max_extraction_retries}: {str(e)}")
            if retry_count >= max_extraction_retries:
                data['playwright_function'] = ""
                data['processing_status'] = 'error'

    print(f"================ Completed #{idx}: {data.get('processing_status', 'unknown')} ================\n")

    return (idx, data)


_WRITE_LOCK = threading.Lock()


def safe_append_jsonl(path, obj, retries=3, sleep_s=0.1):
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            with _WRITE_LOCK:
                with open(path, 'a', encoding='utf-8') as outfile:
                    outfile.write(json.dumps(obj, ensure_ascii=False) + '\n')
                    outfile.flush()
            return True
        except Exception as e:
            last_err = e
            time.sleep(sleep_s)
    print(f"Error writing result after {retries} attempts: {last_err}")
    return False


def load_and_infer_from_jsonl_parallel_ordered(prompt_path, result_path, model, prompt_template, max_retries=10, num_threads=128):
    """
    Parallel processing with ordered output.

    1. Process lines in parallel
    2. Collect all results with their indices
    3. Sort results by index
    4. Write in order (maintains input-output consistency)
    """
    print(f"Using ordered output mode")
    print(f"Parallel processing: {num_threads} threads")
    print()

    # Load all lines
    with open(prompt_path, 'r', encoding='utf-8') as infile:
        lines = [json.loads(line) for line in infile]

    print(f"Loaded {len(lines)} lines from input file")

    if os.path.exists(result_path):
        print(f"Warning: Output file exists, will overwrite to ensure correct ordering: {result_path}")

    # Create output directory
    os.makedirs(os.path.dirname(result_path), exist_ok=True)

    # Clear output file
    with open(result_path, 'w') as f:
        pass

    print(f"Processing all {len(lines)} items with parallel execution...")
    print()

    # Submit all tasks and collect results
    results = []
    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        # Submit all tasks
        future_to_idx = {
            executor.submit(process_single_line_return, line, idx, model, prompt_template, max_retries): idx
            for idx, line in enumerate(lines)
        }

        # Collect results as they complete
        with tqdm(total=len(lines), desc="Processing") as pbar:
            for future in as_completed(future_to_idx):
                idx = future_to_idx[future]
                try:
                    result = future.result()  # (idx, data)
                    results.append(result)
                    pbar.update(1)
                except Exception as e:
                    print(f"Unexpected error for item #{idx}: {e}")
                    # Still add a placeholder to maintain count
                    results.append((idx, None))
                    pbar.update(1)

    print()
    print("All tasks completed. Now sorting and writing in order...")
    print()

    # Sort results by index
    results.sort(key=lambda x: x[0])

    # Write results in order
    success_count = 0
    failed_count = 0
    for idx, data in results:
        if data is not None:
            safe_append_jsonl(result_path, data)
            if data.get('processing_status') == 'success':
                success_count += 1
            else:
                failed_count += 1
        else:
            failed_count += 1

    print(f"Writing complete!")
    print(f"  Total:   {len(results)}")
    print(f"  Success: {success_count}")
    print(f"  Failed:  {failed_count}")
    print()
    print(f"Output saved to: {result_path}")
    print()
    print("="*80)
    print("Output is in the same order as input.")
    print("="*80)
    print()


def inference():
    parser = argparse.ArgumentParser(description='Playwright function generation with ordered output')
    parser.add_argument('--model', type=str, required=True, help='Model name')
    parser.add_argument('--prompt_path', type=str, required=True, help='Input .jsonl file')
    parser.add_argument('--result_path', type=str, required=True, help='Output .jsonl file')
    parser.add_argument('--num_threads', type=int, default=128, help='Number of threads')
    parser.add_argument('--max_retries', type=int, default=10, help='Max retries for API calls')

    args = parser.parse_args()

    # Import prompt template
    from prompt.user_prompt_api import user_sim_gym as prompt_template

    # Convert model name
    if args.model == "Llama-3.1-70B-Instruct" or args.model == "Qwen2.5-Coder-32B-Instruct" or args.model == "claude-sonnet-4" or args.model == "claude-4-5-haiku":
        model = args.model
    else:
        model = Models[args.model]

    print("="*80)
    print("Playwright Generation: Ordered Output")
    print("="*80)
    print(f"Model:        {model.name if isinstance(model, Models) else model}")
    print(f"Threads:      {args.num_threads}")
    print(f"Input:        {args.prompt_path}")
    print(f"Output:       {args.result_path}")
    print("="*80)
    print()

    load_and_infer_from_jsonl_parallel_ordered(
        args.prompt_path,
        args.result_path,
        model=model,
        prompt_template=prompt_template,
        max_retries=args.max_retries,
        num_threads=args.num_threads
    )


if __name__ == "__main__":
    inference()
