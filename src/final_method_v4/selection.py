import json
import os
import ast
import sys
import numpy as np
import concurrent.futures
from typing import List, Dict, Any
from tqdm import tqdm
from multiprocessing.pool import Pool

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.execution import execute_property_checker
from utils.utils import save_result_to_file, import_result_from_file

import importlib

# We need a non-daemon pool to allow multiprocessing within multiprocessing if needed
class MyNoDaemonProcess(importlib.import_module('multiprocessing').Process):
    def _get_daemon(self):
        return False
    def _set_daemon(self, value):
        pass
    daemon = property(_get_daemon, _set_daemon)

class MyNoDaemonContext(type(importlib.import_module('multiprocessing').get_context())):
    Process = MyNoDaemonProcess

class MyNoDaemonPool(Pool):
    def __init__(self, *args, **kwargs):
        kwargs['context'] = MyNoDaemonContext()
        super(MyNoDaemonPool, self).__init__(*args, **kwargs)


def worker_cross_validate(args):
    """
    Worker to run cross validation for a single problem.
    """
    idx, all_unit_tests, checkers, test_type = args
    
    # Matrix: [num_unit_tests][num_checkers]
    # Stores True (Pass), False (Fail/Error)
    results_matrix = []
    
    for test in all_unit_tests:
        row = []
        inp = test.get("input")
        out = test.get("output")
        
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
                
        for checker in checkers:
            code = checker.get("code", "")
            if not code:
                row.append(False)
                continue
                
            try:
                res = execute_property_checker(code, real_inp, real_out)
                if test_type == "list_params" and isinstance(real_inp, list) and len(inp.split("\n")) == 1:
                    res = execute_property_checker(code, real_inp[0], real_out)
                if "Compare the expected total milk with the user's output" in code:
                    print(real_inp, real_out, res)
                row.append(res)
            except:
                row.append(False)
                
        results_matrix.append(row)
        
    return idx, results_matrix

def otsu_threshold(scores):
    """
    Calculates Otsu's threshold for a 1D array of scores.
    Separates the scores into two classes to minimize intra-class variance.
    Returns the threshold value.
    """
    if not scores:
        return 0
    
    scores = np.array(scores)
    unique_scores = np.unique(scores)
    
    if len(unique_scores) <= 1:
        return np.mean(scores) if len(scores) > 0 else 0
        
    best_threshold = 0
    best_variance = float('inf')
    
    for threshold in unique_scores[:-1]:
        class1 = scores[scores <= threshold]
        class2 = scores[scores > threshold]
        
        if len(class1) == 0 or len(class2) == 0:
            continue
            
        var1 = np.var(class1)
        var2 = np.var(class2)
        
        weight1 = len(class1) / len(scores)
        weight2 = len(class2) / len(scores)
        
        intra_class_variance = weight1 * var1 + weight2 * var2
        
        if intra_class_variance < best_variance:
            best_variance = intra_class_variance
            best_threshold = threshold
            
    return best_threshold

def select_tests_and_checkers(config: Dict[str, Any], dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    print(f"\n[Final Method V4] Cross-Validation & Selection...")
    
    output_dir = os.path.join(config["output_dir"], "final_method_v4")
    output_file = os.path.join(output_dir, "step4_selection.jsonl")
    
    if config.get("continue_existing") and os.path.exists(output_file):
        print("Importing existing selection results...")
        import_result_from_file(dataset, output_file)
        return dataset
        
    tasks = []
    for i, item in enumerate(dataset):
        unit_tests = item["unit_tests"]
        if item.get("public_test_cases"):
            unit_tests.extend(item.get("public_test_cases", []))
        elif unit_tests:
            unit_tests.append(item["unit_tests"][0])

        checkers = item.get("property_checkers", [])
        
        if not unit_tests or not checkers:
            item["selected_unit_tests"] = []
            item["selected_property_checkers"] = []
            continue
            
        starter_code = item.get("starter_code", "")
        test_type = "list_params" if starter_code.strip() else "stdio"
        
        tasks.append((i, unit_tests, checkers, test_type))
        
    print(f"Running cross-validation on {len(tasks)} problems...")
    
    results_map = {}
    if tasks:
        with MyNoDaemonPool(processes=config.get("eval_worker_num", config["eval_worker_num"])) as pool:
            for res in tqdm(pool.imap_unordered(worker_cross_validate, tasks), total=len(tasks)):
                results_map[res[0]] = res[1]
                
    for i, item in enumerate(dataset):
        if i not in results_map:
            continue
            
        matrix = results_map[i]
        if not matrix:
            continue
            
        np_matrix = np.array(matrix, dtype=int)
        unit_tests = item["unit_tests"]
        for j in range(len(unit_tests)-1,-1,-1):
            if j < config["unit_test_num"]:
                unit_tests[j]["score"] = True
        checkers = item["property_checkers"]
        
        # Scoring logic
        # Start with 1 point for checkers
        checker_scores = np.ones(len(checkers), dtype=float)
        
        
        # If we have public tests, it can effectively valid the property checkers
        good_test_indices = [idx for idx, t in enumerate(unit_tests) if "score" not in t]
        print(good_test_indices)
        if good_test_indices:
            good_test_rows = np_matrix[good_test_indices]
            pass_all_good = np.all(good_test_rows == 1, axis=0)
            checker_scores += pass_all_good.astype(float) * 10
        print(checker_scores)
            
            
        # 1. Score unit tests based on checker results
        unit_scores = np.zeros(len(unit_tests), dtype=float)
        for t_idx, test in enumerate(unit_tests):
            passed_checkers = np_matrix[t_idx] == 1
            score = np.sum(checker_scores[passed_checkers])
            unit_scores[t_idx] = score
            if "score" in test:
                test["score"] = score
                
        # 2. Score property checkers based on weighted unit tests
        # Sort generated unit tests by score to rank them
        gen_indices = [idx for idx, t in enumerate(unit_tests)]
        if gen_indices:
            gen_scores = unit_scores[gen_indices]
            
            # Use ranks for weights (higher rank = positive weight, lower rank = negative weight)
            ranks = np.argsort(np.argsort(gen_scores))
            # Map ranks to [-1, 1]
            n_gen = len(gen_indices)
            if n_gen > 1:
                weights = (ranks / (n_gen - 1)) * 2 - 1
            else:
                weights = np.array([1.0])
                
            for w_idx, t_idx in enumerate(gen_indices):
                passed_by_checker = np_matrix[t_idx] == 1
                failed_by_checker = np_matrix[t_idx] == 0
                
                weight = weights[w_idx]
                
                # If pass and weight > 0 -> add
                # If pass and weight < 0 -> deduct
                checker_scores += passed_by_checker * weight / 10
                # If fail and weight > 0 -> deduct
                # If fail and weight < 0 -> add
                checker_scores -= failed_by_checker * weight / 10
                
        for c_idx, checker in enumerate(checkers):
            checker["score"] = float(checker_scores[c_idx])
            
        # 3. Otsu's Thresholding for selection
        u_scores_to_thresh = [t["score"] for t in unit_tests if "score" in t]
        u_thresh = otsu_threshold(u_scores_to_thresh)
        selected_units = [t for t in unit_tests if "score" in t and t["score"] > u_thresh]
        
        c_scores_to_thresh = [c["score"] for c in checkers]
        c_thresh = otsu_threshold(c_scores_to_thresh)
        selected_checkers = [c for c in checkers if c["score"] > c_thresh]
            
        # Sort the selected ones by score descending
        selected_units.sort(key=lambda x: x.get("score", float('inf')), reverse=True)
        selected_checkers.sort(key=lambda x: x.get("score", 0), reverse=True)
        
        item["unit_tests"] = unit_tests
        item["property_checkers"] = checkers
        item["selected_unit_tests"] = selected_units
        item["selected_property_checkers"] = selected_checkers
        
    save_result_to_file(dataset, output_file, truncate_len=100000000)

    return dataset
