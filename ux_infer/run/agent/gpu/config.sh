#!/bin/bash
# ============================================================================
# Evaluation Configuration
# ============================================================================
# Edit this file to configure all evaluation models and parameters.
# This is the only file you usually need to modify.
# ============================================================================

# ============================================================================
# MODEL CONFIGURATION - Configure models here.
# ============================================================================

# System Model (Pre-Agent) - SFT model.
SYSTEM_MODEL="sft_tool"
SYSTEM_MODEL_PATH="/path/to/checkpoint/sft_tool"

# Base Model (Post-Agent) - usually the same as System Model.
BASE_MODEL="sft_tool"
BASE_MODEL_PATH="/path/to/checkpoint/sft_tool"

# Code Model - RL code generation model.
CODE_MODEL="rl_coder"
CODE_MODEL_PATH="/path/to/checkpoint/rl_coder"

# # Code Model - SFT code generation model.
# CODE_MODEL="sft_coder"
# CODE_MODEL_PATH="/path/to/checkpoint/sft_coder"

# User Model - user simulation model (uses API).
USER_MODEL="claude-4-5-haiku"

# ============================================================================
# PATH CONFIGURATION - usually no changes required.
# ============================================================================

# Project root (auto-detected: config.sh is at run/agent/gpu/config.sh)
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../" && pwd)"

# Output base directory
OUTPUT_ROOT="$PROJECT_ROOT/output/gpu"

# Input files
# Lite dataset is the default/supported benchmark for current workflow
INPUT_LITE="$PROJECT_ROOT/bench/dataset/lite.jsonl"


# Database path
DOMAIN_DB_PATH="$PROJECT_ROOT/bench/databases/databases_values.jsonl"

# Deployment scripts directory
DEPLOYMENT_DIR="$PROJECT_ROOT/run/agent/gpu/deploy"

# ============================================================================
# PROCESSING PARAMETERS - usually no changes required.
# ============================================================================
TP_SIZE=4
BATCH_SIZE=128
MAX_TOKENS=1000
TEMPERATURE=0
MAX_TURNS=5
MAX_RETRIES=30
NUM_THREADS_SYSTEM=32
THREADS_RENDER=4
THREADS_PLAYWRIGHT=128
THREADS_USER_SIM=32
TIMEOUT_RENDER=30
TIMEOUT_USER_SIM=45

# ============================================================================
# SERVICE CONFIGURATION
# ============================================================================
WS_URL="ws://localhost:8765"
APP_URL="http://localhost:5173"
