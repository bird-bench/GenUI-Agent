#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os
import json
import sys
from pathlib import Path

def remove_low_quality_entries(input_file, output_dir):
    """
    Remove entries where user_task equals "user_task" from a JSONL file.
    
    Args:
        input_file (str): Path to the input JSONL file
        output_dir (str): Directory to save the cleaned file
    """
    
    # Validate input file exists
    if not os.path.exists(input_file):
        print(f"Error: Input file not found: {input_file}")
        return False
    
    # Create output directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)
    
    # Generate output filename
    input_filename = Path(input_file).name
    base_name = input_filename.replace('.jsonl', '')
    output_file = os.path.join(output_dir, f"{base_name}_cleaned.jsonl")
    
    # Counters
    total_entries = 0
    removed_entries = 0
    kept_entries = 0
    
    print(f"Processing file: {input_file}")
    print(f"Output will be saved to: {output_file}")
    print("-" * 50)
    
    try:
        with open(input_file, 'r', encoding='utf-8') as infile, \
             open(output_file, 'w', encoding='utf-8') as outfile:
            
            for line_num, line in enumerate(infile, 1):
                line = line.strip()
                if not line:
                    continue
                
                try:
                    data = json.loads(line)
                    total_entries += 1
                    
                    # Check if user_task equals "user_task"
                    if data.get("user_task") == "user_task":
                        removed_entries += 1
                        print(f"Removing entry {line_num}: user_task='user_task'")
                    else:
                        kept_entries += 1
                        # Write the entry to output file
                        outfile.write(json.dumps(data, ensure_ascii=False) + '\n')
                
                except json.JSONDecodeError as e:
                    print(f"Warning: Skipping invalid JSON on line {line_num}: {e}")
                    continue
    
    except Exception as e:
        print(f"Error processing file: {e}")
        return False
    
    # Print summary
    print("-" * 50)
    print("Processing completed!")
    print(f"Total entries processed: {total_entries}")
    print(f"Entries removed: {removed_entries}")
    print(f"Entries kept: {kept_entries}")
    print(f"Cleaned file saved to: {output_file}")
    
    return True

def main():
    if len(sys.argv) < 3:
        print("Usage: python remove_low_quality.py <input_file> <output_dir>")
        print()
        print("Example:")
        print("  python remove_low_quality.py /path/to/bench/input.jsonl /path/to/bench")
        sys.exit(1)

    input_file = sys.argv[1]
    output_dir = sys.argv[2]

    print(f"Input file: {input_file}")
    print(f"Output directory: {output_dir}")
    print("=" * 60)

    success = remove_low_quality_entries(input_file, output_dir)
    
    if success:
        print("\nScript completed successfully!")
    else:
        print("\nScript failed!")
        sys.exit(1)

if __name__ == "__main__":
    main()
