# GenUI-Harness

Code for **When Interfaces Speak: Data-Aware Generative UI Harness for Active Interaction** (ICLR 2027). [[Paper]](https://arxiv.org/abs/2610.11123)

Agents still talk to users mostly in text. GenUI-Harness lets an agent build the interface a task needs from the user's request and the records it finds in the database. A **Tool Agent** retrieves information and executes the task. A **GUI Coder** turns what is still unclear into a React interface, and the user's input returns to the Tool Agent as JSON.

![GenUI-Harness overview and workflow](assets/main_figure.png)

1. **Pre-agent exploration.** The Tool Agent makes up to five read-only queries.
2. **Generated UI.** The GUI Coder reflects on what is missing and writes one React/TSX component. The user operates it in the browser and submits structured data.
3. **Post-agent execution.** The Tool Agent makes up to five more queries, then emits one terminal action.

## Key findings

All results are on UI-Tau Bench: 10 domain databases, with a Lite split (300 tasks) and a Full split (1,000 tasks). A run succeeds only if the final database state exactly matches the reference (state exact match). Pass@3 counts a task as solved if at least one of three runs succeeds; Avg@3 averages over the three runs.

- **Generated UI beats text for most models.** GenUI-Harness has the best Pass@3 on seven of nine backbones and is 4.48 points above smolagents on average (95% CI 2.37 to 6.59).
- **It takes fewer turns.** Successful episodes use 36–43% fewer agent turns than the text harnesses.
- **A small model can learn it.** Training takes a 4B model from 9.33% to 58.00% Pass@3, above every model in the table below.
- **Auditing the reward pays off.** Two rounds of Reward Auditor raise Avg@3 from 30.67% with direct RL to 36.00%.
- **People need fewer rounds.** In a reviewer survey on 100 tasks with usable interfaces, dialogue drops from 3.4 to 1.2 rounds.

## Results

### Lite split, four harnesses

Pass@3 / Avg@3 (%), three runs, temperature 0.7. Bold marks the best result in each row.

| Model | GenUI-Harness | smolagents | mini-swe-agent | Pi |
|---|---:|---:|---:|---:|
| Qwen3.5-4B | 9.33 / 3.22 | 10.67 / 3.90 | 11.67 / 4.11 | **13.67** / **5.00** |
| Qwen3.6-27B | **54.33** / **32.44** | 51.67 / 30.20 | 43.33 / 27.67 | 43.33 / 28.00 |
| Qwen3.6-35B-A3B | **47.33** / **26.89** | 43.67 / 25.90 | 36.33 / 20.11 | 38.00 / 21.78 |
| gpt-oss-120b | 47.67 / **28.22** | 30.00 / 14.10 | **50.00** / **28.22** | 40.33 / 23.11 |
| DeepSeek V4 Flash | **49.67** / **30.22** | 49.33 / 29.70 | 42.00 / 27.22 | 40.67 / 25.78 |
| Qwen3.5-397B-A17B | **56.00** / **33.67** | 48.33 / 32.90 | 43.33 / 28.22 | 42.33 / 27.89 |
| GPT-5.4 | **40.00** / **25.22** | 35.67 / 18.90 | 35.67 / 23.00 | 35.67 / 22.11 |
| Claude Sonnet 4.6 | **51.33** / **35.67** | 48.00 / 31.30 | 47.67 / 33.56 | 40.67 / 28.44 |
| Claude Opus 5 | **46.67** / **31.56** | 44.67 / 28.20 | 40.00 / 28.00 | 43.33 / 28.67 |

**GenUI-4B**, our Qwen3.5-4B trained with SFT and RL, reaches **58.00 / 36.00**.

<p align="center"><img src="assets/harness_efficiency.png" width="48%" alt="Avg@3 against agent turns on Lite"> <img src="assets/reward_auditing_progression.png" width="48%" alt="Avg@3 across GUI Coder training stages on Lite"></p>

<p align="center"><em>Left: Avg@3 against agent turns. Right: Avg@3 (%) across GUI Coder training stages.</em></p>

### GUI-Coder with other models

Avg@3 (%) on Lite when only the code-generation stage is replaced with our trained GUI-Coder.

| Model | Original | + GUI-Coder |
|---|---:|---:|
| Qwen3.6-35B-A3B | 26.89 | **29.33** (+2.44) |
| DeepSeek V4 Flash | 30.22 | **38.67** (+8.45) |
| GPT-5.4 | 25.22 | **30.00** (+4.78) |
| Claude Sonnet 4.6 | 35.67 | **42.33** (+6.66) |
| Claude Opus 5 | 31.56 | **40.33** (+8.77) |

<details>
<summary><b>Full split (1,000 tasks, one run)</b></summary>

Success rate (%), open-weight models. GenUI-4B reaches **40.90**.

| Model | GenUI-Harness | smolagents | mini-swe-agent | Pi |
|---|---:|---:|---:|---:|
| Qwen3.5-4B | 4.10 | 3.80 | 4.70 | **5.30** |
| Qwen3.6-27B | **37.50** | 34.50 | 21.00 | 27.00 |
| Qwen3.6-35B-A3B | **35.30** | 27.10 | 24.50 | 21.90 |
| gpt-oss-120b | **32.20** | 14.50 | 30.00 | 25.50 |
| DeepSeek V4 Flash | **33.00** | 31.80 | 29.40 | 28.80 |
| Qwen3.5-397B-A17B | **37.70** | 36.80 | 28.00 | 29.70 |

</details>

## What is in this repository

```text
ux_infer/            Inference pipeline, prompts, runner, and evaluator
dynamic-ux/          Dynamic UX: TSX runtime and WebSocket server that render interfaces
```

This release contains the code. The UI-Tau Bench data is under review and will be released in stages.

The text-harness baselines, the training and Reward Auditor code, and the GenUI-4B checkpoints are not included.

## Setup

Python 3.10+, Node.js 22+, and Yarn 4.9.1.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r ux_infer/requirements.txt
python -m playwright install chromium

cd dynamic-ux
corepack enable
yarn install --immutable
yarn build
cd ..
```

Start Dynamic UX in two terminals:

```bash
# Terminal 1, with .venv active
python dynamic-ux/packages/live-app-server/websocket_server.py
```

```bash
# Terminal 2
cd dynamic-ux && yarn workspace live-app-server dev
```

They listen on `ws://localhost:8765` and `http://localhost:5173`. Keep both local: tool implementations and generated interaction scripts run as code.

## Run inference

Each role needs an OpenAI-compatible endpoint. `OPENAI_BASE_URL` and `OPENAI_API_KEY` work as shared fallbacks.

```bash
export TOOL_MODEL="your-tool-model"  TOOL_BASE_URL="http://localhost:8081/v1"  TOOL_API_KEY="local"
export CODE_MODEL="your-gui-coder"   CODE_BASE_URL="http://localhost:8082/v1"  CODE_API_KEY="local"
export USER_BASE_URL="http://localhost:8083/v1"  USER_API_KEY="local"   # serves DeepSeek-V4-Flash-0731

python ux_infer/run_inference.py --output output/my_run --threads 8
python ux_infer/evaluate.py output/my_run
```

The benchmark data is not in this release yet; see [Data format](#data-format) for the files these commands read. Start with `--limit 5 --runs 1` to test the setup. `--check-inputs` loads the data without calling a model.

`run_1` to `run_3` in the output directory hold every intermediate step, the screenshots, and `proposed_actions.jsonl`. A task that fails a stage stops there, is reported as `failed_at_<stage>`, and counts as a failure.

`evaluate.py` executes each proposed action and the reference action on separate copies of the database. A run succeeds only if the two final databases are equal. It prints Pass@3 and Avg@3 and writes `state_em.jsonl` for each run.

### Evaluation settings

The defaults in [`ux_infer/config.py`](ux_infer/config.py) follow Section 6.1 and Appendix D.3 of the paper.

| Setting | Value |
|---|---|
| Runs per task | 3 |
| Query turns before / after the UI | up to 5 / up to 5 |
| Temperature, evaluated model | 0.7 |
| Temperature, user simulator | 0 (not stated in the paper) |
| Top-p | 1.0 for the user simulator; serving default for the evaluated model |
| Output budget | 32K tokens |
| Attempts | 3 to extract a structured output, 30 per request |
| Browser timeout | 60 s each for rendering and user simulation |
| User simulator | DeepSeek-V4-Flash-0731 |

For hosted closed-source models, set `TOOL_TOP_P=1.0` and `CODE_TOP_P=1.0` as in the paper.

### Data format

The runner and the evaluator read three files from `data/lite100/`, or from the directory given with `--data`.

| File | Content |
|---|---|
| `tasks.jsonl` | `task_id`, `user_task`, `domain`, `user_id`, `ambiguity_degree` (2 moderate, 3 high), `query_tools` and `action_tools` as tool ids, and `gold_action` |
| `tools.jsonl` | Tool schemas and Python code. Query tools and reference actions need code; other action tools can have a schema only. |
| `databases.jsonl` | One database per domain, including its users |

`gold_action` is the user simulator's private goal and the scoring reference. The Tool Agent and the GUI Coder never see it.

### Render only

To render existing TSX without a model, pass a JSONL file with a `typescript` field:

```bash
python ux_infer/src/show_ui/tsx_render.py \
  --input components.jsonl --output-dir output/render --output-file output/render.jsonl
```

Each component must export `function Component()`. It can import `submitData` from `./api`.

## Citation

```bibtex
@inproceedings{li2027interfaces,
  title     = {When Interfaces Speak: Data-Aware Generative {UI} Harness for Active Interaction},
  author    = {Li, Xiaolong and Xu, Xiaohan and Li, Jinyang and Xu, Xinnuo and Qu, Ge and Huo, Nan and Williams, Jack and Cheng, Reynold},
  booktitle = {International Conference on Learning Representations},
  year      = {2027},
  url       = {https://arxiv.org/abs/2610.11123}
}
```

## License

- **Inference and evaluation code** (`ux_infer/`): [MIT License](ux_infer/LICENSE).
- **Dynamic UX** (`dynamic-ux/`): includes runtime utilities that are Copyright (c) 2025 Microsoft under the MIT License; see the `LICENSE` files there.
