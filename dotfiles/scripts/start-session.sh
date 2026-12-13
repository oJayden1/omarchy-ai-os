#!/usr/bin/env bash
# Session launcher for tty1 auto-login on Omarchy AI OS.
# Attempts to start Hyprland with VirtualBox-safe Aquamarine/GL env vars.
# If Hyprland fails or exits within 5 seconds, prints diagnostics and drops
# directly into a Tmux shell so the user is never trapped on a black screen.

set -u

LOG_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/omarchy"
mkdir -p "$LOG_DIR" 2>/dev/null || LOG_DIR="/tmp"
HYPR_LOG="$LOG_DIR/hyprland-session.log"

# Required VirtualBox VMSVGA + Aquamarine compatibility environment
export LIBGL_ALWAYS_SOFTWARE=1
export AQ_NO_MODIFIERS=1
export XCURSOR_THEME=Adwaita
export XCURSOR_SIZE=24
export ELECTRON_OZONE_PLATFORM_HINT=auto

start_tmux_fallback() {
    local reason="$1"
    printf '\n============================================================\n'
    printf '  Omarchy AI OS — Hyprland TTY Recovery Fallback\n'
    printf '============================================================\n'
    printf 'Reason: %s\n\n' "$reason"
    printf 'Diagnostic commands:\n'
    printf '  cat %s\n' "$HYPR_LOG"
    printf '  journalctl -u os-agentd -n 50 --no-pager\n'
    printf '  osctl fix-vbox\n'
    printf '============================================================\n\n'
    sleep 1
    exec tmux new-session -A -s main
}

if ! command -v Hyprland >/dev/null 2>&1; then
    start_tmux_fallback "Hyprland binary not found in PATH."
fi

start_ts="$(date +%s)"
Hyprland >"$HYPR_LOG" 2>&1
exit_code=$?
end_ts="$(date +%s)"
elapsed=$((end_ts - start_ts))

if [ "$exit_code" -ne 0 ] || [ "$elapsed" -lt 5 ]; then
    start_tmux_fallback "Hyprland exited with status ${exit_code} after ${elapsed}s."
fi
