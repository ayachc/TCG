import json
import random

sss = 0
with open("datasets/codecontests/codecontests.jsonl", "r") as f:
    data = []
    for line in f:
        data.append(line)
        data_case = json.loads(line)
        if len(data_case["private_tests"]["input"]) == 0:
            print(data_case["private_tests"])
            sss += 1
print(sss)
        
print(len(data))
random.seed(42)
sampled_data = random.sample(data, 100)

with open("datasets/codecontests/codecontests100.jsonl", "w") as f:
    for line in sampled_data:
        f.write(line)





# cnt = 0
# cnt2 = 0
# with open("datasets/codecontests/codecontests.jsonl", "r") as f:
#     data = []
#     for line in f:
#         data_case = json.loads(line)
#         solutions = data_case.get("solutions", "")
#         try:
#             solutions = json.loads(solutions)
#         except:
#             pass
#         language_list = solutions.get("language", "")
#         solution_list = solutions.get("solution", "")
#         try:
#             language_list = json.loads(language_list)
#             solution_list = json.loads(solution_list)
#         except:
#             pass
#         ccnt=0
#         ccnt2=0
#         for i in range(len(language_list)):
#             if language_list[i] == 3:
#                 ccnt += 1

#         incorrect_solutions = data_case.get("incorrect_solutions", "")
#         try:
#             incorrect_solutions = json.loads(incorrect_solutions)
#         except:
#             pass
#         language_list = incorrect_solutions.get("language", "")
#         solution_list = incorrect_solutions.get("solution", "")
#         try:
#             language_list = json.loads(language_list)
#             solution_list = json.loads(solution_list)
#         except:
#             pass
#         for i in range(len(language_list)):
#             if language_list[i] == 3:
#                 ccnt2 += 1
#         if ccnt>2:
#             cnt += 1
#         if ccnt2>2:
#             cnt2 += 1
#         if ccnt>2 and ccnt2>2:
#             data.append(line)

# print(cnt)
# print(cnt2)
        
# print(len(data))
# random.seed(42)
# sampled_data = random.sample(data, 3)

# with open("datasets/codecontests/codecontests3.jsonl", "w") as f:
#     for line in sampled_data:
#         f.write(line)