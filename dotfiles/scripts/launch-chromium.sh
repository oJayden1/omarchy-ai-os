#!/usr/bin/env bash
# VirtualBox-safe Chromium launcher for Omarchy AI OS (Super + B)
# Disables GPU compositing to prevent black-screen rendering under VMSVGA.

set -euo pipefail

export ELECTRON_OZONE_PLATFORM_HINT="${ELECTRON_OZONE_PLATFORM_HINT:-auto}"

exec chromium \
    --disable-gpu \
    --disable-gpu-compositing \
    --ozone-platform-hint=auto \
    --remote-debugging-port=9222 \
    --no-first-run \
    --no-default-browser-check \
    "$@"
