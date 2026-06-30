try:
    from .eval import *
except:
    from eval import *



def test_livecodebench():
    data = []
    with open("livecodebenchv5_3.jsonl", "r") as f:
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

if __name__ == "__main__":
    random.seed(42)
    results = test_livecodebench()
    pass_count = 0
    lst = []
    for i, result in enumerate(results):
        
        if result["status"] == "Accepted":
            pass_count += 1
        else:
            lst.append(i)
        print(json.dumps(result, indent=2))

    print(f"Pass count: {pass_count} / {len(results)}")
    print(f"Failed indices: {lst}")
    print(f"Failed count: {len(lst)}")