"""Phase 1 improvement engine: zero-cost replay, FN/FP forensics, stratified stability, and CI mutation spine."""
from __future__ import annotations

import importlib

__all__ = ["forensics", "mutate", "replay", "stability"]


def __getattr__(name: str):
    if name in __all__:
        return importlib.import_module(f"{__name__}.{name}")
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
