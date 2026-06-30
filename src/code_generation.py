import json
import os
from datetime import datetime
from typing import List, Dict, Any
from pathlib import Path
import sys
import re

# 添加src目录到路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from llm_api.llm_api import llm_api_multi_thread
from prompts.prompts import get_code_generation_prompt
from evaluation.eval import batch_eval_code
from utils.utils import extract_code_from_response


def generate_code(config: Dict[str, Any], dataset: List[Dict[str, Any]]) -> None:
    """
    代码生成主函数
    
    Args:
        config: 配置字典，包含模型名称、温度等参数
        dataset: 预处理后的数据集
    """
    # 构建输出目录路径: src/output/模型名称/数据集类型/
    output_dir = config["output_dir"]
    output_file = os.path.join(
        output_dir, 
        f"code_generation_{config['temperature']}.jsonl"
    )
    print(f"输出文件路径: {output_file}")


    # 检查是否已经完成code生成任务
    existing_results = []
    if config["continue_existing"] and os.path.exists(output_file):
        with open(output_file, "r") as f:
            existing_results = [json.loads(line) for line in f]
        pass_flag = len(existing_results) == len(dataset)
        if pass_flag:
            for i, result in enumerate(existing_results):
                pass_flag = pass_flag and result["hash_value"] == dataset[i]["hash_value"]
                dataset[i]["generated_code"] = result["generated_code"]
        if pass_flag:
            print("所有数据已处理完成，跳过代码生成！")
            return dataset
        print("已有结果规模或者哈希值对不上，将重新生成代码！")
    
    
    # 准备prompts列表
    print(f"准备生成代码\n共 {len(dataset)} 条数据\n")
    prompt_list = [
        get_code_generation_prompt(
            item["question_content"], item["starter_code"]
        ) for item in dataset
    ]
    # 准备API参数
    api_parameters = {
        "model": config["model_name"],
        "temperature": config["temperature"],
        "top_p": config["top_p"],
        "max_tokens": config["max_tokens"]
    }
    # 调用多线程API生成代码
    print(f"准备调用api生成代码\n共 {len(dataset)} 条数据\n使用 32 个线程并行...")
    response_list = llm_api_multi_thread(
        prompt_list=prompt_list,
        parameters=api_parameters,
        thread_num=64
    )
    for i, response in enumerate(response_list):
        # 提取```python```中的代码
        code = extract_code_from_response(response)
        dataset[i]["code_generation_prompt"] = prompt_list[i]
        dataset[i]["generated_code"] = code
    

    # 保存结果
    with open(output_file, "w") as f:
        for i, data_case in enumerate(dataset):
            f.write(json.dumps({
                "index": data_case["index"],
                "hash_value": data_case["hash_value"],
                "generated_code": data_case["generated_code"],
                "code_generation_prompt": data_case["code_generation_prompt"],
                "response_content": response_list[i],
            }, ensure_ascii=False) + "\n")
    
    print(f"\n代码生成完成！结果已保存到: {output_file}")
    return dataset



def generate_code_eval(config: Dict[str, Any], dataset: List[Dict[str, Any]]) -> None:
    # 构建输出目录路径: src/output/模型名称/数据集类型/
    output_dir = config["output_dir"]
    output_file = os.path.join(
        output_dir,
        f"code_generation_eval_{config['temperature']}.jsonl"
    )
    print(f"输出文件路径: {output_file}")

    # 检查是否已经完成code生成评估任务
    existing_results = []
    if config["continue_existing"] and os.path.exists(output_file):
        with open(output_file, "r") as f:
            existing_results = [json.loads(line) for line in f]
        pass_flag = len(existing_results) == len(dataset)
        if pass_flag:
            for i, result in enumerate(existing_results):
                pass_flag = pass_flag and result["hash_value"] == dataset[i]["hash_value"]
                dataset[i]["code_generation_eval_result"] = result["code_generation_eval_result"]
        if pass_flag:
            print("所有数据已处理完成，跳过代码生成！")
            return dataset
        print("已有结果规模或者哈希值对不上，将重新生成代码！")
    
    
    code_list = [data_case["generated_code"] for data_case in dataset]
    data_case_list = [data_case["raw_data"] for data_case in dataset]
    result = batch_eval_code(
        code_list,
        data_case_list,
        dataset_type=config["dataset_type"],
        worker_num=config["eval_worker_num"],
        early_stop=True
    )
    for i, data_case in enumerate(dataset):
        data_case["code_generation_eval_result"] = result[i]
    

    # 保存结果
    with open(output_file, "w") as f:
        for i, data_case in enumerate(dataset):
            f.write(json.dumps({
                "index": data_case["index"],
                "hash_value": data_case["hash_value"],
                "difficulty": data_case["raw_data"]["difficulty"] if "difficulty" in data_case["raw_data"] else "",
                "code_generation_eval_result": data_case["code_generation_eval_result"]
            }, ensure_ascii=False) + "\n")
    
    print(f"\n代码生成评估完成！结果已保存到: {output_file}")
    return dataset