"""Pytest suite for os-agentd REST API, Streamable HTTP MCP, token script, and osctl."""

from __future__ import annotations

import json
import os
import stat
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from os_agentd import osctl
from os_agentd.server import create_app

TEST_TOKEN = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
AUTH_HEADERS = {"Authorization": f"Bearer {TEST_TOKEN}"}
MCP_HEADERS = {
    **AUTH_HEADERS,
    "Accept": "application/json, text/event-stream",
}


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OS_AGENT_MOCK", "1")
    monkeypatch.setenv("OS_AGENT_TOKEN", TEST_TOKEN)
    monkeypatch.delenv("ALLOW_RAW_EXEC", raising=False)
    app = create_app(token=TEST_TOKEN, mock=True)
    with TestClient(app) as test_client:
        yield test_client


def test_health_unauthenticated(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["mock"] is True


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("GET", "/api/v1/status", None),
        ("GET", "/api/v1/windows", None),
        ("POST", "/api/v1/windows/action", {"action": "togglefloating"}),
        ("POST", "/api/v1/apps/launch", {"app": "terminal"}),
        ("POST", "/api/v1/tmux/send", {"session": "main", "command": "ls"}),
        ("GET", "/api/v1/tmux/read", None),
        ("POST", "/api/v1/theme", {"theme_name": "tokyo-night"}),
        ("POST", "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}),
    ],
)
def test_auth_rejection(client: TestClient, method: str, path: str, body: dict | None) -> None:
    # Missing Authorization header
    resp = client.request(method, path, json=body)
    assert resp.status_code == 401

    # Wrong Bearer token
    resp_bad = client.request(
        method,
        path,
        json=body,
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert resp_bad.status_code == 401


def test_rest_system_status(client: TestClient) -> None:
    resp = client.get("/api/v1/status", headers=AUTH_HEADERS)
    assert resp.status_code == 200
    data = resp.json()
    assert "cpu" in data
    assert "ram" in data
    assert "disk" in data
    assert data["uptime_seconds"] > 0
    assert data["active_workspace"]["id"] == 1
    assert data["vbox_service"] == "active"
    assert data["mock"] is True


def test_rest_windows_and_actions(client: TestClient) -> None:
    resp = client.get("/api/v1/windows", headers=AUTH_HEADERS)
    assert resp.status_code == 200
    windows = resp.json()["windows"]
    assert len(windows) == 2
    addr = windows[0]["address"]

    # togglefloating
    r_float = client.post(
        "/api/v1/windows/action",
        headers=AUTH_HEADERS,
        json={"action": "togglefloating", "address": addr},
    )
    assert r_float.status_code == 200
    assert r_float.json()["ok"] is True

    # movewindowpixel
    r_move = client.post(
        "/api/v1/windows/action",
        headers=AUTH_HEADERS,
        json={"action": "movewindowpixel", "address": addr, "x": 100, "y": 200},
    )
    assert r_move.status_code == 200

    # resizewindowpixel
    r_resize = client.post(
        "/api/v1/windows/action",
        headers=AUTH_HEADERS,
        json={"action": "resizewindowpixel", "address": addr, "w": 800, "h": 600},
    )
    assert r_resize.status_code == 200

    # movetoworkspace
    r_ws = client.post(
        "/api/v1/windows/action",
        headers=AUTH_HEADERS,
        json={"action": "movetoworkspace", "address": addr, "workspace": 3},
    )
    assert r_ws.status_code == 200

    # Verify state updated in mock adapter
    updated = client.get("/api/v1/windows", headers=AUTH_HEADERS).json()["windows"][0]
    assert updated["floating"] is True
    assert updated["at"] == [100, 200]
    assert updated["size"] == [800, 600]
    assert updated["workspace"] == 3

    # focus and close
    r_focus = client.post(
        "/api/v1/windows/action",
        headers=AUTH_HEADERS,
        json={"action": "focus", "address": addr},
    )
    assert r_focus.status_code == 200

    r_close = client.post(
        "/api/v1/windows/action",
        headers=AUTH_HEADERS,
        json={"action": "close", "address": addr},
    )
    assert r_close.status_code == 200
    assert len(client.get("/api/v1/windows", headers=AUTH_HEADERS).json()["windows"]) == 1

    # Invalid action -> 400
    r_bad = client.post(
        "/api/v1/windows/action",
        headers=AUTH_HEADERS,
        json={"action": "explode"},
    )
    assert r_bad.status_code == 400


def test_rest_launch_app_allowlist(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    for app_name in ("terminal", "chromium", "btop", "lazygit", "nvim"):
        resp = client.post(
            "/api/v1/apps/launch",
            headers=AUTH_HEADERS,
            json={"app": app_name, "workspace": 2, "floating": True},
        )
        assert resp.status_code == 200
        assert resp.json()["ok"] is True

    # Non-allowlisted app rejected by default
    resp_blocked = client.post(
        "/api/v1/apps/launch",
        headers=AUTH_HEADERS,
        json={"app": "rm -rf /"},
    )
    assert resp_blocked.status_code == 403

    # Allowed when ALLOW_RAW_EXEC=1
    monkeypatch.setenv("ALLOW_RAW_EXEC", "1")
    resp_raw = client.post(
        "/api/v1/apps/launch",
        headers=AUTH_HEADERS,
        json={"app": "htop"},
    )
    assert resp_raw.status_code == 200
    assert resp_raw.json()["command"] == "htop"


def test_rest_tmux_send_and_read(client: TestClient) -> None:
    r_send = client.post(
        "/api/v1/tmux/send",
        headers=AUTH_HEADERS,
        json={"session": "main", "command": "echo hello-omarchy"},
    )
    assert r_send.status_code == 200
    assert r_send.json()["ok"] is True

    r_read = client.get("/api/v1/tmux/read?session=main&lines=20", headers=AUTH_HEADERS)
    assert r_read.status_code == 200
    output = r_read.json()["output"]
    assert "echo hello-omarchy" in output


def test_rest_set_theme(client: TestClient) -> None:
    for theme in ("tokyo-night", "catppuccin-mocha", "gruvbox-dark"):
        resp = client.post(
            "/api/v1/theme",
            headers=AUTH_HEADERS,
            json={"theme_name": theme},
        )
        assert resp.status_code == 200
        assert resp.json()["theme"] == theme

    r_get = client.get("/api/v1/theme", headers=AUTH_HEADERS)
    assert r_get.status_code == 200
    assert r_get.json()["theme"] == "gruvbox-dark"

    r_bad = client.post(
        "/api/v1/theme",
        headers=AUTH_HEADERS,
        json={"theme_name": "invalid-theme"},
    )
    assert r_bad.status_code == 400


def _mcp_call(client: TestClient, method: str, params: dict, req_id: int = 1) -> dict:
    resp = client.post(
        "/mcp",
        headers=MCP_HEADERS,
        json={"jsonrpc": "2.0", "id": req_id, "method": method, "params": params},
    )
    assert resp.status_code == 200
    return resp.json()


def test_mcp_tools_registration_and_invocation(client: TestClient) -> None:
    listed = _mcp_call(client, "tools/list", {})
    tool_names = {t["name"] for t in listed["result"]["tools"]}
    expected_tools = {
        "system_status",
        "list_windows",
        "window_action",
        "launch_app",
        "tmux_send",
        "tmux_read",
        "set_theme",
    }
    assert expected_tools.issubset(tool_names)

    # 1. system_status
    res_status = _mcp_call(client, "tools/call", {"name": "system_status", "arguments": {}}, 2)
    assert res_status["result"].get("isError") is not True
    status_data = json.loads(res_status["result"]["content"][0]["text"])
    assert status_data["mock"] is True

    # 2. list_windows
    res_win = _mcp_call(client, "tools/call", {"name": "list_windows", "arguments": {}}, 3)
    assert res_win["result"].get("isError") is not True

    # 3. window_action
    res_act = _mcp_call(
        client,
        "tools/call",
        {"name": "window_action", "arguments": {"action": "togglefloating", "address": "0x55a1b2c3d401"}},
        4,
    )
    assert res_act["result"].get("isError") is not True

    # 4. launch_app
    res_app = _mcp_call(
        client,
        "tools/call",
        {"name": "launch_app", "arguments": {"app": "terminal", "workspace": 1}},
        5,
    )
    assert res_app["result"].get("isError") is not True

    # 5. tmux_send
    res_send = _mcp_call(
        client,
        "tools/call",
        {"name": "tmux_send", "arguments": {"session": "main", "command": "pwd"}},
        6,
    )
    assert res_send["result"].get("isError") is not True

    # 6. tmux_read
    res_read = _mcp_call(
        client,
        "tools/call",
        {"name": "tmux_read", "arguments": {"session": "main", "lines": 10}},
        7,
    )
    assert res_read["result"].get("isError") is not True
    assert "pwd" in res_read["result"]["content"][0]["text"]

    # 7. set_theme
    res_theme = _mcp_call(
        client,
        "tools/call",
        {"name": "set_theme", "arguments": {"theme_name": "catppuccin-mocha"}},
        8,
    )
    assert res_theme["result"].get("isError") is not True
    assert "catppuccin-mocha" in res_theme["result"]["content"][0]["text"]


def test_init_token_script(tmp_path: Path) -> None:
    script = Path(__file__).resolve().parent.parent / "scripts" / "init-token.sh"
    token_file = tmp_path / "os-agentd" / "token"

    env = os.environ.copy()
    env["OS_AGENT_TOKEN_FILE"] = str(token_file)

    res = subprocess.run(["bash", str(script)], env=env, capture_output=True, text=True, check=False)
    assert res.returncode == 0, res.stderr
    assert token_file.is_file()

    token_val = token_file.read_text(encoding="utf-8").strip()
    assert len(token_val) == 64
    int(token_val, 16)  # valid hex

    mode = stat.S_IMODE(token_file.stat().st_mode)
    assert mode == 0o640

    # Idempotency: re-running does not overwrite existing token
    res2 = subprocess.run(["bash", str(script)], env=env, capture_output=True, text=True, check=False)
    assert res2.returncode == 0
    assert token_file.read_text(encoding="utf-8").strip() == token_val


def test_osctl_commands(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("OS_AGENT_MOCK", "1")
    monkeypatch.setenv("OS_AGENT_TOKEN", TEST_TOKEN)

    assert osctl.main(["token"]) == 0
    out = capsys.readouterr().out
    assert TEST_TOKEN in out
    assert "/mcp" in out

    assert osctl.main(["logs"]) == 0
    assert "journalctl" in capsys.readouterr().out

    assert osctl.main(["fix-vbox", "--no-exec"]) == 0
    assert "mock" in capsys.readouterr().out.lower()
