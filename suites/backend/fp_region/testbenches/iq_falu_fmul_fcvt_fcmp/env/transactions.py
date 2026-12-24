"""Transaction and immutable-snapshot types for the IssueQueue environment.

These types are the boundary between tests (which speak in queue transactions)
and the environment (which owns the physical pins, clock, monitor and checker).
Tests never touch ``dut`` pins directly.

The payload fields mirror the *exported* enq/deq leaves. Raw ``srcType[3]``,
``lastUop`` and ``srcState`` have no exported read path and stay at their driven
values as input history only; they are not claimed as observable deq fields.

The transaction API keeps the four protocol stages distinct:

* **offered** — the producer side request a test hands to ``offer``/``offer_pair``;
* **accepted** — observed at the sampling edge as ``enq_valid & ~flush`` (there is
  no reverse ``ready``; the producer must hold/stop when it cannot be accepted);
* **issued** — observed when ``out_deq_0_valid`` is asserted and the emitted
  payload is matched against the accepted input history;
* **response / completion / cancel** — response and cancel are *injected*
  producer pulses; item-level completion is only recorded when an independent
  release model proves it. Injecting a response must never be reported as a
  completion.

Field validation is strict. Unknown keys, missing required keys, an explicit
``valid`` (the transport drives it) and values outside the accepted bundle width
raise :class:`EnqValidationError`; nothing is silently zero-filled at the
transport boundary. ``make_enq_fields`` is an explicit convenience that starts
from a complete, documented legal baseline so callers still pass every field.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from .bundle import ENQ_LEAVES, expected_width


def _alias(leaf: str) -> str:
    return leaf[len("bits_"):] if leaf.startswith("bits_") else leaf


#: Every driven enq field alias, in the generated-port order (``valid`` excluded).
ENQ_DRIVEN_FIELDS = tuple(
    alias for alias in (_alias(leaf) for leaf in ENQ_LEAVES) if alias != "valid"
)
_ENQ_DRIVEN_SET = frozenset(ENQ_DRIVEN_FIELDS)

# Identity fields a deq emission can be matched against on the input history.
# These are all exported on both enq (input) and deq (output).
DEQ_IDENTITY_FIELDS = (
    "fuType",
    "opcode",
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "chanelIdx",
    "uopIdx",
    "psrc_0",
    "psrc_1",
    "psrc_2",
    "pdest",
    "gpWen",
    "fpWen",
    "fflagsWen",
    "latency",
    "src12Rev",
    "frm",
)

#: Complete legal baseline: one representative value for every driven field.
#: Callers override what the scenario cares about; no field is omitted.
LEGAL_ENQ_BASELINE: dict[str, int] = {
    "fuType": 0x00000004,
    "opcode": 0x21,
    "src12Rev": 0,
    "srcType_0": 0,
    "srcType_1": 0,
    "srcType_2": 0,
    "uopIdx": 0,
    "lastUop": 0,
    "gpWen": 1,
    "fpWen": 0,
    "frm": 0,
    "fflagsWen": 0,
    "latency": 2,
    "robIdx_flag": 0,
    "robIdx_value": 5,
    "robIdx_isFormer": 0,
    "chanelIdx": 1,
    "psrc_0": 1,
    "psrc_1": 2,
    "psrc_2": 3,
    "pdest": 9,
    "srcState_0": 0,
    "srcState_1": 0,
    "srcState_2": 0,
    "srcLoadDependency_0_0": 0,
    "srcLoadDependency_0_1": 0,
    "srcLoadDependency_0_2": 0,
    "srcLoadDependency_1_0": 0,
    "srcLoadDependency_1_1": 0,
    "srcLoadDependency_1_2": 0,
    "srcLoadDependency_2_0": 0,
    "srcLoadDependency_2_1": 0,
    "srcLoadDependency_2_2": 0,
}


class EnqValidationError(ValueError):
    """The caller supplied an illegal or incomplete enqueue request."""


def make_enq_fields(**overrides: int) -> dict[str, int]:
    """Return a complete legal enq payload with ``overrides`` applied.

    This is a convenience over :data:`LEGAL_ENQ_BASELINE`; every field is still
    present in the returned mapping, unknown keys are rejected and ``valid`` may
    not be supplied (the transport drives it).
    """
    unknown = sorted(set(overrides) - _ENQ_DRIVEN_SET)
    if unknown:
        raise EnqValidationError(
            f"unknown enq field(s): {', '.join(unknown)}; "
            f"allowed: {', '.join(ENQ_DRIVEN_FIELDS)}"
        )
    payload = dict(LEGAL_ENQ_BASELINE)
    payload.update({key: int(value) for key, value in overrides.items()})
    return payload


def validate_enq_fields(fields: Mapping[str, int]) -> dict[str, int]:
    """Validate one complete enqueue request and return int-coerced fields.

    Rejects (never fills): unknown keys, missing required keys, an explicit
    ``valid``, non-integer values, negative values and values that overflow the
    accepted per-field width. Encoding legality beyond width (``srcType`` bit3,
    ``srcState`` polarity, ``fuType`` classification) is *open* in the accepted
    spec and is deliberately not asserted here as an oracle.
    """
    if not isinstance(fields, Mapping):
        raise EnqValidationError(f"enq fields must be a mapping, got {type(fields)!r}")
    problems: list[str] = []
    if "valid" in fields:
        problems.append("'valid' is driven by the transport and must not be supplied")
    unknown = sorted(set(fields) - _ENQ_DRIVEN_SET - {"valid"})
    if unknown:
        problems.append(f"unknown field(s): {', '.join(unknown)}")
    missing = [name for name in ENQ_DRIVEN_FIELDS if name not in fields]
    if missing:
        problems.append(f"missing field(s): {', '.join(missing)}")
    if problems:
        raise EnqValidationError("; ".join(problems))

    coerced: dict[str, int] = {}
    for name in ENQ_DRIVEN_FIELDS:
        raw = fields[name]
        try:
            value = int(raw)
        except (TypeError, ValueError):
            problems.append(f"{name} is not an integer: {raw!r}")
            continue
        width = expected_width(name)
        if value < 0 or value >= (1 << width):
            problems.append(
                f"{name}={value} overflows accepted width {width} "
                f"(legal range 0..{(1 << width) - 1})"
            )
            continue
        coerced[name] = value
    if problems:
        raise EnqValidationError("; ".join(problems))
    return coerced


def zero_mapping(keys) -> dict[str, int]:
    """Return an all-zero drive/idle mapping for one bundle's field aliases."""
    return {key: 0 for key in keys}


@dataclass
class EnqTransaction:
    """One enqueue offer recorded from the producer side (input history)."""

    seq: int
    channel: int
    fields: Mapping[str, int]
    tick: int | None = None
    accepted: bool | None = None
    observed_valid: bool | None = None

    def payload(self) -> dict[str, int]:
        return dict(self.fields)

    def identity(self) -> tuple:
        return tuple(int(self.fields.get(name, 0)) for name in DEQ_IDENTITY_FIELDS)


@dataclass
class CycleSnapshot:
    """Immutable same-cycle snapshot of every relevant channel.

    ``inputs`` holds the driven input bundles sampled at the same rising edge as
    the outputs. ``deq``/``status``/``wb_*`` are the observable outputs. The
    monitor captures this once per cycle; the checker and coverage consume the
    same object, so no separate path can re-read the live DUT.
    """

    tick: int | None
    inputs: Mapping[str, Mapping[str, int]]
    deq: Mapping[str, int]
    status: Mapping[str, int]
    wb_busy_int: Mapping[str, int]
    wb_busy_fp: Mapping[str, int]

    def input(self, group: str) -> Mapping[str, int]:
        return self.inputs.get(group, {})

    def deq_valid(self) -> bool:
        return bool(self.deq.get("valid", 0))

    def valid_num(self) -> int:
        return int(self.status.get("validNum", 0))

    def can_accept(self) -> bool:
        return bool(self.status.get("canAccept", 0))


@dataclass
class ResponseInjection:
    """A producer-side response pulse that was driven into the DUT.

    This is *not* a completion. Item-level release is only recorded when an
    independent release model proves it; ``phase`` mapping is ``open`` in the
    accepted spec (R-RESP-PHASE), so the environment records the injection and
    leaves completion accounting to a later model.
    """

    phase: str
    kind: str
    src: int | None
    tick: int | None
    snapshot: CycleSnapshot | None = None


@dataclass
class CancelInjection:
    """A producer-side flush or load-cancel pulse that was driven into the DUT."""

    source: str
    payload: Mapping[str, int]
    tick: int | None
    snapshot: CycleSnapshot | None = None


def deq_identity(deq: Mapping[str, int]) -> tuple:
    return tuple(int(deq.get(name, 0)) for name in DEQ_IDENTITY_FIELDS)


__all__ = [
    "DEQ_IDENTITY_FIELDS",
    "ENQ_DRIVEN_FIELDS",
    "LEGAL_ENQ_BASELINE",
    "EnqValidationError",
    "make_enq_fields",
    "validate_enq_fields",
    "EnqTransaction",
    "CycleSnapshot",
    "ResponseInjection",
    "CancelInjection",
    "zero_mapping",
    "deq_identity",
]
