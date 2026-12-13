"""Omarchy-inspired color palettes for os-agentd."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict

THEMES: Dict[str, "ThemePalette"] = {}


@dataclass(frozen=True)
class ThemePalette:
    name: str
    display_name: str
    background: str
    foreground: str
    accent: str
    secondary: str
    urgent: str
    muted: str
    border_active: str
    border_inactive: str

    def to_dict(self) -> dict:
        return asdict(self)


THEMES = {
    "tokyo-night": ThemePalette(
        name="tokyo-night",
        display_name="Tokyo Night",
        background="#1a1b26",
        foreground="#c0caf5",
        accent="#7aa2f7",
        secondary="#bb9af7",
        urgent="#f7768e",
        muted="#565f89",
        border_active="rgba(7aa2f7ee)",
        border_inactive="rgba(565f89aa)",
    ),
    "catppuccin-mocha": ThemePalette(
        name="catppuccin-mocha",
        display_name="Catppuccin Mocha",
        background="#1e1e2e",
        foreground="#cdd6f4",
        accent="#89b4fa",
        secondary="#cba6f7",
        urgent="#f38ba8",
        muted="#6c7086",
        border_active="rgba(89b4faee)",
        border_inactive="rgba(6c7086aa)",
    ),
    "gruvbox-dark": ThemePalette(
        name="gruvbox-dark",
        display_name="Gruvbox Dark",
        background="#282828",
        foreground="#ebdbb2",
        accent="#fabd2f",
        secondary="#83a598",
        urgent="#fb4934",
        muted="#928374",
        border_active="rgba(fabd2fee)",
        border_inactive="rgba(928374aa)",
    ),
}

DEFAULT_THEME = "tokyo-night"


def get_theme(theme_name: str) -> ThemePalette:
    """Return a ThemePalette by name or raise ValueError if unknown."""
    key = theme_name.strip().lower()
    if key not in THEMES:
        valid = ", ".join(sorted(THEMES.keys()))
        raise ValueError(f"Unknown theme '{theme_name}'. Valid themes: {valid}")
    return THEMES[key]
