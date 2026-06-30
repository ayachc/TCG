import json
import random

# skip the case that ground truth code can not pass
lst = [50, 52, 61, 64, 74, 77, 85, 86, 87, 89, 90, 91, 92, 103, 104, 105, 106, 113, 115, 120, 138, 139, 153, 155, 169, 170, 179, 180, 181, 182, 183, 184, 185, 201, 202, 207, 208, 212, 219, 221, 229, 242, 249, 254, 275, 285, 300, 305, 308, 313, 327, 328, 330, 331, 332, 333, 349, 351, 352, 353, 354]
with open("datasets/repoexec/full.jsonl", "r") as f:
    data = []
    cnt = -1
    for line in f:
        cnt+=1
        data_case = json.loads(line)
        if cnt in lst:
            continue
        data.append(line)
        
print(len(data))
random.seed(42)
sampled_data = random.sample(data, 100)

with open("datasets/repoexec/full100.jsonl", "w") as f:
    for line in sampled_data:
        f.write(line)

