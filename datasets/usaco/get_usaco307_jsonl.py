import os
import json

abs_path_now = os.path.abspath(os.path.dirname(__file__))
dict_path = os.path.join(abs_path_now, "data_copy/datasets/usaco_subset307_dict.json")
tests_path = os.path.join(abs_path_now, "data_copy/datasets/usaco_v3/tests")

with open(dict_path, "r") as f:
    data_dict = json.load(f)

for idx, data_case in data_dict.items():
    test_path = os.path.join(tests_path, str(idx))
    print(str(idx))
    test_files = os.listdir(test_path)
    test_cases = [{"input": None, "output": None, "test_type"} for _ in range(data_case['num_tests'])]
    if len(test_files) != data_case['num_tests'] * 2:
        print("test files num not match")
        continue
    for file_name in test_files:
        test_id = 0
        if file_name.endswith(".in"):
            test_id = file_name.split(".")[0]
            test_cases[int(test_id)-1]["input"] = file_name
        if file_name.endswith(".out"):
            test_id = file_name.split(".")[0]
            test_cases[int(test_id)-1]["output"] = file_name
        if file_name.startswith("I."):
            test_id = file_name.split(".")[-1]
            test_cases[int(test_id)-1]["input"] = file_name
        if file_name.startswith("O."):
            test_id = file_name.split(".")[-1]
            test_cases[int(test_id)-1]["output"] = file_name
    for i in range(data_case['num_tests']):
        for tp in ["input", "output"]:
            if test_cases[i][tp] is None:
                print("test files not match")
                print(test_cases[i])
                exit()
                continue
            with open(os.path.join(test_path, test_cases[i][tp]), "r") as f:
                test_cases[i][tp] = f.read()
    data_case["golden_test_cases"] = test_cases

with open(os.path.join(abs_path_now, "usaco307.jsonl"), "w") as f:
    for data_case in data_dict.values():
        f.write(json.dumps(data_case) + "\n")
    