"""Friendly terminal CLI (`osctl`) for Omarchy AI OS."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from typing import Any, List, Optional

import httpx

from os_agentd.auth import load_token
from os_agentd.themes import THEMES


def get_base_url() -> str:
    host = os.environ.get("OS_AGENT_CLIENT_HOST", "127.0.0.1")
    port = os.environ.get("OS_AGENT_PORT", "8765")
    return os.environ.get("OS_AGENT_URL", f"http://{host}:{port}").rstrip("/")


def _api_request(
    method: str,
    path: str,
    json_body: Optional[dict[str, Any]] = None,
    base_url: Optional[str] = None,
    token: Optional[str] = None,
) -> dict[str, Any]:
    url = f"{base_url or get_base_url()}{path}"
    tok = load_token(token_override=token)
    headers = {"Authorization": f"Bearer {tok}"}
    with httpx.Client(timeout=5.0) as client:
        resp = client.request(method, url, json=json_body, headers=headers)
        resp.raise_for_status()
        return resp.json()


def cmd_status(args: argparse.Namespace) -> int:
    data = _api_request("GET", "/api/v1/status")
    if args.json:
        print(json.dumps(data, indent=2))
        return 0

    cpu = data.get("cpu", {})
    ram = data.get("ram", {})
    disk = data.get("disk", {})
    ws = data.get("active_workspace", {})
    print("Omarchy AI OS — System Status")
    print(f"  CPU:        {cpu.get('percent', 0)}% ({cpu.get('cores', '?')} cores, load {cpu.get('load_1m', 0)})")
    print(f"  RAM:        {ram.get('used_mb', 0)} / {ram.get('total_mb', 0)} MB ({ram.get('percent', 0)}%)")
    print(f"  Disk (/):   {disk.get('used_gb', 0)} / {disk.get('total_gb', 0)} GB ({disk.get('percent', 0)}%)")
    print(f"  Uptime:     {data.get('uptime_seconds', 0)}s")
    print(f"  Workspace:  {ws.get('name', ws.get('id', 'unknown'))}")
    print(f"  VBox Svc:   {data.get('vbox_service', 'unknown')}")
    print(f"  Theme:      {data.get('theme', 'unknown')}")
    return 0


def cmd_token(args: argparse.Namespace) -> int:
    tok = load_token()
    base_url = get_base_url()
    mcp_url = f"{base_url}/mcp"
    if args.json:
        print(json.dumps({"token": tok, "mcp_url": mcp_url, "api_url": f"{base_url}/api/v1"}, indent=2))
        return 0
    print(f"Bearer Token: {tok}")
    print(f"MCP URL:      {mcp_url}")
    print(f"REST API URL: {base_url}/api/v1")
    return 0


def cmd_theme(args: argparse.Namespace) -> int:
    data = _api_request("POST", "/api/v1/theme", json_body={"theme_name": args.name})
    if args.json:
        print(json.dumps(data, indent=2))
        return 0
    print(f"Theme switched to: {data.get('display_name', data.get('theme'))} ({data.get('theme')})")
    return 0


def cmd_logs(args: argparse.Namespace) -> int:
    if os.environ.get("OS_AGENT_MOCK", "0") == "1":
        print("[mock] journalctl -u os-agentd -n 50 --no-pager")
        return 0

    lines = str(args.lines)
    if shutil.which("journalctl"):
        cmd = ["journalctl", "-u", "os-agentd", "-n", lines, "--no-pager"]
        if args.follow:
            cmd = ["journalctl", "-u", "os-agentd", "-n", lines, "-f"]
        res = subprocess.run(cmd, check=False)
        return res.returncode

    print("journalctl not found. Check /tmp/hypr or ~/.local/share/hyprland/hyprland.log.", file=sys.stderr)
    return 1


def cmd_fix_vbox(args: argparse.Namespace) -> int:
    if os.environ.get("OS_AGENT_MOCK", "0") == "1":
        print("[mock] Would restart vboxservice, reload/restart Hyprland, or drop safely to tmux.")
        return 0

    print("Checking VirtualBox Guest Additions service (vboxservice)...")
    if shutil.which("systemctl"):
        subprocess.run(["sudo", "systemctl", "restart", "vboxservice"], check=False)

    if shutil.which("hyprctl"):
        res = subprocess.run(["hyprctl", "reload"], capture_output=True, text=True, check=False)
        if res.returncode == 0:
            print("Hyprland reloaded successfully.")
            return 0

    print("Hyprland is not responding. Dropping safely into Tmux recovery shell...")
    print("Diagnostic tip: journalctl -u os-agentd -n 50 --no-pager")
    if shutil.which("tmux") and not args.no_exec:
        os.execvp("tmux", ["tmux", "new-session", "-A", "-s", "main"])
    return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="osctl",
        description="CLI control tool for Omarchy AI OS (os-agentd)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="Show system, workspace, and VirtualBox status")
    p_status.add_argument("--json", action="store_true", help="Output raw JSON")
    p_status.set_defaults(func=cmd_status)

    p_token = sub.add_parser("token", help="Print Bearer token and MCP endpoint URL")
    p_token.add_argument("--json", action="store_true", help="Output raw JSON")
    p_token.set_defaults(func=cmd_token)

    p_theme = sub.add_parser("theme", help="Switch Omarchy color theme")
    p_theme.add_argument("name", choices=sorted(THEMES.keys()), help="Theme name")
    p_theme.add_argument("--json", action="store_true", help="Output raw JSON")
    p_theme.set_defaults(func=cmd_theme)

    p_logs = sub.add_parser("logs", help="View os-agentd systemd journal logs")
    p_logs.add_argument("-n", "--lines", type=int, default=50, help="Number of log lines")
    p_logs.add_argument("-f", "--follow", action="store_true", help="Follow log output")
    p_logs.set_defaults(func=cmd_logs)

    p_fix = sub.add_parser("fix-vbox", help="Restart vboxservice/Hyprland or drop safely to Tmux")
    p_fix.add_argument("--no-exec", action="store_true", help="Do not exec into tmux on fallback")
    p_fix.set_defaults(func=cmd_fix_vbox)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except httpx.HTTPStatusError as exc:
        print(f"API error ({exc.response.status_code}): {exc.response.text}", file=sys.stderr)
        return 1
    except httpx.RequestError as exc:
        print(f"Connection error: {exc}", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
