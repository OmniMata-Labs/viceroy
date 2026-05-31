#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Viceroy — Main Entry Point
# ─────────────────────────────────────────────────────────────────────────────
# Usage:
#   ./setup.sh                    Interactive guided setup
#   ./setup.sh --validate         Validate config.yml
#   ./setup.sh --generate         Validate and generate downstream configs
#   ./setup.sh --preflight        Validate, generate, check prerequisites
#   ./setup.sh --deploy <phase>   Deploy a specific phase or 'all'
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_FILE="${CONFIG_FILE:-${SCRIPT_DIR}/config.yml}"
VERSIONS_FILE="${VERSIONS_FILE:-${SCRIPT_DIR}/versions.yml}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# ── Logging helpers ──────────────────────────────────────────────────────────

# Print an informational message
log_info() {
    echo -e "${BLUE}[INFO]${NC} $*"
}

# Print a success message
log_success() {
    echo -e "${GREEN}[OK]${NC} $*"
}

# Print a warning message
log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $*" >&2
}

# Print an error message to stderr
log_error() {
    echo -e "${RED}[ERROR]${NC} $*" >&2
}

# ── Prerequisite checking ────────────────────────────────────────────────────

# Check that a command exists and optionally meets a minimum version
check_command() {
    local cmd="$1"
    local min_version="${2:-}"
    local actual_version

    if ! command -v "${cmd}" &>/dev/null; then
        log_error "${cmd} is not installed"
        return 1
    fi

    if [[ -n "${min_version}" ]]; then
        case "${cmd}" in
            terraform)
                actual_version=$(terraform version -json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin)['terraform_version'])" 2>/dev/null || terraform version | head -1 | grep -oE '[0-9]+\.[0-9]+\.[0-9]+')
                ;;
            packer)
                actual_version=$(packer version | head -1 | grep -oE '[0-9]+\.[0-9]+\.[0-9]+')
                ;;
            ansible)
                actual_version=$(ansible --version | head -1 | grep -oE '[0-9]+\.[0-9]+')
                ;;
            *)
                actual_version=$("${cmd}" --version 2>/dev/null | head -1 | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' || echo "0.0.0")
                ;;
        esac
        log_info "${cmd}: ${actual_version}"
    else
        log_info "${cmd}: found"
    fi
}

# Run all prerequisite checks
phase_preflight() {
    log_info "Checking prerequisites..."
    local failed=0

    check_command terraform "1.10.0" || failed=1
    check_command packer "1.11.0" || failed=1
    check_command ansible "2.15" || failed=1
    check_command age || failed=1
    check_command sops || failed=1
    check_command git || failed=1

    # Check Python dependencies
    if ! python3 -c "import yaml" 2>/dev/null; then
        log_error "Python3 pyyaml not installed: pip install pyyaml"
        failed=1
    fi
    if ! python3 -c "import jsonschema" 2>/dev/null; then
        log_error "Python3 jsonschema not installed: pip install jsonschema"
        failed=1
    fi

    # Check for age private key
    local age_key_file="${HOME}/.config/sops/age/keys.txt"
    if [[ ! -f "${age_key_file}" ]]; then
        log_warn "age private key not found at ${age_key_file}"
        log_warn "Generate one: age-keygen -o ${age_key_file}"
    fi

    if [[ "${failed}" -eq 1 ]]; then
        log_error "Prerequisite check failed"
        return 2
    fi

    log_success "All prerequisites met"
}

# ── Phase deployment functions ───────────────────────────────────────────────

# Deploy the foundation phase: DNS, Tailscale, core networking
phase_foundation() {
    log_info "Deploying phase: foundation"
    (cd "${SCRIPT_DIR}/terraform" && terraform apply -target=module.dns -target=module.tailscale -auto-approve) || true
    (cd "${SCRIPT_DIR}" && ansible-playbook ansible/playbooks/deploy.yml --tags foundation --limit lxc_services) || true
    "${SCRIPT_DIR}/scripts/smoke_tests.sh" --phase foundation
    log_success "Phase foundation complete"
}

# Deploy the forge phase: Packer images, Proxmox configuration
phase_forge() {
    log_info "Deploying phase: forge"
    (cd "${SCRIPT_DIR}" && ansible-playbook ansible/playbooks/deploy.yml --tags forge --limit proxmox_hosts) || true
    "${SCRIPT_DIR}/scripts/smoke_tests.sh" --phase forge
    log_success "Phase forge complete"
}

# Deploy the gateway phase: Ollama, LiteLLM, Open WebUI
phase_gateway() {
    log_info "Deploying phase: gateway"
    (cd "${SCRIPT_DIR}/terraform" && terraform apply -target=module.ollama -target=module.services_vm -auto-approve) || true
    (cd "${SCRIPT_DIR}" && ansible-playbook ansible/playbooks/deploy.yml --tags gateway) || true
    "${SCRIPT_DIR}/scripts/smoke_tests.sh" --phase gateway
    log_success "Phase gateway complete"
}

# Deploy the agent phase: OpenHands, sandbox infrastructure
phase_agent() {
    log_info "Deploying phase: agent"
    (cd "${SCRIPT_DIR}/terraform" && terraform apply -target=module.agents_vm -auto-approve) || true
    (cd "${SCRIPT_DIR}" && ansible-playbook ansible/playbooks/deploy.yml --tags agent) || true
    "${SCRIPT_DIR}/scripts/smoke_tests.sh" --phase agent
    log_success "Phase agent complete"
}

# Deploy the studio phase: Coder, workspace templates
phase_studio() {
    log_info "Deploying phase: studio"
    (cd "${SCRIPT_DIR}" && ansible-playbook ansible/playbooks/deploy.yml --tags studio) || true
    "${SCRIPT_DIR}/scripts/smoke_tests.sh" --phase studio
    log_success "Phase studio complete"
}

# Deploy the watch phase: Prometheus, Grafana, Loki
phase_watch() {
    log_info "Deploying phase: watch"
    (cd "${SCRIPT_DIR}" && ansible-playbook ansible/playbooks/deploy.yml --tags watch) || true
    "${SCRIPT_DIR}/scripts/smoke_tests.sh" --phase watch
    log_success "Phase watch complete"
}

# Deploy all phases in order
deploy_all() {
    phase_foundation
    phase_forge
    phase_gateway
    phase_agent
    phase_studio
    phase_watch
}

# ── Config validation and generation ─────────────────────────────────────────

# Validate config.yml
do_validate() {
    log_info "Validating configuration..."
    (cd "${SCRIPT_DIR}/scripts" && python3 validate_config.py --config "${CONFIG_FILE}")
}

# Generate downstream configs
do_generate() {
    do_validate
    log_info "Generating downstream configs..."
    (cd "${SCRIPT_DIR}/scripts" && python3 generate_configs.py --config "${CONFIG_FILE}" --output-dir "${SCRIPT_DIR}")
}

# ── Interactive setup ────────────────────────────────────────────────────────

# Guide the user through initial setup
interactive_setup() {
    echo ""
    echo "╔══════════════════════════════════════════════════════╗"
    echo "║                  Viceroy Setup                      ║"
    echo "║          Self-hosted AI Infrastructure              ║"
    echo "╚══════════════════════════════════════════════════════╝"
    echo ""

    if [[ ! -f "${CONFIG_FILE}" ]]; then
        log_info "No config.yml found. Creating from example..."
        cp "${SCRIPT_DIR}/config.yml.example" "${CONFIG_FILE}"
        log_info "Edit ${CONFIG_FILE} with your settings, then re-run setup.sh"
        exit 0
    fi

    log_info "config.yml found. Running validation..."
    do_validate

    echo ""
    echo "What would you like to do?"
    echo "  1) Check prerequisites    (--preflight)"
    echo "  2) Generate configs       (--generate)"
    echo "  3) Deploy all phases      (--deploy all)"
    echo "  4) Deploy specific phase  (--deploy <phase>)"
    echo "  5) Exit"
    echo ""
    read -r -p "Choice [1-5]: " choice

    case "${choice}" in
        1) phase_preflight ;;
        2) do_generate ;;
        3) do_generate && deploy_all ;;
        4)
            read -r -p "Phase (foundation/forge/gateway/agent/studio/watch): " phase
            do_generate
            case "${phase}" in
                foundation) phase_foundation ;;
                forge)      phase_forge ;;
                gateway)    phase_gateway ;;
                agent)      phase_agent ;;
                studio)     phase_studio ;;
                watch)      phase_watch ;;
                *)          log_error "Unknown phase: ${phase}"; exit 1 ;;
            esac
            ;;
        5) exit 0 ;;
        *) log_error "Invalid choice"; exit 1 ;;
    esac
}

# ── Main ─────────────────────────────────────────────────────────────────────

case "${1:-}" in
    --validate)
        do_validate
        ;;
    --generate)
        do_generate
        ;;
    --preflight)
        do_validate
        do_generate
        phase_preflight
        ;;
    --deploy)
        phase="${2:-}"
        if [[ -z "${phase}" ]]; then
            log_error "Usage: ./setup.sh --deploy <phase|all>"
            exit 1
        fi
        do_generate
        case "${phase}" in
            all)        deploy_all ;;
            foundation) phase_foundation ;;
            forge)      phase_forge ;;
            gateway)    phase_gateway ;;
            agent)      phase_agent ;;
            studio)     phase_studio ;;
            watch)      phase_watch ;;
            *)          log_error "Unknown phase: ${phase}"; exit 1 ;;
        esac
        ;;
    --help|-h)
        echo "Usage: ./setup.sh [--validate|--generate|--preflight|--deploy <phase>]"
        echo ""
        echo "Options:"
        echo "  --validate          Validate config.yml"
        echo "  --generate          Validate and generate downstream configs"
        echo "  --preflight         Check all prerequisites"
        echo "  --deploy <phase>    Deploy a phase (foundation/forge/gateway/agent/studio/watch/all)"
        echo ""
        echo "Without arguments: interactive guided setup"
        ;;
    "")
        interactive_setup
        ;;
    *)
        log_error "Unknown option: $1"
        echo "Run './setup.sh --help' for usage"
        exit 1
        ;;
esac
