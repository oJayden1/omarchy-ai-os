"""Bearer token loading and verification for os-agentd."""

from __future__ import annotations

import hmac
import os
from pathlib import Path

DEFAULT_TOKEN_FILE = "/etc/os-agentd/token"


def load_token(token_override: str | None = None) -> str:
    """Load the Bearer token from override, OS_AGENT_TOKEN env var, or token file."""
    if token_override:
        return token_override.strip()

    env_token = os.environ.get("OS_AGENT_TOKEN", "").strip()
    if env_token:
        return env_token

    token_path = Path(os.environ.get("OS_AGENT_TOKEN_FILE", DEFAULT_TOKEN_FILE))
    if token_path.is_file():
        token = token_path.read_text(encoding="utf-8").strip()
        if token:
            return token

    raise RuntimeError(
        f"os-agentd Bearer token not configured. Set OS_AGENT_TOKEN or create {token_path}."
    )


def verify_bearer_token(authorization_header: str | None, expected_token: str) -> bool:
    """Verify an Authorization: Bearer <token> header in constant time."""
    if not authorization_header or not expected_token:
        return False

    parts = authorization_header.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return False

    provided = parts[1].strip()
    if not provided:
        return False

    return hmac.compare_digest(provided.encode("utf-8"), expected_token.encode("utf-8"))
