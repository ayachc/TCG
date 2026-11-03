"""Execution helpers shared by test curation and code verification."""

import ast
import json
import multiprocessing
import queue
import traceback
from typing import Any, Dict, Tuple


def _decode(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        try:
            return ast.literal_eval(value)
        except (SyntaxError, ValueError):
            return value


def prepare_case(test_input: Any, output: Any, test_type: str) -> Tuple[Any, Any]:
    """Use the same argument representation for curation and verification."""
    if test_type != "list_params":
        return test_input, output
    if isinstance(test_input, str):
        arguments = [_decode(line) for line in test_input.splitlines()]
        test_input = arguments[0] if len(arguments) == 1 else arguments
    return test_input, _decode(output)


def task_signature(item: Dict[str, Any]) -> Tuple[str, Any]:
    """Derive the callable style from dataset metadata used by the evaluator."""
    raw = item.get("raw_data") or {}
    for key, name_key in (("input_output", "fn_name"), ("metadata", "func_name")):
        if key not in raw:
            continue
        metadata = raw[key]
        if isinstance(metadata, str):
            try:
                metadata = json.loads(metadata)
            except (TypeError, ValueError):
                metadata = {}
        if isinstance(metadata, dict):
            function_name = metadata.get(name_key)
            return ("list_params", function_name) if function_name else ("stdio", None)
    function_name = item.get("fn_name")
    return ("list_params", function_name) if function_name else ("stdio", None)


def _checker_worker(code: str, test_input: Any, output: Any, result_queue: Any) -> None:
    try:
        namespace = {"__name__": "__property_checker__"}
        exec(compile(code, "<property_checker>", "exec"), namespace)
        checker = namespace.get("check_property")
        if not callable(checker):
            raise ValueError("check_property(input, output) is missing")
        result_queue.put((bool(checker(test_input, output)), ""))
    except BaseException:
        result_queue.put((False, traceback.format_exc(limit=5)))


def run_property_checker(
    code: str, test_input: Any, output: Any, timeout: float = 1.0
) -> Tuple[bool, str]:
    """Run one property in a child process; errors never count as a pass."""
    if not code.strip():
        return False, "Empty property checker"
    context = multiprocessing.get_context()
    result_queue = context.Queue(maxsize=1)
    process = context.Process(
        target=_checker_worker, args=(code, test_input, output, result_queue)
    )
    try:
        process.start()
        process.join(timeout)
        if process.is_alive():
            process.terminate()
            process.join()
            return False, f"Property checker exceeded {timeout:g}s"
        try:
            return result_queue.get(timeout=0.1)
        except queue.Empty:
            return False, f"Property checker exited with code {process.exitcode}"
    except Exception as error:
        return False, f"Property checker could not start: {error}"
    finally:
        result_queue.close()
        result_queue.join_thread()
