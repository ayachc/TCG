"""Sample 100 local SWE-bench Verified instances with seed 42.

The input is an already downloaded JSONL export of the Verified test split.
No network access or dataset loading is performed here.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path


SEED = 42
SAMPLE_SIZE = 100
REQUIRED_FIELDS = ("instance_id", "repo", "base_commit", "problem_statement")


def sample_verified(input_path: Path, output_path: Path) -> list[dict]:
    records: list[dict] = []
    seen: set[str] = set()
    with input_path.open("r", encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number}: {exc}") from exc
            if not isinstance(item, dict):
                raise ValueError(f"Line {line_number} is not a JSON object")
            missing = [name for name in REQUIRED_FIELDS if not item.get(name)]
            if missing:
                raise ValueError(f"Line {line_number} lacks required fields: {missing}")
            instance_id = item["instance_id"]
            if instance_id in seen:
                raise ValueError(f"Duplicate instance_id: {instance_id}")
            seen.add(instance_id)
            records.append(item)

    if len(records) < SAMPLE_SIZE:
        raise ValueError(f"Need at least {SAMPLE_SIZE} instances; found {len(records)}")

    selected = random.Random(SEED).sample(records, SAMPLE_SIZE)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as destination:
        for item in selected:
            destination.write(json.dumps(item, ensure_ascii=False) + "\n")
    return selected


def main() -> None:
    directory = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=directory / "verified.jsonl")
    parser.add_argument("--output", type=Path, default=directory / "verified100.jsonl")
    args = parser.parse_args()
    selected = sample_verified(args.input, args.output)
    print(f"Wrote {len(selected)} instances to {args.output} (seed={SEED})")


if __name__ == "__main__":
    main()
