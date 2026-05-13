#!/usr/bin/env bash

# This script deploys vLLM as a service
# OPTIMIZED VERSION: Uses 4 GPUs for faster inference

#####################################
# Configuration
#####################################
export TORCH_SYMM_MEM_DISABLE_MULTICAST=1
# Read the model path from environment variables; use default if unset.
MODEL_PATH="${SYSTEM_MODEL_PATH:-/path/to/model/Qwen2.5-7B-Instruct/hf_model}"
MODEL_NAME=$(basename "$MODEL_PATH" | sed 's/ /_/g; s/[^a-zA-Z0-9._-]/_/g')
GPU_IDS="0,1,2,3"  # Use 4 GPUs (28 attention heads / 4 = 7)
PORT=8081
HOST="0.0.0.0"
TENSOR_PARALLEL_SIZE=4  # Must divide 28 attention heads
MAX_MODEL_LEN=30000

#####################################
# Environment setup
#####################################
export CUDA_VISIBLE_DEVICES=$GPU_IDS

#####################################
# Deploy vLLM server
#####################################
echo "Starting vLLM server on $HOST:$PORT with model $MODEL_PATH"
echo "Using GPUs: $GPU_IDS"
echo "Tensor parallel size: $TENSOR_PARALLEL_SIZE"

# Launch the vLLM server
python -m vllm.entrypoints.openai.api_server \
  --model "$MODEL_PATH" \
  --host "$HOST" \
  --port "$PORT" \
  --tensor-parallel-size $TENSOR_PARALLEL_SIZE \
  --gpu-memory-utilization 0.9 \
  --max-model-len $MAX_MODEL_LEN \
  --trust-remote-code \
  --dtype auto \
  --served-model-name "$MODEL_NAME" \
  --disable-custom-all-reduce

# The server will continue running until you stop it with Ctrl+C
