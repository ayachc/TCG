

class PromptConstants:
    FORMATTING_MESSAGE_WITH_STARTER_CODE = "You will use the following starter code to write the solution to the problem and enclose your code within delimiters."
    FORMATTING_WITHOUT_STARTER_CODE = "Read the inputs from stdin solve the problem and write the answer to stdout (do not directly test on the sample inputs). Enclose your code within delimiters as follows."


reference_properties = [
    "Input/Output Relation: The output must strictly adhere to the format specified in the problem description. The scale of the output should be proportional to the scale of the input.",
    "Bounds Compliance: All numerical values ​​in the output must be within the logical or problem-specified bounds. For example, they must be non-negative or within a certain modulo range.",
    "Differential Testing: Write a simple but guaranteed-correct brute-force algorithm (Oracle) to obtain a highly reliable expected output by executing this algorithm on the input, and then check if it matches the result of the main algorithm.",
    "Invariants: Certain key quantities or relationships remain constant during the execution of the algorithm or after a series of operations.",
    "Monotonicity: A certain part of the result exhibits a monotonically increasing or decreasing trend.",
    "Construction Validity: The solution to the problem may be very clever and difficult to conceive, but verifying whether a given solution satisfies all the problem conditions is usually much simpler. Therefore, a simple piece of code can be written to verify whether the output conforms to the problem requirements.",
    "Metamorphic Relations: Even if the exact answer of f(input) is unknown, we know that if a transformation T_in is applied to the input, the output f(input) should also undergo a predictable corresponding transformation.",
    "Reversibility: An operation or transformation f(x) has an inverse operation g(x) such that g(f(x)) equals the original input x.",
    "Idempotence: Performing a certain operation once or many times yields exactly the same result.",
    "Boundary and Degenerate Cases: Check whether the algorithm produces logically consistent solutions when handling extreme, minimal, or specially structured inputs.",
]



def get_code_generation_prompt(question_content, starter_code = None):
    prompt = f"You are an expert Python programmer. You will be given a question (problem specification) and will generate a correct Python program that matches the specification and passes all tests."
    # prompt += "Your answer should only contain the code, no explanation or any other text.\n\n"
    prompt += f"### Question:\n{question_content}\n\n"
    if starter_code:
        prompt += (
            f"### Format:\n{PromptConstants.FORMATTING_MESSAGE_WITH_STARTER_CODE}\n"
        )
        prompt += f"```python\n{starter_code}\n```\n\n"
    else:
        prompt += f"### Format:\n{PromptConstants.FORMATTING_WITHOUT_STARTER_CODE}\n"
        prompt += "```python\n\n```\n\n"
    prompt += f"### Answer:\n\n"
    return prompt




def get_code_refinement_analysis_prompt(
    question: str,
    starter_code: str,
    code: str,
    error_feedback: str
) -> str:
    prompt = "You are an expert Python programmer. "
    prompt += "You have been given a question (problem specification) and a generated code. "
    prompt += "But the code had some errors and is not passing the tests. "
    prompt += "You will analyze the problem specification and the code to help user generate a corrected code and pass the tests. "
    prompt += "All your response will be sent to user to generate a corrected code."
    
    prompt += f"### Problem Description:\n{question}\n\n"
    prompt += f"### User Code:\n```python\n{code}\n```\n\n"
    prompt += f"### Evaluation Feedback:\n{error_feedback}\n\n"
    prompt += """
### Format:
your answer should have three parts:
1. Specification Purpose: reread the problem specification to ensure that the user has not misunderstood the meaning of the question.
2. What is wrong with the code: point out why user's code not pass this problem.
3. The clear steps to generate a correct code.
"""
    prompt += f"### Answer:\n\n"
    return prompt


def get_code_refinement_prompt(
    question: str,
    starter_code: str,
    code: str,
    error_feedback: str,
    refine_tips: str = "",
) -> str:
    prompt = "You are an expert Python programmer. "
    prompt += "You have been given a question (problem specification) and a generated code. "
    prompt += "But the code had some errors and is not passing the tests. "
    prompt += "You will first analyze the problem specification and the code, then give a concise (at most 2-3 sentences) textual explanation of what is wrong with the code. "
    prompt += "After you have pointed out what is wrong with the code, you will then generate a correct Python program that matches the specification and passes all tests. "
    prompt += "You must put the entired fixed program within code delimiters only for once.\n\n"
    
    prompt += f"### Problem Description:\n{question}\n\n"
    prompt += f"### User Code:\n```python\n{code}\n```\n\n"
    prompt += f"### Evaluation Feedback:\n{error_feedback}\n\n"
    if refine_tips:
        prompt += f"### Refine Tips:\n{refine_tips}\n\n"
    prompt += f"### Answer:\n\n"
    return prompt





def get_simple_test_case_prompt(question_content: str, starter_code: str = None, test_num: int = 10, generate_method: str = "normal") -> str:
    """
    Generate prompt for creating simple test cases.
    Distinguishes between list_params (function call) and stdio based on starter_code.
    """
    prompt = "You are an expert Python programmer/tester. "
    prompt += "There is a question (problem specification) and user has written a solution code. "
    prompt += "But the code may be wrong and need some input and expected output to verify it. "
    prompt += "You will first analyze the problem specification, then give a concise (at most 2-3 sentences) textual explanation of problem perpose and input-output specification. "
    prompt += "Then you will generate exactly {test_num} pairs of inputs and outputs that matches the specification to verify the code. "

    if generate_method == "divide":
        prompt += "Your should generate the input by randomly choosing the following test division strategy:\n1. Basic cases\n2. Corner cases\n3. Edge cases\n4. Boundary cases\n5. Other special cases base on problem specification. "

    # Some problem in platform like codeforces and atcoder are special, there are multiple (T) test cases in one input
    prompt += "Notice that the input specification may specify multiple test cases or queries in one input. If so, you should keep more than one test cases or queries in one input and do not split them. "
    prompt += f"You must put the {test_num} pairs of inputs and outputs as a JSON list of objects only for once.\n\n"
    
    prompt += f"### Problem Description:\n{question_content}\n\n"
    
    if starter_code and starter_code.strip():
        # List Params / Function Call style
        prompt += f"### Starter Code:\n```python\n{starter_code}\n```\n\n"
        prompt += "### Format:\n"
        prompt += "Since starter code is provided, the solution will be a function.\n"
        prompt += "The 'input' should be a string content with several lines of arguments to be passed to the function (each line is one argument).\n"
        prompt += "The 'output' should be a string content of the expected return value.\n"
        prompt += "Format the pairs of inputs and outputs as a JSON list of objects: \n"
        prompt += "```json\n[\n"
        prompt += "    {\n"
        prompt += "        \"input\": \"[1, 2]\\n3\",\n"
        prompt += "        \"output\": \"[1, 2, 3]\"\n"
        prompt += "    },\n"
        prompt += "    {\n"
        prompt += "        \"input\": \"[2, 1]\\n4\",\n"
        prompt += "        \"output\": \"[2, 1, 4]\"\n"
        prompt += "    }\n"
        prompt += "]\n```\n"
    else:
        # Stdio style
        prompt += "### Format:\n"
        prompt += "The solution will read from STDIN and print to STDOUT.\n"
        prompt += "The 'input' is the string content of STDIN.\n"
        prompt += "The 'output' should be the expected string content of STDOUT.\n"
        prompt += "Format the pairs of inputs and outputs as a JSON list of objects: \n"
        prompt += "```json\n[\n"
        prompt += "    {\n"
        prompt += "        \"input\": \"5\\n1 2 3 4 5\",\n"
        prompt += "        \"output\": \"15\"\n"
        prompt += "    }\n"
        prompt += "    {\n"
        prompt += "        \"input\": \"5\\n1 1 1 1 1\",\n"
        prompt += "        \"output\": \"5\"\n"
        prompt += "    }\n"
        prompt += "]\n```\n"

    prompt += f"\n### Answer:\n\n"
    
    return prompt




def get_test_input_generator_prompt(question_content: str, starter_code: str = None, scale_type: str = "large") -> str:
    """
    Generate prompt for generating test inputs for verifying a solution.
    Distinguishes between list_params (function call) and stdio based on starter_code.
    """
    prompt = "You are an expert Python programmer/tester. "
    prompt += "There is a question (problem specification) and user has written a solution code. "
    prompt += "But the code may be wrong and need random test (only input) to verify it. "
    prompt += "You will first analyze the problem specification to clearly understand the problem and the input specification at most 0-3 sentences. "

    prompt += "You will generate a python script that produces random input that matches the specification to verify the code. "
    if scale_type == "small":
        prompt += "Specially, your script only need to generate small scale(example level) test inputs that brute-force algorithm(with high time complexity) can pass, just ignore the max constraints."
    prompt += "Use like random.seed(int(time.time() * 1000)) so that the generated inputs are different each time. You must put the entire script within code delimiters only for once.\n\n"
    
    prompt += f"### Problem Description:\n{question_content}\n\n"
    
    if starter_code and starter_code.strip():
        # List Params / Function Call style
        prompt += f"### Starter Code:\n```python\n{starter_code}\n```\n\n"
        prompt += "### Format:\n"
        prompt += "Since starter code is provided, the solution will be a function. "
        prompt += "If the function have multiple parameters, the 'input' should have multiple lines each containing one argument in json format. "
        prompt += "This means your script should print each argument on a separate line, with each argument being a valid JSON value. For example:\n"
        prompt += "If the function is `def solve(n, arr)` then your script should print `n` on the first line and the array as a JSON array on the second line.\n"
        prompt += """
```python
import random
import time
import json

random.seed(int(time.time() * 1000))

n = random.randint(1, 10)
print(n)
array = [random.randint(1, 100) for _ in range(n)]
print(json.dumps(array))
```
""".lstrip()
    else:
        # Stdio style
        prompt += "### Format:\n"
        prompt += "The solution will read from STDIN and print to STDOUT.\n"
        prompt += "The 'input' is the string content of STDIN. Below is an example(not for this specific problem):\n"
        if "case" not in question_content:
            prompt += """
```python
import random
import time

random.seed(int(time.time() * 1000))

n = random.randint(1, 10)
print(n)
array_a = [random.randint(1, 100) for _ in range(n)]
print(' '.join(map(str, array_a)))
```
""".lstrip()
        else:
            prompt += """
```python
import random
import time

random.seed(int(time.time() * 1000))

t = random.randint(1, 5)
print(t)
for _ in range(t):
    n = random.randint(1, 10)
    print(n)
    array_a = [random.randint(1, 100) for _ in range(n)]
    print(' '.join(map(str, array_a)))
```
""".lstrip()

    prompt += f"\n### Answer:\n\n"
    
    return prompt



def get_property_checker_prompt(question_content: str, starter_code: str = None, property_content: str = None) -> str:
    """
    Generate prompt for generating property-based checker.
    Distinguishes between list_params (function call) and stdio based on starter_code.
    """
    prompt = "You are an expert Python programmer/tester. "
    prompt += "You will be given a question (problem specification) and a property description. "
    prompt += "The user has written a solution code for this problem and has executed the code on a test input to get an output. "
    prompt += "Your task is to write a python function based on the given property to check if the output is wrong. "
    prompt += "You will first analyze the problem specification and the property description, then give a concise (at most 2-5 sentences) textual analysis of how to verify the output's correctness. "
    prompt += "Then you will generate a property checker function (with two parameters: input and user code output) to check if the output is wrong based on the given property. "
    if "case" in question_content.lower():
        # Some problem in platform like codeforces and atcoder are special, there are multiple (T) test cases in one input
        prompt += "Notice that the input specification may specify multiple (T) test cases in one input. If so, you should also check all test cases in check_property function. "
    prompt += "Enclose your code within code delimiters only for once.\n\n"

    prompt += "### Referece Property Description:\n"
    prompt += f"{property_content}\n\n"
    prompt += f"If this property is not suitable for this problem or checker format, feel free to use your own discretion.\n\n"
    
    prompt += f"### Problem Description:\n{question_content}\n\n"
    
    if starter_code and starter_code.strip():
        # List Params / Function Call style
        prompt += "### Format:\n"
        prompt += "In this problem, the user's solution code is a function. "
        prompt += "The user will give the input and his code output as two parameters to your property checker function. "
        prompt += "Your generated code should return True if user code output is meet the property, otherwise return False. For example:\n"
        prompt += """
```python
# problem: merge two sorted arrays

def check_property(input, output) -> bool:
    array_a, array_b = input
    if len(array_a) + len(array_b) != len(output):
        return False
    merged_array = array_a + array_b
    merged_array.sort()
    return merged_array == output
```
""".lstrip()
    else:
        # Stdio style
        prompt += "### Format:\n"
        prompt += "The user's solution code will read from STDIN and print to STDOUT.\n"
        prompt += "The user will give the input and his code output as two parameters to your property checker function.\n"
        prompt += "Your generated code should return True if user code output is meet the property, otherwise return False. For example (not for this problem):\n"
        prompt += """
```python
# problem: merge two sorted arrays

def check_property(test_input, user_code_output) -> bool:
    # use two generator to help read test input and user code output line by line
    input_index = -1
    input_lines = test_input.split("\n")
    def input():
        nonlocal input_index
        input_index += 1
        return input_lines[input_index]
    output_index = -1
    output_lines = user_code_output.split("\n")
    def output():
        nonlocal output_index
        output_index += 1
        return output_lines[output_index]
    
    # check property
    n = int(input())
    array_a = list(map(int, input().split()))
    m = int(input())
    array_b = list(map(int, input().split()))
    ans_array = list(map(int, output().split()))
    if len(ans_array) != n + m:
        return False
    merged_array = array_a + array_b
    merged_array.sort()
    return merged_array == ans_array
```
""".lstrip()

    prompt += "\n### Answer:\n\n"
    
    return prompt

