"""Unique input drivers for the VirtualLoadQueue environment.

Each channel owns its complete exported input pin set and is implemented with
Toffee's `SyncSingleCycleDriver` (one rising-edge acceptance per send).
Encoder functions reject unknown/missing fields and out-of-width values so a
transaction cannot silently truncate or zero-pad a physical pin.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Sequence, Tuple

from toffee import SyncSingleCycleDriver

from env.bundle import BundleOwnershipError, PortBundle

__all__ = [
    "ENQ_LANE_FIELDS",
    "LDIN_LANE_FIELDS",
    "REDIRECT_FIELDS",
    "VirtualLoadQueueDrivers",
    "create_drivers",
    "verify_driver_ownership",
    "zero_enq_lanes",
    "zero_ldin_lanes",
    "zero_redirect",
    "normalize_enq_request",
    "normalize_ldin_request",
    "normalize_redirect_request",
]


ENQ_LANE_FIELDS = (
    "valid",
    "rob_flag",
    "rob_value",
    "is_former",
    "lq_flag",
    "lq_value",
    "num_ls_elem",
)
LDIN_LANE_FIELDS = ("valid", "lq_idx_value", "update_addr_valid", "need_rep")
REDIRECT_FIELDS = ("valid", "level", "rob_flag", "rob_value", "is_former")

_WIDTHS = {
    "valid": 1,
    "level": 1,
    "rob_flag": 1,
    "rob_value": 8,
    "is_former": 1,
    "lq_flag": 1,
    "lq_value": 7,
    "num_ls_elem": 5,
    "lq_idx_value": 7,
    "update_addr_valid": 1,
    "need_rep": 1,
}


def _zero_lane(fields) -> Dict[str, int]:
    return {name: 0 for name in fields}


def zero_enq_lanes() -> Tuple[Dict[str, int], ...]:
    return tuple(_zero_lane(ENQ_LANE_FIELDS) for _ in range(8))


def zero_ldin_lanes() -> Tuple[Dict[str, int], ...]:
    return tuple(_zero_lane(LDIN_LANE_FIELDS) for _ in range(3))


def zero_redirect() -> Dict[str, int]:
    return _zero_lane(REDIRECT_FIELDS)


def _checked_int(name: str, value: Any) -> int:
    if isinstance(value, bool):
        number = int(value)
    elif isinstance(value, int):
        number = value
    else:
        raise TypeError("field %s must be an int/bool, got %r" % (name, value))
    width = _WIDTHS[name]
    if number < 0 or number >= (1 << width):
        raise ValueError(
            "field %s=%d does not fit unsigned %d-bit pin" % (name, number, width)
        )
    return number


def _complete_lane(
    fields: Sequence[str],
    raw: Mapping[str, Any] | None,
    *,
    default_valid: int = 1,
) -> Dict[str, int]:
    if raw is None:
        return _zero_lane(fields)
    if not isinstance(raw, Mapping):
        raise TypeError("lane request must be a mapping or None, got %r" % (raw,))
    unknown = sorted(set(raw) - set(fields))
    if unknown:
        raise KeyError("unknown lane fields: " + ", ".join(unknown))
    lane = _zero_lane(fields)
    if "valid" in fields:
        lane["valid"] = default_valid
    for name, value in raw.items():
        lane[name] = _checked_int(name, value)
    return lane


def normalize_enq_request(lanes: Any) -> Tuple[Dict[str, int], ...]:
    """Normalize one dispatch cycle into 8 complete lane mappings."""
    if isinstance(lanes, Mapping):
        result = []
        for index in range(8):
            result.append(_complete_lane(ENQ_LANE_FIELDS, lanes.get(index)))
        unknown = sorted(key for key in lanes if key not in range(8))
        if unknown:
            raise KeyError("dispatch lane indices must be 0..7: %r" % unknown)
        return tuple(result)
    if isinstance(lanes, (str, bytes)) or not isinstance(lanes, Sequence):
        raise TypeError("dispatch lanes must be a mapping or sequence of 8 lanes")
    if len(lanes) != 8:
        raise ValueError("dispatch cycle requires exactly 8 lanes, got %d" % len(lanes))
    return tuple(_complete_lane(ENQ_LANE_FIELDS, lane) for lane in lanes)


def normalize_ldin_request(entries: Any) -> Tuple[Dict[str, int], ...]:
    """Normalize one writeback cycle into 3 complete lane mappings."""
    if isinstance(entries, Mapping):
        result = []
        for index in range(3):
            result.append(_complete_lane(LDIN_LANE_FIELDS, entries.get(index)))
        unknown = sorted(key for key in entries if key not in range(3))
        if unknown:
            raise KeyError("writeback lane indices must be 0..2: %r" % unknown)
        return tuple(result)
    if isinstance(entries, (str, bytes)) or not isinstance(entries, Sequence):
        raise TypeError("writeback entries must be a mapping or sequence of 3 lanes")
    if len(entries) != 3:
        raise ValueError("writeback cycle requires exactly 3 lanes, got %d" % len(entries))
    return tuple(_complete_lane(LDIN_LANE_FIELDS, lane) for lane in entries)


def normalize_redirect_request(redirect: Mapping[str, Any] | None) -> Dict[str, int]:
    """Normalize one redirect cycle."""
    if redirect is None:
        return zero_redirect()
    if not isinstance(redirect, Mapping):
        raise TypeError("redirect request must be a mapping or None")
    return _complete_lane(REDIRECT_FIELDS, redirect)


def _encode_enq(request) -> Tuple[Dict[str, int], ...]:
    return normalize_enq_request(request)


def _encode_ldin(request) -> Tuple[Dict[str, int], ...]:
    return normalize_ldin_request(request)


def _encode_redirect(request) -> Dict[str, int]:
    return normalize_redirect_request(request)


def _encode_reset(request) -> int:
    value = _checked_int("valid", request)
    if value not in (0, 1):
        raise ValueError("reset must be 0 or 1")
    return value


@dataclass(frozen=True)
class VirtualLoadQueueDrivers:
    reset: SyncSingleCycleDriver
    dispatch: SyncSingleCycleDriver
    writeback: SyncSingleCycleDriver
    redirect: SyncSingleCycleDriver

    def all(self):
        return (self.reset, self.dispatch, self.writeback, self.redirect)


def create_drivers(clock, ports: PortBundle) -> VirtualLoadQueueDrivers:
    """Create one unique driver per input channel."""
    bundle = ports.bundle
    return VirtualLoadQueueDrivers(
        reset=SyncSingleCycleDriver(
            clock,
            bundle.reset,
            idle=0,
            name="vlq_reset",
            encoder=_encode_reset,
        ),
        dispatch=SyncSingleCycleDriver(
            clock,
            bundle.enq,
            idle=zero_enq_lanes(),
            name="vlq_dispatch",
            encoder=_encode_enq,
        ),
        writeback=SyncSingleCycleDriver(
            clock,
            bundle.ldin,
            idle=zero_ldin_lanes(),
            name="vlq_writeback",
            encoder=_encode_ldin,
        ),
        redirect=SyncSingleCycleDriver(
            clock,
            bundle.redirect,
            idle=zero_redirect(),
            name="vlq_redirect",
            encoder=_encode_redirect,
        ),
    )


def verify_driver_ownership(
    drivers: VirtualLoadQueueDrivers, ports: PortBundle, dut
) -> None:
    """Verify each driver claims exactly the pins of its declared owner role."""
    expected = {}
    for claim in ports.claims:
        expected.setdefault(claim.owner, set()).add(id(getattr(dut, claim.source)))
    actual = {
        "driver:reset": {id(signal) for signal in drivers.reset._driven_signals},
        "driver:dispatch": {id(signal) for signal in drivers.dispatch._driven_signals},
        "driver:writeback": {id(signal) for signal in drivers.writeback._driven_signals},
        "driver:redirect": {id(signal) for signal in drivers.redirect._driven_signals},
    }
    for owner, actual_ids in actual.items():
        expected_ids = expected.get(owner, set())
        if actual_ids != expected_ids:
            missing = sorted(
                ports.ownership.by_source()[source].source
                for source in ()
            )
            raise BundleOwnershipError(
                "driver ownership mismatch for %s: expected %d pins, got %d"
                % (owner, len(expected_ids), len(actual_ids))
            )
    for owner in ("driver:reset", "driver:dispatch", "driver:writeback", "driver:redirect"):
        if owner not in actual:
            raise BundleOwnershipError("missing driver for owner %s" % owner)
    if expected.get("monitor", set()) and not all(
        ports.ownership.owner(claim.source) == "monitor"
        for claim in ports.claims
        if claim.direction == "out"
    ):
        raise BundleOwnershipError("output ownership must be monitor")
