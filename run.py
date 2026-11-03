import subprocess
import sys
import os
from pathlib import Path


def load_env_file(path=".env"):
    """Load simple KEY=VALUE pairs without requiring python-dotenv."""
    env_path = Path(path)
    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'\"")
        os.environ.setdefault(key, value)


def get_required_env(name):
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


load_env_file()

if os.environ.get("HTTP_PROXY"):
    os.environ.setdefault("http_proxy", os.environ["HTTP_PROXY"])
if os.environ.get("HTTPS_PROXY"):
    os.environ.setdefault("https_proxy", os.environ["HTTPS_PROXY"])

get_required_env("BASE_URL")
get_required_env("API_KEY")
model_name = get_required_env("MODEL_NAME")


# 可以测试的数据集
DATASET_CONFIGS = [
    # ("datasets/humaneval/humaneval.jsonl", "humaneval"),
    # ("datasets/mbpp/mbpp.jsonl", "mbpp"),
    # ("datasets/mbpp/mbpp100.jsonl", "mbpp"),
    # ("datasets/apps/apps1.jsonl", "apps"),
    ("datasets/apps/apps100.jsonl", "apps"),
    # ("datasets/codecontests/codecontests.jsonl", "codecontests"),
    # ("datasets/codecontests/codecontests3.jsonl", "codecontests"),
    ("datasets/codecontests/codecontests100.jsonl", "codecontests"),

    # ("datasets/livecodebench/livecodebenchv6_3.jsonl", "livecodebench"),
    # ("datasets/livecodebench/livecodebenchv5_100.jsonl", "livecodebench"),
    # ("datasets/livecodebench/livecodebenchv6_100.jsonl", "livecodebench"),

    # ("datasets/usaco/usaco307_3.jsonl", "usaco"),
    # ("datasets/usaco/usaco100.jsonl", "usaco"),
    # ("datasets/usaco/usaco307.jsonl", "usaco"),

    # ("datasets/repoexec/full3.jsonl", "repoexec"),
    # ("datasets/repoexec/full100.jsonl", "repoexec"),
]


# 2. 将固定的命令行参数提取为基础列表，避免在循环中重复
BASE_COMMAND = [
    "python", "src/main.py",
    "--model_name", model_name,
    "--temperature", "0",
    "--top_p", "0.95",
    "--max_tokens", "8192",
    "--eval_worker_num", "32",
    # "--continue_existing",
    # "--method", "private_test",
    # "--method", "pass_k_baseline",
    "--method", "final_method_v4",
    # "--method", "public_test_baseline",
    # "--method", "normal_test_baseline",
    "--max_iterations", "5",
    # "--pass_k_samples", "10",

    # "--no_unit_test_verify",
    # "--property_test_num", "0",
    # "--unit_test_num", "5",
]

def main():
    """遍历所有数据集配置并执行评估脚本"""
    print("--- 开始批量评估 ---")
    
    for path, name in DATASET_CONFIGS:
        print(f"\n[INFO] 正在处理数据集: {name}")
        
        # 3. 动态构建每次循环的完整命令
        # 这种方式比在循环中写一长串列表更清晰、更易于维护
        dynamic_args = [
            "--dataset_path", path,
            "--dataset_type", name,
        ]
        command_to_run = BASE_COMMAND + dynamic_args
        
        # 打印将要执行的命令，便于调试
        print(f"[CMD] {' '.join(command_to_run)}")
        
        try:
            # 4. 使用 subprocess.run 执行命令
            # check=True: 如果命令返回非零退出码（即发生错误），脚本会抛出异常并停止
            subprocess.run(command_to_run, check=True)
            print(f"[SUCCESS] 数据集 '{name}' 处理完成。")
            
        except FileNotFoundError:
            print(f"[ERROR] 命令未找到: 'python' 或 'src/main.py'。请检查路径是否正确。")
            sys.exit(1) # 退出脚本
            
        except subprocess.CalledProcessError as e:
            # 捕获被调用脚本的执行错误
            print(f"[ERROR] 数据集 '{name}' 的评估脚本执行失败，返回码: {e.returncode}")
            print("--- 终止批量处理 ---")
            sys.exit(1) # 发生错误时立即停止整个脚本
            
    print("\n--- 所有数据集均已成功处理 ---")

if __name__ == "__main__":
    main()
