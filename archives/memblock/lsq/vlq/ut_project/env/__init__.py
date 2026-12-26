"""VirtualLoadQueue unit-test environment package.

The project root conftest.py owns fixture registration for the real native
DUT.  env.bundle maps every exported DUT pin to a semantic field with a
single owner; env.driver provides unique channel drivers; env.monitor
captures immutable rising-edge snapshots; env.agent assembles them under one
Execution with the independent checker, functional coverage and the validated
transaction API.
"""

from dut.VirtualLoadQueue import DUTVirtualLoadQueue
from env.bundle import (
    BundleOwnershipError,
    BundleSchemaError,
    OwnershipRegistry,
    PORT_CLAIMS,
    PortBundle,
    PortClaim,
    bind_dut_ports,
    build_schema,
    exported_port_names,
    validate_port_claims,
)
from env.agent import (
    AcceptedRequests,
    CycleOutcome,
    DISPATCH_WIDTH,
    EmittedRequests,
    LQ_SLOT_COUNT,
    LegalDomainError,
    MAX_NUM_LS_ELEM,
    OutputResponse,
    TransactionError,
    VirtualLoadQueueEnv,
    WRITEBACK_WIDTH,
    advance_lq_pointer,
    build_dispatch_request,
    build_redirect_request,
    build_writeback_request,
    minimal_completion_writeback,
    minimal_single_stream_dispatch,
    reset_baseline_expected_outputs,
    single_stream_release_expected,
)

__all__ = [
    "DUTVirtualLoadQueue",
    "BundleOwnershipError",
    "BundleSchemaError",
    "OwnershipRegistry",
    "PORT_CLAIMS",
    "PortBundle",
    "PortClaim",
    "AcceptedRequests",
    "CycleOutcome",
    "DISPATCH_WIDTH",
    "EmittedRequests",
    "LQ_SLOT_COUNT",
    "LegalDomainError",
    "MAX_NUM_LS_ELEM",
    "OutputResponse",
    "TransactionError",
    "VirtualLoadQueueEnv",
    "WRITEBACK_WIDTH",
    "advance_lq_pointer",
    "bind_dut_ports",
    "build_dispatch_request",
    "build_redirect_request",
    "build_schema",
    "build_writeback_request",
    "exported_port_names",
    "minimal_completion_writeback",
    "minimal_single_stream_dispatch",
    "reset_baseline_expected_outputs",
    "single_stream_release_expected",
    "validate_port_claims",
]
