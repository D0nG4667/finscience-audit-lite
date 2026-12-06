"""Demo chart helper intentionally violating palette SSOT for audit showcase."""

from __future__ import annotations

ALERT_COLOR = "#B91C1C"


def get_bar_color() -> str:
    """Return a hardcoded hex color outside theme.py."""
    return ALERT_COLOR
