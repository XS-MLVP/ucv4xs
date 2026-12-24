"""PipeGroupConnect transaction-environment package.

The Bundle layer is the only place that knows the exported pin names.  It
verifies presence, direction and width against the real DUT export, assigns a
single drive/observe owner per physical pin, and reuses Toffee Bundle /
ReadyValid primitives instead of re-implementing them.

The environment layer built on top of it provides the lifecycle fixture API:

* :class:`PipeGroupConnectEnv` - single promoter for one legal cycle;
* :class:`IngressDriver` - the only physical ingress/control writer;
* :class:`UpstreamMock` - the held-until-accepted producer;
* :class:`PipeMonitor` - one same-edge immutable snapshot per edge;
* :class:`PipeModel` - independent expected state machine;
* :class:`PipeChecker` - Toffee Scoreboard comparison;
* :class:`CoverageRecorder` - samples the declared `coverage.py` groups.

Tests consume this package through the root `env` fixture and must not drive
or poll physical pins directly.
"""

from .agent import EnvironmentClosedError, PipeGroupConnectEnv
from .checker import PipeChecker
from .coverage_bridge import CoverageRecorder
from .driver import IngressDriver
from .mock import MockContractError, Offered, UpstreamMock
from .model import PipeModel, all_fire_is_legal, expected_can_acc
from .monitor import PipeMonitor
from .transactions import (
    LANE_MASK_ALL,
    LANES,
    CycleInputs,
    CycleSnapshot,
    EnvContractError,
    IllegalAllFireError,
    ModelState,
    Payload,
)
from .bundle import (
    CONTROL_FIELDS,
    SHARED_FIELDS,
    PipeGroupConnectBundle,
    PortClaim,
    PortClaimError,
    PortMapError,
    PortOwnership,
    PortSpec,
    actual_port_specs,
    build_bundle,
    default_port_ownership,
    expected_port_specs,
    verify_ports,
)

__all__ = [
    "CONTROL_FIELDS",
    "LANES",
    "LANE_MASK_ALL",
    "SHARED_FIELDS",
    "PipeGroupConnectBundle",
    "PipeGroupConnectEnv",
    "EnvironmentClosedError",
    "IngressDriver",
    "UpstreamMock",
    "MockContractError",
    "Offered",
    "PipeMonitor",
    "PipeModel",
    "PipeChecker",
    "CoverageRecorder",
    "CycleInputs",
    "CycleSnapshot",
    "ModelState",
    "EnvContractError",
    "IllegalAllFireError",
    "Payload",
    "all_fire_is_legal",
    "expected_can_acc",
    "PortClaim",
    "PortClaimError",
    "PortMapError",
    "PortOwnership",
    "PortSpec",
    "actual_port_specs",
    "build_bundle",
    "default_port_ownership",
    "expected_port_specs",
    "verify_ports",
]
