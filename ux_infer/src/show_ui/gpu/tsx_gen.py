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
import importlib.util
from concurrent.futures import ThreadPoolExecutor, as_completed  
from functools import partial  
from utils.call_api import call_api_model
from prompt.system_prompt_gpu import generation_mui as prompt_template

def gpu_inference_batch(model_engine, prompt_list, max_tokens=8192, temperature=0.0, max_retries=3):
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

def gpu_inference(model_engine, prompt_content, max_tokens=8192, temperature=0.2, max_retries=3):
    """Perform single GPU inference using vLLM via call_api_model."""
    results = gpu_inference_batch(model_engine, [prompt_content], max_tokens, temperature, max_retries)
    return results[0] if results else ""

def wrap_up_tsx_gen_prompt(data, prompt_template):
    """
    Wrap up the prompt with data placeholders for TSX generation task.
    """
    # Fill task from user_task
    task = str(data.get('user_task', ''))
    
    # Handle agent history - similar structure to GPU thought_action.py
    agent_history_data = data.get('agent_history')
    if agent_history_data is None:
        agent_history = "No Previous History."
    else:
        # Import agent_body template from GPU prompts
        from prompt.system_prompt_gpu import agent_body
        
        # Process agent history list
        history_parts = []
        for history_item in agent_history_data:
            filled_body = agent_body.replace('[[step_num]]', str(history_item.get('step_num', '')))
            filled_body = filled_body.replace('[[thought]]', str(history_item.get('thought', '')))
            filled_body = filled_body.replace('[[action]]', str(history_item.get('action', '')))
            filled_body = filled_body.replace('[[observation]]', str(history_item.get('observation', '')))
            history_parts.append(filled_body)
        
        agent_history = '\n\n'.join(history_parts)
        print(f"Agent history for TSX generation:\n{agent_history}")
    
    # Fill reasoning_for_ui from reflection
    reflection_data = data.get('reflection', [''])
    if isinstance(reflection_data, list) and len(reflection_data) > 0:
        reasoning_for_ui = str(reflection_data[0])
    else:
        reasoning_for_ui = str(reflection_data) if reflection_data else ''
    
    # Fill the prompt template
    prompt = prompt_template.replace('[[task]]', task)
    prompt = prompt.replace('[[agent_history]]', agent_history)
    prompt = prompt.replace('[[reasoning_for_ui]]', reasoning_for_ui)
    
    # Create message format for GPU
    chat_message = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": "Please generate the TSX component based on the requirements above."}
    ]
    
    data['tsx_gen_prompt'] = chat_message
    print(f"Generated TSX prompt (first 200 chars): {str(chat_message)[:200]}...")
    return data

def extract_typescript(response):
    """
    Extract typescript code from the model response using regex patterns.
    """
    result = {}
    print(response)
    
    # Extract typescript code using regex for ```tsx blocks
    typescript_pattern = r'```tsx\s*(.*?)\s*```'
    typescript_match = re.search(typescript_pattern, response, re.DOTALL)
    if typescript_match:
        result['typescript'] = typescript_match.group(1).strip()
    else:
        # Fallback: look for any code blocks
        code_pattern = r'```\s*(.*?)\s*```'
        code_match = re.search(code_pattern, response, re.DOTALL)
        if code_match:
            result['typescript'] = code_match.group(1).strip()
        else:
            result['typescript'] = ''
    
    print(f"Extracted typescript: {result['typescript'][:200]}..." if len(result['typescript']) > 200 else f"Extracted typescript: {result['typescript']}")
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

def process_single_line(data, idx, model_engine, max_retries, result_path):
    """
    Process a single line and immediately write to output file.
    """
    # Wrap up the prompt
    prompt_data = wrap_up_tsx_gen_prompt(data.copy(), prompt_template)
    chat_message = prompt_data.get('tsx_gen_prompt', [])

    retry_count = 0
    max_extraction_retries = 3

    while retry_count < max_extraction_retries:
        try:
            response = gpu_inference(model_engine, chat_message, max_retries=max_retries)
            print(f"response: {response}")
            
            # Extract typescript from response
            extracted = extract_typescript(response)
            
            # Check if extraction was successful (typescript should not be empty)
            if extracted['typescript'] and extracted['typescript'].strip():
                # Only update typescript and processing_status
                data['typescript'] = extracted['typescript']
                data['processing_status'] = 'success'
                break
            else:
                retry_count += 1
                print(f"Empty typescript extracted, retry {retry_count}/{max_extraction_retries}")
                if retry_count >= max_extraction_retries:
                    data['typescript'] = ""
                    data['processing_status'] = 'extraction_failed'
                    
        except Exception as e:    
            retry_count += 1
            print(f"Error processing prompt #{idx}, retry {retry_count}/{max_extraction_retries}: {str(e)}")
            if retry_count >= max_extraction_retries:
                data['typescript'] = ""
                data['processing_status'] = 'error'
    
    # Write immediately to output file
    try:
        with open(result_path, 'a', encoding='utf-8') as outfile:
            outfile.write(json.dumps(data, ensure_ascii=False) + '\n')
            outfile.flush()  # Ensure data is written to disk
        print(f"================ Completed and saved #{idx}: ================")    
        print(f"Status: {data.get('processing_status', 'unknown')}")
        if data.get('processing_status') == 'success':
            print(f"TypeScript: {data.get('typescript', '')[:200]}...")  # Print first 200 chars of typescript
        print(f"================ Finished #{idx} ================\n")  
        return True
    except Exception as e:
        print(f"Error writing result #{idx} to file: {e}")
        return False

def load_and_infer_from_jsonl_batch(prompt_path, result_path, model_engine, max_retries=10, batch_size=128):
    """Load data and process in batches using GPU inference."""
    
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
            prompt_data = wrap_up_tsx_gen_prompt(line.copy(), prompt_template)
            chat_message = prompt_data.get('tsx_gen_prompt', [])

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

                    # Extract typescript from response
                    extracted = extract_typescript(response)

                    # Check if extraction was successful (typescript should not be empty)
                    if extracted['typescript'] and extracted['typescript'].strip():
                        # Only update typescript and processing_status
                        original_data['typescript'] = extracted['typescript']
                        original_data['processing_status'] = 'success'
                    else:
                        print(f"Empty typescript extracted for #{idx}")
                        original_data['typescript'] = ""
                        original_data['processing_status'] = 'extraction_failed'

                except Exception as e:
                    print(f"Error processing response for #{idx}: {str(e)}")
                    original_data['typescript'] = ""
                    original_data['processing_status'] = 'error'

                all_results.append((idx, original_data))
                print(f"================ Completed #{idx} ================")
                print(f"Status: {original_data.get('processing_status', 'unknown')}")
                if original_data.get('processing_status') == 'success':
                    print(f"TypeScript: {original_data.get('typescript', '')[:200]}...")
                print(f"================ Finished #{idx} ================\n")

        except Exception as e:
            print(f"Batch inference failed: {str(e)}")
            # Handle failed batch by marking all items as errors
            for j, (_, idx, original_data) in enumerate(zip(batch_prompts, batch_indices, batch_original_data)):
                original_data['typescript'] = ""
                original_data['processing_status'] = 'error'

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

# Keep the old function for backward compatibility but redirect to batch processing
def load_and_infer_from_jsonl_parallel(prompt_path, result_path, model_engine, max_retries=10, num_threads=5):
    """Wrapper for backward compatibility - redirects to batch processing."""
    print(f"Note: Using batch processing instead of threading for GPU inference")
    print(f"num_threads parameter ({num_threads}) is ignored for GPU inference")
    # Use a default batch size if not specified
    batch_size = 32  # Conservative default
    load_and_infer_from_jsonl_batch(prompt_path, result_path, model_engine, max_retries, batch_size)

def inference():  
    parser = argparse.ArgumentParser(description='GPU inference with vLLM for TSX generation.')  
    parser.add_argument('--model_path', type=str, default="Qwen/Qwen2.5-Coder-7B-Instruct", help='Path to the model or model identifier.')  
    parser.add_argument('--prompt_path', type=str, required=True, help='Path to the input .jsonl file containing prompts.')  
    parser.add_argument('--result_path', type=str, required=True, help='Path where the output .jsonl file with results will be saved.')  
    parser.add_argument('--batch_size', type=int, default=128, help='Batch size for GPU inference')
    parser.add_argument('--max_retries', type=int, default=10, help='Maximum number of retries for inference calls')
    parser.add_argument('--restart', action='store_true', help='Delete existing output file and start fresh')
    parser.add_argument('--tp_size', type=int, default=1, help='Tensor parallelism size (for reference, handled by vLLM deployment)')
    parser.add_argument('--trust_remote_code', action='store_true', help='Trust remote code when loading model (for reference, handled by vLLM deployment)')
    parser.add_argument('--quantization', type=str, default=None, help='Quantization method (for reference, handled by vLLM deployment)')
    parser.add_argument('--max_tokens', type=int, default=8192, help='Maximum number of tokens to generate')
    parser.add_argument('--temperature', type=float, default=0.2, help='Temperature for sampling')
    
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
    print(f"Input file: {args.prompt_path}")
    print(f"Output file: {args.result_path}")
    
    load_and_infer_from_jsonl_batch(
        args.prompt_path, 
        args.result_path, 
        model_engine=model_engine,
        max_retries=args.max_retries, 
        batch_size=args.batch_size
    )

  
if __name__ == "__main__":  
    inference()