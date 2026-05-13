#!/usr/bin/env python3
"""
Post-agent preprocessing script for converting UI interaction data.

This script processes final_results.jsonl files and converts them into
the format needed for post-agent input, adding show_ui function calls
and replacing [terminate] actions with [clarification].
"""

import json
import argparse
import os
from pathlib import Path


def extract_model_name(input_path):
    """Extract model name from the input path."""
    # Extract model name from path like /output/ui_interaction/GPT_4_1/final_results.jsonl
    path_parts = Path(input_path).parts
    for i, part in enumerate(path_parts):
        if part == "ui_interaction" and i + 1 < len(path_parts):
            return path_parts[i + 1]
    return "unknown_model"


def create_show_ui_step(interaction_json, step_num):
    """Create the show_ui step with proper formatting including step_num"""
    return {
        "step_num": step_num,
        "thought": "Now, I need to generate typescript code to render an UI to interact user for clarification.",
        "action": str(
            {
                "type": "function",
                "function": {
                    "name": "show_ui",
                    "description": "Display UI for enabling calendar permissions for StudySpark's Routine Planner feature",
                    "arguments": {"type": "object", "properties": {}, "required": []},
                },
            }
        ),
        "observation": [interaction_json],
    }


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


def process_entry(entry):
    """Process a single entry from the JSONL file"""
    # Replace [terminate] with [clarification] in agent_history
    for step in entry.get("agent_history", []):
        if step.get("action") == "[terminate]":
            step["action"] = "[clarification]"

    # Get the interaction_json
    interaction_json = entry.get("interaction_json", {})

    # Get the current agent_history
    agent_history = entry.get("agent_history", [])

    # Create and add the show_ui step
    show_ui_step = create_show_ui_step(interaction_json, len(agent_history) + 1)
    agent_history.append(show_ui_step)

    return entry


def process_jsonl_file(input_file, output_file):
    """Process a single JSONL file - always processes all lines in order."""
    print(f"Processing {input_file} -> {output_file}")

    # Ensure output directory exists
    os.makedirs(os.path.dirname(output_file), exist_ok=True)

    # Clear output file to ensure correct ordering
    if os.path.exists(output_file):
        print(f"⚠️  Output file exists, will OVERWRITE to ensure correct ordering: {output_file}")
        os.remove(output_file)

    # Load all lines
    with open(input_file, "r", encoding="utf-8") as infile:
        lines = [line.strip() for line in infile if line.strip()]

    # Process all lines in order
    all_lines = [(line, idx) for idx, line in enumerate(lines)]

    print(f"Processing {len(all_lines)} items in order...")

    # Process all lines in order
    for line, idx in all_lines:
        try:
            data = json.loads(line)

            # Process the entry
            processed_data = process_entry(data)

            # Add processing status
            processed_data["processing_status"] = "success"

            # Write processed data immediately with append mode
            with open(output_file, "a", encoding="utf-8") as outfile:
                outfile.write(json.dumps(processed_data, ensure_ascii=False) + "\n")
                outfile.flush()

            print(f"Processed and saved item #{idx}")

        except json.JSONDecodeError as e:
            print(f"Error parsing JSON on line {idx}: {e}")
            # Write error entry
            error_data = {
                "processing_status": "error",
                "error": f"JSON decode error: {str(e)}",
            }
            with open(output_file, "a", encoding="utf-8") as outfile:
                outfile.write(json.dumps(error_data, ensure_ascii=False) + "\n")
                outfile.flush()
            continue
        except Exception as e:
            print(f"Error processing line {idx}: {e}")
            # Try to write error entry with original data if available
            try:
                data = json.loads(line)
                data["processing_status"] = "error"
                data["error"] = str(e)
                with open(output_file, "a", encoding="utf-8") as outfile:
                    outfile.write(json.dumps(data, ensure_ascii=False) + "\n")
                    outfile.flush()
            except:
                pass
            continue

    print(f"Processing complete! Successfully processed: {len(all_lines)} items in correct order")


def main():
    parser = argparse.ArgumentParser(
        description="Post-agent preprocessing for UI interaction data"
    )
    parser.add_argument(
        "--input",
        default="/path/to/output/ui_interaction/final_results.jsonl",
        help="Input JSONL file path",
    )
    parser.add_argument(
        "--output",
        help="Output JSONL file path (if not specified, will be auto-generated)",
    )

    args = parser.parse_args()

    # Auto-generate output path if not provided
    if args.output is None:
        model_name = extract_model_name(args.input)
        base_dir = "/path/to/output/post_agent"
        if model_name and model_name != "unknown_model":
            output_dir = os.path.join(base_dir, model_name)
        else:
            # Do not create an 'unknown_model' folder; place file directly in base_dir
            output_dir = base_dir
        args.output = os.path.join(output_dir, "post_agent_input.jsonl")

    # Validate input file exists
    if not os.path.exists(args.input):
        print(f"Error: Input file {args.input} does not exist")
        return 1

    # Process the file
    try:
        process_jsonl_file(args.input, args.output)
        print(f"Successfully processed {args.input}")
        print(f"Output written to {args.output}")
        return 0
    except Exception as e:
        print(f"Error processing file: {e}")
        return 1


if __name__ == "__main__":
    exit(main())
