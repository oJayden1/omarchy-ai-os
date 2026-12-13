# AGENTS.md — Project Rules for Omarchy AI OS

Strict engineering rules for all coding sessions in this repository. Follow every rule without exception.

## 1. Target Distribution & Build Environment

- **Target OS**: Arch Linux live and installable ISO built with `archiso` (releng-based profile).
- **Target Hypervisor**: Oracle VirtualBox configured with **VMSVGA + 3D Acceleration enabled**, supporting both **EFI and BIOS** boot.
- **Sandbox Constraint**: **Never** compile the Linux kernel or install/run `archiso` (`mkarchiso`) inside this cloud sandbox. All ISO builds happen exclusively in GitHub Actions. Inside this sandbox, only run lightweight verification (e.g., `pytest` unit tests for `daemon/`, `shellcheck` on shell scripts, config syntax validation).

## 2. UX Philosophy (Text-First, Omarchy-Inspired)

- **Primary Interface**: Text-first, keyboard-driven workflow with an Omarchy-inspired cohesive color theme and launcher menu.
- **Workspace 1 Default**: Auto-launch a full-screen terminal (**Foot** or **Alacritty**) running **Tmux** + **Starship** prompt + a **Nerd Font**.
- **Compositor & Window Management**: **Hyprland** runs underneath to provide tiling plus floating/movable windows:
  - `Super+V`: Toggle floating window mode
  - `Super+Mouse` (left drag / right drag): Move / resize windows
  - `Super+B`: Launch **Chromium** as a secondary graphical app

## 3. VirtualBox Hyprland Safety Rules

- **Forbidden**: **Never** set deprecated `WLR_NO_HARDWARE_CURSORS`.
- **Required Modern Aquamarine / Hyprland Config**:
  - In `hyprland.conf`:
    ```conf
    cursor {
        no_hardware_cursors = true
        enable_hyprcursor = false
    }
    ```
  - Pin environment variables for VirtualBox compatibility:
    - `XCURSOR_THEME=Adwaita`
    - `AQ_NO_MODIFIERS=1`
    - `LIBGL_ALWAYS_SOFTWARE=1`
- **Mandatory TTY Fallback**: Never allow a crash/black-screen login loop. If Hyprland fails to start or exits abnormally, drop the user cleanly into a **Tmux** shell on the TTY and display a diagnostic command (e.g., inspecting Hyprland/journal logs) so recovery is immediate.

## 4. AI Control Layer (`os-agentd`)

- **Architecture**: Python **FastAPI** REST API + **Streamable HTTP MCP** server (`FastMCP` from `mcp.server.fastmcp`, pinning `mcp<2` since `mcp` 2.x removed `FastMCP`), paired with an `osctl` CLI.
- **Service & Binding**: Runs as a `systemd` service bound to `0.0.0.0:8765` (required so VirtualBox NAT port forwarding can reach the daemon from the host).
- **Authentication & Secrets**:
  - Protected by a **Bearer token** randomly generated on first boot and stored at `/etc/os-agentd/token` (restricted permissions, e.g., `0600`).
  - **Never** hardcode, commit, or log real tokens or secrets in git.

## 5. ISO Delivery & CI Rules (GitHub Actions)

- **Publish via GitHub Releases**: Upload the built `.iso` (and checksums) to **GitHub Releases**.
- **Forbidden**: **Never** use `actions/upload-artifact` for the ISO (exceeds GitHub Actions' 500 MB free-tier artifact limit).
- **Disk Space Hygiene**: Free GitHub Actions runner disk space (e.g., removing unneeded preinstalled SDKs/caches) **before** invoking `mkarchiso` so the build does not run out of storage.
