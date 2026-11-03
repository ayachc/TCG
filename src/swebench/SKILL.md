---
name: swebench
description: Solve a sampled SWE-bench Verified repository issue with curated generated tests, iterative patch repair, and a harness-ready prediction.
---

# SWE-bench issue workflow

Use this workflow for a SWE-bench Verified task. The output is a Git patch in the official `model_patch` prediction format. The task source is the local `datasets/swebench/verified100.jsonl` file made by `datasets/swebench/sample.py` (seed 42, 100 instances). Work on one instance at a time in an isolated checkout of its `repo` at `base_commit`. In the commands below, `ISSUE_WORKTREE` is that checkout, `ARTIFACTS` is the per-instance output directory, and `INSTANCE_ID`, `MODEL_NAME`, and `BASE_COMMIT` come from the task and run configuration.

```bash
python datasets/swebench/sample.py --input datasets/swebench/verified.jsonl --output datasets/swebench/verified100.jsonl
git -C "$LOCAL_REPO" worktree add --detach "$ISSUE_WORKTREE" "$BASE_COMMIT"
```

## Task inputs

Read `instance_id`, `repo`, `base_commit`, and `problem_statement`. Use `hints_text` only when the chosen evaluation setting permits hints. Keep `patch`, `test_patch`, `FAIL_TO_PASS`, and `PASS_TO_PASS` out of generation, test curation, and local repair; they are benchmark answers or evaluation metadata. Explore the checkout to identify the affected code and its existing test conventions.

## Generate and curate tests

Generate both issue-reproduction unit tests and property-based tests before writing a solution patch. Cover normal, edge, combined extreme, and issue-specific cases. Choose applicable properties from `src/prompts/prompts.py`'s `reference_properties`; a property must express behavior independently of the candidate implementation. Put generated pytest files in the isolated checkout as untracked files. Record concrete input and expected output for each unit test and a `check_property(test_input, user_code_output)` implementation for each property test. See [the manifest schema](references/artifacts.md).

Run the AST-only check first. For a reported syntax error, make one targeted correction to that test and check it once more; discard it if still invalid. Then run cross-validation in the issue's isolated Python environment. Each property checker receives each unit test's input and expected output. `scripts/curate_tests.py` scores units by property agreement, maps unit scores to signed weights in `[-1, 1]`, scores properties from weighted agreement/disagreement, and applies Otsu thresholding separately to each type. It retains the highest-scoring test when a nonempty type would otherwise have no selection.

```bash
python src/swebench/scripts/curate_tests.py --repo "$ISSUE_WORKTREE" --input "$ARTIFACTS/tests.json" --syntax-only
python src/swebench/scripts/curate_tests.py --repo "$ISSUE_WORKTREE" --input "$ARTIFACTS/tests.json" --output "$ARTIFACTS/curated.json"
```

## Generate, verify, and repair a patch

Use the issue statement, repository context, and selected tests to implement the initial patch. Keep the selected test set fixed for all versions. Run verification against the curated pytest nodes in the prepared issue environment:

```bash
python src/swebench/scripts/verify_patch.py --repo "$ISSUE_WORKTREE" --curated "$ARTIFACTS/curated.json" --output "$ARTIFACTS/report0.json"
```

Save the production-code diff from `base_commit` as `patch0.diff`; generated tests must not enter that diff. If production files are new, mark them with `git add -N` before taking the diff. Record the patch and report in `trajectory.jsonl` using [the artifact schema](references/artifacts.md). On failure, inspect the failing input, expected and actual behavior, traceback, and timeout information. Re-examine the issue requirement, locate the fault, make a targeted repair, verify, and save the next patch/report. Stop when every selected test passes or after five repairs. Use temperature 0.8 for test generation and 0 for patch generation and repair when the chosen model supports temperature.

The curation script checks that each pytest node exists in its test file. Repository imports and parametrization are resolved when pytest runs against a candidate patch. If pytest cannot collect a selected node, correct the test once, rerun syntax checking and curation, then verify again; do not count a collection error as a patch failure.

The selected patch is the version with the highest curated test pass rate; tied scores choose the later version. Emit one prediction row per instance:

```bash
python src/swebench/scripts/emit_prediction.py --trajectory "$ARTIFACTS/trajectory.jsonl" --instance-id "$INSTANCE_ID" --model "$MODEL_NAME" --output "$ARTIFACTS/predictions.jsonl"
```

Use the official SWE-bench harness to evaluate predictions only in the evaluation phase. Its Docker-based evaluator accepts `instance_id`, `model_name_or_path`, and `model_patch` in JSONL. For the legacy dataset interface, the dataset is `princeton-nlp/SWE-bench_Verified`, split `test`, and `--instance_ids` can limit evaluation to the sampled IDs. See the [official evaluation guide](https://www.swebench.com/SWE-bench/guides/evaluation/).
