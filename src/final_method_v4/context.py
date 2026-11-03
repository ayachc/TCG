"""Curated test context supplied to code generation and repair agents."""

import json
from typing import Any, Dict

from final_method_v4.execution import task_signature


def starter_for_prompt(item: Dict[str, Any]) -> str:
    starter = item.get("starter_code", "")
    if starter and starter.strip():
        return starter
    test_type, name = task_signature(item)
    return f"def {name}(*args):\n    pass" if test_type == "list_params" else ""


def question_with_tests(item: Dict[str, Any]) -> str:
    units = [
        {"input": test["input"], "output": test["output"]}
        for test in item.get("selected_unit_tests", [])
    ]
    properties = [
        {"description": checker.get("property_desc", ""), "checker": checker["code"]}
        for checker in item.get("selected_property_checkers", [])
    ]
    if not units and not properties:
        return item["question_content"]
    return (
        item["question_content"]
        + "\n\nCurated behavioral tests for understanding the requirements:\n"
        + "Unit input/output cases:\n"
        + json.dumps(units, ensure_ascii=False)
        + "\nProperty-based constraints and executable checkers:\n"
        + json.dumps(properties, ensure_ascii=False)
    )
