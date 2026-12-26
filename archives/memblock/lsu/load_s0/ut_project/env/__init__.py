"""LoadUnitS0 verification environment package.

The root conftest owns native DUT fixture registration.  The package exports
its main components lazily to avoid import cycles between the environment
submodules and the root checker module.
"""

from __future__ import annotations

import importlib
from typing import Any

_LAZY_EXPORTS = {
    "ALL_SPECS": ("env.bundle", "ALL_SPECS"),
    "INPUT_SPECS": ("env.bundle", "INPUT_SPECS"),
    "INPUT_SCHEMA": ("env.bundle", "INPUT_SCHEMA"),
    "OUTPUT_SPECS": ("env.bundle", "OUTPUT_SPECS"),
    "OUTPUT_SCHEMA": ("env.bundle", "OUTPUT_SCHEMA"),
    "BundleContractError": ("env.bundle", "BundleContractError"),
    "ClaimConflictError": ("env.bundle", "ClaimConflictError"),
    "DirectionMismatchError": ("env.bundle", "DirectionMismatchError"),
    "DuplicateDriverError": ("env.bundle", "DuplicateDriverError"),
    "DuplicatePortError": ("env.bundle", "DuplicatePortError"),
    "LoadUnitS0Bundle": ("env.bundle", "LoadUnitS0Bundle"),
    "MissingPortError": ("env.bundle", "MissingPortError"),
    "PortDirection": ("env.bundle", "PortDirection"),
    "PortOwnership": ("env.bundle", "PortOwnership"),
    "PortSpec": ("env.bundle", "PortSpec"),
    "WidthMismatchError": ("env.bundle", "WidthMismatchError"),
    "bind_checked_bundle": ("env.bundle", "bind_checked_bundle"),
    "validate_schema_against_dut": ("env.bundle", "validate_schema_against_dut"),
    "zero_bundle_payload": ("env.bundle", "zero_bundle_payload"),
    "ControlDriver": ("env.driver", "ControlDriver"),
    "LaneDriver": ("env.driver", "LaneDriver"),
    "CycleSnapshot": ("env.monitor", "CycleSnapshot"),
    "DutCycleMonitor": ("env.monitor", "DutCycleMonitor"),
    "snapshot_value": ("env.monitor", "snapshot_value"),
    "LANE_NAMES": ("env.agent", "LANE_NAMES"),
    "LoadUnitS0Env": ("env.agent", "LoadUnitS0Env"),
    "LANE_FIELD_WIDTHS": ("transactions", "LANE_FIELD_WIDTHS"),
    "LaneRequest": ("transactions", "LaneRequest"),
    "AcceptedTransaction": ("transactions", "AcceptedTransaction"),
    "PipeOutResponse": ("transactions", "PipeOutResponse"),
    "TransactionError": ("transactions", "TransactionError"),
    "UnknownLaneError": ("transactions", "UnknownLaneError"),
    "PayloadShapeError": ("transactions", "PayloadShapeError"),
    "PayloadTypeError": ("transactions", "PayloadTypeError"),
    "PayloadRangeError": ("transactions", "PayloadRangeError"),
    "ResponseError": ("transactions", "ResponseError"),
    "minimal_payload": ("transactions", "minimal_payload"),
}

__all__ = sorted(_LAZY_EXPORTS)


def __getattr__(name: str) -> Any:
    try:
        module_name, attribute = _LAZY_EXPORTS[name]
    except KeyError as error:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from error
    module = importlib.import_module(module_name)
    value = getattr(module, attribute)
    globals()[name] = value
    return value
