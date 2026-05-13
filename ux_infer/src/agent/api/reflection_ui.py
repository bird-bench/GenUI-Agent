#!/usr/bin/env python
# -*- coding: utf-8 -*-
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


def wrap_up_reasoning_for_ui_prompt(data, prompt_template):
    """
    Wrap up the prompt with data placeholders for reflection UI task.
    """
    task = str(data.get('user_task', ''))
    step_num = int(data.get('step_num', 0))
    
    # Handle agent history - same logic as lines 77-99 in thought_action.py
    agent_history_data = data.get('agent_history')
    if agent_history_data is None or step_num == 0:
        agent_history = "No Previous History. This is the first step"
    else:
        # Import agent_body template
        from prompt.system_prompt_api import agent_body
        
        # Process agent history list
        history_parts = []
        for history_item in agent_history_data:
            filled_body = agent_body.replace('[[step_num]]', str(history_item.get('step_num', '')))
            filled_body = filled_body.replace('[[thought]]', str(history_item.get('thought', '')))
            filled_body = filled_body.replace('[[action]]', str(history_item.get('action', '')))
            filled_body = filled_body.replace('[[observation]]', str(history_item.get('observation', '')))
            history_parts.append(filled_body)
        
        agent_history = '\n\n'.join(history_parts)
        print(f"Agent history for step {step_num}:\n{agent_history}")
    
    # Fill the prompt template
    prompt = prompt_template.replace('[[task]]', task)
    prompt = prompt.replace('[[agent_history]]', agent_history)
    
    data['reflection_ui_prompt'] = prompt
    return data


def extract_reflection(response):
    """
    Extract reflection from the model response using regex patterns.
    """
    result = {}
    print(response)
    
    # Extract reflection using regex - looking for content within <think></think> tags
    reflection_pattern = r'<think>(.*?)</think>'
    reflection_match = re.search(reflection_pattern, response, re.DOTALL)
    if reflection_match:
        result['reflection'] = [reflection_match.group(1).strip()]
    else:
        result['reflection'] = ['']
    
    print(f"Extracted reflection: {result['reflection']}")
    return result


def get_completed_indices(result_path):
    """
    Get the list of indices that have already been processed successfully by checking processing_status.
    """
    completed_indices = set()
    if os.path.exists(result_path):
        try:
            with open(result_path, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f):
                    if line.strip():
                        try:
                            data = json.loads(line)
                            # Only consider it completed if it has successful processing status
                            if data.get('processing_status') == 'success':
                                completed_indices.add(line_num)
                        except json.JSONDecodeError:
                            print(f"Warning: Skipping malformed line {line_num + 1} in existing output file")
                            continue
        except Exception as e:
            print(f"Warning: Could not read existing output file: {e}")
    return completed_indices


def process_single_line_return(data, idx, model, prompt_template, max_retries):
    """
    Process a single line and return (idx, data, success) instead of writing.
    Results are collected, sorted by index, and written in order by the caller.
    """
    # Wrap up the prompt
    prompt_data = wrap_up_reasoning_for_ui_prompt(data.copy(), prompt_template)
    prompt_string = prompt_data.get('reflection_ui_prompt', '')

    retry_count = 0
    max_extraction_retries = 3

    while retry_count < max_extraction_retries:
        try:
            response = call_model(model=model, prompt_content=prompt_string, max_retries=max_retries)
            print(f"response: {response}")

            # Extract reflection from response
            extracted = extract_reflection(response)

            # Check if extraction was successful (reflection should not be empty)
            if extracted['reflection'] and extracted['reflection'][0].strip():
                # Only update reflection and processing_status
                data['reflection'] = extracted['reflection']
                data['processing_status'] = 'success'
                break
            else:
                retry_count += 1
                print(f"Empty reflection extracted, retry {retry_count}/{max_extraction_retries}")
                if retry_count >= max_extraction_retries:
                    data['reflection'] = ['']
                    data['processing_status'] = 'extraction_failed'

        except Exception as e:
            retry_count += 1
            print(f"Error processing prompt #{idx}, retry {retry_count}/{max_extraction_retries}: {str(e)}")
            if retry_count >= max_extraction_retries:
                data['reflection'] = ['']
                data['processing_status'] = 'error'

    # Reset terminate_flag to 0 for all records after processing
    data['terminate_flag'] = 0

    success = data.get('processing_status') == 'success'
    return (idx, data, success)


def load_and_infer_from_jsonl_parallel(prompt_path, result_path, model, prompt_template, max_retries=10, num_threads=5):
    """
    Load prompts from a .jsonl file, get responses in parallel.
    Collects all results, sorts by index, then writes in order.
    """

    # Check what has already been completed
    completed_indices = get_completed_indices(result_path)
    print(f"Found {len(completed_indices)} already completed items")

    # Load all lines and filter out completed ones
    with open(prompt_path, 'r', encoding='utf-8') as infile:
        lines = [json.loads(line) for line in infile]

    # Filter to only unprocessed lines
    remaining_lines = [(line, idx) for idx, line in enumerate(lines) if idx not in completed_indices]

    if not remaining_lines:
        print("All lines have already been processed!")
        return

    print(f"Processing {len(remaining_lines)} remaining items out of {len(lines)} total")

    all_results = []

    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        future_to_idx = {
            executor.submit(process_single_line_return, line, idx, model, prompt_template, max_retries): idx
            for line, idx in remaining_lines
        }

        with tqdm(total=len(remaining_lines), desc="Processing") as pbar:
            for future in as_completed(future_to_idx):
                idx = future_to_idx[future]
                try:
                    result = future.result()
                    all_results.append(result)
                    pbar.update(1)
                except Exception as e:
                    print(f"Unexpected error for item #{idx}: {e}")
                    all_results.append((idx, None, False))
                    pbar.update(1)

    # Sort results by index to maintain input order
    all_results.sort(key=lambda x: x[0])

    completed_count = 0
    failed_count = 0

    for idx, data, success in all_results:
        if data is not None:
            try:
                with open(result_path, 'a', encoding='utf-8') as outfile:
                    outfile.write(json.dumps(data, ensure_ascii=False) + '\n')
                    outfile.flush()
                if success:
                    completed_count += 1
                else:
                    failed_count += 1
            except Exception as e:
                print(f"Error writing result #{idx} to file: {e}")
                failed_count += 1
        else:
            failed_count += 1

    print(f"Processing complete! Successfully processed: {completed_count}/{len(remaining_lines)}, Failed: {failed_count}") 

  
def inference():  
    parser = argparse.ArgumentParser(description='Call TRAPI with specified parameters and configurations for reflection UI.')  
    parser.add_argument('--model', type=str, required=True, choices=list(Models.__members__.keys()), help='Model name to use for the API call.')  
    parser.add_argument('--prompt_path', type=str, required=True, help='Path to the input .jsonl file containing prompts.')  
    parser.add_argument('--result_path', type=str, required=True, help='Path where the output .jsonl file with results will be saved.')  
    parser.add_argument('--num_threads', type=int, default=5, help='Number of threads for parallel processing')
    parser.add_argument('--max_retries', type=int, default=10, help='Maximum number of retries for API calls')
    parser.add_argument('--restart', action='store_true', help='Delete existing output file and start fresh')
    
    args = parser.parse_args()  
    
    # Handle restart option
    if args.restart and os.path.exists(args.result_path):
        print(f"Deleting existing output file: {args.result_path}")
        os.remove(args.result_path)
    
    # Create output directory if it doesn't exist
    os.makedirs(os.path.dirname(args.result_path), exist_ok=True)
    
    # Import the prompt template for reflection UI
    from prompt.system_prompt_api import reasoning_for_ui as prompt_template
    
    # Convert string model name to Models enum
    model = Models[args.model]
    
    print(f"Using model: {model.name}")
    print(f"Number of threads: {args.num_threads}")
    print(f"Input file: {args.prompt_path}")
    print(f"Output file: {args.result_path}")
    
    load_and_infer_from_jsonl_parallel(
        args.prompt_path, 
        args.result_path, 
        model=model, 
        prompt_template=prompt_template, 
        max_retries=args.max_retries, 
        num_threads=args.num_threads
    )

  
if __name__ == "__main__":  
    inference()  
