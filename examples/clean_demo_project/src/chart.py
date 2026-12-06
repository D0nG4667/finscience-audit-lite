"""Clean chart helper reading colors strictly from viz/theme.py."""

from __future__ import annotations

from viz.theme import PALETTE


def get_bar_color() -> str:
    """Return the governed alert token from the immutable palette."""
    return PALETTE["alert"]
