import json
import random

with open("datasets/mbpp/mbpp.jsonl", "r") as f:
    data = []
    for line in f:
        data_case = json.loads(line)
        data.append(line)
        
print(len(data))
random.seed(42)
sampled_data = random.sample(data, 100)

with open("datasets/mbpp/mbpp100.jsonl", "w") as f:
    for line in sampled_data:
        f.write(line)

