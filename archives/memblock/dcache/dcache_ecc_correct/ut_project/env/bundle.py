"""Bundle port mapping and unique ownership for DCacheEccCorrect.

The native DCacheEccCorrect package exports 111 physical ports: clock/reset,
four 36-bit tag ways and their masks/disable outputs, one tag enable, and 32
16-bit data banks with masks/corrected outputs.  This module binds every one
of those real ports through a Toffee `Bundle` with an explicit direction,
width and owner table.  Missing fields, extra/unknown fields, duplicate
mapping, direction/width mismatches and conflicting ownership claims raise an
error; nothing is silently padded with zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

from toffee import Bundle, Field
from toffee.data import signal_width

N_WAYS = 4
TAG_BITS = 36
N_BANKS = 32
DATA_BITS = 16

INPUT = "input"
OUTPUT = "output"

OWNER_CLOCK = "clock"
OWNER_STIMULUS = "stimulus"
OWNER_MONITOR = "monitor"


class PortMappingError(ValueError):
    """The declared bundle no longer matches the exported DUT port surface."""


class PortOwnershipError(RuntimeError):
    """A port was claimed twice, claimed for the wrong role, or left unclaimed."""


@dataclass(frozen=True)
class PortSpec:
    """One physical DUT port with its direction, width and unique owner role."""

    name: str
    direction: str
    width: int
    owner: str


# Explicit table of the 111 real exported ports.  Do not generate this list
# from the DUT object at import time: a changed export must fail loudly instead
# of being silently adopted.
PORT_SPECS: tuple[PortSpec, ...] = (
    PortSpec("clock", INPUT, 1, OWNER_CLOCK),
    PortSpec("reset", INPUT, 1, OWNER_STIMULUS),
    PortSpec("io_tag_0", INPUT, TAG_BITS, OWNER_STIMULUS),
    PortSpec("io_tag_1", INPUT, TAG_BITS, OWNER_STIMULUS),
    PortSpec("io_tag_2", INPUT, TAG_BITS, OWNER_STIMULUS),
    PortSpec("io_tag_3", INPUT, TAG_BITS, OWNER_STIMULUS),
    PortSpec("io_tagErrorMask_0", INPUT, TAG_BITS, OWNER_STIMULUS),
    PortSpec("io_tagErrorMask_1", INPUT, TAG_BITS, OWNER_STIMULUS),
    PortSpec("io_tagErrorMask_2", INPUT, TAG_BITS, OWNER_STIMULUS),
    PortSpec("io_tagErrorMask_3", INPUT, TAG_BITS, OWNER_STIMULUS),
    PortSpec("io_tagEnable", INPUT, 1, OWNER_STIMULUS),
    PortSpec("io_correctedTag_0", OUTPUT, TAG_BITS, OWNER_MONITOR),
    PortSpec("io_correctedTag_1", OUTPUT, TAG_BITS, OWNER_MONITOR),
    PortSpec("io_correctedTag_2", OUTPUT, TAG_BITS, OWNER_MONITOR),
    PortSpec("io_correctedTag_3", OUTPUT, TAG_BITS, OWNER_MONITOR),
    PortSpec("io_data_0", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_1", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_2", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_3", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_4", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_5", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_6", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_7", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_8", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_9", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_10", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_11", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_12", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_13", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_14", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_15", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_16", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_17", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_18", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_19", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_20", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_21", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_22", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_23", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_24", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_25", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_26", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_27", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_28", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_29", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_30", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_data_31", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_0", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_1", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_2", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_3", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_4", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_5", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_6", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_7", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_8", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_9", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_10", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_11", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_12", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_13", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_14", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_15", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_16", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_17", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_18", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_19", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_20", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_21", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_22", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_23", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_24", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_25", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_26", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_27", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_28", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_29", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_30", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_dataErrorMask_31", INPUT, DATA_BITS, OWNER_STIMULUS),
    PortSpec("io_correctedData_0", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_1", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_2", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_3", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_4", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_5", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_6", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_7", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_8", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_9", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_10", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_11", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_12", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_13", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_14", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_15", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_16", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_17", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_18", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_19", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_20", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_21", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_22", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_23", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_24", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_25", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_26", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_27", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_28", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_29", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_30", OUTPUT, DATA_BITS, OWNER_MONITOR),
    PortSpec("io_correctedData_31", OUTPUT, DATA_BITS, OWNER_MONITOR),
)


def declared_specs_map(specs: Sequence[PortSpec] = PORT_SPECS) -> dict[str, PortSpec]:
    """Validate and index the declared port table, rejecting duplicates."""

    table: dict[str, PortSpec] = {}
    for spec in specs:
        if spec.name in table:
            raise PortMappingError(f"duplicate declared port field: {spec.name}")
        if spec.direction not in (INPUT, OUTPUT):
            raise PortMappingError(f"{spec.name}: invalid direction {spec.direction!r}")
        if spec.width <= 0:
            raise PortMappingError(f"{spec.name}: invalid width {spec.width}")
        if spec.owner not in (OWNER_CLOCK, OWNER_STIMULUS, OWNER_MONITOR):
            raise PortMappingError(f"{spec.name}: invalid owner {spec.owner!r}")
        if spec.direction == OUTPUT and spec.owner != OWNER_MONITOR:
            raise PortMappingError(f"{spec.name}: output port must be owned by monitor")
        if spec.direction == INPUT and spec.owner == OWNER_MONITOR:
            raise PortMappingError(f"{spec.name}: input port cannot be owned by monitor")
        table[spec.name] = spec
    return table


def build_schema() -> dict[str, object]:
    """Return the nested Toffee Bundle schema for the real DCacheEccCorrect ports."""

    return {
        "control": {
            "clock": Field("clock", 1),
            "reset": Field("reset", 1),
            "tag_enable": Field("io_tagEnable", 1),
        },
        "tag_in": {
            "tag": tuple(Field(f"io_tag_{i}", TAG_BITS) for i in range(N_WAYS)),
            "mask": tuple(
                Field(f"io_tagErrorMask_{i}", TAG_BITS) for i in range(N_WAYS)
            ),
        },
        "tag_out": {
            "corrected": tuple(
                Field(f"io_correctedTag_{i}", TAG_BITS) for i in range(N_WAYS)
            ),
        },
        "data_in": {
            "data": tuple(Field(f"io_data_{i}", DATA_BITS) for i in range(N_BANKS)),
            "mask": tuple(
                Field(f"io_dataErrorMask_{i}", DATA_BITS) for i in range(N_BANKS)
            ),
        },
        "data_out": {
            "corrected": tuple(
                Field(f"io_correctedData_{i}", DATA_BITS) for i in range(N_BANKS)
            ),
        },
    }


def _walk_schema_fields(
    schema: object, prefix: str = ""
) -> Iterable[tuple[str, str, int]]:
    if isinstance(schema, Field):
        if not isinstance(schema.source, str):
            raise PortMappingError(
                f"{prefix}: Field source must be a plain exported port name"
            )
        if schema.width is None:
            raise PortMappingError(f"{prefix}: Field width must be declared explicitly")
        yield schema.source, prefix, schema.width
        return
    if isinstance(schema, Mapping):
        for name, child in schema.items():
            if not isinstance(name, str) or not name:
                raise PortMappingError(f"{prefix}: invalid Bundle field name {name!r}")
            yield from _walk_schema_fields(child, f"{prefix}.{name}" if prefix else name)
        return
    if isinstance(schema, (tuple, list)):
        for index, child in enumerate(schema):
            yield from _walk_schema_fields(child, f"{prefix}[{index}]")
        return
    raise PortMappingError(f"{prefix}: unsupported schema node {type(schema).__name__}")


def schema_port_table(schema: Mapping[str, object]) -> dict[str, tuple[str, int]]:
    """Flatten a schema to port -> (field path, declared width), rejecting duplicates."""

    ports: dict[str, tuple[str, int]] = {}
    for port, field_path, width in _walk_schema_fields(schema):
        if port in ports:
            previous = ports[port][0]
            raise PortMappingError(
                f"duplicate Bundle field for port {port}: {previous} and {field_path}"
            )
        ports[port] = (field_path, width)
    return ports


def actual_port_table(dut: object) -> dict[str, dict[str, object]]:
    """Read the real exported port names, directions and widths from the DUT."""

    xport = getattr(dut, "xport", None)
    if xport is None and hasattr(dut, "GetXPort"):
        xport = dut.GetXPort()
    if xport is None or not hasattr(xport, "GetKeys"):
        raise PortMappingError("DUT does not expose an XPort port table")
    table: dict[str, dict[str, object]] = {}
    for name in list(xport.GetKeys()):
        signal = getattr(dut, name)
        width = signal_width(signal)
        if hasattr(signal, "IsOutIO") and signal.IsOutIO():
            direction = OUTPUT
        elif hasattr(signal, "IsInIO") and signal.IsInIO():
            direction = INPUT
        else:
            raise PortMappingError(f"{name}: cannot determine port direction")
        table[name] = {"signal": signal, "width": width, "direction": direction}
    return table


def validate_dut_binding(
    dut: object,
    schema: Mapping[str, object] | None = None,
    specs: Sequence[PortSpec] = PORT_SPECS,
) -> dict[str, dict[str, object]]:
    """Validate schema entries and direction/width/ownership against the real DUT."""

    schema = build_schema() if schema is None else schema
    declared = declared_specs_map(specs)
    mapped = schema_port_table(schema)
    actual = actual_port_table(dut)

    missing_fields = sorted(set(actual) - set(mapped))
    unknown_fields = sorted(set(mapped) - set(actual))
    if missing_fields:
        raise PortMappingError(
            "missing required DUT port fields: " + ", ".join(missing_fields)
        )
    if unknown_fields:
        raise PortMappingError(
            "Bundle declares ports absent from the DUT: " + ", ".join(unknown_fields)
        )
    missing_specs = sorted(set(actual) - set(declared))
    extra_specs = sorted(set(declared) - set(actual))
    if missing_specs:
        raise PortMappingError(
            "port table omits exported DUT ports: " + ", ".join(missing_specs)
        )
    if extra_specs:
        raise PortMappingError(
            "port table declares ports absent from the DUT: " + ", ".join(extra_specs)
        )

    for port, (field_path, width) in mapped.items():
        spec = declared[port]
        info = actual[port]
        if width != spec.width:
            raise PortMappingError(
                f"{field_path}: declared width {width} != port table {spec.width} for {port}"
            )
        if info["width"] != spec.width:
            raise PortMappingError(
                f"{field_path}: width mismatch for {port}: "
                f"expected={spec.width}, actual={info['width']}"
            )
        if info["direction"] != spec.direction:
            raise PortMappingError(
                f"{field_path}: direction mismatch for {port}: "
                f"expected={spec.direction}, actual={info['direction']}"
            )
    return actual


def bind_dut_bundle(
    dut: object,
    *,
    schema: Mapping[str, object] | None = None,
    specs: Sequence[PortSpec] = PORT_SPECS,
) -> Bundle:
    """Bind the real DUT ports through Toffee Bundle after strict validation."""

    active_schema = build_schema() if schema is None else schema
    validate_dut_binding(dut, active_schema, specs)
    return Bundle.bind(dut, active_schema, path="DCacheEccCorrect")


class PortOwnership:
    """Unique driver/observer ownership bookkeeping for one Execution."""

    def __init__(self, specs: Sequence[PortSpec] = PORT_SPECS) -> None:
        self._specs = declared_specs_map(specs)
        self._drive_owners: dict[str, str] = {}
        self._observe_owners: dict[str, str] = {}

    def claim_drive(self, owner: str, ports: Iterable[str]) -> None:
        for name in ports:
            spec = self._specs.get(name)
            if spec is None:
                raise PortOwnershipError(f"cannot claim unknown port {name}")
            if spec.direction != INPUT or spec.owner == OWNER_MONITOR:
                raise PortOwnershipError(f"cannot drive read-only output port {name}")
            if spec.owner != owner:
                raise PortOwnershipError(
                    f"port {name} belongs to owner {spec.owner}, not {owner}"
                )
            previous = self._drive_owners.get(name)
            if previous is not None:
                raise PortOwnershipError(
                    f"duplicate driver claim for {name}: {previous} and {owner}"
                )
            self._drive_owners[name] = owner

    def claim_observe(self, owner: str, ports: Iterable[str]) -> None:
        for name in ports:
            spec = self._specs.get(name)
            if spec is None:
                raise PortOwnershipError(f"cannot observe unknown port {name}")
            if spec.direction == OUTPUT and owner != OWNER_MONITOR:
                raise PortOwnershipError(
                    f"output port {name} belongs to owner {OWNER_MONITOR}, not {owner}"
                )
            previous = self._observe_owners.get(name)
            if previous is not None:
                raise PortOwnershipError(
                    f"duplicate observer claim for {name}: {previous} and {owner}"
                )
            self._observe_owners[name] = owner

    def validate_complete(self) -> None:
        required_inputs = {
            name for name, spec in self._specs.items() if spec.direction == INPUT
        }
        required_outputs = {
            name for name, spec in self._specs.items() if spec.direction == OUTPUT
        }
        missing_inputs = sorted(required_inputs - set(self._drive_owners))
        missing_outputs = sorted(required_outputs - set(self._observe_owners))
        if missing_inputs:
            raise PortOwnershipError(
                "unclaimed input ports: " + ", ".join(missing_inputs)
            )
        if missing_outputs:
            raise PortOwnershipError(
                "unobserved output ports: " + ", ".join(missing_outputs)
            )

    def claim_defaults(self) -> None:
        """Record the declared unique owners for every exported port."""

        grouped: dict[str, list[str]] = {}
        outputs: list[str] = []
        for spec in self._specs.values():
            if spec.direction == OUTPUT:
                outputs.append(spec.name)
            else:
                grouped.setdefault(spec.owner, []).append(spec.name)
        for owner, ports in grouped.items():
            self.claim_drive(owner, ports)
        self.claim_observe(OWNER_MONITOR, outputs)
