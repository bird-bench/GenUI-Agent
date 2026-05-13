#!/usr/bin/env python3
"""
Join script to merge query tools data with filtered trajectory data.
Performs a left join on beam_id and domain fields.
"""

import json
import argparse
import sys
from pathlib import Path
from typing import Dict, List, Any, Optional


def load_jsonl(file_path: str) -> List[Dict[str, Any]]:
    """Load data from a JSONL file."""
    data = []
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    data.append(json.loads(line))
                except json.JSONDecodeError as e:
                    print(f"Warning: Failed to parse JSON on line {line_num}: {e}")
                    continue
    except FileNotFoundError:
        print(f"Error: File not found: {file_path}")
        sys.exit(1)
    except IOError as e:
        print(f"Error: Failed to read file {file_path}: {e}")
        sys.exit(1)
    
    return data


def save_jsonl(data: List[Dict[str, Any]], file_path: str) -> None:
    """Save data to a JSONL file."""
    try:
        # Create output directory if it doesn't exist
        output_dir = Path(file_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            for item in data:
                f.write(json.dumps(item, ensure_ascii=False) + '\n')
    except IOError as e:
        print(f"Error: Failed to write file {file_path}: {e}")
        sys.exit(1)


def build_query_tools_index(query_tools_data: List[Dict[str, Any]]) -> Dict[tuple, Dict[str, Any]]:
    """
    Build an index for query tools data by (beam_id, domain) for fast lookup.
    
    Args:
        query_tools_data: List of query tools records
        
    Returns:
        Dictionary mapping (beam_id, domain) tuples to query tools records
    """
    index = {}
    
    for record in query_tools_data:
        beam_id = record.get('beam_id')
        domain = record.get('domain')
        
        if beam_id is None or domain is None:
            print(f"Warning: Skipping query tools record with missing beam_id or domain: {record}")
            continue
            
        key = (beam_id, domain)
        if key in index:
            print(f"Warning: Duplicate (beam_id={beam_id}, domain={domain}) found in query tools data")
        
        index[key] = record
    
    return index


def join_data(trajectories: List[Dict[str, Any]], 
              query_tools_index: Dict[tuple, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Perform left join: append query_tool data to trajectory records based on beam_id and domain.
    
    Args:
        trajectories: List of trajectory records (left table)
        query_tools_index: Index of query tools data by (beam_id, domain)
        
    Returns:
        List of joined records
    """
    joined_data = []
    matched_count = 0
    unmatched_count = 0
    
    for trajectory in trajectories:
        beam_id = trajectory.get('beam_id')
        domain = trajectory.get('domain')
        
        if beam_id is None or domain is None:
            print(f"Warning: Trajectory record missing beam_id or domain: {trajectory.get('user_id', 'unknown')}")
            unmatched_count += 1
            # Keep the original trajectory record without query tools
            joined_data.append(trajectory.copy())
            continue
        
        lookup_key = (beam_id, domain)
        
        # Create a copy of the trajectory record
        joined_record = trajectory.copy()
        
        # Try to find matching query tools
        if lookup_key in query_tools_index:
            query_tools_record = query_tools_index[lookup_key]
            
            # Add query tools data to the trajectory record
            joined_record['query_tool'] = query_tools_record.get('query_tool', [])
            joined_record['calculation_tool'] = query_tools_record.get('calculation_tool', [])
            joined_record['action_tool'] = query_tools_record.get('action_tool', [])
            joined_record['processing_status'] = query_tools_record.get('processing_status', 'unknown')
            
            matched_count += 1
        else:
            # No matching query tools found - add empty lists
            joined_record['query_tool'] = []
            joined_record['calculation_tool'] = []
            joined_record['action_tool'] = []
            joined_record['processing_status'] = 'no_query_tools'
            
            unmatched_count += 1
        
        joined_data.append(joined_record)
    
    print(f"Join complete: {matched_count} matched, {unmatched_count} unmatched")
    return joined_data


def main():
    """Main function to handle command line arguments and perform the join operation."""
    parser = argparse.ArgumentParser(
        description='Join query tools data with filtered trajectory data on beam_id and domain',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s input.jsonl query_tools.jsonl output.jsonl
  %(prog)s trajectory_data.jsonl tools_data.jsonl joined_output.jsonl

This script performs a left join, keeping all trajectory records and adding 
query_tool information where matches are found on (beam_id, domain).
        """
    )
    
    parser.add_argument(
        'trajectory_file',
        help='Path to the filtered trajectory JSONL file (left table)'
    )
    
    parser.add_argument(
        'query_tools_file', 
        help='Path to the query tools JSONL file (right table)'
    )
    
    parser.add_argument(
        'output_file',
        help='Path to the output joined JSONL file'
    )
    
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose output'
    )
    
    args = parser.parse_args()
    
    # Validate input files exist
    for file_path in [args.trajectory_file, args.query_tools_file]:
        if not Path(file_path).exists():
            print(f"Error: Input file does not exist: {file_path}")
            sys.exit(1)
    
    if args.verbose:
        print(f"Loading trajectory data from: {args.trajectory_file}")
    trajectories = load_jsonl(args.trajectory_file)
    print(f"Loaded {len(trajectories)} trajectory records")
    
    if args.verbose:
        print(f"Loading query tools data from: {args.query_tools_file}")
    query_tools_data = load_jsonl(args.query_tools_file)
    print(f"Loaded {len(query_tools_data)} query tools records")
    
    # Build index for fast lookup
    if args.verbose:
        print("Building query tools index...")
    query_tools_index = build_query_tools_index(query_tools_data)
    print(f"Built index with {len(query_tools_index)} unique (beam_id, domain) combinations")
    
    # Perform the join
    if args.verbose:
        print("Performing left join...")
    joined_data = join_data(trajectories, query_tools_index)
    
    # Save results
    if args.verbose:
        print(f"Saving joined data to: {args.output_file}")
    save_jsonl(joined_data, args.output_file)
    print(f"Successfully saved {len(joined_data)} joined records to {args.output_file}")
    
    # Show file sizes for comparison
    if args.verbose:
        input_size = Path(args.trajectory_file).stat().st_size
        output_size = Path(args.output_file).stat().st_size
        print(f"Input file size: {input_size:,} bytes")
        print(f"Output file size: {output_size:,} bytes")


if __name__ == "__main__":
    main()
