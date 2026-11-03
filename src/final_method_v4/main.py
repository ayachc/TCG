import os
import sys
import json
from pathlib import Path
from typing import List, Dict, Any

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from final_method_v4.generation import generate_tests_main
from final_method_v4.selection import select_tests_and_checkers
from final_method_v4.repair import repair_loop
from final_method_v4.statistics import test_statistics
from final_method_v4.context import question_with_tests, starter_for_prompt
from final_method_v4.api import phase_parameters
from llm_api.llm_api import llm_api_multi_thread
from prompts.prompts import get_code_generation_prompt
from evaluation.eval import batch_eval_code
from utils.utils import extract_code_from_response, import_result_from_file, save_result_to_file


def generate_code_with_tests(
    config: Dict[str, Any], dataset: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    output_file = Path(config["output_dir"]) / "final_method_v4" / "step5_generation.jsonl"
    output_file.parent.mkdir(parents=True, exist_ok=True)
    if config.get("continue_existing") and output_file.exists():
        import_result_from_file(dataset, str(output_file))
        return dataset
    prompts = [
        get_code_generation_prompt(question_with_tests(item), starter_for_prompt(item))
        for item in dataset
    ]
    if prompts:
        params = phase_parameters(config, 0)
        responses = llm_api_multi_thread(
            prompts, params, max(1, int(config.get("eval_worker_num", 32)))
        )
        for item, prompt, response in zip(dataset, prompts, responses):
            item["code_generation_prompt"] = prompt
            item["generated_code"] = extract_code_from_response(response or "")
    save_result_to_file(dataset, str(output_file), truncate_len=1000000000)
    return dataset


def evaluate_final_code(
    config: Dict[str, Any], dataset: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    if not dataset:
        return dataset
    results = batch_eval_code(
        [item.get("best_code", "") for item in dataset],
        [item["raw_data"] for item in dataset],
        dataset_type=config["dataset_type"],
        worker_num=max(1, int(config.get("eval_worker_num", 32))),
        early_stop=0,
    )
    for item, result in zip(dataset, results):
        item["final_eval_result"] = result
        item["pass_at_1"] = result.get("status") == "Accepted"
        item["golden_pass_ratio"] = result.get("score", 0.0)
    save_result_to_file(
        dataset,
        str(Path(config["output_dir"]) / "final_method_v4" / "step6_final_eval.jsonl"),
        truncate_len=1000000000,
    )
    metrics = {
        "count": len(dataset),
        "pass_at_1": sum(item["pass_at_1"] for item in dataset) / len(dataset),
        "avg_pass_ratio": sum(item["golden_pass_ratio"] for item in dataset) / len(dataset),
    }
    (Path(config["output_dir"]) / "final_method_v4" / "metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n", encoding="utf-8"
    )
    return dataset

def run_final_method_v4(config: Dict[str, Any], dataset: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Main entry point for Final Method V4.
    """
    print("\n" + "=" * 80)
    print("Final Method V4: Advanced Experimental Framework")
    print("=" * 80)
    
    # Module 1: Test Generation
    dataset = generate_tests_main(config, dataset)
    
    # Module 2: Cross Validation & Selection
    dataset = select_tests_and_checkers(config, dataset)

    # Module 3: Use the curated tests during requirement understanding.
    dataset = generate_code_with_tests(config, dataset)

    # Module 4: Code verification and repair
    dataset = repair_loop(config, dataset)

    # Golden tests measure the final artifact and never guide repair.
    dataset = evaluate_final_code(config, dataset)

    if config.get("collect_test_statistics"):
        dataset = test_statistics(config, dataset)
    
    print("\nFinal Method V4 Completed!")
    return dataset
