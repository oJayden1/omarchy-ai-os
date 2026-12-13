#!/usr/bin/env bash
# Waybar custom module: outputs JSON with os-agentd status dot and host IP:port.

set -u

PORT="${OS_AGENT_PORT:-8765}"
HEALTH_URL="http://127.0.0.1:${PORT}/health"

get_primary_ip() {
    local ip=""
    if command -v ip >/dev/null 2>&1; then
        ip="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src") print $(i+1)}' | head -n1)"
        if [ -z "$ip" ]; then
            ip="$(ip -4 -o addr show scope global 2>/dev/null | awk '{split($4,a,"/"); print a[1]}' | head -n1)"
        fi
    fi
    printf '%s' "${ip:-127.0.0.1}"
}

IP_ADDR="$(get_primary_ip)"

if command -v curl >/dev/null 2>&1 && curl -fsS --max-time 1 "$HEALTH_URL" >/dev/null 2>&1; then
    printf '{"text":"● %s:%s","tooltip":"os-agentd online\\nMCP: http://%s:%s/mcp\\nREST: http://%s:%s/api/v1","class":"online"}\n' \
        "$IP_ADDR" "$PORT" "$IP_ADDR" "$PORT" "$IP_ADDR" "$PORT"
else
    printf '{"text":"● %s:%s","tooltip":"os-agentd offline (check: osctl logs)","class":"offline"}\n' \
        "$IP_ADDR" "$PORT"
fi
