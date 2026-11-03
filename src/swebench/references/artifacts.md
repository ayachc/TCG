# SWE-bench workflow artifacts

All paths in the test manifest are relative to the isolated issue checkout. The referenced pytest files must exist there before curation. Each `nodeid` selects one pytest test. A property entry has two parts: `code` checks a concrete input/output pair for cross-validation, and `nodeid` runs the broader property-based pytest test against a patch.

```json
{
  "unit_tests": [
    {
      "id": "u_basic",
      "test_file": "tests/test_tcg_issue.py",
      "nodeid": "tests/test_tcg_issue.py::test_basic_behavior",
      "input": {"value": 1},
      "output": {"result": 2}
    }
  ],
  "property_tests": [
    {
      "id": "p_invariant",
      "test_file": "tests/test_tcg_issue.py",
      "nodeid": "tests/test_tcg_issue.py::test_invariant",
      "code": "def check_property(test_input, user_code_output):\n    return user_code_output['result'] >= test_input['value']\n"
    }
  ]
}
```

The values of `input` and `output` are JSON values. A unit test's `output` is its expected result, not the output of a candidate patch. The property checker should return a boolean and should not call the candidate implementation. `curate_tests.py` writes `selected_unit_tests` and `selected_property_tests` with scores, thresholds, the cross-validation matrix, and syntax/runtime diagnostics. `verify_patch.py` reads the selected tests and writes `passed`, `total`, `pass_rate`, `all_passed`, and one result with feedback per selected node.

`trajectory.jsonl` has one line per patch version. Its paths are relative to the trajectory file. Iteration 0 is the initial patch; iterations 1 through 5 are repairs. Save each patch as a Git diff against the same `base_commit` so the SWE-bench harness can apply the selected version independently.

```json
{"iteration":0,"patch_file":"patch0.diff","report_file":"report0.json"}
{"iteration":1,"patch_file":"patch1.diff","report_file":"report1.json"}
```

Generate a patch from production paths only, for example:

```bash
git -C "$ISSUE_WORKTREE" diff --binary "$BASE_COMMIT" -- src/package.py > "$ARTIFACTS/patch0.diff"
```

For a new production file, run `git -C "$ISSUE_WORKTREE" add -N -- path/to/new_file.py` first, then include that path in `git diff`. Review the patch to ensure it contains no generated tests, gold tests, or unrelated changes.
