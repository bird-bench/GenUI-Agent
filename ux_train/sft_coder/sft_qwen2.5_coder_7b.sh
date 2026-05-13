#!/bin/bash
# set -x

nproc_per_node=4

# Set environment variables
export CUDA_VISIBLE_DEVICES=0,1,2,3
export TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1

# Path configuration (can be overridden by environment variables)
PROJECT_ROOT="${UX_TRAIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
MODEL_PATH="${UX_TRAIN_MODEL_PATH:-${MODEL_PATH:-"/path/to/model/Qwen2.5-Coder-7B-Instruct"}}"
MODEL_NAME=$(basename "$MODEL_PATH")
TRAIN_DATA="${UX_TRAIN_TRAIN_DATA:-${TRAIN_DATA:-"${PROJECT_ROOT}/train_data/sft_coder_train"}}"
DEV_DATA="${UX_TRAIN_DEV_DATA:-${DEV_DATA:-"${PROJECT_ROOT}/train_data/sft_coder_dev"}}"
OUTPUT_DIR="${UX_TRAIN_OUTPUT_DIR:-${OUTPUT_DIR:-"${PROJECT_ROOT}/checkpoint/sft_coder"}}"
# Log directory
LOG_DIR="${UX_TRAIN_LOG_DIR:-${LOG_DIR:-"${PROJECT_ROOT}/log/sft/${MODEL_NAME}"}}"
mkdir -p "$LOG_DIR"

# Generate log file name using current timestamp
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
LOG_FILE="${LOG_DIR}/training${TIMESTAMP}.log"

echo "Starting training, logs will be saved to: $LOG_FILE"

# Create output directory
mkdir -p "$OUTPUT_DIR"

echo "=== Starting UX SFT Training ==="
echo "Number of GPUs: $nproc_per_node"
echo "Model path: $MODEL_PATH"
echo "Training data: $TRAIN_DATA"
echo "Project root: $PROJECT_ROOT"
echo "Output directory: $OUTPUT_DIR"

# Check if files exist
if [ ! -f "$TRAIN_DATA" ]; then
    echo "Training data not found: $TRAIN_DATA"
    exit 1
fi

if [ ! -d "$MODEL_PATH" ]; then
    echo "Model path not found: $MODEL_PATH"
    exit 1
fi
if [ ! -f "$DEV_DATA" ]; then
    echo "Validation data not found: $DEV_DATA"
    exit 1
fi

{
  echo "Number of GPUs: $nproc_per_node"
  echo "Model path: $MODEL_PATH"
  echo "Training data: $TRAIN_DATA"
  echo "Validation data: $DEV_DATA"
  echo "Output directory: $OUTPUT_DIR"
  echo "All file checks passed, starting SFT training..."

  python -m torch.distributed.run \
    --standalone --nnodes=1 --nproc-per-node=$nproc_per_node \
    -m verl.trainer.fsdp_sft_trainer \
    data.train_files="$TRAIN_DATA" \
    data.val_files="$DEV_DATA" \
    data.prompt_key=prompt \
    data.response_key=response \
    data.micro_batch_size_per_gpu=2 \
    data.max_length=20000 \
    data.train_batch_size=32 \
    model.partial_pretrain="$MODEL_PATH" \
    model.enable_gradient_checkpointing=true \
    trainer.default_local_dir="$OUTPUT_DIR" \
    trainer.project_name=ux_sft \
    trainer.experiment_name="${MODEL_NAME}_ux_sft" \
    trainer.total_epochs=2 \
    trainer.logger=['console','tensorboard'] \
    optim.lr=2e-5 \
    optim.weight_decay=0.01 \
    trainer.save_freq=55 \
    trainer.test_freq=25 \
    model.fsdp_config.model_dtype=bfloat16 \
    "$@"

  RET=$?
  if [ $RET -eq 0 ]; then
    echo "SFT training completed, checkpoints saved to: $OUTPUT_DIR"
    echo "Latest checkpoints:"
    ls -1t "$OUTPUT_DIR" | head -5
    echo ""
    echo "SFT training successful! You can now proceed to GRPO training."
  else
    echo "SFT training failed"
  fi
} 2>&1 | tee -a "$LOG_FILE"
