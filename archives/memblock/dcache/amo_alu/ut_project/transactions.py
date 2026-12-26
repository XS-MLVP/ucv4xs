"""Transaction types for the AMOALU combinational unit test environment.

AMOALU is a purely combinational byte-masked ALU with five exported ports:
inputs `io_mask[7:0]`, `io_cmd[4:0]`, `io_lhs[63:0]`, `io_rhs[63:0]` and
output `io_out[63:0]`.  There is no clock, reset, valid/ready handshake,
backpressure or state, so a transaction is one complete input vector applied
and observed in the same combinational phase.

Lifecycle distinction for this combinational DUT:

* **emission** (`AmoaluOffer.emitted`): the complete input vector is applied
  through the driver/Bundle;
* **acceptance** (`AmoaluOffer.accepted` / `accept_event`): the driver returns
  the COMB_STABLE event for the same combinational phase; emission and
  acceptance are atomic here and never wait for a fabricated clock edge;
* **response** (`AmoaluObservation`): the monitor's immutable same-phase
  snapshot of all five ports;
* **completion** (`AmoaluExchange.checked` and env `finish()`): the checker
  compares the response against an independent expected value and `finish()`
  verifies transaction conservation.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Iterator, Mapping

MASK64 = (1 << 64) - 1

CMD_FAMILY_BY_CODE: dict[int, str] = {
    0x8: "add",
    0x9: "xor",
    0xA: "or",
    0xB: "and",
    0xC: "min_signed",
    0xD: "max_signed",
    0xE: "min_unsigned",
    0xF: "max_unsigned",
}
DEFAULT_CMD_CODES = frozenset(range(0x0, 0x8))
UNCLASSIFIED_CMD_CODES = frozenset(range(0x10, 0x20))
ALIGNED_HALFWORD_MASKS = frozenset((0x03, 0x0C, 0x30, 0xC0))


def _require_int(name: str, value: Any, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    if not minimum <= value <= maximum:
        raise ValueError(
            f"{name} out of range [{minimum}, {maximum}]: {value}"
        )
    return value


@dataclass(frozen=True, slots=True)
class AmoaluDomain:
    """Candidate classification of an AMOALU input vector's domain.

    Widths are already enforced by `AmoaluRequest`; this classification
    exposes which inferred command/mask family a vector belongs to and which
    specification open items still apply.  Open domains are characterized,
    never silently promoted to confirmed normal behavior.
    """

    cmd_family: str
    cmd_encoding: str
    mask_popcount: int
    mask_class: str
    open_reasons: tuple[str, ...] = ()

    @property
    def is_open(self) -> bool:
        return bool(self.open_reasons)


def classify_domain(mask: int, cmd: int) -> AmoaluDomain:
    """Classify `mask`/`cmd` into inferred families and open-domain flags."""

    _require_int("mask", mask, 0, 0xFF)
    _require_int("cmd", cmd, 0, 0x1F)
    if cmd in CMD_FAMILY_BY_CODE:
        family = CMD_FAMILY_BY_CODE[cmd]
        encoding = "inferred"
    elif cmd in DEFAULT_CMD_CODES:
        family = "default_rhs"
        encoding = "inferred_open"
    else:
        family = "unclassified_high"
        encoding = "open"

    popcount = mask.bit_count()
    reasons: list[str] = []
    if cmd in DEFAULT_CMD_CODES:
        reasons.append(
            "O-CMD-ENC: default command encoding 0x0..0x7 unconfirmed "
            "(inferred characterization)"
        )
    elif cmd in UNCLASSIFIED_CMD_CODES:
        reasons.append("O-CMD-ENC: command 0x10..0x1F unclassified (open)")

    if popcount == 0:
        mask_class = "p0_open"
        reasons.append(
            "O-MASK-DOMAIN: popcount=0 path is inferred characterization (open)"
        )
    elif popcount == 1:
        mask_class = "p1_byte"
    elif popcount == 2:
        if mask in ALIGNED_HALFWORD_MASKS:
            mask_class = "p2_aligned"
        else:
            mask_class = "p2_noncontiguous_open"
            reasons.append(
                "O-MASK-DOMAIN: non-contiguous/un-aligned popcount=2 mask (open)"
            )
    elif popcount == 3:
        mask_class = "p3_open"
        reasons.append(
            "O-MASK-DOMAIN: popcount=3 path is inferred characterization (open)"
        )
    else:
        mask_class = "p4_plus_wide"
        if family == "add":
            reasons.append(
                "O-MASK-DOMAIN: wide add mask[3] carry partition contract "
                "pending (inferred)"
            )
        elif family in (
            "min_signed",
            "max_signed",
            "min_unsigned",
            "max_unsigned",
        ):
            reasons.append(
                "O-WIDE-CMP: mask[4] selects 64-bit vs low-32-bit compare (open)"
            )

    return AmoaluDomain(
        cmd_family=family,
        cmd_encoding=encoding,
        mask_popcount=popcount,
        mask_class=mask_class,
        open_reasons=tuple(reasons),
    )


@dataclass(frozen=True, slots=True)
class AmoaluRequest:
    """One legal-width AMOALU input vector.

    Field widths come from the real exported port contract in
    `ut_project/docs/spec/design/AMOALU.md`.  The constructor rejects
    out-of-width values instead of silently truncating them; it does not
    restrict the open/inferred command or mask domains (O-CMD-ENC,
    O-MASK-DOMAIN), which are represented as-is for characterization.
    """

    mask: int
    cmd: int
    lhs: int
    rhs: int

    def __post_init__(self) -> None:
        _require_int("mask", self.mask, 0, 0xFF)
        _require_int("cmd", self.cmd, 0, 0x1F)
        _require_int("lhs", self.lhs, 0, MASK64)
        _require_int("rhs", self.rhs, 0, MASK64)

    def as_port_mapping(self) -> dict[str, int]:
        """Return the exact four-port input mapping used by the bundle."""

        return {
            "io_mask": self.mask,
            "io_cmd": self.cmd,
            "io_lhs": self.lhs,
            "io_rhs": self.rhs,
        }

    def to_mapping(self) -> dict[str, int]:
        """Alias for `as_port_mapping`."""

        return self.as_port_mapping()

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> "AmoaluRequest":
        """Build a request from an exact port-name mapping."""

        return request_from_mapping(mapping)

    @property
    def domain(self) -> AmoaluDomain:
        return classify_domain(self.mask, self.cmd)

    @property
    def open_domain_reasons(self) -> tuple[str, ...]:
        return self.domain.open_reasons


@dataclass(frozen=True, slots=True)
class AmoaluObservation:
    """One immutable same-phase snapshot of all five AMOALU ports.

    Captured synchronously by the output monitor at the COMB_STABLE phase
    after the driver has applied the input vector.  `tick`, `phase` and
    `kind` come from the Trigger event and bind the snapshot to the exact
    combinational evaluation that produced it.
    """

    io_mask: int
    io_cmd: int
    io_lhs: int
    io_rhs: int
    io_out: int
    tick: int | None = None
    phase: Any = None
    kind: Any = None

    def __post_init__(self) -> None:
        _require_int("io_mask", self.io_mask, 0, 0xFF)
        _require_int("io_cmd", self.io_cmd, 0, 0x1F)
        _require_int("io_lhs", self.io_lhs, 0, MASK64)
        _require_int("io_rhs", self.io_rhs, 0, MASK64)
        _require_int("io_out", self.io_out, 0, MASK64)

    def as_port_mapping(self) -> dict[str, int]:
        """Return the same-phase five-port snapshot for coverage sampling."""

        return {
            "io_mask": self.io_mask,
            "io_cmd": self.io_cmd,
            "io_lhs": self.io_lhs,
            "io_rhs": self.io_rhs,
            "io_out": self.io_out,
        }


@dataclass(frozen=True, slots=True)
class AmoaluOffer:
    """Request emission and combinational acceptance record.

    `emitted` records that the complete input vector was applied to the DUT
    ports.  `accepted` records that the driver observed the COMB_STABLE phase
    for that vector; `accept_event` binds the acceptance to the exact event.
    No clock wait or valid/ready handshake is fabricated.
    """

    request: AmoaluRequest
    accept_event: Any
    emitted: bool = True
    accepted: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.request, AmoaluRequest):
            raise TypeError("AmoaluOffer.request must be an AmoaluRequest")


@dataclass(frozen=True, slots=True)
class AmoaluExchange:
    """Structured lifecycle record for one combinational transaction."""

    offer: AmoaluOffer
    observation: AmoaluObservation
    checked: bool = False
    expected_out: int | None = None
    actual_out: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.offer, AmoaluOffer):
            raise TypeError("AmoaluExchange.offer must be an AmoaluOffer")
        if not isinstance(self.observation, AmoaluObservation):
            raise TypeError(
                "AmoaluExchange.observation must be an AmoaluObservation"
            )

    @property
    def request(self) -> AmoaluRequest:
        return self.offer.request

    def mark_checked(self, expected_out: int) -> "AmoaluExchange":
        _require_int("expected_out", expected_out, 0, MASK64)
        return replace(
            self,
            checked=True,
            expected_out=expected_out,
            actual_out=self.observation.io_out,
        )

    def __iter__(self) -> Iterator[Any]:
        """Backwards-compatible unpacking as `(accept_event, observation)`."""

        yield self.offer.accept_event
        yield self.observation


def request_from_mapping(mapping: Mapping[str, Any]) -> AmoaluRequest:
    """Build an AmoaluRequest from an exact port-name mapping."""

    if not isinstance(mapping, Mapping):
        raise TypeError("AmoaluRequest mapping must be a mapping")
    expected = {"io_mask", "io_cmd", "io_lhs", "io_rhs"}
    missing = sorted(expected - set(mapping))
    extra = sorted(set(mapping) - expected)
    if missing or extra:
        raise ValueError(
            f"AmoaluRequest mapping shape mismatch: missing={missing}, extra={extra}"
        )
    return AmoaluRequest(
        mask=mapping["io_mask"],
        cmd=mapping["io_cmd"],
        lhs=mapping["io_lhs"],
        rhs=mapping["io_rhs"],
    )


__all__ = [
    "ALIGNED_HALFWORD_MASKS",
    "CMD_FAMILY_BY_CODE",
    "DEFAULT_CMD_CODES",
    "MASK64",
    "UNCLASSIFIED_CMD_CODES",
    "AmoaluDomain",
    "AmoaluExchange",
    "AmoaluObservation",
    "AmoaluOffer",
    "AmoaluRequest",
    "classify_domain",
    "request_from_mapping",
]
