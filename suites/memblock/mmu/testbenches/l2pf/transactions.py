"""Cycle-level and transaction-level interfaces for L2TlbPrefetch.

The pin values, widths, and legal domains follow
``ut_project/docs/spec/design/L2TlbPrefetch.md`` and the provided independent
document ``L2TlbPrefetch/component_spec.md``.  ``CycleInputs`` is the complete
set of non-clock pins presented to one rising edge of ``clock``.  The public
transaction types validate legal ranges, unknown fields, and missing fields
before the environment drives any pin.
"""

from collections.abc import Mapping
from dataclasses import dataclass, fields

VPN_WIDTH = 38
CANDIDATE_HIGH_WIDTH = 35
GROUP_PAGES = 8
MODE_WIDTH = 4
S2XLATE_WIDTH = 2
HISTORY_DEPTH = 4
MAX_VPN = (1 << VPN_WIDTH) - 1
SPEC_WIDTHS = (1, VPN_WIDTH, S2XLATE_WIDTH)

_FIELD_WIDTHS = {
    "reset": 1,
    "sfence_valid": 1,
    "satp_changed": 1,
    "vsatp_mode": 4,
    "vsatp_changed": 1,
    "hgatp_mode": 4,
    "hgatp_changed": 1,
    "priv_virt": 1,
    "priv_virt_changed": 1,
    "in_valid": 1,
    "in_vpn": VPN_WIDTH,
    "out_ready": 1,
}

_FLUSH_FIELDS = (
    ("sfence_valid", "sfence"),
    ("satp_changed", "satp_changed"),
    ("vsatp_changed", "vsatp_changed"),
    ("hgatp_changed", "hgatp_changed"),
    ("priv_virt_changed", "priv_virt_changed"),
)

FLUSH_SOURCE_NAMES = tuple(name for name, _ in _FLUSH_FIELDS)


class TransactionValidationError(ValueError):
    """Raised when a public transaction request violates its legal domain."""


class TransactionStateError(RuntimeError):
    """Raised when a transaction lifecycle operation is out of order."""


def _check_field(name, value, width):
    if type(value) is not int:
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if not 0 <= value < (1 << width):
        raise TransactionValidationError(
            f"{name}={value!r} is outside 0..{(1 << width) - 1}"
        )


def _check_edge(edge):
    if type(edge) is not int or edge < 0:
        raise TransactionValidationError(f"edge={edge!r} must be a non-negative int")


def _require_mapping(mapping, *, required, optional=(), name):
    if not isinstance(mapping, Mapping):
        raise TypeError(f"{name} expects a mapping, got {type(mapping).__name__}")
    keys = set(mapping)
    allowed = set(required) | set(optional)
    unknown = sorted(keys - allowed)
    if unknown:
        raise TransactionValidationError(f"{name}: unknown field(s) {unknown}")
    missing = sorted(set(required) - keys)
    if missing:
        raise TransactionValidationError(f"{name}: missing required field(s) {missing}")


def flush_fields(source=None):
    """Return the five flush pin values for a validated source selection."""
    if source is None:
        return {name: 0 for name, _ in _FLUSH_FIELDS}
    if isinstance(source, str):
        if source not in FLUSH_SOURCE_NAMES:
            raise TransactionValidationError(
                f"flush_source={source!r} is not one of {list(FLUSH_SOURCE_NAMES)} or None"
            )
        return {name: int(name == source) for name, _ in _FLUSH_FIELDS}
    raise TypeError(f"flush_source must be a str or None, got {type(source).__name__}")


def independent_candidate_vpn(vpn):
    """Specification-only candidate arithmetic at full 38-bit precision."""
    _check_field("vpn", vpn, VPN_WIDTH)
    high = ((vpn >> 3) + 1) & ((1 << CANDIDATE_HIGH_WIDTH) - 1)
    return high << 3


def independent_s2xlate(*, priv_virt, vsatp_mode, hgatp_mode):
    """Specification-only combinational translation code at full 2-bit precision."""
    _check_field("priv_virt", priv_virt, 1)
    _check_field("vsatp_mode", vsatp_mode, MODE_WIDTH)
    _check_field("hgatp_mode", hgatp_mode, MODE_WIDTH)
    if not priv_virt:
        return 0
    high = 1 if hgatp_mode != 0 else 0
    low = 1 if vsatp_mode != 0 else 0
    return (high << 1) | low


@dataclass(frozen=True)
class CycleInputs:
    """One complete cycle of DUT inputs (clock is owned by the backend)."""

    reset: int = 0
    sfence_valid: int = 0
    satp_changed: int = 0
    vsatp_mode: int = 0
    vsatp_changed: int = 0
    hgatp_mode: int = 0
    hgatp_changed: int = 0
    priv_virt: int = 0
    priv_virt_changed: int = 0
    in_valid: int = 0
    in_vpn: int = 0
    out_ready: int = 0

    def __post_init__(self):
        for item in fields(self):
            _check_field(item.name, getattr(self, item.name), _FIELD_WIDTHS[item.name])

    @classmethod
    def from_mapping(cls, mapping):
        """Build a full cycle from a mapping, rejecting unknown or missing fields."""
        names = tuple(_FIELD_WIDTHS)
        _require_mapping(mapping, required=names, name="CycleInputs")
        return cls(**mapping)

    @property
    def flush(self):
        """Synchronous invalidate OR of the five documented sources."""
        return int(any(getattr(self, name) for name, _ in _FLUSH_FIELDS))

    @property
    def flush_source(self):
        """Return the single source name, ``multi``, or ``None``."""
        active = [label for name, label in _FLUSH_FIELDS if getattr(self, name)]
        if not active:
            return None
        return active[0] if len(active) == 1 else "multi"

    def to_pins(self):
        """Mapping in the exact shape expected by the input Bundle."""
        return {item.name: getattr(self, item.name) for item in fields(self)}


@dataclass(frozen=True)
class SourceRequest:
    """A legal upstream source transaction: one VPN offered at a rising edge."""

    vpn: int

    def __post_init__(self):
        _check_field("vpn", self.vpn, VPN_WIDTH)

    @classmethod
    def from_mapping(cls, mapping):
        """Parse a source request, rejecting unknown or missing fields."""
        _require_mapping(mapping, required=("vpn",), name="SourceRequest")
        return cls(vpn=mapping["vpn"])

    def to_pins(self):
        return {"in_valid": 1, "in_vpn": self.vpn}


@dataclass(frozen=True)
class ModeConfig:
    """Configuration inputs that drive the combinational translation code."""

    priv_virt: int
    vsatp_mode: int
    hgatp_mode: int

    def __post_init__(self):
        _check_field("priv_virt", self.priv_virt, 1)
        _check_field("vsatp_mode", self.vsatp_mode, MODE_WIDTH)
        _check_field("hgatp_mode", self.hgatp_mode, MODE_WIDTH)

    @classmethod
    def from_mapping(cls, mapping):
        """Parse a mode configuration, rejecting unknown or missing fields."""
        required = ("priv_virt", "vsatp_mode", "hgatp_mode")
        _require_mapping(mapping, required=required, name="ModeConfig")
        return cls(**mapping)

    def pins(self):
        return {
            "priv_virt": self.priv_virt,
            "vsatp_mode": self.vsatp_mode,
            "hgatp_mode": self.hgatp_mode,
        }

    def to_pins(self):
        return self.pins()


@dataclass(frozen=True)
class ExpectedResponse:
    """Independent expected response kept at full specification precision."""

    valid: int
    vpn: int | None
    s2xlate: int
    spec_widths: tuple = SPEC_WIDTHS

    def __post_init__(self):
        _check_field("expected.valid", self.valid, 1)
        if self.vpn is not None:
            _check_field("expected.vpn", self.vpn, VPN_WIDTH)
        elif self.valid:
            raise TransactionValidationError("expected valid=1 requires a VPN value")
        _check_field("expected.s2xlate", self.s2xlate, S2XLATE_WIDTH)
        if tuple(self.spec_widths) != SPEC_WIDTHS:
            raise TransactionValidationError(
                f"expected spec_widths must be {SPEC_WIDTHS}, got {self.spec_widths!r}"
            )

    @classmethod
    def for_minimal_offer(cls, request, mode):
        """Fixed-answer oracle for an empty-history request with no flush."""
        if not isinstance(request, SourceRequest):
            raise TypeError(f"request must be SourceRequest, got {type(request).__name__}")
        if not isinstance(mode, ModeConfig):
            raise TypeError(f"mode must be ModeConfig, got {type(mode).__name__}")
        return cls(
            valid=1,
            vpn=independent_candidate_vpn(request.vpn),
            s2xlate=independent_s2xlate(
                priv_virt=mode.priv_virt,
                vsatp_mode=mode.vsatp_mode,
                hgatp_mode=mode.hgatp_mode,
            ),
        )


@dataclass(frozen=True)
class ResponseRecord:
    """One sampled DUT response with its sampled widths and spec-precision oracle."""

    edge: int
    valid: int
    vpn: int | None
    s2xlate: int
    sampled_widths: tuple
    expected: ExpectedResponse

    def __post_init__(self):
        _check_edge(self.edge)
        _check_field("response.valid", self.valid, 1)
        if self.vpn is not None:
            _check_field("response.vpn", self.vpn, VPN_WIDTH)
        _check_field("response.s2xlate", self.s2xlate, S2XLATE_WIDTH)
        if not isinstance(self.expected, ExpectedResponse):
            raise TypeError("response expected must be ExpectedResponse")
        if len(tuple(self.sampled_widths)) != len(SPEC_WIDTHS):
            raise TransactionValidationError(
                f"sampled_widths must have {len(SPEC_WIDTHS)} entries"
            )
        for width in self.sampled_widths:
            if type(width) is not int or width < 0:
                raise TransactionValidationError(
                    f"sampled width {width!r} must be a non-negative int"
                )

    @property
    def widths_match_spec(self):
        return tuple(self.sampled_widths) == self.expected.spec_widths


@dataclass
class TransactionHandle:
    """Tracks offered, accepted, responded, and finished as distinct states."""

    tx_id: int
    request: SourceRequest
    offered: bool = False
    accepted: bool = False
    responded: bool = False
    finished: bool = False
    cancelled: bool = False
    cancel_reason: str | None = None
    offered_edge: int | None = None
    accepted_edge: int | None = None
    responded_edge: int | None = None
    finished_edge: int | None = None
    accepted_edges: tuple = ()
    observation: ResponseRecord | None = None
    response: ResponseRecord | None = None

    def __post_init__(self):
        if not isinstance(self.request, SourceRequest):
            raise TypeError(f"request must be SourceRequest, got {type(self.request).__name__}")
        _check_edge(self.tx_id)
        if self.tx_id < 1:
            raise TransactionValidationError("tx_id must be positive")

    def mark_offered(self, edge):
        if self.offered:
            raise TransactionStateError(f"transaction {self.tx_id} already offered")
        if self.finished:
            raise TransactionStateError(f"transaction {self.tx_id} already finished")
        _check_edge(edge)
        self.offered = True
        self.offered_edge = edge

    def mark_accepted(self, edge):
        if not self.offered:
            raise TransactionStateError(f"transaction {self.tx_id} was not offered")
        if self.accepted:
            raise TransactionStateError(f"transaction {self.tx_id} already accepted")
        if self.cancelled:
            raise TransactionStateError(f"transaction {self.tx_id} was cancelled")
        if self.finished:
            raise TransactionStateError(f"transaction {self.tx_id} already finished")
        _check_edge(edge)
        self.accepted = True
        self.accepted_edge = edge
        self.accepted_edges = self.accepted_edges + (edge,)

    def observe(self, record):
        if not self.offered:
            raise TransactionStateError(f"transaction {self.tx_id} was not offered")
        if self.observation is not None:
            raise TransactionStateError(f"transaction {self.tx_id} already observed")
        if not isinstance(record, ResponseRecord):
            raise TypeError(f"record must be ResponseRecord, got {type(record).__name__}")
        self.observation = record

    def mark_responded(self):
        if not self.offered:
            raise TransactionStateError(f"transaction {self.tx_id} was not offered")
        if self.finished:
            raise TransactionStateError(f"transaction {self.tx_id} already finished")
        if self.response is not None:
            raise TransactionStateError(f"transaction {self.tx_id} response already returned")
        if self.observation is None:
            raise TransactionStateError(f"transaction {self.tx_id} has no observation")
        self.response = self.observation
        self.responded = True
        self.responded_edge = self.observation.edge
        return self.response

    def mark_cancelled(self, edge, reason):
        if not self.offered:
            raise TransactionStateError(f"transaction {self.tx_id} was not offered")
        if self.accepted:
            raise TransactionStateError(f"transaction {self.tx_id} was already accepted")
        if self.finished:
            raise TransactionStateError(f"transaction {self.tx_id} already finished")
        if not isinstance(reason, str) or not reason:
            raise TransactionValidationError("cancel reason must be a non-empty string")
        _check_edge(edge)
        self.cancelled = True
        self.cancel_reason = reason

    def mark_finished(self, edge):
        if not self.offered:
            raise TransactionStateError(f"transaction {self.tx_id} was not offered")
        if self.finished:
            raise TransactionStateError(f"transaction {self.tx_id} already finished")
        _check_edge(edge)
        self.finished = True
        self.finished_edge = edge

    @property
    def outstanding(self):
        if not self.offered or self.finished:
            return False
        if self.accepted or self.cancelled:
            return False
        if self.observation is not None and self.observation.valid == 0:
            return False
        return True

    @property
    def settled(self):
        return self.offered and not self.outstanding


@dataclass(frozen=True)
class FinishReport:
    """Conservation summary returned by the environment finish check."""

    edge: int
    offered: int
    accepted: int
    responded: int
    finished: int
    cancelled: int
    observed_idle_cycles: int
    widths_match_spec: bool
