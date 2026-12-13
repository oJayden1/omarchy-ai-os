"""FastAPI + Streamable HTTP FastMCP server for os-agentd."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import Any, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field

from os_agentd import __version__
from os_agentd.adapters import OSAdapter, create_adapter, is_mock_mode
from os_agentd.auth import load_token, verify_bearer_token


class WindowActionRequest(BaseModel):
    action: str
    address: Optional[str] = None
    x: Optional[int] = None
    y: Optional[int] = None
    w: Optional[int] = None
    h: Optional[int] = None
    workspace: Optional[int | str] = None


class LaunchAppRequest(BaseModel):
    app: str
    workspace: Optional[int | str] = None
    floating: bool = False


class TmuxSendRequest(BaseModel):
    session: str = "main"
    command: str


class SetThemeRequest(BaseModel):
    theme_name: str = Field(..., description="One of: tokyo-night, catppuccin-mocha, gruvbox-dark")


def create_app(
    adapter: Optional[OSAdapter] = None,
    token: Optional[str] = None,
    mock: Optional[bool] = None,
) -> FastAPI:
    """Build and configure the FastAPI + FastMCP application."""
    resolved_mock = is_mock_mode(mock)
    os_adapter = adapter if adapter is not None else create_adapter(mock=resolved_mock)
    expected_token = load_token(token_override=token)

    mcp = FastMCP(
        "os-agentd",
        streamable_http_path="/mcp",
        json_response=True,
        stateless_http=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )

    @mcp.tool()
    def system_status() -> dict[str, Any]:
        """Return CPU, RAM, disk, uptime, active workspace, and VirtualBox service status."""
        return os_adapter.system_status()

    @mcp.tool()
    def list_windows() -> list[dict[str, Any]]:
        """List open Hyprland windows (parsed from hyprctl clients -j)."""
        return os_adapter.list_windows()

    @mcp.tool()
    def window_action(
        action: str,
        address: Optional[str] = None,
        x: Optional[int] = None,
        y: Optional[int] = None,
        w: Optional[int] = None,
        h: Optional[int] = None,
        workspace: Optional[int | str] = None,
    ) -> dict[str, Any]:
        """Perform a Hyprland window action: focus, close, togglefloating, movewindowpixel, resizewindowpixel, or movetoworkspace."""
        return os_adapter.window_action(
            action=action,
            address=address,
            x=x,
            y=y,
            w=w,
            h=h,
            workspace=workspace,
        )

    @mcp.tool()
    def launch_app(
        app: str,
        workspace: Optional[int | str] = None,
        floating: bool = False,
    ) -> dict[str, Any]:
        """Launch an allowlisted app (terminal, chromium, btop, lazygit, nvim) or custom command if ALLOW_RAW_EXEC=1."""
        return os_adapter.launch_app(app=app, workspace=workspace, floating=floating)

    @mcp.tool()
    def tmux_send(session: str = "main", command: str = "") -> dict[str, Any]:
        """Send a command to a Tmux session."""
        return os_adapter.tmux_send(session=session, command=command)

    @mcp.tool()
    def tmux_read(session: str = "main", lines: int = 100) -> dict[str, Any]:
        """Capture recent pane output from a Tmux session."""
        return os_adapter.tmux_read(session=session, lines=lines)

    @mcp.tool()
    def set_theme(theme_name: str) -> dict[str, Any]:
        """Switch between Omarchy-inspired themes: tokyo-night, catppuccin-mocha, or gruvbox-dark."""
        return os_adapter.set_theme(theme_name=theme_name)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        async with mcp.session_manager.run():
            yield

    app = FastAPI(
        title="os-agentd",
        version=__version__,
        description="Omarchy AI OS Control Daemon",
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def bearer_auth_middleware(request: Request, call_next):
        path = request.url.path
        if path.startswith("/api/v1") or path == "/mcp" or path.startswith("/mcp/"):
            auth_header = request.headers.get("Authorization")
            if not verify_bearer_token(auth_header, expected_token):
                return JSONResponse(status_code=401, content={"detail": "Unauthorized"})
        return await call_next(request)

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "mock": resolved_mock, "version": __version__}

    @app.get("/api/v1/status")
    def api_system_status() -> dict[str, Any]:
        return os_adapter.system_status()

    @app.get("/api/v1/windows")
    def api_list_windows() -> dict[str, Any]:
        try:
            return {"windows": os_adapter.list_windows()}
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/api/v1/windows/action")
    def api_window_action(payload: WindowActionRequest) -> dict[str, Any]:
        try:
            return os_adapter.window_action(
                action=payload.action,
                address=payload.address,
                x=payload.x,
                y=payload.y,
                w=payload.w,
                h=payload.h,
                workspace=payload.workspace,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/api/v1/apps/launch")
    def api_launch_app(payload: LaunchAppRequest) -> dict[str, Any]:
        try:
            return os_adapter.launch_app(
                app=payload.app,
                workspace=payload.workspace,
                floating=payload.floating,
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/api/v1/tmux/send")
    def api_tmux_send(payload: TmuxSendRequest) -> dict[str, Any]:
        try:
            return os_adapter.tmux_send(session=payload.session, command=payload.command)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.get("/api/v1/tmux/read")
    def api_tmux_read(
        session: str = Query(default="main"),
        lines: int = Query(default=100, ge=1, le=5000),
    ) -> dict[str, Any]:
        try:
            return os_adapter.tmux_read(session=session, lines=lines)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/api/v1/theme")
    def api_set_theme(payload: SetThemeRequest) -> dict[str, Any]:
        try:
            return os_adapter.set_theme(theme_name=payload.theme_name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/v1/theme")
    def api_get_theme() -> dict[str, Any]:
        return os_adapter.get_current_theme()

    app.mount("/", mcp.streamable_http_app())
    return app


def main() -> None:
    host = os.environ.get("OS_AGENT_HOST", "0.0.0.0")
    port = int(os.environ.get("OS_AGENT_PORT", "8765"))
    app = create_app()
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
