#!/usr/bin/env python3
import argparse
import json
import os
import time
import threading
import traceback
import requests
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed


def load_jsonl(file_path):
    """Load data from a JSONL file."""
    data = []
    with open(file_path, "r", encoding="utf-8") as file:
        for line in file:
            data.append(json.loads(line))
    return data


def new_directory(path):
    """Create directory if it doesn't exist."""
    if path and not os.path.exists(path):
        os.makedirs(path)


# Model name to API model ID mapping
MODEL_MAPPING = {
    "claude-4-5-haiku": "us.anthropic.claude-haiku-4-5-20251001-v1:0",
}


def cloud_api_request(
    prompt,
    model_id,
    api_key,
    max_tokens=4096,
    temperature=0,
    retries=10,
    initial_retry_delay=10,
):
    """
    Make a request to Cloud API with retry logic.

    Args:
        prompt: The prompt string to send
        model_id: The model ID
        api_key: API key for authentication
        max_tokens: Maximum tokens in response
        temperature: Temperature for generation
        retries: Maximum number of retry attempts
        initial_retry_delay: Initial delay in seconds before retry

    Returns:
        str: The model's response text, or error message
    """
    url = f"YOUR_API_ENDPOINT/model/{model_id}/invoke"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    # Build payload based on model type
    if "anthropic" in model_id:
        payload = {
            "anthropic_version": "2023-05-31",
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
    elif "openai" in model_id:
        # GPT-OSS uses different format
        payload = {
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
    else:
        # Default format for other models (Qwen, Llama, etc.)
        payload = {
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }

    retry_delay = initial_retry_delay

    for attempt in range(retries):
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=60)

            if response.status_code == 200:
                result = response.json()

                # Extract content based on model type
                if "anthropic" in model_id:
                    return result["content"][0]["text"]
                elif "openai" in model_id:
                    return result["choices"][0]["message"]["content"]
                else:
                    # Try different response formats
                    if "content" in result:
                        return result["content"][0]["text"]
                    elif "choices" in result:
                        return result["choices"][0]["message"]["content"]
                    else:
                        return str(result)

            # Handle retryable errors
            elif response.status_code in [429, 500, 503]:
                is_retryable = True
                error_message = (
                    f"Retryable error {response.status_code}: {response.text}"
                )
            else:
                # Non-retryable error
                error_message = f"Error {response.status_code}: {response.text}"
                print(f"Non-retryable error on attempt {attempt + 1}: {error_message}")
                return f"Error: {error_message}"

            # Retry logic for retryable errors
            if attempt < retries - 1:
                print(f"Attempt {attempt + 1}/{retries} failed: {error_message}")
                print(f"Retrying in {retry_delay} seconds...")
                time.sleep(retry_delay)
                retry_delay = min(retry_delay * 1.5, 100)  # Cap at 100 seconds 
            else:
                print(f"Max retries reached. Final error: {error_message}")
                return f"Error: Max retries exceeded - {error_message}"

        except requests.exceptions.Timeout:
            error_message = "Request timeout"
            if attempt < retries - 1:
                print(
                    f"Timeout on attempt {attempt + 1}/{retries}. Retrying in {retry_delay} seconds..."
                )
                time.sleep(retry_delay)
                retry_delay = min(retry_delay * 1.5, 100)  # Cap at 100 seconds 
            else:
                print(f"Max retries reached after timeout.")
                return f"Error: {error_message}"

        except Exception as e:
            error_message = f"Unexpected error: {type(e).__name__} - {str(e)}"
            print(f"Error on attempt {attempt + 1}/{retries}: {error_message}")
            traceback.print_exc()

            if attempt < retries - 1:
                print(f"Retrying in {retry_delay} seconds...")
                time.sleep(retry_delay)
                retry_delay = min(retry_delay * 1.5, 100)  # Cap at 100 seconds  
            else:
                print(f"Max retries reached.")
                return f"Error: {error_message}"

    return "Error: Max retries exceeded"


def worker_function(
    task, data_list, output_path, lock, api_key, max_tokens, temperature
):
    """
    Process a single task and write result to output file.

    Args:
        task: Tuple of (prompt, idx, model_id)
        data_list: Original list of data instances
        output_path: Path to output JSONL file
        lock: Threading lock for file writing
        api_key: API key for Cloud API
        max_tokens: Maximum tokens for response
        temperature: Temperature for generation

    Returns:
        Tuple of (idx, success_flag)
    """
    prompt, idx, model_id = task
    current_thread_name = threading.current_thread().name

    print(
        f"Worker {current_thread_name} START processing index {idx} with model {model_id}"
    )

    # Default to error in case of failure
    raw_response = f"Error: Processing failed unexpectedly for index {idx}"
    processed_successfully = False

    try:
        # Make API request
        raw_response = cloud_api_request(
            prompt=prompt,
            model_id=model_id,
            api_key=api_key,
            max_tokens=max_tokens,
            temperature=temperature,
        )

        # Check if response indicates error
        if raw_response.startswith("Error:"):
            print(
                f"Worker {current_thread_name} received error for index {idx}: {raw_response[:100]}"
            )
            processed_successfully = False
        else:
            print(
                f"Worker {current_thread_name} SUCCESS for index {idx}. Response length: {len(raw_response)}"
            )
            processed_successfully = True

    except Exception as e:
        print(f"FATAL ERROR in worker {current_thread_name} for index {idx}: {e}")
        traceback.print_exc()
        raw_response = (
            f"Error: Exception during processing - {type(e).__name__}: {str(e)}"
        )
        processed_successfully = False

    # Write result to file with thread-safe lock
    try:
        with lock:
            with open(output_path, "a", encoding="utf-8") as f:
                row = data_list[idx].copy()
                row["raw_response"] = raw_response
                row["_index"] = idx
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception as write_e:
        print(
            f"CRITICAL ERROR: Worker {current_thread_name} FAILED to write index {idx}: {write_e}"
        )

    return idx, processed_successfully


def final_sort_jsonl_by_index(file_path):
    """
    Sort JSONL file by _index field and remove the _index field.
    """
    all_data = []
    try:
        print(f"Reading and sorting file: {file_path}")
        with open(file_path, "r", encoding="utf-8") as fin:
            for line_num, line in enumerate(fin):
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                    if "_index" not in row:
                        print(
                            f"Warning: Missing '_index' in line {line_num+1}. Skipping."
                        )
                        continue
                    all_data.append(row)
                except json.JSONDecodeError as json_err:
                    print(
                        f"Warning: Failed to decode JSON in line {line_num+1}: {json_err}"
                    )
                    continue

        if not all_data:
            print("Warning: No valid data with '_index' found to sort.")
            return

        # Sort by _index
        all_data.sort(key=lambda x: x["_index"])
        print(f"Successfully read {len(all_data)} records. Sorting complete.")

        # Overwrite file without _index field
        with open(file_path, "w", encoding="utf-8") as fout:
            for row in all_data:
                row.pop("_index", None)
                fout.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"Successfully overwrote {file_path} with sorted data.")

    except FileNotFoundError:
        print(f"Error: File not found for sorting: {file_path}")
    except Exception as sort_err:
        print(f"Error during final sorting: {sort_err}")


def collect_response_from_api(
    prompt_list,
    model_name,
    data_list,
    output_path,
    api_key,
    num_threads=8,
    start_index=0,
    max_tokens=4096,
    temperature=0,
):
    """
    Process prompts concurrently using ThreadPoolExecutor.
    """
    # Get model ID from mapping
    model_id = MODEL_MAPPING.get(model_name)
    if not model_id:
        print(
            f"Error: Unknown model name '{model_name}'. Available models: {list(MODEL_MAPPING.keys())}"
        )
        return

    print(f"Using model: {model_name} -> {model_id}")

    # Validate start_index
    if start_index < 0 or start_index >= len(prompt_list):
        print(f"Warning: start_index {start_index} out of bounds. Setting to 0.")
        start_index = 0

    # Prepare tasks
    tasks = [
        (prompt_list[i], i, model_id) for i in range(start_index, len(prompt_list))
    ]

    if not tasks:
        print("No tasks to process.")
        return

    # Ensure output directory exists
    output_dir = os.path.dirname(output_path)
    if output_dir:
        new_directory(output_dir)

    # Clear output file if starting fresh
    if start_index == 0 and os.path.exists(output_path):
        print(f"Clearing existing output file: {output_path}")
        try:
            open(output_path, "w").close()
        except IOError as e:
            print(f"Error clearing output file: {e}")

    # Thread lock for file writing
    lock = threading.Lock()

    # Process tasks with thread pool
    print(f"Starting processing {len(tasks)} tasks with {num_threads} threads...")
    successful_tasks = 0
    failed_tasks = 0

    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        futures = {
            executor.submit(
                worker_function,
                t,
                data_list,
                output_path,
                lock,
                api_key,
                max_tokens,
                temperature,
            ): t
            for t in tasks
        }

        for future in tqdm(
            as_completed(futures), total=len(futures), desc="Processing prompts"
        ):
            task_info = futures[future]
            task_idx = task_info[1]
            try:
                result_idx, success_flag = future.result()
                if success_flag:
                    successful_tasks += 1
                else:
                    failed_tasks += 1
            except Exception as exc:
                print(f"Task for index {task_idx} generated exception: {exc}")
                failed_tasks += 1

    print(
        f"Processing complete. Successful: {successful_tasks}, Failed: {failed_tasks}"
    )

    # Sort output file
    if successful_tasks + failed_tasks > 0:
        print("Sorting the output file...")
        final_sort_jsonl_by_index(output_path)
    else:
        print("No tasks processed, skipping final sort.")


def call_api_model(messages, model_name="claude-3-5-haiku", temperature=0, max_tokens=4096):
    """
    Simplified wrapper for calling Cloud API with messages format.
    Compatible with reward function usage.

    Args:
        messages: List of message dicts with 'role' and 'content' keys
        model_name: Model name from MODEL_MAPPING
        temperature: Temperature for generation
        max_tokens: Maximum tokens in response

    Returns:
        Tuple of (response_text, None) - None for compatibility with original interface
    """
    # Get API key from environment
    api_key = os.environ.get('API_KEY')
    if not api_key:
        raise ValueError("API_KEY environment variable not set")

    # Get model ID
    model_id = MODEL_MAPPING.get(model_name)
    if not model_id:
        raise ValueError(f"Unknown model name '{model_name}'. Available: {list(MODEL_MAPPING.keys())}")

    # Convert messages to single prompt string
    # Format: "System: ...\n\nUser: ...\n\nAssistant:"
    prompt_parts = []
    for msg in messages:
        role = msg['role'].capitalize()
        content = msg['content']
        prompt_parts.append(f"{role}: {content}")

    prompt = "\n\n".join(prompt_parts)

    # Call Cloud API
    response = cloud_api_request(
        prompt=prompt,
        model_id=model_id,
        api_key=api_key,
        max_tokens=max_tokens,
        temperature=temperature,
    )

    return response, None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Call Cloud API with JSONL input"
    )
    parser.add_argument(
        "--input_path", type=str, required=True, help="Path to input JSONL file"
    )
    parser.add_argument(
        "--output_path", type=str, required=True, help="Path to output JSONL file"
    )
    parser.add_argument(
        "--model_name",
        type=str,
        default="claude-sonnet-4.5",
        help=f"Model name. Available: {list(MODEL_MAPPING.keys())}",
    )
    parser.add_argument("--api_key", type=str, required=True, help="API key")
    parser.add_argument(
        "--num_threads", type=int, default=8, help="Number of concurrent threads"
    )
    parser.add_argument(
        "--start_index", type=int, default=0, help="Starting index for processing"
    )
    parser.add_argument(
        "--limit", type=int, default=None, help="Limit number of prompts to process"
    )
    parser.add_argument(
        "--max_tokens", type=int, default=4096, help="Maximum tokens in response"
    )
    parser.add_argument(
        "--temperature", type=float, default=0, help="Temperature for generation"
    )

    args = parser.parse_args()

    # Load data
    try:
        data_list = load_jsonl(args.input_path)
        if not data_list:
            print(f"Error: Input file {args.input_path} is empty.")
            exit(1)

        prompts = [data["prompt"] for data in data_list]
        print(f"Loaded {len(prompts)} prompts from {args.input_path}")

    except FileNotFoundError:
        print(f"Error: Input file not found: {args.input_path}")
        exit(1)
    except KeyError:
        print(f"Error: 'prompt' field not found in input JSONL")
        exit(1)
    except Exception as load_err:
        print(f"Error loading input file: {load_err}")
        exit(1)

    # Apply limit if specified
    effective_data_list = data_list
    effective_prompts = prompts
    if args.limit is not None and args.limit > 0:
        print(f"Applying limit: processing first {args.limit} prompts.")
        effective_data_list = data_list[: args.limit]
        effective_prompts = prompts[: args.limit]
        if args.start_index >= args.limit:
            print(f"Error: start_index ({args.start_index}) >= limit ({args.limit}).")
            exit(1)

    # Start processing
    collect_response_from_api(
        prompt_list=effective_prompts,
        model_name=args.model_name,
        data_list=effective_data_list,
        output_path=args.output_path,
        api_key=args.api_key,
        num_threads=args.num_threads,
        start_index=args.start_index,
        max_tokens=args.max_tokens,
        temperature=args.temperature,
    )

    print("Script finished.")
