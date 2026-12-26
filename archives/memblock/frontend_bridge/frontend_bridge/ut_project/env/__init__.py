"""FrontendBridge transaction environment package.

Stage 8.2 scope: explicit port mapping, direction/width validation and unique
ownership for the real exported FrontendBridge ports.

The mapping below is derived from the real generated DUT wrapper
(ut_project/dut/FrontendBridge/__init__.py, class DUTFrontendBridge) and the
design specification ut_project/docs/spec/design/FrontendBridge.md.  Only the
actually exported top-level pins are declared.  Unexported internal fields
(ICache A mask/data, ICacheCtrl A param/corrupt, InstrUncache A
opcode/size/source/mask/data, ICache D param/size/sink, InstrUncache D
opcode/param/size/sink) and the missing in_d_ready pins of ICache/InstrUncache
remain observation gaps and are NOT invented here.  Missing ports, wrong
directions, width mismatches and duplicate/conflicting claims raise explicit
errors; nothing is silently defaulted to zero.
"""

from dataclasses import dataclass
from typing import Dict, Iterable, Mapping, Tuple

from toffee import Bundle, Field


# ---------------------------------------------------------------------------
# Explicit exported-port layout (DUT view: "in" = DUT input, "out" = DUT output)
# ---------------------------------------------------------------------------
# Each path has up to four ready/valid channels:
#   in_a  : upstream -> DUT A request (valid/bits driven by peer, ready by DUT)
#   out_a : DUT -> downstream A request (valid/bits by DUT, ready driven by peer)
#   out_d : downstream -> DUT D response (valid/bits driven by peer, ready by DUT)
#   in_d  : DUT -> upstream D response (valid/bits by DUT, ready driven by peer;
#           ICache and InstrUncache have NO ready pin in the exported interface)
PATH_LAYOUT: Dict[str, Dict[str, Dict[str, object]]] = {
    "icache": {
        "in_a": {
            "valid": ("auto_icache_in_a_valid", "in", 1),
            "ready": ("auto_icache_in_a_ready", "out", 1),
            "bits": {
                "source": ("auto_icache_in_a_bits_source", "in", 4),
                "address": ("auto_icache_in_a_bits_address", "in", 48),
                "user_alias": ("auto_icache_in_a_bits_user_alias", "in", 2),
            },
        },
        "out_a": {
            "valid": ("auto_icache_out_a_valid", "out", 1),
            "ready": ("auto_icache_out_a_ready", "in", 1),
            "bits": {
                "opcode": ("auto_icache_out_a_bits_opcode", "out", 4),
                "param": ("auto_icache_out_a_bits_param", "out", 3),
                "size": ("auto_icache_out_a_bits_size", "out", 3),
                "source": ("auto_icache_out_a_bits_source", "out", 4),
                "address": ("auto_icache_out_a_bits_address", "out", 48),
                "user_alias": ("auto_icache_out_a_bits_user_alias", "out", 2),
                "user_reqSource": ("auto_icache_out_a_bits_user_reqSource", "out", 5),
                "corrupt": ("auto_icache_out_a_bits_corrupt", "out", 1),
            },
        },
        "out_d": {
            "valid": ("auto_icache_out_d_valid", "in", 1),
            "ready": ("auto_icache_out_d_ready", "out", 1),
            "bits": {
                "opcode": ("auto_icache_out_d_bits_opcode", "in", 4),
                "param": ("auto_icache_out_d_bits_param", "in", 2),
                "size": ("auto_icache_out_d_bits_size", "in", 3),
                "source": ("auto_icache_out_d_bits_source", "in", 4),
                "sink": ("auto_icache_out_d_bits_sink", "in", 10),
                "denied": ("auto_icache_out_d_bits_denied", "in", 1),
                "data": ("auto_icache_out_d_bits_data", "in", 256),
                "corrupt": ("auto_icache_out_d_bits_corrupt", "in", 1),
            },
        },
        "in_d": {
            "valid": ("auto_icache_in_d_valid", "out", 1),
            "bits": {
                "opcode": ("auto_icache_in_d_bits_opcode", "out", 4),
                "source": ("auto_icache_in_d_bits_source", "out", 4),
                "denied": ("auto_icache_in_d_bits_denied", "out", 1),
                "data": ("auto_icache_in_d_bits_data", "out", 256),
                "corrupt": ("auto_icache_in_d_bits_corrupt", "out", 1),
            },
        },
    },
    "icachectrl": {
        "in_a": {
            "valid": ("auto_icachectrl_in_a_valid", "in", 1),
            "ready": ("auto_icachectrl_in_a_ready", "out", 1),
            "bits": {
                "opcode": ("auto_icachectrl_in_a_bits_opcode", "in", 4),
                "param": ("auto_icachectrl_in_a_bits_param", "in", 3),
                "size": ("auto_icachectrl_in_a_bits_size", "in", 2),
                "source": ("auto_icachectrl_in_a_bits_source", "in", 5),
                "address": ("auto_icachectrl_in_a_bits_address", "in", 30),
                "mask": ("auto_icachectrl_in_a_bits_mask", "in", 8),
                "data": ("auto_icachectrl_in_a_bits_data", "in", 64),
                "corrupt": ("auto_icachectrl_in_a_bits_corrupt", "in", 1),
            },
        },
        "out_a": {
            "valid": ("auto_icachectrl_out_a_valid", "out", 1),
            "ready": ("auto_icachectrl_out_a_ready", "in", 1),
            "bits": {
                "opcode": ("auto_icachectrl_out_a_bits_opcode", "out", 4),
                "size": ("auto_icachectrl_out_a_bits_size", "out", 2),
                "source": ("auto_icachectrl_out_a_bits_source", "out", 5),
                "address": ("auto_icachectrl_out_a_bits_address", "out", 30),
                "mask": ("auto_icachectrl_out_a_bits_mask", "out", 8),
                "data": ("auto_icachectrl_out_a_bits_data", "out", 64),
            },
        },
        "out_d": {
            "valid": ("auto_icachectrl_out_d_valid", "in", 1),
            "ready": ("auto_icachectrl_out_d_ready", "out", 1),
            "bits": {
                "opcode": ("auto_icachectrl_out_d_bits_opcode", "in", 4),
                "size": ("auto_icachectrl_out_d_bits_size", "in", 2),
                "source": ("auto_icachectrl_out_d_bits_source", "in", 5),
                "data": ("auto_icachectrl_out_d_bits_data", "in", 64),
            },
        },
        "in_d": {
            "valid": ("auto_icachectrl_in_d_valid", "out", 1),
            "ready": ("auto_icachectrl_in_d_ready", "in", 1),
            "bits": {
                "opcode": ("auto_icachectrl_in_d_bits_opcode", "out", 4),
                "param": ("auto_icachectrl_in_d_bits_param", "out", 2),
                "size": ("auto_icachectrl_in_d_bits_size", "out", 2),
                "source": ("auto_icachectrl_in_d_bits_source", "out", 5),
                "sink": ("auto_icachectrl_in_d_bits_sink", "out", 1),
                "denied": ("auto_icachectrl_in_d_bits_denied", "out", 1),
                "data": ("auto_icachectrl_in_d_bits_data", "out", 64),
                "corrupt": ("auto_icachectrl_in_d_bits_corrupt", "out", 1),
            },
        },
    },
    "instr_uncache": {
        "in_a": {
            "valid": ("auto_instr_uncache_in_a_valid", "in", 1),
            "ready": ("auto_instr_uncache_in_a_ready", "out", 1),
            "bits": {
                "address": ("auto_instr_uncache_in_a_bits_address", "in", 48),
                "user_memPageType_NC": (
                    "auto_instr_uncache_in_a_bits_user_memPageType_NC", "in", 1
                ),
                "user_memBackType_MM": (
                    "auto_instr_uncache_in_a_bits_user_memBackType_MM", "in", 1
                ),
            },
        },
        "out_a": {
            "valid": ("auto_instr_uncache_out_a_valid", "out", 1),
            "ready": ("auto_instr_uncache_out_a_ready", "in", 1),
            "bits": {
                "param": ("auto_instr_uncache_out_a_bits_param", "out", 3),
                "address": ("auto_instr_uncache_out_a_bits_address", "out", 48),
                "user_memPageType_NC": (
                    "auto_instr_uncache_out_a_bits_user_memPageType_NC", "out", 1
                ),
                "user_memBackType_MM": (
                    "auto_instr_uncache_out_a_bits_user_memBackType_MM", "out", 1
                ),
                "corrupt": ("auto_instr_uncache_out_a_bits_corrupt", "out", 1),
            },
        },
        "out_d": {
            "valid": ("auto_instr_uncache_out_d_valid", "in", 1),
            "ready": ("auto_instr_uncache_out_d_ready", "out", 1),
            "bits": {
                "opcode": ("auto_instr_uncache_out_d_bits_opcode", "in", 4),
                "param": ("auto_instr_uncache_out_d_bits_param", "in", 2),
                "size": ("auto_instr_uncache_out_d_bits_size", "in", 2),
                "source": ("auto_instr_uncache_out_d_bits_source", "in", 1),
                "sink": ("auto_instr_uncache_out_d_bits_sink", "in", 1),
                "denied": ("auto_instr_uncache_out_d_bits_denied", "in", 1),
                "data": ("auto_instr_uncache_out_d_bits_data", "in", 64),
                "corrupt": ("auto_instr_uncache_out_d_bits_corrupt", "in", 1),
            },
        },
        "in_d": {
            "valid": ("auto_instr_uncache_in_d_valid", "out", 1),
            "bits": {
                "source": ("auto_instr_uncache_in_d_bits_source", "out", 1),
                "denied": ("auto_instr_uncache_in_d_bits_denied", "out", 1),
                "data": ("auto_instr_uncache_in_d_bits_data", "out", 64),
                "corrupt": ("auto_instr_uncache_in_d_bits_corrupt", "out", 1),
            },
        },
    },
}

GLOBAL_LAYOUT: Dict[str, Tuple[str, str, int]] = {
    "clock": ("clock", "in", 1),
    "reset": ("reset", "in", 1),
}

# Logical peer role for each channel (used to construct ReadyValid views in the
# environment stage without guessing directions from names).
CHANNEL_ROLES: Dict[str, str] = {
    "in_a": "producer",
    "out_a": "consumer",
    "out_d": "producer",
    "in_d": "consumer",
}


class BundleContractError(ValueError):
    """Base error for exported-port contract violations."""


class MissingPortError(BundleContractError):
    """A declared bundle field has no matching exported DUT pin."""


class PortDirectionError(BundleContractError):
    """Exported pin direction does not match the declared bundle contract."""


class PortWidthError(BundleContractError):
    """Exported pin width does not match the declared bundle contract."""


class DuplicateClaimError(BundleContractError):
    """The same pin is claimed more than once (duplicate drive/observe)."""


class ClaimConflictError(BundleContractError):
    """Two different owners claim the same pin, or an undeclared owner claims it."""


@dataclass(frozen=True)
class PortSpec:
    """Declared contract of one real exported top-level DUT pin."""

    name: str
    direction: str  # "in" = DUT input, "out" = DUT output
    width: int
    channel: str
    owner: str


def _owner_for(path: str, channel: str) -> str:
    if channel == "in_a":
        return f"upstream.a.{path}"
    if channel == "out_a":
        return f"downstream.a.{path}"
    if channel == "out_d":
        return f"downstream.d.{path}"
    if channel == "in_d":
        return f"upstream.d.{path}"
    raise ValueError(f"unknown channel: {path}.{channel}")


def _build_port_specs() -> Tuple[PortSpec, ...]:
    specs = []
    seen_names = set()
    seen_pins = {}
    for path, channels in PATH_LAYOUT.items():
        for channel, layout in channels.items():
            channel_name = f"{path}.{channel}"
            owner = _owner_for(path, channel)
            for key, item in layout.items():
                if key == "bits":
                    items = item.items()
                else:
                    items = ((key, item),)
                for field_name, (port_name, direction, width) in items:
                    if port_name in seen_names:
                        raise BundleContractError(
                            f"duplicate declared port {port_name!r} in bundle layout"
                        )
                    seen_names.add(port_name)
                    spec = PortSpec(
                        name=port_name,
                        direction=direction,
                        width=width,
                        channel=channel_name,
                        owner=owner,
                    )
                    specs.append(spec)
                    seen_pins[port_name] = owner
    for key, (port_name, direction, width) in GLOBAL_LAYOUT.items():
        if port_name in seen_names:
            raise BundleContractError(f"duplicate declared port {port_name!r}")
        seen_names.add(port_name)
        specs.append(
            PortSpec(
                name=port_name,
                direction=direction,
                width=width,
                channel="clock_reset",
                owner="env.clock_reset",
            )
        )
    return tuple(specs)


PORT_SPECS: Tuple[PortSpec, ...] = _build_port_specs()
EXPECTED_PORTS: Mapping[str, PortSpec] = {spec.name: spec for spec in PORT_SPECS}
OWNER_BY_PORT: Mapping[str, str] = {spec.name: spec.owner for spec in PORT_SPECS}


class PinOwnership:
    """Unique claim registry for exported DUT pins.

    Each DUT input pin has exactly one driver owner and each DUT output pin has
    exactly one observer owner (the declared channel peer).  A second claim by
    the same owner raises DuplicateClaimError; a claim by another owner raises
    ClaimConflictError.  Unknown pins, wrong-direction claims and undeclared
    owners are rejected instead of being silently ignored or zero-filled.
    """

    def __init__(self) -> None:
        self._driver_claims: Dict[str, str] = {}
        self._observer_claims: Dict[str, str] = {}

    def claim_driver(self, owner: str, pins: Iterable[str]) -> None:
        self._claim(owner, pins, kind="driver", required_direction="in")

    def claim_observer(self, owner: str, pins: Iterable[str]) -> None:
        self._claim(owner, pins, kind="observer", required_direction="out")

    def _claim(self, owner: str, pins: Iterable[str], *, kind: str, required_direction: str) -> None:
        if not isinstance(owner, str) or not owner:
            raise ClaimConflictError("owner must be a nonempty string")
        for pin in pins:
            spec = EXPECTED_PORTS.get(pin)
            if spec is None:
                raise MissingPortError(f"pin {pin!r} is not a declared exported port")
            if spec.owner != owner:
                raise ClaimConflictError(
                    f"pin {pin!r} is owned by {spec.owner!r}, not {owner!r}"
                )
            if spec.direction != required_direction:
                raise PortDirectionError(
                    f"pin {pin!r} direction is {spec.direction!r}; "
                    f"{kind} claim requires {required_direction!r}"
                )
            for table_name, table in (
                ("driver", self._driver_claims),
                ("observer", self._observer_claims),
            ):
                if pin in table:
                    existing = table[pin]
                    if existing == owner:
                        raise DuplicateClaimError(
                            f"duplicate {kind} claim for pin {pin!r} by {owner!r}"
                        )
                    raise ClaimConflictError(
                        f"pin {pin!r} already claimed as {table_name} by {existing!r}; "
                        f"{owner!r} cannot claim it"
                    )
            if kind == "driver":
                self._driver_claims[pin] = owner
            else:
                self._observer_claims[pin] = owner

    def owner_of(self, pin: str) -> str:
        if pin in self._driver_claims:
            return self._driver_claims[pin]
        if pin in self._observer_claims:
            return self._observer_claims[pin]
        raise MissingPortError(f"pin {pin!r} is not claimed")

    def claimed_driver_pins(self) -> Mapping[str, str]:
        return dict(self._driver_claims)

    def claimed_observer_pins(self) -> Mapping[str, str]:
        return dict(self._observer_claims)

    def release(self, owner: str) -> None:
        for table in (self._driver_claims, self._observer_claims):
            for pin in [p for p, o in table.items() if o == owner]:
                del table[pin]

    def assert_all_owned(self) -> None:
        """Ensure every declared exported pin has its single declared owner."""
        missing = sorted(set(EXPECTED_PORTS) - set(OWNER_BY_PORT))
        if missing:
            raise MissingPortError(f"declared ports without owner: {missing}")
        conflicts = {}
        for pin, owner in OWNER_BY_PORT.items():
            conflicts.setdefault(pin, []).append(owner)
        bad = {pin: owners for pin, owners in conflicts.items() if len(owners) != 1}
        if bad:
            raise ClaimConflictError(f"ambiguous pin ownership: {bad}")


def _actual_exported_ports(dut) -> Mapping[str, object]:
    getter = getattr(dut, "GetXPort", None)
    if not callable(getter):
        raise BundleContractError("DUT does not expose GetXPort(); cannot validate ports")
    xport = getter()
    get_keys = getattr(xport, "GetKeys", None)
    if not callable(get_keys):
        raise BundleContractError("DUT XPort does not expose GetKeys()")
    names = list(get_keys())
    return {name: xport[name] for name in names}


def _pin_width(signal) -> int:
    width = int(signal.W())
    return 1 if width == 0 else width


def validate_dut_ports(dut) -> Mapping[str, object]:
    """Validate actual exported DUT ports against the declared bundle contract.

    Raises MissingPortError / BundleContractError for missing or unexpected
    ports, PortDirectionError for direction mismatch and PortWidthError for
    width mismatch.  No field is defaulted or zero-filled.
    """
    actual = _actual_exported_ports(dut)
    actual_names = set(actual)
    declared_names = set(EXPECTED_PORTS)
    missing = sorted(declared_names - actual_names)
    if missing:
        raise MissingPortError(f"declared bundle ports missing on DUT: {missing}")
    extra = sorted(actual_names - declared_names)
    if extra:
        raise BundleContractError(
            f"unexpected exported DUT ports not declared in bundle: {extra}"
        )
    for name, spec in EXPECTED_PORTS.items():
        signal = actual[name]
        is_in = bool(signal.IsInIO())
        is_out = bool(signal.IsOutIO())
        if spec.direction == "in":
            if not (is_in and not is_out):
                raise PortDirectionError(
                    f"port {name!r} declared as DUT input but actual "
                    f"IsInIO={is_in}, IsOutIO={is_out}"
                )
        elif spec.direction == "out":
            if not (is_out and not is_in):
                raise PortDirectionError(
                    f"port {name!r} declared as DUT output but actual "
                    f"IsInIO={is_in}, IsOutIO={is_out}"
                )
        else:
            raise BundleContractError(f"invalid declared direction {spec.direction!r} for {name!r}")
        actual_width = _pin_width(signal)
        if actual_width != spec.width:
            raise PortWidthError(
                f"port {name!r} declared width {spec.width} != actual {actual_width}"
            )
    return actual


def _build_schema() -> Dict[str, object]:
    schema: Dict[str, object] = {}
    for name in GLOBAL_LAYOUT:
        port_name, _direction, width = GLOBAL_LAYOUT[name]
        schema[name] = Field(port_name, width)
    for path, channels in PATH_LAYOUT.items():
        path_schema: Dict[str, object] = {}
        for channel, layout in channels.items():
            channel_schema: Dict[str, object] = {}
            for key, item in layout.items():
                if key == "bits":
                    channel_schema["bits"] = {
                        field_name: Field(port_name, width)
                        for field_name, (port_name, _direction, width) in item.items()
                    }
                else:
                    port_name, _direction, width = item
                    channel_schema[key] = Field(port_name, width)
            path_schema[channel] = channel_schema
        schema[path] = path_schema
    return schema


class FrontendBridgeBundle(Bundle):
    """Toffee Bundle over the real exported FrontendBridge ports.

    Binding validates the actual DUT port set, each pin direction and width,
    and installs a PinOwnership registry that enforces unique driver/observer
    ownership.  Missing ports, direction/width mismatches and duplicate or
    conflicting claims raise BundleContractError subclasses.
    """

    @classmethod
    def from_dut(cls, dut, *, path: str = "frontendbridge") -> "FrontendBridgeBundle":
        validate_dut_ports(dut)
        bundle = cls.bind(dut, _build_schema(), path=path)
        bundle.dut = dut
        bundle.ownership = PinOwnership()
        bundle.specs = EXPECTED_PORTS
        return bundle

    def claim_driver(self, owner: str, pins: Iterable[str]) -> None:
        self.ownership.claim_driver(owner, pins)

    def claim_observer(self, owner: str, pins: Iterable[str]) -> None:
        self.ownership.claim_observer(owner, pins)

    def channel(self, path: str, channel: str) -> Bundle:
        """Return the nested Bundle view for one exported channel."""
        return getattr(getattr(self, path), channel)


__all__ = [
    "PATH_LAYOUT",
    "GLOBAL_LAYOUT",
    "CHANNEL_ROLES",
    "PORT_SPECS",
    "EXPECTED_PORTS",
    "OWNER_BY_PORT",
    "PortSpec",
    "PinOwnership",
    "FrontendBridgeBundle",
    "BundleContractError",
    "MissingPortError",
    "PortDirectionError",
    "PortWidthError",
    "DuplicateClaimError",
    "ClaimConflictError",
    "validate_dut_ports",
]


# ---------------------------------------------------------------------------
# Drivers, monitor, environment and fixture-facing API (stage 8.6)
# ---------------------------------------------------------------------------
import asyncio
from types import MappingProxyType

from toffee import (
    ClockCycles,
    DriveStable,
    Execution,
    SamplingMonitor,
    SignalDriver,
    XCommClockBackend,
)
from toffee.data import drive_data, iter_data_leaves, write_signal
from toffee.protocols import drive_ready_valid

from checker import CheckerError, FrontendBridgeChecker, ObservedTransaction, PortSnapshot
from transactions import (
    A_REQUEST_TYPES,
    D_RESPONSE_TYPES,
    TransactionFieldError,
    coerce_a_request,
    coerce_d_response,
    minimal_a_request,
    minimal_d_response,
    validate_transaction_layout,
)


def _channel_pins(path: str, channel: str, direction: str):
    channel_name = f"{path}.{channel}"
    return [
        name
        for name, spec in EXPECTED_PORTS.items()
        if spec.channel == channel_name and spec.direction == direction
    ]


def _channel_owner(path: str, channel: str) -> str:
    channel_name = f"{path}.{channel}"
    for spec in PORT_SPECS:
        if spec.channel == channel_name:
            return spec.owner
    raise KeyError(channel_name)


class _BridgeDriver(SignalDriver):
    """Toffee SignalDriver wrapper with unique static+reactor pin ownership."""

    def __init__(self, signals, *, name: str, bundle: FrontendBridgeBundle,
                 owner: str, pin_names):
        super().__init__(signals, name=name)
        self._bundle = bundle
        self._owner = owner
        self._pin_names = tuple(pin_names)
        self._bundle.claim_driver(owner, self._pin_names)

    async def __aenter__(self):
        try:
            self._claim()
        except BaseException:
            self.close()
            raise
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        self.close()


class ReadyValidProducerDriver(_BridgeDriver):
    """Peer producer driver for a ready/valid channel.

    Drives only the peer-owned valid + payload pins (DUT inputs) and holds them
    until the DUT ready is observed at DriveStable and the accepting rising edge
    occurs.  Returns that acceptance XEvent; acceptance does not imply response.
    """

    def __init__(self, *, clock, valid, ready, bits, name: str,
                 bundle: FrontendBridgeBundle, owner: str, pin_names):
        self.clock = clock
        self.valid = valid
        self.ready = ready
        self.bits = bits
        signals = [valid] + [
            signal for _, signal in iter_data_leaves(bits, f"{name}.bits")
        ]
        super().__init__(
            signals, name=name, bundle=bundle, owner=owner, pin_names=pin_names
        )

    def set_idle(self) -> None:
        setter = getattr(self.valid, "ImmSet", None)
        if callable(setter):
            setter(0)
        else:
            write_signal(self.valid, 0, f"{self.name}.valid")

    async def send(self, request):
        self._claim()
        values = (
            request.bits_values()
            if hasattr(request, "bits_values")
            else dict(request)
        )

        def drive() -> None:
            drive_data(self.bits, values, f"{self.name}.bits")

        return await drive_ready_valid(
            self.clock, self.valid, self.ready, drive, bits=self.bits
        )


class ReadyLevelDriver(_BridgeDriver):
    """Peer consumer driver that controls one DUT ready input level."""

    def __init__(self, *, ready, name: str, bundle: FrontendBridgeBundle,
                 owner: str, pin_names):
        self.ready = ready
        super().__init__(
            [ready], name=name, bundle=bundle, owner=owner, pin_names=pin_names
        )

    def set_ready(self, value) -> None:
        if value not in (0, 1, False, True):
            raise ValueError(f"ready level must be 0 or 1, got {value!r}")
        level = 1 if value else 0
        setter = getattr(self.ready, "ImmSet", None)
        if callable(setter):
            setter(level)
        else:
            write_signal(self.ready, level, f"{self.name}.ready")

    async def send(self, value):
        """Set the ready level (level driver; env also exposes set_ready)."""
        self._claim()
        self.set_ready(value)


class PendingTransfer:
    """Handle for a submitted transaction that separates offer from acceptance.

    Creating this handle through ``FrontendBridgeEnv.submit_a/submit_d``
    schedules the legal valid/payload offer through the environment driver.  It
    does not mean the DUT accepted the transaction: acceptance is the real
    valid&&ready rising edge reported by ``accepted`` / ``wait()``.  A
    response/delivery is still a separate later event observed by
    ``receive_a/receive_d`` and settled by ``finish``.
    """

    def __init__(self, *, path: str, direction: str, request, task):
        self.path = path
        self.direction = direction
        self.request = request
        self._task = task

    @property
    def done(self) -> bool:
        """True once the acceptance wait finished (accepted or failed)."""
        return self._task.done()

    @property
    def accepted(self) -> bool:
        """True only after the DUT accepted the offered transaction."""
        if not self._task.done() or self._task.cancelled():
            return False
        return self._task.exception() is None

    @property
    def error(self):
        if not self._task.done() or self._task.cancelled():
            return None
        return self._task.exception()

    async def wait(self):
        """Await the acceptance event; acceptance does not imply response."""
        return await self._task


_COVERAGE_MODEL = None


def _get_coverage_model():
    global _COVERAGE_MODEL
    if _COVERAGE_MODEL is None:
        import importlib.util
        from pathlib import Path

        path = Path(__file__).resolve().parent.parent / "coverage.py"
        spec = importlib.util.spec_from_file_location(
            "frontendbridge_coverage_model", path
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _COVERAGE_MODEL = module
    return _COVERAGE_MODEL


def load_coverage_model():
    """Return the project's coverage.py module loaded from its real path."""
    return _get_coverage_model()


def _flatten_bundle_sample(sample):
    values = {}
    x_masks = {}

    def put(port_name: str, node) -> None:
        values[port_name] = int(getattr(node, "value", node))
        x_masks[port_name] = int(getattr(node, "x_mask", 0))

    for name in GLOBAL_LAYOUT:
        put(GLOBAL_LAYOUT[name][0], sample[name])
    for path, channels in PATH_LAYOUT.items():
        path_sample = sample[path]
        for channel, layout in channels.items():
            channel_sample = path_sample[channel]
            for key, item in layout.items():
                if key == "bits":
                    bits_sample = channel_sample["bits"]
                    for field_name, (port_name, _direction, _width) in item.items():
                        put(port_name, bits_sample[field_name])
                else:
                    put(item[0], channel_sample[key])
    missing = sorted(set(EXPECTED_PORTS) - set(values))
    if missing:
        raise BundleContractError(
            f"bundle snapshot missing declared ports: {missing}"
        )
    return values, x_masks


class FrontendBridgeEnv:
    """Transaction environment for the real FrontendBridge native DUT.

    One Toffee Execution owns the XCommClockBackend and every driver/monitor;
    scenarios only use transaction methods or explicit cycle triggers and never
    write physical pins or call Step themselves.  A single SamplingMonitor
    captures one immutable pre-edge (DriveStable) snapshot per cycle; one
    consumer task performs comparison, coverage sampling and ledger accounting
    from that same snapshot.

    Transaction API boundary (offer / acceptance / response / finish):
      * offer/emission: ``submit_a``/``submit_d`` start a validated legal
        offer and return a ``PendingTransfer``; ``send_a``/``send_d`` offer
        and await acceptance.  ``minimal_a_request``/``minimal_d_response`
        give the port-domain minimal legal transaction baseline.
      * acceptance: only a real valid&&ready rising edge is acceptance; it is
        returned by ``send_*`` and reported by ``PendingTransfer.accepted`` /
        ``wait()``.  Acceptance does not imply response completion.
      * response/delivery: ``receive_a``/``receive_d`` return the first
        delivered ``ObservedTransaction`` from the independent checker
        (position/order is not bypassed by polling for a chosen value).
      * completion: ``finish`` waits in a bounded window for all accepted
        ledgers to empty then checks an idle observation window; it never
        resets or injects responses to clear outstanding debts.  ``outstanding``
        and ``scoreboard_status`` expose ledger/compare state.
    ``reset`` establishes the candidate empty state (high-active reset); its
    cancellation contract remains open (FBR-INT-04) and is not claimed verified.
    """

    def __init__(self, dut):
        self.dut = dut
        self.bundle = FrontendBridgeBundle.from_dut(dut)
        self.clock = self.bundle.clock
        self.reset_pin = self.bundle.reset
        self.backend = None
        self.execution = None
        self._monitor = None
        self._consumer_task = None
        self._pending = set()
        self._captured = 0
        self._processed = 0
        self._first_error = None
        self._started = False
        self.drivers = []
        self.a_drivers = {}
        self.d_drivers = {}
        self.a_ready = {}
        self.d_ready = {}
        self.formal_groups = {}
        self.coverage_model = None
        self.checker = None

    async def start(self) -> "FrontendBridgeEnv":
        if self._started:
            raise RuntimeError("FrontendBridgeEnv already started")
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.bundle.claim_driver("env.clock_reset", ["clock", "reset"])

        for path, channels in PATH_LAYOUT.items():
            for channel in channels:
                out_pins = _channel_pins(path, channel, "out")
                if out_pins:
                    self.bundle.claim_observer(
                        _channel_owner(path, channel), out_pins
                    )
            in_a = self.bundle.channel(path, "in_a")
            self.a_drivers[path] = ReadyValidProducerDriver(
                clock=self.clock,
                valid=in_a.valid,
                ready=in_a.ready,
                bits=in_a.bits,
                name=f"a_upstream_{path}",
                bundle=self.bundle,
                owner=_channel_owner(path, "in_a"),
                pin_names=_channel_pins(path, "in_a", "in"),
            )
            out_a = self.bundle.channel(path, "out_a")
            self.a_ready[path] = ReadyLevelDriver(
                ready=out_a.ready,
                name=f"a_downstream_ready_{path}",
                bundle=self.bundle,
                owner=_channel_owner(path, "out_a"),
                pin_names=_channel_pins(path, "out_a", "in"),
            )
            out_d = self.bundle.channel(path, "out_d")
            self.d_drivers[path] = ReadyValidProducerDriver(
                clock=self.clock,
                valid=out_d.valid,
                ready=out_d.ready,
                bits=out_d.bits,
                name=f"d_downstream_{path}",
                bundle=self.bundle,
                owner=_channel_owner(path, "out_d"),
                pin_names=_channel_pins(path, "out_d", "in"),
            )
            in_d = self.bundle.channel(path, "in_d")
            if "ready" in in_d.fields:
                self.d_ready[path] = ReadyLevelDriver(
                    ready=in_d.ready,
                    name=f"d_upstream_ready_{path}",
                    bundle=self.bundle,
                    owner=_channel_owner(path, "in_d"),
                    pin_names=_channel_pins(path, "in_d", "in"),
                )

        self.drivers = [
            *self.a_drivers.values(),
            *self.a_ready.values(),
            *self.d_drivers.values(),
            *self.d_ready.values(),
        ]
        self._monitor = SamplingMonitor(
            DriveStable(self.clock),
            capture=self._capture_snapshot,
            delivery="lossless",
            capacity=4096,
        )
        self.coverage_model = _get_coverage_model()
        self.formal_groups = {
            name.split(".")[-1]: group
            for name, group in self.coverage_model.instantiate_formal_groups()
        }
        validate_transaction_layout(PATH_LAYOUT)
        self.checker = FrontendBridgeChecker(
            self.formal_groups, self.coverage_model, PATH_LAYOUT
        )
        self.execution = Execution(
            self.backend, drivers=self.drivers, monitors=[self._monitor]
        )
        await self.execution.__aenter__()
        self._consumer_task = asyncio.create_task(
            self._consume(), name="frontendbridge-consumer"
        )
        for driver in self.a_drivers.values():
            driver.set_idle()
        for driver in self.d_drivers.values():
            driver.set_idle()
        for driver in self.a_ready.values():
            driver.set_ready(1)
        for driver in self.d_ready.values():
            driver.set_ready(1)
        await self.reset()
        self._started = True
        return self

    def _capture_snapshot(self, event) -> PortSnapshot:
        sample = self.bundle.sample()
        values, x_masks = _flatten_bundle_sample(sample)
        self._captured += 1
        return PortSnapshot(
            tick=int(event.tick),
            phase=event.phase,
            values=MappingProxyType(values),
            x_masks=MappingProxyType(x_masks),
        )

    async def _consume(self) -> None:
        try:
            while True:
                transfer = await self._monitor.recv()
                if self._first_error is None:
                    try:
                        self.checker.process(transfer.value)
                    except BaseException as error:
                        self._first_error = error
                self._processed += 1
        except asyncio.CancelledError:
            raise
        except BaseException as error:
            if self._first_error is None:
                self._first_error = error

    async def _sync(self) -> None:
        if self._first_error is not None:
            raise self._first_error
        spins = 0
        while self._processed < self._captured:
            if self._first_error is not None:
                raise self._first_error
            if self._consumer_task is not None and self._consumer_task.done():
                error = self._first_error
                if error is None and not self._consumer_task.cancelled():
                    error = self._consumer_task.exception()
                raise error or RuntimeError("snapshot consumer stopped early")
            spins += 1
            if spins > 100000:
                raise RuntimeError("snapshot consumer did not drain")
            await asyncio.sleep(0)
        if self._first_error is not None:
            raise self._first_error

    def _set_reset(self, value: int) -> None:
        setter = getattr(self.reset_pin, "ImmSet", None)
        if callable(setter):
            setter(1 if value else 0)
        else:
            write_signal(self.reset_pin, 1 if value else 0, "reset")

    async def reset(self, cycles: int = 2) -> None:
        """Apply a clocked high-active reset pulse and clear bookkeeping.

        This establishes a known empty state (candidate premise); reset
        semantics remain open (FBR-INT-04) and are not asserted as verified.
        """
        if cycles <= 0:
            raise ValueError("reset cycles must be positive")
        self._set_reset(1)
        await ClockCycles(self.clock, cycles)
        await self._sync()
        self._set_reset(0)
        await ClockCycles(self.clock, 1)
        await self._sync()
        self.checker.reset_state()

    async def advance(self, cycles: int = 1) -> None:
        if cycles < 0:
            raise ValueError("cycles must be non-negative")
        if cycles:
            await ClockCycles(self.clock, cycles)
        await self._sync()

    async def send_a(self, path: str, request):
        request = coerce_a_request(path, request)
        event = await self.a_drivers[path].send(request)
        await self._sync()
        return event

    async def send_d(self, path: str, request):
        request = coerce_d_response(path, request)
        event = await self.d_drivers[path].send(request)
        await self._sync()
        return event

    async def _send_task(self, direction: str, path: str, request):
        if direction == "a":
            event = await self.a_drivers[path].send(request)
        else:
            event = await self.d_drivers[path].send(request)
        await self._sync()
        return event

    def _submit(self, direction: str, path: str, request) -> PendingTransfer:
        """Start an offer without waiting for acceptance; return its handle.

        Validation and coercion happen synchronously here (unknown path,
        missing/extra fields, out-of-range values raise immediately instead of
        inside a background task).  The returned handle reports acceptance
        separately from response delivery and finish.
        """
        if not self._started:
            raise RuntimeError("FrontendBridgeEnv not started")
        if direction == "a":
            request = coerce_a_request(path, request)
        else:
            request = coerce_d_response(path, request)
        task = asyncio.create_task(
            self._send_task(direction, path, request),
            name=f"frontendbridge-submit-{direction}-{path}",
        )
        self._pending.add(task)
        task.add_done_callback(self._pending.discard)
        return PendingTransfer(
            path=path, direction=direction, request=request, task=task
        )

    def submit_a(self, path: str, request) -> PendingTransfer:
        """Emit an A request asynchronously; wait() reports acceptance."""
        return self._submit("a", path, request)

    def submit_d(self, path: str, request) -> PendingTransfer:
        """Emit a D response asynchronously; wait() reports acceptance."""
        return self._submit("d", path, request)

    def set_out_a_ready(self, path: str, value) -> None:
        if path not in self.a_ready:
            raise ValueError(f"unknown path {path!r}")
        self.a_ready[path].set_ready(value)

    def set_in_d_ready(self, path: str, value) -> None:
        if path not in self.d_ready:
            if path in PATH_LAYOUT:
                raise MissingPortError(
                    f"{path} has no exported in_d_ready port; cannot drive ready"
                )
            raise ValueError(f"unknown path {path!r}")
        self.d_ready[path].set_ready(value)

    async def backpressure(self, path: str, cycles: int = 1,
                           channel: str = "out_a") -> None:
        if cycles <= 0:
            raise ValueError("backpressure cycles must be positive")
        if channel == "out_a":
            setter = lambda value: self.set_out_a_ready(path, value)
        elif channel == "in_d":
            setter = lambda value: self.set_in_d_ready(path, value)
        else:
            raise ValueError(f"unknown channel {channel!r}")
        setter(0)
        try:
            await self.advance(cycles)
        finally:
            setter(1)

    async def receive_a(self, path: str, timeout_cycles: int = 20):
        if path not in PATH_LAYOUT:
            raise ValueError(f"unknown path {path!r}")
        if timeout_cycles < 0:
            raise ValueError("timeout_cycles must be non-negative")
        for step in range(timeout_cycles + 1):
            await self._sync()
            record = self.checker.pop_delivered("a", path)
            if record is not None:
                return record
            if step == timeout_cycles:
                break
            await ClockCycles(self.clock, 1)
        raise AssertionError(
            f"timeout waiting for {path}.out_a delivery after {timeout_cycles} cycles; "
            f"outstanding={self.checker.outstanding()}"
        )

    async def receive_d(self, path: str, timeout_cycles: int = 20):
        if path not in PATH_LAYOUT:
            raise ValueError(f"unknown path {path!r}")
        if timeout_cycles < 0:
            raise ValueError("timeout_cycles must be non-negative")
        for step in range(timeout_cycles + 1):
            await self._sync()
            record = self.checker.pop_delivered("d", path)
            if record is not None:
                return record
            if step == timeout_cycles:
                break
            await ClockCycles(self.clock, 1)
        raise AssertionError(
            f"timeout waiting for {path}.in_d delivery after {timeout_cycles} cycles; "
            f"outstanding={self.checker.outstanding()}"
        )

    async def finish(self, timeout_cycles: int = 40,
                     observe_cycles: int = 2) -> None:
        """Drain accepted entries within a bound and check the idle window.

        Never resets, injects responses or otherwise clears outstanding debts.
        """
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        await self._sync()
        remaining = timeout_cycles
        while not self.checker.is_empty() and remaining > 0:
            await ClockCycles(self.clock, 1)
            await self._sync()
            remaining -= 1
        if not self.checker.is_empty():
            raise CheckerError(
                f"outstanding transactions after {timeout_cycles} cycles: "
                f"{self.checker.outstanding()}"
            )
        for _ in range(observe_cycles):
            await ClockCycles(self.clock, 1)
            await self._sync()
        if not self.checker.is_empty():
            raise CheckerError(
                "transactions accepted during idle observation window: "
                f"{self.checker.outstanding()}"
            )

    def outstanding(self):
        return self.checker.outstanding()

    def set_traffic_mode(self, *, a=None, d=None) -> None:
        self.checker.set_traffic_mode(a=a, d=d)

    def coverage_report(self):
        return {
            name: group.report() for name, group in self.formal_groups.items()
        }

    def scoreboard_status(self):
        return self.checker.scoreboard_status()

    async def close(self) -> None:
        first_error = self._first_error
        cleanup_error = None
        pending = [task for task in self._pending if not task.done()]
        for task in pending:
            task.cancel()
        if pending:
            try:
                await asyncio.gather(*pending, return_exceptions=True)
            except BaseException as error:
                if cleanup_error is None:
                    cleanup_error = error
        self._pending.clear()
        if self._consumer_task is not None:
            self._consumer_task.cancel()
            try:
                await self._consumer_task
            except asyncio.CancelledError:
                pass
            except BaseException as error:
                if cleanup_error is None:
                    cleanup_error = error
            self._consumer_task = None
        if self.execution is not None:
            try:
                await self.execution.__aexit__(None, None, None)
            except BaseException as error:
                cleanup_error = error
            self.execution = None
        if self.backend is not None:
            close = getattr(self.backend, "close", None)
            if callable(close):
                try:
                    close()
                except BaseException as error:
                    if cleanup_error is None:
                        cleanup_error = error
            self.backend = None
        if first_error is not None:
            raise first_error
        if cleanup_error is not None:
            raise cleanup_error

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        await self.close()


__all__ += [
    "ReadyValidProducerDriver",
    "ReadyLevelDriver",
    "FrontendBridgeEnv",
    "CheckerError",
    "ObservedTransaction",
    "PortSnapshot",
    "A_REQUEST_TYPES",
    "D_RESPONSE_TYPES",
    "TransactionFieldError",
    "PendingTransfer",
    "coerce_a_request",
    "coerce_d_response",
    "minimal_a_request",
    "minimal_d_response",
    "load_coverage_model",
]
