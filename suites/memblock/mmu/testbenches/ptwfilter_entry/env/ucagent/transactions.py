"""Public transaction API for PTWFilterEntry_1.

This module owns transaction identity, payload validation (legal ranges, unknown
fields and missing fields) and independent minimal expectations.  The test
environment owns pin binding, clock driving, driver/monitor stepping and
snapshot sampling.  Tests call these methods; they never drive physical pins or
advance an Execution themselves.

Four separate phases are represented explicitly:

1. **offered**: a request was placed on the DUT input pins for one sampling
   cycle (``RequestOffer``).  The API echoes the logical fields and the actual
   driven port values so original bytes stay bound to the transaction identity.
2. **accepted**: the DUT consumed an offer at the contract sampling edge.
   ``TransactionExchange.handshake_acceptances`` records the unambiguous
   ``valid && ready`` Issue handshake.  Ingress has no ready: for a valid
   ingress offer the API records ``edge_sampled_ingress`` (sampled on the
   rising edge, not cancelled by reset/flush); whether a *new record* is
   allocated still depends on dedup/suppression/capacity per
   ``component_spec.md#P-ALLOC`` and is decided by the independent oracle from
   the Ticket values, never assumed from raw pins.
3. **response**: an observed DUT output channel (Ticket, Issue, Result,
   Notice).  Every response object records the actual sampled field widths of
   this run and keeps the specification widths separately; it never silently
   clips expected values to the sampled width.
4. **finished**: ``finish()`` checks per-API obligations (no Early accepted
   without observing its contract next-cycle Notice window, no open wait) and
   optional idle quiescence.  It never fabricates responses, resets the DUT or
   issues unrequested plans to clear obligations.

Minimal legal transactions and their fixed-answer expectations (derived from
``PTWFilterEntry_1/component_spec.md`` and the verification specification) are
exposed so basic API tests always have an independent expected value even when
the optional reference-model stage is disabled.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, ClassVar, Mapping

__all__ = [
    "TransactionValidationError",
    "TransactionTimeout",
    "TransactionNotSettled",
    "IngressRequest",
    "ReplyTransaction",
    "EarlyTransaction",
    "ContextSelection",
    "TicketResponse",
    "IssueResponse",
    "ResultResponse",
    "NoticeResponse",
    "RequestOffer",
    "AcceptanceEvent",
    "TransactionExchange",
    "EarlyExchange",
    "FinishReport",
    "IndependentExpectation",
    "PTWFilterEntryTransactions",
    "MINIMAL_LANE",
    "MINIMAL_VPN",
    "minimal_legal_ingress",
    "minimal_legal_reply",
    "minimal_legal_early",
    "minimal_independent_expectations",
]


class TransactionValidationError(ValueError):
    """Raised when a transaction is malformed (unknown/missing field, bad range)."""


class TransactionTimeout(TimeoutError):
    """Raised when a bounded wait ends before the requested contract event."""


class TransactionNotSettled(RuntimeError):
    """Raised when finish() detects an unsettled API-level obligation."""


INGRESS_FIELD_WIDTHS = MappingProxyType({
    "lane": 2,
    "vpn": 38,
    "s2xlate": 2,
    "get_gpa": 1,
    "from_hw_prefetch": 1,
    "valid": 1,
})

REPLY_FIELD_WIDTHS = MappingProxyType({
    "valid": 1,
    "s2xlate": 2,
    "s1_entry_tag": 35,
    "s1_entry_asid": 16,
    "s1_entry_vmid": 14,
    "s1_entry_n": 1,
    "s1_entry_perm_g": 1,
    "s1_entry_level": 2,
    "s1_addr_low": 3,
    "valididx": 8,
    "s2_entry_tag": 38,
    "s2_entry_vmid": 14,
    "s2_entry_n": 1,
    "s2_entry_level": 2,
})

EARLY_FIELD_WIDTHS = MappingProxyType({
    "valid": 1,
    "s2xlate": 2,
    "s1_entry_tag": 35,
    "s1_addr_low": 3,
    "s2_entry_tag": 38,
})

CONTEXT_FIELD_WIDTHS = MappingProxyType({
    "satp_asid": 16,
    "vsatp_asid": 16,
    "hgatp_vmid": 16,
})

OUTPUT_PORT_WIDTHS = MappingProxyType({
    "io_ptw_req_0_valid": 1,
    "io_ptw_req_0_bits_vpn": 38,
    "io_ptw_req_0_bits_s2xlate": 2,
    "io_hint_req_0_id": 4,
    "io_hint_req_0_full": 1,
    "io_hint_req_1_id": 4,
    "io_hint_req_1_full": 1,
    "io_hint_req_2_id": 4,
    "io_hint_req_2_full": 1,
    "io_hint_resp_valid": 1,
    "io_hint_resp_bits_id": 4,
    "io_hint_resp_bits_replay_all": 1,
    "io_fastHint_valid": 1,
    "io_fastHint_bits_id": 4,
    "io_refill": 1,
    "io_getGpa": 1,
    "io_fromHwPrefetch": 1,
})

_INPUT_PORT_SUFFIXES = (
    "valid",
    "bits_vpn",
    "bits_s2xlate",
    "bits_getGpa",
    "bits_fromHwPrefetch",
)

DRIVEN_INPUT_PORT_NAMES = (
    "reset",
    "io_csr_satp_asid",
    "io_csr_vsatp_asid",
    "io_csr_hgatp_vmid",
    *(
        f"io_tlb_req_{lane}_{suffix}"
        for lane in range(4)
        for suffix in _INPUT_PORT_SUFFIXES
    ),
    "io_ptw_req_0_ready",
    "io_ptw_resp_valid",
    "io_ptw_resp_bits_s2xlate",
    "io_ptw_resp_bits_s1_entry_tag",
    "io_ptw_resp_bits_s1_entry_asid",
    "io_ptw_resp_bits_s1_entry_vmid",
    "io_ptw_resp_bits_s1_entry_n",
    "io_ptw_resp_bits_s1_entry_perm_g",
    "io_ptw_resp_bits_s1_entry_level",
    "io_ptw_resp_bits_s1_addr_low",
    *(f"io_ptw_resp_bits_s1_valididx_{bit}" for bit in range(8)),
    "io_ptw_resp_bits_s2_entry_tag",
    "io_ptw_resp_bits_s2_entry_vmid",
    "io_ptw_resp_bits_s2_entry_n",
    "io_ptw_resp_bits_s2_entry_level",
    "io_flush",
    "io_fastResp_valid",
    "io_fastResp_bits_s2xlate",
    "io_fastResp_bits_s1_entry_tag",
    "io_fastResp_bits_s1_addr_low",
    "io_fastResp_bits_s2_entry_tag",
)


def _as_uint(name: str, value: Any, width: int) -> int:
    """Validate an unsigned integer field of the given bit width."""
    if isinstance(value, bool):
        value = int(value)
    if type(value) is not int:
        raise TransactionValidationError(
            f"{name} must be an integer, got {type(value).__name__}: {value!r}"
        )
    upper = (1 << width) - 1
    if not 0 <= value <= upper:
        raise TransactionValidationError(
            f"{name} must be a {width}-bit unsigned value (0..{upper}), got {value}"
        )
    return value


def _validated_fields(class_name: str, mapping: Any, widths: Mapping[str, int]) -> dict[str, int]:
    """Require an exact field set and validate every value against its spec width."""
    if not isinstance(mapping, Mapping):
        raise TransactionValidationError(
            f"{class_name}.from_mapping expects a mapping, got {type(mapping).__name__}"
        )
    keys = set(mapping.keys())
    expected = set(widths.keys())
    unknown = sorted(keys - expected)
    missing = sorted(expected - keys)
    if unknown or missing:
        parts = []
        if unknown:
            parts.append(f"unknown fields {unknown}")
        if missing:
            parts.append(f"missing fields {missing}")
        raise TransactionValidationError(f"{class_name} rejected: " + "; ".join(parts))
    return {
        name: _as_uint(f"{class_name}.{name}", mapping[name], width)
        for name, width in widths.items()
    }


def _as_bit(name: str, value: Any) -> int:
    return _as_uint(name, value, 1)


def _require_positive_int(name: str, value: Any) -> int:
    if isinstance(value, bool) or type(value) is not int:
        raise TransactionValidationError(f"{name} must be an integer, got {value!r}")
    if value < 1:
        raise TransactionValidationError(f"{name} must be >= 1, got {value}")
    return value


def _require_nonnegative_int(name: str, value: Any) -> int:
    if isinstance(value, bool) or type(value) is not int:
        raise TransactionValidationError(f"{name} must be an integer, got {value!r}")
    if value < 0:
        raise TransactionValidationError(f"{name} must be >= 0, got {value}")
    return value


@dataclass(frozen=True)
class IngressRequest:
    """One TLB ingress request for a single lane."""

    lane: int
    vpn: int
    s2xlate: int
    get_gpa: int
    from_hw_prefetch: int
    valid: int

    WIDTHS: ClassVar[Mapping[str, int]] = INGRESS_FIELD_WIDTHS

    def __post_init__(self):
        for name, width in self.WIDTHS.items():
            object.__setattr__(self, name, _as_uint(f"IngressRequest.{name}", getattr(self, name), width))

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> "IngressRequest":
        return cls(**_validated_fields(cls.__name__, mapping, cls.WIDTHS))

    def as_dict(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in self.WIDTHS}

    def to_fields(self) -> dict[str, int]:
        prefix = f"io_tlb_req_{self.lane}_bits_"
        return {
            f"io_tlb_req_{self.lane}_valid": self.valid,
            f"{prefix}vpn": self.vpn,
            f"{prefix}s2xlate": self.s2xlate,
            f"{prefix}getGpa": self.get_gpa,
            f"{prefix}fromHwPrefetch": self.from_hw_prefetch,
        }


@dataclass(frozen=True)
class ReplyTransaction:
    """One PTW ordinary Reply payload (combinational, no ready)."""

    valid: int
    s2xlate: int
    s1_entry_tag: int
    s1_entry_asid: int
    s1_entry_vmid: int
    s1_entry_n: int
    s1_entry_perm_g: int
    s1_entry_level: int
    s1_addr_low: int
    valididx: int
    s2_entry_tag: int
    s2_entry_vmid: int
    s2_entry_n: int
    s2_entry_level: int

    WIDTHS: ClassVar[Mapping[str, int]] = REPLY_FIELD_WIDTHS

    def __post_init__(self):
        for name, width in self.WIDTHS.items():
            object.__setattr__(self, name, _as_uint(f"ReplyTransaction.{name}", getattr(self, name), width))

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> "ReplyTransaction":
        return cls(**_validated_fields(cls.__name__, mapping, cls.WIDTHS))

    def as_dict(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in self.WIDTHS}

    def to_fields(self) -> dict[str, int]:
        fields = {
            "io_ptw_resp_valid": self.valid,
            "io_ptw_resp_bits_s2xlate": self.s2xlate,
            "io_ptw_resp_bits_s1_entry_tag": self.s1_entry_tag,
            "io_ptw_resp_bits_s1_entry_asid": self.s1_entry_asid,
            "io_ptw_resp_bits_s1_entry_vmid": self.s1_entry_vmid,
            "io_ptw_resp_bits_s1_entry_n": self.s1_entry_n,
            "io_ptw_resp_bits_s1_entry_perm_g": self.s1_entry_perm_g,
            "io_ptw_resp_bits_s1_entry_level": self.s1_entry_level,
            "io_ptw_resp_bits_s1_addr_low": self.s1_addr_low,
            "io_ptw_resp_bits_s2_entry_tag": self.s2_entry_tag,
            "io_ptw_resp_bits_s2_entry_vmid": self.s2_entry_vmid,
            "io_ptw_resp_bits_s2_entry_n": self.s2_entry_n,
            "io_ptw_resp_bits_s2_entry_level": self.s2_entry_level,
        }
        for bit in range(8):
            fields[f"io_ptw_resp_bits_s1_valididx_{bit}"] = (self.valididx >> bit) & 1
        return fields


@dataclass(frozen=True)
class EarlyTransaction:
    """One fast-return Early payload sampled for a one-cycle-delayed Notice."""

    valid: int
    s2xlate: int
    s1_entry_tag: int
    s1_addr_low: int
    s2_entry_tag: int

    WIDTHS: ClassVar[Mapping[str, int]] = EARLY_FIELD_WIDTHS

    def __post_init__(self):
        for name, width in self.WIDTHS.items():
            object.__setattr__(self, name, _as_uint(f"EarlyTransaction.{name}", getattr(self, name), width))

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> "EarlyTransaction":
        return cls(**_validated_fields(cls.__name__, mapping, cls.WIDTHS))

    def as_dict(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in self.WIDTHS}

    def to_fields(self) -> dict[str, int]:
        return {
            "io_fastResp_valid": self.valid,
            "io_fastResp_bits_s2xlate": self.s2xlate,
            "io_fastResp_bits_s1_entry_tag": self.s1_entry_tag,
            "io_fastResp_bits_s1_addr_low": self.s1_addr_low,
            "io_fastResp_bits_s2_entry_tag": self.s2_entry_tag,
        }


@dataclass(frozen=True)
class ContextSelection:
    """Real-time CSR context inputs (held across cycles like CSR registers)."""

    satp_asid: int
    vsatp_asid: int
    hgatp_vmid: int

    WIDTHS: ClassVar[Mapping[str, int]] = CONTEXT_FIELD_WIDTHS

    def __post_init__(self):
        for name, width in self.WIDTHS.items():
            object.__setattr__(self, name, _as_uint(f"ContextSelection.{name}", getattr(self, name), width))

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> "ContextSelection":
        return cls(**_validated_fields(cls.__name__, mapping, cls.WIDTHS))

    def as_dict(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in self.WIDTHS}

    def to_fields(self) -> dict[str, int]:
        return {
            "io_csr_satp_asid": self.satp_asid,
            "io_csr_vsatp_asid": self.vsatp_asid,
            "io_csr_hgatp_vmid": self.hgatp_vmid,
        }


def _sample_outputs(obs: Any, port_map: Mapping[str, str]):
    values: dict[str, int] = {}
    widths: dict[str, int] = {}
    spec: dict[str, int] = {}
    for field_name, port_name in port_map.items():
        if port_name not in OUTPUT_PORT_WIDTHS:
            raise TransactionValidationError(f"unknown output port {port_name!r}")
        values[field_name] = obs.output_int(port_name)
        widths[field_name] = obs.output_width(port_name)
        spec[field_name] = OUTPUT_PORT_WIDTHS[port_name]
    return values, MappingProxyType(widths), MappingProxyType(spec)


def _width_mismatches(widths: Mapping[str, int], spec: Mapping[str, int]):
    return {
        name: (spec[name], widths.get(name))
        for name in spec
        if widths.get(name) != spec[name]
    }


@dataclass(frozen=True)
class TicketResponse:
    """Combinational Ticket hint for one ingress lane (lanes 0..2 only)."""

    lane: int
    cycle: int
    ticket_id: int
    ticket_full: int
    sampled_widths: Mapping[str, int]
    spec_widths: Mapping[str, int]

    @property
    def width_mismatches(self) -> dict[str, tuple[int, int | None]]:
        return _width_mismatches(self.sampled_widths, self.spec_widths)


@dataclass(frozen=True)
class IssueResponse:
    """Issue channel observation (DUT offers valid; PTW accepts with ready)."""

    cycle: int
    valid: int
    ready: int
    vpn: int
    s2xlate: int
    sampled_widths: Mapping[str, int]
    spec_widths: Mapping[str, int]

    @property
    def accepted(self) -> bool:
        return bool(self.valid == 1 and self.ready == 1)

    @property
    def width_mismatches(self) -> dict[str, tuple[int, int | None]]:
        return _width_mismatches(self.sampled_widths, self.spec_widths)


@dataclass(frozen=True)
class ResultResponse:
    """Reply/Result combinational response; attributes and id are valid-gated."""

    cycle: int
    refill: int
    hint_resp_valid: int
    response_id: int
    replay_all: int
    get_gpa: int
    from_hw_prefetch: int
    sampled_widths: Mapping[str, int]
    spec_widths: Mapping[str, int]

    @property
    def hit(self) -> bool:
        return bool(self.hint_resp_valid == 1)

    @property
    def attributes_valid(self) -> bool:
        return self.hit

    @property
    def width_mismatches(self) -> dict[str, tuple[int, int | None]]:
        return _width_mismatches(self.sampled_widths, self.spec_widths)

    def observed_fields(self, *, include_gated: bool = True) -> dict[str, int]:
        data = {
            "refill": self.refill,
            "hint_resp_valid": self.hint_resp_valid,
        }
        if include_gated and self.hint_resp_valid == 1:
            data.update({
                "response_id": self.response_id,
                "replay_all": self.replay_all,
                "get_gpa": self.get_gpa,
                "from_hw_prefetch": self.from_hw_prefetch,
            })
        return data


@dataclass(frozen=True)
class NoticeResponse:
    """Notice observation; notice_id is only consumed when valid == 1."""

    cycle: int
    valid: int
    notice_id: int
    sampled_widths: Mapping[str, int]
    spec_widths: Mapping[str, int]

    @property
    def width_mismatches(self) -> dict[str, tuple[int, int | None]]:
        return _width_mismatches(self.sampled_widths, self.spec_widths)

    def observed_fields(self, *, include_gated: bool = True) -> dict[str, int]:
        data = {"valid": self.valid}
        if include_gated and self.valid == 1:
            data["notice_id"] = self.notice_id
        return data


def _ticket_from_observation(obs: Any, lane: int) -> TicketResponse:
    if lane not in (0, 1, 2):
        raise TransactionValidationError(
            f"Ticket for lane {lane} is not exported; only lanes 0..2 have "
            "io_hint_req_*_id/full (component_spec.md appendix A)"
        )
    values, widths, spec = _sample_outputs(obs, {
        "ticket_id": f"io_hint_req_{lane}_id",
        "ticket_full": f"io_hint_req_{lane}_full",
    })
    return TicketResponse(
        lane=lane,
        cycle=obs.cycle,
        ticket_id=values["ticket_id"],
        ticket_full=values["ticket_full"],
        sampled_widths=widths,
        spec_widths=spec,
    )


def _issue_from_observation(obs: Any) -> IssueResponse:
    values, widths, spec = _sample_outputs(obs, {
        "valid": "io_ptw_req_0_valid",
        "vpn": "io_ptw_req_0_bits_vpn",
        "s2xlate": "io_ptw_req_0_bits_s2xlate",
    })
    return IssueResponse(
        cycle=obs.cycle,
        valid=values["valid"],
        ready=obs.input_int("io_ptw_req_0_ready"),
        vpn=values["vpn"],
        s2xlate=values["s2xlate"],
        sampled_widths=widths,
        spec_widths=spec,
    )


def _result_from_observation(obs: Any) -> ResultResponse:
    values, widths, spec = _sample_outputs(obs, {
        "refill": "io_refill",
        "hint_resp_valid": "io_hint_resp_valid",
        "response_id": "io_hint_resp_bits_id",
        "replay_all": "io_hint_resp_bits_replay_all",
        "get_gpa": "io_getGpa",
        "from_hw_prefetch": "io_fromHwPrefetch",
    })
    return ResultResponse(
        cycle=obs.cycle,
        refill=values["refill"],
        hint_resp_valid=values["hint_resp_valid"],
        response_id=values["response_id"],
        replay_all=values["replay_all"],
        get_gpa=values["get_gpa"],
        from_hw_prefetch=values["from_hw_prefetch"],
        sampled_widths=widths,
        spec_widths=spec,
    )


def _notice_from_observation(obs: Any) -> NoticeResponse:
    values, widths, spec = _sample_outputs(obs, {
        "valid": "io_fastHint_valid",
        "notice_id": "io_fastHint_bits_id",
    })
    return NoticeResponse(
        cycle=obs.cycle,
        valid=values["valid"],
        notice_id=values["notice_id"],
        sampled_widths=widths,
        spec_widths=spec,
    )


@dataclass(frozen=True)
class RequestOffer:
    """An offered request: logical fields plus actual driven port values."""

    kind: str
    uid: int
    cycle: int
    fields: Mapping[str, int]
    driven: Mapping[str, int]

    @property
    def valid(self) -> bool:
        return bool(self.fields.get("valid", 0))


@dataclass(frozen=True)
class AcceptanceEvent:
    """A contract acceptance observed at a clock edge."""

    kind: str
    cycle: int
    basis: str
    fields: Mapping[str, int]
    uid: int | None = None


@dataclass(frozen=True)
class TransactionExchange:
    """One cycle of transaction activity: offers, acceptances and responses."""

    cycle: int
    observation: Any
    offers: tuple[RequestOffer, ...]
    handshake_acceptances: tuple[AcceptanceEvent, ...]
    edge_sampled_ingress: tuple[RequestOffer, ...]
    cancelled_ingress: tuple[RequestOffer, ...]
    ignored_ingress: tuple[RequestOffer, ...]
    tickets: Mapping[int, TicketResponse]
    issue: IssueResponse
    result: ResultResponse
    notice: NoticeResponse
    context: ContextSelection
    issue_ready: int
    flush: int
    reset: int
    sampled_widths: Mapping[str, int]
    spec_widths: Mapping[str, int]
    driven_port_values: Mapping[str, int]
    pending_notice_before: bool
    pending_notice_after: bool

    @property
    def accepted(self) -> tuple[AcceptanceEvent, ...]:
        """Observed handshake acceptances (currently the Issue valid&&ready edge)."""
        return self.handshake_acceptances

    @property
    def issue_accepted(self) -> bool:
        return self.issue.accepted

    @property
    def offered_ingress(self) -> tuple[RequestOffer, ...]:
        return tuple(offer for offer in self.offers if offer.kind == "ingress")

    @property
    def width_mismatches(self) -> dict[str, tuple[int, int | None]]:
        return _width_mismatches(self.sampled_widths, self.spec_widths)

    def ticket(self, lane: int) -> TicketResponse:
        if lane not in (0, 1, 2):
            raise TransactionValidationError(
                f"Ticket for lane {lane} is not exported; observe lane 3 only via "
                "Issue/Result/Notice (design spec OBS-01)"
            )
        return self.tickets[lane]


@dataclass(frozen=True)
class EarlyExchange:
    """A fast-return pair: sample cycle plus the contract next-cycle Notice."""

    offered_request: EarlyTransaction
    sample_exchange: TransactionExchange
    output_exchange: TransactionExchange
    response: NoticeResponse

    @property
    def cycle(self) -> int:
        return self.output_exchange.cycle


@dataclass(frozen=True)
class FinishReport:
    """Result of the terminal finish() check."""

    cycles_observed: int
    counts: Mapping[str, int]
    offered: Mapping[str, int]
    accepted: Mapping[str, int]
    cancelled: Mapping[str, int]
    completed: Mapping[str, int]
    outstanding_notice_observations: int
    quiescent: bool | None
    ok: bool
    reasons: tuple[str, ...]


MINIMAL_LANE = 0
MINIMAL_VPN = 0x2A5


def minimal_legal_ingress(*, lane: int = MINIMAL_LANE, vpn: int = MINIMAL_VPN, s2xlate: int = 0) -> IngressRequest:
    """Minimal unique-key ingress request used by the basic API scenarios."""
    return IngressRequest(
        lane=lane,
        vpn=vpn,
        s2xlate=s2xlate,
        get_gpa=0,
        from_hw_prefetch=0,
        valid=1,
    )


def minimal_legal_reply() -> ReplyTransaction:
    """Minimal valid Reply with all-zero payload (no match on an empty table)."""
    return ReplyTransaction(
        valid=1,
        s2xlate=0,
        s1_entry_tag=0,
        s1_entry_asid=0,
        s1_entry_vmid=0,
        s1_entry_n=0,
        s1_entry_perm_g=0,
        s1_entry_level=0,
        s1_addr_low=0,
        valididx=0,
        s2_entry_tag=0,
        s2_entry_vmid=0,
        s2_entry_n=0,
        s2_entry_level=0,
    )


def minimal_legal_early() -> EarlyTransaction:
    """Minimal valid Early with all-zero payload (no hit on an empty table)."""
    return EarlyTransaction(
        valid=1,
        s2xlate=0,
        s1_entry_tag=0,
        s1_addr_low=0,
        s2_entry_tag=0,
    )


@dataclass(frozen=True)
class IndependentExpectation:
    """Fixed-answer expectation at specification precision.

    ``expected`` values are full specification-width values keyed by port name;
    they must not be clipped to any narrower sampled response width.
    """

    name: str
    source: str
    phase: str
    stimulus: Mapping[str, int]
    expected: Mapping[str, int]
    spec_widths: Mapping[str, int]
    notes: str

    def validate_spec_precision(self) -> "IndependentExpectation":
        for name, value in self.expected.items():
            if name not in self.spec_widths:
                raise TransactionValidationError(
                    f"{self.name}: expected field {name!r} has no specification width"
                )
            width = self.spec_widths[name]
            if not isinstance(value, int) or isinstance(value, bool):
                raise TransactionValidationError(
                    f"{self.name}: expected {name} must be an integer, got {value!r}"
                )
            upper = (1 << width) - 1
            if not 0 <= value <= upper:
                raise TransactionValidationError(
                    f"{self.name}: expected {name}={value} does not fit spec width {width}"
                )
        return self


def _expectation(name: str, source: str, phase: str, stimulus: Mapping[str, int],
                 expected: Mapping[str, int], notes: str) -> IndependentExpectation:
    spec_widths = MappingProxyType({key: OUTPUT_PORT_WIDTHS[key] for key in expected})
    expectation = IndependentExpectation(
        name=name,
        source=source,
        phase=phase,
        stimulus=MappingProxyType(dict(stimulus)),
        expected=MappingProxyType(dict(expected)),
        spec_widths=spec_widths,
        notes=notes,
    )
    return expectation.validate_spec_precision()


def minimal_independent_expectations() -> tuple[IndependentExpectation, ...]:
    """Minimal legal transactions and their fixed-answer expectations.

    All expectations are derived from the confirmed component contract, not
    from DUT outputs:

    - Empty table after reset: no pending candidate, Ticket default id 0 and
      full 0 for lanes 0..2, Result/Notice invalid.
    - Unique lane-0 ingress on an empty table: Ticket lane 0 id 0/full 0
      (group 0 lowest empty slot 0); new record is not issued in the same
      cycle; Result/Notice invalid.
    - Next idle cycle with ready=1: Issue valid with stored (vpn, s2xlate) and
      handshake accepted; no Result/Notice.
    - Valid Reply on empty table: refill=0 and hint_resp_valid=0; id/replay and
      attributes are not compared when hint_resp_valid=0 per observation
      precision.
    - Valid Early on empty table: Notice invalid in the sample and next cycle;
      Notice id is not compared when invalid.
    """
    ingress_fields_pos = minimal_legal_ingress().to_fields()
    empty_cycle_expected = {
        "io_ptw_req_0_valid": 0,
        "io_hint_req_0_id": 0,
        "io_hint_req_0_full": 0,
        "io_hint_req_1_id": 0,
        "io_hint_req_1_full": 0,
        "io_hint_req_2_id": 0,
        "io_hint_req_2_full": 0,
        "io_refill": 0,
        "io_hint_resp_valid": 0,
        "io_fastHint_valid": 0,
    }
    blank_cycle = {name: 0 for name in DRIVEN_INPUT_PORT_NAMES}

    return (
        _expectation(
            "MIN-EMPTY-IDLE",
            "component_spec.md#P-ALLOC/#P-ISSUE/#P-RETURN/#P-FAST; verification spec SC-SEND-BASIC M-SEND-BASIC-01",
            "first idle cycle after reset release",
            blank_cycle,
            empty_cycle_expected,
            "Empty table: Issue valid 0; Ticket default id 0/full 0 on lanes 0..2; Result and Notice invalid.",
        ),
        _expectation(
            "MIN-INGRESS-OFFER-EMPTY",
            "component_spec.md#P-ALLOC (lowest empty slot 4*0=0), #P-ISSUE (new record next cycle)",
            "offer cycle (pre-edge combinational snapshot)",
            {**blank_cycle, **ingress_fields_pos},
            empty_cycle_expected,
            "Lane 0 unique key on empty table: Ticket lane0 id 0/full 0; new allocation not issued in same cycle.",
        ),
        _expectation(
            "MIN-ISSUE-NEXT-CYCLE",
            "component_spec.md#P-ISSUE (lowest un-sent slot, valid&&ready acceptance)",
            "cycle after the accepted ingress offer, idle inputs with io_ptw_req_0_ready=1",
            {**blank_cycle, "io_ptw_req_0_ready": 1},
            {
                "io_ptw_req_0_valid": 1,
                "io_ptw_req_0_bits_vpn": MINIMAL_VPN,
                "io_ptw_req_0_bits_s2xlate": 0,
                "io_refill": 0,
                "io_hint_resp_valid": 0,
                "io_fastHint_valid": 0,
            },
            "Issue offers slot 0 payload; with ready=1 the rising edge accepts exactly one item; no Result/Notice.",
        ),
        _expectation(
            "MIN-REPLY-NOMATCH-EMPTY",
            "component_spec.md#P-RETURN (no match: no release, no refill/hint; id/replay/attributes gated)",
            "valid Reply cycle on empty table (pre-edge combinational snapshot)",
            {**blank_cycle, **minimal_legal_reply().to_fields()},
            {
                "io_refill": 0,
                "io_hint_resp_valid": 0,
                "io_fastHint_valid": 0,
            },
            "Valid Reply on empty table gives no hit; response id/replay_all and getGpa/fromHwPrefetch are not compared when hint_resp_valid=0.",
        ),
        _expectation(
            "MIN-EARLY-NOHIT-SAMPLE",
            "component_spec.md#P-FAST (Early sampled, no hit)",
            "Early sample cycle on empty table (pre-edge combinational snapshot)",
            {**blank_cycle, **minimal_legal_early().to_fields()},
            {
                "io_refill": 0,
                "io_hint_resp_valid": 0,
                "io_fastHint_valid": 0,
            },
            "Early is sampled on this edge; Notice for this sample appears next cycle; current Notice invalid on empty table.",
        ),
        _expectation(
            "MIN-EARLY-NOHIT-NEXT",
            "component_spec.md#P-FAST (fixed one-cycle latency, empty mask)",
            "cycle immediately after the Early sample, idle inputs",
            blank_cycle,
            {
                "io_refill": 0,
                "io_hint_resp_valid": 0,
                "io_fastHint_valid": 0,
            },
            "Empty mask gives no Notice; notice_id is not compared when io_fastHint_valid=0.",
        ),
    )


_DRIVEN_PORT_NAMES = DRIVEN_INPUT_PORT_NAMES
_INGRESS_PORT_SUFFIXES = (
    "valid",
    "bits_vpn",
    "bits_s2xlate",
    "bits_getGpa",
    "bits_fromHwPrefetch",
)


def _ingress_ports(lane: int) -> tuple[str, ...]:
    return tuple(f"io_tlb_req_{lane}_{suffix}" for suffix in _INGRESS_PORT_SUFFIXES)


_REPLY_PORTS = tuple(name for name in DRIVEN_INPUT_PORT_NAMES if name.startswith("io_ptw_resp_"))
_EARLY_PORTS = tuple(name for name in DRIVEN_INPUT_PORT_NAMES if name.startswith("io_fastResp_"))


class PTWFilterEntryTransactions:
    """Stable public transaction interface bound to one live environment."""

    def __init__(self, env: Any):
        if not callable(getattr(env, "step", None)):
            raise TransactionValidationError(
                "transaction API requires an environment implementing async step(overrides)"
            )
        self.env = env
        self._next_uid = 0
        self._context = ContextSelection(satp_asid=0, vsatp_asid=0, hgatp_vmid=0)
        self._pending_notice = 0
        self._counts = {
            "cycles": 0,
            "offers_ingress": 0,
            "offers_reply": 0,
            "offers_early": 0,
            "ingress_edge_sampled": 0,
            "ingress_cancelled": 0,
            "ingress_ignored": 0,
            "issue_handshakes": 0,
            "reply_hits": 0,
            "notices_valid": 0,
            "reset_cycles": 0,
            "flush_cycles": 0,
        }

    @property
    def ledger(self) -> dict[str, int]:
        snapshot = {key: int(value) for key, value in self._counts.items()}
        snapshot["pending_notice_observations"] = int(self._pending_notice)
        return snapshot

    @property
    def context(self) -> ContextSelection:
        return self._context

    def configure_context(self, context: ContextSelection) -> ContextSelection:
        """Set the held CSR context for this and subsequent cycles."""
        if not isinstance(context, ContextSelection):
            raise TransactionValidationError(
                f"context must be a ContextSelection, got {type(context).__name__}"
            )
        self._context = context
        return context

    def _resolve_context(self, context: ContextSelection | None) -> ContextSelection:
        if context is None:
            return self._context
        return self.configure_context(context)

    def _normalize_ingress(self, ingress: Any) -> tuple[IngressRequest, ...]:
        if ingress is None:
            return ()
        if isinstance(ingress, IngressRequest):
            return (ingress,)
        if isinstance(ingress, (str, bytes, Mapping)):
            raise TransactionValidationError(
                "ingress must be IngressRequest or an iterable of IngressRequest; "
                "use IngressRequest.from_mapping for mappings"
            )
        items = tuple(ingress)
        for item in items:
            if not isinstance(item, IngressRequest):
                raise TransactionValidationError(
                    f"ingress elements must be IngressRequest, got {type(item).__name__}"
                )
        return items

    def _record_offer(self, kind: str, fields: Mapping[str, int], obs: Any,
                      ports: tuple[str, ...]) -> RequestOffer:
        uid = self._next_uid
        self._next_uid += 1
        driven = {port: obs.input_int(port) for port in ports}
        return RequestOffer(
            kind=kind,
            uid=uid,
            cycle=obs.cycle,
            fields=MappingProxyType(dict(fields)),
            driven=MappingProxyType(driven),
        )

    async def step_exchange(
        self,
        *,
        ingress: Any = (),
        issue_ready: int = 0,
        reply: ReplyTransaction | None = None,
        early: EarlyTransaction | None = None,
        context: ContextSelection | None = None,
        flush: int = 0,
        reset: int = 0,
    ) -> TransactionExchange:
        """Drive one complete cycle and return offers, acceptances and responses."""
        issue_ready = _as_bit("issue_ready", issue_ready)
        flush = _as_bit("flush", flush)
        reset = _as_bit("reset", reset)
        requests = self._normalize_ingress(ingress)
        lanes = [request.lane for request in requests]
        if len(set(lanes)) != len(lanes):
            raise TransactionValidationError(
                f"duplicate ingress lane in one cycle: {lanes}"
            )
        if reply is not None and not isinstance(reply, ReplyTransaction):
            raise TransactionValidationError(
                f"reply must be a ReplyTransaction, got {type(reply).__name__}"
            )
        if early is not None and not isinstance(early, EarlyTransaction):
            raise TransactionValidationError(
                f"early must be an EarlyTransaction, got {type(early).__name__}"
            )
        resolved_context = self._resolve_context(context)

        overrides: dict[str, int] = {}
        overrides.update(resolved_context.to_fields())
        if reply is not None:
            overrides.update(reply.to_fields())
        if early is not None:
            overrides.update(early.to_fields())
        overrides["io_ptw_req_0_ready"] = issue_ready
        overrides["io_flush"] = flush
        overrides["reset"] = reset
        for request in requests:
            overrides.update(request.to_fields())

        pending_before = self._pending_notice > 0
        self._pending_notice = 0
        if early is not None and early.valid == 1:
            self._pending_notice += 1
        pending_after = self._pending_notice > 0

        obs = await self.env.step(overrides)

        offers: list[RequestOffer] = []
        for request in requests:
            offers.append(self._record_offer(
                "ingress",
                request.as_dict(),
                obs,
                _ingress_ports(request.lane),
            ))
        if reply is not None:
            offers.append(self._record_offer("reply", reply.as_dict(), obs, _REPLY_PORTS))
        if early is not None:
            offers.append(self._record_offer("early", early.as_dict(), obs, _EARLY_PORTS))

        ingress_offers = tuple(offer for offer in offers if offer.kind == "ingress")
        edge_sampled: list[RequestOffer] = []
        cancelled: list[RequestOffer] = []
        ignored: list[RequestOffer] = []
        for offer in ingress_offers:
            if not offer.valid:
                ignored.append(offer)
            elif reset == 1 or flush == 1:
                cancelled.append(offer)
            else:
                edge_sampled.append(offer)

        tickets = MappingProxyType({
            lane: _ticket_from_observation(obs, lane) for lane in (0, 1, 2)
        })
        issue = _issue_from_observation(obs)
        result = _result_from_observation(obs)
        notice = _notice_from_observation(obs)

        acceptances: list[AcceptanceEvent] = []
        if issue.accepted:
            acceptances.append(AcceptanceEvent(
                kind="issue_handshake",
                cycle=obs.cycle,
                basis="valid_and_ready_handshake",
                fields=MappingProxyType({"vpn": issue.vpn, "s2xlate": issue.s2xlate}),
                uid=None,
            ))

        sampled_widths = MappingProxyType({
            name: obs.output_width(name) for name in OUTPUT_PORT_WIDTHS
        })
        spec_widths = MappingProxyType(dict(OUTPUT_PORT_WIDTHS))
        driven_port_values = MappingProxyType({
            name: obs.input_int(name) for name in _DRIVEN_PORT_NAMES
        })

        counts = self._counts
        counts["cycles"] += 1
        counts["offers_ingress"] += len(ingress_offers)
        counts["offers_reply"] += 1 if reply is not None else 0
        counts["offers_early"] += 1 if early is not None else 0
        counts["ingress_edge_sampled"] += len(edge_sampled)
        counts["ingress_cancelled"] += len(cancelled)
        counts["ingress_ignored"] += len(ignored)
        counts["issue_handshakes"] += len(acceptances)
        if result.hit:
            counts["reply_hits"] += 1
        if notice.valid == 1:
            counts["notices_valid"] += 1
        if reset == 1:
            counts["reset_cycles"] += 1
        if flush == 1:
            counts["flush_cycles"] += 1

        return TransactionExchange(
            cycle=obs.cycle,
            observation=obs,
            offers=tuple(offers),
            handshake_acceptances=tuple(acceptances),
            edge_sampled_ingress=tuple(edge_sampled),
            cancelled_ingress=tuple(cancelled),
            ignored_ingress=tuple(ignored),
            tickets=tickets,
            issue=issue,
            result=result,
            notice=notice,
            context=resolved_context,
            issue_ready=issue_ready,
            flush=flush,
            reset=reset,
            sampled_widths=sampled_widths,
            spec_widths=spec_widths,
            driven_port_values=driven_port_values,
            pending_notice_before=pending_before,
            pending_notice_after=pending_after,
        )

    step = step_exchange

    async def advance(self, cycles: int = 1, **signals: Any) -> tuple[TransactionExchange, ...]:
        """Advance ``cycles`` complete cycles, returning each cycle's exchange."""
        cycles = _require_positive_int("cycles", cycles)
        exchanges = []
        for _ in range(cycles):
            exchanges.append(await self.step_exchange(**signals))
        return tuple(exchanges)

    async def idle(self, cycles: int = 1, *, issue_ready: int = 0) -> tuple[TransactionExchange, ...]:
        """Advance idle cycles (all request inputs inactive)."""
        return await self.advance(cycles, issue_ready=issue_ready)

    async def offer_ingress(
        self,
        *requests: Any,
        issue_ready: int = 0,
        reply: ReplyTransaction | None = None,
        early: EarlyTransaction | None = None,
        context: ContextSelection | None = None,
        flush: int = 0,
        reset: int = 0,
    ) -> TransactionExchange:
        """Offer one or more ingress requests on their distinct lanes this cycle."""
        if len(requests) == 0:
            raise TransactionValidationError("offer_ingress requires at least one IngressRequest")
        if len(requests) == 1 and not isinstance(requests[0], IngressRequest):
            normalized = self._normalize_ingress(requests[0])
        else:
            normalized = self._normalize_ingress(requests)
        if not normalized:
            raise TransactionValidationError("offer_ingress requires at least one IngressRequest")
        return await self.step_exchange(
            ingress=normalized,
            issue_ready=issue_ready,
            reply=reply,
            early=early,
            context=context,
            flush=flush,
            reset=reset,
        )

    async def send_reply(
        self,
        reply: ReplyTransaction,
        *,
        issue_ready: int = 0,
        early: EarlyTransaction | None = None,
        context: ContextSelection | None = None,
        flush: int = 0,
        reset: int = 0,
    ) -> TransactionExchange:
        """Offer a valid Reply and return the same-cycle combinational Result response."""
        if not isinstance(reply, ReplyTransaction):
            raise TransactionValidationError(
                f"reply must be a ReplyTransaction, got {type(reply).__name__}"
            )
        return await self.step_exchange(
            issue_ready=issue_ready,
            reply=reply,
            early=early,
            context=context,
            flush=flush,
            reset=reset,
        )

    offer_reply = send_reply

    async def offer_early(
        self,
        early: EarlyTransaction,
        *,
        issue_ready: int = 0,
        reply: ReplyTransaction | None = None,
        context: ContextSelection | None = None,
        flush: int = 0,
        reset: int = 0,
    ) -> TransactionExchange:
        """Sample one Early payload this cycle (Notice is observed next cycle)."""
        if not isinstance(early, EarlyTransaction):
            raise TransactionValidationError(
                f"early must be an EarlyTransaction, got {type(early).__name__}"
            )
        return await self.step_exchange(
            issue_ready=issue_ready,
            reply=reply,
            early=early,
            context=context,
            flush=flush,
            reset=reset,
        )

    async def send_early(
        self,
        early: EarlyTransaction,
        *,
        issue_ready: int = 0,
        context: ContextSelection | None = None,
        flush_sample: int = 0,
        flush_output: int = 0,
        reset_output: int = 0,
    ) -> EarlyExchange:
        """Sample Early then observe the contract-defined next-cycle Notice."""
        if not isinstance(early, EarlyTransaction):
            raise TransactionValidationError(
                f"early must be an EarlyTransaction, got {type(early).__name__}"
            )
        sample = await self.step_exchange(
            early=early,
            issue_ready=issue_ready,
            context=context,
            flush=flush_sample,
        )
        output = await self.step_exchange(
            issue_ready=issue_ready,
            context=context,
            flush=flush_output,
            reset=reset_output,
        )
        return EarlyExchange(
            offered_request=early,
            sample_exchange=sample,
            output_exchange=output,
            response=output.notice,
        )

    async def wait_notice(
        self,
        timeout_cycles: int = 1,
        *,
        issue_ready: int = 0,
        context: ContextSelection | None = None,
        flush: int = 0,
        reset: int = 0,
    ) -> TransactionExchange:
        """Observe the fixed-latency Notice window one cycle after a valid Early."""
        timeout_cycles = _require_positive_int("timeout_cycles", timeout_cycles)
        if self._pending_notice <= 0:
            raise TransactionValidationError(
                "wait_notice requires a pending valid Early sample to observe"
            )
        return await self.step_exchange(
            issue_ready=issue_ready,
            context=context,
            flush=flush,
            reset=reset,
        )

    async def wait_issue(
        self,
        timeout_cycles: int,
        *,
        ready: int = 1,
        context: ContextSelection | None = None,
    ) -> TransactionExchange:
        """Bounded wait for the DUT to offer an Issue candidate.

        Returns the exchange containing the first valid Issue observation.  When
        ``ready=1`` that same rising edge accepts the item (``issue.accepted``).
        Raises ``TransactionTimeout`` when no candidate appears within the bound.
        """
        timeout_cycles = _require_positive_int("timeout_cycles", timeout_cycles)
        ready = _as_bit("ready", ready)
        for _ in range(timeout_cycles):
            exchange = await self.step_exchange(issue_ready=ready, context=context)
            if exchange.issue.valid == 1:
                return exchange
        raise TransactionTimeout(
            f"Issue valid not observed within {timeout_cycles} cycle(s) with ready={ready}"
        )

    async def wait_issue_accepted(
        self,
        timeout_cycles: int,
        *,
        context: ContextSelection | None = None,
    ) -> TransactionExchange:
        """Bounded wait for an Issue handshake (valid&&ready) to be accepted."""
        timeout_cycles = _require_positive_int("timeout_cycles", timeout_cycles)
        for _ in range(timeout_cycles):
            exchange = await self.step_exchange(issue_ready=1, context=context)
            if exchange.issue.accepted:
                return exchange
        raise TransactionTimeout(
            f"Issue acceptance not observed within {timeout_cycles} cycle(s)"
        )

    async def flush(
        self,
        *,
        ingress: Any = (),
        issue_ready: int = 0,
        reply: ReplyTransaction | None = None,
        early: EarlyTransaction | None = None,
        context: ContextSelection | None = None,
        reset: int = 0,
    ) -> TransactionExchange:
        """Drive one synchronous flush cycle (io_flush=1)."""
        return await self.step_exchange(
            ingress=ingress,
            issue_ready=issue_ready,
            reply=reply,
            early=early,
            context=context,
            flush=1,
            reset=reset,
        )

    async def reset(
        self,
        cycles: int = 1,
        *,
        release: bool = True,
        issue_ready: int = 0,
        context: ContextSelection | None = None,
    ) -> TransactionExchange:
        """Drive reset high for ``cycles`` then optionally one release cycle."""
        cycles = _require_positive_int("cycles", cycles)
        last: TransactionExchange | None = None
        for _ in range(cycles):
            last = await self.step_exchange(reset=1, issue_ready=issue_ready, context=context)
        if release:
            last = await self.step_exchange(issue_ready=issue_ready, context=context)
        assert last is not None
        return last

    async def finish(
        self,
        timeout_cycles: int = 0,
        observe_cycles: int = 0,
        *,
        expect_quiescent: bool = False,
    ) -> FinishReport:
        """Check terminal per-API obligations without fabricating responses.

        ``observe_cycles`` idle cycles are driven (bounded by ``timeout_cycles``
        when it is positive).  This observes pending Notice windows and, when
        ``expect_quiescent`` is set, requires those idle cycles to show no Issue
        offer, Result hit/refill or Notice.  It never injects a Reply, reset or
        flush to clear state.
        """
        timeout_cycles = _require_nonnegative_int("timeout_cycles", timeout_cycles)
        observe_cycles = _require_nonnegative_int("observe_cycles", observe_cycles)
        if expect_quiescent and observe_cycles == 0:
            raise TransactionValidationError(
                "finish(expect_quiescent=True) requires observe_cycles >= 1"
            )
        steps = observe_cycles
        if timeout_cycles > 0:
            steps = min(steps, timeout_cycles)

        observed: list[TransactionExchange] = []
        for _ in range(steps):
            observed.append(await self.step_exchange())

        reasons: list[str] = []
        if self._pending_notice > 0:
            reasons.append(
                "Early was sampled without observing its contract next-cycle Notice window"
            )

        quiescent: bool | None = None
        if expect_quiescent:
            non_quiet = [
                exchange for exchange in observed
                if exchange.issue.valid == 1
                or exchange.result.hint_resp_valid == 1
                or exchange.result.refill == 1
                or exchange.notice.valid == 1
            ]
            quiescent = len(observed) > 0 and not non_quiet
            if non_quiet:
                reasons.append(
                    f"observed {len(non_quiet)} non-quiescent idle cycle(s), "
                    f"first at cycle {non_quiet[0].cycle}"
                )
            elif not observed:
                reasons.append("no idle cycle was observed for expect_quiescent")

        counts = self._counts
        if (
            counts["ingress_edge_sampled"]
            + counts["ingress_cancelled"]
            + counts["ingress_ignored"]
            != counts["offers_ingress"]
        ):
            reasons.append("ingress offer accounting mismatch")

        offered = {
            "ingress": counts["offers_ingress"],
            "reply": counts["offers_reply"],
            "early": counts["offers_early"],
        }
        accepted = {
            "ingress_edge_sampled": counts["ingress_edge_sampled"],
            "issue_handshakes": counts["issue_handshakes"],
        }
        cancelled = {
            "ingress_reset_or_flush": counts["ingress_cancelled"],
        }
        completed = {
            "reply_hits": counts["reply_hits"],
            "notices_valid": counts["notices_valid"],
        }
        ok = not reasons
        report = FinishReport(
            cycles_observed=len(observed),
            counts=MappingProxyType(dict(counts)),
            offered=MappingProxyType(offered),
            accepted=MappingProxyType(accepted),
            cancelled=MappingProxyType(cancelled),
            completed=MappingProxyType(completed),
            outstanding_notice_observations=self._pending_notice,
            quiescent=quiescent,
            ok=ok,
            reasons=tuple(reasons),
        )
        if not ok:
            raise TransactionNotSettled(
                "finish check failed: " + "; ".join(reasons) + f" (ledger={self.ledger})"
            )
        return report
