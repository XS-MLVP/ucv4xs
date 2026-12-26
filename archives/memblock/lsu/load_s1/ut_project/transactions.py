"""Transaction layer for the LoadUnitS1 basic API.

Responsibilities:
  * Identity and payload of each producer-side transaction (S0 pipeIn, parent
    redirect, TLB response, uncache bypass, specialMode/lqHeadPtr, CSR trigger
    configuration, StoreUnit nuke query slots, unalignTail ready).
  * Strict field validation: unknown fields, missing fields, wrong types and
    out-of-range values raise instead of defaulting or zero-filling.
  * Cross-channel legal-domain validation hooks for the two source assertions
    (candidate inferred rules) and explicit conflict rejection.
  * Decoded DUT response (PipeOutResponse) and per-cycle lifecycle record
    (CycleOutcome) that separates request emission (offered), DUT acceptance
    (accepted), cancellation (cancelled), response and completion.

The independent expected values live in model.py.  This module never reads DUT
outputs to build an expectation.

Sources:
  * ut_project/docs/spec/design/LoadUnitS1.md (port table, legal domain, S1-*)
  * ut_project/docs/spec/verification/LoadUnitS1.md (scenario criteria)
  * ut_project/env/bundle.py (single source of truth for port names/widths)

Basis: candidate/inferred from derive-mode specifications; no confirmed
independent contract is claimed.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, ClassVar

from env.bundle import CHANNEL_SPECS, PORT_SPECS

_WIDTH_BY_PORT = {spec.port: spec.width for spec in PORT_SPECS}


class TransactionError(ValueError):
    """Base error for transaction validation and API misuse."""


class TransactionFieldError(TransactionError):
    """A channel payload has unknown, missing or malformed fields."""


class MissingFieldError(TransactionFieldError):
    """A required channel field was not supplied."""


class UnknownFieldError(TransactionFieldError):
    """An unknown channel field was supplied."""


class FieldTypeError(TransactionFieldError):
    """A field value is not an integer."""


class FieldRangeError(TransactionFieldError):
    """A field value does not fit its declared port width."""


class IllegalInputError(TransactionError):
    """Input violates a declared legal-domain precondition."""


class ExpectationRequiredError(TransactionError):
    """No minimal independent oracle covers this transaction."""


def _validate_fields(
    values: Mapping[str, int],
    field_widths: Mapping[str, int],
    owner: str,
) -> dict[str, int]:
    if not isinstance(values, Mapping):
        raise TransactionFieldError(
            f"{owner}: fields must be a mapping of field name to integer"
        )
    required = set(field_widths)
    provided = set(values)
    missing = sorted(required - provided)
    if missing:
        raise MissingFieldError(f"{owner}: missing fields: {missing}")
    unknown = sorted(provided - required)
    if unknown:
        raise UnknownFieldError(f"{owner}: unknown fields: {unknown}")
    validated: dict[str, int] = {}
    for name in field_widths:
        value = values[name]
        if isinstance(value, bool):
            value = int(value)
        if not isinstance(value, int):
            raise FieldTypeError(
                f"{owner}: field {name!r} must be an integer, "
                f"got {type(values[name]).__name__}"
            )
        width = field_widths[name]
        if value < 0 or value >= (1 << width):
            raise FieldRangeError(
                f"{owner}: field {name!r} value {value} does not fit "
                f"{width} bit(s)"
            )
        validated[name] = value
    return validated


class ChannelPayload(Mapping[str, int]):
    """Immutable validated field mapping for one input channel."""

    FIELD_WIDTHS: ClassVar[dict[str, int]] = {}
    FIELD_TO_PORT: ClassVar[dict[str, str]] = {}

    def __init__(self, values: Mapping[str, int]) -> None:
        owner = type(self).__name__
        validated = _validate_fields(values, self.FIELD_WIDTHS, owner)
        object.__setattr__(self, "_fields", MappingProxyType(validated))

    def __getitem__(self, key: str) -> int:
        return self._fields[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._fields)

    def __len__(self) -> int:
        return len(self._fields)

    def __getattr__(self, name: str) -> int:
        fields = object.__getattribute__(self, "_fields")
        if name in fields:
            return fields[name]
        raise AttributeError(f"{type(self).__name__} has no field {name!r}")

    def as_dict(self) -> dict[str, int]:
        return dict(self._fields)

    def to_port_map(self) -> dict[str, int]:
        return {
            self.FIELD_TO_PORT[name]: value
            for name, value in self._fields.items()
        }

    @classmethod
    def idle(cls) -> "ChannelPayload":
        return cls({name: 0 for name in cls.FIELD_WIDTHS})


def _single_channel_specs(channel: str, field_for_port) -> tuple[dict[str, int], dict[str, str]]:
    widths: dict[str, int] = {}
    field_to_port: dict[str, str] = {}
    for spec in CHANNEL_SPECS[channel]:
        field = field_for_port(spec.port)
        if field in widths:
            raise TransactionError(
                f"duplicate logical field {field!r} in channel {channel!r}"
            )
        widths[field] = spec.width
        field_to_port[field] = spec.port
    return widths, field_to_port


def _pipe_in_field(port: str) -> str:
    if port == "io_pipeIn_valid":
        return "valid"
    return port.removeprefix("io_pipeIn_bits_")


def _redirect_field(port: str) -> str:
    if port == "io_redirect_valid":
        return "valid"
    return port.removeprefix("io_redirect_bits_")


def _special_field(port: str) -> str:
    return port.removeprefix("io_")


def _tlb_resp_field(port: str) -> str:
    if port == "io_tlbResp_valid":
        return "valid"
    return port.removeprefix("io_tlbResp_bits_")


def _uncache_bypass_field(port: str) -> str:
    if port == "io_uncacheBypassResp_valid":
        return "valid"
    return port.removeprefix("io_uncacheBypassResp_bits_")


def _unalign_ready_field(port: str) -> str:
    if port == "io_unalignTail_ready":
        return "ready"
    raise TransactionError(f"unexpected unalignTail port {port!r}")


def _csr_trigger_field(port: str) -> str:
    return port.removeprefix("io_csrTrigger_")


_PIPE_IN_WIDTHS, _PIPE_IN_PORTS = _single_channel_specs("pipe_in", _pipe_in_field)
_REDIRECT_WIDTHS, _REDIRECT_PORTS = _single_channel_specs("redirect", _redirect_field)
_SPECIAL_WIDTHS, _SPECIAL_PORTS = _single_channel_specs("special", _special_field)
_TLB_WIDTHS, _TLB_PORTS = _single_channel_specs("tlb_resp", _tlb_resp_field)
_BYPASS_WIDTHS, _BYPASS_PORTS = _single_channel_specs("uncache_bypass", _uncache_bypass_field)
_UNALIGN_READY_WIDTHS, _UNALIGN_READY_PORTS = _single_channel_specs(
    "unalign_tail_ready", _unalign_ready_field
)
_CSR_WIDTHS, _CSR_PORTS = _single_channel_specs("csr_trigger", _csr_trigger_field)


class PipeInRequest(ChannelPayload):
    """S0 load request driven on io_pipeIn_* (no ready handshake)."""

    FIELD_WIDTHS = _PIPE_IN_WIDTHS
    FIELD_TO_PORT = _PIPE_IN_PORTS

    @classmethod
    def minimal_legal(
        cls,
        *,
        vaddr: int,
        paddr: int,
        mask: int = 0,
        fullva: int = 0,
    ) -> "PipeInRequest":
        """Minimal legal noQuery load request (all other fields explicit zero)."""
        fields = cls.idle().as_dict()
        fields.update(
            {
                "valid": 1,
                "noQuery": 1,
                "vaddr": vaddr,
                "paddr": paddr,
                "mask": mask,
                "fullva": fullva,
            }
        )
        return cls(fields)


class RedirectRequest(ChannelPayload):
    """Parent redirect input driven on io_redirect_*."""

    FIELD_WIDTHS = _REDIRECT_WIDTHS
    FIELD_TO_PORT = _REDIRECT_PORTS


class SpecialModeRequest(ChannelPayload):
    """Parent specialMode/lqHeadPtr control input."""

    FIELD_WIDTHS = _SPECIAL_WIDTHS
    FIELD_TO_PORT = _SPECIAL_PORTS


class TlbResponse(ChannelPayload):
    """TLB response input driven on io_tlbResp_*."""

    FIELD_WIDTHS = _TLB_WIDTHS
    FIELD_TO_PORT = _TLB_PORTS


class UncacheBypassResponse(ChannelPayload):
    """Uncache/bypass response input driven on io_uncacheBypassResp_*."""

    FIELD_WIDTHS = _BYPASS_WIDTHS
    FIELD_TO_PORT = _BYPASS_PORTS


class UnalignTailReady(ChannelPayload):
    """Tail consumer ready input."""

    FIELD_WIDTHS = _UNALIGN_READY_WIDTHS
    FIELD_TO_PORT = _UNALIGN_READY_PORTS


def _slot_widths(channel: str, slot: int, prefix: str) -> tuple[dict[str, int], dict[str, str]]:
    widths: dict[str, int] = {}
    field_to_port: dict[str, str] = {}
    marker = f"{prefix}{slot}_"
    for spec in CHANNEL_SPECS[channel]:
        if marker not in spec.port:
            continue
        suffix = spec.port.split(marker, 1)[1]
        field = "valid" if suffix == "valid" else suffix.removeprefix("bits_")
        widths[field] = spec.width
        field_to_port[field] = spec.port
    return widths, field_to_port


_STA_NUKE_WIDTHS, _STA_NUKE_PORTS = _slot_widths(
    "sta_nuke_query", 0, "io_staNukeQueryReq_"
)
_S2HEAD_NUKE_WIDTHS, _S2HEAD_NUKE_PORTS = _slot_widths(
    "sta_s2head_nuke_query", 0, "io_staS2HeadNukeQueryReq_"
)


class StaNukeQuerySlot(ChannelPayload):
    """One StoreUnit staNukeQueryReq slot (includes matchType)."""

    FIELD_WIDTHS = _STA_NUKE_WIDTHS
    FIELD_TO_PORT = _STA_NUKE_PORTS

    def to_port_map(self, slot: int) -> dict[str, int]:
        if slot not in (0, 1):
            raise TransactionError(f"sta nuke slot must be 0 or 1, got {slot}")
        prefix = f"io_staNukeQueryReq_{slot}_"
        result: dict[str, int] = {}
        for name, value in self._fields.items():
            suffix = "valid" if name == "valid" else f"bits_{name}"
            result[prefix + suffix] = value
        return result


class StaS2HeadNukeQuerySlot(ChannelPayload):
    """One StoreUnit staS2HeadNukeQueryReq slot (no matchType port)."""

    FIELD_WIDTHS = _S2HEAD_NUKE_WIDTHS
    FIELD_TO_PORT = _S2HEAD_NUKE_PORTS

    def to_port_map(self, slot: int) -> dict[str, int]:
        if slot not in (0, 1):
            raise TransactionError(f"S2Head nuke slot must be 0 or 1, got {slot}")
        prefix = f"io_staS2HeadNukeQueryReq_{slot}_"
        result: dict[str, int] = {}
        for name, value in self._fields.items():
            suffix = "valid" if name == "valid" else f"bits_{name}"
            result[prefix + suffix] = value
        return result


class CsrTriggerConfig(ChannelPayload):
    """CSR trigger four-slot configuration (flat field names mirroring ports)."""

    FIELD_WIDTHS = _CSR_WIDTHS
    FIELD_TO_PORT = _CSR_PORTS

    @classmethod
    def disabled(cls) -> "CsrTriggerConfig":
        """All four trigger slots disabled and debug/upgrade controls zero."""
        return cls.idle()


class CsrTriggerSlot(ChannelPayload):
    """One trigger slot payload used to build a CsrTriggerConfig."""

    FIELD_WIDTHS = {
        "matchType": 2,
        "select": 1,
        "timing": 1,
        "action": 4,
        "chain": 1,
        "load": 1,
        "tdata2": 64,
    }
    FIELD_TO_PORT = {
        name: f"io_csrTrigger_tdataVec_0_{name}" for name in FIELD_WIDTHS
    }

    def to_fields(self, slot: int) -> dict[str, int]:
        if slot not in (0, 1, 2, 3):
            raise TransactionError(f"CSR trigger slot must be 0..3, got {slot}")
        return {f"tdataVec_{slot}_{name}": value for name, value in self._fields.items()}


def _build_csr_config(
    *,
    slots: tuple[CsrTriggerSlot, CsrTriggerSlot, CsrTriggerSlot, CsrTriggerSlot],
    t_enable_vec: tuple[int, int, int, int],
    debug_mode: int = 0,
    trigger_can_raise_bp_exp: int = 0,
) -> CsrTriggerConfig:
    fields = CsrTriggerConfig.disabled().as_dict()
    for index, slot in enumerate(slots):
        if not isinstance(slot, CsrTriggerSlot):
            raise TransactionError(
                f"CSR trigger slot {index} must be a CsrTriggerSlot"
            )
        fields.update(slot.to_fields(index))
    for index, enable in enumerate(t_enable_vec):
        fields[f"tEnableVec_{index}"] = enable
    fields["debugMode"] = debug_mode
    fields["triggerCanRaiseBpExp"] = trigger_can_raise_bp_exp
    return CsrTriggerConfig(fields)


# Expose the helper on CsrTriggerConfig without a second constructor.
CsrTriggerConfig.from_slots = classmethod(  # type: ignore[attr-defined]
    lambda cls, *, slots, t_enable_vec, debug_mode=0, trigger_can_raise_bp_exp=0: _build_csr_config(
        slots=slots,
        t_enable_vec=t_enable_vec,
        debug_mode=debug_mode,
        trigger_can_raise_bp_exp=trigger_can_raise_bp_exp,
    )
)


_INPUT_PORTS_EXPECTED = frozenset(
    spec.port
    for channel in CHANNEL_SPECS
    if channel not in ("clock", "reset")
    and CHANNEL_SPECS[channel][0].direction == "in"
    for spec in CHANNEL_SPECS[channel]
)


@dataclass(frozen=True)
class CycleRequest:
    """Complete one-cycle input transaction across every producer channel.

    Normal cycles are driven out of reset (reset=0); asynchronous reset is an
    environment operation (LoadUnitS1Env.reset), not a transaction field.
    """

    pipe_in: PipeInRequest
    redirect: RedirectRequest
    special: SpecialModeRequest
    tlb_resp: TlbResponse
    uncache_bypass: UncacheBypassResponse
    unalign_tail_ready: UnalignTailReady
    sta_nuke_query: tuple[StaNukeQuerySlot, StaNukeQuerySlot]
    sta_s2head_nuke_query: tuple[StaS2HeadNukeQuerySlot, StaS2HeadNukeQuerySlot]
    csr_trigger: CsrTriggerConfig

    def __post_init__(self) -> None:
        expected = {
            "pipe_in": PipeInRequest,
            "redirect": RedirectRequest,
            "special": SpecialModeRequest,
            "tlb_resp": TlbResponse,
            "uncache_bypass": UncacheBypassResponse,
            "unalign_tail_ready": UnalignTailReady,
            "csr_trigger": CsrTriggerConfig,
        }
        for name, kind in expected.items():
            value = getattr(self, name)
            if not isinstance(value, kind):
                raise TransactionError(
                    f"CycleRequest.{name} must be {kind.__name__}, "
                    f"got {type(value).__name__}"
                )
        for name, kind, length in (
            ("sta_nuke_query", StaNukeQuerySlot, 2),
            ("sta_s2head_nuke_query", StaS2HeadNukeQuerySlot, 2),
        ):
            slots = getattr(self, name)
            if not isinstance(slots, tuple) or len(slots) != length:
                raise TransactionError(
                    f"CycleRequest.{name} must be a tuple of {length} slots"
                )
            for index, slot in enumerate(slots):
                if not isinstance(slot, kind):
                    raise TransactionError(
                        f"CycleRequest.{name}[{index}] must be {kind.__name__}"
                    )

    @classmethod
    def idle(cls) -> "CycleRequest":
        """Explicit all-zero cycle (pipeIn.valid=0 empty cycle)."""
        return cls(
            pipe_in=PipeInRequest.idle(),
            redirect=RedirectRequest.idle(),
            special=SpecialModeRequest.idle(),
            tlb_resp=TlbResponse.idle(),
            uncache_bypass=UncacheBypassResponse.idle(),
            unalign_tail_ready=UnalignTailReady.idle(),
            sta_nuke_query=(StaNukeQuerySlot.idle(), StaNukeQuerySlot.idle()),
            sta_s2head_nuke_query=(
                StaS2HeadNukeQuerySlot.idle(),
                StaS2HeadNukeQuerySlot.idle(),
            ),
            csr_trigger=CsrTriggerConfig.disabled(),
        )

    @classmethod
    def minimal_legal(
        cls,
        *,
        vaddr: int,
        paddr: int,
        mask: int = 0,
        fullva: int = 0,
        tlb_resp: TlbResponse | None = None,
    ) -> "CycleRequest":
        """Minimal legal noQuery transaction with all optional channels idle."""
        base = cls.idle()
        return cls(
            pipe_in=PipeInRequest.minimal_legal(
                vaddr=vaddr, paddr=paddr, mask=mask, fullva=fullva
            ),
            redirect=base.redirect,
            special=base.special,
            tlb_resp=base.tlb_resp if tlb_resp is None else tlb_resp,
            uncache_bypass=base.uncache_bypass,
            unalign_tail_ready=base.unalign_tail_ready,
            sta_nuke_query=base.sta_nuke_query,
            sta_s2head_nuke_query=base.sta_s2head_nuke_query,
            csr_trigger=base.csr_trigger,
        )

    def to_port_map(self) -> dict[str, int]:
        ports: dict[str, int] = {}
        for payload in (
            self.pipe_in,
            self.redirect,
            self.special,
            self.tlb_resp,
            self.uncache_bypass,
            self.unalign_tail_ready,
            self.csr_trigger,
        ):
            for port, value in payload.to_port_map().items():
                if port in ports:
                    raise TransactionError(f"duplicate input port {port!r}")
                ports[port] = value
        for index, slot in enumerate(self.sta_nuke_query):
            for port, value in slot.to_port_map(index).items():
                if port in ports:
                    raise TransactionError(f"duplicate input port {port!r}")
                ports[port] = value
        for index, slot in enumerate(self.sta_s2head_nuke_query):
            for port, value in slot.to_port_map(index).items():
                if port in ports:
                    raise TransactionError(f"duplicate input port {port!r}")
                ports[port] = value
        if frozenset(ports) != _INPUT_PORTS_EXPECTED:
            missing = sorted(_INPUT_PORTS_EXPECTED - set(ports))
            extra = sorted(set(ports) - _INPUT_PORTS_EXPECTED)
            raise TransactionError(
                f"cycle port map does not match input surface: "
                f"missing={missing}, extra={extra}"
            )
        return ports

    def validate_stateless(self) -> None:
        """Check the source legal-domain assertion that needs no redirect state.

        Source assertion (candidate inferred): pipeIn.valid & ~noQuery =>
        tlbResp.valid.  The redirect-history dependent uncacheBypassResp
        assertion is enforced by LoadUnitS1Env with the independent kill model.
        """
        if (
            self.pipe_in.valid
            and not self.pipe_in.noQuery
            and not self.tlb_resp.valid
        ):
            raise IllegalInputError(
                "illegal input domain: pipeIn.valid=1 and noQuery=0 requires "
                "tlbResp.valid=1 (source assertion, inferred)"
            )


def _pipe_out_logical(port: str) -> str:
    if port == "io_pipeOut_valid":
        return "valid"
    return port.removeprefix("io_pipeOut_bits_")


_PIPE_OUT_PORTS = CHANNEL_SPECS["pipe_out"]


@dataclass(frozen=True)
class PipeOutResponse:
    """Decoded DUT response from one post-edge snapshot."""

    fields: Mapping[str, int]

    @classmethod
    def from_snapshot(cls, snapshot: Any) -> "PipeOutResponse":
        values: dict[str, int] = {}
        for spec in _PIPE_OUT_PORTS:
            logical = _pipe_out_logical(spec.port)
            values[logical] = int(snapshot[spec.port])
        return cls(MappingProxyType(values))

    @property
    def valid(self) -> int:
        return self.fields["valid"]

    def __getitem__(self, name: str) -> int:
        return self.fields[name]

    def __getattr__(self, name: str) -> int:
        fields = object.__getattribute__(self, "fields")
        if name in fields:
            return fields[name]
        raise AttributeError(f"PipeOutResponse has no field {name!r}")


@dataclass(frozen=True)
class CycleOutcome:
    """Lifecycle record separating offer, acceptance, response and completion."""

    uid: int
    request: CycleRequest
    snapshot: Any
    expectation: Any
    offered: bool
    accepted: bool
    cancelled: bool
    completed: bool
    response: PipeOutResponse


__all__ = [
    "ChannelPayload",
    "CsrTriggerConfig",
    "CsrTriggerSlot",
    "CycleOutcome",
    "CycleRequest",
    "ExpectationRequiredError",
    "FieldRangeError",
    "FieldTypeError",
    "IllegalInputError",
    "MissingFieldError",
    "PipeInRequest",
    "PipeOutResponse",
    "RedirectRequest",
    "SpecialModeRequest",
    "StaNukeQuerySlot",
    "StaS2HeadNukeQuerySlot",
    "TlbResponse",
    "TransactionError",
    "TransactionFieldError",
    "UnalignTailReady",
    "UncacheBypassResponse",
    "UnknownFieldError",
]
