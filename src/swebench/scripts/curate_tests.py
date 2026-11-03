"""Syntax-check and cross-validate generated SWE-bench tests.

Run this script inside the isolated environment used for the issue repository:
property checker code supplied in the input is executed in a subprocess.
"""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
from pathlib import Path
from typing import Any


CHECKER_RUNNER = r"""
import contextlib
import io
import json
import sys

payload = json.load(sys.stdin)
namespace = {}
try:
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(payload["code"], "<property_checker>", "exec"), namespace)
        result = namespace["check_property"](payload["input"], payload["output"])
    print(json.dumps({"passed": bool(result)}))
except Exception as error:
    print(json.dumps({"error": f"{type(error).__name__}: {error}"}))
"""


def _test_source(repo: Path, row: dict[str, Any]) -> Path:
    relative = Path(row["test_file"])
    if relative.is_absolute():
        raise ValueError("test_file must be relative to --repo")
    path = (repo / relative).resolve()
    if not path.is_relative_to(repo):
        raise ValueError(f"test_file escapes --repo: {relative}")
    return path


def _validate_nodeid(row: dict[str, Any], tree: ast.Module) -> None:
    parts = row["nodeid"].split("::")
    if Path(parts[0]) != Path(row["test_file"]) or len(parts) < 2:
        raise ValueError("nodeid must point to a test in test_file")
    body = tree.body
    for part in parts[1:]:
        name = part.split("[", 1)[0]
        node = next(
            (
                candidate
                for candidate in body
                if isinstance(candidate, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                and candidate.name == name
            ),
            None,
        )
        if node is None:
            raise ValueError(f"nodeid target {name!r} is absent from test_file")
        body = node.body if isinstance(node, ast.ClassDef) else []


def validate_tests(data: dict[str, Any], repo: Path) -> tuple[list[dict], list[dict], list[dict]]:
    """Return syntactically valid unit/property tests and diagnostics."""
    units: list[dict] = []
    properties: list[dict] = []
    invalid: list[dict] = []
    identifiers: set[str] = set()

    for kind, key, destination in (
        ("unit", "unit_tests", units),
        ("property", "property_tests", properties),
    ):
        rows = data.get(key, [])
        if not isinstance(rows, list):
            raise ValueError(f"{key} must be a list")
        for index, row in enumerate(rows):
            if not isinstance(row, dict):
                raise ValueError(f"{key}[{index}] must be an object")
            identifier = row.get("id")
            if not isinstance(identifier, str) or not identifier or identifier in identifiers:
                raise ValueError(f"{key}[{index}] needs a unique nonempty id")
            identifiers.add(identifier)
            for field in ("test_file", "nodeid"):
                if not isinstance(row.get(field), str) or not row[field]:
                    raise ValueError(f"{key}[{index}] needs {field}")
            if kind == "unit" and ("input" not in row or "output" not in row):
                raise ValueError(f"{key}[{index}] needs input and output")
            if kind == "property" and not isinstance(row.get("code"), str):
                raise ValueError(f"{key}[{index}] needs checker code")
            try:
                source_file = _test_source(repo, row)
                source = source_file.read_text(encoding="utf-8")
                tree = ast.parse(source, filename=str(source_file))
                _validate_nodeid(row, tree)
                if kind == "property":
                    tree = ast.parse(row["code"], filename=f"{identifier}:checker")
                    if not any(
                        isinstance(node, ast.FunctionDef)
                        and node.name == "check_property"
                        for node in tree.body
                    ):
                        raise ValueError("checker must define check_property(test_input, user_code_output)")
            except (OSError, SyntaxError, UnicodeError, ValueError) as error:
                invalid.append({"id": identifier, "kind": kind, "error": str(error)})
                continue
            destination.append(row)
    return units, properties, invalid


def cross_validate(
    units: list[dict], properties: list[dict], repo: Path, timeout: float
) -> tuple[list[list[bool]], list[dict]]:
    matrix: list[list[bool]] = []
    errors: list[dict] = []
    for unit in units:
        row: list[bool] = []
        for prop in properties:
            payload = {"code": prop["code"], "input": unit["input"], "output": unit["output"]}
            try:
                result = subprocess.run(
                    [sys.executable, "-I", "-c", CHECKER_RUNNER],
                    cwd=repo,
                    input=json.dumps(payload),
                    text=True,
                    capture_output=True,
                    timeout=timeout,
                    check=False,
                )
                response = json.loads(result.stdout)
                passed = result.returncode == 0 and response.get("passed") is True
                if "error" in response:
                    errors.append({"unit_id": unit["id"], "property_id": prop["id"], "error": response["error"]})
            except (subprocess.TimeoutExpired, json.JSONDecodeError, OSError) as error:
                passed = False
                errors.append({"unit_id": unit["id"], "property_id": prop["id"], "error": str(error)[:500]})
            row.append(passed)
        matrix.append(row)
    return matrix, errors


def _otsu_threshold(scores: list[float]) -> float:
    unique = sorted(set(scores))
    if len(unique) < 2:
        return unique[0] if unique else 0.0
    best_threshold = unique[0]
    best_variance = -1.0
    for threshold in unique[:-1]:
        lower = [score for score in scores if score <= threshold]
        higher = [score for score in scores if score > threshold]
        mean_lower = sum(lower) / len(lower)
        mean_higher = sum(higher) / len(higher)
        between_class_variance = (
            len(lower) * len(higher) / (len(scores) ** 2) * (mean_lower - mean_higher) ** 2
        )
        if between_class_variance > best_variance:
            best_threshold = threshold
            best_variance = between_class_variance
    return best_threshold


def _select(rows: list[dict], scores: list[float]) -> tuple[list[dict], float]:
    if not rows:
        return [], 0.0
    threshold = _otsu_threshold(scores)
    ranked = [{**row, "score": score} for row, score in zip(rows, scores)]
    selected = [row for row in ranked if row["score"] > threshold]
    if not selected:
        selected = [ranked[max(range(len(ranked)), key=lambda index: scores[index])]]
    selected.sort(key=lambda row: row["score"], reverse=True)
    return selected, threshold


def curate(units: list[dict], properties: list[dict], matrix: list[list[bool]]) -> dict[str, Any]:
    unit_scores = [float(sum(row)) for row in matrix]
    if len(set(unit_scores)) > 1:
        minimum, maximum = min(unit_scores), max(unit_scores)
        weights = [2 * (score - minimum) / (maximum - minimum) - 1 for score in unit_scores]
    else:
        weights = [0.0 for _ in unit_scores]
    property_scores = [
        sum(weight if row[index] else -weight for weight, row in zip(weights, matrix))
        for index in range(len(properties))
    ]
    selected_units, unit_threshold = _select(units, unit_scores)
    selected_properties, property_threshold = _select(properties, property_scores)
    return {
        "selected_unit_tests": selected_units,
        "selected_property_tests": selected_properties,
        "unit_scores": unit_scores,
        "property_scores": property_scores,
        "unit_threshold": unit_threshold,
        "property_threshold": property_threshold,
        "cross_validation_matrix": matrix,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Generated test manifest JSON")
    parser.add_argument("--repo", type=Path, required=True, help="Isolated issue repository checkout")
    parser.add_argument("--output", type=Path, help="Curated test manifest JSON")
    parser.add_argument("--syntax-only", action="store_true")
    parser.add_argument("--timeout", type=float, default=2.0, help="Seconds per cross-test pair")
    args = parser.parse_args()
    repo = args.repo.resolve()
    if not repo.is_dir():
        parser.error("--repo must be an existing directory")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    if not args.syntax_only and args.output is None:
        parser.error("--output is required unless --syntax-only is set")

    data = json.loads(args.input.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        parser.error("--input must contain a JSON object")
    units, properties, invalid = validate_tests(data, repo)
    if args.syntax_only:
        print(json.dumps({"valid_unit_tests": len(units), "valid_property_tests": len(properties), "invalid": invalid}, indent=2))
        if invalid:
            raise SystemExit(1)
        return

    matrix, errors = cross_validate(units, properties, repo, args.timeout)
    result = curate(units, properties, matrix)
    result["invalid_tests"] = invalid
    result["cross_validation_errors"] = errors
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Selected {len(result['selected_unit_tests'])} unit and {len(result['selected_property_tests'])} property tests")


if __name__ == "__main__":
    main()
