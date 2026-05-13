#!/bin/bash

set -euo pipefail

nproc_per_node=8

# Set environment variables
export NCCL_P2P_DISABLE=1
export NCCL_DEBUG=INFO
export CUDA_VISIBLE_DEVICES=0,1,2,3,4,5,6,7
# export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

# API key must be explicitly set (for judge model calls)
: "${API_KEY:=${UX_TRAIN_API_KEY:-${API_KEY:-}}}"
if [ -z "$API_KEY" ]; then
    echo "❌ Error: API_KEY environment variable not set"
    echo "Please set it with: export API_KEY=your_key_here"
    exit 1
fi

# Check API_KEY
if [ "$API_KEY" = "your_api_key_here" ]; then
    echo "❌ Error: API_KEY environment variable not set"
    echo "Please set it with: export API_KEY=your_key_here"
    exit 1
fi

if [ -n "${API_KEY// /}" ] && [ ${#API_KEY} -lt 10 ]; then
    echo "⚠️  Warning: API_KEY looks short (${#API_KEY} chars). Please double-check your key format."
fi

# Path configuration (can be overridden by environment variables)
PROJECT_ROOT="${UX_TRAIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
MODEL_PATH="${UX_TRAIN_MODEL_PATH:-${MODEL_PATH:-"${PROJECT_ROOT}/checkpoint/sft_coder"}}"
MODEL_NAME=$(basename "$MODEL_PATH")
# GRPO Coder:
TRAIN_DATA="${UX_TRAIN_TRAIN_DATA:-${TRAIN_DATA:-"${PROJECT_ROOT}/train_data/rl_coder_train.parquet"}}"
DEV_DATA="${UX_TRAIN_DEV_DATA:-${DEV_DATA:-"${PROJECT_ROOT}/train_data/rl_coder_dev.parquet"}}"

# GRPO Coder specific paths
OUTPUT_DIR="${UX_TRAIN_OUTPUT_DIR:-${OUTPUT_DIR:-"${PROJECT_ROOT}/checkpoint/rl_coder"}}"
REWARD_FN_PATH="${UX_TRAIN_REWARD_FN:-${REWARD_FN_PATH:-"${PROJECT_ROOT}/ux_train/rl_coder/reward_fn_batch.py"}}"

# Export OUTPUT_DIR for reward function to use
export REWARD_OUTPUT_DIR="$OUTPUT_DIR"
REWARD_OUTPUT_DIR_NAME="${OUTPUT_DIR}/reward_fn_batch"
export REWARD_OUTPUT_DIR="${UX_TRAIN_REWARD_OUTPUT_DIR:-${REWARD_OUTPUT_DIR:-${REWARD_OUTPUT_DIR_NAME}}}"
mkdir -p "$REWARD_OUTPUT_DIR"

# Ensure render endpoints can be overridden consistently
export UX_RENDER_WS_URL="${UX_RENDER_WS_URL:-${UX_TRAIN_WS_URL:-ws://localhost:8765}}"
export UX_RENDER_APP_URL="${UX_RENDER_APP_URL:-${UX_TRAIN_APP_URL:-http://localhost:5173}}"

mkdir -p "$OUTPUT_DIR"

ROLLOUT_DUMP_DIR="${OUTPUT_DIR}/rollout_jsonl/train"
VAL_DUMP_DIR="${OUTPUT_DIR}/rollout_jsonl/val"
mkdir -p "$ROLLOUT_DUMP_DIR" "$VAL_DUMP_DIR"

# Log directory for GRPO Coder
LOG_DIR="${UX_TRAIN_LOG_DIR:-${LOG_DIR:-"${PROJECT_ROOT}/log/rl_rl_coder/${MODEL_NAME}"}}"
mkdir -p "$LOG_DIR"

# Generate log file name using current timestamp
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
LOG_FILE="${LOG_DIR}/grpo_training_${TIMESTAMP}.log"

echo "Starting GRPO training with GRPO Coder Reward (4 Dimensions), logs will be saved to: $LOG_FILE"

echo "=== Starting UX Generation GRPO Training (GRPO Coder - 4 Dimensions) ==="
echo "GPUs: $nproc_per_node"
echo "Model Path: $MODEL_PATH"
echo "Train Data: $TRAIN_DATA"
echo "Dev Data: $DEV_DATA"
echo "Output Directory: $OUTPUT_DIR"
echo "Reward Function: $REWARD_FN_PATH (GRPO Coder - 4 Dimensions)"
echo "Dimensions: functional_equivalence (0.35), feature_completeness (0.35),"
echo "            implementation_correctness (0.15), task_alignment (0.15)"
echo "Project root: $PROJECT_ROOT"

# Check if files exist
if [ ! -f "$TRAIN_DATA" ]; then
    echo "❌ Training data not found: $TRAIN_DATA"
    echo "Please run the data processing script first:"
    echo "  python3 ${PROJECT_ROOT}/data/rl_data/rl_data_process_ux.py"
    exit 1
fi

if [ ! -d "$MODEL_PATH" ]; then
    echo "❌ Model path not found: $MODEL_PATH"
    exit 1
fi

if [ ! -f "$DEV_DATA" ]; then
    echo "❌ Validation data not found: $DEV_DATA"
    exit 1
fi

if [ ! -f "$REWARD_FN_PATH" ]; then
    echo "❌ Reward function file not found: $REWARD_FN_PATH"
    exit 1
fi

{
  echo "GPUs: $nproc_per_node"
  echo "Model Path: $MODEL_PATH"
  echo "Train Data: $TRAIN_DATA"
  echo "Validate Data: $DEV_DATA"
  echo "Output Directory: $OUTPUT_DIR"
  echo "Reward Function: $REWARD_FN_PATH (GRPO Coder - 4 Dimensions)"
  echo "API_KEY: ${API_KEY:0:10}..." # Show first 10 chars only
  echo "✅ All file checks passed, starting GRPO training with GRPO Coder reward (4 dimensions)..."

  python3 -m verl.trainer.main_ppo \
    algorithm.adv_estimator=grpo \
    data.train_files="$TRAIN_DATA" \
    data.val_files="$DEV_DATA" \
    data.train_batch_size=32 \
    data.max_prompt_length=8192 \
    data.max_response_length=8192 \
    data.filter_overlong_prompts=True \
    data.truncation='error' \
    actor_rollout_ref.model.path="$MODEL_PATH" \
    actor_rollout_ref.rollout.enable_chunked_prefill=False \
    actor_rollout_ref.actor.optim.lr=1e-6 \
    actor_rollout_ref.model.use_remove_padding=True \
    actor_rollout_ref.actor.ppo_mini_batch_size=32 \
    actor_rollout_ref.actor.ppo_micro_batch_size_per_gpu=4 \
    actor_rollout_ref.actor.use_kl_loss=True \
    actor_rollout_ref.actor.kl_loss_coef=0.001 \
    actor_rollout_ref.actor.kl_loss_type=low_var_kl \
    actor_rollout_ref.actor.entropy_coeff=0 \
    actor_rollout_ref.model.enable_gradient_checkpointing=True \
    actor_rollout_ref.actor.fsdp_config.param_offload=False \
    actor_rollout_ref.actor.fsdp_config.optimizer_offload=False \
    actor_rollout_ref.rollout.log_prob_micro_batch_size_per_gpu=1 \
    actor_rollout_ref.rollout.tensor_model_parallel_size=2 \
    actor_rollout_ref.rollout.name=vllm \
    actor_rollout_ref.rollout.gpu_memory_utilization=0.75 \
    actor_rollout_ref.actor.optim.lr_warmup_steps_ratio=0.001 \
    actor_rollout_ref.rollout.n=4 \
    actor_rollout_ref.ref.log_prob_micro_batch_size_per_gpu=1 \
    actor_rollout_ref.ref.fsdp_config.param_offload=True \
    algorithm.use_kl_in_reward=False \
    custom_reward_function.path="$REWARD_FN_PATH" \
    custom_reward_function.name="compute_score_batch" \
    reward_model.use_reward_loop=False \
    reward_model.reward_manager=batch \
    trainer.critic_warmup=0 \
    trainer.logger=['console','wandb','tensorboard'] \
    trainer.project_name='ux_generation_grpo_rl_coder' \
    trainer.experiment_name="${MODEL_NAME}_ux_grpo_rl_coder" \
    trainer.n_gpus_per_node=8 \
    trainer.nnodes=1 \
    trainer.save_freq=70 \
    trainer.test_freq=500 \
    trainer.total_epochs=3 \
    trainer.rollout_data_dir="$ROLLOUT_DUMP_DIR" \
    trainer.validation_data_dir="$VAL_DUMP_DIR" \
    trainer.default_local_dir="$OUTPUT_DIR" \
    "$@"

  RET=$?
  if [ $RET -eq 0 ]; then
    echo "✅ GRPO training with GRPO Coder (4 Dimensions) completed, checkpoints saved to: $OUTPUT_DIR"
    echo "Latest checkpoints:"
    ls -1t "$OUTPUT_DIR" | head -5
    echo ""
    echo "GRPO training successful!"
  else
    echo "❌ GRPO training failed"
  fi
} 2>&1 | tee -a "$LOG_FILE"
