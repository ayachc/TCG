import json
import random

with open("datasets/apps/test.jsonl", "r") as f:
    data = []
    for line in f:
        data_case = json.loads(line)
        if data_case['url'] != "https://codeforces.com/problemset/problem/600/C":
            continue
        data.append(line)
        continue
        solutions = data_case.get("solutions", "")
        try:
            solutions = json.loads(solutions)
        except:
            continue
        if len(solutions) != 0:
            data.append(line)
        
# print(len(data))
# random.seed(42)
# sampled_data = random.sample(data, 100)

with open("datasets/apps/apps1.jsonl", "w") as f:
    for line in data:
        f.write(line)

