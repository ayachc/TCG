"""Select the best patch version and emit a SWE-bench prediction JSONL row."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def choose_patch(trajectory_path: Path) -> tuple[str, dict]:
    best: tuple[float, int, str, dict] | None = None
    with trajectory_path.open("r", encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            item = json.loads(line)
            iteration = item["iteration"]
            if not isinstance(iteration, int) or not 0 <= iteration <= 5:
                raise ValueError(f"Invalid iteration on line {line_number}")
            patch_path = (trajectory_path.parent / item["patch_file"]).resolve()
            report_path = (trajectory_path.parent / item["report_file"]).resolve()
            patch = patch_path.read_text(encoding="utf-8")
            if not patch.startswith("diff --git "):
                raise ValueError(f"Patch on line {line_number} is not a git diff: {patch_path}")
            report = json.loads(report_path.read_text(encoding="utf-8"))
            passed, total = report["passed"], report["total"]
            if not isinstance(passed, int) or not isinstance(total, int) or total <= 0 or not 0 <= passed <= total:
                raise ValueError(f"Invalid test counts in {report_path}")
            score = passed / total
            if best is None or (score, iteration) > (best[0], best[1]):
                best = (score, iteration, patch, report)
    if best is None:
        raise ValueError("Trajectory is empty")
    return best[2], {"iteration": best[1], "pass_rate": best[0], "report": best[3]}


def write_prediction(path: Path, instance_id: str, model: str, patch: str) -> None:
    predictions: dict[str, dict] = {}
    if path.exists():
        with path.open("r", encoding="utf-8") as source:
            for line in source:
                if line.strip():
                    row = json.loads(line)
                    predictions[row["instance_id"]] = row
    predictions[instance_id] = {
        "instance_id": instance_id,
        "model_name_or_path": model,
        "model_patch": patch,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as destination:
        for key in sorted(predictions):
            destination.write(json.dumps(predictions[key], ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trajectory", type=Path, required=True, help="JSONL of patch/report paths, one per version")
    parser.add_argument("--instance-id", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    patch, choice = choose_patch(args.trajectory)
    write_prediction(args.output, args.instance_id, args.model, patch)
    print(f"Wrote {args.instance_id} from iteration {choice['iteration']} (curated pass rate {choice['pass_rate']:.3f})")


if __name__ == "__main__":
    main()
