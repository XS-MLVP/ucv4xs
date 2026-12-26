"""Transaction types and public API results for PTWFilterEntry.

All values are plain unsigned integers with the widths declared in
``PTWFilterEntry/component_spec.md`` appendix A.  Constructors reject
out-of-range or non-integer fields at the fixture boundary instead of
silently truncating them.  Mapping-based builders reject unknown or missing
keys instead of filling defaults.

The public environment API distinguishes four lifecycle events:
``offer_*`` drives the request on the legal producer channels, ``accepted``
records whether the independent model predicts/observes the edge acceptance
(the DUT has no allocation-ack output), ``WalkResponse``/``ReplyOutcome``
return immutable samples with this run's sampled widths, and ``finish`` checks
that no accepted walk obligation remains.  Expectations always keep the
specification widths (``WALK_SPEC_WIDTHS``/``NOTICE_SPEC_WIDTHS``); observed
widths never narrow them.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

SLOT_COUNT = 8
VPN_WIDTH = 38
MODE_WIDTH = 2
VALIDIDX_WIDTH = 8

CONTEXT_FIELD_WIDTHS: dict[str, int] = {
    "satp_asid": 16,
    "vsatp_asid": 16,
    "hgatp_vmid": 16,
}

LOOKUP_FIELD_WIDTHS: dict[str, int] = {
    "vpn": VPN_WIDTH,
    "s2xlate": MODE_WIDTH,
    "get_gpa": 1,
}

REPLY_FIELD_WIDTHS: dict[str, int] = {
    "s2xlate": MODE_WIDTH,
    "s1_entry_tag": 35,
    "s1_entry_asid": 16,
    "s1_entry_vmid": 14,
    "s1_entry_n": 1,
    "s1_entry_perm_g": 1,
    "s1_entry_level": 2,
    "s1_addr_low": 3,
    "s1_valididx": VALIDIDX_WIDTH,
    "s2_entry_tag": 38,
    "s2_entry_vmid": 14,
    "s2_entry_n": 1,
    "s2_entry_level": 2,
}

WALK_SPEC_WIDTHS: dict[str, int] = {
    "valid": 1,
    "vpn": VPN_WIDTH,
    "s2xlate": MODE_WIDTH,
}

NOTICE_SPEC_WIDTHS: dict[str, int] = {
    "refill": 1,
    "get_gpa": 1,
}


def _require_int(name: str, value: object, width: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an int, got {value!r}")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name}={value!r} does not fit in {width} bits")
    return value


def _require_fields(
    kind: str,
    fields: object,
    widths: Mapping[str, int],
) -> dict[str, object]:
    if isinstance(fields, (str, bytes)) or not isinstance(fields, Mapping):
        raise TypeError(
            f"{kind} fields must be a mapping, got {type(fields).__name__}"
        )
    names = set(fields)
    expected = set(widths)
    unknown = sorted(names - expected)
    if unknown:
        raise ValueError(f"{kind} has unknown field(s): {unknown}")
    missing = sorted(expected - names)
    if missing:
        raise ValueError(f"{kind} is missing required field(s): {missing}")
    return {name: fields[name] for name in widths}


def _validate_widths(kind: str, obj: object, widths: Mapping[str, int]) -> None:
    for name, width in widths.items():
        _require_int(f"{kind}.{name}", getattr(obj, name), width)


@dataclass(frozen=True)
class Context:
    """Realtime CSR context supplied to the response comparator."""

    satp_asid: int
    vsatp_asid: int
    hgatp_vmid: int

    def __post_init__(self) -> None:
        _validate_widths("context", self, CONTEXT_FIELD_WIDTHS)

    @classmethod
    def from_fields(cls, fields: Mapping[str, object]) -> "Context":
        return cls(**_require_fields("context", fields, CONTEXT_FIELD_WIDTHS))


@dataclass(frozen=True)
class LookupRequest:
    """Candidate submitted on the single-cycle lookup channel."""

    vpn: int
    s2xlate: int
    get_gpa: int

    def __post_init__(self) -> None:
        _validate_widths("lookup", self, LOOKUP_FIELD_WIDTHS)

    @classmethod
    def from_fields(cls, fields: Mapping[str, object]) -> "LookupRequest":
        return cls(**_require_fields("lookup", fields, LOOKUP_FIELD_WIDTHS))


@dataclass(frozen=True)
class ReplyResponse:
    """Single-cycle PTW reply; every field is required when reply is valid."""

    s2xlate: int
    s1_entry_tag: int
    s1_entry_asid: int
    s1_entry_vmid: int
    s1_entry_n: int
    s1_entry_perm_g: int
    s1_entry_level: int
    s1_addr_low: int
    s1_valididx: int
    s2_entry_tag: int
    s2_entry_vmid: int
    s2_entry_n: int
    s2_entry_level: int

    def __post_init__(self) -> None:
        _validate_widths("reply", self, REPLY_FIELD_WIDTHS)

    @classmethod
    def from_fields(cls, fields: Mapping[str, object]) -> "ReplyResponse":
        return cls(**_require_fields("reply", fields, REPLY_FIELD_WIDTHS))

    def valididx_bit(self, index: int) -> int:
        return (self.s1_valididx >> index) & 1


@dataclass(frozen=True)
class WalkObservation:
    """Decoded walk-channel snapshot taken before a rising edge."""

    valid: int
    vpn: int
    s2xlate: int
    valid_width: int | None = None
    vpn_width: int | None = None
    s2xlate_width: int | None = None


@dataclass(frozen=True)
class NoticeObservation:
    """Decoded notice snapshot taken in the same cycle as the reply."""

    refill: int
    get_gpa: int
    refill_width: int | None = None
    get_gpa_width: int | None = None


@dataclass(frozen=True)
class CycleObservation:
    """All observable outputs from one pre-edge snapshot."""

    walk: WalkObservation
    notice: NoticeObservation
    walk_ready: int
    resp_valid: int
    handshake: int


@dataclass(frozen=True)
class CycleExpectation:
    """Independent pre-edge expectation for one cycle.

    ``walk_vpn``/``walk_mode`` are ``None`` when no transaction is selected.
    ``get_gpa`` is ``None`` when the specification says the default slot-0
    flag history is unknown and the value must not be used as a verdict.
    """

    walk_valid: int
    walk_vpn: int | None
    walk_mode: int | None
    handshake: int
    refill: int
    get_gpa: int | None
    resp_valid: int
    hit_count: str


@dataclass(frozen=True)
class LookupTicket:
    """Outcome of offering one lookup on the single-cycle entry channel.

    ``offered_cycle`` is the rising-edge index that sampled the request.
    ``accepted`` is the independent allocation-model prediction; the DUT has
    no allocation confirmation port, so acceptance is proven by later walk
    responses or reply probes.  ``outcome`` is one of ``allocated``,
    ``duplicate``, ``full_rejected`` or ``flush_suppressed``.
    """

    request: LookupRequest
    offered_cycle: int
    outcome: str
    accepted: bool
    slot: int | None


@dataclass(frozen=True)
class WalkResponse:
    """Immutable walk-cycle response with the widths sampled in this run."""

    accepted: bool
    valid: int
    ready: int
    vpn: int | None
    s2xlate: int | None
    expected_slot: int | None
    cycle: int
    valid_width: int | None
    vpn_width: int | None
    s2xlate_width: int | None
    notice_refill: int
    notice_get_gpa: int
    notice_refill_width: int | None
    notice_get_gpa_width: int | None


@dataclass(frozen=True)
class ReplyOutcome:
    """Result of offering one reply on the single-cycle response channel.

    ``hit_slots`` and the expected notice fields are computed from the
    independent model before the edge; the observed notice and sampled widths
    come from the real DUT snapshot taken in the same cycle.
    """

    reply: ReplyResponse
    offered_cycle: int
    accepted: bool
    hit_slots: tuple[int, ...]
    expected_refill: int
    expected_get_gpa: int | None
    judged_get_gpa: bool
    released: bool
    observed_refill: int
    observed_get_gpa: int
    observed_refill_width: int | None
    observed_get_gpa_width: int | None


@dataclass(frozen=True)
class FinishReport:
    """Transaction conservation summary returned by ``env.finish``."""

    cycle: int
    observe_cycles: int
    observed_walk_valid: int
    pending: int
    sent: int
    occupancy: int
    allowed_pending: bool


__all__ = [
    "SLOT_COUNT",
    "VPN_WIDTH",
    "MODE_WIDTH",
    "VALIDIDX_WIDTH",
    "CONTEXT_FIELD_WIDTHS",
    "LOOKUP_FIELD_WIDTHS",
    "REPLY_FIELD_WIDTHS",
    "WALK_SPEC_WIDTHS",
    "NOTICE_SPEC_WIDTHS",
    "Context",
    "LookupRequest",
    "ReplyResponse",
    "WalkObservation",
    "NoticeObservation",
    "CycleObservation",
    "CycleExpectation",
    "LookupTicket",
    "WalkResponse",
    "ReplyOutcome",
    "FinishReport",
]
