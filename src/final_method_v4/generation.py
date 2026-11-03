"""Generate diverse unit tests, property checkers, and property inputs."""

import ast
import concurrent.futures
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Tuple

from llm_api.llm_api import llm_api_multi_thread
from final_method_v4.api import phase_parameters
from final_method_v4.context import starter_for_prompt
from final_method_v4.execution import task_signature
from prompts.prompts import (
    get_property_checker_prompt,
    get_simple_test_case_prompt,
    get_test_input_generator_prompt,
    reference_properties,
)
from utils.execution import execute_input_generator
from utils.utils import (
    extract_code_from_response,
    extract_json_from_response,
    import_result_from_file,
    save_result_to_file,
)


UNIT_CATEGORIES = {
    "basic": "normal inputs and typical usage",
    "edge": "values close to an input or output constraint boundary",
    "extreme": "multiple extreme conditions combined in one case",
    "special": "special constraints, exceptions, or exceptional behavior stated in the requirements",
}


def _output_file(config: Dict[str, Any], name: str) -> str:
    directory = Path(config["output_dir"]) / "final_method_v4"
    directory.mkdir(parents=True, exist_ok=True)
    return str(directory / name)


def _generation_params(config: Dict[str, Any]) -> Dict[str, Any]:
    return phase_parameters(config, 0.8)


def _request(prompts: List[str], config: Dict[str, Any]) -> List[str]:
    if not prompts:
        return []
    workers = max(1, int(config.get("eval_worker_num", 32)))
    return llm_api_multi_thread(prompts, _generation_params(config), workers)


def _before_answer(prompt: str, instruction: str) -> str:
    marker = "### Answer:"
    position = prompt.rfind(marker)
    if position < 0:
        return prompt + "\n" + instruction + "\n"
    return prompt[:position] + instruction + "\n\n" + prompt[position:]


def _decode_unit_response(response: str, test_type: str) -> Tuple[List[Dict[str, str]], List[str]]:
    tests = extract_json_from_response(response or "")
    if not tests:
        try:
            tests = json.loads(response)
        except (TypeError, ValueError):
            tests = []
    if not isinstance(tests, list):
        return [], ["Expected a JSON list of input/output objects"]
    if not tests:
        return [], ["No input/output objects could be parsed"]
    valid, errors = [], []
    for index, test in enumerate(tests):
        if not isinstance(test, dict) or "input" not in test or "output" not in test:
            errors.append(f"Test {index + 1}: missing input or output")
            continue
        if not isinstance(test["input"], str) or not isinstance(test["output"], str):
            errors.append(f"Test {index + 1}: input and output must be strings")
            continue
        try:
            ast.parse(repr({"input": test["input"], "output": test["output"]}), mode="eval")
            if test_type == "list_params":
                if not test["input"].splitlines():
                    raise SyntaxError("Missing function arguments")
                for argument in test["input"].splitlines():
                    ast.parse(argument, mode="eval")
        except SyntaxError as error:
            errors.append(f"Test {index + 1}: {error.msg} at line {error.lineno}, column {error.offset}")
            continue
        valid.append({"input": test["input"], "output": test["output"]})
    return valid, errors


def generate_unit_tests(config: Dict[str, Any], dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    output_file = _output_file(config, "step1_unit_tests.jsonl")
    if config.get("continue_existing") and os.path.exists(output_file):
        import_result_from_file(dataset, output_file)
        return dataset

    count = max(0, int(config.get("unit_test_num", 25)))
    categories = list(UNIT_CATEGORIES.items())
    prompts, mapping = [], []
    for index, item in enumerate(dataset):
        item["unit_tests"] = []
        base, remainder = divmod(count, len(categories))
        for offset, (category, description) in enumerate(categories):
            requested = base + (offset < remainder)
            if not requested:
                continue
            prompt = get_simple_test_case_prompt(
                item["question_content"], starter_for_prompt(item), requested, "normal"
            )
            prompt = _before_answer(
                prompt,
                f"Test-space category: {category}. Generate {requested} distinct cases "
                f"covering {description}. Use this category for this request.",
            )
            prompts.append(prompt)
            mapping.append((index, category, requested, prompt))

    responses = _request(prompts, config)
    retries, retry_mapping = [], []
    accepted = {}
    for (index, category, requested, prompt), response in zip(mapping, responses):
        test_type, _ = task_signature(dataset[index])
        tests, errors = _decode_unit_response(response, test_type)
        accepted[(index, category)] = tests[:requested]
        if errors:
            retries.append(
                _before_answer(
                    prompt,
                    "The previous response has syntax or format errors: "
                    + "; ".join(errors[:5])
                    + "\nCorrect the invalid tests once and return a JSON list.",
                )
            )
            retry_mapping.append((index, category, requested, test_type))

    for (index, category, requested, test_type), response in zip(
        retry_mapping, _request(retries, config)
    ):
        corrected, _ = _decode_unit_response(response, test_type)
        accepted[(index, category)].extend(corrected)
        accepted[(index, category)] = accepted[(index, category)][:requested]

    for index, item in enumerate(dataset):
        seen = set()
        for category in UNIT_CATEGORIES:
            for test in accepted.get((index, category), []):
                key = (test["input"], test["output"])
                if key in seen:
                    continue
                seen.add(key)
                item["unit_tests"].append(
                    {**test, "category": category, "test_source": "generated"}
                )
    save_result_to_file(dataset, output_file, truncate_len=1000000000)
    return dataset


def _checker_error(code: str) -> str:
    if not code.strip():
        return "No checker code was returned"
    try:
        tree = ast.parse(code)
    except SyntaxError as error:
        return f"{error.msg} at line {error.lineno}, column {error.offset}"
    if not any(
        isinstance(node, ast.FunctionDef)
        and node.name == "check_property"
        and len(node.args.posonlyargs) + len(node.args.args) >= 2
        for node in tree.body
    ):
        return "A check_property(input, output) function is required"
    return ""


def _valid_property_input(value: Any, test_type: str) -> bool:
    """Check the input representation, not the problem's semantic constraints."""
    if not isinstance(value, str):
        return False
    if test_type == "stdio":
        return True
    try:
        lines = value.splitlines()
        for line in lines:
            try:
                json.loads(line)
            except json.JSONDecodeError:
                ast.literal_eval(line)
    except (SyntaxError, ValueError):
        return False
    return True


def generate_property_checkers(
    config: Dict[str, Any], dataset: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    output_file = _output_file(config, "step3_property_checkers.jsonl")
    if config.get("continue_existing") and os.path.exists(output_file):
        import_result_from_file(dataset, output_file)
        return dataset

    count = max(0, int(config.get("property_test_num", 25)))
    prompts, mapping = [], []
    for index, item in enumerate(dataset):
        item["property_checkers"] = []
        for number in range(count):
            property_index = number % len(reference_properties)
            prompt = get_property_checker_prompt(
                item["question_content"],
                starter_for_prompt(item),
                reference_properties[property_index],
            )
            prompts.append(prompt)
            mapping.append((index, property_index, prompt))

    responses = _request(prompts, config)
    codes = [extract_code_from_response(response or "") for response in responses]
    retry_prompts, retry_indices = [], []
    for index, code in enumerate(codes):
        error = _checker_error(code)
        if error:
            retry_prompts.append(
                _before_answer(
                    mapping[index][2],
                    "The previous checker failed the AST/interface check: "
                    + error
                    + "\nCorrect it once and return the complete checker.",
                )
            )
            retry_indices.append(index)
    for index, response in zip(retry_indices, _request(retry_prompts, config)):
        codes[index] = extract_code_from_response(response or "")

    for (index, property_index, _), code in zip(mapping, codes):
        if _checker_error(code):
            continue
        item = dataset[index]
        if any(checker["code"] == code for checker in item["property_checkers"]):
            continue
        item["property_checkers"].append(
            {
                "property_index": property_index,
                "property_desc": reference_properties[property_index],
                "code": code,
            }
        )
    save_result_to_file(dataset, output_file, truncate_len=1000000000)
    return dataset


def generate_property_inputs(
    config: Dict[str, Any], dataset: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    output_file = _output_file(config, "step2_property_inputs.jsonl")
    if config.get("continue_existing") and os.path.exists(output_file):
        import_result_from_file(dataset, output_file)
        return dataset

    prompts, mapping = [], []
    for index, item in enumerate(dataset):
        item["property_test_cases"] = []
        for scale in ("small", "large"):
            prompt = get_test_input_generator_prompt(
                item["question_content"], starter_for_prompt(item), scale
            )
            prompts.append(prompt)
            mapping.append((index, scale, prompt))

    responses = _request(prompts, config)
    scripts = [
        extract_code_from_response(response or "")
        .replace('__name__ == "__main__"', "True")
        .replace("__name__ == '__main__'", "True")
        for response in responses
    ]
    retry_prompts, retry_indices = [], []
    for index, code in enumerate(scripts):
        try:
            ast.parse(code)
        except SyntaxError as error:
            retry_prompts.append(
                _before_answer(
                    mapping[index][2],
                    f"The previous generator has {error.msg} at line {error.lineno}, "
                    + f"column {error.offset}. Correct it once.",
                )
            )
            retry_indices.append(index)
    for index, response in zip(retry_indices, _request(retry_prompts, config)):
        scripts[index] = (
            extract_code_from_response(response or "")
            .replace('__name__ == "__main__"', "True")
            .replace("__name__ == '__main__'", "True")
        )

    def execute(index: int) -> Tuple[int, List[str]]:
        code = scripts[index]
        try:
            ast.parse(code)
        except SyntaxError:
            return index, []
        return index, execute_input_generator(code, 10)

    with concurrent.futures.ThreadPoolExecutor(
        max_workers=max(1, int(config.get("eval_worker_num", 32)))
    ) as executor:
        generated = dict(executor.map(execute, range(len(scripts))))

    for index, (item_index, scale, _) in enumerate(mapping):
        item = dataset[item_index]
        test_type, _ = task_signature(item)
        inputs = [
            value for value in generated.get(index, [])
            if _valid_property_input(value, test_type)
        ]
        if inputs:
            item[f"property_test_cases_{scale}_code"] = scripts[index]
        seen = {case["input"] for case in item["property_test_cases"]}
        for value in inputs:
            if value not in seen:
                item["property_test_cases"].append({"input": value, "output": "", "scale": scale})
                seen.add(value)
    save_result_to_file(dataset, output_file, truncate_len=1000000000)
    return dataset


def generate_tests_main(config: Dict[str, Any], dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    generate_unit_tests(config, dataset)
    generate_property_checkers(config, dataset)
    generate_property_inputs(config, dataset)
    return dataset
