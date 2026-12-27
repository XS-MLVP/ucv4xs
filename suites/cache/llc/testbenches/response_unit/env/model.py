"""Compatibility alias for the ResponseUnit reference model.

The implementation lives at :mod:`suites.cache.llc.testbenches.response_unit.model`, the testbench-level model
role.  Existing environment imports may continue to use this path without
creating a second state-machine implementation.
"""

from __future__ import annotations

from suites.cache.llc.testbenches.response_unit.model import (
    ArbiterState,
    READ_OPCODES,
    ResponseUnitModel,
    SLOT_COUNT,
    SlotState,
    snapshot_differences,
)

__all__ = [
    "ArbiterState",
    "READ_OPCODES",
    "ResponseUnitModel",
    "SLOT_COUNT",
    "SlotState",
    "snapshot_differences",
]
