================================================================================
DATASET FORMAT ANALYSIS
================================================================================

Dataset: livecodebench
Split: test5
File: livecodebench/test5.jsonl
--------------------------------------------------------------------------------
JSON Structure (recursive, first 50 chars of strings):

  question_title: <string, len=15> "..."
  question_content: <string, len=1818> "..."
  platform: <string, len=7> "..."
  question_id: <string, len=8> "..."
  contest_id: <string, len=6> "..."
  contest_date: <string, len=19> "..."
  starter_code: <string, len=0> ""
  difficulty: <string, len=6> "..."
  public_test_cases: <list, len=3>
    input: <string, len=14> "..."
    output: <int> 17
    testtype: <string, len=5> "..."
  private_test_cases: <list, len=27>
    input: <string, len=165> "..."
    output: <int> 436672704
    testtype: <string, len=5> "..."
  metadata:

================================================================================

Dataset: apps
Split: test
File: apps/test.jsonl
--------------------------------------------------------------------------------
JSON Structure (recursive, first 50 chars of strings):

  id: <int> 0
  question: <string, len=1293> "..."
  solutions: <list, len=25>
    [0]: <string, len=533> "..."
  input_output:
    inputs: <list, len=565>
      [0]: <string, len=9> "..."
    outputs: <list, len=565>
      [0]: <int> 4
  difficulty: <string, len=9> "..."
  url: <string, len=48> "..."
  starter_code: <string, len=0> ""

================================================================================

Dataset: codecontests
Split: test
File: codecontests/test.jsonl
--------------------------------------------------------------------------------
JSON Structure (recursive, first 50 chars of strings):

  name: <string, len=31> "..."
  description: <string, len=1350> "..."
  public_tests:
    input: <list, len=1>
      [0]: <string, len=19> "..."
    output: <list, len=1>
      [0]: <string, len=11> "..."
  private_tests:
    input:
      []
    output:
      []
  generated_tests:
    input: <list, len=200>
      [0]: <string, len=19> "..."
    output: <list, len=200>
      [0]: <string, len=10> "..."
  source: <int> 2
  difficulty: <int> 7
  solutions:
    language: <list, len=155>
      [0]: <int> 2
    solution: <list, len=155>
      [0]: <string, len=1083> "..."
  incorrect_solutions:
    language: <list, len=103>
      [0]: <int> 2
    solution: <list, len=103>
      [0]: <string, len=653> "..."
  cf_contest_id: <int> 1575
  cf_index: <string, len=1> "..."
  cf_points: <float> 0.0
  cf_rating: <int> 1100
  cf_tags: <list, len=3>
    [0]: <string, len=15> "..."
  is_description_translated: <bool> False
  untranslated_description: <string, len=0> ""
  time_limit:
    seconds: <int> 2
    nanos: <int> 0
  memory_limit_bytes: <int> 512000000
  input_file: <string, len=0> ""
  output_file: <string, len=0> ""

================================================================================

Dataset: humaneval
Split: test
File: humaneval/test.jsonl
--------------------------------------------------------------------------------
JSON Structure (recursive, first 50 chars of strings):

  task_id: <string, len=11> "..."
  prompt: <string, len=348> "..."
  canonical_solution: <string, len=252> "..."
  test: <string, len=531> "..."
  entry_point: <string, len=18> "..."

================================================================================

Dataset: mbpp
Split: test
File: mbpp/test.jsonl
--------------------------------------------------------------------------------
JSON Structure (recursive, first 50 chars of strings):

  source_file: <string, len=41> "..."
  task_id: <int> 11
  prompt: <string, len=97> "..."
  code: <string, len=269> "..."
  test_imports:
    []
  test_list: <list, len=3>
    [0]: <string, len=39> "..."

================================================================================

Dataset: usaco
Split: test
File: usaco/usaco30.jsonl
--------------------------------------------------------------------------------
JSON Structure (recursive, first 50 chars of strings):
{
    "name": <string, len=15> "...",
    "problem_link": <string, len=15> "...",
    "test_data_link": <string, len=15> "...",
    "solution_link": <string, len=15> "...",
    "contest_link": <string, len=15> "...",
    "inner_contest_link": <string, len=15> "...",
    "problem_level": <string, len=15> "platinum",
    "cp_id": <string, len=15> "1333",
    "problem_id": <string, len=15> "1333_platinum_goo
    "description": <string, len=15> "...",
    "num_tests": <int> 21,
    "solution": <string, len=15> "..."
    "runtime_limit_sentences": <list, len=15> [],
    "memory_limit_sentences": <list, len=15> [],
    "runtime_limit": <int> 2,
    "memory_limit": <int> 256,
    "samples": <list, len=15> [
        {
            "input": <string, len=15> "6\n1 1\n3 5\n4",
            "output": <string, len=15> "1\n5\n7\n10\n",
            "explanation": <string, len=15> ""
        }
    ],
    "description_no_samples": <string, len=15> "\nFor"
    "num_samples": <int> 1,
    "solution_python3": <string, len=15> "\ndef solve
    "solution_english": <string, len=15> "(Analysis b
    "golden_test_cases": <list, len=15> [
        {
            "input": <string, len=15> "6\n1 1\n3 5\n4",
            "output": <string, len=15> "1\n5\n7\n10\n"
        }
    ]
}

================================================================================

Dataset: repoexec
Split: full
File: repoexec/full.jsonl
--------------------------------------------------------------------------------
JSON Structure (recursive, first 50 chars of strings):
{
    "id": <string, len=15> "the unique id of a problem",
    "project": <string, len=15> "project name used to extract the data instance",
    "module": <string, len=15> "the module name (file) in the project used to extract the data instance",
    "entry_point": <string, len=15> "target function name",
    "solution": <string, len=15> "the gold solution of the problem",
    "prompt": <string, len=15> "input prompt to LLMs",
    "target_function_prompt": <string, len=15> "target function signature and docstring",
    "function_signature": <string, len=15> "target function signature",
    "docstring": <string, len=15> "cleaned docstring",
    "original_docstring": <string, len=15> "raw docstring",
    "docstring_tokens": <list, len=15> "list of docstring tokens",
    "cross_context": <bool> "dependencies from cross file or not",
    "isContained": <bool> "end function or function is called by other functions",
    "check": <string, len=15> "code used to test the generated function",
    "test_list": <list, len=15> "list of unit tests",
    "coverage": <float> "coverage percentage"
}