import json
import random

with open("datasets/usaco/usaco307.jsonl", "r") as f:
    data = []
    for line in f:
        data_case = json.loads(line)
        data.append(line)
        
print(len(data))
random.seed(42)
sampled_data = random.sample(data, 100)

with open("datasets/usaco/usaco100.jsonl", "w") as f:
    for line in sampled_data:
        f.write(line)

