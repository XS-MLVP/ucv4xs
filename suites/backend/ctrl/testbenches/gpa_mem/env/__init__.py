"""GPAMem transaction environment package.

The package is split by responsibility:

* bundle.py owns the validated physical-port contract for the 12 real pins;
* transactions.py owns the request/observation types and the per-identity
  offered/accepted/completed/cancelled/outstanding ledger;
* driver.py owns the two disjoint request drivers and the reset controller;
* monitor.py owns the single all-pin SamplingMonitor;
* model.py owns the independent register-level reference model;
* checker.py owns the DIRECT-mode response comparison;
* environment.py assembles exactly one Execution and the single monitor
  consumer that drives the ledger, checker and coverage context.

No module here replaces the real DUT with a Python double, and no module
claims a functional scenario PASS from a facility self-check.
"""

from .bundle import (
    GPAMemBundle,
    build_bundle,
    default_schema,
    validate_schema,
    validate_ownership,
    MissingPortError,
    ExtraPortError,
    DuplicatePortError,
    DirectionMismatchError,
    WidthMismatchError,
    OwnershipConflictError,
    ReadonlyPortError,
    BundleContractError,
    CLOCK_PIN,
    RESET_PIN,
    WRITE_PINS,
    READ_PINS,
    RESPONSE_PINS,
    INPUT_PINS,
    OUTPUT_PINS,
    PORT_DIRECTIONS,
    DRIVER_OWNERSHIP,
    OBSERVER_OWNERSHIP,
    OWNER_BY_FIELD,
)
from .transactions import (
    MASK56,
    MAX_ADDR,
    MAX_OFFSET,
    WRITE,
    READ,
    STATUS_OFFERED,
    STATUS_ACCEPTED,
    STATUS_COMMITTED,
    STATUS_CANCELLED,
    STATUS_COMPLETED,
    STATUS_OPEN,
    STATUS_FAILED,
    EnvironmentProtocolError,
    EnvironmentTimeoutError,
    IncompleteTransactionError,
    WriteRequest,
    ReadRequest,
    ReadObservation,
    TransactionRecord,
    TransactionLedger,
)
from .driver import (
    GPAMemWriteDriver,
    GPAMemReadDriver,
    GPAMemResetController,
    ResetRequest,
)
from .monitor import GPAMemRawSample, GPAMemMonitor
from .model import GPAMemReferenceModel
from .checker import GPAMemChecker
from .environment import (
    GPAMemEnv,
    DEFAULT_TIMEOUT_CYCLES,
    DEFAULT_OBSERVE_CYCLES,
)
from .agent import FinishReport, GPAMemAgent

__all__ = [
    "GPAMemBundle",
    "build_bundle",
    "default_schema",
    "validate_schema",
    "validate_ownership",
    "MissingPortError",
    "ExtraPortError",
    "DuplicatePortError",
    "DirectionMismatchError",
    "WidthMismatchError",
    "OwnershipConflictError",
    "ReadonlyPortError",
    "BundleContractError",
    "CLOCK_PIN",
    "RESET_PIN",
    "WRITE_PINS",
    "READ_PINS",
    "RESPONSE_PINS",
    "INPUT_PINS",
    "OUTPUT_PINS",
    "PORT_DIRECTIONS",
    "DRIVER_OWNERSHIP",
    "OBSERVER_OWNERSHIP",
    "OWNER_BY_FIELD",
    "MASK56",
    "MAX_ADDR",
    "MAX_OFFSET",
    "WRITE",
    "READ",
    "STATUS_OFFERED",
    "STATUS_ACCEPTED",
    "STATUS_COMMITTED",
    "STATUS_CANCELLED",
    "STATUS_COMPLETED",
    "STATUS_OPEN",
    "STATUS_FAILED",
    "EnvironmentProtocolError",
    "EnvironmentTimeoutError",
    "IncompleteTransactionError",
    "WriteRequest",
    "ReadRequest",
    "ReadObservation",
    "TransactionRecord",
    "TransactionLedger",
    "GPAMemWriteDriver",
    "GPAMemReadDriver",
    "GPAMemResetController",
    "ResetRequest",
    "GPAMemRawSample",
    "GPAMemMonitor",
    "GPAMemReferenceModel",
    "GPAMemChecker",
    "GPAMemEnv",
    "DEFAULT_TIMEOUT_CYCLES",
    "DEFAULT_OBSERVE_CYCLES",
    "FinishReport",
    "GPAMemAgent",
]
