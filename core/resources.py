"""Resolve bundled application resources in source and frozen builds."""
from __future__ import annotations

import sys
from pathlib import Path


def resource_path(relative_path: str | Path) -> Path:
    """Return an absolute path to a bundled resource."""
    relative = Path(relative_path)
    if relative.is_absolute():
        raise ValueError("resource path must be relative")
    if ".." in relative.parts:
        raise ValueError("resource path cannot escape the resource root")
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    return root / relative
