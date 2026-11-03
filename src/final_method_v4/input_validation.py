"""Classify property inputs independently of candidate-program execution.

An optional ``input_validator_code`` on the task (or its raw_data) may define
``validate_input(raw_input)`` using the problem's input constraints only.
It receives the stored input, not candidate output or golden evaluation data.
Only an explicit bool confirms validity; missing/failed validators are unknown.
"""

import ast
import json
from typing import Any, Dict, Tuple

from final_method_v4.execution import run_property_checker


def classify_input(
    item: Dict[str, Any], case: Dict[str, Any], test_type: str
) -> Tuple[str, str]:
    if "input" not in case:
        return "invalid", "Missing input field."
    value = case["input"]
    if test_type == "stdio":
        if not isinstance(value, str):
            return "invalid", "The stdin interface requires a string."
        # Empty stdin can be legitimate; syntax alone cannot establish validity.
    elif test_type == "list_params":
        if isinstance(value, str):
            for line in value.splitlines():
                try:
                    json.loads(line)
                except (TypeError, ValueError):
                    try:
                        ast.literal_eval(line)
                    except (SyntaxError, ValueError):
                        return "invalid", "Function arguments are not JSON or Python literals."
        elif not isinstance(value, list):
            return "unknown", "Unrecognized positional-argument representation."

    raw = item.get("raw_data")
    raw = raw if isinstance(raw, dict) else {}
    validator = item.get("input_validator_code") or raw.get("input_validator_code")
    if not validator:
        return "unknown", "Input format checked; task constraints have not been validated."
    if not isinstance(validator, str):
        return "unknown", "Input validator must be Python source code."

    adapter = '''
def check_property(test_input, unused_output):
    verdict = validate_input(test_input)
    if type(verdict) is not bool:
        raise ValueError("validate_input must return True or False to confirm validity")
    return verdict
'''
    valid, error = run_property_checker(validator + "\n" + adapter, value, None)
    if error:
        return "unknown", "Input validator did not establish validity: " + error
    if valid:
        return "valid", "Accepted by the task-constraint input validator."
    return "invalid", "Rejected by the task-constraint input validator."


def assess_property_inputs(
    item: Dict[str, Any], cases: list, test_type: str
) -> list:
    assessments = []
    for case in cases:
        status, reason = classify_input(item, case, test_type)
        assessments.append({"input": case.get("input"), "status": status, "reason": reason})
    return assessments
