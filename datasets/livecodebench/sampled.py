import json
import random
from datetime import datetime

# # 定义时间阈值：2025年1月1日
# threshold_date = datetime(2025, 1, 1)
# selected_data = []

# with open("datasets/livecodebench/test.jsonl", "r", encoding="utf-8") as f:
#     selected_data = []
#     for line in f:
#         data_case = json.loads(line)
#         date_str = data_case.get("contest_date") 
        
#         if date_str:
#             try:
#                 # 1. 字符串转 datetime 类型
#                 date_obj = datetime.fromisoformat(date_str)
                
#                 # 2. 如果时间在 25年1月之前（严格小于 2025-01-01 00:00:00），则跳过
#                 if date_obj < threshold_date:
#                     continue
                    
#             except ValueError as e:
#                 print(f"解析时间出错: {date_str}, 错误信息: {e}")
#                 # 如果遇到格式不对的脏数据，可以选择跳过
#                 continue
        
#         print(date_str)
#         # 将符合条件的行添加到列表
#         selected_data.append(line)

# print(f"过滤完成，共保留了 {len(selected_data)} 条 2025年1月 及之后的数据。")

# with open("datasets/livecodebench/livecodebenchv6.jsonl", "w") as f:
#     for line in selected_data:
#         f.write(line)

# exit()


with open("datasets/livecodebench/livecodebenchv6.jsonl", "r") as f:
    data = []
    for line in f:
        data_case = json.loads(line)
        # print(json.loads(data_case["public_test_cases"]))
        # date = data_case["public_test_cases"]
        # if data_case["platform"]!= "leetcode":
        #     continue

        data.append(line)
        
print(len(data))
random.seed(42)
sampled_data = random.sample(data, 50)

with open("datasets/livecodebench/livecodebenchv6_50.jsonl", "w") as f:
    for line in sampled_data:
        f.write(line)

