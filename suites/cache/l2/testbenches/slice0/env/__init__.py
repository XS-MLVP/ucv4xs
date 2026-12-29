"""Slice verification environment package."""

from __future__ import annotations

from .bundle import (
    CHANNEL_SPECS,
    PORT_SPECS,
    ChannelBinding,
    PortContractError,
    PortSpec,
    SlicePorts,
)
from .checker import (
    ResponseIdentity,
    SliceChecker,
    expected_response_identity,
    observed_response_identity,
)
from .drivers import SliceReadyValidDriver
from .model import (
    ARequest,
    CRequest,
    DResponse,
    LedgerNotClosedError,
    LedgerStatus,
    ORACLE_BASIS,
    OracleBasis,
    PrefetchRequest,
    RequestRecord,
    ResetBoundaryError,
    RxSnpRequest,
    SliceModelError,
    SliceReferenceModel,
    TemporalOrderError,
    UnexpectedAcceptanceError,
    UnexpectedResponseError,
)
from .runtime import AcceptedTransaction, CycleObservation, SliceEnv
from .transaction import (
    EmittedTransaction,
    ResponseExpectation,
    ResponseTimeoutError,
    SampledResponse,
    TransactionContractError,
    ValidatedRequest,
    expectation_from_accepted,
    minimal_a_request,
    normalize_request,
    request_channel,
    request_payload_fields,
    validate_fields,
)


def bind_slice_ports(dut):
    """Validate and bind the compiled Slice port surface once."""
    return SlicePorts(dut)


__all__ = [
    "ARequest",
    "AcceptedTransaction",
    "CHANNEL_SPECS",
    "CRequest",
    "ChannelBinding",
    "CycleObservation",
    "DResponse",
    "EmittedTransaction",
    "LedgerNotClosedError",
    "LedgerStatus",
    "ORACLE_BASIS",
    "OracleBasis",
    "PORT_SPECS",
    "PortContractError",
    "PortSpec",
    "PrefetchRequest",
    "RequestRecord",
    "ResetBoundaryError",
    "ResponseExpectation",
    "ResponseIdentity",
    "ResponseTimeoutError",
    "RxSnpRequest",
    "SampledResponse",
    "SliceChecker",
    "SliceEnv",
    "SliceModelError",
    "SlicePorts",
    "SliceReadyValidDriver",
    "SliceReferenceModel",
    "TemporalOrderError",
    "TransactionContractError",
    "UnexpectedAcceptanceError",
    "UnexpectedResponseError",
    "ValidatedRequest",
    "bind_slice_ports",
    "expected_response_identity",
    "expectation_from_accepted",
    "minimal_a_request",
    "normalize_request",
    "observed_response_identity",
    "request_channel",
    "request_payload_fields",
    "validate_fields",
]
