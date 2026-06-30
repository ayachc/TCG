import os
from time import sleep
from openai import OpenAI, APITimeoutError
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Union, Any
from tqdm import tqdm
import random

total_tokens = 0
cntcnt = 0

def llm_api(prompt: Union[str, List[Dict[str, str]]], parameters: Dict[str, Any], retry_count: int = 5) -> str:
    """
    调用LLM API获取单个响应
    
    Args:
        prompt: 提示词，可以是字符串或消息列表
        parameters: API参数字典，如model, temperature等
        retry_count: 重试次数

    Returns:
        str: LLM生成的内容
    """
    if not os.environ.get('BASE_URL') or not os.environ.get('API_KEY'):
        raise ValueError("BASE_URL or API_KEY environment variables must be set")
    base_url = os.environ.get('BASE_URL')
    api_key = os.environ.get('API_KEY')
    client = OpenAI(
        base_url=base_url,
        api_key=api_key,
    )
    
    if not isinstance(prompt, list):
        prompt = [{'role': 'user', 'content': prompt}]
    
    try:
        completion = client.chat.completions.create(
            messages=prompt,
            timeout=300,
            **parameters,
        )
        # print(completion)
        global total_tokens
        total_tokens += completion.usage.completion_tokens
        print(total_tokens, completion.usage.completion_tokens)

        if completion.choices[0].finish_reason == "length":
            global cntcnt
            cntcnt+=1
            print(cntcnt)
        #     print("Length limit exceeded, retrying...")
        #     prompt[-1]['content'] += "(your last response was too long, just generate the main part of the answer, avoid unnecessary thinking, explanations, and code comments.)\n"
        #     completion = client.chat.completions.create(
        #         messages=prompt,
        #         timeout=60,
        #         **parameters,
        #     )
        content = completion.choices[0].message.content
        if completion.choices[0].finish_reason == "length":
            content += f"\n(response length limit exceeded)"
    except APITimeoutError:
        print("API timeout, retrying...")
        print("Prompt: ", prompt)
        sleep(1)
        if retry_count > 0:
            return llm_api(prompt, parameters, retry_count - 1)
        else:
            print("Max retries reached. Returning empty content.")
            return ""
        return llm_api(prompt, parameters, retry_count - 1)
    except Exception as e:
        print(f"Some error occurred when calling the llm_api!")
        print("Exception: ", repr(e))
        content = ""
        if retry_count > 0:
            return llm_api(prompt, parameters, retry_count - 1)
        else:
            print("Max retries reached. Returning empty content.")
            return ""
        # raise e
    # print("Content: ", content)
    with open("debug.log", "a") as f:
        f.write("Content: " + content + "\n")
    return content


def llm_api_multi_thread(
    prompt_list: List[Union[str, List[Dict[str, str]]]], 
    parameters: Dict[str, Any], 
    thread_num: int = 32
) -> List[str]:
    """
    使用线程池并行调用LLM API处理多个提示词
    
    Args:
        prompt_list: 提示词列表，每个元素可以是字符串或消息列表
        parameters: API参数字典，如model, temperature等
        thread_num: 线程池大小，默认为32
        
    Returns:
        List[str]: LLM生成的内容列表，顺序与输入prompt_list一致
    """
    results = [None] * len(prompt_list)
    
    def process_single_prompt(index: int, prompt: Union[str, List[Dict[str, str]]]) -> tuple:
        content = ""
        for i in range(2):  
            try:
                sleep(random.random() * 0.5)
                content = llm_api(prompt, parameters)
                return (index, content)
            except Exception as e:
                pass
            if content != "":
                break
        return (index, content)
    
    # 使用线程池并行处理
    with ThreadPoolExecutor(max_workers=thread_num) as executor:
        # 提交所有任务
        future_to_index = {
            executor.submit(process_single_prompt, i, prompt): i 
            for i, prompt in enumerate(prompt_list)
        }
        
        # 使用tqdm显示进度
        for future in tqdm(as_completed(future_to_index), total=len(prompt_list), desc=f"Processing {len(prompt_list)} prompts"):
            index, content = future.result()
            results[index] = content
    
    return results



if __name__ == "__main__":
    
    # # openrouter
    # os.environ['BASE_URL'] = ''
    # os.environ['API_KEY'] = ''
    # model_name = "google/gemini-2.0-flash-001"
    model_name = "claude-opus-4-8"
    problem = """
You are given a sequence A = (A_1, A_2, \\dots, A_N) of N non-negative integers, and a positive integer M.\nFind the following value:\n\\[\r\n\\sum_{1 \\leq l \\leq r \\leq N} \\left( \\left(\\sum_{l \\leq i \\leq r} A_i\\right) \\mathbin{\\mathrm{mod}} M \\right).\r\n\\]\nHere, X \\mathbin{\\mathrm{mod}} M denotes the remainder when the non-negative integer X is divided by M.\n\nInput\n\nThe input is given from Standard Input in the following format:\nN M\r\nA_1 A_2 \\dots A_N\n\nOutput\n\nPrint the answer.\n\nConstraints\n\n\n- 1 \\leq N \\leq 2 \\times 10^5\n- 1 \\leq M \\leq 2 \\times 10^5\n- 0 \\leq A_i \\leq 10^9\n\nSample Input 1\n\n3 4\r\n2 5 0\n\nSample Output 1\n\n10\r\n\n\n- A_1 \\mathbin{\\mathrm{mod}} M = 2\n- (A_1+A_2) \\mathbin{\\mathrm{mod}} M = 3\n- (A_1+A_2+A_3) \\mathbin{\\mathrm{mod}} M = 3\n- A_2 \\mathbin{\\mathrm{mod}} M = 1\n- (A_2+A_3) \\mathbin{\\mathrm{mod}} M = 1\n- A_3 \\mathbin{\\mathrm{mod}} M = 0\n\nThe answer is the sum of these values, 10. Note that the outer sum is not taken modulo M.\n\nSample Input 2\n\n10 100\r\n320 578 244 604 145 839 156 857 556 400\n\nSample Output 2\n\n2736
"""
    s = f"You are an expert Python programmer. You will be given a question (problem specification) and will generate a correct Python program that matches the specification and passes all tests.\n\n### Question:\n{problem}### Format: Read the inputs from stdin solve the problem and write the answer to stdout (do not directly test on the sample inputs). Enclose your code within delimiters as follows. Ensure that when the python program runs, it reads the inputs, runs the algorithm and writes output to STDOUT.\n```python\n# YOUR CODE HERE\n```\n\n### Answer: (use the provided format with backticks)\n\n"

    s = "You are an expert Python programmer. You will be given a question (problem specification) and will generate a correct Python program that matches the specification and passes all tests.### Question:\nThere is an H \\times W grid. Let (h,w) denote the cell at the h-th row from the top and the w-th column from the left. A non-negative integer A_{h,w} is written in cell (h,w).\nTakahashi starts at cell (sh,sw) and will perform Q changes to the grid. The i-th change is given by a character d_i (d_i is one of L, R, U, D) and a non-negative integer a_i, meaning Takahashi will do the following:\n\n- Move one cell in the direction d_i. That is, if d_i is L, move left; if R, move right; if U, move up; if D, move down by one cell. Then, let the destination cell be (h,w), and set A_{h,w} to a_i.\n\nIt is guaranteed that in each change, he can move one cell in direction d_i.\nAfter each change, print the answer to the following problem:\n\nA sequence of cells P = ((h_1,w_1), \\ldots, (h_{M},w_{M})) is said to be a path if and only if it satisfies all of the following conditions:\n\n- (h_1,w_1) = (1,1), (h_{M},w_{M}) = (H,W), and M = H + W - 1.\n- For every i with 1 \\leq i \\leq M-1, either (h_{i+1}, w_{i+1}) = (h_i + 1, w_i) or (h_{i+1}, w_{i+1}) = (h_i, w_i + 1).\n\nThere are \\binom{H+W-2}{H-1} paths. For a path P = ((h_1,w_1), \\ldots, (h_{M},w_{M})), define f(P) = \\prod_{1\\leq i\\leq M}A_{h_i,w_i}. Print the sum, modulo 998244353, of f(P) over all paths P.\n\nInput\n\nThe input is given from Standard Input in the following format:\nH W\nA_{1,1} \\cdots A_{1,W}\n\\vdots\nA_{H,1} \\cdots A_{H,W}\nQ sh sw\nd_1 a_1\n\\vdots\nd_Q a_Q\n\nOutput\n\nPrint Q lines.\nThe i-th line should contain the sum, modulo 998244353, of f(P) over all paths P after performing the i-th change to the grid.\n\nConstraints\n\n\n- 2 \\leq H, W \\leq 200000\n- HW \\leq 200000\n- 0 \\leq A_{h,w} < 998244353\n- 1 \\leq Q \\leq 200000\n- 1 \\leq sh \\leq H, 1 \\leq sw \\leq W\n- 0 \\leq a_i < 998244353\n- H, W, A_{h,w}, Q, sh, sw, and a_i are integers.\n- Each d_i is L, R, U, or D.\n- In each change, Takahashi can move one cell in the direction d_i.\n\nSample Input 1\n\n2 3\n1 2 3\n4 5 6\n3 2 2\nU 7\nR 8\nL 9\n\nSample Output 1\n\n456\n666\n822\n\n\n- Initially, Takahashi is at (2,2).\n- Move up, then set A_{1,2} to 7. The value of f(P) for each path is:\n- P=((1,1),(1,2),(1,3),(2,3)): f(P)=1 \\times 7 \\times 3 \\times 6=126.\n- P=((1,1),(1,2),(2,2),(2,3)): f(P)=1 \\times 7 \\times 5 \\times 6=210.\n- P=((1,1),(2,1),(2,2),(2,3)): f(P)=1 \\times 4 \\times 5 \\times 6=120.\n\n\n- Move right, then set A_{1,3} to 8. The value of f(P) for each path is:\n- P=((1,1),(1,2),(1,3),(2,3)): f(P)=1 \\times 7 \\times 8 \\times 6=336.\n- P=((1,1),(1,2),(2,2),(2,3)): f(P)=1 \\times 7 \\times 5 \\times 6=210.\n- P=((1,1),(2,1),(2,2),(2,3)): f(P)=1 \\times 4 \\times 5 \\times 6=120.\n\n\n- Move left, then set A_{1,2} to 9. The value of f(P) for each path is:\n- P=((1,1),(1,2),(1,3),(2,3)): f(P)=1 \\times 9 \\times 8 \\times 6=432.\n- P=((1,1),(1,2),(2,2),(2,3)): f(P)=1 \\times 9 \\times 5 \\times 6=270.\n- P=((1,1),(2,1),(2,2),(2,3)): f(P)=1 \\times 4 \\times 5 \\times 6=120.\n\nSample Input 2\n\n5 4\n147015809 294958521 852121867 499798308\n790350368 404692331 645419803 290531806\n275766153 896286651 239187926 945049742\n340760022 236352314 926236110 223464913\n287023679 590772036 340282357 521075891\n6 3 1\nU 344644511\nR 45812235\nD 260083498\nR 781118585\nL 156297846\nL 411901560\n\nSample Output 2\n\n299123226\n548055393\n810247224\n876210800\n773990840\n506814544\n\n### Format:\nRead the inputs from stdin solve the problem and write the answer to stdout (do not directly test on the sample inputs). Enclose your code within delimiters as follows.\n```python\n\n```\n\n### Answer:\n\n"
    print(llm_api(s, {"model": model_name, "temperature": 0.6, "max_tokens": 128}))