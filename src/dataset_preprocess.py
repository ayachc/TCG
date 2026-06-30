import json
import hashlib
from typing import List, Dict, Any


def preprocess_dataset(dataset: List[Dict[str, Any]], dataset_type: str) -> List[Dict[str, Any]]:
    """
    预处理数据集的主函数
    Args:
        dataset_path: 数据集文件路径
        dataset_type: 数据集类型 (humaneval, mbpp, apps, codecontests, livecodebench)
    Returns:
        List[Dict[str, Any]]: 预处理后的数据集列表
        我们希望数据集的单个case应该被统一成如下格式
        {
            "raw_data": 原始数据case (最终评测会使用其中的private_test_cases)
            "question_content": 题目内容
            "starter_code": 起始代码 (例如leetcode平台的题目需要提供starter_code)
            "fn_name": 函数名 (在测试时需要指定llm回答的代码所使用的函数名)
            "ground_truth_code": 答案代码 (用于计算生成测试的准确性)
            "public_test_cases": 公开测试用例
            "index": 索引
            "hash_value": 哈希值（哈希题目内容得到，用于实验中断后的续做）
        }
    """
    
    def_dict = {
        "humaneval": preprocess_humaneval,
        "mbpp": preprocess_mbpp,
        "apps": preprocess_apps,
        "codecontests": preprocess_codecontests,
        "livecodebench": preprocess_livecodebench,
        "usaco": preprocess_usaco,
        "repoexec": preprocess_repoexec,
    }
    if dataset_type not in def_dict:
        raise ValueError(f"不支持的数据集类型: {dataset_type}")
    dataset = def_dict[dataset_type](dataset)

    for i, data_case in enumerate(dataset):
        data_case["index"] = i
        data_case["hash_value"] = hashlib.md5(data_case["question_content"].encode()).hexdigest()
    return dataset


def preprocess_humaneval(dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """预处理HumanEval数据集"""
    processed_dataset = []
    for data_case in dataset:
        processed_case = {"raw_data": data_case}
        processed_case["question_content"] = data_case["prompt"]
        processed_case["fn_name"] = data_case["entry_point"]
        processed_case["ground_truth_code"] = data_case["canonical_solution"]
        # 从prompt中提取starter_code
        for i, line in enumerate(data_case["prompt"].split("\n")):
            if line.strip().startswith("def "):
                processed_case["starter_code"] = "\n".join(data_case["prompt"].split("\n")[:i+1])
        assert "starter_code" in processed_case, "starter_code can't found"  
        processed_dataset.append(processed_case)
    return processed_dataset


def preprocess_mbpp(dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """预处理MBPP数据集"""
    processed_dataset = []
    for data_case in dataset:
        processed_case = {"raw_data": data_case}
        processed_case["question_content"] = data_case["prompt"]
        # 从prompt中提取starter_code和fn_name
        for i, line in enumerate(data_case["code"].split("\n")):
            if line.strip().startswith("def "):
                processed_case["starter_code"] = "\n".join(data_case["code"].split("\n")[:i+1])
                processed_case["fn_name"] = line.split("(")[0].split(" ")[-1]
        assert "starter_code" in processed_case, "starter_code can't found"  
        processed_case["ground_truth_code"] = data_case["code"]
        # mbpp没有公开测试用例，部分baseline会提供一些测试作为few shot，让模型知道函数返回值的格式
        test_cases = []
        test_list = data_case.get("test_list", [])
        for test in test_list:
            test_cases.append({
                "input": test,
                "output": ""
            })
        processed_case["public_test_cases"] = test_cases
        processed_dataset.append(processed_case)
    return processed_dataset


def preprocess_apps(dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """预处理APPS数据集"""
    processed_dataset = []
    for data_case in dataset:
        processed_case = {"raw_data": data_case}
        processed_case["question_content"] = data_case["question"]
        processed_case["starter_code"] = data_case["starter_code"]
        # 从starter_code中提取fn_name
        processed_case["fn_name"] = ""
        for i, line in enumerate(data_case["starter_code"].split("\n")):
            if line.strip().startswith("def "):
                processed_case["fn_name"] = line.split("(")[0].split(" ")[1]
        try:
            solutions = json.loads(data_case["solutions"])
            processed_case["ground_truth_code"] = solutions[0]
        except:
            processed_case["ground_truth_code"] = ""
        # apps的公开测试再题面里，部分baseline刚需公开测试
        input_output = data_case.get("input_output", {})
        input_output = json.loads(input_output)
        inputs = input_output.get("inputs", [])
        outputs = input_output.get("outputs", [])
        test_cases = []
        for inp, out in zip(inputs, outputs):
            test_cases.append({
                "input": str(inp),
                "output": str(out)
            })
            break
        processed_case["public_test_cases"] = test_cases
        processed_dataset.append(processed_case)
    return processed_dataset


def preprocess_codecontests(dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """预处理CodeContests数据集"""
    processed_dataset = []
    for data_case in dataset:
        processed_case = {"raw_data": data_case}
        processed_case["question_content"] = data_case["description"]
        # codecontest use stdio
        processed_case["starter_code"] = ""
        processed_case["fn_name"] = ""
        processed_case["ground_truth_code"] = ""

        solutions = data_case.get("solutions", "")
        try:
            solutions = json.loads(solutions)
        except:
            pass
        language_list = solutions.get("language", "")
        solution_list = solutions.get("solution", "")
        try:
            language_list = json.loads(language_list)
            solution_list = json.loads(solution_list)
        except:
            pass
        for i in range(len(language_list)):
            if language_list[i] == 3:
                processed_case["ground_truth_code"] = solution_list[i]
                break
        test_cases = []
        public_tests = data_case.get("public_tests", {})
        public_inputs = public_tests.get("input", [])
        public_outputs = public_tests.get("output", [])
        for inp, out in zip(public_inputs, public_outputs):
            test_cases.append({
                "input": str(inp),
                "output": str(out)
            })
        processed_case["public_test_cases"] = test_cases
        processed_dataset.append(processed_case)
    return processed_dataset


def preprocess_livecodebench(dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """预处理LiveCodeBench数据集"""
    processed_dataset = []
    for data_case in dataset:
        processed_case = {"raw_data": data_case}
        processed_case["question_content"] = data_case["question_content"]
        processed_case["starter_code"] = data_case["starter_code"]
        processed_case["fn_name"] = ""
        processed_case["ground_truth_code"] = ""
        processed_case["public_test_cases"] = json.loads(data_case["public_test_cases"])
        metadata = data_case.get("metadata", "")
        if isinstance(metadata, str):
            metadata = json.loads(metadata)
        if metadata.get("func_name"):
            processed_case["fn_name"] = metadata.get("func_name")
        processed_dataset.append(processed_case)
    return processed_dataset

def preprocess_usaco(dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """预处理usaco数据集"""
    processed_dataset = []
    for data_case in dataset:
        processed_case = {"raw_data": data_case}
        processed_case["question_content"] = data_case["description"]
        processed_case["starter_code"] = ""
        processed_case["fn_name"] = ""
        processed_case["ground_truth_code"] = data_case["solution_python3"]
        processed_case["public_test_cases"] = data_case["samples"]
        processed_dataset.append(processed_case)
    return processed_dataset


def preprocess_repoexec(dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """预处理repoexec数据集"""
    processed_dataset = []
    for data_case in dataset:
        processed_case = {"raw_data": data_case}
        processed_case["question_content"] = f"""
It is a Repository-Level Code Generation task.
You need to generate a function with all necessary dependencies.
Your solution code must be independently compilable and pass all tests for that function.
You will be provided with some repository code for reference. you can select the relevant parts to incorporate into your own code (Remove the comments to keep your code clean).
Below is the function signature, docstring, and the repository context:
1. Function Signature:
{data_case["function_signature"]}

2. Docstring:
{data_case["docstring"]}

3. The repository context you can use in your code:
{data_case["prompt"]}
"""
        processed_case["starter_code"] = data_case["function_signature"]
        processed_case["fn_name"] = data_case["entry_point"]
        processed_case["ground_truth_code"] = data_case["solution"]
        processed_case["public_test_cases"] = []
        processed_dataset.append(processed_case)
    return processed_dataset