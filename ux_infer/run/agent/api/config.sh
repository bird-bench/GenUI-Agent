#!/bin/bash
# ============================================================================
# API Evaluation Configuration
# ============================================================================
# API-only evaluation mode - all models use cloud APIs.
# Edit this file to configure all benchmark models and parameters.
# This is the only file you usually need to modify.
# ============================================================================

# ============================================================================
# MODEL CONFIGURATION - Configure models here.
# ============================================================================

# Policy Model - used for System (Pre-Agent), Code, Base (Post-Agent).
# All these tasks use the same model.
POLICY_MODEL="CLAUDE_SONNET_4_5"

# User Model - user simulation model (fixed to haiku).
USER_MODEL="CLAUDE_4_5_HAIKU"

# ============================================================================
# Derived config - auto-generated; usually no changes required.
# ============================================================================
SYSTEM_MODEL="$POLICY_MODEL"
CODE_MODEL="$POLICY_MODEL"
BASE_MODEL="$POLICY_MODEL"

# ============================================================================
# PATH CONFIGURATION - usually no changes required.
# ============================================================================

# Project root (auto-detected: config.sh is at run/agent/api/config.sh)
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../" && pwd)"

# Output base directory
OUTPUT_ROOT="$PROJECT_ROOT/output/api"

# Input files
# Lite dataset is the default/supported benchmark for current workflow
INPUT_LITE="$PROJECT_ROOT/bench/dataset/lite.jsonl"

# Database path
DOMAIN_DB_PATH="$PROJECT_ROOT/bench/databases/databases_values.jsonl"

# ============================================================================
# PROCESSING PARAMETERS - usually no changes required.
# ============================================================================
NUM_THREADS_SYSTEM=32     # API concurrency threads
NUM_THREADS_USER_SIM=128  # User simulation concurrency threads
MAX_RETRIES=30
MAX_TURNS=5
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
