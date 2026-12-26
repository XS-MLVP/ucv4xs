"""ProbeQueue transaction environment package.

The single native DUT fixture registration lives in the project root
conftest.py; this package hosts the ProbeQueue environment built on the real
native DUT.  env.bundle is the authoritative port map (48 leaves, unique
owner per leaf); env.driver contains the per-interface Toffee SyncDriver
implementations; env.monitor captures immutable same-edge snapshots;
env.agent exposes the transaction-level ProbeQueueEnv used by the root env
fixture.
"""

from dut.ProbeQueue import DUTProbeQueue

from .bundle import (
    Bundle,
    CHANNELS,
    CHANNEL_CHECKPOINTS,
    Direction,
    OWNER_ROLES,
    PORTS,
    OwnershipRegistry,
    PortBindingError,
    actual_leaf_ports,
    bind_probequeue,
    build_schema,
    declared_ownership,
    validate_against_dut,
    verify_declared_ownership,
)
from transactions import (
    AcceptanceRecord,
    PHASE_ACCEPTED,
    PHASE_CANCELLED,
    PHASE_COMPLETED,
    PHASE_OFFERED,
    ProtocolError,
    TransactionStatus,
)
from .agent import ProbeQueueEnv, TransactionHandle
from .driver import (
    EvictDoneDriver,
    EvictDriver,
    LrscDriver,
    PipeReadyDriver,
    ProbeDriver,
    ResetDriver,
    RespDriver,
    ResvsetDriver,
)
from .monitor import ProbeQueueMonitor

__all__ = [
    "AcceptanceRecord",
    "Bundle",
    "CHANNELS",
    "CHANNEL_CHECKPOINTS",
    "DUTProbeQueue",
    "Direction",
    "EvictDoneDriver",
    "EvictDriver",
    "LrscDriver",
    "OWNER_ROLES",
    "PHASE_ACCEPTED",
    "PHASE_CANCELLED",
    "PHASE_COMPLETED",
    "PHASE_OFFERED",
    "PORTS",
    "OwnershipRegistry",
    "PipeReadyDriver",
    "PortBindingError",
    "ProbeDriver",
    "ProbeQueueEnv",
    "ProbeQueueMonitor",
    "ProtocolError",
    "ResetDriver",
    "RespDriver",
    "ResvsetDriver",
    "TransactionHandle",
    "TransactionStatus",
    "actual_leaf_ports",
    "bind_probequeue",
    "build_schema",
    "declared_ownership",
    "validate_against_dut",
    "verify_declared_ownership",
]
