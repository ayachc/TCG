#!/usr/bin/env python3
"""
HuggingFace Dataset Downloader
Downloads datasets from HuggingFace and saves them in JSONL format.

Usage:
    python dataset_downloader.py <dataset_name> [split]
    
Example:
    python dataset_downloader.py humaneval test
    python dataset_downloader.py mbpp  # defaults to 'test' split
"""

import argparse
import json
import os
import sys
from pathlib import Path
from datasets import load_dataset


# Predefined dataset mappings
DATASET_CONFIGS = {
    "humaneval": "openai/openai_humaneval",
    "mbpp": "google-research-datasets/mbpp",
    "apps": "codeparrot/apps",
    "codecontests": "deepmind/code_contests",
    "codecontests_plus": "ByteDance-Seed/Code-Contests-Plus",
    "livecodebench": "deepmind/code_contests"
}


def download_and_save_dataset(dataset_name: str, split: str = "test"):
    """
    Download a dataset from HuggingFace and save it as JSONL format.
    
    Args:
        dataset_name: Name of the dataset (key from DATASET_CONFIGS)
        split: Dataset split to download (default: "test")
    """
    # Validate dataset name
    if dataset_name not in DATASET_CONFIGS:
        print(f"Warning: Unknown dataset '{dataset_name}'")
        print(f"Available datasets: {', '.join(DATASET_CONFIGS.keys())}")
        print(f"Using dataset '{dataset_name}' as path")
        hf_dataset_id = dataset_name
    else:
        # Get the HuggingFace dataset identifier
        hf_dataset_id = DATASET_CONFIGS[dataset_name]
    
    
    print(f"Downloading dataset: {dataset_name} ({hf_dataset_id})")
    print(f"Split: {split}")
    
    try:
        # Load the dataset
        dataset = load_dataset(hf_dataset_id, split=split)
        
        # Create output directory
        output_dir = Path(__file__).parent.parent / "datasets" / dataset_name
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Define output file path
        output_file = output_dir / f"{split}.jsonl"
        
        print(f"Saving to: {output_file}")
        
        # Save dataset as JSONL
        with open(output_file, 'w', encoding='utf-8') as f:
            for example in dataset:
                json_line = json.dumps(example, ensure_ascii=False)
                f.write(json_line + '\n')
        
        print(f"Successfully saved {len(dataset)} examples to {output_file}")
        
    except Exception as e:
        print(f"Error downloading or saving dataset: {e}")
        sys.exit(1)


def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(
        description="Download HuggingFace datasets and save as JSONL",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Available datasets:
{chr(10).join(f"  - {name}: {path}" for name, path in DATASET_CONFIGS.items())}

Examples:
  python dataset_downloader.py humaneval test
  python dataset_downloader.py mbpp
        """
    )
    
    parser.add_argument(
        "dataset_name",
        type=str,
        help="Name of the dataset to download"
    )
    
    parser.add_argument(
        "split",
        type=str,
        nargs='?',
        default="test",
        help="Dataset split to download (default: test)"
    )
    
    args = parser.parse_args()
    
    download_and_save_dataset(args.dataset_name, args.split)


if __name__ == "__main__":
    main()
