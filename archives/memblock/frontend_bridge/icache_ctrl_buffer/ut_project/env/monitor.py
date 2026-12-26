"""Immutable cycle snapshot construction for the single DUT Monitor path."""

from __future__ import annotations

from typing import Any, Mapping

from toffee import LogicValue


def _as_int(value: Any) -> int:
    if isinstance(value, LogicValue):
        return value.as_int(strict=False)
    return int(value)


def flatten_bundle_sample(
    sample: Any,
    *,
    cycle: int,
    tick: int | None = None,
) -> dict[str, int]:
    """Flatten one BundleValue sample into the contract snapshot keys.

    Keys match coverage.py and the checker: both channels are captured from the
    same immutable Bundle sample at one DriveStable phase.
    """

    in_a = sample["in_a"]
    out_a = sample["out_a"]
    in_d = sample["in_d"]
    out_d = sample["out_d"]
    a_in_bits = in_a["bits"]
    a_out_bits = out_a["bits"]
    d_in_bits = in_d["bits"]
    d_out_bits = out_d["bits"]

    snapshot = {
        "cycle": int(cycle),
        "tick": -1 if tick is None else int(tick),
        "reset": _as_int(sample["reset"]),
        "a_in_valid": _as_int(in_a["valid"]),
        "a_in_ready": _as_int(in_a["ready"]),
        "a_out_valid": _as_int(out_a["valid"]),
        "a_out_ready": _as_int(out_a["ready"]),
        "d_out_valid": _as_int(out_d["valid"]),
        "d_out_ready": _as_int(out_d["ready"]),
        "d_in_valid": _as_int(in_d["valid"]),
        "d_in_ready": _as_int(in_d["ready"]),
    }
    for field in ("opcode", "param", "size", "source", "address", "mask", "data", "corrupt"):
        snapshot[f"a_in_{field}"] = _as_int(a_in_bits[field])
    for field in ("opcode", "size", "source", "address", "mask", "data"):
        snapshot[f"a_out_{field}"] = _as_int(a_out_bits[field])
    for field in ("opcode", "size", "source", "data"):
        snapshot[f"d_out_{field}"] = _as_int(d_out_bits[field])
    for field in ("opcode", "param", "size", "source", "sink", "denied", "data", "corrupt"):
        snapshot[f"d_in_{field}"] = _as_int(d_in_bits[field])
    return snapshot


SNAPSHOT_KEYS = frozenset(
    {
        "cycle",
        "tick",
        "reset",
        "a_in_valid", "a_in_ready", "a_out_valid", "a_out_ready",
        "d_out_valid", "d_out_ready", "d_in_valid", "d_in_ready",
        *(f"a_in_{f}" for f in ("opcode", "param", "size", "source", "address", "mask", "data", "corrupt")),
        *(f"a_out_{f}" for f in ("opcode", "size", "source", "address", "mask", "data")),
        *(f"d_out_{f}" for f in ("opcode", "size", "source", "data")),
        *(f"d_in_{f}" for f in ("opcode", "param", "size", "source", "sink", "denied", "data", "corrupt")),
    }
)


__all__ = ["SNAPSHOT_KEYS", "flatten_bundle_sample"]
