# UX-Bench: End-to-End Evaluation Pipeline for UX Agents

A 9-step evaluation pipeline for benchmarking AI agents on UI/UX tasks. Supports two inference modes: **API** (Cloud API) and **GPU** (local vLLM).

## Directory Structure

```
ux_infer/
├── bench/                          # Benchmark datasets
│   ├── dataset/                    # lite (JSONL)
│   └── databases/                  # Domain database
├── prompt/                         # System & user prompt templates
├── src/
│   ├── agent/{api,gpu}/            # Thought-Action-Observation agents
│   ├── evaluation/                 # Action tool-calling evaluation
│   ├── pre_process/                # Data joining & preprocessing
│   └── show_ui/                    # TSX gen, rendering, playwright, user sim
├── utils/                          # API wrappers (Cloud API, vLLM/OpenAI)
└── run/agent/
    ├── api/                        # API mode scripts (Cloud API)
    │   ├── config.sh               # Model & param configuration
    │   ├── eval_pipeline.sh        # 9-step pipeline
    │   ├── run_all.sh              # Run the lite dataset
    │   ├── run_eval_lite.sh
    │   └── run_lite_batch.sh       # Batch eval across multiple models
    └── gpu/                        # GPU mode scripts (vLLM)
        ├── config.sh
        ├── eval_pipeline.sh
        ├── run_all.sh
        ├── run_eval_lite.sh
        └── deploy/                 # vLLM server deployment scripts
```

## GenUI Agent Architecture

The evaluation pipeline operates a **GenUI Agent** composed of two specialized sub-agents:

```
                         GenUI Agent
                ┌────────────┴────────────┐
           Tool Agent                 GUI-Coder
      (tool-use reasoning)       (UI code generation)
                │                         │
   ┌────────────┤                ┌────────┤
   │ Pre-Agent TAO (Step 1)      │ Reflection UI (Step 2)
   │ Observation   (Step 1)      │ TSX Generation (Step 3)
   │ Post-Agent TAO (Step 8)     │
   └─────────────────────────────┘
```

- **Tool Agent** (`SYSTEM_MODEL` / `BASE_MODEL`): Handles multi-turn Thought-Action-Observation (TAO) reasoning. It queries domain databases, gathers information via tool calls, and finally executes action tools to complete the user's task. Used in Steps 1 and 8.
- **GUI-Coder** (`CODE_MODEL`): Generates interactive UI code. It first reflects on the information gathered by the Tool Agent (Step 2), then produces a React/TSX component using Material UI for the user to provide feedback (Step 3). Used in Steps 2 and 3.

In **API mode**, both sub-agents default to the same policy model (e.g., `CLAUDE_SONNET_4_5`). In **GPU mode**, they can be separate models — typically an SFT model for the Tool Agent and an RL-trained code model for the GUI-Coder.

## Pipeline Overview

```
Step 1: Pre-Agent TAO         [Tool Agent]   Thought → Action → Observation, multi-turn
Step 2: Reflection UI         [GUI-Coder]    Reflect on gathered info for UI planning
Step 3: TSX Generation        [GUI-Coder]    Generate React/TSX component code
Step 4: TSX Rendering         [dynamic-ux]   Render components, capture screenshots
Step 5: Playwright Generation [User Model]   Generate user interaction test scripts
Step 6: User Simulation       [dynamic-ux]   Execute interactions on rendered UI
Step 7: Post-Agent Preprocess [processing]   Prepare data for post-agent reasoning
Step 8: Post-Agent TAO        [Tool Agent]   Final reasoning after user feedback
Step 9: Evaluation            [metrics]      Action tool-calling evaluation
```

## Quick Start

### API Mode (Cloud API)

No local GPU needed. All inference via Cloud API.

```bash
# 1. Set API key
export API_KEY="your-api-key"

# 2. Edit model config (optional)
vi run/agent/api/config.sh
# POLICY_MODEL="CLAUDE_SONNET_4_5"  (options: CLAUDE_OPUS_4_6, DEEPSEEK_R1, GLM_4_7, KIMI_K2, ...)

# 3. Run evaluation
cd run/agent/api
./run_eval_lite.sh          # Single dataset
./run_all.sh                # Run the lite dataset
./run_lite_batch.sh         # Batch: multiple models on lite dataset
```

### GPU Mode (vLLM)

Uses locally deployed models via vLLM. Requires GPU.

```bash
# 1. Edit model paths in config
vi run/agent/gpu/config.sh
# SYSTEM_MODEL_PATH="/path/to/your/sft_model"
# CODE_MODEL_PATH="/path/to/your/rl_code_model"

# 2. Run evaluation (models are deployed/stopped automatically)
cd run/agent/gpu
./run_eval_lite.sh
./run_all.sh
```

The GPU pipeline automatically starts and stops vLLM servers for each model as needed.

### Prerequisites

Both modes require the [dynamic-ux](../dynamic-ux) service running for Steps 4 & 6 (TSX rendering and user simulation).

```bash
# 1. Install dynamic-ux dependencies (first time only)
cd dynamic-ux
yarn install
pip install -r packages/live-app-server/requirements.txt

# 2. Terminal 1: WebSocket server
cd dynamic-ux/packages/live-app-server && python3 websocket_server.py

# 3. Terminal 2: Frontend app
cd dynamic-ux/packages/live-app-server && yarn dev
```

The WebSocket server listens on `ws://localhost:8765` and the frontend app runs at `http://localhost:5173`.

## Configuration

All configuration is in `run/agent/{api,gpu}/config.sh`. Key parameters:

| Parameter | API Default | GPU Default | Description |
|-----------|------------|-------------|-------------|
| `MAX_TURNS` | 5 | 5 | TAO conversation turns |
| `NUM_THREADS_SYSTEM` | 32 | 32 | Concurrency for agent steps |
| `THREADS_PLAYWRIGHT` | 128 | 128 | Concurrency for playwright gen |
| `TP_SIZE` | - | 4 | Tensor parallelism (GPU only) |
| `BATCH_SIZE` | - | 128 | Inference batch size (GPU only) |

## Output Structure

```
output/{api,gpu}/{dataset}/{model_name}/
├── pre_agent/              # TAO results per turn
├── ui_generation/          # TSX code + rendered screenshots
├── ui_interaction/         # Playwright scripts + user sim screenshots
├── post_agent/             # Post-agent TAO results
└── evaluation/             # Final metrics
```

## Supported Models

**API mode** (via Cloud API):
- Claude: `CLAUDE_OPUS_4_6`, `CLAUDE_SONNET_4_5`, `CLAUDE_4_5_HAIKU`
- Others: `QWEN3_CODER_480B`, `DEEPSEEK_R1`, `GLM_4_7`, `KIMI_K2`

**GPU mode** (via vLLM):
- Any HuggingFace-compatible model (e.g., Qwen2.5-Coder-7B-Instruct, custom SFT/RL checkpoints)

## Evaluation Results

End-to-end action tool-calling accuracy across the lite split. A sample passes when the predicted tool name matches exactly and argument mismatches ≤ 1. Higher is better.

### Main Results

User Model is fixed to **Claude 4.5 Haiku** for all runs.

| Model                       | Lite (300) |
|-----------------------------|-----------|
| **GenUI-Agent (Ours)**         | **43.3%** |
| Claude Opus 4.6             | 38.3%     |
| Qwen3 Coder 480B            | 38.3%     |
| Kimi K2                     | 33.3%     |
| Claude Sonnet 4.5            | 29.3%     |
| Deepseek R1                  | 26.0%     |
| Qwen2.5-7B            | 1.0%      |


### Training Ablation

Tool Model: **Tool Agent** (SFT Qwen2.5-7B-Instruct on tool-use data). User Model: **Claude 4.5 Haiku**. Code Model: trained on Qwen2.5-Coder-7B-Instruct.

| Code Model                        | Lite (300) |
|------------------------------------|-----------|
| **GenUI-Agent (Ours)**               | **43.3%** |
| Qwen2.5-7B Agent (RL)              | 32.3%     |
| Qwen2.5-7B Agent (SFT)   | 24.0%     |
| Qwen2.5-7B Agent  | 4.3%      |




## Dependencies

- [dynamic-ux](../dynamic-ux) — WebSocket server + frontend app for TSX rendering & user simulation
- Python 3.10+
- `playwright` (with browsers installed: `playwright install`)
- `requests`, `tqdm`, `websockets`, `aiofiles`
- For GPU mode: `vllm`, `torch`, CUDA-compatible GPUs
- For API mode: Cloud API access (`API_KEY`)

## Code Structure

```
ux_infer/
├── bench/
│   ├── dataset/
│   │   ├── lite.jsonl
│   └── databases/
│       └── databases_values.jsonl
├── prompt/
│   ├── system_prompt_api.py
│   ├── system_prompt_gpu.py
│   ├── user_prompt_api.py
│   └── rollout.py
├── src/
│   ├── agent/
│   │   ├── api/
│   │   │   ├── thought_action.py
│   │   │   ├── observation.py
│   │   │   ├── reflection_ui.py
│   │   │   ├── post_agent_preprocess.py
│   │   │   ├── thought_action_post.py
│   │   │   └── remove_low_quality.py
│   │   └── gpu/
│   │       ├── thought_action.py
│   │       ├── observation.py
│   │       ├── reflection_ui.py
│   │       └── thought_action_post.py
│   ├── show_ui/
│   │   ├── api/
│   │   │   ├── tsx_gen.py
│   │   │   └── playwright_gen_local.py
│   │   ├── gpu/
│   │   │   └── tsx_gen.py
│   │   ├── tsx_render.py
│   │   └── user_sim_exec_static.py
│   ├── evaluation/
│   │   └── action_tool_em.py
│   └── pre_process/
│       └── join.py
├── utils/
│   ├── cloud_api.py
│   ├── call_api.py
│   └── utils.py
└── run/agent/
    ├── api/
    │   ├── config.sh
    │   ├── eval_pipeline.sh
    │   ├── run_eval_lite.sh
    │   ├── run_all.sh
    │   └── run_lite_batch.sh
    └── gpu/
        ├── config.sh
        ├── eval_pipeline.sh
        ├── run_eval_lite.sh
        ├── run_all.sh
        └── deploy/
            ├── vllm_deployment_slm_optimized.sh
            └── vllm_deployment_code_optimized.sh
```
