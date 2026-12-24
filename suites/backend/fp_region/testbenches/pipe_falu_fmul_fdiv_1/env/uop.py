"""Stable transaction API types for ``IssuePipeFaluFmulFdiv_1``.

The DUT has no ready/backpressure, so there is no physical request/accept
handshake to copy. This module gives tests a semantic boundary instead of raw
pins:

* ``Uop``          - one validated issue-queue uop payload. Construction rejects
                     unknown fields, missing fields and values outside the
                     confirmed legal bit/route domain, so a malformed request
                     fails at the transaction boundary instead of being silently
                     zero-filled on a pin.
* ``Offer``        - the result of *emitting* a request: what was driven, the
                     same-edge snapshot, whether the DUT is independently
                     expected to *accept* it, and the independent ex0 identity
                     expectation for the *response*.
* ``Response``     - a later snapshot in which the tracked uop's identity was
                     observed at the execute-entry mirror.

The three concepts are deliberately distinct: ``Offer.emitted`` says the driver
delivered the vector; ``Offer.accepted`` says the entry latch should take it
(valid and not reset); ``Response`` says the uop was later seen at ex0. Tests do
not drive or poll physical pins directly.

Field legality comes from the provided design document
``IssuePipeFaluFmulFdiv_1_RTL/IssuePipeFaluFmulFdiv_1.md`` (port widths and
route counts) and the RTL top-level declarations. Encoding-dependent semantics
(fuType/opcode bits) stay ``open`` (R-ENCODING); the base API therefore only
guarantees structural identity, not path selection.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from .transactions import CycleRequest, CycleSnapshot

__all__ = [
    "UopFieldError",
    "UopField",
    "UOP_FIELDS",
    "Uop",
    "Offer",
    "Response",
    "EX0_CTRL_ALIASES",
    "EX0_BYPASS_ALIASES",
    "expected_ex0_identity",
]


class UopFieldError(ValueError):
    """Raised when a uop field is unknown, missing or outside its legal domain."""


@dataclass(frozen=True)
class UopField:
    """One logical uop field mapped to a real ``in_is0Next_*`` pin."""

    name: str
    pin: str
    bits: int
    domain: tuple[int, int] | None = None

    @property
    def max_value(self) -> int:
        return (1 << self.bits) - 1


def _build_fields() -> dict[str, UopField]:
    fields: dict[str, UopField] = {}

    def add(name: str, pin: str, bits: int, domain=None) -> None:
        fields[name] = UopField(name, pin, bits, domain)

    # Entry-valid and scalar payload fields (bits from the RTL port table).
    add("valid", "in_is0Next_valid", 1)
    scalars = (
        ("fuType", 32),
        ("opcode", 12),
        ("robIdx_flag", 1),
        ("robIdx_value", 8),
        ("robIdx_isFormer", 1),
        ("chanelIdx", 3),
        ("uopIdx", 3),
        ("fmaSrc3Wait", 2),  # documented values 0/1/2
        ("fmaSrc3LoadM4", 1),
        ("gpWen", 1),
        ("fpWen", 1),
        ("vpWen", 1),
        ("pdest", 8),
        ("v0Wen", 1),
        ("vlWen", 1),
        ("fflagsWen", 1),
        ("latency", 3),
        ("src12Rev", 1),
        ("frm", 3),
    )
    for name, bits in scalars:
        domain = (0, 2) if name == "fmaSrc3Wait" else None
        add(name, f"in_is0Next_bits_{name}", bits, domain)

    # Three register-renaming sources.
    for i in range(3):
        add(f"gpRen_{i}", f"in_is0Next_bits_gpRen_{i}", 1)
    for i in range(3):
        add(f"fpRen_{i}", f"in_is0Next_bits_fpRen_{i}", 1)
    for i in range(3):
        add(f"vpRen_{i}", f"in_is0Next_bits_vpRen_{i}", 1)
    for i in range(3):
        add(f"psrc_{i}", f"in_is0Next_bits_psrc_{i}", 8)
    for i in range(3):
        add(f"bypassDelay_{i}", f"in_is0Next_bits_bypassDelay_{i}", 2)
    for i in range(3):
        # Seven M2 write-back bypass routes are populated (indices 0..6).
        add(
            f"bypassSource_{i}",
            f"in_is0Next_bits_bypassSource_{i}_idx",
            4,
            (0, 6),
        )
    for src in range(3):
        for chan in range(3):
            add(
                f"loadDependency_{src}_{chan}",
                f"in_is0Next_bits_loadDependency_{src}_{chan}",
                2,
            )
    return fields


UOP_FIELDS: dict[str, UopField] = _build_fields()


class Uop:
    """A complete, validated issue uop.

    A ``Uop`` is always *complete*: every field in ``UOP_FIELDS`` must be
    present. Use :meth:`minimal` to build the documented minimal legal
    transaction or :meth:`complete` to build one from an explicit full mapping.
    """

    __slots__ = ("values",)

    def __init__(self, values: Mapping[str, int]):
        if not isinstance(values, Mapping):
            raise UopFieldError(
                "uop payload must be a mapping of field name to int, got %r"
                % type(values).__name__
            )
        unknown = sorted(name for name in values if name not in UOP_FIELDS)
        if unknown:
            raise UopFieldError(
                "unknown uop field(s): %s; expected only %s"
                % (", ".join(unknown), ", ".join(UOP_FIELDS))
            )
        missing = sorted(name for name in UOP_FIELDS if name not in values)
        if missing:
            raise UopFieldError(
                "missing required uop field(s): %s" % ", ".join(missing)
            )

        normalized: dict[str, int] = {}
        for name, spec in UOP_FIELDS.items():
            value = values[name]
            if isinstance(value, bool):
                value = int(value)
            if not isinstance(value, int):
                raise UopFieldError(
                    "uop field %r must be an int, got %r"
                    % (name, type(value).__name__)
                )
            if value < 0 or value > spec.max_value:
                raise UopFieldError(
                    "uop field %r=%d is outside the %d-bit legal width [0,%d]"
                    % (name, value, spec.bits, spec.max_value)
                )
            if spec.domain is not None:
                lo, hi = spec.domain
                if not lo <= value <= hi:
                    raise UopFieldError(
                        "uop field %r=%d is outside the legal route domain [%d,%d]"
                        % (name, value, lo, hi)
                    )
            normalized[name] = int(value)
        object.__setattr__(self, "values", MappingProxyType(normalized))

    # -- construction ------------------------------------------------------
    @classmethod
    def minimal(cls, rob_idx_value: int = 0, **overrides) -> "Uop":
        """Return the documented minimal legal transaction.

        Every field defaults to zero except ``valid=1`` and the chosen
        ``robIdx_value``. The identity-only baseline carries no write enable,
        no register read and no bypass, so it exercises accept/response identity
        without depending on the open numeric or encoding contracts.
        """
        base = {name: 0 for name in UOP_FIELDS}
        base["valid"] = 1
        base["robIdx_value"] = rob_idx_value
        for name, value in overrides.items():
            if name not in UOP_FIELDS:
                raise UopFieldError("unknown uop field %r" % name)
            base[name] = value
        return cls(base)

    @classmethod
    def complete(cls, values: Mapping[str, int]) -> "Uop":
        """Build a uop that requires every field to be specified explicitly."""
        return cls(dict(values))

    # -- access ------------------------------------------------------------
    def get(self, name: str, default: int = 0) -> int:
        return int(self.values.get(name, default))

    def to_pins(self) -> dict[str, int]:
        """Return the full logical-to-pin mapping for the entry channel."""
        return {spec.pin: int(self.values[name]) for name, spec in UOP_FIELDS.items()}

    def with_(self, **overrides) -> "Uop":
        """Return a validated copy with some fields replaced."""
        for name in overrides:
            if name not in UOP_FIELDS:
                raise UopFieldError("unknown uop field %r" % name)
        values = dict(self.values)
        values.update(overrides)
        return Uop(values)

    def as_dict(self) -> dict[str, int]:
        return dict(self.values)

    def __repr__(self) -> str:  # pragma: no cover - diagnostic only
        return "Uop(robIdx_value=%d, fuType=%d, opcode=%d)" % (
            self.get("robIdx_value"),
            self.get("fuType"),
            self.get("opcode"),
        )


# ---------------------------------------------------------------------------
# Independent ex0 identity expectation
# ---------------------------------------------------------------------------

# ex0.ctrl fields that are a straight copy of the latched entry payload.
EX0_CTRL_ALIASES: dict[str, str] = {
    "robIdx_flag": "out_ex0_bits_ctrl_robIdx_flag",
    "robIdx_value": "out_ex0_bits_ctrl_robIdx_value",
    "robIdx_isFormer": "out_ex0_bits_ctrl_robIdx_isFormer",
    "uopIdx": "out_ex0_bits_ctrl_uopIdx",
    "fuType": "out_ex0_bits_ctrl_fuType",
    "opcode": "out_ex0_bits_ctrl_opcode",
    "latency": "out_ex0_bits_ctrl_latency",
    "fpWen": "out_ex0_bits_ctrl_fpWen",
    "pdest": "out_ex0_bits_ctrl_pdest",
    "fflagsWen": "out_ex0_bits_ctrl_fflagsWen",
    "src12Rev": "out_ex0_bits_ctrl_src12Rev",
}

# ex0.bypassCtrl fields; ``frm`` is handled separately because it is realtime.
EX0_BYPASS_ALIASES: dict[str, str] = {}
for _i in range(3):
    EX0_BYPASS_ALIASES[f"gpRen_{_i}"] = f"out_ex0_bits_bypassCtrl_gpRen_{_i}"
    EX0_BYPASS_ALIASES[f"fpRen_{_i}"] = f"out_ex0_bits_bypassCtrl_fpRen_{_i}"
    EX0_BYPASS_ALIASES[f"vpRen_{_i}"] = f"out_ex0_bits_bypassCtrl_vpRen_{_i}"
    EX0_BYPASS_ALIASES[f"bypassDelay_{_i}"] = (
        f"out_ex0_bits_bypassCtrl_bypassDelay_{_i}"
    )
    EX0_BYPASS_ALIASES[f"bypassSource_{_i}"] = (
        f"out_ex0_bits_bypassCtrl_bypassSource_{_i}_idx"
    )
EX0_BYPASS_ALIASES["fmaSrc3Wait"] = "out_ex0_bits_bypassCtrl_fmaSrc3Wait"
EX0_BYPASS_ALIASES["fmaSrc3LoadM4"] = "out_ex0_bits_bypassCtrl_fmaSrc3LoadM4"


def expected_ex0_identity(uop: Uop, in_frm: int = 0) -> dict[str, int]:
    """Independently derive the ex0 mirror identity for ``uop``.

    The expected values come from the input payload history (``OR-INPUT``) and
    the confirmed ``P-PIPE`` mirror contract (``OR-DOC``), never from a live DUT
    read. ``frm`` is a realtime input in the DUT contract: an all-ones entry
    ``frm`` is replaced by the current ``in_frm`` value at the stage, so the
    expectation follows that rule instead of copying the payload blindly.
    ``chanelIdx`` is not part of the ex0 mirror and is intentionally absent.
    """
    expected: dict[str, int] = {}
    for logical, pin in EX0_CTRL_ALIASES.items():
        expected[pin] = uop.get(logical)
    frm = uop.get("frm") & 0x7
    expected["out_ex0_bits_ctrl_frm"] = (int(in_frm) & 0x7) if frm == 0x7 else frm
    for logical, pin in EX0_BYPASS_ALIASES.items():
        expected[pin] = uop.get(logical)
    return expected


# ---------------------------------------------------------------------------
# Offer / Response
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Offer:
    """Result of emitting one request and the independent accept expectation."""

    uid: int
    rob_idx_value: int
    rob_idx_flag: int
    uop_idx: int
    emitted: bool
    accepted: bool
    issue_cycle: int
    request: CycleRequest
    snapshot: CycleSnapshot
    expected_ex0: Mapping[str, int]

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "expected_ex0", MappingProxyType(dict(self.expected_ex0))
        )

    def _identity(self) -> tuple[int, int, int]:
        return (self.rob_idx_flag, self.rob_idx_value, self.uop_idx)

    def matches_ex0(self, snapshot: CycleSnapshot) -> bool:
        """Return True when ``snapshot`` carries this uop at the ex0 mirror."""
        if snapshot.ex0_valid() != 1:
            return False
        ctrl = snapshot.ex0_ctrl()
        observed = (
            int(ctrl["out_ex0_bits_ctrl_robIdx_flag"]),
            int(ctrl["out_ex0_bits_ctrl_robIdx_value"]),
            int(ctrl["out_ex0_bits_ctrl_uopIdx"]),
        )
        return observed == self._identity()


@dataclass(frozen=True)
class Response:
    """A later snapshot in which the tracked uop reached the ex0 mirror."""

    offer: Offer
    snapshot: CycleSnapshot
    elapsed_cycles: int

    def ex0_ctrl(self) -> Mapping[str, int]:
        return self.snapshot.ex0_ctrl()
