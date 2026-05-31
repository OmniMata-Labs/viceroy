#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Viceroy Model Sync
# ─────────────────────────────────────────────────────────────────────────────
# Ensures Ollama has exactly the models listed in the manifest.
# Pulls missing models, reports (does not delete) unexpected models.
#
# Usage:
#   ./model_sync.sh [--manifest <path>] [--ollama-url <url>]
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

MANIFEST="${1:-configs/model-manifest.txt}"
OLLAMA_URL="${OLLAMA_URL:-http://localhost:11434}"

# Print an informational message
log_info() {
    echo "[INFO] $*"
}

# Print a warning message to stderr
log_warn() {
    echo "[WARN] $*" >&2
}

# Print an error message to stderr
log_error() {
    echo "[ERROR] $*" >&2
}

# Check that the manifest file exists
if [[ ! -f "${MANIFEST}" ]]; then
    log_error "Model manifest not found: ${MANIFEST}"
    log_info "Create it with one model name per line"
    exit 1
fi

# Read manifest into an array, skipping comments and empty lines
mapfile -t WANTED < <(grep -v '^\s*#' "${MANIFEST}" | grep -v '^\s*$')

if [[ ${#WANTED[@]} -eq 0 ]]; then
    log_warn "Model manifest is empty: ${MANIFEST}"
    exit 0
fi

# Get currently loaded models from Ollama
log_info "Querying Ollama at ${OLLAMA_URL}..."
LOADED_JSON=$(curl -s "${OLLAMA_URL}/api/tags" 2>/dev/null || echo '{"models":[]}')
mapfile -t LOADED < <(echo "${LOADED_JSON}" | python3 -c "
import sys, json
data = json.load(sys.stdin)
for m in data.get('models', []):
    print(m['name'])
" 2>/dev/null || true)

log_info "Manifest models: ${#WANTED[@]}"
log_info "Currently loaded: ${#LOADED[@]}"

# Pull missing models
PULL_COUNT=0
for model in "${WANTED[@]}"; do
    found=false
    for loaded in "${LOADED[@]}"; do
        if [[ "${loaded}" == "${model}" || "${loaded}" == "${model}:latest" ]]; then
            found=true
            break
        fi
    done

    if [[ "${found}" == "false" ]]; then
        log_info "Pulling model: ${model}"
        if curl -s -X POST "${OLLAMA_URL}/api/pull" -d "{\"name\": \"${model}\"}" > /dev/null 2>&1; then
            log_info "Successfully pulled: ${model}"
            PULL_COUNT=$((PULL_COUNT + 1))
        else
            log_error "Failed to pull: ${model}"
        fi
    else
        log_info "Already loaded: ${model}"
    fi
done

# Report unexpected models (present but not in manifest)
for loaded in "${LOADED[@]}"; do
    found=false
    for wanted in "${WANTED[@]}"; do
        if [[ "${loaded}" == "${wanted}" || "${loaded}" == "${wanted}:latest" ]]; then
            found=true
            break
        fi
    done

    if [[ "${found}" == "false" ]]; then
        log_warn "Model not in manifest (not deleting): ${loaded}"
    fi
done

log_info "Sync complete. Pulled ${PULL_COUNT} model(s)."
