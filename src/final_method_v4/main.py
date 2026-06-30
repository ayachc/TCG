import os
import sys
from typing import List, Dict, Any

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from final_method_v4.generation import generate_tests_main
from final_method_v4.selection import select_tests_and_checkers
from final_method_v4.repair import repair_loop
from final_method_v4.statistics import test_statistics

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

    # Module 3: Code Repair Loop
    dataset = repair_loop(config, dataset)

    exit()

    # Module 4: Test Statistics
    dataset = test_statistics(config, dataset)
    
    print("\nFinal Method V4 Completed!")
    return dataset
