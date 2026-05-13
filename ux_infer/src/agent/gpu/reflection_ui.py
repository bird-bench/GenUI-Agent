#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os  
import sys
# Add the evaluation directory to sys.path (where utils and prompt are located)
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
import argparse  
import json  
from tqdm import tqdm
import re
import asyncio
from concurrent.futures import ThreadPoolExecutor, as_completed  
from functools import partial  
from utils.call_api import call_api_model
from prompt.system_prompt_gpu import reasoning_for_ui, agent_body

def wrap_up_reasoning_for_ui_prompt(data, prompt_template):
    """
    Wrap up the prompt with data placeholders for reflection UI task.
    """
    task = str(data.get('user_task', ''))
    step_num = int(data.get('step_num', 0))
    
    # Handle agent history - same logic as in thought_action.py
    agent_history_data = data.get('agent_history')
    if agent_history_data is None or step_num == 0:
        agent_history = "No Previous History. This is the first step"
    else:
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
    
    # Create chat message format
    chat_message = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": "Please generate your reflection for creating the UI."}
    ]
    
    data['reflection_ui_prompt'] = chat_message
    return data

def gpu_inference_batch(model_engine, prompt_list, max_tokens=2048, temperature=0.2, max_retries=3):
    """Perform batch GPU inference using vLLM via call_api_model.

    Accepts chat_messages (list of dicts with role/content) directly.
    Format: [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}]
    """
    model_name = model_engine

    results = []
    for chat_messages in prompt_list:
        retry_count = 0
        while retry_count < max_retries:
            try:
                content, _ = call_api_model(
                    messages=chat_messages,
                    model_name=model_name,
                    temperature=temperature,
                    max_tokens=max_tokens
                )
                results.append(content)
                break  # Success, exit retry loop

            except Exception as e:
                retry_count += 1
                print(f"Error calling model {model_name}, retry {retry_count}/{max_retries}: {e}")
                if retry_count >= max_retries:
                    print(f"Failed after {max_retries} retries")
                    results.append("")  # Add empty result
                    break

    return results

def gpu_inference(model_engine, prompt_content, max_tokens=2048, temperature=0.2, max_retries=3):
    """Perform single GPU inference using vLLM via call_api_model."""
    results = gpu_inference_batch(model_engine, [prompt_content], max_tokens, temperature, max_retries)
    return results[0] if results else ""

def extract_reflection(response):
    """
    Extract reflection from the model response.

    The model outputs reflection in ```reflection ... ``` code blocks.
    Inside the block, the content may or may not have <think>...</think> tags.

    Observed patterns:
      Pattern A: ```reflection\n<think>\n...\n</think>\n```
      Pattern B: ```reflection\n// ...\n</think>\n```     (missing <think>)
      Pattern C: ```reflection\n// ...\n```               (no think tags)

    Strategy:
      1. Try <think>(.*?)</think> regex (original, handles Pattern A)
      2. Extract content from ```reflection ... ``` code block (handles B & C)
      3. Last resort: strip all fences/tags and take any substantial text
    """
    result = {}
    print(response)

    if not response or not response.strip():
        result['reflection'] = ['']
        print(f"Extracted reflection: {result['reflection']}")
        return result

    # Strategy 1: Original regex -- <think>(.*?)</think>
    reflection_pattern = r'<think>(.*?)</think>'
    reflection_match = re.search(reflection_pattern, response, re.DOTALL)
    if reflection_match:
        content = reflection_match.group(1).strip()
        if content:
            result['reflection'] = [content]
            print(f"Extracted reflection: {result['reflection']}")
            return result

    # Strategy 2: Extract from ```reflection ... ``` code block
    block_content = _extract_reflection_block(response)
    if block_content:
        result['reflection'] = [block_content]
        print(f"Extracted reflection: {result['reflection']}")
        return result

    # Strategy 3: Last resort -- strip fences/tags, take any substantial text
    cleaned = response.strip()
    cleaned = re.sub(r'```\w*\s*', '', cleaned)
    cleaned = re.sub(r'```', '', cleaned)
    cleaned = re.sub(r'</?think>', '', cleaned)
    cleaned = cleaned.strip()
    if len(cleaned) > 50:
        result['reflection'] = [cleaned]
        print(f"Extracted reflection: {result['reflection']}")
        return result

    result['reflection'] = ['']
    print(f"Extracted reflection: {result['reflection']}")
    return result


def _extract_reflection_block(response):
    """
    Extract the content of the first ```reflection ... ``` code block.

    The model sometimes outputs the reflection twice. Two observed layouts:
      Layout 1 (normal):    ```reflection\\ncontent\\n```\\n```reflection\\ncontent\\n```
      Layout 2 (truncated): ```reflection\\ncontent\\n```reflection\\ncontent(no closing)

    In Layout 2, the closing ``` of the first block is fused with the opening
    ```reflection of the second block. In both layouts, the FIRST ``` found
    after the opening marker is the correct closing position.
    """
    marker = '```reflection'
    start_pos = response.find(marker)
    if start_pos == -1:
        return None

    content_start = start_pos + len(marker)
    remainder = response[content_start:]

    # Find the closing ``` (first occurrence is always the correct one)
    close_pos = remainder.find('```')
    if close_pos != -1:
        content = remainder[:close_pos]
    else:
        # No closing ``` -- truncated response, take everything
        content = remainder

    # Clean up
    content = content.replace('<think>', '').replace('</think>', '')
    content = content.strip()

    # Remove leading // comment prefix
    if content.startswith('//'):
        first_newline = content.find('\n')
        if first_newline == -1:
            content = content[2:].strip()
        else:
            first_line = content[:first_newline].strip()
            if first_line in ['//', '// Reflection:', '// Reflection']:
                content = content[first_newline + 1:].strip()
            else:
                content = content[2:].strip()

    return content if content else None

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

def process_single_line(data, idx, model_engine, prompt_template, max_retries, result_path):
    """
    Process a single line and immediately write to output file.
    Process all records regardless of terminate flag.
    """
    # Wrap up the prompt
    prompt_data = wrap_up_reasoning_for_ui_prompt(data.copy(), prompt_template)
    chat_message = prompt_data.get('reflection_ui_prompt', [])

    retry_count = 0
    max_extraction_retries = 3

    while retry_count < max_extraction_retries:
        try:
            response = gpu_inference(model_engine, chat_message, max_retries=max_retries)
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
    
    # Write immediately to output file
    try:
        with open(result_path, 'a', encoding='utf-8') as outfile:
            outfile.write(json.dumps(data, ensure_ascii=False) + '\n')
            outfile.flush()  # Ensure data is written to disk
        print(f"================ Completed and saved #{idx}: ================")    
        print(f"Status: {data.get('processing_status', 'unknown')}")
        if data.get('processing_status') == 'success':
            print(f"Reflection: {data.get('reflection', [''])[0][:100]}...")
        print(f"================ Finished #{idx} ================\n")  
        return True
    except Exception as e:
        print(f"Error writing result #{idx} to file: {e}")
        return False

def load_and_infer_from_jsonl_batch(prompt_path, result_path, model_engine, prompt_template, max_retries=10, batch_size=128):
    """
    Load data and process in batches using GPU inference.

    Collects all results, sorts by index, then writes in order.
    This ensures output matches input order, preventing misalignment issues.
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
    print(f"Using batch size: {batch_size}")

    # Collect all results before writing
    all_results = []

    # Process in batches
    for batch_start in tqdm(range(0, len(remaining_lines), batch_size), desc="Processing batches"):
        batch_end = min(batch_start + batch_size, len(remaining_lines))
        batch_data = remaining_lines[batch_start:batch_end]

        # Prepare prompts for this batch
        batch_prompts = []
        batch_indices = []
        batch_original_data = []

        for line, idx in batch_data:
            # Wrap up the prompt
            prompt_data = wrap_up_reasoning_for_ui_prompt(line.copy(), prompt_template)
            chat_message = prompt_data.get('reflection_ui_prompt', [])

            batch_prompts.append(chat_message)
            batch_indices.append(idx)
            batch_original_data.append(line)

        if not batch_prompts:
            continue

        # Run batch inference
        try:
            batch_responses = gpu_inference_batch(model_engine, batch_prompts, max_retries=max_retries)

            # Process responses for this batch
            for i, (response, idx, original_data) in enumerate(zip(batch_responses, batch_indices, batch_original_data)):
                try:
                    print(f"Processing response for #{idx}")
                    print(f"response: {response}")

                    # Extract reflection from response
                    extracted = extract_reflection(response)

                    # Check if extraction was successful (reflection should not be empty)
                    if extracted['reflection'] and extracted['reflection'][0].strip():
                        # Only update reflection and processing_status
                        original_data['reflection'] = extracted['reflection']
                        original_data['processing_status'] = 'success'
                    else:
                        print(f"Empty reflection extracted for #{idx}")
                        original_data['reflection'] = ['']
                        original_data['processing_status'] = 'extraction_failed'

                except Exception as e:
                    print(f"Error processing response for #{idx}: {str(e)}")
                    original_data['reflection'] = ['']
                    original_data['processing_status'] = 'error'

                # Reset terminate_flag to 0 for all records after processing
                original_data['terminate_flag'] = 0

                all_results.append((idx, original_data))
                print(f"================ Completed #{idx} ================")
                print(f"Status: {original_data.get('processing_status', 'unknown')}")
                if original_data.get('processing_status') == 'success':
                    print(f"Reflection: {original_data.get('reflection', [''])[0][:100]}...")
                print(f"================ Finished #{idx} ================\n")

        except Exception as e:
            print(f"Batch inference failed: {str(e)}")
            # Handle failed batch by marking all items as errors
            for j, (_, idx, original_data) in enumerate(zip(batch_prompts, batch_indices, batch_original_data)):
                original_data['reflection'] = ['']
                original_data['processing_status'] = 'error'
                original_data['terminate_flag'] = 0

                all_results.append((idx, original_data))

    print(f"\nAll batches completed. Sorting and writing results in order...")

    # Sort results by index to maintain input order
    all_results.sort(key=lambda x: x[0])

    # Write results in order
    completed_count = 0
    failed_count = 0

    for idx, data in all_results:
        try:
            with open(result_path, 'a', encoding='utf-8') as outfile:
                outfile.write(json.dumps(data, ensure_ascii=False) + '\n')
                outfile.flush()
            if data.get('processing_status') == 'success':
                completed_count += 1
            else:
                failed_count += 1
        except Exception as e:
            print(f"Error writing result #{idx} to file: {e}")
            failed_count += 1

    print(f"\nProcessing complete!")
    print(f"  Successfully processed: {completed_count}/{len(remaining_lines)}")
    print(f"  Failed: {failed_count}/{len(remaining_lines)}")
    print(f"  Output written in correct order (matches input order)")

def load_and_infer_from_jsonl_parallel(prompt_path, result_path, model_engine, prompt_template, max_retries=10, num_threads=5):
    """
    Load prompts from a .jsonl file, get responses using GPU inference.

    Collects all results, sorts by index, then writes in order.
    This ensures output matches input order, preventing misalignment issues.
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

    def process_single_line_return(line, idx, model_engine, prompt_template, max_retries):
        """Process a single line and return (idx, data, success) instead of writing."""
        # Wrap up the prompt
        prompt_data = wrap_up_reasoning_for_ui_prompt(line.copy(), prompt_template)
        chat_message = prompt_data.get('reflection_ui_prompt', [])

        retry_count = 0
        max_extraction_retries = 3

        while retry_count < max_extraction_retries:
            try:
                response = gpu_inference(model_engine, chat_message, max_retries=max_retries)
                print(f"response: {response}")

                # Extract reflection from response
                extracted = extract_reflection(response)

                # Check if extraction was successful (reflection should not be empty)
                if extracted['reflection'] and extracted['reflection'][0].strip():
                    # Only update reflection and processing_status
                    line['reflection'] = extracted['reflection']
                    line['processing_status'] = 'success'
                    break
                else:
                    retry_count += 1
                    print(f"Empty reflection extracted, retry {retry_count}/{max_extraction_retries}")
                    if retry_count >= max_extraction_retries:
                        line['reflection'] = ['']
                        line['processing_status'] = 'extraction_failed'

            except Exception as e:
                retry_count += 1
                print(f"Error processing prompt #{idx}, retry {retry_count}/{max_extraction_retries}: {str(e)}")
                if retry_count >= max_extraction_retries:
                    line['reflection'] = ['']
                    line['processing_status'] = 'error'

        # Reset terminate_flag to 0 for all records after processing
        line['terminate_flag'] = 0

        success = line.get('processing_status') == 'success'
        return (idx, line, success)

    # Collect all results before writing
    all_results = []

    # Process with parallel execution
    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        # Submit tasks using the return-based function
        future_to_idx = {
            executor.submit(process_single_line_return, line, idx, model_engine, prompt_template, max_retries): idx
            for line, idx in remaining_lines
        }

        # Collect completed tasks with progress bar
        with tqdm(total=len(remaining_lines), desc="Processing") as pbar:
            for future in as_completed(future_to_idx):  # Still random order, but we collect first
                idx = future_to_idx[future]
                try:
                    result = future.result()  # Returns (idx, data, success)
                    all_results.append(result)
                    pbar.update(1)
                except Exception as e:
                    print(f"Unexpected error for item #{idx}: {e}")
                    # Still append placeholder to maintain count
                    all_results.append((idx, None, False))
                    pbar.update(1)

    print(f"\nAll tasks completed. Sorting and writing results in order...")

    # Sort results by index to maintain input order
    all_results.sort(key=lambda x: x[0])

    # Write results in order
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

    print(f"\nProcessing complete!")
    print(f"  Successfully processed: {completed_count}/{len(remaining_lines)}")
    print(f"  Failed: {failed_count}/{len(remaining_lines)}")
    print(f"  Output written in correct order (matches input order)")

def inference():  
    parser = argparse.ArgumentParser(description='GPU inference with vLLM for reflection UI generation.')  
    parser.add_argument('--model_path', type=str, default="Qwen/Qwen2.5-Coder-7B-Instruct", help='Path to the model or model identifier.')  
    parser.add_argument('--prompt_path', type=str, required=True, help='Path to the input .jsonl file containing prompts.')  
    parser.add_argument('--result_path', type=str, required=True, help='Path where the output .jsonl file with results will be saved.')  
    parser.add_argument('--batch_size', type=int, default=128, help='Batch size for GPU inference')
    parser.add_argument('--num_threads', type=int, default=5, help='Number of threads for parallel processing (ignored when using batch processing)')
    parser.add_argument('--max_retries', type=int, default=10, help='Maximum number of retries for inference calls')
    parser.add_argument('--restart', action='store_true', help='Delete existing output file and start fresh')
    parser.add_argument('--tp_size', type=int, default=1, help='Tensor parallelism size (for reference, handled by vLLM deployment)')
    parser.add_argument('--trust_remote_code', action='store_true', help='Trust remote code when loading model (for reference, handled by vLLM deployment)')
    parser.add_argument('--quantization', type=str, default=None, help='Quantization method (for reference, handled by vLLM deployment)')
    parser.add_argument('--max_tokens', type=int, default=2048, help='Maximum number of tokens to generate')
    parser.add_argument('--temperature', type=float, default=0.2, help='Temperature for sampling')
    parser.add_argument('--use_batch', action='store_true', default=True, help='Use batch processing instead of parallel threading')
    
    args = parser.parse_args()  
    
    # Handle restart option
    if args.restart and os.path.exists(args.result_path):
        print(f"Deleting existing output file: {args.result_path}")
        os.remove(args.result_path)
    
    # Create output directory if it doesn't exist
    os.makedirs(os.path.dirname(args.result_path), exist_ok=True)
    
    # Use model name directly (vLLM should already be deployed via vllm_deployment.sh)
    # Extract model name from path (e.g., "Meta-Llama-3.1-70B-Instruct" or "Qwen2.5-Coder-32B-Instruct")
    model_engine = os.path.basename(args.model_path)
    print(f"Using vLLM deployed model: {model_engine}")
    
    print(f"Using model: {args.model_path}")
    print(f"Batch size: {args.batch_size}")
    print(f"Use batch processing: {args.use_batch}")
    print(f"Input file: {args.prompt_path}")
    print(f"Output file: {args.result_path}")
    
    if args.use_batch:
        load_and_infer_from_jsonl_batch(
            args.prompt_path, 
            args.result_path, 
            model_engine=model_engine,
            prompt_template=reasoning_for_ui,
            max_retries=args.max_retries, 
            batch_size=args.batch_size
        )
    else:
        load_and_infer_from_jsonl_parallel(
            args.prompt_path, 
            args.result_path, 
            model_engine=model_engine,
            prompt_template=reasoning_for_ui,
            max_retries=args.max_retries, 
            num_threads=args.num_threads
        )

if __name__ == "__main__":  
    inference()