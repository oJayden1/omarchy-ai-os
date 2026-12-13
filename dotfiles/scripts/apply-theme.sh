#!/usr/bin/env bash
# Apply an Omarchy color theme across Hyprland, Waybar, Foot, and state file.
# Usage: apply-theme.sh <tokyo-night|catppuccin-mocha|gruvbox-dark>

set -euo pipefail

THEME_NAME="${1:-tokyo-night}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
THEMES_DIR="${OMARCHY_THEMES_DIR:-$HOME/.config/omarchy/themes}"
if [ ! -d "$THEMES_DIR" ]; then
    THEMES_DIR="$(cd "$SCRIPT_DIR/../themes" && pwd)"
fi

THEME_FILE="$THEMES_DIR/${THEME_NAME}.conf"
if [ ! -f "$THEME_FILE" ]; then
    printf 'Unknown theme: %s (expected %s)\n' "$THEME_NAME" "$THEME_FILE" >&2
    exit 1
fi

# shellcheck source=/dev/null
source "$THEME_FILE"

STATE_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy"
mkdir -p "$STATE_DIR"
printf '%s\n' "$THEME_NAME" >"$STATE_DIR/current-theme"

# Write Waybar CSS color variables if waybar config directory exists
WAYBAR_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/waybar"
if [ -d "$WAYBAR_DIR" ]; then
    cat >"$WAYBAR_DIR/colors.css" <<EOF
@define-color bg ${BG_HEX};
@define-color bg_alt ${BG_ALT_HEX};
@define-color fg ${FG_HEX};
@define-color accent ${ACCENT_HEX};
@define-color secondary ${SECONDARY_HEX};
@define-color urgent ${URGENT_HEX};
@define-color muted ${MUTED_HEX};
@define-color success ${SUCCESS_HEX};
@define-color warning ${WARNING_HEX};
EOF
    pkill -SIGUSR2 waybar 2>/dev/null || true
fi

# Update Hyprland borders live if Hyprland is running
if command -v hyprctl >/dev/null 2>&1 && [ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]; then
    hyprctl keyword general:col.active_border "$HYPR_BORDER_ACTIVE" >/dev/null 2>&1 || true
    hyprctl keyword general:col.inactive_border "$HYPR_BORDER_INACTIVE" >/dev/null 2>&1 || true
fi

printf 'Applied Omarchy theme: %s (%s)\n' "$THEME_DISPLAY_NAME" "$THEME_NAME"
