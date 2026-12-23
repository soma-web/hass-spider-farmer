#!/usr/bin/env bash
# Run from anywhere: /path/to/checkout/do <command>.
set -euo pipefail

TASK_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$TASK_ROOT"
TASK_PYTHON="$TASK_ROOT/.venv/bin/python"

help() {
    cat <<'HELP'
Usage: ./do <command> [arguments]

  setup       Create .venv (Python 3.14) and install test tools
  dev         Initialize local config once and start the Docker lab
  stop        Stop the lab, keeping its configuration and database
  restart     Reload integration Python by restarting the lab
  logs        Follow lab logs (Ctrl+C exits logs only)
  status      Show lab container status
  debug       Observe redacted MQTT actuator status for 30s (read-only)
  tests       Run UI, library AND Home Assistant tests; forward pytest arguments
  ui-tests    Run UI model and translation tests (Node.js 22+)
  coverage    Run UI tests, then Python branch coverage; write HTML/XML/JSON
  lint        Check Python lint and formatting
  format      Format Python files (edits files)
  check       Run lint, formatting checks and all tests
  help        Show this help

Examples: ./do tests -k outlet; ./do coverage; ./do logs --tail=50
Lab: http://127.0.0.1:18124
HELP
}

require_env() {
    if [[ ! -x "$TASK_PYTHON" ]] || ! "$TASK_PYTHON" -c \
        'import pytest, pytest_cov, pytest_homeassistant_custom_component, aiomqtt, ruff' \
        >/dev/null 2>&1; then
        echo 'Test tools are missing. Run ./do setup first.' >&2
        exit 1
    fi
}

compose() {
    docker compose --project-directory "$TASK_ROOT/development" \
        -f "$TASK_ROOT/development/compose.yaml" "$@"
}

lint() {
    "$TASK_PYTHON" -m ruff check .
    "$TASK_PYTHON" -m ruff format --check .
}

ui_tests() {
    if ! command -v node >/dev/null 2>&1 || ! node -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 22 ? 0 : 1)'; then
        echo 'UI tests require Node.js 22 or newer.' >&2
        exit 1
    fi
    node --check frontend/spider-farmer-dashboard.mjs
    node frontend/dashboard-model.test.mjs
}

command="${1:-help}"
if [[ $# -gt 0 ]]; then shift; fi
case "$command" in
    help|-h|--help) help ;;
    setup)
        if [[ ! -x "$TASK_PYTHON" ]]; then
            "${PYTHON:-python3.14}" -m venv "$TASK_ROOT/.venv"
        fi
        "$TASK_PYTHON" -c \
            'import sys; sys.exit(0 if sys.version_info[:2] == (3, 14) else "Tests require Python 3.14; use a Python 3.14 .venv.")'
        "$TASK_PYTHON" -m pip install -r development/requirements-test.txt "$@"
        ;;
    dev)
        docker compose version >/dev/null
        (umask 077; mkdir -p development/private/config)
        if [[ ! -e development/private/config/configuration.yaml ]]; then
            (umask 077; cp -n development/configuration.yaml development/private/config/configuration.yaml)
        fi
        compose up -d "$@"
        echo 'Home Assistant lab: http://127.0.0.1:18124 (initial startup may take a moment)'
        ;;
    stop) compose stop "$@" ;;
    restart) compose restart homeassistant "$@" ;;
    logs) compose logs --follow "$@" ;;
    status) compose ps --all "$@" ;;
    debug)
        require_env
        exec "$TASK_PYTHON" scripts/debug_lab.py "$@"
        ;;
    tests)
        require_env
        ui_tests
        exec "$TASK_PYTHON" -m pytest "$@"
        ;;
    ui-tests) ui_tests ;;
    coverage)
        require_env
        ui_tests
        exec "$TASK_PYTHON" -m pytest --cov --cov-report=term-missing \
            --cov-report=html --cov-report=xml --cov-report=json "$@"
        ;;
    lint)
        require_env
        lint
        ;;
    format)
        require_env
        exec "$TASK_PYTHON" -m ruff format . "$@"
        ;;
    check)
        require_env
        lint
        ui_tests
        exec "$TASK_PYTHON" -m pytest "$@"
        ;;
    *) echo "Unknown command: $command" >&2; help >&2; exit 2 ;;
esac
