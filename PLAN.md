# PLAN.md — Repository Layout & Implementation Map

Blueprint for **Omarchy AI OS** — a text-first, Omarchy-inspired Arch Linux live/installable ISO with a built-in AI control daemon (`os-agentd`), engineered for Oracle VirtualBox.

## Repository Layout

```text
omarchy-ai-os/
├── .agents/
│   └── environment.json            # Antigravity Remote Agents sandbox setup (lint + unit tests)
├── .github/
│   └── workflows/
│       └── build-iso.yml           # Arch Linux archiso build (disk cleanup -> mkarchiso -> GitHub Release)
├── AGENTS.md                       # Strict project rules for all sessions
├── PLAN.md                         # This architecture & folder layout map
├── daemon/                         # AI Control Layer (os-agentd + osctl + tests)
│   ├── pyproject.toml              # Package metadata & dependencies
│   ├── os_agentd/
│   │   ├── __init__.py
│   │   ├── app.py                  # FastAPI REST endpoints + Streamable HTTP FastMCP mount
│   │   ├── auth.py                 # Bearer token verification (/etc/os-agentd/token)
│   │   ├── tools.py                # Safe OS/Tmux/Hyprland/system inspection & control primitives
│   │   └── cli.py                  # `osctl` local CLI client
│   ├── systemd/
│   │   ├── os-agentd.service       # systemd unit bound to 0.0.0.0:8765
│   │   └── os-agentd-init-token.sh # First-boot random token generator (/etc/os-agentd/token)
│   └── tests/
│       ├── test_auth.py            # Bearer token auth & rejection tests
│       ├── test_api.py             # FastAPI REST endpoint unit tests
│       └── test_mcp.py             # Streamable HTTP MCP tool tests
├── dotfiles/                       # Text-first Omarchy-inspired desktop & shell config
│   ├── theme/                      # Shared color palette & Omarchy-inspired menu scripts
│   ├── hypr/
│   │   ├── hyprland.conf           # VMSVGA-safe Aquamarine/Hyprland config (Super+V, Super+Mouse, Super+B)
│   │   └── start-session.sh        # Hyprland launcher with clean TTY -> Tmux diagnostic fallback
│   ├── waybar/                     # Minimal status bar config & stylesheet
│   ├── terminal/                   # Foot / Alacritty config (Nerd Font, full-screen WS1 launch)
│   ├── tmux/
│   │   └── tmux.conf               # Default Workspace 1 multiplexer session config
│   ├── starship/
│   │   └── starship.toml           # Prompt theme matching the Omarchy palette
│   └── chromium/
│       └── launch-chromium.sh      # Wayland/VirtualBox-safe Chromium wrapper (`Super+B`)
└── archiso/                        # Releng-based Arch Linux ISO profile
    ├── profiledef.sh               # ISO metadata, EFI + BIOS boot modes, file permissions
    ├── packages.x86_64             # Minimal packages: Hyprland, Foot/Alacritty, Tmux, Starship, Nerd Font,
    │                               # Chromium, Python/FastAPI/MCP deps, VirtualBox Guest Additions
    ├── pacman.conf                 # Pacman repository configuration for mkarchiso
    ├── efiboot/                    # UEFI bootloader configuration
    ├── syslinux/                   # Legacy BIOS bootloader configuration
    └── airootfs/
        ├── etc/
        │   ├── systemd/system/     # Enabled services (os-agentd, vboxservice, getty/autologin, networking)
        │   └── skel/               # Pre-staged dotfiles copied to live/installed user home
        └── usr/local/bin/
            └── install-os          # Optional interactive disk installer script
```

## Planned Build Phases

1. **Phase 0 — Repository Foundation (Current)**: `.agents/environment.json`, `AGENTS.md`, `PLAN.md`.
2. **Phase 1 — AI Control Layer (`daemon/`)**: Implement `os-agentd` (FastAPI + Streamable HTTP `FastMCP`), first-boot token generator, `osctl` CLI, and full `pytest` unit test suite.
3. **Phase 2 — Text-First Desktop (`dotfiles/`)**: Author Hyprland (VMSVGA-safe), Waybar, Foot/Alacritty, Tmux, Starship, Chromium wrapper, Omarchy-inspired theme/menu, and TTY Tmux fallback script (validated with `shellcheck`).
4. **Phase 3 — Arch ISO Profile (`archiso/`)**: Assemble releng-based profile integrating `daemon/`, `dotfiles/`, systemd enables, VirtualBox Guest Additions, and optional `install-os` script (all scripts linted with `shellcheck`).
5. **Phase 4 — CI & Release Pipeline (`.github/workflows/build-iso.yml`)**: Automated runner disk cleanup, containerized Arch `mkarchiso` build, SHA-256 checksums, and GitHub Releases publishing.
