#!/usr/bin/env python3
"""
HuggingFace Dataset Downloader
Downloads datasets from HuggingFace using hf CLI tool.

Usage:
    python dataset_downloader.py <dataset_name> [split]
    
Example:
    python dataset_downloader.py humaneval test
    python dataset_downloader.py mbpp  # defaults to 'test' split
"""

import argparse
import os
import sys
import subprocess
from pathlib import Path

os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"  # 镜像网站
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"  # 开启加速


# Predefined dataset mappings
DATASET_CONFIGS = {
    "humaneval": "openai/openai_humaneval",
    "mbpp": "google-research-datasets/mbpp",
    "apps": "codeparrot/apps",
    "codecontests": "deepmind/code_contests",
    "codecontests_plus": "ByteDance-Seed/Code-Contests-Plus",
    "livecodebench": "deepmind/code_contests"
}


def download_dataset(dataset_name: str, split: str = "test"):
    """
    Download a dataset from HuggingFace using hf CLI tool.
    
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
        # Create output directory
        output_dir = Path(__file__).parent.parent / "datasets" / dataset_name
        output_dir.mkdir(parents=True, exist_ok=True)
        
        print(f"Saving to: {output_dir}")
        
        # Build hf download command
        cmd = [
            "hf",
            "download",
            "--repo-type", "dataset",
            "--local-dir", str(output_dir),
            hf_dataset_id
        ]
        
        # Add split-specific file pattern if needed
        # Most datasets have files like: data/train-*.parquet, data/test-*.parquet
        # We'll download all files and let the user filter if needed
        
        print(f"Running command: {' '.join(cmd)}")
        print("-" * 80)
        
        # Execute the command
        result = subprocess.run(cmd, check=True, text=True)
        
        print("-" * 80)
        print(f"Successfully downloaded dataset to {output_dir}")
        print(f"\nNote: The dataset files are downloaded in their original format.")
        print(f"You may need to process them further depending on the dataset structure.")
        
    except subprocess.CalledProcessError as e:
        print(f"Error downloading dataset: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}")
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
    
    download_dataset(args.dataset_name, args.split)


if __name__ == "__main__":
    main()
