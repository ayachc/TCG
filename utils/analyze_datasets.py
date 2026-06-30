#!/usr/bin/env python3
"""
Dataset Format Analyzer
Analyzes all JSONL datasets in the datasets directory and displays their structure.
"""

import json
from pathlib import Path
import zlib
import pickle
import base64


def truncate_string(value, max_length=0):
    """Truncate string to specified length."""
    if len(value) > max_length:
        return value[:max_length] + "..."
    return value


def analyze_structure(obj, max_depth=5, current_depth=0, max_length=0):
    """
    Recursively analyze the structure of a JSON object.
    Returns a dictionary representing the structure with truncated values.
    """
    if current_depth >= max_depth:
        return "<max depth reached>"

    if isinstance(obj, str):
        try:
            obj=json.loads(obj)
        except:
            pass
        try:
            obj=json.loads(
                    pickle.loads(
                        zlib.decompress(
                            base64.b64decode(obj.encode("utf-8"))  # type: ignore
                        )
                    )
                )
        except:
            pass
    
    if isinstance(obj, dict):
        result = {}
        for key, value in obj.items():
            result[key] = analyze_structure(value, max_depth, current_depth + 1, max_length)
        return result
    
    elif isinstance(obj, list):
        if len(obj) == 0:
            return []
        # Show structure of first element and indicate list length
        first_elem_structure = analyze_structure(obj[0], max_depth, current_depth + 1, max_length)
        return {
            "_type": "list",
            "_length": len(obj),
            "_first_element": first_elem_structure
        }
    
    elif isinstance(obj, str):
        return {
            "_type": "string",
            "_length": len(obj),
            "_preview": truncate_string(obj, max_length)
        }
    
    elif isinstance(obj, (int, float)):
        return {
            "_type": type(obj).__name__,
            "_value": obj
        }
    
    elif isinstance(obj, bool):
        return {
            "_type": "bool",
            "_value": obj
        }
    
    elif obj is None:
        return {
            "_type": "null",
            "_value": None
        }
    
    else:
        return {
            "_type": type(obj).__name__,
            "_value": str(obj)[:max_length]
        }


def print_structure(structure, indent=0, prefix=""):
    """Pretty print the structure with proper indentation."""
    indent_str = "  " * indent
    
    if isinstance(structure, dict):
        # Check if this is a type descriptor
        if "_type" in structure:
            type_name = structure["_type"]
            
            if type_name == "string":
                print(f'{indent_str}{prefix}<string, len={structure["_length"]}> "{structure["_preview"]}"')
            elif type_name == "list":
                print(f'{indent_str}{prefix}<list, len={structure["_length"]}>')
                print_structure(structure["_first_element"], indent + 1, "[0]: ")
            elif type_name in ["int", "float", "bool", "null"]:
                print(f'{indent_str}{prefix}<{type_name}> {structure["_value"]}')
            else:
                print(f'{indent_str}{prefix}<{type_name}> {structure.get("_value", "")}')
        else:
            # Regular dictionary
            for key, value in structure.items():
                if isinstance(value, dict) and "_type" in value:
                    print_structure(value, indent, f"{key}: ")
                else:
                    print(f"{indent_str}{key}:")
                    print_structure(value, indent + 1)
    else:
        print(f"{indent_str}{prefix}{structure}")


def analyze_jsonl_file(file_path):
    """Analyze the first line of a JSONL file and return its structure."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            first_line = f.readline().strip()
            if not first_line:
                return None
            
            data = json.loads(first_line)
            structure = analyze_structure(data)
            
            return structure
    except Exception as e:
        return {"error": str(e)}


def main():
    """Main function to analyze all datasets."""
    datasets_dir = Path(__file__).parent.parent / "datasets"
    
    if not datasets_dir.exists():
        print(f"Datasets directory not found: {datasets_dir}")
        return
    
    # Find all JSONL files
    jsonl_files = sorted(datasets_dir.rglob("*.jsonl"))
    
    if not jsonl_files:
        print("No JSONL files found in datasets directory")
        return
    
    print("=" * 80)
    print("DATASET FORMAT ANALYSIS")
    print("=" * 80)
    print()
    
    for jsonl_file in jsonl_files:
        # Get relative path from datasets directory
        rel_path = jsonl_file.relative_to(datasets_dir)
        dataset_name = rel_path.parts[0]
        split_name = rel_path.stem
        
        print(f"Dataset: {dataset_name}")
        print(f"Split: {split_name}")
        print(f"File: {rel_path}")
        print("-" * 80)
        
        structure = analyze_jsonl_file(jsonl_file)
        
        if structure:
            print("JSON Structure (recursive, first 50 chars of strings):")
            print()
            print_structure(structure, indent=1)
        else:
            print("  (Empty file or no data)")
        
        print()
        print("=" * 80)
        print()


if __name__ == "__main__":
    main()
