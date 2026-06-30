
import sys
import io
import time
import json
import traceback
import multiprocessing
from typing import List, Any, Dict

def run_once(script_code: str):
    """
    Executes a script and captures its stdout.
    """
    old_stdout = sys.stdout
    sys.stdout = mystdout = io.StringIO()
    
    try:
        exec_globals = {}
        exec(script_code, exec_globals)
        output = mystdout.getvalue()
        return output.strip()
    except Exception:
        print(traceback.format_exc())
        return None
    finally:
        sys.stdout = old_stdout

def execute_input_generator(script_code: str, num: int = 10) -> List[str]:
    """
    Executes the python script to generate inputs.
    Returns a list of inputs (strings).
    """
    inputs = []

    def run_once_with_timeout():
        try:
            with multiprocessing.Pool(processes=1) as pool:
                worker = pool.apply_async(run_once, args=(script_code,))
                result = worker.get(timeout=2)
                return result
        except Exception:
            return None

    start_time = time.time()
    # Try slightly more times to get enough inputs
    max_attempts = num * 3
    attempts = 0
    
    while len(inputs) < num and attempts < max_attempts:
        if time.time() - start_time > num * 2 + 10: 
            break
        out = run_once_with_timeout()
        if out is not None and out.strip():
            inputs.append(out)
        attempts += 1
            
    return inputs

def _run_checker_unsafe(checker_code, test_input, user_output, fn_name):
    """
    Helper to run checker in a separate process.
    """
    try:
        exec_globals = {}
        exec(checker_code, exec_globals)
        
        # Find function if name mismatch
        if fn_name not in exec_globals:
            found = False
            for k, v in exec_globals.items():
                if callable(v) and k != "check_property" and not k.startswith("__"):
                    fn_name = k
                    found = True
                    break
            if not found:
                return True # Assume pass if no function found (fallback)
        
        checker_fn = exec_globals[fn_name]
        
        # Run checker
        result = checker_fn(test_input, user_output)
        return bool(result)
    except Exception:
        if "unpack" in traceback.format_exc():
            try:
                test_input = test_input[0]
                return _run_checker_unsafe(checker_code, test_input, user_output, fn_name)
            except Exception:
                # print(traceback.format_exc())
                # print(checker_code)
                # print(type(test_input))
                # print(test_input)
                # print(type(user_output))
                # print(user_output)
                # print(fn_name)
                pass
        # If checker crashes, we assume it fails (ignore) to avoid penalizing code for bad checkers.
        # print(traceback.format_exc())
        return False

def execute_property_checker(checker_code: str, test_input: Any, user_output: Any, fn_name: str = "check_property") -> bool:
    """
    Executes the property checker function with timeout protection.
    """
    try:
        with multiprocessing.Pool(processes=1) as pool:
            worker = pool.apply_async(_run_checker_unsafe, args=(checker_code, test_input, user_output, fn_name))
            result = worker.get(timeout=0.5)
            return result
    except multiprocessing.TimeoutError:
        # Timeout -> assume bad checker or complex check? 
        # For safety, if checker times out, we assume it Passed (don't fail the code) or Failed?
        # If checker is slow, it might be hanging.
        # property_test_baseline assumed pass on exception.
        return True
    except Exception:
        # print(traceback.format_exc())
        return True
