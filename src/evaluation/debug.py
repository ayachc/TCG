try:
    from .eval import *
except:
    from eval import *

def test_humaneval():
    data = []
    with open("datasets/humaneval/test.jsonl", "r") as f:
        for line in f:
            data.append(json.loads(line))
    code_list = []
    data_case_list = []
    for data_case in data:
        code = data_case['prompt'].splitlines()
        for i,line in enumerate(code):
            if line.strip().startswith("def"):
                code = code[:i+1]
                break
        code = "\n".join(code) + "\n"
        code += data_case["canonical_solution"]
        code_list.append(code)
        data_case_list.append(data_case)
    return batch_eval_code(code_list, data_case_list, "humaneval")
    
def test_mbpp():
    data = []
    with open("datasets/mbpp/mbpp.jsonl", "r") as f:
        for line in f:
            data.append(json.loads(line))
    code_list = []
    data_case_list = []
    for data_case in data:
        code = data_case['code']
        code_list.append(code)
        data_case_list.append(data_case)
    return batch_eval_code(code_list, data_case_list, "mbpp")


def test_apps():
    data = []
    with open("datasets/apps/apps100.jsonl", "r") as f:
        for line in f:
            data.append(json.loads(line))
    data = random.sample(data, 100)
    code_list = []
    data_case_list = []
    for data_case in data:
        try:
            code = json.loads(data_case['solutions'])
            code = code[0]
            assert code
            assert json.loads(data_case['input_output'])['inputs']
        except:
            continue
        code_list.append(code)
        data_case_list.append(data_case)
    return batch_eval_code(code_list, data_case_list, "apps")

def test_codecontests():
    data = []
    with open("datasets/codecontests/test.jsonl", "r") as f:
        for line in f:
            data.append(json.loads(line))
    code_list = []
    data_case_list = []
    for data_case in data:
        languages = data_case['solutions']['language']
        solutions = data_case['solutions']['solution']
        for i in range(len(languages)):
            if languages[i] == 3:
                code = solutions[i]
                code_list.append(code)
                data_case_list.append(data_case)
                break
    return batch_eval_code(code_list, data_case_list, "codecontests")


def test_livecodebench():
    data = []
    with open("datasets/livecodebench/livecodebenchv5.jsonl", "r") as f:
        for line in f:
            data.append(json.loads(line))
    data = data[:1]
    code_list = []
    data_case_list = []
    for data_case in data:
        code = """
x = input()
if x == 5 or x == "5":
    while True:
        pass
else:
    print("2")
        """
        code_list.append(code)
        data_case_list.append(data_case)
    return batch_eval_code(code_list, data_case_list, "livecodebench")

def test_repoexec():
    data = []
    with open("datasets/repoexec/full100.jsonl", "r") as f:
        for line in f:
            data.append(json.loads(line))
    # data = data[:20]
    code_list = []
    data_case_list = []
    for data_case in data:
        check = data_case['check']
        check = check.replace("/output", "datasets/repoexec/data_with_test_case")
        code_list.append(check)
        # print(check)
        data_case_list.append(data_case)
    return batch_eval_code(code_list, data_case_list, "repoexec")

if __name__ == "__main__":
    random.seed(42)
    results = test_mbpp()
    pass_count = 0
    lst = []
    for i, result in enumerate(results):
        
        if result["status"] == "Accepted":
            pass_count += 1
        else:
            lst.append(i)
            print(result["status"])
            print(json.dumps(result, indent=2))
            break

    print(f"Pass count: {pass_count} / {len(results)}")
    print(f"Failed indices: {lst}")
    print(f"Failed count: {len(lst)}")