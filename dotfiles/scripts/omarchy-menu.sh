#!/usr/bin/env bash
# Omarchy-inspired interactive TUI menu (Super + O) using fzf.
# Provides theme switching, osctl token/API info, network status, and VBox helpers.

set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

pause_prompt() {
    printf '\nPress Enter to continue...'
    read -r _
}

menu_themes() {
    local choice
    choice="$(printf 'tokyo-night\ncatppuccin-mocha\ngruvbox-dark\n' | \
        fzf --prompt="Theme > " --height=40% --border=rounded --header="Select Omarchy Color Theme")"
    if [ -z "$choice" ]; then
        return 0
    fi

    if command -v osctl >/dev/null 2>&1; then
        osctl theme "$choice" || "$SCRIPT_DIR/apply-theme.sh" "$choice"
    else
        "$SCRIPT_DIR/apply-theme.sh" "$choice"
    fi
    "$SCRIPT_DIR/apply-theme.sh" "$choice" >/dev/null 2>&1 || true
    pause_prompt
}

menu_agentd_info() {
    clear
    printf '=== os-agentd Token & Endpoints ===\n\n'
    if command -v osctl >/dev/null 2>&1; then
        osctl token || true
        printf '\n=== System Status ===\n\n'
        osctl status || true
    else
        printf 'osctl not found in PATH.\n'
        if [ -r /etc/os-agentd/token ]; then
            printf 'Bearer Token: %s\n' "$(cat /etc/os-agentd/token)"
        fi
    fi
    pause_prompt
}

menu_network() {
    clear
    printf '=== Network Interfaces ===\n\n'
    if command -v ip >/dev/null 2>&1; then
        ip -brief addr
    fi
    printf '\n=== Wi-Fi / Connections ===\n\n'
    if command -v nmcli >/dev/null 2>&1; then
        nmcli device status
    elif command -v iwctl >/dev/null 2>&1; then
        iwctl station list || true
    else
        printf 'No nmcli or iwctl detected (VirtualBox wired NAT is active via systemd-networkd/dhcpcd).\n'
    fi
    pause_prompt
}

menu_vbox_helpers() {
    local choice
    choice="$(printf 'Fix VBox / Reload Hyprland (osctl fix-vbox)\nSet 1920x1080 (wlr-randr)\nSet 1280x720 (wlr-randr)\nShow Monitors (hyprctl monitors)\nView os-agentd Logs\n' | \
        fzf --prompt="VirtualBox > " --height=45% --border=rounded --header="VirtualBox Display & Recovery Helpers")"
    case "$choice" in
        "Fix VBox / Reload Hyprland (osctl fix-vbox)")
            if command -v osctl >/dev/null 2>&1; then
                osctl fix-vbox --no-exec || true
            else
                sudo systemctl restart vboxservice 2>/dev/null || true
                hyprctl reload 2>/dev/null || true
            fi
            pause_prompt
            ;;
        "Set 1920x1080 (wlr-randr)")
            if command -v wlr-randr >/dev/null 2>&1; then
                wlr-randr --output Virtual-1 --mode 1920x1080 || true
            else
                hyprctl keyword monitor "Virtual-1,1920x1080@60,0x0,1" || true
            fi
            pause_prompt
            ;;
        "Set 1280x720 (wlr-randr)")
            if command -v wlr-randr >/dev/null 2>&1; then
                wlr-randr --output Virtual-1 --mode 1280x720 || true
            else
                hyprctl keyword monitor "Virtual-1,1280x720@60,0x0,1" || true
            fi
            pause_prompt
            ;;
        "Show Monitors (hyprctl monitors)")
            clear
            hyprctl monitors 2>/dev/null || printf 'hyprctl unavailable.\n'
            pause_prompt
            ;;
        "View os-agentd Logs")
            clear
            if command -v osctl >/dev/null 2>&1; then
                osctl logs -n 40 || true
            else
                journalctl -u os-agentd -n 40 --no-pager || true
            fi
            pause_prompt
            ;;
        *)
            ;;
    esac
}

main() {
    if ! command -v fzf >/dev/null 2>&1; then
        printf 'fzf is required for omarchy-menu.sh\n' >&2
        exit 1
    fi

    while true; do
        local selection
        selection="$(printf 'Theme Switcher\nosctl Token & API Info\nNetwork / Wi-Fi\nVirtualBox Display & Recovery\nQuit\n' | \
            fzf --prompt="Omarchy > " --height=45% --border=rounded --header="Omarchy AI OS Control Menu")" || break

        case "$selection" in
            "Theme Switcher")
                menu_themes
                ;;
            "osctl Token & API Info")
                menu_agentd_info
                ;;
            "Network / Wi-Fi")
                menu_network
                ;;
            "VirtualBox Display & Recovery")
                menu_vbox_helpers
                ;;
            "Quit"|"")
                break
                ;;
        esac
    done
}

main "$@"
