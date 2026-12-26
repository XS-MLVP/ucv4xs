"""Toffee Bundle and port-ownership contract for the WritebackQueue DUT.

The module binds the *actual* generated top-level ports of `WritebackQueue`
into a nested channel Bundle and validates three things before any driver or
monitor can use it:

* field coverage: every declared port exists on the DUT and every exported
  leaf port is declared (missing or extra ports raise, never zero-fill);
* field precision: width and DUT-relative direction match the generated port;
* unique ownership: each physical port belongs to one channel owner, a DUT
  output can never be claimed as driven, and a second claimant for the same
  port raises instead of silently sharing a pin.

Binding reuses Toffee's own `Bundle.bind` / `Field` width checking and
`ReadyValid` direction validation; this module adds the WritebackQueue
channel grouping and ownership registry on top.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, Literal, Mapping, Optional, Sequence, Tuple

from toffee import Bundle, Field, ReadyValid, Role


class BundleContractError(ValueError):
    """Base error for a declared Bundle / real DUT port contract mismatch."""


class MissingPortError(BundleContractError):
    """A declared port is absent from the actual DUT."""


class UnexpectedPortError(BundleContractError):
    """An exported DUT port was not declared in the Bundle."""


class WidthMismatchError(BundleContractError):
    """A declared port width does not match the generated DUT port width."""


class DirectionMismatchError(BundleContractError):
    """A declared port direction does not match the generated DUT port."""


class DuplicatePortError(BundleContractError):
    """Two fields resolve to the same physical signal leaf."""


class ClaimConflictError(BundleContractError):
    """A signal is claimed by a role that does not own it."""


class DuplicateDriveError(ClaimConflictError):
    """Two different claimants try to drive the same physical input pin."""


Direction = Literal["in", "out"]


@dataclass(frozen=True)
class PortSpec:
    """Declared shape and channel ownership of one real DUT port."""

    name: str
    direction: Direction
    width: int
    owner: str


# The exact 51 leaf ports exported by the generated WritebackQueue wrapper.
# Direction is DUT-relative: `in` is driven by the testbench peer, `out` is
# an observable DUT response.  Widths come from the generated pin metadata
# (XData.W()==0 denotes a 1-bit signal).
_PORT_SPEC_LIST: Tuple[PortSpec, ...] = (
    PortSpec("clock", "in", 1, "clock_reset"),
    PortSpec("reset", "in", 1, "clock_reset"),
    PortSpec("io_req_ready", "out", 1, "req_upstream"),
    PortSpec("io_req_valid", "in", 1, "req_upstream"),
    PortSpec("io_req_bits_param", "in", 3, "req_upstream"),
    PortSpec("io_req_bits_voluntary", "in", 1, "req_upstream"),
    PortSpec("io_req_bits_hasData", "in", 1, "req_upstream"),
    PortSpec("io_req_bits_corrupt", "in", 1, "req_upstream"),
    PortSpec("io_req_bits_addr", "in", 48, "req_upstream"),
    PortSpec("io_req_bits_data", "in", 512, "req_upstream"),
    PortSpec("io_mem_release_0_ready", "in", 1, "channel_0"),
    PortSpec("io_mem_release_0_valid", "out", 1, "channel_0"),
    PortSpec("io_mem_release_0_bits_opcode", "out", 3, "channel_0"),
    PortSpec("io_mem_release_0_bits_param", "out", 3, "channel_0"),
    PortSpec("io_mem_release_0_bits_size", "out", 3, "channel_0"),
    PortSpec("io_mem_release_0_bits_source", "out", 6, "channel_0"),
    PortSpec("io_mem_release_0_bits_address", "out", 48, "channel_0"),
    PortSpec("io_mem_release_0_bits_data", "out", 256, "channel_0"),
    PortSpec("io_mem_release_0_bits_corrupt", "out", 1, "channel_0"),
    PortSpec("io_mem_release_1_ready", "in", 1, "channel_1"),
    PortSpec("io_mem_release_1_valid", "out", 1, "channel_1"),
    PortSpec("io_mem_release_1_bits_opcode", "out", 3, "channel_1"),
    PortSpec("io_mem_release_1_bits_param", "out", 3, "channel_1"),
    PortSpec("io_mem_release_1_bits_size", "out", 3, "channel_1"),
    PortSpec("io_mem_release_1_bits_source", "out", 6, "channel_1"),
    PortSpec("io_mem_release_1_bits_address", "out", 48, "channel_1"),
    PortSpec("io_mem_release_1_bits_data", "out", 256, "channel_1"),
    PortSpec("io_mem_release_1_bits_corrupt", "out", 1, "channel_1"),
    PortSpec("io_mem_grant_0_ready", "out", 1, "channel_0"),
    PortSpec("io_mem_grant_0_valid", "in", 1, "channel_0"),
    PortSpec("io_mem_grant_0_bits_source", "in", 6, "channel_0"),
    PortSpec("io_mem_grant_1_ready", "out", 1, "channel_1"),
    PortSpec("io_mem_grant_1_valid", "in", 1, "channel_1"),
    PortSpec("io_mem_grant_1_bits_source", "in", 6, "channel_1"),
    PortSpec("io_miss_req_conflict_check_0_valid", "in", 1, "miss_check_0"),
    PortSpec("io_miss_req_conflict_check_0_bits", "in", 48, "miss_check_0"),
    PortSpec("io_miss_req_conflict_check_1_valid", "in", 1, "miss_check_1"),
    PortSpec("io_miss_req_conflict_check_1_bits", "in", 48, "miss_check_1"),
    PortSpec("io_miss_req_conflict_check_2_valid", "in", 1, "miss_check_2"),
    PortSpec("io_miss_req_conflict_check_2_bits", "in", 48, "miss_check_2"),
    PortSpec("io_miss_req_conflict_check_3_valid", "in", 1, "miss_check_3"),
    PortSpec("io_miss_req_conflict_check_3_bits", "in", 48, "miss_check_3"),
    PortSpec("io_block_miss_req_0", "out", 1, "miss_check_0"),
    PortSpec("io_block_miss_req_1", "out", 1, "miss_check_1"),
    PortSpec("io_block_miss_req_2", "out", 1, "miss_check_2"),
    PortSpec("io_block_miss_req_3", "out", 1, "miss_check_3"),
    PortSpec("io_perf_0_value", "out", 6, "perf_observer"),
    PortSpec("io_perf_1_value", "out", 6, "perf_observer"),
    PortSpec("io_perf_2_value", "out", 6, "perf_observer"),
    PortSpec("io_perf_3_value", "out", 6, "perf_observer"),
    PortSpec("io_perf_4_value", "out", 6, "perf_observer"),
)

PORT_SPECS: Dict[str, PortSpec] = {spec.name: spec for spec in _PORT_SPEC_LIST}

if len(PORT_SPECS) != len(_PORT_SPEC_LIST):
    raise BundleContractError("duplicate port name in WritebackQueue Bundle specification")


def _field(name: str) -> Field:
    """Return a width-checked Toffee Field bound to the named real pin."""

    spec = PORT_SPECS[name]
    return Field(name, spec.width)


def build_bundle_schema() -> Dict[str, object]:
    """Build the nested channel schema consumed by Toffee's Bundle.bind.

    Channels, not test cases, define the groups: upstream request; two
    symmetric C/D channels; four miss-conflict checks; five perf outputs.
    """

    return {
        "clock": _field("clock"),
        "reset": _field("reset"),
        "req": {
            "ready": _field("io_req_ready"),
            "valid": _field("io_req_valid"),
            "bits": {
                "param": _field("io_req_bits_param"),
                "voluntary": _field("io_req_bits_voluntary"),
                "hasData": _field("io_req_bits_hasData"),
                "corrupt": _field("io_req_bits_corrupt"),
                "addr": _field("io_req_bits_addr"),
                "data": _field("io_req_bits_data"),
            },
        },
        "release": (
            {
                "ready": _field("io_mem_release_0_ready"),
                "valid": _field("io_mem_release_0_valid"),
                "bits": {
                    "opcode": _field("io_mem_release_0_bits_opcode"),
                    "param": _field("io_mem_release_0_bits_param"),
                    "size": _field("io_mem_release_0_bits_size"),
                    "source": _field("io_mem_release_0_bits_source"),
                    "address": _field("io_mem_release_0_bits_address"),
                    "data": _field("io_mem_release_0_bits_data"),
                    "corrupt": _field("io_mem_release_0_bits_corrupt"),
                },
            },
            {
                "ready": _field("io_mem_release_1_ready"),
                "valid": _field("io_mem_release_1_valid"),
                "bits": {
                    "opcode": _field("io_mem_release_1_bits_opcode"),
                    "param": _field("io_mem_release_1_bits_param"),
                    "size": _field("io_mem_release_1_bits_size"),
                    "source": _field("io_mem_release_1_bits_source"),
                    "address": _field("io_mem_release_1_bits_address"),
                    "data": _field("io_mem_release_1_bits_data"),
                    "corrupt": _field("io_mem_release_1_bits_corrupt"),
                },
            },
        ),
        "grant": (
            {
                "ready": _field("io_mem_grant_0_ready"),
                "valid": _field("io_mem_grant_0_valid"),
                "bits": {
                    "source": _field("io_mem_grant_0_bits_source"),
                },
            },
            {
                "ready": _field("io_mem_grant_1_ready"),
                "valid": _field("io_mem_grant_1_valid"),
                "bits": {
                    "source": _field("io_mem_grant_1_bits_source"),
                },
            },
        ),
        "miss_conflict_check": (
            {
                "valid": _field("io_miss_req_conflict_check_0_valid"),
                "bits": _field("io_miss_req_conflict_check_0_bits"),
            },
            {
                "valid": _field("io_miss_req_conflict_check_1_valid"),
                "bits": _field("io_miss_req_conflict_check_1_bits"),
            },
            {
                "valid": _field("io_miss_req_conflict_check_2_valid"),
                "bits": _field("io_miss_req_conflict_check_2_bits"),
            },
            {
                "valid": _field("io_miss_req_conflict_check_3_valid"),
                "bits": _field("io_miss_req_conflict_check_3_bits"),
            },
        ),
        "block_miss_req": (
            _field("io_block_miss_req_0"),
            _field("io_block_miss_req_1"),
            _field("io_block_miss_req_2"),
            _field("io_block_miss_req_3"),
        ),
        "perf": (
            _field("io_perf_0_value"),
            _field("io_perf_1_value"),
            _field("io_perf_2_value"),
            _field("io_perf_3_value"),
            _field("io_perf_4_value"),
        ),
    }


def _is_port_leaf(candidate: object) -> bool:
    return (
        callable(getattr(candidate, "W", None))
        and callable(getattr(candidate, "IsOutIO", None))
        and callable(getattr(candidate, "IsInIO", None))
    )


def actual_dut_ports(dut: object) -> Dict[str, object]:
    """Return every real leaf port reachable on the DUT wrapper."""

    ports: Dict[str, object] = {}
    for name in dir(dut):
        if name.startswith("_"):
            continue
        try:
            candidate = getattr(dut, name)
        except Exception:
            continue
        if _is_port_leaf(candidate):
            ports[name] = candidate
    return ports


def _actual_width(signal: object) -> int:
    width = int(signal.W())
    return 1 if width == 0 else width


def _actual_direction(signal: object) -> Direction:
    if signal.IsOutIO():
        return "out"
    if signal.IsInIO():
        return "in"
    raise DirectionMismatchError(
        f"signal {getattr(signal, 'mName', signal)!r} is neither input nor output"
    )


def validate_dut_ports(dut: object) -> Dict[str, object]:
    """Check every declared field against the actual exported DUT ports."""

    actual = actual_dut_ports(dut)
    declared = set(PORT_SPECS)
    actual_names = set(actual)
    missing = sorted(declared - actual_names)
    extra = sorted(actual_names - declared)
    if missing:
        raise MissingPortError(
            "declared Bundle port(s) missing from DUT: " + ", ".join(missing)
        )
    if extra:
        raise UnexpectedPortError(
            "exported DUT port(s) missing from Bundle declaration: " + ", ".join(extra)
        )

    identities: Dict[int, str] = {}
    for name, spec in PORT_SPECS.items():
        signal = actual[name]
        width = _actual_width(signal)
        if width != spec.width:
            raise WidthMismatchError(
                f"{name} width mismatch: declared={spec.width}, actual={width}"
            )
        direction = _actual_direction(signal)
        if direction != spec.direction:
            raise DirectionMismatchError(
                f"{name} direction mismatch: declared={spec.direction}, actual={direction}"
            )
        identity = id(signal)
        if identity in identities:
            raise DuplicatePortError(
                f"{name} and {identities[identity]} resolve to the same physical signal"
            )
        identities[identity] = name
    return actual


class PortOwnership:
    """Unique-owner registry for the bound WritebackQueue pins.

    Each port has one canonical channel owner.  A different owner claiming a
    port raises ClaimConflictError; two distinct driver tokens driving the
    same DUT input raise DuplicateDriveError; attempting to drive a DUT output
    or to observe a DUT input as a response raises DirectionMismatchError.
    """

    def __init__(self, signals: Mapping[str, object]):
        self._signals: Dict[str, object] = dict(signals)
        self._owners: Dict[str, str] = {}
        self._drivers: Dict[str, object] = {}
        self._observers: Dict[str, object] = {}

    def _resolve(self, ports: Iterable[str] | str) -> Tuple[str, ...]:
        names = (ports,) if isinstance(ports, str) else tuple(ports)
        if not names:
            raise BundleContractError("claim requires at least one port")
        resolved = []
        for name in names:
            if name not in PORT_SPECS:
                raise BundleContractError(f"unknown WritebackQueue port: {name!r}")
            resolved.append(name)
        return tuple(resolved)

    def _check_owner(self, name: str, owner: str) -> None:
        expected = PORT_SPECS[name].owner
        if owner != expected:
            raise ClaimConflictError(
                f"{name} belongs to owner {expected!r}, not {owner!r}"
            )

    def claim_drive(
        self,
        owner: str,
        ports: Iterable[str] | str,
        *,
        token: Optional[object] = None,
    ) -> None:
        """Claim DUT input pins as driven by `owner`."""

        claimant = owner if token is None else token
        for name in self._resolve(ports):
            spec = PORT_SPECS[name]
            self._check_owner(name, owner)
            if spec.direction != "in":
                raise DirectionMismatchError(
                    f"{name} is a DUT output and cannot be driven by {owner!r}"
                )
            previous_owner = self._owners.get(name)
            if previous_owner is not None and previous_owner != owner:
                raise ClaimConflictError(
                    f"{name} already owned by {previous_owner!r}, cannot be claimed by {owner!r}"
                )
            previous_driver = self._drivers.get(name)
            if previous_driver is not None and previous_driver != claimant:
                raise DuplicateDriveError(
                    f"{name} already has a driver; refusing a second driver claim"
                )
            self._owners[name] = owner
            self._drivers[name] = claimant

    def claim_observe(
        self,
        owner: str,
        ports: Iterable[str] | str,
        *,
        token: Optional[object] = None,
    ) -> None:
        """Claim DUT output pins as observed by `owner`."""

        observer = owner if token is None else token
        for name in self._resolve(ports):
            spec = PORT_SPECS[name]
            self._check_owner(name, owner)
            if spec.direction != "out":
                raise DirectionMismatchError(
                    f"{name} is a DUT input and cannot be observed as a DUT response"
                )
            previous_owner = self._owners.get(name)
            if previous_owner is not None and previous_owner != owner:
                raise ClaimConflictError(
                    f"{name} already owned by {previous_owner!r}, cannot be claimed by {owner!r}"
                )
            previous_observer = self._observers.get(name)
            if previous_observer is not None and previous_observer != observer:
                raise ClaimConflictError(
                    f"{name} already has an observer; refusing a second observer claim"
                )
            self._owners[name] = owner
            self._observers[name] = observer

    def claim_canonical_channels(self) -> None:
        """Claim every port exactly once by its channel owner."""

        grouped: Dict[str, list[str]] = {}
        for spec in _PORT_SPEC_LIST:
            grouped.setdefault(spec.owner, []).append(spec.name)
        for owner, names in grouped.items():
            inputs = [name for name in names if PORT_SPECS[name].direction == "in"]
            outputs = [name for name in names if PORT_SPECS[name].direction == "out"]
            if inputs:
                self.claim_drive(owner, inputs)
            if outputs:
                self.claim_observe(owner, outputs)

    def ownership_map(self) -> Dict[str, str]:
        return dict(self._owners)

    def driver_names(self) -> Tuple[str, ...]:
        return tuple(sorted(self._drivers))

    def observer_names(self) -> Tuple[str, ...]:
        return tuple(sorted(self._observers))

    def validate_complete(self) -> None:
        claimed = set(self._owners)
        all_ports = set(PORT_SPECS)
        missing = sorted(all_ports - claimed)
        if missing:
            raise ClaimConflictError(
                "ports without an owner: " + ", ".join(missing)
            )
        for name, spec in PORT_SPECS.items():
            if spec.direction == "in" and name not in self._drivers:
                raise ClaimConflictError(f"DUT input {name} has no driver owner")
            if spec.direction == "out" and name not in self._observers:
                raise ClaimConflictError(f"DUT output {name} has no observer owner")


class WritebackQueueBundle(Bundle):
    """Nested channel view over the real WritebackQueue ports."""

    def __init__(self, fields=None, /, *, path: str = "writeback_queue", **named_fields):
        super().__init__(fields if fields is not None else named_fields, path=path)
        self._ownership: Optional[PortOwnership] = None
        self._raw_ports: Dict[str, object] = {}

    @property
    def ownership(self) -> PortOwnership:
        if self._ownership is None:
            raise ClaimConflictError("Bundle is not initialized with an ownership registry")
        return self._ownership

    def port(self, name: str):
        """Return the live signal leaf for an exact exported RTL port name."""

        if name not in self._raw_ports:
            raise BundleContractError(f"unknown WritebackQueue port: {name!r}")
        return self._raw_ports[name]

    def raw_ports(self) -> Dict[str, object]:
        return dict(self._raw_ports)

    def ready_valid_interfaces(self, clock) -> Dict[str, ReadyValid]:
        """Create Toffee ReadyValid interfaces with checked peer roles."""

        return {
            "io_req": ReadyValid(
                clock,
                valid=self.req.valid,
                ready=self.req.ready,
                bits=self.req.bits,
                role=Role.PRODUCER,
                name="io_req",
            ),
            "io_mem_release_0": ReadyValid(
                clock,
                valid=self.release[0].valid,
                ready=self.release[0].ready,
                bits=self.release[0].bits,
                role=Role.CONSUMER,
                name="io_mem_release_0",
            ),
            "io_mem_release_1": ReadyValid(
                clock,
                valid=self.release[1].valid,
                ready=self.release[1].ready,
                bits=self.release[1].bits,
                role=Role.CONSUMER,
                name="io_mem_release_1",
            ),
            "io_mem_grant_0": ReadyValid(
                clock,
                valid=self.grant[0].valid,
                ready=self.grant[0].ready,
                bits=self.grant[0].bits,
                role=Role.PRODUCER,
                name="io_mem_grant_0",
            ),
            "io_mem_grant_1": ReadyValid(
                clock,
                valid=self.grant[1].valid,
                ready=self.grant[1].ready,
                bits=self.grant[1].bits,
                role=Role.PRODUCER,
                name="io_mem_grant_1",
            ),
        }

    def _validate_bound_leaves(self, actual: Mapping[str, object]) -> None:
        leaves = dict(self.leaves())
        if len(leaves) != len(PORT_SPECS):
            raise BundleContractError(
                f"bound Bundle leaf count {len(leaves)} != declared {len(PORT_SPECS)}"
            )
        by_id: Dict[int, str] = {}
        raw: Dict[str, object] = {}
        for path, signal in leaves.items():
            identity = id(signal)
            if identity in by_id:
                raise DuplicatePortError(
                    f"{path} and {by_id[identity]} share the same physical signal"
                )
            by_id[identity] = path
        for name, signal in actual.items():
            identity = id(signal)
            if identity not in by_id:
                raise MissingPortError(
                    f"exported DUT port {name!r} was not bound into the Bundle"
                )
            raw[name] = signal
        if len(by_id) != len(actual):
            raise DuplicatePortError(
                "Bundle leaf identity set does not match exported DUT port set"
            )
        self._raw_ports = raw


def bind_writeback_queue_bundle(dut: object, *, claim: bool = True) -> WritebackQueueBundle:
    """Validate real ports, bind the nested Toffee Bundle, and claim ownership."""

    actual = validate_dut_ports(dut)
    bundle = WritebackQueueBundle.bind(
        dut, build_bundle_schema(), path="writeback_queue"
    )
    bundle._validate_bound_leaves(actual)
    ownership = PortOwnership(actual)
    if claim:
        ownership.claim_canonical_channels()
        ownership.validate_complete()
    bundle._ownership = ownership
    return bundle


__all__ = [
    "BundleContractError",
    "ClaimConflictError",
    "DirectionMismatchError",
    "DuplicateDriveError",
    "DuplicatePortError",
    "MissingPortError",
    "PORT_SPECS",
    "PortOwnership",
    "PortSpec",
    "UnexpectedPortError",
    "WidthMismatchError",
    "WritebackQueueBundle",
    "actual_dut_ports",
    "bind_writeback_queue_bundle",
    "build_bundle_schema",
    "validate_dut_ports",
]
