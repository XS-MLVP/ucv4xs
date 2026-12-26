"""Exact Toffee Bundle mapping and ownership audit for BitMapFreeList_2.

Source of truth:
- `ut_project/docs/spec/design/BitMapFreeList_2.md` (parameters/interface and
  observation precision sections)
- actual exported SV module header
  `BitMapFreeList_2/BitMapFreeList_2.sv` lines 46-54

The generated DUT exports exactly seven pins:

    clock                 input   1
    reset                 input   1
    io_freeBitmap         input  36
    io_allocateCount      input   2
    io_allocateSlot_0     output  6
    io_allocateSlot_1     output  6
    io_allocateSlot_2     output  6

No field is invented or silently padded. Missing ports, wrong directions,
width mismatches, unexpected extra exported pins, incomplete drive payloads and
duplicate driver claims raise explicit errors. The `Bundle` objects are live
views over the real native signal leaves; `sample()` returns an immutable
`BundleValue` snapshot, and driving a DUT output is rejected by Toffee.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from toffee import Bundle, Field
from toffee.signals import signal_width

DUT_NAME = "BitMapFreeList_2"


@dataclass(frozen=True, slots=True)
class PortSpec:
    """One exported DUT pin with its contract direction, width and owner role."""

    name: str
    direction: str  # "input" or "output"
    width: int
    owner_role: str
    description: str


PORT_SPECS = (
    PortSpec("clock", "input", 1, "clock_backend", "single rising-edge clock"),
    PortSpec("reset", "input", 1, "caller_cycle_driver", "asynchronous active-high reset"),
    PortSpec("io_freeBitmap", "input", 36, "caller_cycle_driver", "caller free bitmap [35:0]"),
    PortSpec("io_allocateCount", "input", 2, "caller_cycle_driver", "confirmed prefix allocation count 0-3"),
    PortSpec("io_allocateSlot_0", "output", 6, "sampling_monitor", "window rank-0 candidate slot"),
    PortSpec("io_allocateSlot_1", "output", 6, "sampling_monitor", "window rank-1 candidate slot"),
    PortSpec("io_allocateSlot_2", "output", 6, "sampling_monitor", "window rank-2 candidate slot"),
)

PORTS_BY_NAME = {spec.name: spec for spec in PORT_SPECS}
PORT_NAMES = tuple(spec.name for spec in PORT_SPECS)
INPUT_PORTS = tuple(spec.name for spec in PORT_SPECS if spec.direction == "input")
OUTPUT_PORTS = tuple(spec.name for spec in PORT_SPECS if spec.direction == "output")
CONTROL_PORTS = ("clock", "reset")
RESET_PORT = ("reset",)
DATA_INPUT_PORTS = ("io_freeBitmap", "io_allocateCount")
DRIVEN_PORTS = ("reset", "io_freeBitmap", "io_allocateCount")


class PortMappingError(ValueError):
    """The exported DUT pins do not match the declared contract."""


class PortOwnershipError(RuntimeError):
    """A port is driven or claimed by more than one owner."""


def _looks_like_signal(value: Any) -> bool:
    return (
        callable(getattr(value, "W", None))
        and callable(getattr(value, "IsInIO", None))
        and callable(getattr(value, "IsOutIO", None))
        and callable(getattr(value, "BindNativeData", None))
    )


def _port_direction(signal: Any, name: str) -> str:
    if callable(getattr(signal, "IsBiIO", None)) and signal.IsBiIO():
        raise PortMappingError(
            f"{DUT_NAME}.{name}: bidirectional pin is outside the exported contract"
        )
    is_in = bool(signal.IsInIO()) if callable(getattr(signal, "IsInIO", None)) else False
    is_out = bool(signal.IsOutIO()) if callable(getattr(signal, "IsOutIO", None)) else False
    if is_in and not is_out:
        return "input"
    if is_out and not is_in:
        return "output"
    raise PortMappingError(
        f"{DUT_NAME}.{name}: cannot determine direction (IsInIO={is_in}, IsOutIO={is_out})"
    )


def audit_dut_ports(dut: Any) -> dict[str, dict[str, Any]]:
    """Validate every exported pin's existence, direction and width.

    Returns a description keyed by port name. Raises `PortMappingError` on
    missing expected ports, extra exported pins or any direction/width mismatch.
    """
    missing = [spec.name for spec in PORT_SPECS if not hasattr(dut, spec.name)]
    if missing:
        raise PortMappingError(
            f"{DUT_NAME}: missing expected exported port(s): {', '.join(missing)}"
        )

    extra = []
    for attr, value in vars(dut).items():
        if attr not in PORTS_BY_NAME and _looks_like_signal(value):
            extra.append(attr)
    if extra:
        raise PortMappingError(
            f"{DUT_NAME}: unexpected extra exported port(s): {', '.join(sorted(extra))}"
        )

    observed: dict[str, dict[str, Any]] = {}
    for spec in PORT_SPECS:
        signal = getattr(dut, spec.name)
        width = int(signal_width(signal))
        direction = _port_direction(signal, spec.name)
        if width != spec.width:
            raise PortMappingError(
                f"{DUT_NAME}.{spec.name}: width mismatch, expected {spec.width}, actual {width}"
            )
        if direction != spec.direction:
            raise PortMappingError(
                f"{DUT_NAME}.{spec.name}: direction mismatch, expected {spec.direction}, actual {direction}"
            )
        observed[spec.name] = {
            "direction": direction,
            "width": width,
            "owner_role": spec.owner_role,
        }
    return observed


class PortClaims:
    """Per-environment unique ownership ledger for driver and observer claims."""

    def __init__(self) -> None:
        self._drivers: dict[str, str] = {}
        self._observers: dict[str, str] = {}

    @staticmethod
    def _validate(owner: str, ports: Iterable[str]) -> tuple[str, ...]:
        if not isinstance(owner, str) or not owner.strip():
            raise PortOwnershipError("claim owner must be a non-empty string")
        names = tuple(ports)
        if not names:
            raise PortOwnershipError(f"owner {owner!r} must claim at least one port")
        unknown = [name for name in names if name not in PORTS_BY_NAME]
        if unknown:
            raise PortOwnershipError(
                f"unknown port(s) in claim by {owner!r}: {', '.join(map(str, unknown))}"
            )
        if len(set(names)) != len(names):
            raise PortOwnershipError(f"duplicate port in claim by {owner!r}: {names}")
        return names

    def claim_driver(self, owner: str, ports: Iterable[str]) -> None:
        names = self._validate(owner, ports)
        for name in names:
            spec = PORTS_BY_NAME[name]
            if spec.direction != "input":
                raise PortOwnershipError(
                    f"{DUT_NAME}.{name} is a DUT output and cannot be claimed by driver {owner!r}"
                )
            previous = self._drivers.get(name)
            if previous is not None and previous != owner:
                raise PortOwnershipError(
                    f"{DUT_NAME}.{name} already has driver {previous!r}; "
                    f"duplicate driver claim by {owner!r}"
                )
        for name in names:
            self._drivers[name] = owner

    def claim_observer(self, owner: str, ports: Iterable[str]) -> None:
        names = self._validate(owner, ports)
        for name in names:
            previous = self._observers.get(name)
            if previous is not None and previous != owner:
                raise PortOwnershipError(
                    f"{DUT_NAME}.{name} already has observer {previous!r}; "
                    f"claim conflict with {owner!r}"
                )
        for name in names:
            self._observers[name] = owner

    def driver_of(self, port: str) -> str | None:
        return self._drivers.get(port)

    def observer_of(self, port: str) -> str | None:
        return self._observers.get(port)

    def require_driver(self, owner: str, ports: Iterable[str]) -> None:
        for name in ports:
            actual = self._drivers.get(name)
            if actual != owner:
                raise PortOwnershipError(
                    f"{DUT_NAME}.{name} is not claimed by driver {owner!r} "
                    f"(current driver: {actual!r})"
                )

    def as_dict(self) -> dict[str, dict[str, str | None]]:
        return {
            name: {
                "driver": self._drivers.get(name),
                "observer": self._observers.get(name),
            }
            for name in PORT_NAMES
        }


class BitMapFreeList2Ports:
    """Toffee Bundle wrapper over one real DUT with ownership validation."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.audit = audit_dut_ports(dut)

        schema = {
            spec.name: Field(spec.name, spec.width)
            for spec in PORT_SPECS
        }
        self.full = Bundle.bind(dut, schema, path=DUT_NAME)
        if tuple(self.full.keys()) != PORT_NAMES:
            raise PortMappingError(
                f"{DUT_NAME}: Bundle fields {tuple(self.full.keys())} do not match contract {PORT_NAMES}"
            )

        self.inputs = self.full.view_as(
            {name: name for name in INPUT_PORTS}, path=f"{DUT_NAME}.inputs"
        )
        self.control_inputs = self.full.view_as(
            {name: name for name in CONTROL_PORTS}, path=f"{DUT_NAME}.control_inputs"
        )
        self.reset_only = self.full.view_as(
            {name: name for name in RESET_PORT}, path=f"{DUT_NAME}.reset"
        )
        self.data_inputs = self.full.view_as(
            {name: name for name in DATA_INPUT_PORTS}, path=f"{DUT_NAME}.data_inputs"
        )
        self.drive_inputs = self.full.view_as(
            {name: name for name in DRIVEN_PORTS}, path=f"{DUT_NAME}.drive_inputs"
        )
        self.outputs = self.full.view_as(
            {name: name for name in OUTPUT_PORTS}, path=f"{DUT_NAME}.outputs"
        )
        self.claims = PortClaims()

    # -- ownership ---------------------------------------------------------
    def claim_driver(self, owner: str, ports: Iterable[str]) -> None:
        self.claims.claim_driver(owner, ports)

    def claim_observer(self, owner: str, ports: Iterable[str]) -> None:
        self.claims.claim_observer(owner, ports)

    # -- observation -------------------------------------------------------
    def sample(self):
        """Return an immutable full-port snapshot."""
        return self.full.sample()

    def sample_inputs(self):
        return self.inputs.sample()

    def sample_outputs(self):
        return self.outputs.sample()

    # -- driving -----------------------------------------------------------
    @staticmethod
    def _require_int(name: str, value: Any, width: int) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{DUT_NAME}.{name}: expected int, got {type(value).__name__}")
        upper = 1 << width
        if not 0 <= value < upper:
            raise ValueError(
                f"{DUT_NAME}.{name}: value {value} outside valid {width}-bit range 0..{upper - 1}"
            )
        return value

    def drive_data_inputs(
        self,
        owner: str,
        *,
        free_bitmap: int,
        allocate_count: int,
    ) -> None:
        """Drive the two caller data inputs after verifying unique ownership."""
        self.claims.require_driver(owner, DATA_INPUT_PORTS)
        free_bitmap = self._require_int("io_freeBitmap", free_bitmap, 36)
        allocate_count = self._require_int("io_allocateCount", allocate_count, 2)
        self.data_inputs.drive(
            {"io_freeBitmap": free_bitmap, "io_allocateCount": allocate_count}
        )

    def drive_reset(self, owner: str, level: int) -> None:
        """Drive the asynchronous active-high reset level after ownership check."""
        self.claims.require_driver(owner, RESET_PORT)
        level = self._require_int("reset", level, 1)
        self.reset_only.drive({"reset": level})

    def drive_reset_and_clock(self, owner: str, *, clock: int, reset: int) -> None:
        """Drive the control pins when a caller explicitly owns both."""
        self.claims.require_driver(owner, CONTROL_PORTS)
        clock = self._require_int("clock", clock, 1)
        reset = self._require_int("reset", reset, 1)
        self.control_inputs.drive({"clock": clock, "reset": reset})


def bind_dut(dut: Any) -> BitMapFreeList2Ports:
    """Convenience constructor used by the environment fixture and self-checks."""
    return BitMapFreeList2Ports(dut)
