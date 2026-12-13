#!/usr/bin/env bash
# Stage dotfiles/ and daemon/ from the repository root into archiso/airootfs/
# before running mkarchiso. Keeps dotfiles/ and daemon/ as the single source of truth.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
AIROOTFS="$SCRIPT_DIR/airootfs"

DOTFILES_SRC="$REPO_ROOT/dotfiles"
DAEMON_SRC="$REPO_ROOT/daemon"

stage_config_dir() {
    local target_cfg="$1"
    rm -rf "$target_cfg"
    mkdir -p \
        "$target_cfg/foot" \
        "$target_cfg/fuzzel" \
        "$target_cfg/hypr" \
        "$target_cfg/mako" \
        "$target_cfg/tmux" \
        "$target_cfg/waybar" \
        "$target_cfg/omarchy/scripts" \
        "$target_cfg/omarchy/themes"

    cp -a "$DOTFILES_SRC/foot/." "$target_cfg/foot/"
    cp -a "$DOTFILES_SRC/fuzzel/." "$target_cfg/fuzzel/"
    cp -a "$DOTFILES_SRC/hypr/." "$target_cfg/hypr/"
    cp -a "$DOTFILES_SRC/mako/." "$target_cfg/mako/"
    cp -a "$DOTFILES_SRC/tmux/." "$target_cfg/tmux/"
    cp -a "$DOTFILES_SRC/waybar/." "$target_cfg/waybar/"
    cp -a "$DOTFILES_SRC/scripts/." "$target_cfg/omarchy/scripts/"
    cp -a "$DOTFILES_SRC/themes/." "$target_cfg/omarchy/themes/"
    cp -a "$DOTFILES_SRC/starship/starship.toml" "$target_cfg/starship.toml"

    chmod 0755 "$target_cfg/omarchy/scripts/"*.sh
}

printf 'Staging dotfiles into %s/etc/skel/.config and %s/home/pilot/.config...\n' "$AIROOTFS" "$AIROOTFS"
stage_config_dir "$AIROOTFS/etc/skel/.config"
stage_config_dir "$AIROOTFS/home/pilot/.config"
cp -a "$AIROOTFS/etc/skel/.bash_profile" "$AIROOTFS/home/pilot/.bash_profile"
cp -a "$AIROOTFS/etc/skel/.bashrc" "$AIROOTFS/home/pilot/.bashrc"

printf 'Staging daemon into %s/opt/os-agentd and init-token.sh...\n' "$AIROOTFS"
rm -rf "$AIROOTFS/opt/os-agentd"
mkdir -p "$AIROOTFS/opt/os-agentd" "$AIROOTFS/usr/local/lib/os-agentd"
cp -a "$DAEMON_SRC/pyproject.toml" "$AIROOTFS/opt/os-agentd/"
cp -a "$DAEMON_SRC/os_agentd" "$AIROOTFS/opt/os-agentd/"
find "$AIROOTFS/opt/os-agentd" -type d -name "__pycache__" -exec rm -rf {} +

cp -a "$DAEMON_SRC/scripts/init-token.sh" "$AIROOTFS/usr/local/lib/os-agentd/init-token.sh"
chmod 0755 "$AIROOTFS/usr/local/lib/os-agentd/init-token.sh"
chmod 0755 "$AIROOTFS/root/customize_airootfs.sh"
chmod 0755 "$AIROOTFS/usr/local/bin/install-to-disk"

printf 'Profile staging complete.\n'
