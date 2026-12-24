"""Toffee Bundle port map and unique pin ownership for FpRFReadArbiter.

This module binds the *actual* native DUT pins through :class:`toffee.data.Bundle`
and :class:`toffee.data.Field`.  It enforces four properties that later drivers,
monitors and checkers rely on:

* every expected payload/ready field exists as a real exported pin (missing
  fields raise, nothing is silently zero-filled);
* every bound pin has the expected bit width and direction;
* every leaf pin is claimed exactly once, so an input cannot be driven by two
  drivers and an output cannot be claimed by two consumers;
* the discovered channel set has exactly the contractual shape (51 input
  channels with eight pins each, 14 output channels with seven pins each).

The class also records the claim report so a plugin/agent can expose port
ownership instead of sprinkling physical pin strings across tests.  It does not
drive, sample or advance the DUT.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping, Tuple

from toffee.data import Bundle, Field

from suites.backend.fp_region.testbenches.fp_rf_read_arbiter.transactions import (
    PAYLOAD_FIELDS,
    PAYLOAD_WIDTHS,
    PIN_SUFFIX_TO_FIELD,
    READY_FIELD,
    READY_WIDTH,
)

# Contractual channel counts from the independent design spec appendix A.
EXPECTED_INPUT_CHANNELS = 51
EXPECTED_OUTPUT_CHANNELS = 14

INPUT_PIN_PREFIX = "io_in_"
OUTPUT_PIN_PREFIX = "io_out_"
CLOCK_PIN = "clock"
RESET_PIN = "reset"

DIRECTION_IN = "in"
DIRECTION_OUT = "out"

# Owners are labels, not implementations.  A single owner may cover many pins;
# the registry rejects any second claim, regardless of owner, on one pin.
OWNER_STIMULUS = "driver.input_payload"
OWNER_OBSERVE = "monitor.observe"
OWNER_CLOCK_RESET = "harness.clock_reset"


class PortBindingError(Exception):
    """A real DUT port is missing, wrongly sized or driven in the wrong direction."""


class PortClaimError(PortBindingError):
    """A pin was claimed twice (duplicate driver, duplicate consumer or overlap)."""


@dataclass(frozen=True)
class PinClaim:
    pin: str
    owner: str
    direction: str
    width: int


class PinOwnership:
    """Single-writer claim ledger for the real power pins of one DUT."""

    def __init__(self) -> None:
        self._claims: Dict[str, PinClaim] = {}

    def claim(self, pin: str, owner: str, direction: str, width: int) -> PinClaim:
        if not isinstance(pin, str) or not pin:
            raise PortClaimError(f"invalid pin name for owner {owner!r}: {pin!r}")
        if direction not in (DIRECTION_IN, DIRECTION_OUT):
            raise PortClaimError(f"{pin}: invalid claim direction {direction!r}")
        previous = self._claims.get(pin)
        if previous is not None:
            raise PortClaimError(
                f"pin {pin!r} already claimed by {previous.owner!r} "
                f"({previous.direction}, width {previous.width}); "
                f"{owner!r} claim conflicts"
            )
        claim = PinClaim(pin=pin, owner=owner, direction=direction, width=width)
        self._claims[pin] = claim
        return claim

    def names(self) -> Tuple[str, ...]:
        return tuple(sorted(self._claims))

    def report(self) -> Dict[str, Dict[str, object]]:
        return {
            pin: {
                "owner": claim.owner,
                "direction": claim.direction,
                "width": claim.width,
            }
            for pin, claim in sorted(self._claims.items())
        }

    def owner_of(self, pin: str) -> str:
        try:
            return self._claims[pin].owner
        except KeyError as error:
            raise PortClaimError(f"pin {pin!r} has no owner") from error

    def __len__(self) -> int:
        return len(self._claims)


# ---------------------------------------------------------------------------
# Discovery and shape checks
# ---------------------------------------------------------------------------


def _split_leaf_pin(name: str, prefix: str) -> Tuple[str, str] | None:
    """Split ``<prefix><base>_<suffix>`` into ``(base, transaction_field)``.

    Only known leaf suffixes match.  Aggregate/struct pseudo-pins such as
    ``io_in_0`` or ``io_in_0_0_0_bits_robIdx`` are intentionally ignored; they
    are views over the same leaves, not separate physical ports.
    """
    if not name.startswith(prefix):
        return None
    rest = name[len(prefix):]
    for suffix, field in PIN_SUFFIX_TO_FIELD:
        tail = "_" + suffix
        if rest.endswith(tail) and len(rest) > len(tail):
            return rest[: -len(tail)], field
    return None


def _pin_width(signal) -> int:
    width = int(signal.W())
    return 1 if width == 0 else width


def _pin_direction(signal) -> str:
    if signal.IsInIO():
        return DIRECTION_IN
    if signal.IsOutIO():
        return DIRECTION_OUT
    return "inout"


def discover_channels(dut) -> Tuple[Dict[str, Dict[str, str]], Dict[str, Dict[str, str]]]:
    """Return ``({base: {field: pin}}, ...)`` for input and output channels."""
    inputs: Dict[str, Dict[str, str]] = {}
    outputs: Dict[str, Dict[str, str]] = {}
    for name, value in vars(dut).items():
        if not callable(getattr(value, "W", None)):
            continue
        split = _split_leaf_pin(name, INPUT_PIN_PREFIX)
        if split is not None:
            base, field = split
            inputs.setdefault(base, {})[field] = name
            continue
        split = _split_leaf_pin(name, OUTPUT_PIN_PREFIX)
        if split is not None:
            base, field = split
            outputs.setdefault(base, {})[field] = name
    return inputs, outputs


def _input_fields() -> Tuple[str, ...]:
    return tuple(PAYLOAD_FIELDS) + (READY_FIELD,)


def _output_fields() -> Tuple[str, ...]:
    return tuple(PAYLOAD_FIELDS)


def _validate_shape(
    kind: str,
    channels: Mapping[str, Mapping[str, str]],
    expected_fields: Iterable[str],
    expected_count: int,
) -> None:
    expected = set(expected_fields)
    problems: List[str] = []
    if len(channels) != expected_count:
        problems.append(
            f"{kind} channel count {len(channels)} != expected {expected_count}"
        )
    for base, fields in sorted(channels.items()):
        present = set(fields)
        missing = expected - present
        extra = present - expected
        if missing:
            problems.append(f"{kind} channel {base!r} missing fields {sorted(missing)}")
        if extra:
            problems.append(f"{kind} channel {base!r} unexpected fields {sorted(extra)}")
    if problems:
        raise PortBindingError("; ".join(problems))


# ---------------------------------------------------------------------------
# Pin-level binding and ownership
# ---------------------------------------------------------------------------


def _require_pin(dut, pin: str) -> object:
    if not hasattr(dut, pin):
        raise PortBindingError(f"missing exported DUT pin {pin!r}")
    return getattr(dut, pin)


def verify_and_claim_pin(
    dut,
    pin: str,
    *,
    owner: str,
    direction: str,
    width: int,
    registry: PinOwnership,
) -> None:
    """Verify one pin's presence, direction and width, then claim it once."""
    signal = _require_pin(dut, pin)
    actual_width = _pin_width(signal)
    if actual_width != width:
        raise PortBindingError(
            f"{pin}: width mismatch expected={width} actual={actual_width}"
        )
    actual_direction = _pin_direction(signal)
    if actual_direction != direction:
        raise PortBindingError(
            f"{pin}: direction mismatch expected={direction} actual={actual_direction}"
        )
    registry.claim(pin, owner, direction, width)


def _schema_for_input(channels: Mapping[str, Mapping[str, str]]) -> Dict[str, object]:
    schema: Dict[str, object] = {}
    for base, fields in channels.items():
        schema[f"in_{base}"] = {
            field: Field(fields[field], PAYLOAD_WIDTHS[field])
            for field in PAYLOAD_FIELDS
            if field in fields
        }
    return schema


def _schema_for_observe(
    inputs: Mapping[str, Mapping[str, str]],
    outputs: Mapping[str, Mapping[str, str]],
) -> Dict[str, object]:
    schema: Dict[str, object] = {}
    for base, fields in inputs.items():
        if READY_FIELD in fields:
            schema[f"in_{base}"] = {READY_FIELD: Field(fields[READY_FIELD], READY_WIDTH)}
    for base, fields in outputs.items():
        schema[f"out_{base}"] = {
            field: Field(fields[field], PAYLOAD_WIDTHS[field]) for field in PAYLOAD_FIELDS
        }
    return schema


def _claim_schema(
    dut,
    schema: Mapping[str, object],
    *,
    owner: str,
    direction: str,
    registry: PinOwnership,
) -> None:
    for entry in schema.values():
        specs = [entry] if isinstance(entry, Field) else list(entry.values())
        for spec in specs:
            verify_and_claim_pin(
                dut,
                spec.source,
                owner=owner,
                direction=direction,
                width=spec.width,
                registry=registry,
            )


# ---------------------------------------------------------------------------
# Interface
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class InterfaceBundles:
    """Real-pin bundles and their unique ownership for one DUT instance."""

    stimulus: Bundle
    observe: Bundle
    clock_reset: Bundle
    ownership: PinOwnership
    input_channels: Tuple[str, ...]
    output_channels: Tuple[str, ...]

    @property
    def claim_count(self) -> int:
        return len(self.ownership)

    def owner_of(self, pin: str) -> str:
        return self.ownership.owner_of(pin)

    def claim_report(self) -> Dict[str, Dict[str, object]]:
        return self.ownership.report()


def bind_interface(dut, ownership: PinOwnership | None = None) -> InterfaceBundles:
    """Bind every real FpRFReadArbiter pin through Toffee Bundles.

    Refuses a second binding on the same DUT instance so that one physical pin
    can never be claimed by two drivers or two consumers.
    """
    if ownership is None:
        existing = getattr(dut, "_toffee_port_ownership", None)
        if existing is not None:
            raise PortClaimError(
                "DUT already has a bound interface with "
                f"{len(existing)} claimed pins; refusing duplicate ownership"
            )
        ownership = PinOwnership()

    inputs, outputs = discover_channels(dut)
    _validate_shape("input", inputs, _input_fields(), EXPECTED_INPUT_CHANNELS)
    _validate_shape("output", outputs, _output_fields(), EXPECTED_OUTPUT_CHANNELS)

    stimulus_schema = _schema_for_input(inputs)
    observe_schema = _schema_for_observe(inputs, outputs)
    clock_reset_schema = {
        CLOCK_PIN: Field(CLOCK_PIN, 1),
        RESET_PIN: Field(RESET_PIN, 1),
    }

    # Bundle.bind raises on a missing field or a width mismatch, before any
    # ownership claim is recorded.
    stimulus = Bundle.bind(dut, stimulus_schema, path="fprf.stimulus")
    observe = Bundle.bind(dut, observe_schema, path="fprf.observe")
    clock_reset = Bundle.bind(dut, clock_reset_schema, path="fprf.clock_reset")

    _claim_schema(
        dut,
        stimulus_schema,
        owner=OWNER_STIMULUS,
        direction=DIRECTION_IN,
        registry=ownership,
    )
    _claim_schema(
        dut,
        observe_schema,
        owner=OWNER_OBSERVE,
        direction=DIRECTION_OUT,
        registry=ownership,
    )
    _claim_schema(
        dut,
        clock_reset_schema,
        owner=OWNER_CLOCK_RESET,
        direction=DIRECTION_IN,
        registry=ownership,
    )

    expected_pins = set(_leaf_pin_names(inputs, outputs))
    expected_pins.add(CLOCK_PIN)
    expected_pins.add(RESET_PIN)
    claimed = set(ownership.names())
    if expected_pins != claimed:
        raise PortBindingError(
            f"ownership coverage mismatch missing={sorted(expected_pins - claimed)} "
            f"unexpected={sorted(claimed - expected_pins)}"
        )

    object.__setattr__(dut, "_toffee_port_ownership", ownership)
    return InterfaceBundles(
        stimulus=stimulus,
        observe=observe,
        clock_reset=clock_reset,
        ownership=ownership,
        input_channels=tuple(sorted(inputs)),
        output_channels=tuple(sorted(outputs)),
    )


def _leaf_pin_names(
    inputs: Mapping[str, Mapping[str, str]],
    outputs: Mapping[str, Mapping[str, str]],
) -> Tuple[str, ...]:
    names: List[str] = []
    for fields in inputs.values():
        names.extend(fields.values())
    for fields in outputs.values():
        names.extend(fields.values())
    return tuple(names)
