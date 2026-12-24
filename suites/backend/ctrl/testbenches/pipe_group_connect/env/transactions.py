"""Immutable transaction records shared by the PipeGroupConnect environment.

Identity and units follow the verification spec (身份、单位与粒度):

* a lane index is a physical slot; the payload offered on that slot is the
  identity source and the returned payload is compared back on the same slot;
* valid/ready are one bit per lane;
* payload is compared field by field, never as an aggregate integer.

The environment never derives expected values from these records; the model in
`env.model` owns the expected state and the monitor only captures actual
observations.  Split records keep the "offered -> accepted -> completed"
ledger honest and make the illegal-environment probe distinguishable from a
DUT failure.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Tuple

LANES = 8
LANE_MASK_ALL = (1 << LANES) - 1

Payload = Mapping[str, int]


class EnvContractError(RuntimeError):
    """The environment was used outside the legal-input domain."""


class IllegalAllFireError(EnvContractError):
    """io_outAllFire was asserted without all eight egress lanes valid & ready.

    This is an environment-law violation, not a DUT result.  The verification
    spec (RQ-ALLFIRE-ENV) forbids counting such a probe as DUT PASS or FAIL.
    """


def require_lane(lane: int) -> int:
    """Return a legal lane index, or raise EnvContractError."""
    if isinstance(lane, bool) or not isinstance(lane, int):
        raise EnvContractError(f"lane index must be an int, got {lane!r}")
    if lane < 0 or lane >= LANES:
        raise EnvContractError(f"lane {lane} is outside 0..{LANES - 1}")
    return lane


def require_bit(name: str, value: int) -> int:
    """Return a strict 0/1 level, or raise EnvContractError.

    Control values are never masked here: an out-of-range reset, flush or
    all-fire level is a contract violation, not a silent zero.
    """
    try:
        bit = int(value)
    except (TypeError, ValueError):
        raise EnvContractError(f"{name} must be 0 or 1, got {value!r}") from None
    if bit not in (0, 1):
        raise EnvContractError(f"{name} must be 0 or 1, got {value!r}")
    return bit


def check_payload_shape(
    lane_fields: Tuple[str, ...],
    lane: int,
    bits: Mapping[str, int],
    *,
    error_cls: type[EnvContractError] = EnvContractError,
) -> dict:
    """Return one lane payload with every field present exactly once.

    A missing field must not be zero-filled and an unknown field must not be
    silently dropped; both are rejected at the API boundary so a producer or
    environment mistake cannot hide behind a legal-looking pin subset.
    """
    if not isinstance(bits, Mapping):
        raise error_cls(
            f"payload for lane {lane} must be a mapping, got {type(bits).__name__}"
        )
    expected = tuple(lane_fields)
    known = set(expected)
    missing = [name for name in expected if name not in bits]
    unknown = [name for name in bits if name not in known]
    if missing:
        suffix = " ..." if len(missing) > 8 else ""
        raise error_cls(
            f"payload for lane {lane} is missing fields: "
            + ", ".join(missing[:8]) + suffix
        )
    if unknown:
        suffix = " ..." if len(unknown) > 8 else ""
        raise error_cls(
            f"payload for lane {lane} has unknown fields: "
            + ", ".join(map(str, unknown[:8])) + suffix
        )
    return {name: int(bits[name]) for name in expected}


@dataclass(frozen=True, slots=True)
class CycleInputs:
    """Starting values of the legal input domain for one rising edge."""

    reset: int
    flush: int
    out_all_fire: int
    in_valid: Tuple[int, ...]
    in_bits: Tuple[Payload, ...]
    out_ready: Tuple[int, ...]

    def __post_init__(self) -> None:
        if len(self.in_valid) != LANES or len(self.out_ready) != LANES:
            raise EnvContractError("CycleInputs requires exactly 8 lanes")
        if len(self.in_bits) != LANES:
            raise EnvContractError("CycleInputs requires payloads for 8 lanes")
        require_bit("reset", self.reset)
        require_bit("flush", self.flush)
        require_bit("out_all_fire", self.out_all_fire)
        for lane, level in enumerate(self.in_valid):
            require_bit(f"in_valid[{lane}]", level)
        for lane, level in enumerate(self.out_ready):
            require_bit(f"out_ready[{lane}]", level)

    @property
    def in_valid_mask(self) -> int:
        return sum((int(v) & 1) << lane for lane, v in enumerate(self.in_valid))

    @property
    def out_ready_mask(self) -> int:
        return sum((int(r) & 1) << lane for lane, r in enumerate(self.out_ready))


@dataclass(frozen=True, slots=True)
class CycleSnapshot:
    """One same-edge capture of every observed port after `dut.Step`.

    The capture is taken once per edge; checking and coverage consume this same
    immutable object so two consumers cannot disagree about one cycle.
    """

    reset: int
    flush: int
    out_all_fire: int
    in_valid: Tuple[int, ...]
    in_bits: Tuple[Payload, ...]
    in_ready: Tuple[int, ...]
    out_ready: Tuple[int, ...]
    out_valid: Tuple[int, ...]
    out_bits: Tuple[Payload, ...]

    def __post_init__(self) -> None:
        for name in ("in_valid", "in_ready", "out_ready", "out_valid"):
            if len(getattr(self, name)) != LANES:
                raise EnvContractError(f"CycleSnapshot.{name} must have 8 lanes")
        for name in ("in_bits", "out_bits"):
            if len(getattr(self, name)) != LANES:
                raise EnvContractError(f"CycleSnapshot.{name} must have 8 lanes")

    @property
    def in_valid_mask(self) -> int:
        return sum((int(v) & 1) << lane for lane, v in enumerate(self.in_valid))

    @property
    def in_ready_mask(self) -> int:
        return sum((int(v) & 1) << lane for lane, v in enumerate(self.in_ready))

    @property
    def out_ready_mask(self) -> int:
        return sum((int(v) & 1) << lane for lane, v in enumerate(self.out_ready))

    @property
    def out_valid_mask(self) -> int:
        return sum((int(v) & 1) << lane for lane, v in enumerate(self.out_valid))


@dataclass(frozen=True, slots=True)
class ModelState:
    """Expected egress state produced only by `env.model`."""

    valid: Tuple[int, ...]
    bits: Tuple[Payload, ...]

    def __post_init__(self) -> None:
        if len(self.valid) != LANES or len(self.bits) != LANES:
            raise EnvContractError("ModelState requires exactly 8 lanes")

    @property
    def valid_mask(self) -> int:
        return sum((int(v) & 1) << lane for lane, v in enumerate(self.valid))


@dataclass(frozen=True, slots=True)
class Response:
    """Identity of the first valid egress response observed by the checker."""

    lane: int
    cycle: int

    def __post_init__(self) -> None:
        require_lane(self.lane)
        if int(self.cycle) < 0:
            raise EnvContractError("response cycle must be non-negative")
