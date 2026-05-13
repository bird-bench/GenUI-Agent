# UX-Train: SFT & GRPO Training for UX Code Generation

Training scripts for supervised fine-tuning (SFT) and Group Relative Policy Optimization (GRPO) of code generation models for the UX agent pipeline.

## Directory Structure

```
ux_train/
├── sft_coder/                      # SFT for code generation models (train_data/sft_coder_train|sft_coder_dev)
│   └── sft_qwen2.5_coder_7b.sh   # Qwen2.5-Coder-7B  (GPU 0-3)
│
├── sft_tool/                       # SFT for tool-use models (train_data/sft_tool_train|sft_tool_dev)
│   └── sft_qwen2.5_7b.sh         # Qwen2.5-Coder-7B  (GPU 4-7)
│
└── rl_coder/                     # GRPO reinforcement learning
    ├── grpo_ux.sh                  # Full training launch script (8 GPUs)
    ├── reward_fn_batch.py          # Reward function (API-based LLM judge)
    ├── call_api.py                 # API wrapper for reward calls
    ├── prompt.py                   # Prompt templates for LLM judge
    └── code_exec/                  # Code execution & validation
```

## SFT Training

Supervised fine-tuning using [verl](https://github.com/volcengine/verl)'s FSDP SFT trainer.

### Environment Variables

Common environment variables used by training scripts:

- `UX_TRAIN_ROOT`: Project root (default inferred from script location).
- `UX_TRAIN_MODEL_PATH`: Base model path for SFT / GRPO.
- `UX_TRAIN_TRAIN_DATA`: Training parquet file path.
- `UX_TRAIN_DEV_DATA`: Validation parquet file path.
- `UX_TRAIN_OUTPUT_DIR`: Output/checkpoint directory.
- `UX_TRAIN_LOG_DIR`: Log directory.
- `UX_TRAIN_REWARD_FN`: Path to `reward_fn_batch.py` (GRPO only).
- `UX_RENDER_WS_URL`: TSX render WebSocket URL (defaults to `ws://localhost:8765`).
- `UX_RENDER_APP_URL`: Frontend app URL (defaults to `http://localhost:5173`).
- `UX_REWARD_MODEL`: LLM judge model name for reward (defaults to `claude-4-5-haiku`).
- `UX_INFER_SRC`: Optional absolute path to `ux_infer/src` (auto-discovered when possible).
- `UX_TRAIN_REWARD_OUTPUT_DIR`: Directory for evaluator snapshot outputs (defaults to reward module temp folder).
- `UX_TRAIN_API_KEY`: Alternative alias for `API_KEY` used by GRPO launch scripts.
- `UX_TRAIN_WS_URL`: Alias for `UX_RENDER_WS_URL`.
- `UX_TRAIN_APP_URL`: Alias for `UX_RENDER_APP_URL`.

### UX Infer Integration (GPU mode)

To run the trained `CODE_MODEL` in `ux_infer`, keep the exported model name and path consistent:

```bash
# Assume training outputs in this dir
# Default GRPO output path in this repository
export CODE_MODEL_PATH="/path/to/checkpoint/rl_coder"
export CODE_MODEL="$(basename "$CODE_MODEL_PATH")"

# Optional: force system/base model name (if different from default hf_model)
export SYSTEM_MODEL="hf_model"
export BASE_MODEL="hf_model"
export SYSTEM_MODEL_PATH="/path/to/checkpoint/sft_coder/Qwen2.5-Coder-7B-Instruct"
export BASE_MODEL_PATH="$SYSTEM_MODEL_PATH"

cd ../ux_infer/run/agent/gpu
export OUTPUT_ROOT="$PWD/../../output/gpu"
bash run_eval_lite.sh
```

If your model path is not at the path above, only `CODE_MODEL_PATH` must be changed; keep `CODE_MODEL` equal to its basename unless vLLM serves with a custom `--served-model-name`.

```bash
# Optional smoke-check if service path/name are inconsistent
echo "SYSTEM_MODEL_PATH=$SYSTEM_MODEL_PATH"
echo "SYSTEM_MODEL=$SYSTEM_MODEL"
echo "CODE_MODEL_PATH=$CODE_MODEL_PATH"
echo "CODE_MODEL=$CODE_MODEL"
```

### sft_coder (Code Generation)

Trains code generation models on `train_data/sft_coder_train` (default, in
`train_data/`) and `train_data/sft_coder_dev`.

```bash
# Before running: update paths in the script
# - MODEL_PATH: path to base model
# - TRAIN_DATA / DEV_DATA: path to training parquet
# - OUTPUT_DIR: checkpoint output directory

# Train Qwen2.5-Coder-7B on GPU 0-3
bash sft_coder/sft_qwen2.5_coder_7b.sh
```

### sft_tool (Tool Use)

Trains tool-use models on `train_data/sft_tool_train` and `train_data/sft_tool_dev`
by default.

```bash
bash sft_tool/sft_qwen2.5_7b.sh
```

### SFT Configuration

| Parameter | Value | Description |
|-----------|-------|-------------|
| `nproc_per_node` | 4 | GPUs per training job |
| `micro_batch_size_per_gpu` | 2 | Per-GPU micro batch |
| `train_batch_size` | 32 | Global batch size |
| `max_length` | 20000 | Max sequence length |
| `total_epochs` | 2 | Training epochs |
| `lr` | 2e-5 | Learning rate |
| `save_freq` | 55 | Checkpoint save interval (steps) |

## GRPO Training

Group Relative Policy Optimization using verl. Trains the code generation model with reward-guided RL after SFT.

### Reward Function

The reward function (`reward_fn_batch.py`) uses an API-based LLM judge that evaluates generated code across multiple dimensions, comparing predicted TSX output against ground-truth references.

### Running GRPO

```bash
# 1. Set API key (needed for reward model API calls)
export API_KEY="your-api-key"

# 2. Update paths in the script
# - MODEL_PATH: path to SFT checkpoint
# - TRAIN_DATA / DEV_DATA: path to RL training parquet
# - REWARD_FN_PATH: path to reward function script

# Full training (8 GPUs)
bash rl_coder/grpo_ux.sh
```

### GRPO Configuration

| Parameter | Value | Description |
|-----------|-------|-------------|
| `nproc_per_node` | 8 | GPUs (all 8 for RL) |
| `rollout.n` | 4 | Rollout samples per prompt |
| `rollout.temperature` | 0.7 | Sampling temperature |
| `trainer.total_epochs` | 3 | RL training epochs |
| `optim.lr` | 1e-6 | Learning rate |

### GRPO Directory Layout

```
rl_coder/
├── grpo_ux.sh                      # Full training launch script
├── reward_fn_batch.py              # Reward function (API-based LLM judge)
├── call_api.py                     # API wrapper for reward calls
├── prompt.py                       # Prompt templates for LLM judge
└── code_exec/                      # Code execution & validation
    ├── code_checker.py             # TSX code syntax checking
    ├── code_checker_batch.py       # Batch version
    ├── tsx_executor.py             # TSX execution engine
    └── tsx_executor_batch.py       # Batch version
```

## Dependencies

- Python 3.10+
- [verl](https://github.com/volcengine/verl) (Volcano Engine RL for LLMs)
- PyTorch with CUDA
- `transformers`, `datasets`, `peft`, `accelerate`
- For GRPO reward: Cloud API access (`API_KEY`)

## Training Pipeline

```
Base Model (e.g., Qwen2.5-Coder-7B-Instruct)
    │
    ▼
[ SFT ] ── sft_coder/ ── fine-tune on train_data/sft_coder_train
    │
    ▼
SFT Checkpoint
    │
    ▼
[ GRPO ] ── rl_coder/ ── RL with reward-guided optimization
    │
    ▼
RL Checkpoint ── deploy to ux_infer for evaluation
```

## Code Structure

```
ux_train/
├── sft_coder/
│   └── sft_qwen2.5_coder_7b.sh
├── sft_tool/
│   └── sft_qwen2.5_7b.sh
└── rl_coder/
    ├── grpo_ux.sh
    ├── reward_fn_batch.py
    ├── call_api.py
    ├── prompt.py
    └── code_exec/
        ├── __init__.py
        ├── code_checker.py
        ├── code_checker_batch.py
        ├── tsx_executor.py
        └── tsx_executor_batch.py
```
