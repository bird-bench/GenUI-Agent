#!/bin/bash

# ============================================================================
# End-to-End Evaluation Pipeline - Pure API Version
# ============================================================================
# This version uses Cloud API for ALL models:
#   - Policy Model (System/Code/Base): configurable (e.g., claude-sonnet-4.5)
#   - User Model: claude-4-5-haiku (fixed)
#
# No local vLLM server needed!
#
# Usage:
#   export API_KEY="your-api-key"
#   ./eval_pipeline.sh <DATASET_TYPE>
#   DATASET_TYPE: lite
# ============================================================================

set -euo pipefail

# ============================================================================
# PARSE ARGUMENTS
# ============================================================================
DATASET_TYPE="${1:-}"
if [[ -z "$DATASET_TYPE" ]]; then
    echo "Usage: $0 <DATASET_TYPE>"
    echo "  DATASET_TYPE: lite"
    exit 1
fi

# ============================================================================
# LOAD CONFIGURATION
# ============================================================================
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Save environment variables BEFORE sourcing config (for batch runs)
_ENV_POLICY_MODEL="${POLICY_MODEL:-}"
_ENV_SYSTEM_MODEL="${SYSTEM_MODEL:-}"
_ENV_CODE_MODEL="${CODE_MODEL:-}"
_ENV_BASE_MODEL="${BASE_MODEL:-}"

source "$SCRIPT_DIR/config.sh"

# Apply environment variable overrides (batch runs take priority over config.sh)
if [[ -n "$_ENV_POLICY_MODEL" ]]; then
    POLICY_MODEL="$_ENV_POLICY_MODEL"
    SYSTEM_MODEL="$_ENV_POLICY_MODEL"
    CODE_MODEL="$_ENV_POLICY_MODEL"
    BASE_MODEL="$_ENV_POLICY_MODEL"
fi
[[ -n "$_ENV_SYSTEM_MODEL" ]] && SYSTEM_MODEL="$_ENV_SYSTEM_MODEL"
[[ -n "$_ENV_CODE_MODEL" ]] && CODE_MODEL="$_ENV_CODE_MODEL"
[[ -n "$_ENV_BASE_MODEL" ]] && BASE_MODEL="$_ENV_BASE_MODEL"

# ============================================================================
# SET DATASET-SPECIFIC VARIABLES
# ============================================================================
case "$DATASET_TYPE" in
    lite)
        INITIAL_INPUT="$INPUT_LITE"
        DATA_VOLUME="lite"
        OUTPUT_BASE="$OUTPUT_ROOT/lite/${POLICY_MODEL}"
        ;;
    *)
        echo "Unknown dataset type: $DATASET_TYPE"
        echo "  Valid options: lite"
        exit 1
        ;;
esac

# ============================================================================
# PIPELINE CONFIGURATION
# ============================================================================

# Database configuration
DOMAIN_DB_TYPE="content"

# ============================================================================
# FILE PATHS - SIMPLIFIED STRUCTURE
# ============================================================================
PRE_AGENT_DIR="$OUTPUT_BASE/pre_agent"
UI_GEN_DIR="$OUTPUT_BASE/ui_generation"
UI_INTERACTION_DIR="$OUTPUT_BASE/ui_interaction"
POST_AGENT_DIR="$OUTPUT_BASE/post_agent"
EVALUATION_DIR="$OUTPUT_BASE/evaluation"

# Key output files for each step
TAO_FINAL="$PRE_AGENT_DIR/tao_results_step_${MAX_TURNS}_with_obs.jsonl"
REFLECTION_OUTPUT="$UI_GEN_DIR/reflection_results.jsonl"
TSX_OUTPUT="$UI_GEN_DIR/tsx_results.jsonl"
BROWSER_OUTPUT="$UI_GEN_DIR/browser_results.jsonl"
PLAYWRIGHT_OUTPUT="$UI_INTERACTION_DIR/playwright_results.jsonl"
USER_SIM_OUTPUT="$UI_INTERACTION_DIR/user_sim_results.jsonl"
POST_AGENT_INPUT="$POST_AGENT_DIR/post_agent_input.jsonl"
POST_AGENT_FINAL="$POST_AGENT_DIR/tao_results_post_step_${MAX_TURNS}_with_obs.jsonl"
EVALUATION_OUTPUT="$EVALUATION_DIR/evaluation_results.jsonl"

# ============================================================================
# STRUCTURED RUN LOGGING
# ============================================================================
RUN_LOG_ROOT="$PROJECT_ROOT/output/run_logs"
RUN_ID="$(date +%Y%m%d_%H%M%S)_api_${POLICY_MODEL}_${USER_MODEL}_${DATA_VOLUME}"
RUN_DIR="$RUN_LOG_ROOT/$RUN_ID"
RUN_MANIFEST="$RUN_DIR/manifest.json"
RUN_STEPS_JSONL="$RUN_DIR/steps.jsonl"

mkdir -p "$RUN_DIR"

json_kv() {
    local k="$1"; shift
    local v="${1:-}"
    # escape backslashes and quotes for JSON strings
    v="${v//\\/\\\\}"
    v="${v//\"/\\\"}"
    printf '"%s":"%s"' "$k" "$v"
}

count_lines() {
    local f="$1"
    if [[ -f "$f" ]]; then wc -l < "$f" | tr -d ' \n' ; else echo 0; fi
}

step_begin() {
    CUR_STEP_NAME="$1"; shift || true
    CUR_STEP_INPUT="${1:-}"; shift || true
    CUR_STEP_OUTPUT="${1:-}"; shift || true
    CUR_STEP_START_EPOCH=$(date +%s)
}

step_record() {
    local status="$1"
    local end_epoch=$(date +%s)
    local duration=$(( end_epoch - CUR_STEP_START_EPOCH ))
    local in_lines="$(count_lines "$CUR_STEP_INPUT")"
    local out_lines="$(count_lines "$CUR_STEP_OUTPUT")"
    printf '{%s,%s,%s,%s,%s,%s,%s,%s,%s}\n' \
        "$(json_kv step "$CUR_STEP_NAME")" \
        "$(json_kv status "$status")" \
        "$(json_kv start_time "$(date -d @${CUR_STEP_START_EPOCH} -Is 2>/dev/null || date -Is)")" \
        "$(json_kv end_time "$(date -Is)")" \
        "$(json_kv duration_sec "$duration")" \
        "$(json_kv input_path "$CUR_STEP_INPUT")" \
        "$(json_kv output_path "$CUR_STEP_OUTPUT")" \
        "$(json_kv input_lines "$in_lines")" \
        "$(json_kv output_lines "$out_lines")" \
        >> "$RUN_STEPS_JSONL"
}

write_manifest_once() {
    if [[ -f "$RUN_MANIFEST" ]]; then return; fi
    mkdir -p "$RUN_DIR"
    cat > "$RUN_MANIFEST" <<EOF
{
  "run_id": "${RUN_ID}",
  "started_at": "$(date -Is)",
  "models": {
    "policy": "${POLICY_MODEL}",
    "system": "${SYSTEM_MODEL}",
    "code": "${CODE_MODEL}",
    "base": "${BASE_MODEL}",
    "user": "${USER_MODEL}"
  },
  "data_volume": "${DATA_VOLUME}",
  "max_turns": ${MAX_TURNS},
  "inputs": {
    "initial_input": "${INITIAL_INPUT}",
    "domain_db_path": "${DOMAIN_DB_PATH}",
    "domain_db_type": "${DOMAIN_DB_TYPE}"
  },
  "outputs": {
    "base": "${OUTPUT_BASE}",
    "pre_agent": "${PRE_AGENT_DIR}",
    "ui_generation": "${UI_GEN_DIR}",
    "ui_interaction": "${UI_INTERACTION_DIR}",
    "post_agent": "${POST_AGENT_DIR}",
    "evaluation": "${EVALUATION_DIR}"
  },
  "services": {
    "ws_url": "${WS_URL}",
    "app_url": "${APP_URL}"
  }
}
EOF
}

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

log_info() { echo "[$(date '+%H:%M:%S')] INFO: $1"; }
log_success() { echo "[$(date '+%H:%M:%S')] ✓ SUCCESS: $1"; }
log_error() { echo "[$(date '+%H:%M:%S')] ❌ ERROR: $1" >&2; }

check_file_exists() {
    if [[ ! -f "$1" ]]; then
        log_error "Required file not found: $1"
        exit 1
    fi
}

skip_if_exists() {
    if [[ -f "$1" ]]; then
        log_info "Output file already exists: $1"
        log_info "Skipping this step..."
        return 0
    fi
    return 1
}

check_services() {
    log_info "Checking required services..."
    local ws_scheme="${WS_URL%%://*}"
    local ws_hostport="${WS_URL#*://}"
    local ws_health_url="http://$ws_hostport"
    if [[ "$ws_scheme" == "wss" ]]; then
        ws_health_url="https://$ws_hostport"
    fi
    if ! curl -s --connect-timeout 3 "$ws_health_url" > /dev/null 2>&1; then
        log_error "WebSocket server not running at $WS_URL"
        log_error "Start with: cd $PROJECT_ROOT/dynamic-ux/packages/live-app-server && python3 websocket_server.py"
        return 1
    fi
    if ! curl -s --connect-timeout 3 "$APP_URL" > /dev/null 2>&1; then
        log_error "Frontend app not running at $APP_URL"
        log_error "Start with: cd $PROJECT_ROOT/dynamic-ux/packages/live-app-server && yarn dev"
        return 1
    fi
    log_success "All required services are running"
}

check_api_key() {
    if [[ -z "${API_KEY:-}" ]]; then
        log_error "API_KEY environment variable is not set"
        log_error "Please set it with: export API_KEY='your-api-key'"
        exit 1
    fi
    log_success "API key is set"
}

create_directories() {
    log_info "Creating output directories..."
    mkdir -p "$PRE_AGENT_DIR" "$UI_GEN_DIR" "$UI_INTERACTION_DIR/screenshots" "$POST_AGENT_DIR" "$EVALUATION_DIR"
}

show_summary() {
    echo ""
    echo "============================================================================"
    echo "PIPELINE COMPLETED"
    echo "============================================================================"
    echo "Configuration:"
    echo "  Policy Model (Cloud API): $POLICY_MODEL"
    echo "  User Model (Cloud API): $USER_MODEL"
    echo "  Data Volume: $DATA_VOLUME"
    echo "  Max Turns: $MAX_TURNS"
    echo ""
    echo "Key Outputs:"
    echo "  Pre-Agent TAO: $TAO_FINAL"
    echo "  UI Generation: $TSX_OUTPUT"
    echo "  User Simulation: $USER_SIM_OUTPUT"
    echo "  Post-Agent TAO: $POST_AGENT_FINAL"
    echo "  Final Evaluation: $EVALUATION_OUTPUT"
    echo ""
    echo "Run Logs: $RUN_DIR"
    echo "Output Directory: $OUTPUT_BASE"
    echo "============================================================================"
}

# ============================================================================
# PIPELINE STEPS
# ============================================================================

step1_pre_agent_tao() {
    log_info "STEP 1: Running Pre-Agent TAO Processing (Cloud API: $SYSTEM_MODEL)"
    step_begin "pre_agent_tao" "$INITIAL_INPUT" "$TAO_FINAL"
    if skip_if_exists "$TAO_FINAL"; then step_record "skipped"; return; fi
    check_file_exists "$INITIAL_INPUT"

    CURRENT_INPUT="$INITIAL_INPUT"
    for turn in $(seq 1 $MAX_TURNS); do
        log_info "TAO Turn $turn/$MAX_TURNS"
        THOUGHT_ACTION_OUTPUT="$PRE_AGENT_DIR/tao_results_step_${turn}.jsonl"
        OBSERVATION_OUTPUT="$PRE_AGENT_DIR/tao_results_step_${turn}_with_obs.jsonl"

        # Thought-Action using Cloud API
        python3 "$PROJECT_ROOT/src/agent/api/thought_action.py" \
            --model "$SYSTEM_MODEL" \
            --prompt_path "$CURRENT_INPUT" \
            --result_path "$THOUGHT_ACTION_OUTPUT" \
            --domain_db_path "$DOMAIN_DB_PATH" \
            --domain_db_type "$DOMAIN_DB_TYPE" \
            --num_threads "$NUM_THREADS_SYSTEM" \
            --max_retries "$MAX_RETRIES" \
            --show_action

        # Observation
        python3 "$PROJECT_ROOT/src/agent/api/observation.py" \
            --input_path "$THOUGHT_ACTION_OUTPUT" \
            --result_path "$OBSERVATION_OUTPUT" \
            --domain_database "$DOMAIN_DB_PATH" \
            --num_threads "$NUM_THREADS_SYSTEM" \
            --restart

        CURRENT_INPUT="$OBSERVATION_OUTPUT"
    done

    log_success "Pre-Agent TAO completed: $TAO_FINAL"
    step_record "success"
}

step2_reflection_ui() {
    log_info "STEP 2: Running Reflection UI Processing (Cloud API: $CODE_MODEL)"
    step_begin "reflection_ui" "$TAO_FINAL" "$REFLECTION_OUTPUT"
    if skip_if_exists "$REFLECTION_OUTPUT"; then step_record "skipped"; return; fi
    check_file_exists "$TAO_FINAL"

    python3 "$PROJECT_ROOT/src/agent/api/reflection_ui.py" \
        --model "$CODE_MODEL" \
        --prompt_path "$TAO_FINAL" \
        --result_path "$REFLECTION_OUTPUT" \
        --num_threads "$NUM_THREADS_SYSTEM" \
        --max_retries "$MAX_RETRIES"

    log_success "Reflection UI completed: $REFLECTION_OUTPUT"
    step_record "success"
}

step3_tsx_generation() {
    log_info "STEP 3: Running TSX Generation (Cloud API: $CODE_MODEL)"
    step_begin "tsx_generation" "$REFLECTION_OUTPUT" "$TSX_OUTPUT"
    if skip_if_exists "$TSX_OUTPUT"; then step_record "skipped"; return; fi
    check_file_exists "$REFLECTION_OUTPUT"

    python3 "$PROJECT_ROOT/src/show_ui/api/tsx_gen.py" \
        --model "$CODE_MODEL" \
        --prompt_path "$REFLECTION_OUTPUT" \
        --result_path "$TSX_OUTPUT" \
        --num_threads "$NUM_THREADS_SYSTEM" \
        --max_retries "$MAX_RETRIES"

    log_success "TSX Generation completed: $TSX_OUTPUT"
    step_record "success"
}

step4_render_tsx() {
    log_info "STEP 4: Rendering TSX Components"
    step_begin "tsx_render" "$TSX_OUTPUT" "$BROWSER_OUTPUT"
    if skip_if_exists "$BROWSER_OUTPUT"; then step_record "skipped"; return; fi
    check_file_exists "$TSX_OUTPUT"

    # Check services only when needed
    log_info "Checking WebSocket and Frontend services (required for TSX rendering)..."
    if ! check_services; then
        log_error "Services not running. Please start them in separate terminals:"
        log_error "1. WebSocket: cd $PROJECT_ROOT/dynamic-ux/packages/live-app-server && python3 websocket_server.py"
        log_error "2. Frontend: cd $PROJECT_ROOT/dynamic-ux/packages/live-app-server && yarn dev"
        step_record "failed"
        exit 1
    fi

    python3 "$PROJECT_ROOT/src/show_ui/tsx_render.py" \
        --input "$TSX_OUTPUT" \
        --output-dir "$UI_GEN_DIR/screenshots" \
        --output-file "$BROWSER_OUTPUT" \
        --threads "$THREADS_RENDER" \
        --timeout "$TIMEOUT_RENDER" \
        --ws-url "$WS_URL" \
        --app-url "$APP_URL" \
        --verbose

    log_success "TSX Rendering completed: $BROWSER_OUTPUT"
    step_record "success"
}

step5_playwright_generation() {
    log_info "STEP 5: Running Playwright Function Generation (Cloud API: $USER_MODEL)"
    step_begin "playwright_generation" "$BROWSER_OUTPUT" "$PLAYWRIGHT_OUTPUT"
    if skip_if_exists "$PLAYWRIGHT_OUTPUT"; then step_record "skipped"; return; fi
    check_file_exists "$BROWSER_OUTPUT"

    python3 "$PROJECT_ROOT/src/show_ui/api/playwright_gen_local.py" \
        --model "$USER_MODEL" \
        --prompt_path "$BROWSER_OUTPUT" \
        --result_path "$PLAYWRIGHT_OUTPUT" \
        --num_threads "$THREADS_PLAYWRIGHT" \
        --max_retries "$MAX_RETRIES"

    log_success "Playwright Generation completed: $PLAYWRIGHT_OUTPUT"
    step_record "success"
}

step6_user_simulation() {
    log_info "STEP 6: Running User Simulation Execution"
    step_begin "user_simulation" "$PLAYWRIGHT_OUTPUT" "$USER_SIM_OUTPUT"
    if skip_if_exists "$USER_SIM_OUTPUT"; then step_record "skipped"; return; fi
    check_file_exists "$PLAYWRIGHT_OUTPUT"

    # Check services only when needed
    log_info "Checking WebSocket and Frontend services (required for user simulation)..."
    if ! check_services; then
        log_error "Services not running. Please start them in separate terminals:"
        log_error "1. WebSocket: cd $PROJECT_ROOT/dynamic-ux/packages/live-app-server && python3 websocket_server.py"
        log_error "2. Frontend: cd $PROJECT_ROOT/dynamic-ux/packages/live-app-server && yarn dev"
        step_record "failed"
        exit 1
    fi

    python3 "$PROJECT_ROOT/src/show_ui/user_sim_exec_static.py" \
        --input "$PLAYWRIGHT_OUTPUT" \
        --output-dir "$UI_INTERACTION_DIR/screenshots" \
        --output-file "$USER_SIM_OUTPUT" \
        --threads "$THREADS_USER_SIM" \
        --timeout "$TIMEOUT_USER_SIM" \
        --ws-url "$WS_URL" \
        --app-url "$APP_URL"

    log_success "User Simulation completed: $USER_SIM_OUTPUT"
    step_record "success"
}

step7_post_agent_preprocess() {
    log_info "STEP 7: Post-Agent Preprocessing"
    step_begin "post_agent_preprocess" "$USER_SIM_OUTPUT" "$POST_AGENT_INPUT"
    if skip_if_exists "$POST_AGENT_INPUT"; then step_record "skipped"; return; fi
    check_file_exists "$USER_SIM_OUTPUT"

    python3 "$PROJECT_ROOT/src/agent/api/post_agent_preprocess.py" \
        --input "$USER_SIM_OUTPUT" \
        --output "$POST_AGENT_INPUT"

    log_success "Post-Agent Preprocessing completed: $POST_AGENT_INPUT"
    step_record "success"
}

step8_post_agent_tao() {
    log_info "STEP 8: Running Post-Agent TAO Processing (Cloud API: $BASE_MODEL)"
    step_begin "post_agent_tao" "$POST_AGENT_INPUT" "$POST_AGENT_FINAL"
    if skip_if_exists "$POST_AGENT_FINAL"; then step_record "skipped"; return; fi
    check_file_exists "$POST_AGENT_INPUT"

    CURRENT_INPUT="$POST_AGENT_INPUT"
    for turn in $(seq 1 $MAX_TURNS); do
        log_info "Post-Agent TAO Turn $turn/$MAX_TURNS"
        THOUGHT_ACTION_OUTPUT="$POST_AGENT_DIR/tao_results_post_step_${turn}.jsonl"
        OBSERVATION_OUTPUT="$POST_AGENT_DIR/tao_results_post_step_${turn}_with_obs.jsonl"

        # Thought-Action using Cloud API
        python3 "$PROJECT_ROOT/src/agent/api/thought_action_post.py" \
            --model "$BASE_MODEL" \
            --prompt_path "$CURRENT_INPUT" \
            --result_path "$THOUGHT_ACTION_OUTPUT" \
            --domain_db_path "$DOMAIN_DB_PATH" \
            --domain_db_type "$DOMAIN_DB_TYPE" \
            --num_threads "$NUM_THREADS_SYSTEM" \
            --max_retries "$MAX_RETRIES" \
            --max_turns "$MAX_TURNS" \
            --show_action

        # Observation
        python3 "$PROJECT_ROOT/src/agent/api/observation.py" \
            --input_path "$THOUGHT_ACTION_OUTPUT" \
            --result_path "$OBSERVATION_OUTPUT" \
            --domain_database "$DOMAIN_DB_PATH" \
            --num_threads "$NUM_THREADS_SYSTEM" \
            --restart

        CURRENT_INPUT="$OBSERVATION_OUTPUT"
    done

    log_success "Post-Agent TAO completed: $POST_AGENT_FINAL"
    step_record "success"
}

step9_evaluation() {
    log_info "STEP 9: Running Final Evaluation"
    step_begin "evaluation" "$POST_AGENT_FINAL" "$EVALUATION_OUTPUT"
    if skip_if_exists "$EVALUATION_OUTPUT"; then step_record "skipped"; return; fi
    check_file_exists "$POST_AGENT_FINAL"

    python3 "$PROJECT_ROOT/src/evaluation/action_tool_em.py" \
        --input "$POST_AGENT_FINAL" \
        --output "$EVALUATION_OUTPUT" \
        --tolerance 1

    log_success "Evaluation completed: $EVALUATION_OUTPUT"
    step_record "success"
}

# ============================================================================
# MAIN EXECUTION
# ============================================================================

main() {
    echo "============================================================================"
    echo "END-TO-END EVALUATION PIPELINE - Pure API Version (All Cloud API)"
    echo "============================================================================"
    echo "Policy Model (Cloud API): $POLICY_MODEL"
    echo "  - System (Pre-Agent): $SYSTEM_MODEL"
    echo "  - Code (Reflection/TSX): $CODE_MODEL"
    echo "  - Base (Post-Agent): $BASE_MODEL"
    echo "User Model (Cloud API): $USER_MODEL"
    echo "Data Volume: $DATA_VOLUME"
    echo "Output Base: $OUTPUT_BASE"
    echo "Run Logs: $RUN_DIR"
    echo "============================================================================"
    echo "ARCHITECTURE: Pure API (No local vLLM required)"
    echo "============================================================================"

    # Check API key
    check_api_key

    # Validate initial input
    check_file_exists "$INITIAL_INPUT"

    # Create output directories
    create_directories

    # Write run manifest
    write_manifest_once

    # Execute pipeline steps
    step1_pre_agent_tao
    step2_reflection_ui
    step3_tsx_generation
    step4_render_tsx
    step5_playwright_generation
    step6_user_simulation
    step7_post_agent_preprocess
    step8_post_agent_tao
    step9_evaluation

    # Show summary
    show_summary

    # Mark finished time
    echo "{\"finished_at\": \"$(date -Is)\"}" > "$RUN_DIR/_finished.json"
}

# Set trap to cleanup on exit or interrupt
trap 'log_error "Pipeline interrupted"; exit 130' INT TERM

# Run main function
main "$@"
