"""Run curated pytest cases against a candidate issue patch.

Invoke this inside the issue's prepared, isolated Python environment.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path


def verify(repo: Path, manifest: dict, timeout: float) -> dict:
    if importlib.util.find_spec("pytest") is None:
        raise RuntimeError("pytest is required in the prepared issue environment")
    cases = [
        (kind, row)
        for kind, key in (
            ("unit", "selected_unit_tests"),
            ("property", "selected_property_tests"),
        )
        for row in manifest.get(key, [])
    ]
    if not cases:
        raise ValueError("Curated manifest contains no tests")

    results = []
    for kind, row in cases:
        nodeid = row["nodeid"]
        try:
            completed = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "--tb=short", "--disable-warnings", nodeid],
                cwd=repo,
                text=True,
                capture_output=True,
                timeout=timeout,
                check=False,
            )
            if completed.returncode not in (0, 1):
                details = (completed.stdout + completed.stderr)[-12000:]
                raise RuntimeError(f"pytest could not run {nodeid} (exit {completed.returncode}):\n{details}")
            status = "passed" if completed.returncode == 0 else "failed"
            feedback = (completed.stdout + completed.stderr)[-12000:]
            exit_code = completed.returncode
        except subprocess.TimeoutExpired as error:
            status = "timeout"
            feedback = f"Test exceeded {timeout} seconds: {error}"
            exit_code = None
        results.append(
            {
                "id": row["id"],
                "kind": kind,
                "nodeid": nodeid,
                "status": status,
                "exit_code": exit_code,
                "feedback": feedback,
            }
        )
    passed = sum(row["status"] == "passed" for row in results)
    return {
        "passed": passed,
        "total": len(results),
        "pass_rate": passed / len(results),
        "all_passed": passed == len(results),
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--curated", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=120.0, help="Seconds per pytest node")
    args = parser.parse_args()
    repo = args.repo.resolve()
    if not repo.is_dir():
        parser.error("--repo must be an existing directory")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    manifest = json.loads(args.curated.read_text(encoding="utf-8"))
    report = verify(repo, manifest, args.timeout)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{report['passed']}/{report['total']} curated tests passed")


if __name__ == "__main__":
    main()
