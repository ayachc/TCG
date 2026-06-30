import json
import os
import sys
import matplotlib.pyplot as plt
import numpy as np
from typing import List, Dict, Any
from collections import Counter

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def plot_repair_trajectory(config: Dict[str, Any], history: Dict[str, List[float]]) -> None:
    """
    Plot the trajectory of pass rates over repair rounds for Final Method V4.
    """
    output_dir = os.path.join(config["output_dir"], "final_method_v4")
    os.makedirs(output_dir, exist_ok=True)
    
    rounds = range(len(history["unit_pass_rate"]))
    
    plt.figure(figsize=(10, 6))
    
    if "unit_pass_rate" in history:
        plt.plot(rounds, history["unit_pass_rate"], label="Selected Unit Tests (Avg Pass Rate)", marker='o')
        
    if "prop_pass_rate" in history:
        plt.plot(rounds, history["prop_pass_rate"], label="Selected Property Tests (Avg Pass Rate)", marker='s')
        
    if "private_pass_rate" in history:
        plt.plot(rounds, history["private_pass_rate"], label="Private Tests (Best Code, Pass@1)", marker='^', linewidth=2)
        
    plt.title("Repair Trajectory (Final Method V4)")
    plt.xlabel("Repair Round (0=Initial)")
    plt.ylabel("Pass Rate / Accuracy")
    plt.xticks(rounds)
    plt.legend()
    plt.grid(True)
    
    save_path = os.path.join(output_dir, "repair_trajectory.png")
    plt.savefig(save_path)
    print(f"Repair trajectory plot saved to {save_path}")
    plt.close()

def plot_test_statistics(config: Dict[str, Any], dataset: List[Dict[str, Any]]) -> None:
    """
    Generate statistics and plots for Test Generation based on Ground Truth evaluation.
    """
    output_dir = os.path.join(config["output_dir"], "final_method_v4")
    os.makedirs(output_dir, exist_ok=True)
    
    gt_items = [item for item in dataset if item.get("gt_passes_private")]
    num_gt = len(gt_items)
    
    print(f"\n{'='*60}")
    print(f"Test Generation Statistics (Based on {num_gt} items where GT passes private tests)")
    print(f"{'='*60}")
    
    if num_gt == 0:
        print("No items with valid ground truth code found. Skipping statistics.")
        return
        
    # --- 1. Unit Test Correctness ---
    ut_correct_counts = []
    ut_all_correct_k_unsorted = {k: 0 for k in range(1, 51)}
    ut_all_correct_k_sorted = {k: 0 for k in range(1, 51)}
    max_ut = 0
    total_ut = []
    
    sel_ut_correct_counts = []
    max_sel_ut = 0
    total_sel_ut = []
    
    for item in gt_items:
        ut_correct = item.get("unit_test_correctness", [])
        if not ut_correct:
            continue
            
        unit_scores = [tt["score"] for tt in item.get("unit_tests", []) if "test_source" in tt]
        is_ut_sel = [tt in item["selected_unit_tests"] for tt in item.get("unit_tests", []) if "test_source" in tt]
        print(ut_correct)
        print(unit_scores)
        print(is_ut_sel)
        print(len(ut_correct))
        print(len(unit_scores))
        print(len(is_ut_sel))
        print(item["unit_tests"][0])
        
        max_ut = max(max_ut, len(ut_correct))
        ut_correct_counts.append(sum(ut_correct))
        total_ut.append(len(ut_correct))
        
        # Calculate selected correct
        sel_correct = sum(1 for i, c in enumerate(ut_correct) if c and i < len(is_ut_sel) and is_ut_sel[i])
        sel_total = sum(1 for s in is_ut_sel if s)
        max_sel_ut = max(max_sel_ut, sel_total)
        if sel_total > 0:
            sel_ut_correct_counts.append(sel_correct)
            total_sel_ut.append(sel_total)
        
        # Unsorted All-k-correct
        all_ok = True
        for k in range(1, len(ut_correct) + 1):
            if not ut_correct[k-1]:
                all_ok = False
            if all_ok:
                ut_all_correct_k_unsorted[k] += 1
                
        # Sorted All-k-correct
        if len(unit_scores) == len(ut_correct):
            sorted_correct = [c for _, c in sorted(zip(unit_scores, ut_correct), key=lambda x: x[0], reverse=True)]
            all_ok = True
            for k in range(1, len(sorted_correct) + 1):
                if not sorted_correct[k-1]:
                    all_ok = False
                if all_ok:
                    ut_all_correct_k_sorted[k] += 1

    if ut_correct_counts:
        avg_ut_correct = np.mean(ut_correct_counts)
        all_ut_correct_count = sum(1 for c in ut_correct_counts if c == max_ut)
        print(f"1. Unit Test Correctness:")
        print(f"   - Average Correct (All): {avg_ut_correct:.2f} / {np.mean(total_ut):.2f}")
        print(f"   - All {max_ut} Correct (Items): {all_ut_correct_count} ({all_ut_correct_count/num_gt*100:.1f}%)")
        if sel_ut_correct_counts:
            avg_sel_correct = np.mean(sel_ut_correct_counts)
            all_sel_correct_count = sum(1 for c in sel_ut_correct_counts if c == max_sel_ut)
            print(f"   - Average Correct (Selected): {avg_sel_correct:.2f} / {np.mean(total_sel_ut):.2f}")
            print(f"   - All Selected Correct (Items): {all_sel_correct_count} ({all_sel_correct_count/num_gt*100:.1f}%)")
        
        # Plot Unit Test Correctness (Bar)
        counts = Counter(ut_correct_counts)
        x_bar = list(range(51))
        y_bar = [counts.get(x, 0) for x in x_bar]
        plt.figure(figsize=(10, 5))
        plt.bar(x_bar, y_bar)
        plt.title("Distribution of Correct Unit Tests per Item")
        plt.xlabel("Number of Correct Unit Tests")
        plt.ylabel("Number of Items")
        plt.xticks(np.arange(0, 51, 5))
        plt.savefig(os.path.join(output_dir, "stat_unit_test_correctness_bar.png"))
        plt.close()

        # Plot Unit Test Correctness (Line - Unsorted & Sorted)
        k_vals = list(range(1, max_ut + 1))
        acc_unsorted = [ut_all_correct_k_unsorted[k] / num_gt * 100 for k in k_vals]
        acc_sorted = [ut_all_correct_k_sorted[k] / num_gt * 100 for k in k_vals]
        
        plt.figure(figsize=(8, 5))
        plt.plot(k_vals, acc_unsorted, marker='o', label="Original Order")
        plt.plot(k_vals, acc_sorted, marker='s', label="Sorted by Score")
        plt.title("Unit Test Correctness vs Number of Tests")
        plt.xlabel("Number of Tests (k)")
        plt.ylabel("Accuracy (% items where all k tests are correct)")
        plt.legend()
        plt.grid(True)
        plt.savefig(os.path.join(output_dir, "stat_unit_test_correctness_line.png"))
        plt.close()

    # --- 2. Unit Test Coverage ---
    ut_cov_k = {k: [] for k in range(1, max_ut + 1)}
    sel_cov_rates = []
    
    for item in gt_items:
        ut_cov_lines = item.get("unit_test_coverage_lines", [])
        is_ut_sel = item.get("is_ut_selected", [])
        total_stmts = set(item.get("total_statements", []))
        total_len = len(total_stmts) if total_stmts else 1
        
        # For general coverage vs k
        union_cov = set()
        for k in range(1, max_ut + 1):
            if k - 1 < len(ut_cov_lines):
                union_cov.update(ut_cov_lines[k-1])
            ut_cov_k[k].append(len(union_cov) / total_len * 100)
            
        # For selected coverage
        sel_union = set()
        for i, lines in enumerate(ut_cov_lines):
            if i < len(is_ut_sel) and is_ut_sel[i]:
                sel_union.update(lines)
        if any(is_ut_sel):
            sel_cov_rates.append(len(sel_union) / total_len * 100)
            
    if ut_cov_k and ut_cov_k.get(1):
        k_vals = sorted(ut_cov_k.keys())
        cov_vals = [np.mean(ut_cov_k[k]) for k in k_vals]
        
        plt.figure(figsize=(8, 5))
        plt.plot(k_vals, cov_vals, marker='o')
        plt.title("Unit Test Coverage vs Number of Tests")
        plt.xlabel("Number of Tests (k)")
        plt.ylabel("Average Statement Coverage (%)")
        plt.grid(True)
        plt.savefig(os.path.join(output_dir, "stat_unit_test_coverage_line.png"))
        plt.close()
        
        print(f"\n2. Coverage:")
        print(f"   - Max Unit Test Average Coverage: {max(cov_vals):.2f}%")
        if sel_cov_rates:
            print(f"   - Selected Unit Tests Average Coverage: {np.mean(sel_cov_rates):.2f}%")

    # --- 3. Property Checker Correctness ---
    pc_correct_counts = []
    pc_all_correct_k_unsorted = {k: 0 for k in range(1, 51)}
    pc_all_correct_k_sorted = {k: 0 for k in range(1, 51)}
    max_pc = 0
    
    sel_pc_correct_counts = []
    max_sel_pc = 0
    
    for item in dataset:
        pc_correct = item.get("prop_checker_correctness", [])
        if not pc_correct:
            continue
            
        checker_scores = [tt["score"] for tt in item.get("property_checkers", [])]
        is_pc_sel = [tt in item["selected_property_checkers"] for tt in item.get("property_checkers", [])]
        
        max_pc = max(max_pc, len(pc_correct))
        pc_correct_counts.append(sum(pc_correct))
        
        # Calculate selected correct
        sel_correct = sum(1 for i, c in enumerate(pc_correct) if c and i < len(is_pc_sel) and is_pc_sel[i])
        sel_total = sum(1 for s in is_pc_sel if s)
        max_sel_pc = max(max_sel_pc, sel_total)
        if sel_total > 0:
            sel_pc_correct_counts.append(sel_correct)
        
        # Unsorted All-k-correct
        all_ok = True
        for k in range(1, len(pc_correct) + 1):
            if not pc_correct[k-1]:
                all_ok = False
            if all_ok:
                pc_all_correct_k_unsorted[k] += 1
                
        # Sorted All-k-correct
        if len(checker_scores) == len(pc_correct):
            sorted_correct = [c for _, c in sorted(zip(checker_scores, pc_correct), key=lambda x: x[0], reverse=True)]
            all_ok = True
            for k in range(1, len(sorted_correct) + 1):
                if not sorted_correct[k-1]:
                    all_ok = False
                if all_ok:
                    pc_all_correct_k_sorted[k] += 1

    num_total = len(dataset)
    if pc_correct_counts:
        avg_pc_correct = np.mean(pc_correct_counts)
        all_pc_correct_count = sum(1 for c in pc_correct_counts if c == max_pc)
        print(f"\n3. Property Checker Correctness (Evaluated on Private Tests, Total {num_total} items):")
        print(f"   - Average Correct (All): {avg_pc_correct:.2f} / {max_pc}")
        print(f"   - All {max_pc} Correct (Items): {all_pc_correct_count} ({all_pc_correct_count/num_total*100:.1f}%)")
        if sel_pc_correct_counts:
            avg_sel_correct = np.mean(sel_pc_correct_counts)
            all_sel_correct_count = sum(1 for c in sel_pc_correct_counts if c == max_sel_pc)
            print(f"   - Average Correct (Selected): {avg_sel_correct:.2f}")
            print(f"   - All Selected Correct (Items): {all_sel_correct_count}")
        
        # Plot Property Checker Correctness (Bar)
        counts = Counter(pc_correct_counts)
        x_bar = list(range(51))
        y_bar = [counts.get(x, 0) for x in x_bar]
        plt.figure(figsize=(10, 5))
        plt.bar(x_bar, y_bar)
        plt.title("Distribution of Correct Property Checkers per Item")
        plt.xlabel("Number of Correct Property Checkers")
        plt.ylabel("Number of Items")
        plt.xticks(np.arange(0, 51, 5))
        plt.savefig(os.path.join(output_dir, "stat_prop_checker_correctness_bar.png"))
        plt.close()

        # Plot Property Checker Correctness (Line - Unsorted & Sorted)
        k_vals = list(range(1, max_pc + 1))
        acc_unsorted = [pc_all_correct_k_unsorted[k] / num_total * 100 for k in k_vals]
        acc_sorted = [pc_all_correct_k_sorted[k] / num_total * 100 for k in k_vals]
        
        plt.figure(figsize=(8, 5))
        plt.plot(k_vals, acc_unsorted, marker='o', label="Original Order")
        plt.plot(k_vals, acc_sorted, marker='s', label="Sorted by Score")
        plt.title("Property Checker Correctness vs Number of Checkers")
        plt.xlabel("Number of Checkers (k)")
        plt.ylabel("Accuracy (% items where all k checkers are correct)")
        plt.legend()
        plt.grid(True)
        plt.savefig(os.path.join(output_dir, "stat_prop_checker_correctness_line.png"))
        plt.close()
        
    print(f"{'='*60}\n")

