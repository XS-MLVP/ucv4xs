"""Real exported-port map, Toffee bundles and exclusive ownership for FpRegFile.

The FpRegFile DUT exports exactly 306 pins: one clock, 14 read ports, 7 write
ports and 256 debug observation slots.  This module is the single place that
turns those physical pins into named Toffee ``Bundle`` fields, checks that the
exported direction and width still match the contract, and tracks which
component owns each pin.

Nothing here fills a missing port with a default: a missing, extra, wrongly
sized or wrongly directed port raises :class:`PortMapError`.  A pin may be
claimed by exactly one owner, so two drivers on the same pin raise
:class:`PortClaimError` instead of silently last-writer-wins.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Iterable, Mapping, Optional

from toffee import Bundle, Field

READ_PORT_COUNT = 14
WRITE_PORT_COUNT = 7
DEBUG_SLOT_COUNT = 256

DRIVE_ROLE = "drive"
OBSERVE_ROLE = "observe"


class PortMapError(RuntimeError):
    """The exported pins do not match the FpRegFile port contract."""


class PortClaimError(PortMapError):
    """A pin was claimed twice, claimed with the wrong role, or is unknown."""


@dataclass(frozen=True)
class PortSpec:
    """One exported physical pin and its contract."""

    name: str
    direction: str  # "input" or "output"
    width: int
    group: str
    index: Optional[int] = None

    @property
    def is_input(self) -> bool:
        return self.direction == "input"


def _build_specs() -> tuple[PortSpec, ...]:
    rows = [PortSpec("clock", "input", 1, "clock")]
    for index in range(READ_PORT_COUNT):
        rows.append(PortSpec("io_readPorts_%d_addr" % index, "input", 8, "read_addr", index))
        rows.append(PortSpec("io_readPorts_%d_data" % index, "output", 64, "read_data", index))
    for index in range(WRITE_PORT_COUNT):
        rows.append(PortSpec("io_writePorts_%d_wen" % index, "input", 1, "write_wen", index))
        rows.append(PortSpec("io_writePorts_%d_addr" % index, "input", 8, "write_addr", index))
        rows.append(PortSpec("io_writePorts_%d_data" % index, "input", 64, "write_data", index))
    for index in range(DEBUG_SLOT_COUNT):
        rows.append(PortSpec("io_debug_all_rdata_%d" % index, "output", 64, "debug", index))
    return tuple(rows)


PORT_SPECS: tuple[PortSpec, ...] = _build_specs()
PORT_MAP: Mapping[str, PortSpec] = MappingProxyType({spec.name: spec for spec in PORT_SPECS})


def _group_map() -> Mapping[str, tuple[str, ...]]:
    groups: dict[str, list[str]] = {}
    for spec in PORT_SPECS:
        groups.setdefault(spec.group, []).append(spec.name)
    return MappingProxyType({name: tuple(names) for name, names in groups.items()})


PORT_GROUPS: Mapping[str, tuple[str, ...]] = _group_map()


def _signal_width(signal) -> int:
    getter = getattr(signal, "W", None)
    if callable(getter):
        width = int(getter())
        return 1 if width == 0 else width
    width = getattr(signal, "width", None)
    if width is not None and int(width) > 0:
        return int(width)
    raise PortMapError("cannot determine width of an exported pin")


def _signal_direction(signal) -> str:
    is_in = getattr(signal, "IsInIO", None)
    is_out = getattr(signal, "IsOutIO", None)
    if not callable(is_in) or not callable(is_out):
        raise PortMapError("exported pin does not expose IsInIO/IsOutIO")
    in_pin = bool(is_in())
    out_pin = bool(is_out())
    if in_pin and not out_pin:
        return "input"
    if out_pin and not in_pin:
        return "output"
    raise PortMapError("exported pin has ambiguous direction")


def _is_signal(value) -> bool:
    return callable(getattr(value, "W", None)) and callable(
        getattr(value, "IsInIO", None)
    )


def inspect_port_map(dut) -> Mapping[str, PortSpec]:
    """Validate every contract pin exists with the right direction and width.

    Also rejects extra ``io_*``/``clock`` signal leaves so a widened or newly
    exported interface fails loudly instead of being ignored.
    """

    issues: list[str] = []
    for spec in PORT_SPECS:
        try:
            signal = getattr(dut, spec.name)
        except AttributeError:
            issues.append("missing port %s" % spec.name)
            continue
        try:
            direction = _signal_direction(signal)
        except PortMapError as error:
            issues.append("%s: %s" % (spec.name, error))
            continue
        if direction != spec.direction:
            issues.append(
                "port %s direction %s != expected %s"
                % (spec.name, direction, spec.direction)
            )
        try:
            width = _signal_width(signal)
        except PortMapError as error:
            issues.append("%s: %s" % (spec.name, error))
            continue
        if width != spec.width:
            issues.append(
                "port %s width %d != expected %d" % (spec.name, width, spec.width)
            )

    expected = set(PORT_MAP)
    for name in dir(dut):
        if name in expected:
            continue
        if name != "clock" and not name.startswith("io_"):
            continue
        try:
            value = getattr(dut, name)
        except AttributeError:
            continue
        if _is_signal(value):
            issues.append("unexpected exported port %s" % name)

    if issues:
        raise PortMapError("FpRegFile port map mismatch: " + "; ".join(issues))
    return PORT_MAP


def _drive_schema() -> dict:
    # ``clock`` is driven by the Execution's XCommClockBackend, not by a
    # transaction driver, so it is deliberately not a bundle field here.
    return {
        "read_addr": [
            Field("io_readPorts_%d_addr" % index, 8) for index in range(READ_PORT_COUNT)
        ],
        "write": [
            {
                "wen": Field("io_writePorts_%d_wen" % index, 1),
                "addr": Field("io_writePorts_%d_addr" % index, 8),
                "data": Field("io_writePorts_%d_data" % index, 64),
            }
            for index in range(WRITE_PORT_COUNT)
        ],
    }


def _observe_schema() -> dict:
    return {
        "read_data": [
            Field("io_readPorts_%d_data" % index, 64)
            for index in range(READ_PORT_COUNT)
        ],
        "debug": [
            Field("io_debug_all_rdata_%d" % index, 64)
            for index in range(DEBUG_SLOT_COUNT)
        ],
    }


class PortClaims:
    """Exclusive ownership bookkeeping for the DUT's exported pins.

    Every pin is claimed once with a role that must match its direction: a
    driver claims inputs, a monitor claims outputs.
    """

    def __init__(self, port_map: Mapping[str, PortSpec] = PORT_MAP):
        self._port_map = port_map
        self._owners: dict[str, object] = {}
        self._roles: dict[str, str] = {}

    def claim(self, owner, names: Iterable[str], role: str) -> None:
        if role not in (DRIVE_ROLE, OBSERVE_ROLE):
            raise PortClaimError("unknown claim role %r" % (role,))
        checked = []
        for name in names:
            spec = self._port_map.get(name)
            if spec is None:
                raise PortClaimError("unknown pin %r" % (name,))
            expected_role = DRIVE_ROLE if spec.is_input else OBSERVE_ROLE
            if role != expected_role:
                raise PortClaimError(
                    "pin %s is %s but was claimed as %s"
                    % (name, spec.direction, role)
                )
            if name in self._owners:
                raise PortClaimError(
                    "pin %s already claimed by %r; duplicate claim by %r"
                    % (name, self._owners[name], owner)
                )
            checked.append(name)
        for name in checked:
            self._owners[name] = owner
            self._roles[name] = role

    def release(self, owner) -> None:
        for name in [name for name, held in self._owners.items() if held is owner]:
            del self._owners[name]
            del self._roles[name]

    def owner(self, name: str):
        return self._owners.get(name)

    def role(self, name: str) -> Optional[str]:
        return self._roles.get(name)

    def claimed_names(self) -> tuple[str, ...]:
        return tuple(self._owners)

    def unclaimed(self) -> tuple[str, ...]:
        return tuple(name for name in self._port_map if name not in self._owners)


class FpRegFilePorts:
    """Bind the real FpRegFile pins to Toffee bundles and own them.

    ``drive`` holds the clock, the 14 read addresses and the 7 write channels.
    ``observe`` holds the 14 read-data results and the 256 debug slots.  Both
    are bound with explicit widths, so Toffee itself rejects a width change.
    """

    def __init__(self, dut, claims: Optional[PortClaims] = None):
        self.dut = dut
        self.port_map = inspect_port_map(dut)
        self.claims = claims if claims is not None else PortClaims(self.port_map)
        self.drive = Bundle.bind(dut, _drive_schema(), path="FpRegFile.drive")
        self.observe = Bundle.bind(dut, _observe_schema(), path="FpRegFile.observe")

    @property
    def clock(self):
        # The Execution backend owns and toggles the clock; the transaction
        # drivers own only the data inputs.
        return self.dut.clock

    @property
    def read_addr(self):
        return self.drive.read_addr

    @property
    def write(self):
        return self.drive.write

    @property
    def read_data(self):
        return self.observe.read_data

    @property
    def debug(self):
        return self.observe.debug

    def claim_inputs(self, owner, groups: Iterable[str]) -> None:
        self._claim_groups(owner, groups, DRIVE_ROLE)

    def claim_outputs(self, owner, groups: Iterable[str]) -> None:
        self._claim_groups(owner, groups, OBSERVE_ROLE)

    def _claim_groups(self, owner, groups: Iterable[str], role: str) -> None:
        names: list[str] = []
        for group in groups:
            if group not in PORT_GROUPS:
                raise PortClaimError("unknown port group %r" % (group,))
            names.extend(PORT_GROUPS[group])
        self.claims.claim(owner, names, role)

    def release(self, owner) -> None:
        self.claims.release(owner)

    def sample_inputs(self):
        return self.drive.sample()

    def sample_outputs(self):
        return self.observe.sample()
