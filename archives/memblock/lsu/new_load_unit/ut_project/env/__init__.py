"""Environment package for the real NewLoadUnit native DUT.

The root conftest.py owns the single pytest fixture registration point.  This
package exposes the validated Toffee Bundle wrapper, unique port ownership
ledger, input drivers, same-edge monitor, formal coverage adapter and the
transaction-level environment used by tests.
"""

from dut.NewLoadUnit import DUTNewLoadUnit

from checker import (
    CheckerError,
    DuplicateResponseError,
    IDENTITY_ORACLE,
    IncompleteTransactionError,
    LedgerEntry,
    TransactionLedger,
    UnexpectedResponseError,
    UnknownTransactionError,
    WritebackChecker,
    ZeroAcceptanceError,
)
from transactions import (
    CycleSnapshot,
    ExpectedWriteback,
    IDENTITY_FIELDS,
    LDIN_FIELD_WIDTHS,
    LDIN_PAYLOAD_FIELDS,
    LdinRequest,
    PendingRequest,
    WRITEBACK_CHANNEL_FLAGS,
    WRITEBACK_REQUIRED_FIELDS,
    WritebackEvent,
)
from .bundle import (
    Bundle,
    BundleValidationError,
    ClaimConflictError,
    DirectionMismatchError,
    DuplicateClaimError,
    ExtraPortError,
    GROUP_PORTS,
    MissingPortError,
    NewLoadUnitBundle,
    OWNER_PORTS,
    OwnershipError,
    OwnershipRegistry,
    PORT_SPECS,
    PortSpec,
    SCHEMA,
    WidthMismatchError,
    actual_port_names,
    bind_bundle,
    schema_for,
    validate_directions_and_widths,
    validate_ownership,
    validate_port_set,
)
from .agent import NewLoadUnitEnv, ResponseTimeoutError
from .coverage_adapter import CoverageAdapter
from .driver import LevelInputDriver, LdinDriver, ResetDriver
from .monitor import build_output_monitor, capture_cycle_snapshot, decode_writeback

__all__ = [
    "Bundle",
    "BundleValidationError",
    "CheckerError",
    "ClaimConflictError",
    "CoverageAdapter",
    "CycleSnapshot",
    "DUTNewLoadUnit",
    "DirectionMismatchError",
    "DuplicateClaimError",
    "DuplicateResponseError",
    "ExpectedWriteback",
    "ExtraPortError",
    "GROUP_PORTS",
    "IDENTITY_FIELDS",
    "IDENTITY_ORACLE",
    "IncompleteTransactionError",
    "LDIN_FIELD_WIDTHS",
    "LDIN_PAYLOAD_FIELDS",
    "LedgerEntry",
    "LevelInputDriver",
    "LdinDriver",
    "LdinRequest",
    "MissingPortError",
    "NewLoadUnitBundle",
    "NewLoadUnitEnv",
    "OWNER_PORTS",
    "OwnershipError",
    "OwnershipRegistry",
    "PORT_SPECS",
    "PendingRequest",
    "PortSpec",
    "ResetDriver",
    "ResponseTimeoutError",
    "SCHEMA",
    "TransactionLedger",
    "UnexpectedResponseError",
    "UnknownTransactionError",
    "WRITEBACK_CHANNEL_FLAGS",
    "WRITEBACK_REQUIRED_FIELDS",
    "WidthMismatchError",
    "WritebackChecker",
    "WritebackEvent",
    "ZeroAcceptanceError",
    "actual_port_names",
    "bind_bundle",
    "build_output_monitor",
    "capture_cycle_snapshot",
    "decode_writeback",
    "schema_for",
    "validate_directions_and_widths",
    "validate_ownership",
    "validate_port_set",
]
