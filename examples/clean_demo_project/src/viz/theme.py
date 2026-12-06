"""Single-source-of-truth immutable palette for the clean demo project."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

PALETTE: Mapping[str, str] = MappingProxyType(
    {
        "primary": "#1B2A4A",
        "alert": "#9E2A2B",
        "positive": "#1F6F5B",
    }
)
