# TCG: Test-Driven Code Generation

TCG combines diverse test generation, cross-validation and test selection, test-guided code generation, and iterative repair. The implementation is in [`src/final_method_v4/`](src/final_method_v4/), with prompts in [`src/prompts/prompts.py`](src/prompts/prompts.py).

## Setup

Use Python 3.10 or later on Linux. Run the following commands from this directory:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.template .env
```

Set `BASE_URL`, `API_KEY`, and `MODEL_NAME` in `.env` for an OpenAI-compatible Chat Completions endpoint. The model name must match the identifier accepted by that endpoint. Proxy settings are optional.

Prepare a local JSONL input file in the format expected by the corresponding loader in [`src/dataset_preprocess.py`](src/dataset_preprocess.py). Repository-level tasks also require their benchmark-specific environments and resources.

## Run TCG

Set `DATASET_CONFIGS` in [`run.py`](run.py) to your local input paths and dataset types, then run:

```bash
python run.py
```

The launcher uses `final_method_v4`. Its listed input paths are local examples and can be changed to the files you prepared.

To select an explicit output directory for a single run, load the same environment variables and invoke the entry point directly:

```bash
set -a
source .env
set +a
python src/main.py \
  --dataset_path datasets/apps/apps100.jsonl \
  --dataset_type apps \
  --model_name "$MODEL_NAME" \
  --method final_method_v4 \
  --temperature 0 \
  --top_p 0.95 \
  --max_tokens 8192 \
  --eval_worker_num 32 \
  --max_iterations 5 \
  --unit_test_num 25 \
  --property_test_num 25 \
  --output_dir runs/apps/run1
```

Replace the input path and dataset type as needed. Use a separate output directory for each independent run.

The core method uses temperature `0.8` for test generation and `0` for code generation and repair. For Claude model identifiers, it omits the temperature parameter and uses the provider's default. These phase-specific settings take precedence over `--temperature`. The default repair budget is five iterations. `--unit_test_num` and `--property_test_num` specify candidate generation counts, each defaulting to 25; the number of selected tests is determined by cross-validation scores and Otsu thresholding.

## Outputs

Without `--output_dir`, outputs are written to `src/output/<model_name>/<input_file_stem>/`, with slashes in the model name replaced by underscores. The output directory contains `final_dataset.jsonl`; its `final_method_v4/` subdirectory contains generated tests, selection results, repair records, final evaluation results, and `metrics.json`. The metrics file reports `pass_at_1` and `avg_pass_ratio` on the `[0, 1]` scale.
