#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"

if [[ -f .env ]]; then
    set -a
    source ./.env
    set +a
fi

mac_ip=${1:-${GEEKMAGIC_MAC_IP:?Укажите GEEKMAGIC_MAC_IP в .env}}
device_ip=${2:-${GEEKMAGIC_DEVICE_IP:?Укажите GEEKMAGIC_DEVICE_IP в .env}}
python=${GEEKMAGIC_PYTHON:-.venv/bin/python3}
if [[ ! -x "$python" ]]; then
    printf 'Python не найден: %s. Подготовьте .venv или укажите GEEKMAGIC_PYTHON.\n' "$python" >&2
    exit 1
fi

if [[ -z "${GEEKMAGIC_JIRA_SCRIPT:-}" ]]; then
    exec "$python" -u carousel.py "$mac_ip" "$device_ip"
fi

if [[ ! -r "$GEEKMAGIC_JIRA_SCRIPT" ]] || ! command -v node >/dev/null; then
    printf 'Для локального счётчика Jira нужны Node.js и доступный файл GEEKMAGIC_JIRA_SCRIPT.\n' >&2
    exit 1
fi

node "$GEEKMAGIC_JIRA_SCRIPT" "$mac_ip" "$device_ip" &
jira_pid=$!
"$python" -u carousel.py "$mac_ip" "$device_ip" &
bridge_pid=$!
trap 'kill "$bridge_pid" "$jira_pid" 2>/dev/null || true' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
wait "$bridge_pid"
