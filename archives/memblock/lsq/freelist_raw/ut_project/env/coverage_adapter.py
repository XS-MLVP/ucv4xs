"""Adapter that binds BitMapFreeList_1 pin names to the project coverage model."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any, Mapping


def load_project_coverage() -> ModuleType:
    """Load ut_project/coverage.py without relying on the package name lookup."""
    path = Path(__file__).resolve().parent.parent / "coverage.py"
    name = "bitmapfreelist_1_project_coverage"
    module = __import__("sys").modules.get(name)
    if module is not None:
        return module
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load project coverage module from {path}")
    module = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def coverage_pin_map(ports: Any, *, clock: Any = None) -> Mapping[str, Any]:
    """Map coverage model field names to the real bound DUT ports."""
    return {
        "clock": ports.clock if clock is None else clock,
        "reset": ports.reset,
        "freeBitmap": ports.io_freeBitmap,
        "allocateCount": ports.io_allocateCount,
        "canAllocate_0": ports.io_canAllocate_0,
        "canAllocate_1": ports.io_canAllocate_1,
        "canAllocate_2": ports.io_canAllocate_2,
        "allocateSlot_0": ports.io_allocateSlot_0,
        "allocateSlot_1": ports.io_allocateSlot_1,
        "allocateSlot_2": ports.io_allocateSlot_2,
    }
