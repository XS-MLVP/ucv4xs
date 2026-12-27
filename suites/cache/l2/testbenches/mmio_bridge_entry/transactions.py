"""Stimulus, observations and independent edge expectations at the DUT cut."""

from dataclasses import dataclass
from enum import Enum


class Handshake(str, Enum):
    REQUEST = "request"
    TX_REQUEST = "tx_request"
    TX_DATA = "tx_data"
    RX_DATA = "rx_data"
    RESPONSE = "response"


@dataclass(frozen=True)
class Request:
    uid: int
    opcode: int
    size: int
    source: int
    address: int
    mm: bool
    nc: bool
    mask: int
    data: int
    corrupt: bool


@dataclass(frozen=True)
class RxResponse:
    """A peer delivery on the valid-only RXRSP port."""

    source: int
    opcode: int
    error: int
    dbid: int
    credit_type: int
    trace: bool


@dataclass(frozen=True)
class RxData:
    error: int
    data: int
    data_check: int
    poison: int


@dataclass(frozen=True)
class Stimulus:
    request: Request | None = None
    rx_response: RxResponse | None = None
    rx_data: RxData | None = None
    response_ready: bool = False
    tx_request_ready: bool = False
    tx_data_ready: bool = False
    entry_id: int = 0
    credit_grant: bool = False
    reset: bool = False
    # Diagnostic probes can drive a typed RXRSP payload with its valid bit low.
    rx_response_valid: bool = True


@dataclass(frozen=True)
class TxRequest:
    txn_id: int
    opcode: int
    size: int
    address: int
    allow_retry: bool
    order: int
    credit_type: int
    device: bool
    ewa: bool


@dataclass(frozen=True)
class TxData:
    target: int
    txn_id: int
    error: int
    cc_id: int
    data_id: int
    trace: bool
    byte_enable: int
    data: int
    data_check: int
    poison: int


@dataclass(frozen=True)
class Response:
    opcode: int
    size: int
    source: int
    denied: bool
    data: int | None
    corrupt: bool


@dataclass(frozen=True)
class CreditQuery:
    credit_type: int
    source: int


@dataclass(frozen=True)
class Outputs:
    """Public levels and valid payloads, with undefined write response data omitted."""

    request_ready: bool
    rx_data_ready: bool = False
    waiting_for_receipt: bool = False
    is_read: bool = False
    tx_request: TxRequest | None = None
    tx_data: TxData | None = None
    response: Response | None = None
    credit_query: CreditQuery | None = None


@dataclass(frozen=True)
class EdgeExpectation:
    before: Outputs
    after: Outputs
    owner_uid: int | None = None
    fires: frozenset[Handshake] = frozenset()
    checkpoints: frozenset[str] = frozenset()


@dataclass(frozen=True)
class TransactionProgress:
    """Immutable record of the observed history of one offer."""

    epoch: int
    uid: int
    offered_at: int
    accepted_at: int | None
    response_observed_at: int | None
    response_consumed_at: int | None
    released_at: int | None
    cancelled_at: int | None
    tx_requests: int
    rx_data: int
    tx_data: int
    receipt_effects: int


@dataclass(frozen=True)
class ExchangeOutcome:
    """Semantic lifecycle result of one controlled environment exchange.

    ``request_emitted`` describes this API call, while acceptance, response
    return, consumption and release are read only after the supplied independent
    expectation has matched the DUT snapshots.
    """

    outputs: Outputs
    request_emitted: bool = False
    request_accepted: bool = False
    response_returned: bool = False
    response_consumed: bool = False
    finished: bool = False
    progress: TransactionProgress | None = None


@dataclass(frozen=True)
class Completion:
    """Scenario obligations, with a local cycle budget starting at offer."""

    tx_requests: int
    rx_data: int
    tx_data: int
    read_receipt: bool
    budget: int = 24
