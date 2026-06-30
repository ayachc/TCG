import json
import os
import sys
import tempfile
import importlib.util
import coverage
import multiprocessing
import multiprocessing.pool
import ast
from typing import List, Dict, Any, Tuple, Set
from io import StringIO
from unittest.mock import patch

from evaluation.eval import eval_code, format_humaneval, format_mbpp, format_apps, format_codecontests, format_livecodebench, format_usaco
from utils.execution import execute_property_checker
from utils.utils import save_result_to_file

import signal
class TimeoutException(BaseException):
    pass

def _timeout_handler(signum, frame):
    raise TimeoutException("Corverage Execution timed out")

# --- NoDaemonPool for Nested Multiprocessing ---
class NoDaemonProcess(multiprocessing.Process):
    def _get_daemon(self):
        return False
    def _set_daemon(self, value):
        pass
    daemon = property(_get_daemon, _set_daemon)

class MyNoDaemonPool(multiprocessing.pool.Pool):
    def Process(self, *args, **kwds):
        proc = super(MyNoDaemonPool, self).Process(*args, **kwds)
        proc.__class__ = NoDaemonProcess
        return proc

def get_test_type_and_fn_name(item: Dict[str, Any]) -> Tuple[str, str]:
    starter_code = item.get("starter_code", "")
    if starter_code.strip():
        return "list_params", item.get("fn_name", "solution")
    return "stdio", None

def get_total_statements(code_path: str) -> Set[int]:
    try:
        cov = coverage.Coverage(include=[code_path], data_file=None)
        _, statements, _, _ = cov.analysis(code_path)
        return set(statements)
    except Exception:
        lines = set()
        try:
            with open(code_path, "r", encoding="utf-8") as f:
                for i, line in enumerate(f, 1):
                    if line.strip() and not line.strip().startswith("#"):
                        lines.add(i)
        except:
            pass
        return lines

def run_test_coverage_stdio(code_path: str, inp: Any) -> Tuple[bool, Set[int]]:
    """
    Run stdio test with coverage. Returns (error_occurred, covered_lines).
    We assume correctness is checked by eval_code separately.
    """
    code_path = os.path.abspath(code_path)
    cov = coverage.Coverage(include=[code_path], data_file=None)
    cov.start()
    
    stdout = StringIO()
    stdin = StringIO(str(inp))
    error_occurred = False
    
    exec_globals = {"__name__": "__main__"}
    sys.setrecursionlimit(100005)
    
    try:
        with open(code_path, "r", encoding="utf-8") as f:
            code_content = f.read()
        
        code_obj = compile(code_content, code_path, "exec")
        
        # --- 注册信号并开启 1 秒定时器 ---
        old_handler = signal.signal(signal.SIGALRM, _timeout_handler)
        signal.setitimer(signal.ITIMER_REAL, 1)
        
        try:
            with patch("sys.stdin", stdin), patch("sys.stdout", stdout):
                exec(code_obj, exec_globals)
        finally:
            # --- 无论成功失败，务必关闭定时器并恢复原信号 ---
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, old_handler)
            
    except TimeoutException as e:
        error_occurred = True
    except SystemExit:
        pass
    except Exception as e:
        error_occurred = True
    
    cov.stop()
    
    covered_lines = set()
    try:
        cov_data = cov.get_data()
        if code_path in cov_data.measured_files():
            covered_lines = set(cov_data.lines(code_path))
    except:
        pass
        
    return error_occurred, covered_lines

def run_test_coverage_func(code_path: str, inp: Any, fn_name: str) -> Tuple[bool, Set[int]]:
    """
    Run func test with coverage. Returns (error_occurred, covered_lines).
    """
    cov = coverage.Coverage(include=[code_path])
    cov.start()
    error_occurred = False
    
    module_name = f"solution_module_{__import__('uuid').uuid4().hex}"
    
    try:
        spec = importlib.util.spec_from_file_location(module_name, code_path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        
        method = None
        if hasattr(module, "Solution"):
            obj = module.Solution()
            method = getattr(obj, fn_name, None)
        else:
            method = getattr(module, fn_name, None)
            
        if not method:
            # Fallback
            for name, val in module.__dict__.items():
                if callable(val) and name != "check_property" and not name.startswith("__"):
                    method = val
                    break
        
        if not method:
            raise ValueError("Method not found")
            
        args = inp
        if isinstance(args, str):
            try: args = json.loads(args)
            except:
                try: args = ast.literal_eval(args)
                except: pass
        if not isinstance(args, list):
            args = [args]
            
        stdout = StringIO()
        
        # --- 注册信号并开启 1 秒定时器 ---
        old_handler = signal.signal(signal.SIGALRM, _timeout_handler)
        signal.setitimer(signal.ITIMER_REAL, 1)
        
        try:
            with patch("sys.stdout", stdout):
                method(*args)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, old_handler)
                
    except TimeoutException:
        error_occurred = True
    except SystemExit:
        pass
    except Exception:
        error_occurred = True
    finally:
        if module_name in sys.modules:
            del sys.modules[module_name]
            
    cov.stop()
    
    covered_lines = set()
    try:
        cov_data = cov.get_data()
        abs_path = os.path.abspath(code_path)
        if abs_path in cov_data.measured_files():
            covered_lines = set(cov_data.lines(abs_path))
    except:
        pass
        
    return error_occurred, covered_lines

def run_test_coverage(code_path: str, inp: Any, fn_name: str) -> Tuple[bool, Set[int]]:
    for _ in range(3):
        try:
            with multiprocessing.Pool(1) as pool:
                if fn_name:
                    worker = pool.apply_async(run_test_coverage_func, args=(code_path, inp, fn_name))
                else:
                    worker = pool.apply_async(run_test_coverage_stdio, args=(code_path, inp))
                error_occurred, covered_lines = worker.get(timeout=2)
                break
        except:
            error_occurred, covered_lines = True, set()
    return error_occurred, covered_lines

def format_private_cases(dataset_type, raw_data):
    format_map = {
        "humaneval": format_humaneval,
        "mbpp": format_mbpp,
        "apps": format_apps,
        "codecontests": format_codecontests,
        "livecodebench": format_livecodebench,
        "usaco": format_usaco
    }
    format_fn = format_map.get(dataset_type, format_humaneval)
    try:
        cases, t_type, f_name = format_fn(raw_data)
        return cases
    except:
        return []

def worker_statistics(args):
    idx, item, config = args
    results = {}
    gt_code = item.get("ground_truth_code", "")
    test_type, fn_name = get_test_type_and_fn_name(item)
    dataset_type = config.get("dataset_type", "humaneval")
    
    private_cases = format_private_cases(dataset_type, item.get("raw_data", {}))
    
    has_gt = bool(gt_code and gt_code.strip())
    results["has_gt"] = has_gt
    results["gt_passes_private"] = False
    
    unit_test_correctness = []
    unit_test_coverage_lines = []
    is_ut_selected = []
    
    prop_checker_correctness = []
    is_pc_selected = []
    
    total_statements = set()
    
    if has_gt and private_cases:
        # Evaluate GT on private cases to verify GT is correct
        data_case_for_eval = {
            "test_cases": [{"input": t["input"], "output": t["output"]} for t in private_cases[:50]],
            "test_type": test_type,
            "fn_name": fn_name
        }
        eval_res = eval_code(gt_code, data_case_for_eval, "already", early_stop=0, timeout=10)
        res_list = eval_res.get("result_list", [])
        if len(res_list) > 0 and all(r.get("status") == "Accepted" for r in res_list):
            results["gt_passes_private"] = True

    if results["gt_passes_private"]:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as tmp_file:
            tmp_file.write(gt_code)
            gt_path = tmp_file.name
        
        try:
            total_statements = get_total_statements(gt_path)
            results["total_statements"] = list(total_statements)
            
            # --- 1 & 2: Unit Tests (Unsorted & Sorted are identical as sets, we store them sorted by score) ---
            # Extract generated unit tests
            gen_unit_tests = [t for t in item.get("unit_tests", []) if "test_source" in t]
            
            # Create an original (unsorted) order record if needed, but the user wants to see sorted vs unsorted. 
            # We can store the original indices, but it's simpler to store the unsorted list and evaluate, 
            # or evaluate once and reorder. Let's evaluate them in their current (unsorted/original generation) order.
            
            # Wait, `unit_tests` in item is likely sorted in some way? Actually `generation.py` appends them.
            # In `selection.py`, it didn't sort `unit_tests`, it just sorted `selected_unit_tests`.
            
            # Let's save both the correctness in unsorted order and their scores to sort them later.
            unit_scores = [t.get("score", 0.0) for t in gen_unit_tests]
            
            selected_units = item.get("selected_unit_tests", [])
            
            if gen_unit_tests:
                data_case_for_eval = {
                    "test_cases": gen_unit_tests,
                    "test_type": test_type,
                    "fn_name": fn_name
                }
                eval_res = eval_code(gt_code, data_case_for_eval, "already", early_stop=0, timeout=5)
                res_list = eval_res.get("result_list", [])
                while len(res_list) < len(gen_unit_tests):
                    res_list.append({"status": "Evaluation Error"})
                    
                for i, t in enumerate(gen_unit_tests):
                    status = res_list[i].get("status", "")
                    unit_test_correctness.append(status == "Accepted")
                    is_ut_selected.append(t in selected_units)
                    
                    if status not in ["Time Limit Exceeded", "Runtime Error", "Memory Limit Exceeded", "Evaluation Error"]:
                        err, covered = run_test_coverage(gt_path, t["input"], fn_name if test_type != "stdio" else None)
                        if not err:
                            unit_test_coverage_lines.append(list(covered.intersection(total_statements)))
                        else:
                            unit_test_coverage_lines.append([])
                    else:
                        unit_test_coverage_lines.append([])
                        
            results["unit_test_correctness"] = unit_test_correctness
            results["unit_test_coverage_lines"] = unit_test_coverage_lines
            results["is_ut_selected"] = is_ut_selected
            results["unit_scores"] = unit_scores

        finally:
            if os.path.exists(gt_path):
                os.remove(gt_path)

    # --- 3: Property Checkers ---
    # We can evaluate property checkers if they exist and private cases exist
    checkers = item.get("property_checkers", [])
    selected_checkers = item.get("selected_property_checkers", [])
    
    checker_scores = [c.get("score", 0.0) for c in checkers]
    
    for checker in checkers:
        code = checker.get("code", "")
        is_correct = True
        
        for case in private_cases[:50]:
            inp = case["input"]
            out = case["output"]
            
            real_inp = inp
            real_out = out
            if test_type == "list_params":
                if isinstance(inp, str):
                    try: real_inp = [json.loads(line) for line in inp.splitlines()]
                    except:
                        try: real_inp = [ast.literal_eval(line) for line in inp.splitlines()]
                        except: pass
                if isinstance(out, str):
                    try: real_out = json.loads(out)
                    except:
                        try: real_out = ast.literal_eval(out)
                        except: pass
            
            try:
                # We use execute_property_checker to safely run the code
                try:
                    res = execute_property_checker(code, real_inp, real_out)
                except:
                    res = False
                if not res:
                    is_correct = False
                    break
            except Exception:
                is_correct = False
                break
                
        prop_checker_correctness.append(is_correct)
        is_pc_selected.append(checker in selected_checkers)
        
    results["prop_checker_correctness"] = prop_checker_correctness
    results["is_pc_selected"] = is_pc_selected
    results["checker_scores"] = checker_scores
    
    return idx, results

def test_statistics(config: Dict[str, Any], dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Module 4: Test Statistics Implementation
    """
    print(f"\n[Final Method V4] Running Test Statistics...")
    
    output_dir = os.path.join(config["output_dir"], "final_method_v4")
    output_file = os.path.join(output_dir, "step4_statistics.jsonl")
    
    if config.get("continue_existing") and os.path.exists(output_file):
        print("Importing existing statistics results...")
        from utils.utils import import_result_from_file
        import_result_from_file(dataset, output_file)
        from final_method_v4.plotting import plot_test_statistics
        plot_test_statistics(config, dataset)
        return dataset

    tasks = []
    for i, item in enumerate(dataset):
        tasks.append((i, item, config))
        
    print(f"Calculating statistics for {len(tasks)} items...")
    results_map = {}
    
    import tqdm
    with MyNoDaemonPool(processes=config.get("eval_worker_num", config["eval_worker_num"])) as pool:
        for idx, res in tqdm.tqdm(pool.imap_unordered(worker_statistics, tasks), total=len(tasks)):
            results_map[idx] = res
            
    for idx, res in results_map.items():
        if res:
            dataset[idx].update(res)
            
    save_result_to_file(dataset, output_file, truncate_len=1000000000)
    
    from final_method_v4.plotting import plot_test_statistics
    plot_test_statistics(config, dataset)
    
    return dataset

