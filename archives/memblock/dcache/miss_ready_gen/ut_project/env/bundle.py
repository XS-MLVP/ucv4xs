"""Port schema, Toffee Bundle binding and unique ownership for MissReadyGen.

This module is the single source of truth for the mapping between the logical
MissReadyGen request channels and the real exported DUT pins.  The DUT is a
pure combinational 4-channel pass-through block:

* channel 0 carries 19 payload fields (including the wide store/amo fields);
* channels 1..3 carry 12 payload fields (including `isSpecMiss`);
* every channel has `io_in_i_valid`, `io_queryMQ_i_ready`, outputs
  `io_queryMQ_i_req_valid` / `io_queryMQ_i_req_bits_*` and `io_in_i_ready`.

Mapping rules enforced here (see ut_project/docs/spec/design/MissReadyGen.md):

* every exported pin is listed explicitly; a missing pin, an unmapped extra pin,
  a width mismatch or a direction mismatch raises instead of defaulting to zero;
* payload maps must contain exactly the channel's exported field set, never
  back-filled with zeros for absent fields (channel asymmetry is preserved);
* each pin has a single owner: duplicate driver/observer claims raise
  `ClaimConflictError` rather than silently overwriting another component.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field

CHANNEL_COUNT = 4

#: Exported payload fields of channel 0 (19 fields, no isSpecMiss).
CHANNEL0_FIELDS: tuple[str, ...] = (
    "source",
    "pf_source",
    "cmd",
    "addr",
    "vaddr",
    "vaddrAlias",
    "vaddrSet",
    "full_overwrite",
    "word_idx",
    "amo_data",
    "amo_mask",
    "amo_cmp",
    "req_coh_state",
    "id",
    "isBtoT",
    "occupy_way",
    "cancel",
    "store_data",
    "store_mask",
)

#: Exported payload fields of channels 1..3 (12 fields, includes isSpecMiss).
CHANNEL1_3_FIELDS: tuple[str, ...] = (
    "source",
    "cmd",
    "addr",
    "vaddr",
    "vaddrAlias",
    "vaddrSet",
    "req_coh_state",
    "id",
    "isBtoT",
    "occupy_way",
    "cancel",
    "isSpecMiss",
)

CHANNEL_FIELDS: dict[int, tuple[str, ...]] = {
    0: CHANNEL0_FIELDS,
    1: CHANNEL1_3_FIELDS,
    2: CHANNEL1_3_FIELDS,
    3: CHANNEL1_3_FIELDS,
}

#: Bit widths of every exported payload field (from the exported RTL ports).
FIELD_WIDTHS: dict[str, int] = {
    "source": 4,
    "pf_source": 3,
    "cmd": 5,
    "addr": 48,
    "vaddr": 50,
    "vaddrAlias": 2,
    "vaddrSet": 8,
    "full_overwrite": 1,
    "word_idx": 3,
    "amo_data": 128,
    "amo_mask": 16,
    "amo_cmp": 128,
    "req_coh_state": 2,
    "id": 6,
    "isBtoT": 1,
    "occupy_way": 4,
    "cancel": 1,
    "store_data": 512,
    "store_mask": 64,
    "isSpecMiss": 1,
}

DIR_INPUT = "in"
DIR_OUTPUT = "out"
ROLE_DRIVE = "drive"
ROLE_OBSERVE = "observe"

# Pin-group tags used to derive ownership boundaries.
GROUP_IN_VALID = "in_valid"
GROUP_IN_BITS = "in_bits"
GROUP_IN_READY = "in_ready"
GROUP_QUERY_READY = "query_ready"
GROUP_REQ_VALID = "req_valid"
GROUP_REQ_BITS = "req_bits"


class PortBindingError(ValueError):
    """Base error for failures to match the real exported DUT ports."""


class PortWidthError(PortBindingError):
    """An exported pin width does not match the design/spec schema."""


class PortDirectionError(PortBindingError):
    """An exported pin direction does not match the schema or claim role."""


class PayloadShapeError(PortBindingError):
    """A payload mapping is missing a field or contains an unknown field."""


class ClaimConflictError(RuntimeError):
    """A pin already has a different owner or an incompatible role."""


@dataclass(frozen=True)
class PortSpec:
    """Description of one exported MissReadyGen pin."""

    name: str
    direction: str
    width: int
    channel: int
    group: str
    field: str | None = None

    @property
    def role(self) -> str:
        return ROLE_DRIVE if self.direction == DIR_INPUT else ROLE_OBSERVE


def channel_fields(channel: int) -> tuple[str, ...]:
    """Return the exported payload field set for one channel."""

    if channel not in CHANNEL_FIELDS:
        raise ValueError(
            f"channel must be in 0..{CHANNEL_COUNT - 1}, got {channel!r}"
        )
    return CHANNEL_FIELDS[channel]


def _build_port_specs() -> tuple[PortSpec, ...]:
    specs: list[PortSpec] = []
    for channel in range(CHANNEL_COUNT):
        fields = CHANNEL_FIELDS[channel]
        specs.append(
            PortSpec(
                name=f"io_in_{channel}_valid",
                direction=DIR_INPUT,
                width=1,
                channel=channel,
                group=GROUP_IN_VALID,
            )
        )
        for field in fields:
            specs.append(
                PortSpec(
                    name=f"io_in_{channel}_bits_{field}",
                    direction=DIR_INPUT,
                    width=FIELD_WIDTHS[field],
                    channel=channel,
                    group=GROUP_IN_BITS,
                    field=field,
                )
            )
        specs.append(
            PortSpec(
                name=f"io_queryMQ_{channel}_ready",
                direction=DIR_INPUT,
                width=1,
                channel=channel,
                group=GROUP_QUERY_READY,
            )
        )
        specs.append(
            PortSpec(
                name=f"io_queryMQ_{channel}_req_valid",
                direction=DIR_OUTPUT,
                width=1,
                channel=channel,
                group=GROUP_REQ_VALID,
            )
        )
        for field in fields:
            specs.append(
                PortSpec(
                    name=f"io_queryMQ_{channel}_req_bits_{field}",
                    direction=DIR_OUTPUT,
                    width=FIELD_WIDTHS[field],
                    channel=channel,
                    group=GROUP_REQ_BITS,
                    field=field,
                )
            )
        specs.append(
            PortSpec(
                name=f"io_in_{channel}_ready",
                direction=DIR_OUTPUT,
                width=1,
                channel=channel,
                group=GROUP_IN_READY,
            )
        )
    return tuple(specs)


PORT_SPECS: tuple[PortSpec, ...] = _build_port_specs()
PORT_SPECS_BY_NAME: dict[str, PortSpec] = {spec.name: spec for spec in PORT_SPECS}

if len(PORT_SPECS_BY_NAME) != len(PORT_SPECS):  # pragma: no cover - schema guard
    raise AssertionError("duplicate exported port names in MissReadyGen schema")


def spec_pins(predicate) -> tuple[str, ...]:
    """Return ordered pin names matching a predicate over `PortSpec`."""

    return tuple(spec.name for spec in PORT_SPECS if predicate(spec))


def producer_pins(channels: Iterable[int] = range(CHANNEL_COUNT)) -> tuple[str, ...]:
    """Pins driven by the upstream producer role (valid + payload bits)."""

    selected = set(channels)
    return spec_pins(
        lambda spec: spec.channel in selected
        and spec.group in (GROUP_IN_VALID, GROUP_IN_BITS)
    )


def query_ready_pins(
    channels: Iterable[int] = range(CHANNEL_COUNT),
) -> tuple[str, ...]:
    """Pins driven by the MissQueue backpressure role (query ready)."""

    selected = set(channels)
    return spec_pins(
        lambda spec: spec.channel in selected and spec.group == GROUP_QUERY_READY
    )


def observed_pins(channels: Iterable[int] = range(CHANNEL_COUNT)) -> tuple[str, ...]:
    """Pins observed from the DUT (query request and in ready outputs)."""

    selected = set(channels)
    return spec_pins(
        lambda spec: spec.channel in selected
        and spec.group
        in (GROUP_REQ_VALID, GROUP_REQ_BITS, GROUP_IN_READY)
    )


def expected_pin_names() -> tuple[str, ...]:
    """All exported pin names described by this schema."""

    return tuple(spec.name for spec in PORT_SPECS)


def _signal_like(value: Any) -> bool:
    return all(
        callable(getattr(value, attribute, None))
        for attribute in ("W", "IsInIO", "IsOutIO")
    )


def actual_dut_pins(dut: Any) -> dict[str, Any]:
    """Collect every real signal leaf exposed by the generated DUT wrapper."""

    pins: dict[str, Any] = {}
    for name in dir(dut):
        try:
            value = getattr(dut, name)
        except Exception:  # pragma: no cover - defensive for lazy attributes
            continue
        if _signal_like(value):
            pins[name] = value
    return pins


def actual_width(signal: Any) -> int:
    """Return the bit width reported by the native wrapper.

    The generated picker wrapper reports `W() == 0` for scalar 1-bit ports;
    Toffee's own width helper maps that representation to one bit.
    """

    width = int(signal.W())
    return 1 if width == 0 else width


def validate_dut_ports(
    dut: Any, specs: tuple[PortSpec, ...] = PORT_SPECS
) -> dict[str, Any]:
    """Validate field set, width and direction of every real exported pin.

    Returns the discovered pin map so callers can inspect the validated
    signals without re-discovering them.  Any mismatch raises a
    `PortBindingError` subclass; no pin is silently ignored or zero-filled.
    """

    expected = {spec.name: spec for spec in specs}
    actual = actual_dut_pins(dut)
    missing = sorted(set(expected) - set(actual))
    if missing:
        raise PortBindingError(
            "Missing exported DUT ports (do not default missing fields to zero): "
            + ", ".join(missing)
        )
    extra = sorted(set(actual) - set(expected))
    if extra:
        raise PortBindingError(
            "Unmapped exported DUT ports (schema must match the real export): "
            + ", ".join(extra)
        )
    for name, spec in expected.items():
        signal = actual[name]
        is_in = bool(signal.IsInIO())
        is_out = bool(signal.IsOutIO())
        if spec.direction == DIR_INPUT:
            if not is_in or is_out:
                raise PortDirectionError(
                    f"Port {name} must be an input (IsInIO={is_in}, IsOutIO={is_out})"
                )
        else:
            if not is_out or is_in:
                raise PortDirectionError(
                    f"Port {name} must be an output (IsInIO={is_in}, IsOutIO={is_out})"
                )
        actual_bits = actual_width(signal)
        if actual_bits != spec.width:
            raise PortWidthError(
                f"Port {name} width mismatch: schema={spec.width}, actual={actual_bits}"
            )
    return actual


def validate_payload(channel: int, payload: Mapping[str, Any]) -> dict[str, int]:
    """Validate a channel payload map against the real exported field set.

    Missing fields, unknown fields (for example channel-0 store fields on
    channel 1 or `isSpecMiss` on channel 0) and out-of-range values raise
    `PayloadShapeError`; nothing is filled with a default zero.
    """

    fields = channel_fields(channel)
    if not isinstance(payload, Mapping):
        raise PayloadShapeError(
            f"channel {channel} payload must be a field mapping, got {type(payload).__name__}"
        )
    missing = [name for name in fields if name not in payload]
    unknown = [name for name in payload if name not in fields]
    if missing or unknown:
        raise PayloadShapeError(
            f"channel {channel} payload shape mismatch: missing={missing}, unknown={unknown}"
        )
    normalized: dict[str, int] = {}
    for name in fields:
        value = payload[name]
        if isinstance(value, bool):
            value = int(value)
        if not isinstance(value, int):
            raise PayloadShapeError(
                f"channel {channel} field {name} must be an integer, got {type(value).__name__}"
            )
        width = FIELD_WIDTHS[name]
        if value < 0 or value >= (1 << width):
            raise PayloadShapeError(
                f"channel {channel} field {name} value {value} does not fit in {width} bits"
            )
        normalized[name] = value
    return normalized


def _bits_schema(channel: int, *, output: bool) -> dict[str, Field]:
    prefix = f"io_queryMQ_{channel}_req_bits_" if output else f"io_in_{channel}_bits_"
    return {
        field: Field(f"{prefix}{field}", FIELD_WIDTHS[field])
        for field in CHANNEL_FIELDS[channel]
    }


def _channel_bundles(dut: Any, channel: int) -> "ChannelPorts":
    input_bundle = Bundle.bind(
        dut,
        {
            "valid": Field(f"io_in_{channel}_valid", 1),
            "bits": _bits_schema(channel, output=False),
        },
        path=f"io_in_{channel}",
    )
    query_ready_bundle = Bundle.bind(
        dut,
        {"ready": Field(f"io_queryMQ_{channel}_ready", 1)},
        path=f"io_queryMQ_{channel}.ready",
    )
    request_bundle = Bundle.bind(
        dut,
        {
            "valid": Field(f"io_queryMQ_{channel}_req_valid", 1),
            "bits": _bits_schema(channel, output=True),
        },
        path=f"io_queryMQ_{channel}.req",
    )
    in_ready_bundle = Bundle.bind(
        dut,
        {"ready": Field(f"io_in_{channel}_ready", 1)},
        path=f"io_in_{channel}.ready",
    )
    return ChannelPorts(
        channel=channel,
        input=input_bundle,
        query_ready=query_ready_bundle,
        request=request_bundle,
        in_ready=in_ready_bundle,
    )


@dataclass(frozen=True)
class ChannelPorts:
    """Toffee Bundles for one real MissReadyGen channel."""

    channel: int
    input: Bundle
    query_ready: Bundle
    request: Bundle
    in_ready: Bundle


class PinClaims:
    """Single-owner claim registry for real DUT pins.

    Drivers claim input pins with role `drive`; monitors/checkers claim output
    pins with role `observe`.  A second owner for the same pin raises
    `ClaimConflictError`; direction/role mismatches raise
    `PortDirectionError`; unknown pin names raise `PortBindingError`.
    """

    def __init__(self) -> None:
        self._owners: dict[str, tuple[Any, str]] = {}

    def claim(self, owner: Any, pins: Iterable[str], *, role: str) -> None:
        if owner is None:
            raise ValueError("owner must not be None")
        if role not in (ROLE_DRIVE, ROLE_OBSERVE):
            raise ValueError(f"claim role must be {ROLE_DRIVE!r} or {ROLE_OBSERVE!r}")
        names = tuple(dict.fromkeys(pins))
        if not names:
            raise ValueError("claim requires at least one pin")
        conflicts: list[str] = []
        for name in names:
            spec = PORT_SPECS_BY_NAME.get(name)
            if spec is None:
                raise PortBindingError(f"unknown DUT pin in ownership claim: {name}")
            if role != spec.role:
                raise PortDirectionError(
                    f"cannot {role} pin {name}: exported direction is {spec.direction}"
                )
            existing = self._owners.get(name)
            if existing is not None and existing[0] is not owner:
                conflicts.append(
                    f"{name} (owner={existing[0]!r}, role={existing[1]})"
                )
        if conflicts:
            raise ClaimConflictError(
                f"claim conflict for {getattr(owner, 'name', owner)!r}: "
                + ", ".join(conflicts)
            )
        for name in names:
            existing = self._owners.get(name)
            if existing is not None and existing[0] is owner and existing[1] != role:
                raise ClaimConflictError(
                    f"owner {getattr(owner, 'name', owner)!r} reclaims {name} with role {role}"
                )
            self._owners[name] = (owner, role)

    def release(self, owner: Any) -> None:
        for name in [n for n, (current, _) in self._owners.items() if current is owner]:
            del self._owners[name]

    def owner_of(self, pin: str) -> Any:
        record = self._owners.get(pin)
        return None if record is None else record[0]

    def role_of(self, pin: str) -> str | None:
        record = self._owners.get(pin)
        return None if record is None else record[1]

    def claims(self) -> dict[str, tuple[Any, str]]:
        return dict(self._owners)

    def unclaimed_pins(self) -> tuple[str, ...]:
        return tuple(name for name in PORT_SPECS_BY_NAME if name not in self._owners)

    def verify_complete_ownership(self) -> None:
        missing = self.unclaimed_pins()
        if missing:
            raise ClaimConflictError(
                "unclaimed DUT pins (every exported pin needs one owner): "
                + ", ".join(missing)
            )


class DutBinding:
    """Validated Toffee Bundle view over the real MissReadyGen DUT pins."""

    def __init__(self, dut: Any, claims: PinClaims | None = None) -> None:
        self.dut = dut
        self.specs = PORT_SPECS
        self.claims = claims if claims is not None else PinClaims()
        self.pins = validate_dut_ports(dut)
        self.channels: tuple[ChannelPorts, ...] = tuple(
            _channel_bundles(dut, channel) for channel in range(CHANNEL_COUNT)
        )

    def channel(self, index: int) -> ChannelPorts:
        if not 0 <= index < CHANNEL_COUNT:
            raise ValueError(
                f"channel must be in 0..{CHANNEL_COUNT - 1}, got {index!r}"
            )
        return self.channels[index]

    def claim_producer(self, owner: Any, channels: Iterable[int] = range(CHANNEL_COUNT)) -> None:
        """Claim upstream producer pins (valid and payload bits) for one owner."""

        self.claims.claim(owner, producer_pins(channels), role=ROLE_DRIVE)

    def claim_query_ready(
        self, owner: Any, channels: Iterable[int] = range(CHANNEL_COUNT)
    ) -> None:
        """Claim MissQueue backpressure pins (query ready) for one owner."""

        self.claims.claim(owner, query_ready_pins(channels), role=ROLE_DRIVE)

    def claim_observer(
        self, owner: Any, channels: Iterable[int] = range(CHANNEL_COUNT)
    ) -> None:
        """Claim all output pins for one observing owner."""

        self.claims.claim(owner, observed_pins(channels), role=ROLE_OBSERVE)


def bind_dut(dut: Any, claims: PinClaims | None = None) -> DutBinding:
    """Validate the real exported DUT ports and build the Bundle mapping."""

    return DutBinding(dut, claims=claims)
