#!/bin/bash
# ============================================================================
# Run API evaluation on LITE dataset (300 samples)
# Output: output_0221/lite/
# ============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
bash "$SCRIPT_DIR/eval_pipeline.sh" lite
