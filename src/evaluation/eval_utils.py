# pass@1_utils.py

import io
import ast
import json
import sys
import faulthandler
import platform
import time
import numpy as np

# used for debugging to time steps
from datetime import datetime

# to run the solution files we're using a timing based approach
import signal

# used for testing the code that reads from input
from unittest.mock import patch, mock_open
from io import StringIO

# from pyext import RuntimeModule
from types import ModuleType

# get traceback to find error line code
import traceback

import_string = """
from string import *
from re import *
from datetime import *
from collections import *
from heapq import *
from bisect import *
from copy import *
from math import *
from random import *
from statistics import *
from itertools import *
from functools import *
from operator import *
from io import *
from sys import *
from json import *
from builtins import *
from typing import *
import string
import re
import datetime
import collections
import heapq
import bisect
import copy
import math
import random
import statistics
import itertools
import functools
import operator
import io
import sys
import json
import numpy as np
sys.setrecursionlimit(50005)
""".lstrip()

def truncatefn(s, max_len=300):
    s = s if isinstance(s, str) else str(s)
    if max_len < 0 or len(s) <= max_len:
        return s
    return s[: max_len // 2] + " ...(truncated)... " + s[-max_len // 2 :]

# 通过signal库，设置定时器来判断和阻止程序超时（与多线程冲突）
class CompileError(Exception):
    pass
class TimeoutException(Exception):
    pass
def timeout_handler(signum, frame):
    raise TimeoutException

def clean_if_name(code: str) -> str:
    astree = ast.parse(code)
    last_block = astree.body[-1]
    if isinstance(last_block, ast.If):
        condition = last_block.test
        if ast.unparse(condition).strip() == "__name__ == '__main__'":
            code = (
                ast.unparse(astree.body[:-1]) + "\n" + ast.unparse(last_block.body)  # type: ignore
            )
    return code


def make_function(code: str) -> str:
    import_stmts = []
    all_other_stmts = []
    astree = ast.parse(code)
    for stmt in astree.body:
        if isinstance(stmt, (ast.Import, ast.ImportFrom)):
            import_stmts.append(stmt)
        else:
            all_other_stmts.append(stmt)

    function_ast = ast.FunctionDef(
        name="wrapped_function",
        args=ast.arguments(
            posonlyargs=[], args=[], kwonlyargs=[], kw_defaults=[], defaults=[]
        ),
        body=all_other_stmts,
        decorator_list=[],
        lineno=-1,
    )
    main_code = ast.unparse(import_stmts) + "\n" + ast.unparse(function_ast)
    return main_code


def compile_code(code, compiled_sol = None):
    """compile code without try-except, return compiled_sol"""
    if not compiled_sol:
        compiled_sol = ModuleType("tmp_sol", "")
    stdout = StringIO()
    stderr = StringIO()
    with patch("sys.stdout", stdout), patch("sys.stderr", stderr):
        exec(code, compiled_sol.__dict__)
    return compiled_sol

def run_code(code, compiled_sol, with_stdin = ""):
    stdout = StringIO()
    stderr = StringIO()
    mock_stdin = io.TextIOWrapper(
        io.BytesIO(with_stdin.encode('utf-8')), 
        encoding='utf-8'
    )
    try:
        with patch("sys.stdin", mock_stdin), patch("sys.stdout", stdout), patch("sys.stderr", stderr):
            exec(code, compiled_sol.__dict__)
    finally:
        pass
        # return {"stdout": stdout.getvalue(), "stderr": stderr.getvalue()}

def call_method(method, with_stdin = "", with_list_params = [], with_dict_params = {}):
    """call method in isolation, return [return_value, stdout, stderr]"""
    if not isinstance(with_list_params, list):
        with_list_params = json.loads(with_list_params)
    if not isinstance(with_dict_params, dict):
        with_dict_params = json.loads(with_dict_params)
    stdout = StringIO()
    stderr = StringIO()
    
    _return = ""
    with patch("sys.stdin", StringIO(with_stdin)), patch("sys.stdout", stdout), patch("sys.stderr", stderr):
        _return = method(*with_list_params, **with_dict_params)
    return {"return_value": _return, "stdout": stdout.getvalue(), "stderr": stderr.getvalue()}


def guess_fn_name(code):
    astree = ast.parse(code)
    func_list = []
    for stmt in astree.body:
        if isinstance(stmt,ast.ClassDef):
            for stmt in stmt.body:
                if isinstance(stmt,ast.FunctionDef):
                    func_list.append(stmt.name)
        if isinstance(stmt,ast.FunctionDef):
            func_list.append(stmt.name)
    return func_list[-1] if func_list else None



def compare_complex(a, b, rel_tol=1e-6, truncate_len=100):
    """递归比较复杂结构，支持浮点容差"""
    if a == b:
        return True
    # 处理基本数值类型
    if isinstance(a, float) and isinstance(b, float):
        if abs(a - b) <= rel_tol * max(abs(a), abs(b), 1):
            return True
    
    # 类型一致性检查
    assert type(a) == type(b), f"Type mismatch: {type(a)} vs {type(b)}"
    # 处理序列类型（list, tuple等）
    if isinstance(a, (list, tuple)):
        assert len(a) == len(b), f"Length mismatch: {len(a)} vs {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            try:
                compare_complex(x, y, rel_tol, truncate_len)
            except Exception as e:
                assert False, f"Element mismatch on index {i} in list:\n{repr(e)}"
        return True
    # 处理字典类型
    if isinstance(a, dict):
        assert a.keys() == b.keys(), f"Key mismatch in dict: \nRead: {truncatefn(a.keys(),truncate_len)}\nExpected: {truncatefn(b.keys(),truncate_len)}"
        for k in a:
            try:
                compare_complex(a[k], b[k], rel_tol, truncate_len)
            except Exception as e:
                assert False, f"Value mismatch on key \"{truncatefn(k,truncate_len)}\" in dict:\n{repr(e)}"
        return True
    # 其他类型直接比较
    assert a == b, f"Value mismatch: {type(a)} vs {type(b)}:\nRead: {truncatefn(a,truncate_len)}\nExpected: {truncatefn(b,truncate_len)}"
    return True


def compare_stdout(a, b, rel_tol=1e-6, truncate_len=100):
    """按行拆，再按列拆，支持浮点容差"""
    def process_output(s):
        # 统一换行符并分割
        lines = s.replace('\r\n', '\n').strip().split('\n')
        processed = []
        for line in lines:
            # 去除行首尾空白
            stripped = line.strip()
            # 分割列并过滤空项
            cols = [col for col in stripped.split() if col]
            processed.append(cols)
        return processed
    processed_a = process_output(a)
    processed_b = process_output(b)
    # 行数检查
    if len(processed_a) != len(processed_b):
        raise ValueError(f"The number of lines does not match:\nRead: {len(processed_a)} lines\nExpected: {len(processed_b)} lines")
    # 逐行比较
    for i, (cols_a, cols_b) in enumerate(zip(processed_a, processed_b), 1):
        # 列数检查
        if len(cols_a) != len(cols_b):
            raise ValueError(f"The number of elements on line {i} does not match:\nRead: {len(cols_a)} columns\nExpected: {len(cols_b)} columns")
        # 逐列比较
        for j, (a_col, b_col) in enumerate(zip(cols_a, cols_b), 1):
            if a_col == b_col:
                continue
            if "." in a_col or "." in b_col:
                try:
                    a_col = float(a_col)
                    b_col = float(b_col)
                    if abs(a_col - b_col) < rel_tol * max(abs(a_col), abs(b_col), 1):
                        continue
                except:
                    pass
            raise ValueError(f"Mismatch on line {i}, element {j}:\nRead: {truncatefn(a_col,truncate_len)}\nExpected: {truncatefn(b_col,truncate_len)}")
    return True


def run_single_test_case(code, method, compiled_sol, test_case = {}, test_type = "stdio", timeout = 6, truncate_len = 100):
    
    result = {
        "status": "running",
        "time": 0.0,
        "error_log": "",
        "input": truncatefn(test_case["input"], truncate_len),
        "output": truncatefn(test_case["output"], truncate_len),
    }
    # 根据不同的测试类型调用对应的方法，得到结果
    try:
        signal.alarm(timeout)
        faulthandler.enable()
        start = time.time()
        if test_type == "stdio":
            output_dict = call_method(method, with_stdin=test_case["input"])
        elif test_type == "list_params" or test_type == "dict_params":
            input = test_case["input"]
            if isinstance(input, str):
                try: input = [json.loads(line) for line in input.splitlines()]
                except:
                    try: input = [ast.literal_eval(line) for line in input.splitlines()]
                    except: pass
            if test_type == "list_params":
                output_dict = call_method(method, with_list_params=input)
            else:
                output_dict = call_method(method, with_dict_params=input)
        elif test_type == "assert":
            output_dict = run_code(test_case["input"], compiled_sol)
    except SystemExit:
        pass
    except Exception as e:
        signal.alarm(0)
        if "timeout" in repr(e).lower():
            result["status"] = "Time Limit Exceeded"
            result["error_log"] = f"{type(e).__name__}: execution exceeded {timeout}s"
        elif "memory" in repr(e).lower():
            result["status"] = "Memory Limit Exceeded"
            result["error_log"] = f"{type(e).__name__}: {e}"
        else:
            extracted = traceback.extract_tb(e.__traceback__)
            code_frame = next(
                (frame for frame in reversed(extracted) if frame.filename == "<string>"),
                extracted[-1] if extracted else None,
            )
            error_lineno = code_frame.lineno if code_frame else None
            code_lines = code.splitlines() if test_type != "assert" else test_case["input"].splitlines()
            error_line_code = (
                code_lines[error_lineno - 1]
                if error_lineno is not None and 0 < error_lineno <= len(code_lines)
                else "not found"
            )
            result["status"] = "Runtime Error"
            result["exception_type"] = type(e).__name__
            result["error_line_number"] = error_lineno
            result["error_log"] = (
                f"{type(e).__name__}: {e}\n"
                f"Error line: {error_lineno}; source: {error_line_code}\n"
                f"Traceback:\n{traceback.format_exc()}"
            )
        return result
    finally:
        signal.alarm(0)
        faulthandler.disable()
        result["time"] = time.time() - start
        # result["stdout"] = truncatefn(output_dict["stdout"])
        # result["stderr"] = truncatefn(output_dict["stderr"])
    
    # 比较结果是否正确
    result["status"] = "Accepted"
    try:
        if test_type == "stdio":
            result["predict"] = truncatefn(output_dict["stdout"],truncate_len)
            compare_stdout(output_dict["stdout"], test_case["output"])
        elif test_type in ["list_params", "dict_params"]:
            output = test_case["output"]
            if isinstance(output, str):
                try:
                    output = json.loads(output)
                except:
                    try:
                        output = ast.literal_eval(output)
                    except:
                        pass
            result["predict"] = truncatefn(output_dict["return_value"],truncate_len)
            compare_complex(output_dict["return_value"], output)
    except Exception as e:
        result["status"] = "Wrong Answer"
        result["error_log"] = str(e)
    return result


def run_test_cases(code, test_cases, test_type = "", fn_name = None, timeout = 6, early_stop = 0, truncate_len = 100):
    """
    if test(generated_code) is not None it'll try to run the code.
    early_stop: stop when the number of wrong answer cases reach early_stop
    truncate_len: truncate the length of output, -1 for no truncate
    """
    if not code:
        assert False, "code is None"
    test_type = test_type.replace("stdin", "stdio").replace("functional", "list_params")
    if not test_cases or test_type not in ["stdio", "list_params", "dict_params", "assert"]:
        assert False, "test_cases is None, test_type must be in [stdio(stdin), list_params(functional), dict_params, assert(assertion_code)]"

    reliability_guard()
    signal.signal(signal.SIGALRM, timeout_handler)

    result_dict = {
        "status": "judging",
        "score": 0,
        "time": 0.0,
        "time_total": 0.0,
        "log": [],
        "test_type": test_type,
        "fn_name": fn_name,
        "code": code,
        "case_amount": len(test_cases),
        "result_list": [],
    }
    
    try:
        # add import string
        code = import_string + code
        # parse code
        astree = ast.parse(code)
        code = ast.unparse(astree)

        # if fn_name is None, wrap code to function
        if not fn_name:
            try:
                code = clean_if_name(code)
                code = make_function(code)
                fn_name = "wrapped_function"
            except Exception as e:
                raise CompileError("Make function error: " + str(e))
        result_dict["fn_name"] = fn_name

        # 编译运行代码，得到解释器对象，找到对应函数方法
        try:
            tree = ast.parse(code)
            futures, imports, others = [], [], []
            for node in tree.body:
                if isinstance(node, ast.ImportFrom) and node.module == "__future__":
                    futures.append(node)
                elif isinstance(node, (ast.Import, ast.ImportFrom)):
                    imports.append(node)
                else:
                    others.append(node)
            # 按要求重新排序：__future__ 最前 -> 其他 import -> 剩余代码
            tree.body = futures + imports + others
            code = ast.unparse(tree)

            signal.alarm(timeout)
            compiled_sol = compile_code(code)
            assert compiled_sol
            if "class Solution" in code:
                # leetcode wraps solutions in `Solution`
                compiled_sol = compiled_sol.Solution()
            # 在编译结果中找到对应的方法，如果函数名对不上，就假设最后一个函数是对应的方法
            if not hasattr(compiled_sol, fn_name):
                raise CompileError(f"Function {fn_name} not found in compiled code")
                # 给一次猜测函数名的机会
                # fn_name = guess_fn_name(code)
                # if not fn_name or not hasattr(compiled_sol, fn_name):
                #     raise WrongAnswer(f"Function {fn_name} not found in compiled code")
            method = getattr(compiled_sol, fn_name)
        except Exception as e:
            raise CompileError(f"Error during compilation: {repr(e)}") from e
        finally:
            signal.alarm(0)
        
        # 逐个运行每个测试用例
        result_dict["result_list"] = []
        wrong_count = 0
        for idx, test_case in enumerate(test_cases, 1):
            if result_dict["status"].startswith("judging"):
                result_dict["status"] = f"judging on test case {idx}"
            result = run_single_test_case(code, method, compiled_sol, test_case, test_type, timeout, truncate_len)
            result_dict["result_list"].append(result)
            result_dict["log"].append(f"Case {idx}: {result['status']}")
            if result["status"] != "Accepted" and result_dict["status"].startswith("judging"):
                result_dict["status"] = f"{result['status']} on test case {idx}"
            result_dict["time"] = max(result_dict["time"], result["time"])
            result_dict["time_total"] += result["time"]
            if early_stop and result["status"] != "Accepted": # early stop
                wrong_count += 1
                if wrong_count >= early_stop or result["status"] == "Time Limit Exceeded":
                    break
        # 如果中途没被修改，最终状态就是通过所有测试数据
        if result_dict["status"].startswith("judging"):
            result_dict["status"] = "Accepted"
        
        result_dict["pass_count"] = sum(1 for result in result_dict["result_list"] if result["status"] == "Accepted")
        result_dict["total_count"] = len(result_dict["result_list"])
        result_dict["score"] = result_dict["pass_count"] / result_dict["total_count"]
        result_dict["time"] = max(_["time"] for _ in result_dict["result_list"])

    except Exception as e:
        result_dict["log"].append(str(e))
        if isinstance(e, SyntaxError) or isinstance(e, CompileError):
            if "response length limit exceeded" in code:
                result_dict["status"] = "Response(code) length limit exceeded, please shorten the code and reduce code comments"
            else:
                result_dict["status"] = repr(e)
        else:
            # traceback.print_exc()
            result_dict["status"] = "JudgeError: " + repr(e)
    finally:
        return result_dict
        
        




    



def reliability_guard(maximum_memory_bytes=None):
    """
    This disables various destructive functions and prevents the generated code
    from interfering with the test (e.g. fork bomb, killing other processes,
    removing filesystem files, etc.)
    WARNING
    This function is NOT a security sandbox. Untrusted code, including, model-
    generated code, should not be blindly executed outside of one. See the
    Codex paper for more information about OpenAI's code sandbox, and proceed
    with caution.
    """

    if maximum_memory_bytes is not None:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (maximum_memory_bytes, maximum_memory_bytes))
        resource.setrlimit(resource.RLIMIT_DATA, (maximum_memory_bytes, maximum_memory_bytes))
        if not platform.uname().system == "Darwin":
            resource.setrlimit(resource.RLIMIT_STACK, (maximum_memory_bytes, maximum_memory_bytes))

    faulthandler.disable()

    import builtins

    # builtins.exit = None
    builtins.quit = None

    import os

    os.environ["OMP_NUM_THREADS"] = "1"

    os.kill = None
    os.system = None
    os.putenv = None
    os.remove = None
    os.removedirs = None
    os.rmdir = None
    os.fchdir = None
    os.setuid = None
    os.fork = None
    os.forkpty = None
    os.killpg = None
    os.rename = None
    os.renames = None
    os.truncate = None
    os.replace = None
    # os.unlink = None
    os.fchmod = None
    os.fchown = None
    os.chmod = None
    os.chown = None
    os.chroot = None
    os.fchdir = None
    os.lchflags = None
    os.lchmod = None
    os.lchown = None
    # os.getcwd = None
    os.chdir = None

    import shutil

    shutil.rmtree = None
    shutil.move = None
    shutil.chown = None

    import subprocess

    subprocess.Popen = None  # type: ignore

    __builtins__["help"] = None

    import sys

    sys.modules["ipdb"] = None
    sys.modules["joblib"] = None
    sys.modules["resource"] = None
    sys.modules["psutil"] = None
    sys.modules["tkinter"] = None
