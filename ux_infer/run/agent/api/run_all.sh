#!/bin/bash
# ============================================================================
# Run all API evaluations sequentially
# ============================================================================
# Usage:
#   ./run_all.sh                 # Run lite
#   ./run_all.sh lite            # Run lite explicitly
# ============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# If no arguments, run lite
if [[ $# -eq 0 ]]; then
    DATASETS=("lite")
else
    DATASETS=("$@")
fi

# Validate supported datasets (lite only)
for dataset in "${DATASETS[@]}"; do
    if [[ "$dataset" != "lite" ]]; then
        echo "❌ Unsupported dataset: $dataset"
        echo "Supported dataset: lite"
        exit 1
    fi
done

echo "============================================================================"
echo "Running API evaluations for: ${DATASETS[*]}"
echo "============================================================================"

for dataset in "${DATASETS[@]}"; do
    echo ""
    echo "============================================================================"
    echo "Starting evaluation: $dataset"
    echo "============================================================================"
    bash "$SCRIPT_DIR/eval_pipeline.sh" "$dataset"

    if [[ $? -ne 0 ]]; then
        echo "❌ Evaluation failed for $dataset"
        exit 1
    fi

    echo "✓ Completed: $dataset"
done

echo ""
echo "============================================================================"
echo "ALL API EVALUATIONS COMPLETED"
echo "============================================================================"
