import json
import os
import ast
import sys
import time
import numpy as np
from typing import List, Dict, Any
from pathlib import Path
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from llm_api.llm_api import llm_api_multi_thread
from prompts.prompts import get_code_refinement_prompt, get_code_refinement_analysis_prompt
from utils.utils import extract_code_from_response, save_result_to_file
from evaluation.eval import eval_code, batch_eval_code, format_error_feedback
from final_method_v4.plotting import plot_repair_trajectory

def check_code_pass_rate(
    item: Dict[str, Any], 
    code: str, 
    selected_unit_tests: List[Dict[str, Any]],
    selected_checkers: List[Dict[str, Any]],
    prop_test_cases: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Run code on selected unit tests and property tests.
    """
    error_feedback = ""
    
    starter_code = item.get("starter_code", "")
    test_type = "list_params" if starter_code.strip() else "stdio"
    fn_name = item.get("fn_name", None)
    
    # 1. Unit Tests
    unit_pass_count = 0
    total_unit = len(selected_unit_tests)
    
    if total_unit > 0:
        data_case = {
            "test_cases": selected_unit_tests,
            "test_type": test_type,
            "fn_name": fn_name
        }
        res = eval_code(code, data_case, "already", timeout=5, early_stop=0)
        
        if res.get("result_list"):
            unit_pass_count = sum(1 for r in res["result_list"] if r.get("status") == "Accepted")
            
        if res["status"] != "Accepted":
            error_feedback += f"Failed on selected unit tests ({unit_pass_count}/{total_unit} passed).\n"
            error_feedback += format_error_feedback(res)
            
    unit_pass_rate = unit_pass_count / total_unit if total_unit > 0 else 1.0
    
    # 2. Property Tests
    st_time = time.time()
    prop_pass_count = 0
    total_prop = len(selected_checkers) * len(prop_test_cases)
    
    if total_prop > 0:
        prop_inputs_only = [t["input"] for t in prop_test_cases]
        
        data_case_prop = {
            "test_cases": prop_test_cases,
            "test_type": test_type,
            "fn_name": fn_name
        }
        
        res_prop = eval_code(code, data_case_prop, "already", timeout=5, early_stop=0)
        exec_results = res_prop.get("result_list", [])
        
        for i, exec_res in enumerate(exec_results):
            # if error_feedback: break
            if time.time() - st_time > 30: break
            if i >= len(prop_test_cases): break
            
            if exec_res.get("status") not in ["Accepted", "Wrong Answer"]:
                if not error_feedback:
                    error_feedback += f"Error on property input: {exec_res.get('status')}\n"
                continue 
                
            output = exec_res.get("predict", "")
            inp = prop_inputs_only[i]
            
            real_inp = inp
            real_out = output
            
            if test_type == "list_params":
                if isinstance(inp, str):
                    try: real_inp = [json.loads(line) for line in inp.splitlines()]
                    except: 
                        try: real_inp = [ast.literal_eval(line) for line in inp.splitlines()]
                        except: pass
                
                if isinstance(output, str):
                    try: real_out = json.loads(output)
                    except: 
                        try: real_out = ast.literal_eval(output)
                        except: pass
            
            # Execute checkers
            input_pass_all_checkers = True
            for checker in selected_checkers:
                checker_code = checker.get("code", "")
                if not checker_code:
                    continue
                    
                try:
                    from utils.execution import execute_property_checker
                    checker_res = execute_property_checker(checker_code, real_inp, real_out)
                    if test_type == "list_params" and isinstance(real_inp, list) and len(inp.split("\n")) == 1:
                        checker_res = execute_property_checker(checker_code, real_inp[0], real_out)
                        
                    if checker_res:
                        prop_pass_count += 1
                    else:
                        input_pass_all_checkers = False
                except:
                    input_pass_all_checkers = False
                    
            if not input_pass_all_checkers and not error_feedback:
                error_feedback += f"Failed property checks on input:\n{inp}\nOutput:\n{output}\n"

    prop_pass_rate = prop_pass_count / total_prop if total_prop > 0 else 1.0
    passed = (unit_pass_rate == 1.0) and (prop_pass_rate == 1.0)
    
    return {
        "unit_pass_rate": unit_pass_rate,
        "prop_pass_rate": prop_pass_rate,
        "passed": passed,
        "error_feedback": error_feedback
    }

def run_private_test(config: Dict[str, Any], dataset: List[Dict[str, Any]], code_key: str = "best_code") -> List[Dict[str, Any]]:
    print(f"Running private evaluation on {code_key}...")
    code_list = [item.get(code_key, "") for item in dataset]
    data_case_list = [item.get("raw_data") for item in dataset]
    
    results = batch_eval_code(
        code_list,
        data_case_list,
        dataset_type=config["dataset_type"],
        worker_num=config["eval_worker_num"],
        early_stop=True
    )
    
    return results

def worker_check(args):
    idx, item, code = args
    selected_unit = item.get("selected_unit_tests", [])
    selected_props = item.get("selected_property_checkers", [])
    prop_cases = item.get("property_test_cases", [])
    
    res = check_code_pass_rate(item, code, selected_unit, selected_props, prop_cases)
    return idx, res

def repair_loop(config: Dict[str, Any], dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    print(f"\n[Final Method V4] Repair Loop...")
    output_dir = os.path.join(config["output_dir"], "final_method_v4")

    save_result_to_file(dataset, os.path.join(output_dir, "step4.5_repair.jsonl"))
    
    for item in dataset:
        item["best_code"] = item.get("generated_code", "")
        item["best_score"] = -1.0
        
    history = {
        "unit_pass_rate": [],
        "prop_pass_rate": [],
        "private_pass_rate": []
    }
        
    print("\n--- Repair Round 0 (Initial) ---")
    tasks = []
    for i, item in enumerate(dataset):
        tasks.append((i, item, item["generated_code"]))
        
    results_map = {}
    with ProcessPoolExecutor(max_workers=config["eval_worker_num"]) as executor:
        for idx, res in tqdm(executor.map(worker_check, tasks), total=len(tasks)):
            results_map[idx] = res
            
    avg_unit = 0
    avg_prop = 0
    
    for i, item in enumerate(dataset):
        res = results_map[i]
        item["last_check_res"] = res
        item["check_res_iter0"] = res
        
        score = (res["unit_pass_rate"] + res["prop_pass_rate"]) / 2
        item["best_score"] = score
        
        avg_unit += res["unit_pass_rate"]
        avg_prop += res["prop_pass_rate"]
        
    history["unit_pass_rate"].append(avg_unit / len(dataset))
    history["prop_pass_rate"].append(avg_prop / len(dataset))
    
    private_result = run_private_test(config, dataset, "best_code")
    acc = 0.0
    for idx, res in enumerate(private_result):
        if res["status"] == "Accepted": acc += 1.0
    history["private_pass_rate"].append(acc / len(dataset))
    
    max_rounds = config.get("max_iterations", 5)
    api_params = {
        "model": config["model_name"],
        "temperature": config["temperature"],
        "top_p": config["top_p"],
        "max_tokens": config["max_tokens"]
    }
    
    for round_idx in range(max_rounds):
        print(f"\n--- Repair Round {round_idx + 1}/{max_rounds} ---")
        
        repair_indices = []
        analysis_prompts = []
        
        for i, item in enumerate(dataset):
            res = item["last_check_res"]
            # If a problem has passed all tests, we don't need to fix it, just carry over the code
            if not res["passed"]:
                repair_indices.append(i)
                code_to_fix = item.get(f"repaired_code_iter{round_idx}" if round_idx > 0 else "generated_code", "")
                
                analysis_prompt = get_code_refinement_analysis_prompt(
                    item["question_content"],
                    item.get("starter_code", ""),
                    code_to_fix,
                    res.get("error_feedback", "")
                )
                analysis_prompts.append(analysis_prompt)
            else:
                # Carry over passing code directly
                code_to_carry = item.get(f"repaired_code_iter{round_idx}" if round_idx > 0 else "generated_code", "")
                item[f"repaired_code_iter{round_idx+1}"] = code_to_carry
                item[f"check_res_iter{round_idx+1}"] = res
                
        if not repair_indices:
            print("All passed! Stopping.")
            # Pad history for remaining rounds
            for _ in range(round_idx, max_rounds):
                history["unit_pass_rate"].append(history["unit_pass_rate"][-1])
                history["prop_pass_rate"].append(history["prop_pass_rate"][-1])
                history["private_pass_rate"].append(history["private_pass_rate"][-1])
            break
            
        print(f"Requesting Analysis for {len(repair_indices)} codes...")
        analysis_responses = llm_api_multi_thread(analysis_prompts, api_params, 32)
        
        repair_prompts = []
        for j, idx in enumerate(repair_indices):
            item = dataset[idx]
            res = item["last_check_res"]
            code_to_fix = item.get(f"repaired_code_iter{round_idx}" if round_idx > 0 else "generated_code", "")
            
            # Use analysis inside the repair prompt by passing it as refine_tips
            repair_prompt = get_code_refinement_prompt(
                item["question_content"],
                item.get("starter_code", ""),
                code_to_fix,
                res.get("error_feedback", ""),
                refine_tips=analysis_responses[j]
            )
            repair_prompts.append(repair_prompt)
            
        print(f"Requesting Code Repair for {len(repair_indices)} codes...")
        repair_responses = llm_api_multi_thread(repair_prompts, api_params, 32)
        
        for j, idx in enumerate(repair_indices):
            item = dataset[idx]
            new_code = extract_code_from_response(repair_responses[j])
            item[f"repaired_code_iter{round_idx+1}"] = new_code
            
        tasks = []
        for idx in repair_indices:
            item = dataset[idx]
            code = item[f"repaired_code_iter{round_idx+1}"]
            tasks.append((idx, item, code))
            
        results_map = {}
        if tasks:
            with ProcessPoolExecutor(max_workers=config["eval_worker_num"]) as executor:
                for idx, res in tqdm(executor.map(worker_check, tasks), total=len(tasks)):
                    results_map[idx] = res
                    
        avg_unit = 0
        avg_prop = 0
        
        for i, item in enumerate(dataset):
            if i in repair_indices:
                res = results_map[i]
                item["last_check_res"] = res
                item[f"check_res_iter{round_idx+1}"] = res
                
                score = (res["unit_pass_rate"] + res["prop_pass_rate"]) / 2
                if score >= item["best_score"]:
                    item["best_score"] = score
                    item["best_code"] = item[f"repaired_code_iter{round_idx+1}"]
            else:
                res = item["last_check_res"]
                
            avg_unit += res["unit_pass_rate"]
            avg_prop += res["prop_pass_rate"]
            
        history["unit_pass_rate"].append(avg_unit / len(dataset))
        history["prop_pass_rate"].append(avg_prop / len(dataset))
        
        private_result = run_private_test(config, dataset, "best_code")
        acc = 0.0
        for idx, res in enumerate(private_result):
            if res["status"] == "Accepted": acc += 1.0
            dataset[idx][f"private_test_result_iter{round_idx+1}"] = res["score"]
            dataset[idx][f"private_test_status_iter{round_idx+1}"] = res["status"]
            
        history["private_pass_rate"].append(acc / len(dataset))
        print(f"Private pass rate: {history['private_pass_rate'][-1]}")
        
        save_result_to_file(dataset, os.path.join(output_dir, f"step4_repair_round{round_idx+1}.jsonl"))
        
    plot_repair_trajectory(config, history)
    save_result_to_file(dataset, os.path.join(output_dir, "step4_repair.jsonl"))
    return dataset
