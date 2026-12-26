"""Transaction types and legal-domain validation for PTWFilter."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping


PAYLOAD_WIDTHS = {
    "s2xlate": 2,
    "s1_entry_tag": 35,
    "s1_entry_asid": 16,
    "s1_entry_vmid": 14,
    "s1_entry_n": 1,
    "s1_entry_pbmt": 2,
    "s1_entry_perm_d": 1,
    "s1_entry_perm_a": 1,
    "s1_entry_perm_g": 1,
    "s1_entry_perm_u": 1,
    "s1_entry_perm_x": 1,
    "s1_entry_perm_w": 1,
    "s1_entry_perm_r": 1,
    "s1_entry_level": 2,
    "s1_entry_v": 1,
    "s1_entry_ppn": 41,
    "s1_addr_low": 3,
    "s1_ppn_low_0": 3,
    "s1_ppn_low_1": 3,
    "s1_ppn_low_2": 3,
    "s1_ppn_low_3": 3,
    "s1_ppn_low_4": 3,
    "s1_ppn_low_5": 3,
    "s1_ppn_low_6": 3,
    "s1_ppn_low_7": 3,
    "s1_valididx_0": 1,
    "s1_valididx_1": 1,
    "s1_valididx_2": 1,
    "s1_valididx_3": 1,
    "s1_valididx_4": 1,
    "s1_valididx_5": 1,
    "s1_valididx_6": 1,
    "s1_valididx_7": 1,
    "s1_pteidx_0": 1,
    "s1_pteidx_1": 1,
    "s1_pteidx_2": 1,
    "s1_pteidx_3": 1,
    "s1_pteidx_4": 1,
    "s1_pteidx_5": 1,
    "s1_pteidx_6": 1,
    "s1_pteidx_7": 1,
    "s1_pf": 1,
    "s1_af": 1,
    "s2_entry_tag": 38,
    "s2_entry_vmid": 14,
    "s2_entry_n": 1,
    "s2_entry_pbmt": 2,
    "s2_entry_ppn": 38,
    "s2_entry_perm_d": 1,
    "s2_entry_perm_a": 1,
    "s2_entry_perm_x": 1,
    "s2_entry_perm_w": 1,
    "s2_entry_perm_r": 1,
    "s2_entry_level": 2,
    "s2_gpf": 1,
    "s2_gaf": 1,
}

RESP_INPUT_PREFIX = "io_ptw_resp_bits_"
FILL_OUTPUT_PREFIX = "io_tlb_resp_bits_data_"


def _validate_uint(name: str, value: int, width: int) -> int:
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {value!r}")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name}={value!r} is outside {width}-bit unsigned range")
    return value


def _validate_bit(name: str, value: int) -> int:
    return _validate_uint(name, value, 1)


class Payload:
    """The 56-field response/fill payload with width-checked values.

    A mapping passed positionally represents a complete hardware payload: every
    field must be present and no unknown field is accepted.  Keyword overrides
    are a convenient sparse builder starting from the all-zero legal payload;
    each supplied value is still range- and width-checked.
    """

    __slots__ = ("_values",)

    def __init__(self, values: Mapping[str, int] | None = None, **overrides: int) -> None:
        data = {name: 0 for name in PAYLOAD_WIDTHS}
        if values is not None:
            if not isinstance(values, Mapping):
                raise TypeError(
                    f"payload fields must be a mapping, got {type(values).__name__}"
                )
            unknown = sorted(set(values) - set(PAYLOAD_WIDTHS))
            if unknown:
                raise KeyError(f"unknown payload field(s): {unknown}")
            missing = sorted(set(PAYLOAD_WIDTHS) - set(values))
            if missing:
                raise KeyError(f"missing payload field(s): {missing}")
            for name, value in values.items():
                self._assign(data, name, value)
        for name, value in overrides.items():
            self._assign(data, name, value)
        self._values = data

    @staticmethod
    def _assign(data: dict[str, int], name: str, value: int) -> None:
        if name not in PAYLOAD_WIDTHS:
            raise KeyError(f"unknown payload field {name!r}")
        data[name] = _validate_uint(f"payload.{name}", value, PAYLOAD_WIDTHS[name])

    def __getitem__(self, name: str) -> int:
        return self._values[name]

    def __contains__(self, name: str) -> bool:
        return name in self._values

    def get(self, name: str, default: int | None = None) -> int | None:
        return self._values.get(name, default)

    def as_dict(self) -> dict[str, int]:
        return dict(self._values)

    def copy_with(self, **overrides: int) -> "Payload":
        data = self.as_dict()
        for name, value in overrides.items():
            self._assign(data, name, value)
        return Payload(data)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Payload) and self._values == other._values


@dataclass(frozen=True)
class Ask:
    vpn: int
    s2xlate: int = 0
    get_gpa: int = 0

    def __post_init__(self) -> None:
        _validate_uint("ask.vpn", self.vpn, 38)
        _validate_uint("ask.s2xlate", self.s2xlate, 2)
        _validate_bit("ask.get_gpa", self.get_gpa)


@dataclass(frozen=True)
class Ctx:
    satp_asid: int = 0
    vsatp_asid: int = 0
    hgatp_vmid: int = 0

    def __post_init__(self) -> None:
        _validate_uint("ctx.satp_asid", self.satp_asid, 16)
        _validate_uint("ctx.vsatp_asid", self.vsatp_asid, 16)
        _validate_uint("ctx.hgatp_vmid", self.hgatp_vmid, 16)


@dataclass(frozen=True)
class FlushEvents:
    sfence: int = 0
    satp_changed: int = 0
    vsatp_changed: int = 0
    hgatp_changed: int = 0
    priv_virt_changed: int = 0

    def __post_init__(self) -> None:
        for name in ("sfence", "satp_changed", "vsatp_changed", "hgatp_changed", "priv_virt_changed"):
            _validate_bit(f"events.{name}", getattr(self, name))

    def as_mask(self) -> int:
        return (
            (self.sfence & 1)
            | ((self.satp_changed & 1) << 1)
            | ((self.vsatp_changed & 1) << 2)
            | ((self.hgatp_changed & 1) << 3)
            | ((self.priv_virt_changed & 1) << 4)
        )

    def any(self) -> int:
        return int(self.sfence or self.satp_changed or self.vsatp_changed or self.hgatp_changed or self.priv_virt_changed)


DEFAULT_PAYLOAD = Payload()


@dataclass(frozen=True)
class CycleInput:
    reset: int = 0
    ctx: Ctx = field(default_factory=Ctx)
    events: FlushEvents = field(default_factory=FlushEvents)
    ask: Ask | None = None
    ask_data: Ask | None = None
    walk_ready: int = 0
    reply_valid: int = 0
    reply: Payload = field(default_factory=Payload)

    def __post_init__(self) -> None:
        _validate_bit("cycle.reset", self.reset)
        _validate_bit("cycle.walk_ready", self.walk_ready)
        _validate_bit("cycle.reply_valid", self.reply_valid)
        if not isinstance(self.ctx, Ctx):
            raise TypeError("cycle.ctx must be a Ctx instance")
        if not isinstance(self.events, FlushEvents):
            raise TypeError("cycle.events must be a FlushEvents instance")
        if self.ask is not None and not isinstance(self.ask, Ask):
            raise TypeError("cycle.ask must be an Ask instance or None")
        if self.ask_data is not None and not isinstance(self.ask_data, Ask):
            raise TypeError("cycle.ask_data must be an Ask instance or None")
        if not isinstance(self.reply, Payload):
            raise TypeError("cycle.reply must be a Payload instance")


@dataclass(frozen=True)
class PTWFilterSnapshot:
    walk_valid: int | None
    walk_vpn: int | None
    walk_s2xlate: int | None
    fill_valid: int | None
    fill_payload: Mapping[str, int | None]
    fill_get_gpa: int | None
    fill_from_hw_prefetch: int | None
    widths: Mapping[str, int]
