"""Regression checks for local fixes; no model calls or external datasets."""

import importlib.util
import io
import multiprocessing
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import Mock, patch


SRC = Path(__file__).resolve().parents[1] / "src"


def load_source(name, relative_path):
    spec = importlib.util.spec_from_file_location(name, SRC / relative_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


execution = load_source("submission_execution", "utils/execution.py")
prompts = load_source("submission_prompts", "prompts/prompts.py")
eval_utils = load_source("submission_eval_utils", "evaluation/eval_utils.py")


class CheckerFailureTests(unittest.TestCase):
    def test_timeout_and_worker_error_are_not_passes(self):
        for error in (multiprocessing.TimeoutError(), RuntimeError("worker failed")):
            with self.subTest(error=type(error).__name__):
                with patch.object(execution.multiprocessing, "Pool") as pool:
                    worker = pool.return_value.__enter__.return_value.apply_async.return_value
                    worker.get.side_effect = error
                    self.assertFalse(execution.execute_property_checker("", [], ""))

    def test_missing_checker_is_not_a_pass(self):
        self.assertFalse(execution._run_checker_unsafe("", [], "", "check_property"))

    def test_successful_checker_result_is_preserved(self):
        with patch.object(execution.multiprocessing, "Pool") as pool:
            worker = pool.return_value.__enter__.return_value.apply_async.return_value
            worker.get.return_value = True
            self.assertTrue(execution.execute_property_checker("", [], ""))


class OutputComparisonTests(unittest.TestCase):
    def test_float_tolerance_applies_inside_nested_containers(self):
        actual = [{"values": (1.0 + 1e-7, 2.0)}]
        expected = [{"values": (1.0, 2.0)}]
        self.assertTrue(eval_utils.compare_complex(actual, expected))

    def test_wrong_nested_value_still_fails(self):
        with self.assertRaises(AssertionError):
            eval_utils.compare_complex([{"value": 1.01}], [{"value": 1.0}])

    def test_container_shape_mismatches_still_fail(self):
        for actual, expected in (([1], [1, 2]), ({"a": 1}, {"b": 1})):
            with self.subTest(actual=actual, expected=expected):
                with self.assertRaises(AssertionError):
                    eval_utils.compare_complex(actual, expected)


class PromptTests(unittest.TestCase):
    def test_requested_count_is_interpolated(self):
        prompt = prompts.get_simple_test_case_prompt("A sample problem.", test_num=7)
        self.assertIn("exactly 7 pairs", prompt)
        self.assertNotIn("{test_num}", prompt)


class DatasetLoadTests(unittest.TestCase):
    def test_missing_or_malformed_file_exits_with_failure_before_generation(self):
        # Keep imports isolated from API clients and their environment settings.
        preprocess = types.ModuleType("dataset_preprocess")
        preprocess.preprocess_dataset = Mock()
        generation = types.ModuleType("code_generation")
        generation.generate_code = Mock()
        generation.generate_code_eval = Mock()
        method = types.ModuleType("final_method_v4.main")
        method.run_final_method_v4 = Mock()
        with patch.dict("sys.modules", {
            "dataset_preprocess": preprocess,
            "code_generation": generation,
            "final_method_v4.main": method,
        }):
            main = load_source("submission_main", "main.py")

        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            malformed = root / "malformed.jsonl"
            malformed.write_text("not valid JSON\n", encoding="utf-8")
            for dataset_path in (root / "missing.jsonl", malformed):
                args = [
                    "main.py", "--dataset_path", str(dataset_path),
                    "--dataset_type", "apps", "--model_name", "unused",
                    "--method", "final_method_v4", "--output_dir", str(root),
                ]
                with self.subTest(dataset=dataset_path.name):
                    with patch("sys.argv", args), patch("sys.stdout", new_callable=io.StringIO):
                        with self.assertRaises(SystemExit) as raised:
                            main.main()
                    self.assertNotEqual(raised.exception.code, 0)
        preprocess.preprocess_dataset.assert_not_called()
        generation.generate_code.assert_not_called()
        method.run_final_method_v4.assert_not_called()


if __name__ == "__main__":
    unittest.main()
