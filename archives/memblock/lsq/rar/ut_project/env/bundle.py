"""Port mapping, direction/width contract and unique ownership for LoadQueueRAR.

The fields below are the real exported pins of the generated native package
`dut/LoadQueueRAR/__init__.py` (lines 42-97) and
`LoadQueueRAR/LoadQueueRAR.sv` (lines 46-103).  A Bundle is bound from the
actual DUT instance; missing ports, unknown ports, width mismatches, direction
mismatches, duplicate driver claims and claim conflicts raise explicit errors
instead of being padded with zeros.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field


LANE_COUNT = 3

CLOCK_OWNER = "execution"
RESET_OWNER = "reset_driver"
REDIRECT_OWNER = "redirect_driver"
QUERY_OWNER = "query_driver"
RELEASE_OWNER = "release_driver"
LDWBPTR_OWNER = "ldwbptr_driver"
MONITOR_OWNER = "monitor"


class BundleContractError(ValueError):
    """Base error for Bundle port and ownership contract violations."""


class MissingPortError(BundleContractError):
    """A declared DUT port is absent from the actual exported interface."""


class UnknownPortError(BundleContractError):
    """The actual DUT exports a port that is not declared in the contract."""


class DirectionError(BundleContractError):
    """A port direction disagrees with the declared contract."""


class WidthError(BundleContractError):
    """A port width disagrees with the declared contract."""


class OwnershipError(BundleContractError):
    """A driver/observer claim is invalid, duplicated or conflicting."""


@dataclass(frozen=True)
class PortSpec:
    """Contract for one exported DUT pin."""

    direction: str  # "input" or "output"
    width: int
    owner: str
    group: str


def _build_port_specs() -> dict[str, PortSpec]:
    specs: dict[str, PortSpec] = {
        "clock": PortSpec("input", 1, CLOCK_OWNER, "clock"),
        "reset": PortSpec("input", 1, RESET_OWNER, "reset"),
        "io_redirect_valid": PortSpec("input", 1, REDIRECT_OWNER, "redirect"),
        "io_redirect_bits_level": PortSpec("input", 1, REDIRECT_OWNER, "redirect"),
        "io_redirect_bits_robIdx_flag": PortSpec("input", 1, REDIRECT_OWNER, "redirect"),
        "io_redirect_bits_robIdx_value": PortSpec("input", 8, REDIRECT_OWNER, "redirect"),
        "io_redirect_bits_robIdx_isFormer": PortSpec("input", 1, REDIRECT_OWNER, "redirect"),
        "io_release_valid": PortSpec("input", 1, RELEASE_OWNER, "release"),
        "io_release_bits_paddr": PortSpec("input", 48, RELEASE_OWNER, "release"),
        "io_ldWbPtr_flag": PortSpec("input", 1, LDWBPTR_OWNER, "ldWbPtr"),
        "io_ldWbPtr_value": PortSpec("input", 7, LDWBPTR_OWNER, "ldWbPtr"),
        "io_lqFull": PortSpec("output", 1, MONITOR_OWNER, "capacity"),
        "io_perf_0_value": PortSpec("output", 6, MONITOR_OWNER, "perf"),
        "io_perf_1_value": PortSpec("output", 6, MONITOR_OWNER, "perf"),
    }
    input_fields = (
        ("req_valid", 1),
        ("req_bits_robIdx_flag", 1),
        ("req_bits_robIdx_value", 8),
        ("req_bits_robIdx_isFormer", 1),
        ("req_bits_paddr", 48),
        ("req_bits_lqIdx_flag", 1),
        ("req_bits_lqIdx_value", 7),
        ("req_bits_dataValid", 1),
        ("req_bits_nc", 1),
        ("revokeLastCycle", 1),
        ("revokeLastLastCycle", 1),
    )
    output_fields = (
        ("req_ready", 1),
        ("resp_valid", 1),
        ("resp_bits_nuke", 1),
    )
    for lane in range(LANE_COUNT):
        prefix = f"io_query_{lane}_"
        for suffix, width in input_fields:
            specs[prefix + suffix] = PortSpec(
                "input", width, QUERY_OWNER, f"query{lane}"
            )
        for suffix, width in output_fields:
            specs[prefix + suffix] = PortSpec(
                "output", width, MONITOR_OWNER, f"query{lane}"
            )
    return specs


PORT_SPECS: Mapping[str, PortSpec] = MappingProxyType(_build_port_specs())
INPUT_PORTS: tuple[str, ...] = tuple(
    name for name, spec in PORT_SPECS.items() if spec.direction == "input"
)
OUTPUT_PORTS: tuple[str, ...] = tuple(
    name for name, spec in PORT_SPECS.items() if spec.direction == "output"
)
DRIVER_OWNERS: tuple[str, ...] = (
    RESET_OWNER,
    REDIRECT_OWNER,
    QUERY_OWNER,
    RELEASE_OWNER,
    LDWBPTR_OWNER,
)
PORT_GROUPS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        group: tuple(name for name, spec in PORT_SPECS.items() if spec.group == group)
        for group in sorted({spec.group for spec in PORT_SPECS.values()})
    }
)


def _actual_width(signal: Any) -> int:
    width_getter = getattr(signal, "W", None)
    if not callable(width_getter):
        raise BundleContractError(
            f"signal {signal!r} does not expose a callable W() width accessor"
        )
    raw = int(width_getter())
    return 1 if raw == 0 else raw


def _actual_direction(signal: Any) -> str:
    is_in = getattr(signal, "IsInIO", None)
    is_out = getattr(signal, "IsOutIO", None)
    if callable(is_in) and bool(is_in()):
        return "input"
    if callable(is_out) and bool(is_out()):
        return "output"
    raise BundleContractError(
        f"signal {signal!r} does not expose a known input/output direction"
    )


def validate_dut_ports(dut: Any) -> dict[str, Any]:
    """Validate actual exported ports against the declared contract.

    Returns the actual signal leaves keyed by port name.  Any missing port,
    undeclared exported port, direction mismatch or width mismatch raises.
    """
    xport_getter = getattr(dut, "GetXPort", None)
    if callable(xport_getter):
        xport = xport_getter()
        get_keys = getattr(xport, "GetKeys", None)
        if callable(get_keys):
            actual_names = {str(name) for name in get_keys()}
        else:
            actual_names = {
                name
                for name in PORT_SPECS
                if getattr(dut, name, None) is not None
            }
    else:
        actual_names = {
            name for name in PORT_SPECS if getattr(dut, name, None) is not None
        }
    expected_names = set(PORT_SPECS)
    missing = sorted(expected_names - actual_names)
    if missing:
        raise MissingPortError(
            "actual DUT is missing declared ports: " + ", ".join(missing)
        )
    extra = sorted(actual_names - expected_names)
    if extra:
        raise UnknownPortError(
            "actual DUT exports undeclared ports (review contract first): "
            + ", ".join(extra)
        )
    signals: dict[str, Any] = {}
    for name, spec in PORT_SPECS.items():
        signal = getattr(dut, name, None)
        if signal is None:
            raise MissingPortError(f"actual DUT is missing port {name}")
        direction = _actual_direction(signal)
        if direction != spec.direction:
            raise DirectionError(
                f"port {name} direction mismatch: contract={spec.direction}, "
                f"actual={direction}"
            )
        width = _actual_width(signal)
        if width != spec.width:
            raise WidthError(
                f"port {name} width mismatch: contract={spec.width}, "
                f"actual={width}"
            )
        signals[name] = signal
    return signals


class LoadQueueRARBundle(Bundle):
    """Deterministic live Bundle view over the real LoadQueueRAR ports."""

    @classmethod
    def from_dut(cls, dut: Any) -> "LoadQueueRARBundle":
        """Bind every declared port from the actual DUT after full validation."""
        signals = validate_dut_ports(dut)
        schema = {
            name: Field(signals[name], spec.width)
            for name, spec in PORT_SPECS.items()
        }
        return cls.bind(dut, schema, path="loadqueerar")

    def port_view(
        self, names: Iterable[str], *, path: str
    ) -> "LoadQueueRARBundle":
        selected = tuple(names)
        if not selected:
            raise OwnershipError(f"port view {path} requires at least one port")
        return LoadQueueRARBundle(
            {name: self[name] for name in selected}, path=path
        )


class PortOwnership:
    """Unique drive ownership (and output observation ownership) registry."""

    def __init__(self, bundle: LoadQueueRARBundle) -> None:
        if not isinstance(bundle, LoadQueueRARBundle):
            raise OwnershipError("PortOwnership requires a LoadQueueRARBundle")
        self._bundle = bundle
        self._drivers: dict[str, str] = {}
        self._observers: dict[str, str] = {}

    @property
    def claims(self) -> Mapping[str, str]:
        return MappingProxyType(self._drivers)

    @property
    def observations(self) -> Mapping[str, str]:
        return MappingProxyType(self._observers)

    def claim(self, owner: str, names: Iterable[str]) -> LoadQueueRARBundle:
        """Claim unique drive ownership of the named DUT input ports."""
        if not isinstance(owner, str) or not owner.strip():
            raise OwnershipError("driver owner must be a nonempty string")
        selected = tuple(names)
        if not selected:
            raise OwnershipError(f"{owner} claim must name at least one port")
        seen: set[str] = set()
        for name in selected:
            if not isinstance(name, str):
                raise UnknownPortError(f"invalid port name in {owner} claim: {name!r}")
            if name in seen:
                raise OwnershipError(
                    f"duplicate port {name} inside the claim of {owner}"
                )
            seen.add(name)
            spec = PORT_SPECS.get(name)
            if spec is None:
                raise UnknownPortError(
                    f"unknown port {name} in the claim of {owner}"
                )
            if spec.owner != owner:
                raise OwnershipError(
                    f"port {name} is owned by {spec.owner}, not {owner}"
                )
            if spec.direction != "input":
                raise OwnershipError(
                    f"port {name} is a DUT output and cannot be driven by {owner}"
                )
            if name == "clock":
                raise OwnershipError(
                    "clock is owned by the Execution backend and cannot be claimed by a driver"
                )
            previous = self._drivers.get(name)
            if previous is not None:
                raise OwnershipError(
                    f"duplicate drive claim for {name}: already owned by {previous}, "
                    f"rejected new claim by {owner}"
                )
        for name in selected:
            self._drivers[name] = owner
        return self._bundle.port_view(selected, path=f"loadqueerar.{owner}")

    def claim_owned(self, owner: str) -> LoadQueueRARBundle:
        """Claim every input port whose declared owner is `owner`."""
        names = tuple(
            name
            for name, spec in PORT_SPECS.items()
            if spec.owner == owner and spec.direction == "input"
        )
        if not names:
            raise OwnershipError(f"no input ports are declared for owner {owner}")
        return self.claim(owner, names)

    def observe(self, owner: str, names: Iterable[str]) -> LoadQueueRARBundle:
        """Claim unique read/observation ownership of DUT output ports."""
        if not isinstance(owner, str) or not owner.strip():
            raise OwnershipError("observer owner must be a nonempty string")
        selected = tuple(names)
        if not selected:
            raise OwnershipError(f"{owner} observation must name at least one port")
        seen: set[str] = set()
        for name in selected:
            if not isinstance(name, str):
                raise UnknownPortError(
                    f"invalid port name in {owner} observation: {name!r}"
                )
            if name in seen:
                raise OwnershipError(
                    f"duplicate port {name} inside the observation of {owner}"
                )
            seen.add(name)
            spec = PORT_SPECS.get(name)
            if spec is None:
                raise UnknownPortError(
                    f"unknown port {name} in the observation of {owner}"
                )
            if spec.direction != "output":
                raise OwnershipError(
                    f"port {name} is a DUT input and cannot be claimed as an output observation by {owner}"
                )
            previous = self._observers.get(name)
            if previous is not None:
                raise OwnershipError(
                    f"duplicate observation claim for {name}: already owned by {previous}, "
                    f"rejected new claim by {owner}"
                )
        for name in selected:
            self._observers[name] = owner
        return self._bundle.port_view(selected, path=f"loadqueerar.{owner}")

    def release(self, owner: str) -> tuple[str, ...]:
        """Release all drive and observation claims held by `owner`."""
        released = tuple(
            name for name, holder in self._drivers.items() if holder == owner
        )
        for name in released:
            del self._drivers[name]
        observed = tuple(
            name for name, holder in self._observers.items() if holder == owner
        )
        for name in observed:
            del self._observers[name]
        return released + observed

    def release_all(self) -> None:
        self._drivers.clear()
        self._observers.clear()

    def unclaimed_inputs(self) -> tuple[str, ...]:
        """Input ports not yet claimed by a driver (excluding clock)."""
        return tuple(
            name
            for name in INPUT_PORTS
            if name != "clock" and name not in self._drivers
        )

    def unobserved_outputs(self) -> tuple[str, ...]:
        """Output ports not yet claimed by an observer."""
        return tuple(name for name in OUTPUT_PORTS if name not in self._observers)

    def assert_all_claimed(self) -> None:
        """Fail when any drivable input or observable output is unowned."""
        missing_inputs = self.unclaimed_inputs()
        missing_outputs = self.unobserved_outputs()
        if missing_inputs or missing_outputs:
            raise OwnershipError(
                "unowned ports remain: "
                f"inputs={list(missing_inputs)}, outputs={list(missing_outputs)}"
            )
