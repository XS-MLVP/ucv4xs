"""Real DUT binding and transaction environment for BitMapFreeList_3.

Every exported DUT port is declared once in `env.bundle.PORT_SPECS` and
bound through Toffee `Bundle.bind(..., Field(...))` with direction, width
and unique-ownership (claim) checks.

``BitMapFreeListEnv`` owns one Toffee `Execution` with the single input
Driver, pre-edge/post-edge SamplingMonitors, the independent checker/ledger
and the formal `BitMapFreeListCoverage` groups.  Tests use the transaction
methods (`reset`, `step`, `idle`, `allocate`, `release`, `finish`)
and never touch raw pins or private state.
"""

from toffee import Execution

from coverage import BitMapFreeListCoverage
from dut.BitMapFreeList_3 import DUTBitMapFreeList_3

from .bundle import (
    DUTPortBundle,
    PortClaim,
    PortClaimRegistry,
    PortSpec,
    PORT_SPECS,
    PORT_SPEC_BY_NAME,
    PORT_SPEC_BY_PORT,
    bind_dut_ports,
    validate_port_contract,
    verify_dut_ports,
)
from .driver import BitMapFreeListDriver
from .monitor import build_post_edge_monitor, build_stable_monitor
from .agent import BitMapFreeListEnv

DUT_CLASS = DUTBitMapFreeList_3


def bind_real_dut(dut, *, claims=None):
    """Bind the real exported DUT ports through the owned Toffee Bundle."""
    return bind_dut_ports(dut, claims=claims)


def coverage_execution(backend):
    """Build the coverage recorder and Execution registering formal groups.

    Kept for compatibility with coverage-model callers; the full environment
    uses BitMapFreeListEnv which registers the same formal groups together
    with its driver/monitors in one Execution.
    """
    recorder = BitMapFreeListCoverage()
    execution = Execution(backend, coverage=list(recorder.groups.values()))
    return recorder, execution


__all__ = [
    "DUTBitMapFreeList_3",
    "DUT_CLASS",
    "DUTPortBundle",
    "PortClaim",
    "PortClaimRegistry",
    "PortSpec",
    "PORT_SPECS",
    "PORT_SPEC_BY_NAME",
    "PORT_SPEC_BY_PORT",
    "bind_dut_ports",
    "bind_real_dut",
    "validate_port_contract",
    "verify_dut_ports",
    "BitMapFreeListDriver",
    "build_stable_monitor",
    "build_post_edge_monitor",
    "BitMapFreeListEnv",
    "coverage_execution",
]
