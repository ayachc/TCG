import multiprocessing
import concurrent.futures
import ast
import re
import json
import time
from typing import List, Dict, Any, Tuple, Optional
import random
import traceback
import base64
import zlib
import pickle
from tqdm import tqdm

try:
    from .eval_utils import run_test_cases
    from .eval_utils import truncatefn
except:
    from eval_utils import run_test_cases
    from eval_utils import truncatefn


def check_correctness(
    code: str,
    test_cases: List[Dict[str, Any]],
    test_type: str,
    fn_name: Optional[str] = None,
    timeout: int = 6,
    early_stop: int = 0,
    truncate_len: int = 100
) -> Dict[str, Any]:
    """
    Check code correctness by running test cases in a subprocess.
    
    Args:
        code: The code to test
        test_cases: List of test cases
        test_type: Type of test ("stdio", "call", etc.)
        fn_name: Function name to call (if test_type is "call")
        timeout: Timeout in seconds for each test case
        early_stop: stop when the number of wrong answer cases reach early_stop
        truncate_len: truncate the length of output, -1 for no truncate
        
    Returns:
        Dictionary containing test results
    """
    
    for i in range(2):
        try:
            time.sleep(random.random() * 0.1)
            # Use multiprocessing to run tests in isolation
            with multiprocessing.Pool(processes=1) as pool:
                worker = pool.apply_async(run_test_cases, args=(code, test_cases, test_type, fn_name, timeout, early_stop,truncate_len))
                # result = worker.get(timeout = timeout * len(test_cases) + 2)
                result = worker.get(timeout = min(timeout * len(test_cases) + 2, 30))
                return result
        except Exception as e:
            result = {
                "status": "",
                "score": 0,
                "time": 0,
                "log": [],
                "test_type": test_type,
                "fn_name": fn_name,
                "code": code,
                "case_amount": len(test_cases),
                "result_list": [],
            }
            if isinstance(e, multiprocessing.TimeoutError):
                if i == 0:
                    continue
                result["status"] = "Overall Time Limit Exceeded"
                result["log"] = "Overall timeout exceeded"
                return result
            result["status"] = "Judgement Error"
            result["log"] = f"Judgement error: {str(e)}"
            return result


def format_error_feedback(eval_result: Dict[str, Any]) -> str:
    """Format detailed error feedback from evaluation result."""
    status = eval_result.get("status", "")
    if not status or status == "Accepted":
        return f"No specific error details found for the given error code.\n"
    
    message = f"The code got a error status: {status}\n"
    if "time" in eval_result:
        message += f"Max execution time: {eval_result['time']:.3f}s\n"
    if "score" in eval_result:
        message += f"Pass rate: {int(eval_result['score']*len(eval_result['result_list']))}/{eval_result['case_amount']}\n"
    message += "\n"
    
    # Add test case results
    if "result_list" in eval_result and eval_result["result_list"]:
        cnt = 0
        for idx, result in enumerate(eval_result["result_list"], start=1):  
            if result.get("status") == "Accepted":
                continue
            cnt += 1 
            if cnt > 2: # Show first 2 failures
                message += f"... more failed cases are truncated.\n"
                break
            message += f"Failed case {idx}:\n"
            input = result.get("input", "")
            message += f"Case {idx} input:\n{input.strip()}\n"
            predict = result.get("predict", "")
            message += f"Case {idx} generated output:\n{predict.strip()}\n"
            output = result.get("output", "")
            message += f"Case {idx} expected output:\n{output.strip()}\n"
            if "error_log" in result and result["error_log"]:
                error_log = result['error_log'].replace('\n', ' ').strip()
                message += f"Case {idx} Error information: \"{error_log}\"\n"
            if "time" in result:
                message += f"Case {idx} Execution time: {result['time']:.3f}s\n"
            message += "\n"

    return message



def eval_code(
    code: str,
    data_case: Dict[str, Any],
    dataset_type: str,
    timeout: int = 6,
    early_stop: int = 0,
    truncate_len: int = 100
) -> Dict[str, Any]:
    """
    Evaluate code against a single data case.
    
    Args:
        code: The code to evaluate
        data_case: A single case from the dataset
        dataset_type: Type of dataset ("humaneval", "mbpp", "apps", "codecontests", "livecodebench")
        timeout: Timeout in seconds for each test case
        early_stop: Whether to stop on first failure
        truncate_len: truncate the length of output, -1 for no truncate
        
    Returns:
        Dictionary containing evaluation results
    """
    # Map dataset type to format function
    format_functions = {
        "humaneval": format_humaneval,
        "mbpp": format_mbpp,
        "apps": format_apps,
        "codecontests": format_codecontests,
        "livecodebench": format_livecodebench,
        "usaco": format_usaco,
        "repoexec": format_repoexec,
        "already": format_already
    }
    
    if dataset_type not in format_functions:
        return {
            "passed": False,
            "result": [],
            "error": f"Unknown dataset type: {dataset_type}"
        }
    
    # Get the appropriate format function
    format_fn = format_functions[dataset_type]
    
    try:
        # Format the data case
        test_cases, test_type, fn_name = format_fn(data_case)
        
        # Check correctness
        result = check_correctness(
            code=code,
            test_cases=test_cases,
            test_type=test_type,
            fn_name=fn_name,
            timeout=timeout,
            early_stop=early_stop,
            truncate_len=truncate_len
        )

        # with open("error.txt", "a") as f:
        #     f.write(format_error_feedback(result))

        return result
    except Exception as e:
        traceback.print_exc()
        return {
            "passed": False,
            "result": [],
            "error": f"Evaluation error: {str(e)}"
        }


def batch_eval_code(
    code_list: List[str],
    data_case_list: List[Dict[str, Any]],
    dataset_type: str,
    worker_num: int = 4,
    timeout: int = 6,
    early_stop: int = 0,
    truncate_len: int = 100
) -> List[Dict[str, Any]]:
    """
    Evaluate multiple code samples in parallel using a thread pool.
    
    Args:
        code_list: List of code strings to evaluate
        data_case_list: List of data cases (should match length of code_list)
        dataset_type: Type of dataset ("humaneval", "mbpp", "apps", "codecontests", "livecodebench","already")
        worker_num: Number of worker threads
        timeout: Timeout in seconds for each test case
        early_stop: Whether to stop on first failure
        truncate_len: truncate the length of output, -1 for no truncate
    Returns:
        List of evaluation results
    """
    if len(code_list) != len(data_case_list):
        raise ValueError("code_list and data_case_list must have the same length")
    
    results = []
    
    # Create a thread pool
    with concurrent.futures.ThreadPoolExecutor(max_workers=worker_num) as executor:
        # Submit all tasks
        future_to_index = {}
        for i, (code, data_case) in enumerate(zip(code_list, data_case_list)):
            future = executor.submit(
                eval_code,
                code=code,
                data_case=data_case,
                dataset_type=dataset_type,
                timeout=timeout,
                early_stop=early_stop,
                truncate_len=truncate_len
            )
            future_to_index[future] = i
        
        # Collect results in order
        results = [None] * len(code_list)
        for future in tqdm(concurrent.futures.as_completed(future_to_index), total=len(code_list), desc=f"评估代码, worker_num: {worker_num}"):
            index = future_to_index[future]
            try:
                result = future.result()
                results[index] = result
            except Exception as e:
                results[index] = {
                    "status": "Thread execution error",
                    "result": [],
                    "error": f"Thread execution error: {str(e)}"
                }
    
    return results











def format_humaneval(data_case: Dict[str, Any]) -> Tuple[List[Dict], str, str]:
    fn_name = data_case.get("entry_point", "")
    test_code = data_case.get("test", "")
    test_code += f"check({fn_name})"

    test_cases = []
    test_cases.append({
        "input": test_code,
        "output": ""
    })
    test_type = "assert"
    return test_cases, test_type, fn_name


def format_mbpp(data_case: Dict[str, Any]) -> Tuple[List[Dict], str, str]:
    fn_name = ""
    tree = ast.parse(data_case.get("code", ""))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            fn_name = node.name
            break

    test_cases = []
    test_list = data_case.get("test_list", [])
    for test in test_list:
        test_cases.append({
            "input": test,
            "output": ""
        })
    test_type = "assert"
    return test_cases, test_type, fn_name


def format_apps(data_case: Dict[str, Any]) -> Tuple[List[Dict], str, str]:
    
    input_output = data_case.get("input_output", {})
    input_output = json.loads(input_output)
    inputs = input_output.get("inputs", [])
    outputs = input_output.get("outputs", [])
    
    # Create test cases from input/output pairs
    test_cases = []
    for inp, out in zip(inputs, outputs):
        test_cases.append({
            "input": str(inp),
            "output": str(out)
        })
    
    test_type = "stdio"
    fn_name = None
    if "fn_name" in input_output and input_output.get("fn_name") not in [None, ""]:
        fn_name = input_output.get("fn_name")
        test_type = "list_params"
    
    return test_cases, test_type, fn_name


def format_codecontests(data_case: Dict[str, Any]) -> Tuple[List[Dict], str, str]:
    
    test_cases = []
    # # private tests
    # private_tests = data_case.get("private_tests", {})
    # private_inputs = private_tests.get("input", [])
    # private_outputs = private_tests.get("output", [])
    # for inp, out in zip(private_inputs, private_outputs):
    #     test_cases.append({
    #         "input": str(inp),
    #         "output": str(out)
    #     })
    
    # Optionally add generated tests
    generated_tests = data_case.get("generated_tests", {})
    generated_inputs = generated_tests.get("input", [])
    generated_outputs = generated_tests.get("output", [])
    for inp, out in zip(generated_inputs, generated_outputs):
        test_cases.append({
            "input": str(inp),
            "output": str(out)
        })
    
    test_type = "stdio"
    fn_name = None  # CodeContests uses stdio
    
    return test_cases, test_type, fn_name


def format_livecodebench(data_case: Dict[str, Any]) -> Tuple[List[Dict], str, str]:
    
    test_cases = []
    # Optionally add private test cases
    private_tests = data_case.get("private_test_cases", [])
    try:
        private_tests = json.loads(private_tests)
    except:
        pass
    try:
        private_tests = json.loads(
            pickle.loads(
                zlib.decompress(
                    base64.b64decode(private_tests.encode("utf-8"))  # type: ignore
                )
            )
        )
    except:
        pass
    for test in private_tests:
        test_cases.append({
            "input": test.get("input", ""),
            "output": test.get("output", "")
        })
    test_type = "stdio"
    fn_name = None
    metadata = data_case.get("metadata", {})
    if isinstance(metadata, str):
        metadata = json.loads(metadata)
    if metadata.get("func_name") is not None:
        fn_name = metadata.get("func_name")
        test_type = "list_params"
    
    return test_cases, test_type, fn_name


def format_usaco(data_case: Dict[str, Any]) -> Tuple[List[Dict], str, str]:
    test_cases = data_case.get("golden_test_cases", {})
    test_type = "stdio"
    fn_name = None  # usaco uses stdio
    return test_cases, test_type, fn_name


def format_repoexec(data_case: Dict[str, Any]) -> Tuple[List[Dict], str, str]:
    test_cases = []
    test_list = data_case.get("test_list", [])
    for test in test_list:
        if test.startswith("def "):
            test_fn = test.split()[1].split(":")[0]
            test += f"\n{test_fn}"
        test = "import pickle\n" + test
        test = test.replace("/output", "datasets/repoexec/data_with_test_case")
        test_cases.append({
            "input": test,
            "output": ""
        })
    test_type = "assert"
    fn_name = data_case["entry_point"]
    return test_cases, test_type, fn_name


def format_already(data_case: Dict[str, Any]) -> Tuple[List[Dict], str, str]:
    test_cases = data_case.get("test_cases", [])
    test_type = data_case.get("test_type", data_case.get("testtype", "stdio"))
    fn_name = data_case.get("fn_name", None)
    for test_case in test_cases:
        if "fn_name" in test_case:
            test_case["fn_name"] = fn_name
    return test_cases, test_type, fn_name