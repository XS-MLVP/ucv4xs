"""Stable Rename transaction API and ingress legal-domain schema (stage 9).

Why this module
---------------
``env.environment.RenameEnvironment`` must expose one explicit transaction API
with four *independent, assertable* states for a compressed group:

1. request emission   the group is presented on the ingress pins for one edge;
2. acceptance         every offered lane shows `io_in_i_valid & io_in_i_ready`;
3. first response     every accepted lane shows `io_out_i_valid == 1` on that
                      same rising edge (the egress response is combinational);
4. settlement         accepted and responded, and no lane that was not offered
                      produced a response.

`RenameAttempt` carries those four predicates separately, so a test asserts a
single state at a time and no hidden retry loop extends the wait. `emit()` in
`env.environment` advances exactly one rising edge per call.

Legal-domain source
-------------------
The field names and bit widths of each ingress lane come from the independent
port contract `env/ports.tsv`, which is derived row-for-row from appendix A of
`inputs/docs/Rename.md` (the provided requirement source), not from the DUT's
current pin values. The semantic legal domain comes from the design/verification
spec:

* every declared lane bit field of a real uop must be supplied explicitly, so a
  transaction never silently zero-fills a payload field (`requirements-boundary`
  / `legal-stimulus`: no silent补零, unknown keys raise);
* the valid lanes of one group are contiguous from lane 0 (R-INGRESS
  precondition "输入 valid 向量从 lane0 起连续");
* SSIT is a separate per-lane channel with exactly `valid`, `strict`, `ssid`
  (documented SSIT mapping source).

Anything outside that domain raises `RenameTransactionError` at call time, before
any pin is written.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, FrozenSet, Mapping, Optional, Tuple

from .bundle import INPUT

__all__ = [
    "LANES",
    "SSIT_FIELDS",
    "RenameTransactionError",
    "LaneSchema",
    "IngressSchema",
    "RenameRequest",
    "RenameAttempt",
    "build_ingress_schema",
    "is_lane_controlled_port",
]

#: The Rename ingress has a fixed 8-slot group (no parameter trimming).
LANES = 8

#: SSIT per-lane input fields and widths (port contract channel `ssit`).
SSIT_FIELDS: Dict[str, int] = {"valid": 1, "strict": 1, "ssid": 6}


class RenameTransactionError(ValueError):
    """A request violates the declared ingress legal domain."""


def _mask(width: int) -> int:
    return (1 << width) - 1


def _checked_int(label: str, value: Any, width: int) -> int:
    """Return `value` if it is a legal `width`-bit integer, else raise."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise RenameTransactionError(
            "%s must be an int, got %r" % (label, type(value).__name__ if not isinstance(value, int) else value)
        )
    if value < 0 or value > _mask(width):
        raise RenameTransactionError(
            "%s value %d is outside 0..%d (%d-bit)" % (label, value, _mask(width), width)
        )
    return int(value)


def is_lane_controlled_port(name: str) -> bool:
    """True if `name` belongs to a lane payload / valid / ssit channel.

    Such ports must be carried by the structured `lanes` / `ssit` arguments and
    may not be smuggled in through free-form `overrides`, which would bypass the
    schema.
    """
    if name.startswith("io_ssit_"):
        return True
    parts = name.split("_")
    if len(parts) >= 4 and parts[0] == "io" and parts[1] == "in" and parts[2].isdigit():
        return True
    return False


@dataclass(frozen=True)
class LaneSchema:
    """Declared field names and widths for one ingress lane."""

    lane: int
    width: Mapping[str, int]

    @property
    def fields(self) -> FrozenSet[str]:
        return frozenset(self.width)

    def blank(self) -> Dict[str, int]:
        """Every declared field at its legal zero, ready for explicit overrides."""
        return {name: 0 for name in self.width}

    def validate(self, payload: Mapping[str, int]) -> Dict[str, int]:
        """Validate one complete, explicit lane payload and return a plain copy."""
        if not isinstance(payload, Mapping):
            raise RenameTransactionError(
                "lane %d payload must be a mapping, got %r" % (self.lane, type(payload).__name__)
            )
        unknown = sorted(set(payload) - self.fields)
        if unknown:
            raise RenameTransactionError(
                "lane %d has undeclared field(s): %s" % (self.lane, ", ".join(unknown))
            )
        missing = sorted(self.fields - set(payload))
        if missing:
            raise RenameTransactionError(
                "lane %d is missing required field(s): %s" % (self.lane, ", ".join(missing))
            )
        return {
            name: _checked_int("lane %d field %s" % (self.lane, name), payload[name], self.width[name])
            for name in self.width
        }


@dataclass(frozen=True)
class IngressSchema:
    """The full ingress legal domain: per-lane payloads plus SSIT and overrides."""

    lanes: Mapping[int, LaneSchema]
    overridable: Mapping[str, int]

    def lane(self, lane: int) -> LaneSchema:
        schema = self.lanes.get(lane)
        if schema is None:
            raise RenameTransactionError(
                "lane index %r is outside the declared 0..%d" % (lane, LANES - 1)
            )
        return schema

    def blank(self, lane: int) -> Dict[str, int]:
        return self.lane(lane).blank()

    def validate_lanes(self, lanes: Mapping[int, Mapping[str, int]]) -> Dict[int, Dict[str, int]]:
        """Validate the offered lane map: indices legal and contiguous from lane 0."""
        if not isinstance(lanes, Mapping) or not lanes:
            raise RenameTransactionError("a request needs at least one offered lane")
        indices = []
        for key in lanes:
            if isinstance(key, bool) or not isinstance(key, int):
                raise RenameTransactionError("lane index must be an int, got %r" % (key,))
            if key < 0 or key >= LANES:
                raise RenameTransactionError(
                    "lane index %d is outside the declared 0..%d" % (key, LANES - 1)
                )
            indices.append(key)
        indices = sorted(indices)
        if indices != list(range(len(indices))):
            raise RenameTransactionError(
                "offered lanes must be contiguous from lane 0, got %r" % (indices,)
            )
        return {lane: self.lane(lane).validate(lanes[lane]) for lane in indices}

    def validate_ssit(
        self,
        ssit: Optional[Mapping[int, Mapping[str, int]]],
        offered: Tuple[int, ...],
    ) -> Dict[int, Dict[str, int]]:
        """Validate the optional per-lane SSIT inputs for offered lanes only."""
        if ssit is None:
            return {}
        if not isinstance(ssit, Mapping):
            raise RenameTransactionError(
                "ssit must be a mapping, got %r" % (type(ssit).__name__,)
            )
        out: Dict[int, Dict[str, int]] = {}
        for lane, fields in ssit.items():
            if isinstance(lane, bool) or not isinstance(lane, int):
                raise RenameTransactionError("ssit lane index must be an int, got %r" % (lane,))
            if lane < 0 or lane >= LANES:
                raise RenameTransactionError(
                    "ssit lane %d is outside the declared 0..%d" % (lane, LANES - 1)
                )
            if lane not in offered:
                raise RenameTransactionError(
                    "ssit provided for lane %d which is not offered" % (lane,)
                )
            if not isinstance(fields, Mapping):
                raise RenameTransactionError(
                    "ssit for lane %d must be a mapping, got %r" % (lane, type(fields).__name__)
                )
            unknown = sorted(set(fields) - set(SSIT_FIELDS))
            if unknown:
                raise RenameTransactionError(
                    "ssit lane %d has undeclared field(s): %s" % (lane, ", ".join(unknown))
                )
            missing = sorted(set(SSIT_FIELDS) - set(fields))
            if missing:
                raise RenameTransactionError(
                    "ssit lane %d is missing required field(s): %s" % (lane, ", ".join(missing))
                )
            out[lane] = {
                name: _checked_int("ssit lane %d %s" % (lane, name), fields[name], SSIT_FIELDS[name])
                for name in SSIT_FIELDS
            }
        return out

    def validate_overrides(
        self, overrides: Optional[Mapping[str, int]]
    ) -> Dict[str, int]:
        """Validate semantic overrides (ready/canAccept/...). No lane/ssit bypass."""
        if overrides is None:
            return {}
        if not isinstance(overrides, Mapping):
            raise RenameTransactionError(
                "overrides must be a mapping, got %r" % (type(overrides).__name__,)
            )
        out: Dict[str, int] = {}
        for name, value in overrides.items():
            if name not in self.overridable:
                raise RenameTransactionError(
                    "override %r is not a declared non-clock input" % (name,)
                )
            if is_lane_controlled_port(name):
                raise RenameTransactionError(
                    "override %r must be carried by the lanes/ssit payload, not overrides" % (name,)
                )
            out[name] = _checked_int("override %s" % name, value, self.overridable[name])
        return out


def build_ingress_schema(specs: Mapping[str, Any]) -> IngressSchema:
    """Build the ingress legal domain from the independent port contract.

    A lane field set is every declared input port `io_in_<lane>_bits_<field>`;
    its width is the declared width in the contract (requirement appendix A).
    """
    lanes: Dict[int, LaneSchema] = {}
    for lane in range(LANES):
        prefix = "io_in_%d_bits_" % lane
        widths: Dict[str, int] = {}
        for name, spec in specs.items():
            if getattr(spec, "direction", None) == INPUT and name.startswith(prefix):
                widths[name[len(prefix):]] = int(spec.width)
        if not widths:
            raise RenameTransactionError(
                "the port contract declares no bits for ingress lane %d" % lane
            )
        lanes[lane] = LaneSchema(lane=lane, width=widths)
    overridable: Dict[str, int] = {}
    for name, spec in specs.items():
        if getattr(spec, "direction", None) == INPUT and name not in ("clock", "reset"):
            overridable[name] = int(spec.width)
    return IngressSchema(lanes=lanes, overridable=overridable)


@dataclass(frozen=True)
class RenameRequest:
    """A validated compressed-group request, ready to be emitted once."""

    lanes: Mapping[int, Mapping[str, int]]
    ssit: Mapping[int, Mapping[str, int]]
    overrides: Mapping[str, int]

    @property
    def lane_indices(self) -> Tuple[int, ...]:
        return tuple(sorted(self.lanes))


@dataclass(frozen=True)
class RenameAttempt:
    """One rising-edge presentation plus the four independent outcomes."""

    request: RenameRequest
    observation: Any
    emitted_lanes: Tuple[int, ...]
    accepted_lanes: Tuple[int, ...]
    responded_lanes: Tuple[int, ...]
    spurious_lanes: Tuple[int, ...] = ()

    @property
    def emitted(self) -> bool:
        """Every offered lane reached the pins with io_in_i_valid == 1."""
        return set(self.emitted_lanes) == set(self.request.lane_indices)

    @property
    def accepted(self) -> bool:
        """Every offered lane was accepted (io_in_i_valid & io_in_i_ready)."""
        return set(self.accepted_lanes) == set(self.request.lane_indices)

    @property
    def responded(self) -> bool:
        """Every offered lane has a first valid egress response on this edge."""
        return set(self.responded_lanes) == set(self.request.lane_indices)

    @property
    def settled(self) -> bool:
        """Accepted, first response observed, and no un-offered lane replied."""
        return self.emitted and self.accepted and self.responded and not self.spurious_lanes

    @property
    def missing_acceptance(self) -> Tuple[int, ...]:
        return tuple(lane for lane in self.request.lane_indices if lane not in self.accepted_lanes)

    @property
    def missing_response(self) -> Tuple[int, ...]:
        return tuple(lane for lane in self.request.lane_indices if lane not in self.responded_lanes)
