#!/bin/bash
# ============================================================================
# Run evaluation on LITE dataset (300 samples)
# Output: output_0218/lite/
# ============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
bash "$SCRIPT_DIR/eval_pipeline.sh" lite
