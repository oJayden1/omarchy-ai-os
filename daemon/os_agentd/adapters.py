"""OS, Hyprland, Tmux, and VirtualBox adapter abstractions for os-agentd."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional

from os_agentd.themes import DEFAULT_THEME, THEMES, get_theme

ALLOWED_APPS: Dict[str, str] = {
    "terminal": "foot",
    "chromium": "chromium",
    "btop": "foot -e btop",
    "lazygit": "foot -e lazygit",
    "nvim": "foot -e nvim",
}

ALLOWED_WINDOW_ACTIONS = {
    "focus",
    "close",
    "togglefloating",
    "movewindowpixel",
    "resizewindowpixel",
    "movetoworkspace",
}


def is_mock_mode(mock_override: bool | None = None) -> bool:
    """Return True if mock/dry-run mode is active."""
    if mock_override is not None:
        return mock_override
    return os.environ.get("OS_AGENT_MOCK", "0") == "1" or os.environ.get("OS_AGENT_DRY_RUN", "0") == "1"


def allow_raw_exec() -> bool:
    """Return True if raw custom app execution is permitted."""
    return os.environ.get("ALLOW_RAW_EXEC", "0") == "1"


def resolve_app_command(app: str) -> str:
    """Resolve an allowlisted app name or custom command (if ALLOW_RAW_EXEC=1)."""
    normalized = app.strip()
    if not normalized:
        raise ValueError("App name must not be empty.")
    key = normalized.lower()
    if key in ALLOWED_APPS:
        return ALLOWED_APPS[key]
    if allow_raw_exec():
        return normalized
    allowed = ", ".join(sorted(ALLOWED_APPS.keys()))
    raise PermissionError(
        f"App '{app}' is not in the allowlist ({allowed}). Set ALLOW_RAW_EXEC=1 to allow custom commands."
    )


def validate_window_action(
    action: str,
    address: Optional[str] = None,
    x: Optional[int] = None,
    y: Optional[int] = None,
    w: Optional[int] = None,
    h: Optional[int] = None,
    workspace: Optional[int | str] = None,
) -> tuple[str, str]:
    """Validate window_action parameters and return (dispatcher, arg_string)."""
    act = action.strip().lower()
    if act not in ALLOWED_WINDOW_ACTIONS:
        valid = ", ".join(sorted(ALLOWED_WINDOW_ACTIONS))
        raise ValueError(f"Unsupported window action '{action}'. Valid actions: {valid}")

    addr_sel = f"address:{address}" if address else ""

    if act == "focus":
        if not address:
            raise ValueError("Parameter 'address' is required for 'focus'.")
        return ("focuswindow", addr_sel)

    if act == "close":
        if not address:
            raise ValueError("Parameter 'address' is required for 'close'.")
        return ("closewindow", addr_sel)

    if act == "togglefloating":
        return ("togglefloating", addr_sel)

    if act == "movewindowpixel":
        if x is None or y is None:
            raise ValueError("Parameters 'x' and 'y' are required for 'movewindowpixel'.")
        arg = f"exact {x} {y}"
        if addr_sel:
            arg = f"{arg},{addr_sel}"
        return ("movewindowpixel", arg)

    if act == "resizewindowpixel":
        if w is None or h is None:
            raise ValueError("Parameters 'w' and 'h' are required for 'resizewindowpixel'.")
        arg = f"exact {w} {h}"
        if addr_sel:
            arg = f"{arg},{addr_sel}"
        return ("resizewindowpixel", arg)

    if act == "movetoworkspace":
        if workspace is None or str(workspace).strip() == "":
            raise ValueError("Parameter 'workspace' is required for 'movetoworkspace'.")
        arg = f"{workspace}"
        if addr_sel:
            arg = f"{arg},{addr_sel}"
        return ("movetoworkspace", arg)

    raise ValueError(f"Unhandled action: {action}")


class OSAdapter(ABC):
    """Abstract adapter for OS, Hyprland, Tmux, and Theme operations."""

    @abstractmethod
    def system_status(self) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def list_windows(self) -> List[Dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def window_action(
        self,
        action: str,
        address: Optional[str] = None,
        x: Optional[int] = None,
        y: Optional[int] = None,
        w: Optional[int] = None,
        h: Optional[int] = None,
        workspace: Optional[int | str] = None,
    ) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def launch_app(
        self,
        app: str,
        workspace: Optional[int | str] = None,
        floating: bool = False,
    ) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def tmux_send(self, session: str, command: str) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def tmux_read(self, session: str, lines: int = 100) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def set_theme(self, theme_name: str) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def get_current_theme(self) -> Dict[str, Any]:
        raise NotImplementedError


class RealOSAdapter(OSAdapter):
    """Production adapter interacting with Linux /proc, hyprctl, tmux, and systemd."""

    def __init__(self) -> None:
        self._current_theme = DEFAULT_THEME

    @staticmethod
    def _run(cmd: List[str], timeout: float = 5.0) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def _read_meminfo(self) -> Dict[str, Any]:
        mem_total_kb = 0
        mem_avail_kb = 0
        try:
            for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                if line.startswith("MemTotal:"):
                    mem_total_kb = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    mem_avail_kb = int(line.split()[1])
        except OSError:
            pass
        total_mb = round(mem_total_kb / 1024, 1)
        used_mb = round(max(0, mem_total_kb - mem_avail_kb) / 1024, 1)
        percent = round((used_mb / total_mb) * 100, 1) if total_mb > 0 else 0.0
        return {"total_mb": total_mb, "used_mb": used_mb, "percent": percent}

    def _read_uptime(self) -> float:
        try:
            raw = Path("/proc/uptime").read_text(encoding="utf-8").split()[0]
            return round(float(raw), 1)
        except (OSError, ValueError, IndexError):
            return 0.0

    def _read_cpu(self) -> Dict[str, Any]:
        try:
            load1, load5, load15 = os.getloadavg()
            cores = os.cpu_count() or 1
            percent_est = round(min(100.0, (load1 / cores) * 100.0), 1)
            return {
                "cores": cores,
                "load_1m": round(load1, 2),
                "load_5m": round(load5, 2),
                "load_15m": round(load15, 2),
                "percent": percent_est,
            }
        except OSError:
            return {"cores": os.cpu_count() or 1, "load_1m": 0.0, "load_5m": 0.0, "load_15m": 0.0, "percent": 0.0}

    def _read_disk(self) -> Dict[str, Any]:
        usage = shutil.disk_usage("/")
        total_gb = round(usage.total / (1024 ** 3), 2)
        used_gb = round(usage.used / (1024 ** 3), 2)
        percent = round((usage.used / usage.total) * 100, 1) if usage.total > 0 else 0.0
        return {"total_gb": total_gb, "used_gb": used_gb, "percent": percent}

    def _active_workspace(self) -> Dict[str, Any]:
        if not shutil.which("hyprctl"):
            return {"id": None, "name": "unavailable"}
        res = self._run(["hyprctl", "activeworkspace", "-j"])
        if res.returncode != 0:
            return {"id": None, "name": "unavailable", "error": res.stderr.strip()}
        try:
            data = json.loads(res.stdout)
            return {"id": data.get("id"), "name": data.get("name", "")}
        except json.JSONDecodeError:
            return {"id": None, "name": "unavailable"}

    def _vbox_service_status(self) -> str:
        if not shutil.which("systemctl"):
            return "unknown"
        res = self._run(["systemctl", "is-active", "vboxservice"])
        status = res.stdout.strip()
        return status if status else "inactive"

    def system_status(self) -> Dict[str, Any]:
        return {
            "cpu": self._read_cpu(),
            "ram": self._read_meminfo(),
            "disk": self._read_disk(),
            "uptime_seconds": self._read_uptime(),
            "active_workspace": self._active_workspace(),
            "vbox_service": self._vbox_service_status(),
            "theme": self._current_theme,
            "mock": False,
        }

    def list_windows(self) -> List[Dict[str, Any]]:
        if not shutil.which("hyprctl"):
            raise RuntimeError("hyprctl binary not found in PATH.")
        res = self._run(["hyprctl", "clients", "-j"])
        if res.returncode != 0:
            raise RuntimeError(f"hyprctl clients -j failed: {res.stderr.strip()}")
        clients = json.loads(res.stdout or "[]")
        return [
            {
                "address": c.get("address"),
                "title": c.get("title"),
                "class": c.get("class"),
                "workspace": (c.get("workspace") or {}).get("id"),
                "floating": c.get("floating", False),
                "at": c.get("at", [0, 0]),
                "size": c.get("size", [0, 0]),
                "pid": c.get("pid"),
            }
            for c in clients
        ]

    def window_action(
        self,
        action: str,
        address: Optional[str] = None,
        x: Optional[int] = None,
        y: Optional[int] = None,
        w: Optional[int] = None,
        h: Optional[int] = None,
        workspace: Optional[int | str] = None,
    ) -> Dict[str, Any]:
        dispatcher, arg = validate_window_action(action, address, x, y, w, h, workspace)
        if not shutil.which("hyprctl"):
            raise RuntimeError("hyprctl binary not found in PATH.")
        cmd = ["hyprctl", "dispatch", dispatcher]
        if arg:
            cmd.append(arg)
        res = self._run(cmd)
        if res.returncode != 0:
            raise RuntimeError(f"hyprctl dispatch failed: {res.stderr.strip() or res.stdout.strip()}")
        return {
            "ok": True,
            "action": action,
            "dispatcher": dispatcher,
            "arg": arg,
            "output": res.stdout.strip(),
        }

    def launch_app(
        self,
        app: str,
        workspace: Optional[int | str] = None,
        floating: bool = False,
    ) -> Dict[str, Any]:
        command = resolve_app_command(app)
        rules: List[str] = []
        if workspace is not None:
            rules.append(f"workspace {workspace}")
        if floating:
            rules.append("float")
        exec_arg = f"[{'; '.join(rules)}] {command}" if rules else command

        if not shutil.which("hyprctl"):
            raise RuntimeError("hyprctl binary not found in PATH.")
        res = self._run(["hyprctl", "dispatch", "exec", exec_arg])
        if res.returncode != 0:
            raise RuntimeError(f"Failed to launch app: {res.stderr.strip() or res.stdout.strip()}")
        return {
            "ok": True,
            "app": app,
            "command": command,
            "workspace": workspace,
            "floating": floating,
            "exec_arg": exec_arg,
        }

    def tmux_send(self, session: str, command: str) -> Dict[str, Any]:
        if not shutil.which("tmux"):
            raise RuntimeError("tmux binary not found in PATH.")
        res = self._run(["tmux", "send-keys", "-t", session, command, "C-m"])
        if res.returncode != 0:
            raise RuntimeError(f"tmux send-keys failed: {res.stderr.strip()}")
        return {"ok": True, "session": session, "command": command}

    def tmux_read(self, session: str, lines: int = 100) -> Dict[str, Any]:
        if not shutil.which("tmux"):
            raise RuntimeError("tmux binary not found in PATH.")
        if lines < 1:
            raise ValueError("Parameter 'lines' must be >= 1.")
        res = self._run(["tmux", "capture-pane", "-t", session, "-p", "-S", f"-{lines}"])
        if res.returncode != 0:
            raise RuntimeError(f"tmux capture-pane failed: {res.stderr.strip()}")
        return {"ok": True, "session": session, "lines": lines, "output": res.stdout}

    def set_theme(self, theme_name: str) -> Dict[str, Any]:
        palette = get_theme(theme_name)
        self._current_theme = palette.name

        state_file = Path(
            os.environ.get(
                "OS_AGENT_THEME_FILE",
                str(Path.home() / ".config" / "omarchy" / "current-theme"),
            )
        )
        try:
            state_file.parent.mkdir(parents=True, exist_ok=True)
            state_file.write_text(palette.name + "\n", encoding="utf-8")
        except OSError:
            pass

        if shutil.which("hyprctl"):
            self._run(["hyprctl", "keyword", "general:col.active_border", palette.border_active])
            self._run(["hyprctl", "keyword", "general:col.inactive_border", palette.border_inactive])

        return {
            "ok": True,
            "theme": palette.name,
            "display_name": palette.display_name,
            "palette": palette.to_dict(),
        }

    def get_current_theme(self) -> Dict[str, Any]:
        palette = get_theme(self._current_theme)
        return {
            "theme": palette.name,
            "display_name": palette.display_name,
            "palette": palette.to_dict(),
            "available": sorted(THEMES.keys()),
        }


class MockOSAdapter(OSAdapter):
    """Deterministic in-memory mock adapter for unit tests and dry-run mode."""

    def __init__(self) -> None:
        self.current_theme: str = DEFAULT_THEME
        self.active_workspace: Dict[str, Any] = {"id": 1, "name": "1"}
        self.windows: List[Dict[str, Any]] = [
            {
                "address": "0x55a1b2c3d401",
                "title": "tmux - main",
                "class": "foot",
                "workspace": 1,
                "floating": False,
                "at": [0, 32],
                "size": [1920, 1048],
                "pid": 1001,
            },
            {
                "address": "0x55a1b2c3d402",
                "title": "Chromium",
                "class": "chromium",
                "workspace": 2,
                "floating": False,
                "at": [0, 32],
                "size": [1920, 1048],
                "pid": 1042,
            },
        ]
        self.tmux_buffers: Dict[str, List[str]] = {
            "main": [
                "omarchy@ai-os:~$ uname -a",
                "Linux omarchy-ai 6.12.0-arch1-1 #1 SMP PREEMPT_DYNAMIC x86_64 GNU/Linux",
                "omarchy@ai-os:~$ ",
            ]
        }
        self.launched_apps: List[Dict[str, Any]] = []

    def system_status(self) -> Dict[str, Any]:
        return {
            "cpu": {"cores": 4, "load_1m": 0.25, "load_5m": 0.18, "load_15m": 0.12, "percent": 6.2},
            "ram": {"total_mb": 4096.0, "used_mb": 1024.0, "percent": 25.0},
            "disk": {"total_gb": 32.0, "used_gb": 6.4, "percent": 20.0},
            "uptime_seconds": 360.5,
            "active_workspace": self.active_workspace,
            "vbox_service": "active",
            "theme": self.current_theme,
            "mock": True,
        }

    def list_windows(self) -> List[Dict[str, Any]]:
        return [dict(w) for w in self.windows]

    def window_action(
        self,
        action: str,
        address: Optional[str] = None,
        x: Optional[int] = None,
        y: Optional[int] = None,
        w: Optional[int] = None,
        h: Optional[int] = None,
        workspace: Optional[int | str] = None,
    ) -> Dict[str, Any]:
        dispatcher, arg = validate_window_action(action, address, x, y, w, h, workspace)
        act = action.strip().lower()

        target = None
        if address:
            for win in self.windows:
                if win["address"] == address:
                    target = win
                    break
            if target is None:
                raise ValueError(f"Window with address '{address}' not found.")
        elif self.windows:
            target = self.windows[0]

        if act == "close" and target is not None:
            self.windows = [win for win in self.windows if win["address"] != target["address"]]
        elif act == "togglefloating" and target is not None:
            target["floating"] = not target["floating"]
        elif act == "movewindowpixel" and target is not None and x is not None and y is not None:
            target["at"] = [x, y]
        elif act == "resizewindowpixel" and target is not None and w is not None and h is not None:
            target["size"] = [w, h]
        elif act == "movetoworkspace" and target is not None and workspace is not None:
            target["workspace"] = workspace

        return {
            "ok": True,
            "action": act,
            "dispatcher": dispatcher,
            "arg": arg,
            "mock": True,
        }

    def launch_app(
        self,
        app: str,
        workspace: Optional[int | str] = None,
        floating: bool = False,
    ) -> Dict[str, Any]:
        command = resolve_app_command(app)
        entry = {
            "ok": True,
            "app": app,
            "command": command,
            "workspace": workspace,
            "floating": floating,
            "mock": True,
        }
        self.launched_apps.append(entry)
        return entry

    def tmux_send(self, session: str, command: str) -> Dict[str, Any]:
        buf = self.tmux_buffers.setdefault(session, [])
        buf.append(f"$ {command}")
        buf.append(f"[mock-exec] {command}")
        return {"ok": True, "session": session, "command": command, "mock": True}

    def tmux_read(self, session: str, lines: int = 100) -> Dict[str, Any]:
        if lines < 1:
            raise ValueError("Parameter 'lines' must be >= 1.")
        buf = self.tmux_buffers.get(session, [])
        sliced = buf[-lines:]
        return {
            "ok": True,
            "session": session,
            "lines": lines,
            "output": "\n".join(sliced),
            "mock": True,
        }

    def set_theme(self, theme_name: str) -> Dict[str, Any]:
        palette = get_theme(theme_name)
        self.current_theme = palette.name
        return {
            "ok": True,
            "theme": palette.name,
            "display_name": palette.display_name,
            "palette": palette.to_dict(),
            "mock": True,
        }

    def get_current_theme(self) -> Dict[str, Any]:
        palette = get_theme(self.current_theme)
        return {
            "theme": palette.name,
            "display_name": palette.display_name,
            "palette": palette.to_dict(),
            "available": sorted(THEMES.keys()),
            "mock": True,
        }


def create_adapter(mock: bool | None = None) -> OSAdapter:
    """Create either MockOSAdapter or RealOSAdapter based on config."""
    if is_mock_mode(mock):
        return MockOSAdapter()
    return RealOSAdapter()
