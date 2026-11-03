"""Property-input regressions; no model calls or external datasets are used."""

import sys
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import Mock, patch


SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from final_method_v4 import input_validation
from utils import execution as generator_execution

# Import the repair code without constructing an API client or plotting backend.
api_stub = types.ModuleType("llm_api.llm_api")
api_stub.llm_api_multi_thread = Mock(side_effect=AssertionError("Unexpected model call"))
plotting_stub = types.ModuleType("final_method_v4.plotting")
plotting_stub.plot_repair_trajectory = Mock()
_import_stubs = {
    "llm_api.llm_api": api_stub,
    "final_method_v4.plotting": plotting_stub,
}
_original_modules = {name: sys.modules.get(name) for name in _import_stubs}
sys.modules.update(_import_stubs)
try:
    from final_method_v4 import generation, repair
finally:
    # Restore only the stubs, retaining ordinary dependencies imported by repair.
    # Restoring the entire module registry can load NumPy twice during discovery.
    for _name, _module in _original_modules.items():
        if _module is None:
            sys.modules.pop(_name, None)
        else:
            sys.modules[_name] = _module


CHECKER = {"code": "def check_property(test_input, output): return True"}
UNIT = {"input": "unit input", "output": "unit output"}
PROPERTY = {"input": "property input", "output": ""}


def accepted(output="result"):
    return {"status": "Accepted", "result_list": [{"status": "Accepted", "predict": output}]}


def failed(status="Runtime Error"):
    return {"status": status, "result_list": [{"status": status, "error_log": "candidate failed"}]}


class InputClassificationTests(unittest.TestCase):
    def test_generated_empty_or_whitespace_stdin_is_preserved_without_claiming_validity(self):
        generators = (("pass", ""), ("print('  ', end='')", "  "), ("print('  ')", "  \n"))
        for source, expected in generators:
            with self.subTest(source=source):
                self.assertEqual(generator_execution.run_once(source), expected)
                self.assertEqual(generator_execution.execute_input_generator(source, num=1), [expected])
                self.assertTrue(generation._valid_property_input(expected, "stdio"))
                status, _ = input_validation.classify_input({}, {"input": expected}, "stdio")
                self.assertEqual(status, "unknown")
        self.assertTrue(generation._valid_property_input("", "list_params"))
        self.assertFalse(generation._valid_property_input(None, "stdio"))

    def test_empty_stdin_has_unknown_validity(self):
        for value in ("", "  \n", "\x00"):
            with self.subTest(value=value):
                status, _ = input_validation.classify_input({}, {"input": value}, "stdio")
                self.assertEqual(status, "unknown")

    def test_structural_checks_do_not_claim_semantic_validity(self):
        for value in ([{"key": 1}], '{"key": 1}', "", {"key": 1}):
            with self.subTest(value=value):
                status, _ = input_validation.classify_input({}, {"input": value}, "list_params")
                self.assertEqual(status, "unknown")
        self.assertEqual(input_validation.classify_input({}, {}, "stdio")[0], "invalid")
        self.assertEqual(
            input_validation.classify_input({}, {"input": "[broken"}, "list_params")[0],
            "invalid",
        )

    def test_validator_requires_an_explicit_boolean_and_receives_raw_input(self):
        validators = (
            ("return raw_input == 'property input'", "valid"),
            ("return False", "invalid"),
            ("return None", "unknown"),
            ("return 1", "unknown"),
            ("raise ValueError('cannot validate this input')", "unknown"),
        )
        for body, expected in validators:
            with self.subTest(body=body):
                item = {"input_validator_code": "def validate_input(raw_input):\n    " + body}
                status, reason = input_validation.classify_input(item, PROPERTY, "stdio")
                self.assertEqual(status, expected)
                self.assertTrue(reason)

    def test_validator_timeout_does_not_reject_input(self):
        item = {"input_validator_code": "def validate_input(raw_input): return True"}
        with patch.object(input_validation, "run_property_checker", return_value=(False, "timeout")):
            status, reason = input_validation.classify_input(item, PROPERTY, "stdio")
        self.assertEqual(status, "unknown")
        self.assertIn("timeout", reason)


class PropertyVerificationTests(unittest.TestCase):
    def test_invalid_input_is_excluded_before_candidate_execution(self):
        item = {"input_validator_code": "def validate_input(raw_input): return False"}
        with patch.object(repair, "eval_code") as evaluate:
            with patch.object(repair, "run_property_checker") as check:
                result = repair.check_code_pass_rate(item, "candidate", [], [CHECKER], [PROPERTY])
        evaluate.assert_not_called()
        check.assert_not_called()
        self.assertEqual(len(result["excluded_property_inputs"]), 1)
        self.assertEqual(result["test_count"], 0)
        self.assertFalse(result["passed"])

    def test_valid_input_runtime_error_is_a_program_failure(self):
        item = {"input_validator_code": "def validate_input(raw_input): return True"}
        with patch.object(repair, "eval_code", side_effect=[accepted(), failed()]):
            result = repair.check_code_pass_rate(item, "candidate", [UNIT], [CHECKER], [PROPERTY])
        self.assertFalse(result["passed"])
        self.assertEqual(result["test_pass_rate"], 0.5)
        self.assertEqual(len(result["property_execution_failures"]), 1)
        self.assertEqual(result["inconclusive_property_inputs"], [])
        self.assertIn("Program execution failed", result["error_feedback"])

    def test_unknown_input_failure_remains_unresolved_in_fixed_denominator(self):
        with patch.object(repair, "eval_code", side_effect=[accepted(), failed()]):
            with patch.object(repair, "run_property_checker") as check:
                result = repair.check_code_pass_rate({}, "candidate", [UNIT], [CHECKER] * 2, [PROPERTY])
        check.assert_not_called()
        self.assertFalse(result["passed"])
        self.assertEqual(result["property_test_count"], 2)
        self.assertEqual(result["test_count"], 3)
        self.assertAlmostEqual(result["test_pass_rate"], 1 / 3)
        self.assertEqual(result["property_execution_failures"], [])
        self.assertEqual(len(result["inconclusive_property_inputs"]), 1)
        self.assertIn("Verify the input constraints", result["error_feedback"])

    def test_unknown_input_can_pass_when_execution_and_property_succeed(self):
        # Dummy expected outputs may produce Wrong Answer while still supplying
        # the program output needed for the independent property checker.
        execution = {"result_list": [{"status": "Wrong Answer", "predict": "actual output"}]}
        with patch.object(repair, "eval_code", return_value=execution):
            with patch.object(repair, "run_property_checker", return_value=(True, "")) as check:
                result = repair.check_code_pass_rate({}, "candidate", [], [CHECKER], [PROPERTY])
        check.assert_called_once_with(CHECKER["code"], PROPERTY["input"], "actual output")
        self.assertTrue(result["passed"])
        self.assertEqual(result["property_input_validation"][0]["status"], "unknown")
        self.assertEqual(result["test_pass_rate"], 1.0)

    def test_invalid_inputs_are_not_in_the_executed_subset(self):
        invalid_case = {"output": ""}
        with patch.object(repair, "eval_code", return_value=accepted()) as evaluate:
            with patch.object(repair, "run_property_checker", return_value=(True, "")):
                result = repair.check_code_pass_rate({}, "candidate", [], [CHECKER], [invalid_case, PROPERTY])
        self.assertEqual(evaluate.call_args.args[1]["test_cases"], [PROPERTY])
        self.assertEqual(result["property_test_count"], 1)
        self.assertTrue(result["passed"])

    def test_harness_failure_is_not_diagnosed_as_candidate_error(self):
        item = {"input_validator_code": "def validate_input(raw_input): return True"}
        with patch.object(repair, "eval_code", return_value={"status": "Judgement Error"}):
            result = repair.check_code_pass_rate(item, "candidate", [], [CHECKER], [PROPERTY])
        self.assertFalse(result["passed"])
        self.assertEqual(result["property_execution_failures"], [])
        self.assertEqual(len(result["inconclusive_property_inputs"]), 1)
        self.assertEqual(result["property_test_count"], 1)


class RepairLoopTests(unittest.TestCase):
    def test_repair_updates_best_code_without_revalidating_inputs(self):
        item = {
            "question_content": "A small test problem.",
            "generated_code": "broken candidate",
            "selected_unit_tests": [UNIT],
            "selected_property_checkers": [CHECKER],
            "property_test_cases": [PROPERTY],
            "input_validator_code": "def validate_input(raw_input): return None",
        }

        def evaluate(code, data, *args, **kwargs):
            if data["test_cases"] == [UNIT] or code == "fixed candidate":
                return accepted()
            return failed()

        def verify(config, tasks):
            return dict(repair.worker_check(task) for task in tasks)

        with tempfile.TemporaryDirectory() as output_dir:
            config = {"output_dir": output_dir, "api_params": {}, "model_name": "unused", "max_iterations": 2}
            with patch.object(repair, "_verify", side_effect=verify):
                with patch.object(repair, "eval_code", side_effect=evaluate):
                    with patch.object(repair, "run_property_checker", return_value=(True, "")):
                        with patch.object(input_validation, "run_property_checker", wraps=input_validation.run_property_checker) as validate:
                            with patch.object(repair, "llm_api_multi_thread", side_effect=[["analysis"], ["fixed candidate"]]) as model:
                                with patch.object(repair, "save_result_to_file"), patch.object(repair, "plot_repair_trajectory"):
                                    result = repair.repair_loop(config, [item])[0]
        validate.assert_called_once()
        self.assertEqual(model.call_count, 2)  # Existing analysis and repair calls only.
        self.assertEqual(result["check_res_iter0"]["test_pass_rate"], 0.5)
        self.assertFalse(result["check_res_iter0"]["passed"])
        self.assertTrue(result["last_check_res"]["passed"])
        self.assertEqual(result["best_code"], "fixed candidate")
        self.assertEqual(result["best_score"], 1.0)
        self.assertEqual(result["property_input_validation"][0]["status"], "unknown")


if __name__ == "__main__":
    unittest.main()
