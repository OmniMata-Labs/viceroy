#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Viceroy Smoke Tests
# ─────────────────────────────────────────────────────────────────────────────
# Phased health checks for all Viceroy services.
#
# Usage:
#   ./smoke_tests.sh                  Run all phases
#   ./smoke_tests.sh --phase gateway  Run only gateway tests
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PUSHGATEWAY_URL="${PUSHGATEWAY_URL:-}"
PHASE="${2:-all}"
PASS_COUNT=0
FAIL_COUNT=0

# ── Helpers ──────────────────────────────────────────────────────────────────

# Run a named check. Exit 1 on failure, record result.
check() {
    local name="$1"
    shift
    echo -n "  ${name}... "
    if "$@" > /dev/null 2>&1; then
        echo "PASS"
        PASS_COUNT=$((PASS_COUNT + 1))
    else
        echo "FAIL"
        FAIL_COUNT=$((FAIL_COUNT + 1))
    fi
}

# Check that an HTTP endpoint returns a 2xx status
http_ok() {
    local url="$1"
    local status
    status=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "${url}" 2>/dev/null || echo "000")
    [[ "${status}" =~ ^2 ]]
}

# Check that a TCP port is open
tcp_open() {
    local host="$1"
    local port="$2"
    nc -z -w 5 "${host}" "${port}" 2>/dev/null
}

# Check SSH access to a host
ssh_ok() {
    local host="$1"
    ssh -o ConnectTimeout=5 -o BatchMode=yes -o StrictHostKeyChecking=no "${host}" "echo ok" 2>/dev/null
}

# ── Phase: Foundation ────────────────────────────────────────────────────────

test_foundation() {
    echo "Phase: foundation"
    check "DNS health" http_ok "http://\${SERVICE_DNS_IP:-10.0.0.3}:5380/api/healthcheck"
    check "Traefik health" http_ok "http://\${SERVICE_TRAEFIK_IP:-10.0.1.5}:8080/ping"
    check "Tailscale status" tcp_open "\${SERVICE_TAILSCALE_IP:-10.0.0.4}" 41641
    check "Authentik health" http_ok "http://\${SERVICE_AUTHENTIK_IP:-10.0.1.5}:9000/-/health/ready/"
}

# ── Phase: Forge ─────────────────────────────────────────────────────────────

test_forge() {
    echo "Phase: forge"
    check "Proxmox API" http_ok "https://\${PROXMOX_HOST:-10.0.0.1}:8006/api2/json/version"
}

# ── Phase: Gateway ───────────────────────────────────────────────────────────

test_gateway() {
    echo "Phase: gateway"
    check "Ollama API" http_ok "http://\${SERVICE_OLLAMA_IP:-10.0.1.10}:11434/api/tags"
    check "LiteLLM health" http_ok "http://\${SERVICE_LITELLM_IP:-10.0.1.11}:4000/health"
    check "Open WebUI" http_ok "http://\${SERVICE_OPEN_WEBUI_IP:-10.0.1.12}:8080"
}

# ── Phase: Agent ─────────────────────────────────────────────────────────────

test_agent() {
    echo "Phase: agent"
    check "OpenHands API" http_ok "http://\${SERVICE_OPEN_HANDS_IP:-10.0.1.6}:3000/api/health"
}

# ── Phase: Studio ────────────────────────────────────────────────────────────

test_studio() {
    echo "Phase: studio"
    check "Coder API" http_ok "http://\${SERVICE_CODER_IP:-10.0.1.21}:7080/api/v2/buildinfo"
}

# ── Phase: Watch ─────────────────────────────────────────────────────────────

test_watch() {
    echo "Phase: watch"
    check "Prometheus" http_ok "http://\${SERVICE_PROMETHEUS_IP:-10.0.1.5}:9090/-/ready"
    check "Grafana health" http_ok "http://\${SERVICE_GRAFANA_IP:-10.0.1.5}:3000/api/health"
    check "Loki ready" http_ok "http://\${SERVICE_LOKI_IP:-10.0.1.5}:3100/ready"
}

# ── Main ─────────────────────────────────────────────────────────────────────

# Parse arguments
while [[ $# -gt 0 ]]; do
    case "$1" in
        --phase)
            PHASE="$2"
            shift 2
            ;;
        *)
            shift
            ;;
    esac
done

echo "═══════════════════════════════════════════"
echo "  Viceroy Smoke Tests"
echo "═══════════════════════════════════════════"
echo ""

case "${PHASE}" in
    foundation) test_foundation ;;
    forge)      test_forge ;;
    gateway)    test_gateway ;;
    agent)      test_agent ;;
    studio)     test_studio ;;
    watch)      test_watch ;;
    all)
        test_foundation
        test_forge
        test_gateway
        test_agent
        test_studio
        test_watch
        ;;
    *)
        echo "ERROR: Unknown phase: ${PHASE}" >&2
        echo "Valid phases: foundation, forge, gateway, agent, studio, watch, all" >&2
        exit 1
        ;;
esac

echo ""
echo "Results: ${PASS_COUNT} passed, ${FAIL_COUNT} failed"

# Push results to pushgateway if configured
if [[ -n "${PUSHGATEWAY_URL}" ]]; then
    cat <<EOF | curl -s --data-binary @- "${PUSHGATEWAY_URL}/metrics/job/smoke_tests/phase/${PHASE}" 2>/dev/null || true
# HELP viceroy_smoke_tests_passed Passed smoke test count
# TYPE viceroy_smoke_tests_passed gauge
viceroy_smoke_tests_passed ${PASS_COUNT}
# HELP viceroy_smoke_tests_failed Failed smoke test count
# TYPE viceroy_smoke_tests_failed gauge
viceroy_smoke_tests_failed ${FAIL_COUNT}
EOF
fi

if [[ "${FAIL_COUNT}" -gt 0 ]]; then
    exit 1
fi

exit 0
