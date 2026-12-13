#!/usr/bin/env bash
# Omarchy AI OS — Chroot customization script executed by mkarchiso.
# Sets up locale, non-root user `pilot`, dotfile ownership, and `/opt/os-agentd` venv.

set -euo pipefail

# 1. Generate locales
locale-gen

# 2. Configure default non-root user `pilot` (password: pilot, passwordless sudo)
if ! id -u pilot >/dev/null 2>&1; then
    # Ensure optional VirtualBox shared-folder group exists before user creation
    getent group vboxsf >/dev/null 2>&1 || groupadd -r vboxsf
    useradd -m -u 1000 -G wheel,video,audio,input,vboxsf -s /bin/bash pilot
fi

printf 'pilot:pilot\n' | chpasswd
printf 'root:pilot\n' | chpasswd

# 3. Ensure /etc/skel dotfiles are present in /home/pilot with proper ownership
mkdir -p /home/pilot/.config
cp -a /etc/skel/. /home/pilot/
if [[ -d /home/pilot/.config/omarchy/scripts ]]; then
    chmod 0755 /home/pilot/.config/omarchy/scripts/*.sh
fi
if [[ -d /etc/skel/.config/omarchy/scripts ]]; then
    chmod 0755 /etc/skel/.config/omarchy/scripts/*.sh
fi
chown -R pilot:pilot /home/pilot

# 4. Install os-agentd Python daemon & osctl CLI into /opt/os-agentd/.venv
if [[ -f /opt/os-agentd/pyproject.toml ]]; then
    python3 -m venv /opt/os-agentd/.venv
    /opt/os-agentd/.venv/bin/pip install --no-cache-dir --upgrade pip setuptools wheel
    /opt/os-agentd/.venv/bin/pip install --no-cache-dir /opt/os-agentd
    ln -sf /opt/os-agentd/.venv/bin/os-agentd /usr/local/bin/os-agentd
    ln -sf /opt/os-agentd/.venv/bin/osctl /usr/local/bin/osctl
fi

# 5. Ensure helper symlinks and permissions
if [[ -f /usr/local/bin/install-to-disk ]]; then
    chmod 0755 /usr/local/bin/install-to-disk
    ln -sf /usr/local/bin/install-to-disk /usr/local/bin/install-os
fi

if [[ -f /usr/local/lib/os-agentd/init-token.sh ]]; then
    chmod 0755 /usr/local/lib/os-agentd/init-token.sh
fi
