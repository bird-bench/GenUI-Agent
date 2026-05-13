#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os  
import sys
# Add the project root directory to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
import argparse  
import json  
from tqdm import tqdm
import traceback
import inspect
from typing import Dict, Any, List, Union
from concurrent.futures import ThreadPoolExecutor, as_completed  

def load_domain_database(database_path):
    """Load domain-specific database from JSONL file."""
    try:
        with open(database_path, 'r') as f:
            for line in f:
                domain_data = json.loads(line.strip())
                yield domain_data
    except Exception as e:
        print(f"Error loading domain database: {e}")
        return []

def get_domain_data(database_path, target_domain):
    """Get database content for specific domain."""
    for domain_data in load_domain_database(database_path):
        if domain_data.get("domain") == target_domain:
            return domain_data
    return None

def get_tool_class_string(tool_name, query_tools):
    """Get the tool class string from query_tools by name."""
    for tool in query_tools:
        if tool.get("name") == tool_name:
            return tool.get("tool_string", "")
    return ""

def execute_tool(action_json, query_tools, user_data, sample_db):
    """Execute a tool and return the observation."""
    tool_name = "unknown"  # Initialize with default value to avoid UnboundLocalError
    try:
        # Handle empty or None action
        if not action_json or (isinstance(action_json, str) and action_json.strip() == ""):
            return "No action provided"
        
        # Parse the action
        if isinstance(action_json, str):
            # Check if it's already a termination signal
            if action_json.strip() == "[terminate]":
                return "[terminate]"
            
            # Try to parse as JSON
            try:
                action_data = json.loads(action_json)
            except json.JSONDecodeError as e:
                return f"Error: Invalid JSON in action: {action_json[:100]}... Error: {str(e)}"
        else:
            action_data = action_json
        
        # Validate action data structure
        if not isinstance(action_data, dict):
            return f"Error: Action data is not a dictionary: {type(action_data)}"
        
        function_info = action_data.get("function", {})
        if not function_info:
            return "Error: No 'function' field found in action data"
        
        tool_name = function_info.get("name", "")
        parameters = function_info.get("arguments", {})
        
        # Print tool execution info
        print(f"Executing tool: {tool_name} with arguments: {parameters}")
        
        # Handle special case for get_user_details
        if tool_name == "get_user_details":
            return [user_data]
        
        # Get tool class string
        tool_string = get_tool_class_string(tool_name, query_tools)
        if not tool_string:
            return f"Error: Tool '{tool_name}' not found in query_tools"
        
        # Create a local namespace for execution with necessary imports
        local_namespace = {
            'db': sample_db,
            'dbs': sample_db,
            'database': sample_db,
            'data': sample_db,
            'parameters': parameters,
            'Dict': Dict,
            'List': List,
            'Any': Any,
            'Union': Union,
            'Optional': lambda x: x,  # Simple Optional handling
            'dict': dict,
            'list': list,
        }
        
        # Execute the tool class string
        exec(tool_string, local_namespace)
        
        # Get the tool class
        tool_class = local_namespace.get(tool_name)
        if not tool_class:
            return f"Error: Tool class '{tool_name}' not found after execution"
        
        # Invoke the tool with parameters
        if hasattr(tool_class, 'invoke'):
            # Get the function signature to understand parameter order
            sig = inspect.signature(tool_class.invoke)
            param_names = list(sig.parameters.keys())
            
            # Build arguments based on parameter order
            args = []
            for param_name in param_names:
                if param_name in ['db', 'dbs', 'data', 'database']:
                    args.append(sample_db)
                elif param_name in parameters:
                    args.append(parameters[param_name])
                else:
                    # For missing parameters, try to provide reasonable defaults
                    param = sig.parameters[param_name]
                    if param.default != inspect.Parameter.empty:
                        # Use default value if available
                        continue
                    else:
                        # For required parameters without defaults, try empty string
                        args.append("")
            
            result = tool_class.invoke(*args)
            print(f"Tool {tool_name} executed successfully, result type: {type(result)}")
            return [result] if not isinstance(result, list) else [result]
        else:
            return f"Error: Tool '{tool_name}' does not have an invoke method"
            
    except Exception as e:
        print(f"Error executing tool {tool_name}: {str(e)}")
        return f"Error executing tool: {str(e)}\nTraceback: {traceback.format_exc()}"

def process_single_line_return(data, idx, domain_database_path):
    """
    Process a single line and execute tools to generate observations.

    Returns (idx, data, success) tuple for the caller to collect and write in order.
    """
    # Check terminate flag first
    terminate_flag = data.get('terminate_flag')
    if terminate_flag is not None and terminate_flag == 1:
        print(f"#{idx} - Skipping processing due to terminate flag.")
        return (idx, data, True)

    retry_count = 0
    max_extraction_retries = 3

    while retry_count < max_extraction_retries:
        try:
            # Extract necessary data
            user_data = data.get("user_data", {})
            query_tools = data.get("query_tool", [])
            agent_history = data.get("agent_history", [])

            # Find the domain from the data
            domain = data.get('domain')
            if not domain:
                # Try to infer domain from other fields
                print(f"#{idx} - Warning: No domain field found in data, using empty database")
                domain_db = {}
            else:
                # Load domain-specific database
                domain_db = get_domain_data(domain_database_path, domain)
                if not domain_db:
                    print(f"#{idx} - Warning: Domain '{domain}' not found in database, using empty database")
                    domain_db = {}
                else:
                    print(f"#{idx} - Loaded database for domain: {domain}")

            # Process the last entry in agent_history (current step)
            if agent_history:
                current_step = agent_history[-1]
                action_str = current_step.get("action", "")

                if action_str and action_str.strip() != "[terminate]":
                    # Parse and execute the action
                    observation = execute_tool(action_str, query_tools, user_data, domain_db)

                    # Update the observation in the current step of agent_history
                    current_step["observation"] = observation

                    print(f"#{idx} - Tool executed successfully: {observation}")

                else:
                    current_step["observation"] = ""
                    print(f"#{idx} - No action to execute or terminated")

                # Successfully processed
                data['processing_status'] = 'success'
                print(f"================ Completed #{idx} ================\n")
                return (idx, data, True)
            else:
                print(f"#{idx} - Warning: No agent_history found")
                data['processing_status'] = 'success'  # Still mark as success since there's nothing to process
                print(f"================ Completed #{idx} ================\n")
                return (idx, data, True)

        except Exception as e:
            retry_count += 1
            print(f"#{idx} - Error processing observation, retry {retry_count}/{max_extraction_retries}: {str(e)}")
            if retry_count >= max_extraction_retries:
                data['processing_status'] = 'error'
                print(f"================ Failed #{idx} ================\n")
                return (idx, data, False)

    return (idx, data, False)

def get_completed_indices(result_path):
    """Get the list of indices that have already been processed successfully by checking processing_status."""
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

def load_and_process_observations_parallel(input_path, result_path, domain_database_path, num_threads=5):
    """
    Load data and process observations in parallel.

    Collects all results in memory, sorts by index, then writes in order.
    This ensures output matches input order, making results reproducible and comparable.
    """

    # Check what has already been completed
    completed_indices = get_completed_indices(result_path)
    print(f"Found {len(completed_indices)} already completed items")

    # Load all lines and filter out completed ones
    with open(input_path, 'r', encoding='utf-8') as infile:
        lines = [json.loads(line) for line in infile]

    # Filter to only unprocessed lines
    remaining_lines = [(line, idx) for idx, line in enumerate(lines) if idx not in completed_indices]

    if not remaining_lines:
        print("All lines have already been processed!")
        return

    print(f"Processing {len(remaining_lines)} remaining items out of {len(lines)} total")

    # Collect all results before writing
    results = []

    # Process with parallel execution
    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        # Submit tasks
        future_to_idx = {
            executor.submit(process_single_line_return, line, idx, domain_database_path): idx
            for line, idx in remaining_lines
        }

        # Collect completed tasks with progress bar
        with tqdm(total=len(remaining_lines), desc="Processing observations") as pbar:
            for future in as_completed(future_to_idx):
                idx = future_to_idx[future]
                try:
                    result = future.result()  # Returns (idx, data, success)
                    results.append(result)
                    pbar.update(1)
                except Exception as e:
                    print(f"Unexpected error for item #{idx}: {e}")
                    # Still append placeholder to maintain count
                    results.append((idx, None, False))
                    pbar.update(1)

    print(f"\nAll tasks completed. Sorting and writing results in order...")

    # Sort results by index to maintain input order
    results.sort(key=lambda x: x[0])

    # Write results in order
    completed_count = 0
    failed_count = 0

    for idx, data, success in results:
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

def main():
    parser = argparse.ArgumentParser(description='Process thought action results and generate observations.')
    parser.add_argument('--input_path', type=str, required=True, help='Path to the input .jsonl file with thought action results.')
    parser.add_argument('--result_path', type=str, required=True, help='Path where the output .jsonl file with observations will be saved.')
    parser.add_argument('--domain_database', type=str, 
                       default="/path/to/data/databases/domain_database.jsonl",
                       help='Path to the domain database JSONL file')
    parser.add_argument('--num_threads', type=int, default=5, help='Number of threads for parallel processing')
    parser.add_argument('--restart', action='store_true', help='Delete existing output file and start fresh')
    
    args = parser.parse_args()
    
    # Handle restart option
    if args.restart and os.path.exists(args.result_path):
        print(f"Deleting existing output file: {args.result_path}")
        os.remove(args.result_path)
    
    # Check if domain database exists
    if not os.path.exists(args.domain_database):
        print(f"Warning: Domain database {args.domain_database} not found, continuing without domain-specific data")
    
    # Create output directory if it doesn't exist
    os.makedirs(os.path.dirname(args.result_path), exist_ok=True)
    
    print(f"Input file: {args.input_path}")
    print(f"Output file: {args.result_path}")
    print(f"Domain database: {args.domain_database}")
    print(f"Number of threads: {args.num_threads}")
    
    load_and_process_observations_parallel(
        args.input_path,
        args.result_path,
        domain_database_path=args.domain_database,
        num_threads=args.num_threads
    )

if __name__ == "__main__":
    main()
