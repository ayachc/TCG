"""Cross-type validation and adaptive confidence-based test selection."""

import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

from tqdm import tqdm

from final_method_v4.execution import prepare_case, run_property_checker, task_signature
from utils.utils import import_result_from_file, save_result_to_file


def worker_cross_validate(
    args: Tuple[int, List[Dict[str, Any]], List[Dict[str, Any]], str]
) -> Tuple[int, List[List[bool]]]:
    index, unit_tests, checkers, test_type = args
    matrix = []
    for test in unit_tests:
        test_input, expected_output = prepare_case(
            test["input"], test["output"], test_type
        )
        row = []
        for checker in checkers:
            passed, _ = run_property_checker(
                checker.get("code", ""), test_input, expected_output
            )
            row.append(passed)
        matrix.append(row)
    return index, matrix


def otsu_threshold(scores: Sequence[float]) -> float:
    """Choose the split with maximum between-class variance."""
    if not scores:
        return 0.0
    unique = sorted(set(scores))
    if len(unique) == 1:
        return float(unique[0])
    best_threshold = unique[0]
    best_variance = -1.0
    count = len(scores)
    for threshold in unique[:-1]:
        low = [score for score in scores if score <= threshold]
        high = [score for score in scores if score > threshold]
        low_weight = len(low) / count
        high_weight = len(high) / count
        variance = low_weight * high_weight * (
            sum(low) / len(low) - sum(high) / len(high)
        ) ** 2
        if variance > best_variance:
            best_threshold = threshold
            best_variance = variance
    return float(best_threshold)


def _select(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not candidates:
        return []
    threshold = otsu_threshold([candidate["score"] for candidate in candidates])
    selected = [candidate for candidate in candidates if candidate["score"] > threshold]
    if not selected:
        selected = [max(candidates, key=lambda candidate: candidate["score"])]
    return sorted(selected, key=lambda candidate: candidate["score"], reverse=True)


def _signed_weights(scores: List[float]) -> List[float]:
    if not scores:
        return []
    low, high = min(scores), max(scores)
    if low == high:
        return [0.0] * len(scores)
    return [2.0 * (score - low) / (high - low) - 1.0 for score in scores]


def select_tests_and_checkers(
    config: Dict[str, Any], dataset: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    output_dir = Path(config["output_dir"]) / "final_method_v4"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = str(output_dir / "step4_selection.jsonl")
    if config.get("continue_existing") and os.path.exists(output_file):
        import_result_from_file(dataset, output_file)
        return dataset

    tasks = []
    for index, item in enumerate(dataset):
        units = item.get("unit_tests", [])
        checkers = item.get("property_checkers", [])
        if units and checkers:
            test_type, _ = task_signature(item)
            tasks.append((index, units, checkers, test_type))

    matrices = {}
    if tasks:
        workers = max(1, int(config.get("eval_worker_num", 32)))
        with ProcessPoolExecutor(max_workers=workers) as executor:
            for index, matrix in tqdm(
                executor.map(worker_cross_validate, tasks),
                total=len(tasks),
                desc="Cross-validating tests",
            ):
                matrices[index] = matrix

    for index, item in enumerate(dataset):
        units = item.get("unit_tests", [])
        checkers = item.get("property_checkers", [])
        matrix = matrices.get(index, [[False] * len(checkers) for _ in units])
        unit_scores = [float(sum(row)) for row in matrix]
        for test, score in zip(units, unit_scores):
            test["score"] = score

        weights = _signed_weights(unit_scores)
        for checker_index, checker in enumerate(checkers):
            checker["score"] = sum(
                weight if matrix[unit_index][checker_index] else -weight
                for unit_index, weight in enumerate(weights)
            )

        item["selected_unit_tests"] = _select(units)
        item["selected_property_checkers"] = _select(checkers)

    save_result_to_file(dataset, output_file, truncate_len=1000000000)
    return dataset
