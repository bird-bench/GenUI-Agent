#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os  
import sys
# Add the project root directory to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
import argparse  
import json  
from tqdm import tqdm
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import partial
from utils.model_client import call_model
from prompt.system_prompt_api import post_thought_action, agent_body

def generate_get_user_details_tool():
    """Generate the get_user_details tool string and schema."""
    # Tool schema without arguments to prevent users from accessing other users' data
    tool_schema = {
        "type": "function",
        "function": {
            "name": "get_user_details",
            "description": "Get details of the current user. This function automatically uses the current user's ID and returns their information.",
            "arguments": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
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
    if 'function' in tool and 'parameters' in tool['function']:
        parameters = tool['function']['parameters']
        if 'properties' in parameters:
            # Remove user_db and domain_db from properties
            properties = parameters['properties'].copy()
            properties.pop('user_db', None)
            properties.pop('domain_db', None)
            parameters['properties'] = properties
            
            # Remove user_db and domain_db from required list
            if 'required' in parameters:
                required = [req for req in parameters['required'] if req not in ['user_db', 'domain_db']]
                parameters['required'] = required
    
    return tool


def wrap_up_thought_action_prompt(input_data, domain_db_path, db_type, show_action=True, max_turns=5, current_turn=1):
    """Generate thought action prompt using templates from the shared prompt templates."""
    template = post_thought_action
    agent_body_template = agent_body
    
    # Extract required fields
    user_task = input_data.get("user_task", "")
    agent_history = input_data.get("agent_history", [])
    
    # Calculate step number - very flexible detection
    step_num = 1
    if agent_history:
        # Try to find the current step number from agent history
        max_step = 0
        for entry in agent_history:
            # Look for step indicators in various formats
            if isinstance(entry, dict):
                # Check for explicit step field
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
    
    # Add the fixed get_user_details tool from the shared prompt templates
    get_user_details_tool, _ = generate_get_user_details_tool()
    tool_sets.append(str(get_user_details_tool))
    
    tool_sets_str = "\n".join(tool_sets)
    
    # Get domain-specific database record
    current_domain = input_data.get("domain", "")
    
    if db_type == "schema" and current_domain:
        # Load schema for this specific domain
        schema_data = load_domain_schema(domain_db_path, current_domain)
        domain_db_str = str(schema_data)
    elif db_type == "content" and current_domain:
        # Load content for this specific domain
        content_data = load_domain_content(domain_db_path, current_domain)
        domain_db_str = str(content_data)
    else:
        # For when no domain is specified, use empty
        domain_db_str = "[{}...]"
    
    # Get user_db from input data
    user_db = str(input_data.get('user_data', {}))
    
    # Handle agent history formatting
    if agent_history and step_num > 1:
        # Process agent history list
        history_parts = []
        for history_item in agent_history:
            filled_body = agent_body_template.replace('[[step_num]]', str(history_item.get('step_num', '')))
            filled_body = filled_body.replace('[[thought]]', str(history_item.get('thought', '')))
            filled_body = filled_body.replace('[[action]]', str(history_item.get('action', '')))
            filled_body = filled_body.replace('[[observation]]', str(history_item.get('observation', '')))
            history_parts.append(filled_body)
        
        agent_history_str = '\n\n'.join(history_parts)
    else:
        agent_history_str = "No Previous History. This is the first step"
    
    # Handle final step alert
    if current_turn >= max_turns:  # Query budget exhausted; emit the terminal action
        final_step_alert = "This is the last step, you have to generate the final action tool according to previous information and history"
    else:
        final_step_alert = ""
    
    # Create replacement mapping - ensure all values are strings
    replacements = {
        "[[tool_sets]]": tool_sets_str,
        "[[task]]": str(user_task),
        "[[step_num]]": str(step_num),
        "[[domain_db]]": domain_db_str,
        "[[user_db]]": user_db,
        "[[user_id]]": str(input_data.get('user_id', 'Not Provided')),
        "[[agent_history]]": agent_history_str,
        "[[final_step_alert]]": final_step_alert
    }
    
    # Apply replacements to template
    prompt = template
    for placeholder, value in replacements.items():
        prompt = prompt.replace(placeholder, value)
    
    return prompt, step_num


def extract_thought_action(response):
    """
    Extract thought and action from the model response using regex patterns.
    Handle both <tool></tool> and <terminate></terminate> tags.
    """
    result = {}
    print(response)
    # Extract thought using regex
    thought_pattern = r'<thought>(.*?)</thought>'
    thought_match = re.search(thought_pattern, response, re.DOTALL)
    if thought_match:
        result['thought'] = thought_match.group(1).strip()
    else:
        result['thought'] = ''
    
    # Check for terminate tag first
    terminate_pattern = r'<terminate>(.*?)</terminate>'
    terminate_match = re.search(terminate_pattern, response, re.DOTALL)
    
    if terminate_match:
        # This is a termination action
        result['action'] = terminate_match.group(1).strip()
        result['is_terminate'] = True
    else:
        # Extract action using tool regex
        action_pattern = r'<tool>(.*?)</tool>'
        action_match = re.search(action_pattern, response, re.DOTALL)
        if action_match:
            result['action'] = action_match.group(1).strip()
            result['is_terminate'] = False
        else:
            result['action'] = ''
            result['is_terminate'] = False
    
    print(f"Extracted thought: {result['thought']}")
    print(f"Extracted action: {result['action']}")
    print(f"Is terminate: {result.get('is_terminate', False)}")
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


def process_single_line_return(data, idx, model, domain_db_path, db_type, show_action, max_retries, max_turns=5, current_turn=1):
    """
    Process a single line and return result (for collect-sort-write pattern).
    Returns: (idx, data, success_flag)
    """
    # Check terminate flag first
    terminate_flag = data.get('terminate_flag')
    if terminate_flag is not None and terminate_flag == 1:
        print(f"Skipping processing for #{idx} due to terminate flag, returning result.")
        print(f"================ Collected (skipped) #{idx} ================\n")
        return (idx, data, True)
    
    # Wrap up the prompt
    prompt_string, step_num = wrap_up_thought_action_prompt(data, domain_db_path, db_type, show_action, max_turns, current_turn)
    
    retry_count = 0
    max_extraction_retries = 3
    
    while retry_count < max_extraction_retries:
        try:    
            print(prompt_string)
            response = call_model(model=model, prompt_content=prompt_string, max_retries=max_retries)   
            print(f"response: {response}")
            
            # Extract thought and action from response
            extracted = extract_thought_action(response)
            
            # Check if extraction was successful (both thought and action should be present)
            if extracted['thought'] and extracted['action']:
                # Create result dictionary
                result_dict = {
                    "step_num": step_num,
                    "thought": extracted['thought'],
                    "action": extracted['action'],
                    "observation": "[terminate]" if extracted.get('is_terminate', False) else "",  # Mark observation as [terminate] for terminate actions
                }
                
                # Check if this is a terminate action
                if extracted.get('is_terminate', False):
                    data['terminate_flag'] = 1
                
                # Update agent_history
                if 'agent_history' not in data or data['agent_history'] is None:
                    data['agent_history'] = []
                data['agent_history'].append(result_dict)
                data['processing_status'] = 'success'
                break
            else:
                retry_count += 1
                print(f"Empty thought or action extracted, retry {retry_count}/{max_extraction_retries}")
                if retry_count >= max_extraction_retries:
                    data['processing_status'] = 'extraction_failed'
                    
        except Exception as e:    
            retry_count += 1
            print(f"Error processing prompt #{idx}, retry {retry_count}/{max_extraction_retries}: {str(e)}")
            if retry_count >= max_extraction_retries:
                data['processing_status'] = 'error'

    success = data.get('processing_status') == 'success'
    print(f"================ Completed and collected #{idx}: ================")
    print(f"Status: {data.get('processing_status', 'unknown')}")
    print(f"================ Finished #{idx} ================\n")
    return (idx, data, success)

def load_and_infer_from_jsonl_parallel(prompt_path, result_path, model, domain_db_path, db_type, show_action, max_retries=10, num_threads=5, max_turns=6, current_turn=1):    
    """      
    Load prompts from a .jsonl file, get responses using the configured model endpoint, and save the results immediately.
    Supports resuming from where it left off if the process is interrupted.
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

    # Process with parallel execution
    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        # Submit tasks using the new return-based function
        future_to_idx = {
            executor.submit(process_single_line_return, line, idx, model, domain_db_path, db_type, show_action, max_retries, max_turns, current_turn): idx
            for line, idx in remaining_lines
        }

        # Process completed tasks with progress bar
        with tqdm(total=len(remaining_lines), desc="Processing") as pbar:
            for future in as_completed(future_to_idx):
                idx = future_to_idx[future]
                try:
                    result = future.result()  # Returns (idx, data, success)
                    all_results.append(result)
                    pbar.update(1)
                    pbar.set_postfix({'collected': len(all_results)})
                except Exception as e:
                    print(f"Unexpected error for item #{idx}: {e}")
                    # Still append a failure result
                    all_results.append((idx, None, False))
                    pbar.update(1)

    print(f"\nAll tasks completed. Sorting and writing results in order...")

    # Sort by index and write in order
    all_results.sort(key=lambda x: x[0])

    success_count = 0
    failed_count = 0

    for idx, data, success in all_results:
        if data is not None:
            try:
                with open(result_path, 'a', encoding='utf-8') as outfile:
                    outfile.write(json.dumps(data, ensure_ascii=False) + '\n')
                    outfile.flush()

                if success:
                    success_count += 1
                else:
                    failed_count += 1
            except Exception as e:
                print(f"Error writing result #{idx} to file: {e}")
                failed_count += 1
        else:
            failed_count += 1

    print(f"\nWriting complete!")
    print(f"  Total processed: {len(all_results)}")
    print(f"  Successful: {success_count}")
    print(f"  Failed: {failed_count}")
    print(f"\nProcessing complete! Successfully processed: {success_count}/{len(remaining_lines)}") 

  
def inference():  
    parser = argparse.ArgumentParser(description='Call the configured model endpoint.')  
    parser.add_argument('--model', type=str, required=True, help='Model name to use for the API call.')  
    parser.add_argument('--prompt_path', type=str, required=True, help='Path to the input .jsonl file containing prompts.')  
    parser.add_argument('--result_path', type=str, required=True, help='Path where the output .jsonl file with results will be saved.')  
    parser.add_argument('--domain_db_path', type=str, required=True, help='Path to the domain database .jsonl file.')
    parser.add_argument('--domain_db_type', type=str, default='content', choices=['content', 'schema'], help='Type of domain database: content or schema')
    parser.add_argument('--num_threads', type=int, default=5, help='Number of threads for parallel processing')
    parser.add_argument('--max_retries', type=int, default=10, help='Maximum number of retries for API calls')
    parser.add_argument('--show_action', action='store_true', default=True, help='Include action_tool_candidates in prompt (default: True)')
    parser.add_argument('--restart', action='store_true', help='Delete existing output file and start fresh')
    parser.add_argument('--max_turns', type=int, default=5, help='Maximum number of turns (for final step alert logic)')
    
    parser.add_argument('--current_turn', type=int, default=1, help='Current post-agent turn')
    args = parser.parse_args()  
    
    # Handle restart option
    if args.restart and os.path.exists(args.result_path):
        print(f"Deleting existing output file: {args.result_path}")
        os.remove(args.result_path)
    
    # Create output directory if it doesn't exist
    os.makedirs(os.path.dirname(args.result_path), exist_ok=True)
    
    model = args.model
    
    print(f"Using model: {model}")
    print(f"Number of threads: {args.num_threads}")
    print(f"Max turns: {args.max_turns}")
    print(f"Input file: {args.prompt_path}")
    print(f"Output file: {args.result_path}")
    print(f"Domain DB file: {args.domain_db_path}")
    print(f"Domain DB type: {args.domain_db_type}")
    
    load_and_infer_from_jsonl_parallel(
        args.prompt_path, 
        args.result_path, 
        model=model,
        domain_db_path=args.domain_db_path,
        db_type=args.domain_db_type,
        show_action=args.show_action,
        max_retries=args.max_retries, 
        num_threads=args.num_threads,
        max_turns=args.max_turns, current_turn=args.current_turn
    )

  
if __name__ == "__main__":  
    inference()  
