#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os
import sys

# Add the evaluation directory to sys.path (where utils and prompt are located)
sys.path.append(
    os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    )
)
import argparse
import json
from tqdm import tqdm
import re
from utils.call_api import call_api_model
from prompt.system_prompt_gpu import (
    tool_thought_action_system,
    tool_thought_action_user,
    agent_body,
)


def convert_chat_to_text(chat_messages):
    """Convert chat messages to a single text prompt for vLLM."""
    text_parts = []
    for message in chat_messages:
        role = message["role"]
        content = message["content"]
        if role == "system":
            text_parts.append(f"System: {content}")
        elif role == "user":
            text_parts.append(f"User: {content}")
        elif role == "assistant":
            text_parts.append(f"Assistant: {content}")

    return "\n".join(text_parts) + "\nAssistant:"


def create_chat_message_from_data(
    input_data, domain_db_path, db_type, show_action=True
):
    """Create proper chat message format like in SFT inference script."""
    # Get the system prompt template
    system_prompt_template = tool_thought_action_system

    # Extract required fields for system prompt replacement
    user_task = input_data.get("user_task", "")
    agent_history = input_data.get("agent_history", [])

    # Calculate step number
    step_num = 1
    if agent_history:
        max_step = 0
        for entry in agent_history:
            if isinstance(entry, dict):
                if "step_num" in entry:
                    try:
                        step = int(entry["step_num"])
                        max_step = max(max_step, step)
                    except (ValueError, TypeError):
                        pass
        step_num = max_step + 1 if max_step > 0 else 1

    # Extract tool schemas from query_tool field and format as specified
    tool_sets = []
    if "query_tool" in input_data:
        for tool in input_data["query_tool"]:
            if "tool_schema" in tool:
                schema = tool["tool_schema"]
                tool_sets.append(str(schema))

    # Extract tool schemas from action_tool_candidates field - add them directly
    if show_action and "action_tool_candidates" in input_data:
        for tool in input_data["action_tool_candidates"]:
            tool_sets.append(str(tool))

    # Add the fixed get_user_details tool
    get_user_details_tool, _ = generate_get_user_details_tool()
    tool_sets.append(str(get_user_details_tool))

    tool_sets_str = "\n".join(tool_sets)

    # Get domain-specific database record
    current_domain = input_data.get("domain", "")

    if db_type == "schema" and current_domain:
        schema_data = load_domain_schema(domain_db_path, current_domain)
        domain_db_str = str(schema_data)
    elif db_type == "content" and current_domain:
        content_data = load_domain_content(domain_db_path, current_domain)
        domain_db_str = str(content_data)
    else:
        domain_db_str = "[{}...]"

    # Handle agent history formatting
    if agent_history and step_num > 1:
        history_parts = []
        for history_item in agent_history:
            filled_body = agent_body.replace(
                "[[step_num]]", str(history_item.get("step_num", ""))
            )
            filled_body = filled_body.replace(
                "[[thought]]", str(history_item.get("thought", ""))
            )
            filled_body = filled_body.replace(
                "[[action]]", str(history_item.get("action", ""))
            )
            filled_body = filled_body.replace(
                "[[observation]]", str(history_item.get("observation", ""))
            )
            history_parts.append(filled_body)

        agent_history_str = "\n\n".join(history_parts)
    else:
        agent_history_str = "No Previous History. This is the first step"

    # Create replacement mapping for system prompt
    replacements = {
        "[[tool_sets]]": tool_sets_str,
        "[[step_num]]": str(step_num),
        "[[domain_db]]": domain_db_str,
        "[[user_id]]": str(input_data.get("user_id", "Not Provided")),
        "[[agent_history]]": agent_history_str,
    }

    # Apply replacements to system prompt template
    system_prompt = system_prompt_template
    for placeholder, value in replacements.items():
        system_prompt = system_prompt.replace(placeholder, value)

    # Create user prompt with task
    user_prompt = tool_thought_action_user.replace("[[task]]", user_task)

    # Create chat message
    chat_message = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    return chat_message, step_num


def gpu_inference_batch(
    model_engine, prompt_list, max_tokens=2048, temperature=0.2, max_retries=3
):
    """Perform batch GPU inference using vLLM via call_api_model."""
    model_name = model_engine
    
    results = []
    for prompt_text in prompt_list:
        retry_count = 0
        while retry_count < max_retries:
            try:
                # Create messages format for call_api_model
                messages = [{"role": "user", "content": prompt_text}]
                
                # Call vLLM deployed model
                content, _ = call_api_model(
                    messages=messages,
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


def gpu_inference(
    model_engine, prompt_content, max_tokens=2048, temperature=0.2, max_retries=3
):
    """Perform single GPU inference using vLLM via call_api_model."""
    results = gpu_inference_batch(
        model_engine, [prompt_content], max_tokens, temperature, max_retries
    )
    return results[0] if results else ""


def generate_get_user_details_tool():
    """Generate the get_user_details tool string and schema."""
    # Tool schema without arguments to prevent users from accessing other users' data
    tool_schema = {
        "type": "function",
        "function": {
            "name": "get_user_details",
            "description": "Get details of the current user. This function automatically uses the current user's ID and returns their information.",
            "arguments": {"type": "object", "properties": {}, "required": []},
        },
    }

    # Tool string representation
    tool_string = str(tool_schema)

    return tool_string, tool_schema


def load_domain_schema(domain_db_path, target_domain):
    """Load domain schema for a specific domain from the database file."""
    try:
        with open(domain_db_path, "r") as f:
            for line in f:
                line = line.strip()
                if line:
                    record = json.loads(line)
                    if record.get("domain") == target_domain:
                        schema_data = record.get("normalized_schema", {})
                        # Remove domain field from schema
                        if "domain" in schema_data:
                            schema_data = schema_data.copy()
                            schema_data.pop("domain", None)
                        return schema_data
    except Exception as e:
        print(f"Error loading domain schema: {e}")
    return {}


def load_domain_content(domain_db_path, target_domain):
    """Load sampled domain content for a specific domain from the database file."""
    try:
        with open(domain_db_path, "r") as f:
            for line in f:
                line = line.strip()
                if line:
                    record = json.loads(line)
                    if record.get("domain") == target_domain:
                        # Get the full record excluding the domain field
                        content_data = record.copy()
                        content_data.pop("domain", None)

                        # Sample only first item from each collection to show format
                        sampled_data = {}
                        for key, value in content_data.items():
                            if isinstance(value, list) and len(value) > 0:
                                # Take only the first item and add "..." to indicate more data
                                sampled_data[key] = [value[0], "..."]
                            elif isinstance(value, dict) and value:
                                # For dictionaries, sample first few key-value pairs
                                dict_keys = list(value.keys())[:2]  # Take first 2 keys
                                sampled_dict = {k: value[k] for k in dict_keys}
                                if len(value) > 2:
                                    sampled_dict["..."] = "more data available"
                                sampled_data[key] = sampled_dict
                            else:
                                # For other types, keep as is
                                sampled_data[key] = value

                        return sampled_data
    except Exception as e:
        print(f"Error loading domain content: {e}")
    return {}


def clean_tool_parameters(tool):
    """
    Remove user_db and domain_db parameters from tool definition to avoid model distraction.
    """
    if "function" in tool and "parameters" in tool["function"]:
        parameters = tool["function"]["parameters"]
        if "properties" in parameters:
            # Remove user_db and domain_db from properties
            properties = parameters["properties"].copy()
            properties.pop("user_db", None)
            properties.pop("domain_db", None)
            parameters["properties"] = properties

            # Remove user_db and domain_db from required list
            if "required" in parameters:
                required = [
                    req
                    for req in parameters["required"]
                    if req not in ["user_db", "domain_db"]
                ]
                parameters["required"] = required

    return tool


def extract_thought_action(response):
    """
    Extract thought and action from the model response using regex patterns.
    Only extracts the FIRST occurrence to avoid repetition issues.
    """
    result = {}
    print(response)

    # Extract ONLY the first thought using regex
    thought_pattern = r"<thought>(.*?)</thought>"
    thought_match = re.search(thought_pattern, response, re.DOTALL)
    if thought_match:
        result["thought"] = thought_match.group(1).strip()
    else:
        result["thought"] = ""

    # Extract ONLY the first action using regex
    action_pattern = r"<tool>(.*?)</tool>"
    action_match = re.search(action_pattern, response, re.DOTALL)
    if action_match:
        result["action"] = action_match.group(1).strip()
    else:
        result["action"] = ""

    print(f"Extracted thought: {result['thought']}")
    print(f"Extracted action: {result['action']}")
    return result


def get_completed_indices(result_path):
    """
    Get the list of indices that have already been processed successfully by checking processing_status.
    """
    completed_indices = set()
    if os.path.exists(result_path):
        try:
            with open(result_path, "r", encoding="utf-8") as f:
                for line_num, line in enumerate(f):
                    if line.strip():
                        try:
                            data = json.loads(line)
                            # Only consider it completed if it has successful processing status
                            if data.get("processing_status") == "success":
                                completed_indices.add(line_num)
                        except json.JSONDecodeError:
                            print(
                                f"Warning: Skipping malformed line {line_num + 1} in existing output file"
                            )
                            continue
        except Exception as e:
            print(f"Warning: Could not read existing output file: {e}")
    return completed_indices


def process_single_line(
    data,
    idx,
    model_engine,
    domain_db_path,
    db_type,
    show_action,
    max_retries,
    result_path,
):
    """
    Process a single line and immediately write to output file.
    """
    # Check terminate flag first
    terminate_flag = data.get("terminate_flag")
    if terminate_flag is not None and terminate_flag == 1:
        print(
            f"Skipping processing for #{idx} due to terminate flag, but saving to output."
        )
        # Still write the data as is to the output file
        try:
            with open(result_path, "a", encoding="utf-8") as outfile:
                outfile.write(json.dumps(data, ensure_ascii=False) + "\n")
                outfile.flush()
            print(f"================ Saved (skipped) #{idx} ================\n")
            return True
        except Exception as e:
            print(f"Error writing skipped result #{idx} to file: {e}")
            return False

    # Create chat message format
    chat_message, step_num = create_chat_message_from_data(
        data, domain_db_path, db_type, show_action
    )

    # Convert chat message to text for vLLM
    prompt_string = convert_chat_to_text(chat_message)

    # Save the current step prompt at the top level
    data["prompt"] = chat_message

    # Initialize agent_history if it doesn't exist
    if "agent_history" not in data or data["agent_history"] is None:
        data["agent_history"] = []

    # Create result dictionary with defaults (will be updated if successful)
    result_dict = {
        "step_num": step_num,
        "thought": "",
        "action": "need to rerun",
        "observation": "",
    }

    retry_count = 0
    max_extraction_retries = 3

    while retry_count < max_extraction_retries:
        try:
            response = gpu_inference(
                model_engine, prompt_string, max_retries=max_retries
            )
            print(f"response: {response}")

            # Extract thought and action from response
            extracted = extract_thought_action(response)

            # Check if extraction was successful (both thought and action should be present)
            if extracted["thought"] and extracted["action"]:
                # Check if extracted action contains [terminate]
                if extracted["action"].strip() == "[terminate]":
                    data["terminate_flag"] = 1

                # Update result dictionary with extracted values
                result_dict["thought"] = extracted["thought"]
                result_dict["action"] = extracted["action"]

                data["processing_status"] = "success"
                break
            else:
                retry_count += 1
                print(
                    f"Empty thought or action extracted, retry {retry_count}/{max_extraction_retries}"
                )
                if retry_count >= max_extraction_retries:
                    data["processing_status"] = "failure"
                    # Keep default values: thought="", action="need to rerun"

        except Exception as e:
            retry_count += 1
            print(
                f"Error processing prompt #{idx}, retry {retry_count}/{max_extraction_retries}: {str(e)}"
            )
            if retry_count >= max_extraction_retries:
                data["processing_status"] = "failure"
                # Keep default values: thought="", action="need to rerun"

    # Always append the result_dict to agent_history (even if failed)
    data["agent_history"].append(result_dict)

    # Write immediately to output file
    try:
        with open(result_path, "a", encoding="utf-8") as outfile:
            outfile.write(json.dumps(data, ensure_ascii=False) + "\n")
            outfile.flush()  # Ensure data is written to disk
        print(f"================ Completed and saved #{idx}: ================")
        print(f"Status: {data.get('processing_status', 'unknown')}")
        print(f"================ Finished #{idx} ================\n")
        return True
    except Exception as e:
        print(f"Error writing result #{idx} to file: {e}")
        return False


def load_and_infer_from_jsonl_batch(
    prompt_path,
    result_path,
    model_engine,
    domain_db_path,
    db_type,
    show_action,
    max_retries=10,
    batch_size=128,
):
    """Load data and process in batches using GPU inference."""

    # Check what has already been completed
    completed_indices = get_completed_indices(result_path)
    print(f"Found {len(completed_indices)} already completed items")

    # Load all lines and filter out completed ones
    with open(prompt_path, "r", encoding="utf-8") as infile:
        lines = [json.loads(line) for line in infile]

    # Filter to only unprocessed lines
    remaining_lines = [
        (line, idx) for idx, line in enumerate(lines) if idx not in completed_indices
    ]

    if not remaining_lines:
        print("All lines have already been processed!")
        return

    print(
        f"Processing {len(remaining_lines)} remaining items out of {len(lines)} total"
    )
    print(f"Using batch size: {batch_size}")

    # Collect all results instead of writing immediately
    all_results = []

    # Process in batches
    for batch_start in tqdm(
        range(0, len(remaining_lines), batch_size), desc="Processing batches"
    ):
        batch_end = min(batch_start + batch_size, len(remaining_lines))
        batch_data = remaining_lines[batch_start:batch_end]

        # Prepare prompts for this batch
        batch_prompts = []
        batch_indices = []
        batch_original_data = []

        for line, idx in batch_data:
            # Check terminate flag first
            terminate_flag = line.get("terminate_flag")
            if terminate_flag is not None and terminate_flag == 1:
                print(
                    f"Skipping processing for #{idx} due to terminate flag, collecting result."
                )
                # Collect instead of writing immediately
                all_results.append((idx, line))
                print(f"================ Collected (skipped) #{idx} ================\n")
                continue

            # Create chat message format
            chat_message, step_num = create_chat_message_from_data(
                line, domain_db_path, db_type, show_action
            )

            # Convert chat message to text for vLLM
            text_prompt = convert_chat_to_text(chat_message)

            batch_prompts.append(text_prompt)
            batch_indices.append(idx)
            batch_original_data.append((line, step_num))

        if not batch_prompts:
            continue

        # Run batch inference
        try:
            batch_responses = gpu_inference_batch(
                model_engine, batch_prompts, max_retries=max_retries
            )

            # Process responses for this batch
            for i, (response, idx, (original_data, step_num)) in enumerate(
                zip(batch_responses, batch_indices, batch_original_data)
            ):
                try:
                    print(f"Processing response for #{idx}")
                    print(f"response: {response}")

                    # Get the corresponding chat message for this item
                    chat_message, _ = create_chat_message_from_data(
                        batch_original_data[i][0], domain_db_path, db_type, show_action
                    )

                    # Save the current step prompt at the top level
                    original_data["prompt"] = chat_message

                    # Initialize agent_history if it doesn't exist
                    if (
                        "agent_history" not in original_data
                        or original_data["agent_history"] is None
                    ):
                        original_data["agent_history"] = []

                    # Create result dictionary with defaults (will be updated if successful)
                    result_dict = {
                        "step_num": step_num,
                        "thought": "",
                        "action": "need to rerun",
                        "observation": "",
                    }

                    # Extract thought and action from response
                    extracted = extract_thought_action(response)

                    # Check if extraction was successful (both thought and action should be present)
                    if extracted["thought"] and extracted["action"]:
                        # Check if extracted action contains [terminate]
                        if extracted["action"].strip() == "[terminate]":
                            original_data["terminate_flag"] = 1

                        # Update result dictionary with extracted values
                        result_dict["thought"] = extracted["thought"]
                        result_dict["action"] = extracted["action"]

                        original_data["processing_status"] = "success"
                    else:
                        print(f"Empty thought or action extracted for #{idx}")
                        original_data["processing_status"] = "failure"
                        # Keep default values: thought="", action="need to rerun"

                    # Always append the result_dict to agent_history (even if failed)
                    original_data["agent_history"].append(result_dict)

                except Exception as e:
                    print(f"Error processing response for #{idx}: {str(e)}")

                    # Get the corresponding chat message for this item (for prompt saving)
                    try:
                        chat_message, _ = create_chat_message_from_data(
                            batch_original_data[i][0],
                            domain_db_path,
                            db_type,
                            show_action,
                        )
                    except Exception:
                        chat_message = [
                            {"role": "system", "content": "Error generating prompt"},
                            {"role": "user", "content": "Error"},
                        ]

                    # Save the current step prompt at the top level
                    original_data["prompt"] = chat_message

                    # Initialize agent_history if it doesn't exist
                    if (
                        "agent_history" not in original_data
                        or original_data["agent_history"] is None
                    ):
                        original_data["agent_history"] = []

                    # Create error result dictionary
                    result_dict = {
                        "step_num": step_num,
                        "thought": "",
                        "action": "need to rerun",
                        "observation": "",
                    }

                    original_data["agent_history"].append(result_dict)
                    original_data["processing_status"] = "failure"

                # Collect instead of writing immediately
                all_results.append((idx, original_data))
                print(
                    f"================ Completed and collected #{idx} ================"
                )
                print(
                    f"Status: {original_data.get('processing_status', 'unknown')}"
                )
                print(f"================ Finished #{idx} ================\n")

        except Exception as e:
            print(f"Batch inference failed: {str(e)}")
            # Handle failed batch by marking all items as errors
            for j, (_, idx, (original_data, step_num)) in enumerate(
                zip(batch_prompts, batch_indices, batch_original_data)
            ):
                # Get the corresponding chat message for this item (for prompt saving)
                try:
                    chat_message, _ = create_chat_message_from_data(
                        batch_original_data[j][0], domain_db_path, db_type, show_action
                    )
                except Exception:
                    chat_message = [
                        {"role": "system", "content": "Error generating prompt"},
                        {"role": "user", "content": "Error"},
                    ]

                # Save the current step prompt at the top level
                original_data["prompt"] = chat_message

                # Initialize agent_history if it doesn't exist
                if (
                    "agent_history" not in original_data
                    or original_data["agent_history"] is None
                ):
                    original_data["agent_history"] = []

                # Create error result dictionary
                result_dict = {
                    "step_num": step_num,
                    "thought": "",
                    "action": "need to rerun",
                    "observation": "",
                }

                original_data["agent_history"].append(result_dict)
                original_data["processing_status"] = "failure"

                # Collect instead of writing immediately
                all_results.append((idx, original_data))
                print(f"Collected failed result #{idx}")

    print(f"\nAll batches processed. Sorting and writing results in order...")

    # Sort by index and write in order
    all_results.sort(key=lambda x: x[0])

    # Write all results in order
    success_count = 0
    failed_count = 0

    for idx, data in all_results:
        try:
            with open(result_path, "a", encoding="utf-8") as outfile:
                outfile.write(json.dumps(data, ensure_ascii=False) + "\n")
                outfile.flush()

            if data.get("processing_status") == "success":
                success_count += 1
            else:
                failed_count += 1
        except Exception as e:
            print(f"Error writing result #{idx} to file: {e}")
            failed_count += 1

    print(f"\nWriting complete!")
    print(f"  Total processed: {len(all_results)}")
    print(f"  Successful: {success_count}")
    print(f"  Failed: {failed_count}")
    print(f"\nBatch processing complete!")


# Keep the old function for backward compatibility but redirect to batch processing
def load_and_infer_from_jsonl_parallel(
    prompt_path,
    result_path,
    model_engine,
    domain_db_path,
    db_type,
    show_action,
    max_retries=10,
    num_threads=5,
):
    """Wrapper for backward compatibility - redirects to batch processing."""
    print("Note: Using batch processing instead of threading for GPU inference")
    print(f"num_threads parameter ({num_threads}) is ignored for GPU inference")
    # Use a default batch size if not specified
    batch_size = 32  # Conservative default
    load_and_infer_from_jsonl_batch(
        prompt_path,
        result_path,
        model_engine,
        domain_db_path,
        db_type,
        show_action,
        max_retries,
        batch_size,
    )


def inference():
    parser = argparse.ArgumentParser(
        description="GPU inference with vLLM for thought-action generation."
    )
    parser.add_argument(
        "--model_path",
        type=str,
        default="Qwen/Qwen2.5-Coder-7B-Instruct",
        help="Path to the model or model identifier.",
    )
    parser.add_argument(
        "--prompt_path",
        type=str,
        required=True,
        help="Path to the input .jsonl file containing prompts.",
    )
    parser.add_argument(
        "--result_path",
        type=str,
        required=True,
        help="Path where the output .jsonl file with results will be saved.",
    )
    parser.add_argument(
        "--domain_db_path",
        type=str,
        required=True,
        help="Path to the domain database .jsonl file.",
    )
    parser.add_argument(
        "--domain_db_type",
        type=str,
        default="content",
        choices=["content", "schema"],
        help="Type of domain database: content or schema",
    )
    parser.add_argument(
        "--batch_size", type=int, default=128, help="Batch size for GPU inference"
    )
    parser.add_argument(
        "--max_retries",
        type=int,
        default=10,
        help="Maximum number of retries for inference calls",
    )
    parser.add_argument(
        "--show_action",
        action="store_true",
        default=True,
        help="Include action_tool_candidates in prompt (default: True)",
    )
    parser.add_argument(
        "--restart",
        action="store_true",
        help="Delete existing output file and start fresh",
    )
    parser.add_argument(
        "--tp_size", type=int, default=1, help="Tensor parallelism size"
    )
    parser.add_argument(
        "--trust_remote_code",
        action="store_true",
        help="Trust remote code when loading model",
    )
    parser.add_argument(
        "--quantization",
        type=str,
        default=None,
        help="Quantization method (e.g., fp8, awq, gptq)",
    )
    parser.add_argument(
        "--max_tokens",
        type=int,
        default=2048,
        help="Maximum number of tokens to generate",
    )
    parser.add_argument(
        "--temperature", type=float, default=0.2, help="Temperature for sampling"
    )

    args = parser.parse_args()

    # Handle restart option
    if args.restart and os.path.exists(args.result_path):
        print(f"Deleting existing output file: {args.result_path}")
        os.remove(args.result_path)

    # Create output directory if it doesn't exist
    os.makedirs(os.path.dirname(args.result_path), exist_ok=True)

    # Get model name for vLLM (vLLM server should already be running via vllm_deployment.sh)
    # Extract model name from path (e.g., "Meta-Llama-3.1-70B-Instruct" or "Qwen2.5-Coder-32B-Instruct")
    model_engine = os.path.basename(args.model_path)
    print(f"Using vLLM deployed model: {model_engine}")

    print(f"Using model: {args.model_path}")
    print(f"Batch size: {args.batch_size}")
    print(f"Input file: {args.prompt_path}")
    print(f"Output file: {args.result_path}")
    print(f"Domain DB file: {args.domain_db_path}")
    print(f"Domain DB type: {args.domain_db_type}")

    load_and_infer_from_jsonl_batch(
        args.prompt_path,
        args.result_path,
        model_engine=model_engine,
        domain_db_path=args.domain_db_path,
        db_type=args.domain_db_type,
        show_action=args.show_action,
        max_retries=args.max_retries,
        batch_size=args.batch_size,
    )


if __name__ == "__main__":
    inference()
