import argparse
import json
from datetime import datetime
from pathlib import Path
import os
from dataset_preprocess import preprocess_dataset
from code_generation import generate_code, generate_code_eval
from final_method_v4.main import run_final_method_v4


def main():
    """
    主函数：解析命令行参数，预处理数据集，生成代码
    """
    parser = argparse.ArgumentParser(description="代码生成任务主程序")
    
    # 添加命令行参数
    
    parser.add_argument("--output_dir", type=str, required=False, default="",
                        help="输出目录")
    parser.add_argument("--dataset_path", type=str, required=True, 
                        help="数据集路径")
    parser.add_argument("--dataset_type", type=str, required=True,
                        choices=["humaneval", "mbpp", "apps", "codecontests", "livecodebench", "usaco", "repoexec"],
                        help="数据集类型")
    parser.add_argument("--model_name", type=str, required=True,
                        help="模型名称，例如：google/gemini-2.0-flash-001")
    parser.add_argument("--temperature", type=float, default=0.6,
                        help="温度参数，控制生成的随机性")
    parser.add_argument("--top_p", type=float, default=0.95,
                        help="top_p参数，核采样")
    parser.add_argument("--max_tokens", type=int, default=1024,
                        help="最大生成token数")
    parser.add_argument("--eval_worker_num", type=int, default=32,
                        help="评估工作线程数")
    parser.add_argument("--continue_existing", action="store_true",
                        help="是否继续之前的实验（如果设置则继续，否则从头开始）")
    parser.add_argument("--method", type=str, required=True,
                        help="选择运行的算法方法")
    parser.add_argument("--max_iterations", type=int, default=5,
                        help="最大迭代次数")
    parser.add_argument("--pass_k_samples", type=int, default=10,
                        help="pass@k采样的样本数量")
    
    # Final Method specific arguments
    parser.add_argument("--unit_test_num", type=int, default=25,
                        help="生成的候选单元测试数量（筛选后数量由阈值决定）")
    parser.add_argument("--property_test_num", type=int, default=25,
                        help="生成的候选属性测试数量（筛选后数量由阈值决定）")
    
    # 解析参数
    args = parser.parse_args()
    
    # 将参数打包成字典
    config = {
        "output_dir": args.output_dir,
        "dataset_path": args.dataset_path,
        "dataset_type": args.dataset_type,
        "model_name": args.model_name,
        "temperature": args.temperature,
        "top_p": args.top_p,
        "max_tokens": args.max_tokens,
        "api_params": {
            "model": args.model_name,
            "temperature": args.temperature,
            "top_p": args.top_p,
            "max_tokens": args.max_tokens
        },
        "eval_worker_num": args.eval_worker_num,
        "continue_existing": args.continue_existing,
        "method": args.method,
        "max_iterations": args.max_iterations,
        # our method configs
        "unit_test_num": args.unit_test_num,
        "property_test_num": args.property_test_num,
        "timestamp": datetime.now().strftime("%Y%m%d_%H%M%S")
    }

    if config["output_dir"] == "":
        # 构建输出目录路径: src/output/模型名称/数据集类型/
        config["output_dir"] = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "output",
            config["model_name"].replace("/", "_"),
            os.path.basename(config["dataset_path"]).split(".")[0]
        )
        # 创建目录（如果不存在）
        Path(config["output_dir"]).mkdir(parents=True, exist_ok=True)
        print(f"构建输出目录: {config['output_dir']}")
    

    # 打印配置信息
    print("=" * 60)
    print("代码生成任务配置:")
    print("=" * 60)
    for key, value in config.items():
        print(f"{key:20s}: {value}")
    print("=" * 60)
    print()

    # 步骤1: 加载数据集
    print(f"[步骤1] 正在加载 {config['dataset_path']} 数据集...")
    try:
        with open(config["dataset_path"], "r") as f:
            dataset = [json.loads(line) for line in f]
    except Exception as e:
        print(f"数据集加载失败：{e}")
        raise SystemExit(1) from e
    print(f"数据集加载完成，共 {len(dataset)} 条数据\n")
    
    # 步骤2: 预处理数据集
    print(f"[步骤2] 正在预处理 {config['dataset_path']} 数据集，类型 {config['dataset_type']}...")
    dataset = preprocess_dataset(
        dataset,
        dataset_type=config["dataset_type"]
    )

    if config["method"] == "final_method_v4":
        print(f"\n[步骤3] 运行Final Method V4...")
        dataset = run_final_method_v4(config=config, dataset=dataset)
        with open(os.path.join(config["output_dir"], "final_dataset.jsonl"), "w") as f:
            for data_case in dataset:
                f.write(json.dumps(data_case, ensure_ascii=False) + "\n")
        return

    if config["method"] == "pass_k_baseline":
        from pass_k_baseline import run_pass_k_baseline
        dataset = run_pass_k_baseline(config, dataset)
        return
    
    # 步骤3: 生成代码
    print(f"[步骤3] 正在使用 {config['model_name']} 生成代码...")
    dataset = generate_code(config, dataset)
    print("\n代码生成任务完成！")

    # 步骤4: 评估代码
    print(f"[步骤4] 正在评估直接生成的代码...")
    dataset = generate_code_eval(config, dataset)
    print("\n代码评估任务完成！")
    
    # 步骤5 (可选): 运行Private Test方法
    if config["method"] == "private_test":
        from private_test_baseline import run_private_test_baseline
        print(f"\n[步骤5] 运行Private Test方法（基于私有测试用例的迭代改进）...")
        dataset = run_private_test_baseline(
            config=config,
            dataset=dataset
        )
        print("\nPrivate Test方法任务完成！")

    # 步骤 (可选): 运行Public Test Baseline
    if config["method"] == "public_test_baseline":
        from public_test_baseline import run_public_test_baseline
        print(f"\n[步骤] 运行Public Test Baseline（公开测试基准）...")
        dataset = run_public_test_baseline(
            config=config,
            dataset=dataset
        )
        print("\nPublic Test Baseline任务完成！")

    # 步骤 (可选): 运行Normal Test Baseline
    if config["method"] == "normal_test_baseline":
        from normal_test_baseline import run_normal_test_baseline
        print(f"\n[步骤] 运行Normal Test Baseline（生成测试基准）...")
        dataset = run_normal_test_baseline(
            config=config,
            dataset=dataset
        )
        print("\nNormal Test Baseline任务完成！")

    # 最后保存数据集
    with open(os.path.join(config["output_dir"], "final_dataset.jsonl"), "w") as f:
        for data_case in dataset:
            f.write(json.dumps(data_case, ensure_ascii=False) + "\n")



if __name__ == "__main__":
    main()
