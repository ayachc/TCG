import json
import os
import sys
import re
import concurrent.futures
from typing import List, Dict, Any
from pathlib import Path
from copy import deepcopy

from urllib3 import response

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from llm_api.llm_api import llm_api_multi_thread
from prompts.prompts import (
    get_simple_test_case_prompt,
    get_test_input_generator_prompt,
    get_property_checker_prompt,
    reference_properties
)
from utils.utils import extract_code_from_response, extract_json_from_response, save_result_to_file, import_result_from_file
from utils.execution import execute_input_generator

def generate_unit_tests(config: Dict[str, Any], dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    print(f"\n[Final Method V4] Generating Unit Tests...")
    
    output_dir = os.path.join(config["output_dir"], "final_method_v4")
    output_file = os.path.join(output_dir, "step1_unit_tests.jsonl")
    
    if config.get("continue_existing") and os.path.exists(output_file):
        print("Importing existing unit tests...")
        import_result_from_file(dataset, output_file)
        return dataset
        
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    prompts = []
    indices = []
    
    for idx, item in enumerate(dataset):
        dataset[idx]["unit_tests"] = []
        tot = 0
        for i in range(1, config["unit_test_num"]):
            for j in ["divide", "normal", "divide", "normal"]:
                if tot >= config["unit_test_num"]:
                    break
                tot += i
                prompts.append(get_simple_test_case_prompt(item["question_content"], item["starter_code"], i, j))
                indices.append(idx)
    
    print(f"Requesting tests for {len(dataset)} questions")
    api_params = config["api_params"]
    api_params["temperature"] = 0.8 # Fixed temperature
    responses = llm_api_multi_thread(prompts, api_params, config["eval_worker_num"]*4)
    
    for i, response in enumerate(responses):
        idx = indices[i]
        tests = extract_json_from_response(response)
        dataset[idx]["unit_tests"].extend(tests)
    
    for item in dataset:
        while(len(item["unit_tests"]) and len(item["unit_tests"]) < config["unit_test_num"]):
            item["unit_tests"].extend(item["unit_tests"])
        item["unit_tests"] = item["unit_tests"][:config["unit_test_num"]]
    
    save_result_to_file(dataset, output_file, truncate_len=1000000000)
    return dataset


def generate_property_inputs(config: Dict[str, Any], dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    print(f"\n[Final Method V4] Generating Property Inputs...")
    
    output_dir = os.path.join(config["output_dir"], "final_method_v4")
    output_file = os.path.join(output_dir, "step2_property_inputs.jsonl")
    
    if config.get("continue_existing") and os.path.exists(output_file):
        print("Importing existing property inputs...")
        import_result_from_file(dataset, output_file)
        return dataset
        
    prompts_small = []
    prompts_large = []
    
    for item in dataset:
        prompts_small.append(get_test_input_generator_prompt(item["question_content"], item["starter_code"], "small"))
        prompts_large.append(get_test_input_generator_prompt(item["question_content"], item["starter_code"], "large"))
    
    print("Requesting Input Generator Scripts (Small & Large)...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        future_small = executor.submit(llm_api_multi_thread, prompts_small, config["api_params"], 32)
        future_large = executor.submit(llm_api_multi_thread, prompts_large, config["api_params"], 32)
        
        responses_small = future_small.result()
        responses_large = future_large.result()
        
    tasks = []
    for i in range(len(dataset)):
        tasks.append({"idx": i, "type": "small", "resp": responses_small[i], "prompt": prompts_small[i]})
        tasks.append({"idx": i, "type": "large", "resp": responses_large[i], "prompt": prompts_large[i]})
        
    final_inputs = {i: {"small": [], "large": []} for i in range(len(dataset))}
    
    for attempt in range(4):
        if not tasks: break
        
        print(f"Processing/Executing {len(tasks)} input generators (Round {attempt})...")
        
        for t in tasks:
            t["code"] = extract_code_from_response(t["resp"])
            t["code"] = t["code"].replace("__name__ == \"__main__\"", "True")
            
        def worker_exec(task):
            code = task["code"]
            out = execute_input_generator(code, 1)
            if out:
                out = execute_input_generator(code, 10) # Execute 10 times to get 10 random inputs
                return task, True, out
            return task, False, []
            
        next_tasks = []
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=32) as executor:
            futures = [executor.submit(worker_exec, t) for t in tasks]
            
            for f in concurrent.futures.as_completed(futures):
                task, success, inputs = f.result()
                idx = task["idx"]
                typ = task["type"]
                
                if success and len(inputs) >= 1:
                    final_inputs[idx][typ] = inputs[:10]
                    dataset[idx][f"property_test_cases_{typ}_code"] = task["code"]
                else:
                    if attempt < 3:
                        retry_prompt = task["prompt"] + f"\n\nUser Code:\n```python\n{task['code']}\n```\n\nThe above code failed to execute or generate valid output. Please fix it."
                        next_tasks.append({
                            "idx": idx,
                            "type": typ,
                            "prompt": task["prompt"],
                            "_retry_prompt": retry_prompt
                        })
                        
        if next_tasks and attempt < 3:
            print(f"Retrying {len(next_tasks)} generators...")
            prompts_to_run = [t["_retry_prompt"] for t in next_tasks]
            retry_resps = llm_api_multi_thread(prompts_to_run, config["api_params"], 32)
            
            for j, t in enumerate(next_tasks):
                t["resp"] = retry_resps[j]
                del t["_retry_prompt"]
                
            tasks = next_tasks
        else:
            tasks = []
            
    for i, item in enumerate(dataset):
        prop_test_cases = []
        starter_code = item.get("starter_code", "")
        test_type = "list_params" if starter_code.strip() else "stdio"
        fn_name = item.get("fn_name", "")
        
        # 10 small + 10 large = 20 tests
        all_inputs = final_inputs[i]["small"][:10] + final_inputs[i]["large"][:10]
        
        for inp in all_inputs:
            prop_test_cases.append({
                "input": inp,
                "output": "" # Empty as requested
            })
        
        if len(prop_test_cases) < 20:
            prop_test_cases.extend(item["unit_tests"])
            prop_test_cases = prop_test_cases[:20]
            
        item["property_test_cases"] = prop_test_cases
        
    save_result_to_file(dataset, output_file, truncate_len=1000000000)
    return dataset


def generate_property_checkers(config: Dict[str, Any], dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    print(f"\n[Final Method V4] Generating Property Checkers...")
    
    output_dir = os.path.join(config["output_dir"], "final_method_v4")
    output_file = os.path.join(output_dir, "step3_property_checkers.jsonl")
    
    if config.get("continue_existing") and os.path.exists(output_file):
        print("Importing existing property checkers...")
        import_result_from_file(dataset, output_file)
        return dataset
    
    prompts = []
    mapping = []
    
    for i, item in enumerate(dataset):
        item["property_checkers"] = []
        
        tot = 0
        for _ in range(config["property_test_num"]):
            for p_idx, prop_desc in enumerate(reference_properties):
                if tot >= config["property_test_num"]:
                    break
                tot += 1
                prompts.append(get_property_checker_prompt(item["question_content"], item.get("starter_code", ""), prop_desc))
                mapping.append((i, p_idx))
    
    print(f"Requesting {len(prompts)} property checkers...")
    api_params = config["api_params"]
    api_params["temperature"] = 0.8
    responses = llm_api_multi_thread(prompts, api_params, config["eval_worker_num"]*4)
    
    for j, (d_idx, p_idx) in enumerate(mapping):
        resp = responses[j]
        code = extract_code_from_response(resp)
        
        dataset[d_idx]["property_checkers"].append({
            "property_index": p_idx,
            "property_desc": reference_properties[p_idx],
            "code": code
        })
        
    save_result_to_file(dataset, output_file, truncate_len=1000000000)
    return dataset

def generate_tests_main(config: Dict[str, Any], dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    generate_unit_tests(config, dataset)
    generate_property_checkers(config, dataset)
    generate_property_inputs(config, dataset)
    return dataset
