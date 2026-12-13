#!/usr/bin/env bash
set -euo pipefail

TOKEN_PATH="${OS_AGENT_TOKEN_FILE:-/etc/os-agentd/token}"
TOKEN_DIR="$(dirname "$TOKEN_PATH")"

if [[ -s "$TOKEN_PATH" ]]; then
    chmod 0640 "$TOKEN_PATH"
    exit 0
fi

mkdir -p "$TOKEN_DIR"
chmod 0750 "$TOKEN_DIR"

umask 0137
if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 32 > "$TOKEN_PATH"
elif command -v python3 >/dev/null 2>&1; then
    python3 -c "import secrets; print(secrets.token_hex(32))" > "$TOKEN_PATH"
else
    od -An -N32 -tx1 /dev/urandom | tr -d ' \n' > "$TOKEN_PATH"
    printf '\n' >> "$TOKEN_PATH"
fi

chmod 0640 "$TOKEN_PATH"
