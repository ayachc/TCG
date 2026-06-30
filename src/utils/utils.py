import json
import os
import re
from typing import List, Dict, Any
from pathlib import Path
import sys
from copy import deepcopy

def extract_code_from_response(response: str) -> str:
    """Extract Python code from LLM response"""
    pattern = r"```python\s*(.*?)\s*```"
    matches = re.findall(pattern, response, re.DOTALL)
    if not matches:
        matches = re.findall(pattern, response + "```", re.DOTALL)
    if matches:
        return matches[0].strip()
    
    pattern = r"```\s*(.*?)\s*```"
    matches = re.findall(pattern, response, re.DOTALL)
    if matches:
        return matches[0].strip()
    
    return response.strip()


def extract_json_from_response(response: str) -> str:
    """Extract json from LLM response"""
    pattern = r"```json\s*(.*?)\s*```"
    matches = re.findall(pattern, response, re.DOTALL)
    if not matches:
        pattern = r"```\s*(.*?)\s*```"
        matches = re.findall(pattern, response, re.DOTALL)
    
    try:
        return json.loads(matches[0].strip())
    except:
        return []


def save_result_to_file(results: List[Dict[str, Any]], output_file: str, raw_data_dict_keys: List[str] = [], save_raw_data: bool = False, truncate_len: int = 100000):
    with open(output_file, "w") as f:
        for result in results:
            if save_raw_data:
                f.write(json.dumps(result, ensure_ascii=False) + "\n")
            else:
                temp = deepcopy(result)
                temp['raw_data'] = ""
                for key in result:
                    # print(key, len(str(temp[key])))
                    if raw_data_dict_keys and key not in raw_data_dict_keys:
                        continue
                    if len(str(temp[key])) > truncate_len:
                        temp[key] = str(temp[key])
                        temp[key] = temp[key][:1000] + "..."
                f.write(json.dumps(temp, ensure_ascii=False) + "\n")


def import_result_from_file(dataset: List[Dict[str, Any]], output_file: str):
    with open(output_file, "r") as f:
        data_cases = [json.loads(line) for line in f]
    for now, record in zip(dataset,data_cases):
        for key in record:
            if now.get(key) is None or (key=="unit_tests" and len(str(record[key])) > len(str(now.get(key, "")))):
                now[key] = record[key]

