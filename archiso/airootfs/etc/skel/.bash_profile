#!/usr/bin/env bash
# Omarchy AI OS — Login shell profile for tty1 auto-login

if [[ -f "$HOME/.bashrc" ]]; then
    # shellcheck source=/dev/null
    . "$HOME/.bashrc"
fi

if [[ -z "${DISPLAY:-}" && -z "${WAYLAND_DISPLAY:-}" && "$(tty 2>/dev/null || true)" == "/dev/tty1" ]]; then
    if [[ -x "$HOME/.config/omarchy/scripts/start-session.sh" ]]; then
        exec "$HOME/.config/omarchy/scripts/start-session.sh"
    fi
fi
