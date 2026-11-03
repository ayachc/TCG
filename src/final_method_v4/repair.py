"""Curated-test verification and iterative, feedback-guided repair."""

import difflib
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from tqdm import tqdm

from evaluation.eval import eval_code
from final_method_v4.context import question_with_tests, starter_for_prompt
from final_method_v4.api import phase_parameters
from final_method_v4.execution import prepare_case, run_property_checker, task_signature
from final_method_v4.input_validation import assess_property_inputs
from final_method_v4.plotting import plot_repair_trajectory
from llm_api.llm_api import llm_api_multi_thread
from prompts.prompts import get_code_refinement_analysis_prompt, get_code_refinement_prompt
from utils.utils import extract_code_from_response, import_result_from_file, save_result_to_file


def _text(value: Any) -> str:
    return value if isinstance(value, str) else repr(value)


def _property_inputs(selected_unit_tests, prop_test_cases):
    return prop_test_cases or [
        {"input": test["input"], "output": ""} for test in selected_unit_tests
    ]


def _unit_failure_report(results: List[Dict[str, Any]], tests: List[Dict[str, Any]]) -> str:
    reports = []
    for index, test in enumerate(tests):
        result = results[index] if index < len(results) else {"status": "Not executed"}
        status = result.get("status", "Not executed")
        if status == "Accepted":
            continue
        parts = [
            f"Unit test {index + 1}: {status}",
            f"Input: {_text(test['input'])}",
            f"Expected output: {_text(test['output'])}",
        ]
        if "predict" in result:
            actual = _text(result["predict"])
            expected = _text(test["output"])
            parts.append(f"Actual output: {actual}")
            if status == "Wrong Answer":
                difference = "".join(
                    difflib.unified_diff(
                        expected.splitlines(keepends=True),
                        actual.splitlines(keepends=True),
                        fromfile="expected",
                        tofile="actual",
                    )
                )
                if difference:
                    parts.append(f"Difference:\n{difference[:2000]}")
        if result.get("error_log"):
            parts.append(f"Exception or discrepancy: {result['error_log']}")
        if "time" in result:
            parts.append(f"Execution time: {result['time']:.3f}s")
        reports.append("\n".join(parts))
    return "\n\n".join(reports[:5]) + (
        f"\n... {len(reports) - 5} additional unit failures" if len(reports) > 5 else ""
    )


def check_code_pass_rate(
    item: Dict[str, Any],
    code: str,
    selected_unit_tests: List[Dict[str, Any]],
    selected_checkers: List[Dict[str, Any]],
    prop_test_cases: List[Dict[str, Any]],
    input_assessments: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    test_type, fn_name = task_signature(item)
    unit_results = []
    unit_status = "Accepted"
    if selected_unit_tests:
        unit_eval = eval_code(
            code,
            {"test_cases": selected_unit_tests, "test_type": test_type, "fn_name": fn_name},
            "already",
            timeout=6,
            early_stop=0,
            truncate_len=-1,
        )
        unit_results = unit_eval.get("result_list", [])
        unit_status = unit_eval.get("status", "Evaluation Error")
    unit_pass_count = sum(
        result.get("status") == "Accepted" for result in unit_results
    )
    total_unit = len(selected_unit_tests)
    feedback = []
    if total_unit and unit_pass_count != total_unit:
        feedback.append(f"Unit tests passed: {unit_pass_count}/{total_unit}.")
        if not unit_results:
            feedback.append(f"Unit execution failed: {unit_status}")
        else:
            feedback.append(_unit_failure_report(unit_results, selected_unit_tests))

    # Validity is assessed before execution, never inferred from a code failure.
    property_inputs = _property_inputs(selected_unit_tests, prop_test_cases)
    if input_assessments is None:
        input_assessments = assess_property_inputs(item, property_inputs, test_type)
    if len(input_assessments) != len(property_inputs) or any(
        assessment.get("input") != case.get("input")
        for case, assessment in zip(property_inputs, input_assessments)
    ):
        raise ValueError("Property input assessments do not match the fixed input set")
    excluded_inputs = [a for a in input_assessments if a["status"] == "invalid"]
    active = [
        (case, assessment)
        for case, assessment in zip(property_inputs, input_assessments)
        if assessment["status"] != "invalid"
    ]
    # Unresolved checks remain in this fixed denominator; they are not passes.
    total_prop = len(active) * len(selected_checkers)
    prop_pass_count = 0
    prop_failures = []
    inconclusive_inputs = []
    execution_failures = []
    if selected_checkers and active:
        execution = eval_code(
            code,
            {"test_cases": [case for case, _ in active], "test_type": test_type, "fn_name": fn_name},
            "already",
            timeout=6,
            early_stop=0,
            truncate_len=-1,
        )
        execution_results = execution.get("result_list", [])
        for input_index, (case, assessment) in enumerate(active):
            result = (
                execution_results[input_index]
                if input_index < len(execution_results)
                else {"status": execution.get("status", "Not executed")}
            )
            status = result.get("status", "Not executed")
            if status not in ("Accepted", "Wrong Answer") or "predict" not in result:
                detail = (
                    f"Property input {input_index + 1}: {_text(case['input'])}; "
                    f"program status: {status}; detail: {result.get('error_log', '')}; "
                    f"execution time: {result.get('time', 0):.3f}s"
                )
                program_failed = status.startswith((
                    "Runtime Error", "Time Limit Exceeded", "Memory Limit Exceeded",
                    "Compilation Error", "Compile Error",
                ))
                if assessment["status"] == "valid" and program_failed:
                    execution_failures.append(
                        "Program execution failed on an input accepted by the task "
                        "input validator.\n" + detail
                    )
                else:
                    inconclusive_inputs.append(
                        "Unresolved property check; do not assume the input is invalid "
                        "or that the check passed. Verify the input constraints and "
                        "execution status before diagnosing the candidate.\n"
                        f"Input assessment: {assessment['status']}; {assessment['reason']}\n"
                        + detail
                    )
                continue
            test_input, program_output = prepare_case(
                case["input"], result["predict"], test_type
            )
            for checker in selected_checkers:
                passed, error = run_property_checker(
                    checker["code"], test_input, program_output
                )
                prop_pass_count += int(passed)
                if not passed:
                    prop_failures.append(
                        f"Property violation: {checker.get('property_desc', '')}\n"
                        f"Input: {_text(case['input'])}\n"
                        f"Input validity: {assessment['status']}\n"
                        f"Program output: {_text(result['predict'])}\n"
                        f"Checker detail: {error or 'The semantic assertion returned False.'}"
                    )
        if prop_pass_count != total_prop:
            feedback.append(f"Property checks passed: {prop_pass_count}/{total_prop}.")
            feedback.extend(prop_failures[:5])
            if len(prop_failures) > 5:
                feedback.append(f"... {len(prop_failures) - 5} additional property failures")
            feedback.extend(execution_failures[:5])
            feedback.extend(inconclusive_inputs[:5])

    total = total_unit + total_prop
    passed_count = unit_pass_count + prop_pass_count
    if not total:
        feedback.append("No curated tests were available for verification.")
    return {
        "unit_pass_rate": unit_pass_count / total_unit if total_unit else 1.0,
        "prop_pass_rate": prop_pass_count / total_prop if total_prop else 1.0,
        "test_pass_rate": passed_count / total if total else 0.0,
        "test_count": total,
        "passed": total > 0 and passed_count == total,
        "unit_pass_count": unit_pass_count,
        "unit_test_count": total_unit,
        "property_pass_count": prop_pass_count,
        "property_test_count": total_prop,
        "property_input_validation": input_assessments,
        "excluded_property_inputs": excluded_inputs,
        "property_execution_failures": execution_failures,
        "inconclusive_property_inputs": inconclusive_inputs,
        "error_feedback": "\n\n".join(feedback),
    }


def worker_check(args: Tuple[int, Dict[str, Any], str]) -> Tuple[int, Dict[str, Any]]:
    index, item, code = args
    result = check_code_pass_rate(
        item,
        code,
        item.get("selected_unit_tests", []),
        item.get("selected_property_checkers", []),
        item.get("property_test_cases", []),
        item.get("property_input_validation"),
    )
    return index, result


def _verify(
    config: Dict[str, Any], tasks: List[Tuple[int, Dict[str, Any], str]]
) -> Dict[int, Dict[str, Any]]:
    if not tasks:
        return {}
    workers = max(1, int(config.get("eval_worker_num", 32)))
    with ProcessPoolExecutor(max_workers=workers) as executor:
        return dict(
            tqdm(
                executor.map(worker_check, tasks),
                total=len(tasks),
                desc="Verifying generated code",
            )
        )


def _append_history(history: Dict[str, List[float]], dataset: List[Dict[str, Any]]) -> None:
    if not dataset:
        return
    for key, result_key in (
        ("unit_pass_rate", "unit_pass_rate"),
        ("prop_pass_rate", "prop_pass_rate"),
        ("test_pass_rate", "test_pass_rate"),
    ):
        history[key].append(
            sum(item["last_check_res"][result_key] for item in dataset) / len(dataset)
        )


def repair_loop(config: Dict[str, Any], dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    output_dir = Path(config["output_dir"]) / "final_method_v4"
    output_dir.mkdir(parents=True, exist_ok=True)
    final_file = output_dir / "step4_repair.jsonl"
    if config.get("continue_existing") and final_file.exists():
        import_result_from_file(dataset, str(final_file))
        return dataset
    if not dataset:
        return dataset

    # Freeze input classifications before the initial candidate is evaluated.
    for item in dataset:
        test_type, _ = task_signature(item)
        cases = _property_inputs(
            item.get("selected_unit_tests", []), item.get("property_test_cases", [])
        )
        item["property_input_validation"] = assess_property_inputs(item, cases, test_type)

    initial = _verify(
        config,
        [(index, item, item.get("generated_code", "")) for index, item in enumerate(dataset)],
    )
    history: Dict[str, List[float]] = {
        "unit_pass_rate": [], "prop_pass_rate": [], "test_pass_rate": []
    }
    for index, item in enumerate(dataset):
        result = initial[index]
        item["last_check_res"] = result
        item["check_res_iter0"] = result
        item["best_code"] = item.get("generated_code", "")
        item["best_score"] = result["test_pass_rate"]
    _append_history(history, dataset)

    params = phase_parameters(config, 0)
    workers = max(1, int(config.get("eval_worker_num", 32)))
    max_iterations = max(0, int(config.get("max_iterations", 5)))
    for iteration in range(1, max_iterations + 1):
        failing = [
            index for index, item in enumerate(dataset)
            if item["last_check_res"]["test_count"] and not item["last_check_res"]["passed"]
        ]
        if not failing:
            break
        analysis_prompts = [
            get_code_refinement_analysis_prompt(
                question_with_tests(dataset[index]),
                starter_for_prompt(dataset[index]),
                dataset[index].get(f"repaired_code_iter{iteration - 1}", dataset[index]["generated_code"]),
                dataset[index]["last_check_res"]["error_feedback"],
            )
            for index in failing
        ]
        analyses = llm_api_multi_thread(analysis_prompts, params, workers)
        repair_prompts = [
            get_code_refinement_prompt(
                question_with_tests(dataset[index]),
                starter_for_prompt(dataset[index]),
                dataset[index].get(f"repaired_code_iter{iteration - 1}", dataset[index]["generated_code"]),
                dataset[index]["last_check_res"]["error_feedback"],
                refine_tips=analyses[offset] or "",
            )
            for offset, index in enumerate(failing)
        ]
        repairs = llm_api_multi_thread(repair_prompts, params, workers)
        tasks = []
        for index, response in zip(failing, repairs):
            code = extract_code_from_response(response or "")
            dataset[index][f"repaired_code_iter{iteration}"] = code
            tasks.append((index, dataset[index], code))
        results = _verify(config, tasks)
        for index, item in enumerate(dataset):
            if index in results:
                result = results[index]
                item["last_check_res"] = result
                item[f"check_res_iter{iteration}"] = result
                if result["test_pass_rate"] > item["best_score"]:
                    item["best_score"] = result["test_pass_rate"]
                    item["best_code"] = item[f"repaired_code_iter{iteration}"]
            else:
                item[f"repaired_code_iter{iteration}"] = item.get(
                    f"repaired_code_iter{iteration - 1}", item["generated_code"]
                )
                item[f"check_res_iter{iteration}"] = item["last_check_res"]
        _append_history(history, dataset)
        save_result_to_file(
            dataset, str(output_dir / f"step4_repair_round{iteration}.jsonl"),
            truncate_len=1000000000,
        )

    plot_repair_trajectory(config, history)
    save_result_to_file(dataset, str(final_file), truncate_len=1000000000)
    return dataset
