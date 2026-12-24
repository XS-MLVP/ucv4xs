"""Bundle port mapping, direction/width validation and ownership for Trace.

The Trace native package exports 74 physical ports (52 inputs, 22 outputs).
This module binds the logical transaction channels used by the environment to
those real exported leaves and rejects a mapping that is incomplete, duplicated
or directionally wrong.  It never invents a missing field or pads it with zero:
an absent exported port is an error, not a default value.

``toffee.Bundle`` performs the field/width binding; the explicit catalog below
adds the direction and ownership checks that a bare ``Bundle.bind`` does not
express.  The catalog is also used by the environment to claim each physical
pin exactly once for driving/observing.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType

from toffee import Bundle, Field
from toffee.data import signal_width

# XData direction encoding (see dut/Trace/xspcomm and XData.In/Out/InOut).
IN = 0
OUT = 1
INOUT = 2

_DIRECTION_NAMES = {IN: "in", OUT: "out", INOUT: "inout"}
_DIRECTION_CODES = {"in": IN, "out": OUT, "inout": INOUT}


class TracePortError(RuntimeError):
    """Raised when the real Trace port surface cannot satisfy a mapping."""


@dataclass(frozen=True)
class PortSpec:
    """One logical transaction field mapped to one real exported pin."""

    logical: str
    signal: str
    direction: str
    width: int


def _rob_block_ports(index: int) -> tuple[PortSpec, ...]:
    base = f"io_in_fromRob_blocks_{index}"
    return (
        PortSpec(f"rob.blocks[{index}].valid", f"{base}_valid", "in", 1),
        PortSpec(f"rob.blocks[{index}].ftqIdx", f"{base}_bits_ftqIdx_value", "in", 6),
        PortSpec(f"rob.blocks[{index}].ftqOffset", f"{base}_bits_ftqOffset", "in", 5),
        PortSpec(f"rob.blocks[{index}].itype", f"{base}_bits_tracePipe_itype", "in", 4),
        PortSpec(
            f"rob.blocks[{index}].iretire",
            f"{base}_bits_tracePipe_iretire",
            "in",
            5,
        ),
        PortSpec(
            f"rob.blocks[{index}].ilastsize",
            f"{base}_bits_tracePipe_ilastsize",
            "in",
            1,
        ),
    )


def _pc_mem_ports(index: int) -> tuple[PortSpec, ...]:
    base = f"io_out_toPcMem_blocks_{index}"
    return (
        PortSpec(f"pcMem.blocks[{index}].valid", f"{base}_valid", "out", 1),
        PortSpec(
            f"pcMem.blocks[{index}].ftqIdx",
            f"{base}_bits_ftqIdx_value",
            "out",
            6,
        ),
    )


def _encoder_ports(index: int) -> tuple[PortSpec, ...]:
    base = f"io_out_toEncoder_blocks_{index}"
    return (
        PortSpec(f"encoder.blocks[{index}].valid", f"{base}_valid", "out", 1),
        PortSpec(
            f"encoder.blocks[{index}].ftqOffset",
            f"{base}_bits_ftqOffset",
            "out",
            5,
        ),
        PortSpec(
            f"encoder.blocks[{index}].itype",
            f"{base}_bits_tracePipe_itype",
            "out",
            4,
        ),
        PortSpec(
            f"encoder.blocks[{index}].iretire",
            f"{base}_bits_tracePipe_iretire",
            "out",
            8,
        ),
        PortSpec(
            f"encoder.blocks[{index}].ilastsize",
            f"{base}_bits_tracePipe_ilastsize",
            "out",
            1,
        ),
    )


def _build_catalog() -> tuple[PortSpec, ...]:
    specs = [
        PortSpec("clock", "clock", "in", 1),
        PortSpec("reset", "reset", "in", 1),
        PortSpec("encoder.enable", "io_in_fromEncoder_enable", "in", 1),
        PortSpec("encoder.stall", "io_in_fromEncoder_stall", "in", 1),
    ]
    for index in range(8):
        specs.extend(_rob_block_ports(index))
    for index in range(3):
        specs.extend(_pc_mem_ports(index))
    for index in range(3):
        specs.extend(_encoder_ports(index))
    specs.append(PortSpec("rob.commit", "io_out_blockRobCommit", "out", 1))
    return tuple(specs)


TRACE_PORT_CATALOG = _build_catalog()


def _validate_catalog(catalog) -> None:
    """Reject duplicate logical names or duplicate physical pin mappings."""
    logicals = set()
    signals = {}
    for spec in catalog:
        if spec.logical in logicals:
            raise TracePortError(f"duplicate logical port in catalog: {spec.logical}")
        logicals.add(spec.logical)
        if spec.signal in signals:
            raise TracePortError(
                "duplicate physical pin claim in catalog: "
                f"{spec.signal} mapped to {signals[spec.signal]} and {spec.logical}"
            )
        signals[spec.signal] = spec.logical
        if spec.direction not in _DIRECTION_CODES:
            raise TracePortError(
                f"invalid direction {spec.direction!r} for {spec.logical}"
            )
        if spec.width <= 0:
            raise TracePortError(f"invalid width {spec.width} for {spec.logical}")


def _exported_xdata_ports(dut) -> dict:
    """Return every public exported XData pin on the native DUT."""
    ports = {}
    for name in dir(dut):
        if name.startswith("_"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:
            continue
        if type(value).__name__ == "XData":
            ports[name] = value
    return ports


def _resolve_pin(dut, spec: PortSpec):
    try:
        return getattr(dut, spec.signal)
    except AttributeError as error:
        raise TracePortError(
            f"missing exported port {spec.signal} required by {spec.logical}"
        ) from error


def validate_trace_ports(dut, catalog=TRACE_PORT_CATALOG) -> MappingProxyType:
    """Validate catalog fields, directions and widths against real DUT pins."""
    _validate_catalog(catalog)
    ports = {}
    for spec in catalog:
        signal = _resolve_pin(dut, spec)
        actual_width = signal_width(signal)
        if actual_width != spec.width:
            raise TracePortError(
                f"{spec.logical} ({spec.signal}) width mismatch: "
                f"expected={spec.width}, actual={actual_width}"
            )
        actual_code = int(getattr(signal, "mIOType", -1))
        actual_direction = _DIRECTION_NAMES.get(actual_code, f"unknown({actual_code})")
        if actual_direction != spec.direction:
            raise TracePortError(
                f"{spec.logical} ({spec.signal}) direction mismatch: "
                f"expected={spec.direction}, actual={actual_direction}"
            )
        ports[spec.signal] = signal

    exported = _exported_xdata_ports(dut)
    expected_signals = set(ports)
    extra = sorted(set(exported) - expected_signals)
    if extra:
        raise TracePortError(
            "unmapped exported XData port(s) present: " + ", ".join(extra)
        )
    return MappingProxyType(ports)


def _field(spec: PortSpec) -> Field:
    return Field(spec.signal, spec.width)


def _rob_block_schema(index: int) -> dict:
    return {
        "valid": _field(TRACE_PORT_CATALOG_BY_LOGICAL[f"rob.blocks[{index}].valid"]),
        "ftqIdx": _field(TRACE_PORT_CATALOG_BY_LOGICAL[f"rob.blocks[{index}].ftqIdx"]),
        "ftqOffset": _field(
            TRACE_PORT_CATALOG_BY_LOGICAL[f"rob.blocks[{index}].ftqOffset"]
        ),
        "itype": _field(TRACE_PORT_CATALOG_BY_LOGICAL[f"rob.blocks[{index}].itype"]),
        "iretire": _field(
            TRACE_PORT_CATALOG_BY_LOGICAL[f"rob.blocks[{index}].iretire"]
        ),
        "ilastsize": _field(
            TRACE_PORT_CATALOG_BY_LOGICAL[f"rob.blocks[{index}].ilastsize"]
        ),
    }


def _pc_mem_schema(index: int) -> dict:
    return {
        "valid": _field(TRACE_PORT_CATALOG_BY_LOGICAL[f"pcMem.blocks[{index}].valid"]),
        "ftqIdx": _field(
            TRACE_PORT_CATALOG_BY_LOGICAL[f"pcMem.blocks[{index}].ftqIdx"]
        ),
    }


def _encoder_schema(index: int) -> dict:
    return {
        "valid": _field(
            TRACE_PORT_CATALOG_BY_LOGICAL[f"encoder.blocks[{index}].valid"]
        ),
        "ftqOffset": _field(
            TRACE_PORT_CATALOG_BY_LOGICAL[f"encoder.blocks[{index}].ftqOffset"]
        ),
        "itype": _field(
            TRACE_PORT_CATALOG_BY_LOGICAL[f"encoder.blocks[{index}].itype"]
        ),
        "iretire": _field(
            TRACE_PORT_CATALOG_BY_LOGICAL[f"encoder.blocks[{index}].iretire"]
        ),
        "ilastsize": _field(
            TRACE_PORT_CATALOG_BY_LOGICAL[f"encoder.blocks[{index}].ilastsize"]
        ),
    }


TRACE_PORT_CATALOG_BY_LOGICAL = MappingProxyType(
    {spec.logical: spec for spec in TRACE_PORT_CATALOG}
)

INPUT_SCHEMA = MappingProxyType(
    {
        "clock": _field(TRACE_PORT_CATALOG_BY_LOGICAL["clock"]),
        "reset": _field(TRACE_PORT_CATALOG_BY_LOGICAL["reset"]),
        "encoder": {
            "enable": _field(TRACE_PORT_CATALOG_BY_LOGICAL["encoder.enable"]),
            "stall": _field(TRACE_PORT_CATALOG_BY_LOGICAL["encoder.stall"]),
        },
        "rob": {
            "blocks": tuple(_rob_block_schema(index) for index in range(8)),
        },
    }
)

OUTPUT_SCHEMA = MappingProxyType(
    {
        "pcMem": {
            "blocks": tuple(_pc_mem_schema(index) for index in range(3)),
        },
        "encoder": {
            "blocks": tuple(_encoder_schema(index) for index in range(3)),
        },
        "rob": {
            "commit": _field(TRACE_PORT_CATALOG_BY_LOGICAL["rob.commit"]),
        },
    }
)

# The driver owns encoder controls and ROB block pins only.  The clock is
# advanced by the Execution/backend and reset is driven by the environment's
# reset API, so neither is part of the one-cycle input driver bundle.
DRIVE_SCHEMA = MappingProxyType(
    {
        "encoder": INPUT_SCHEMA["encoder"],
        "rob": INPUT_SCHEMA["rob"],
    }
)


class PortOwnership:
    """Track the single driver and any observers of each physical pin."""

    def __init__(self, catalog=TRACE_PORT_CATALOG):
        _validate_catalog(catalog)
        self._catalog = {spec.logical: spec for spec in catalog}
        self._claims: dict[str, list[tuple[str, str]]] = {}

    def claim(self, logical: str, owner: str, access: str = "drive") -> None:
        """Claim a logical field for driving or observation.

        A physical pin may have only one driver; a second driver, including an
        alias claim, raises instead of silently winning.  Multiple observers are
        allowed.  Driving an output or observing an unknown field is rejected.
        """
        spec = self._catalog.get(logical)
        if spec is None:
            raise TracePortError(f"unknown logical port claim: {logical}")
        if access not in ("drive", "observe"):
            raise TracePortError(f"invalid access {access!r} for {logical}")
        if access == "drive" and spec.direction != "in":
            raise TracePortError(
                f"cannot drive {spec.direction} port {logical} ({spec.signal})"
            )
        claims = self._claims.setdefault(logical, [])
        if access == "drive":
            for previous_owner, previous_access in claims:
                if previous_access == "drive" and previous_owner != owner:
                    raise TracePortError(
                        "claim conflict on "
                        f"{logical} ({spec.signal}): already driven by "
                        f"{previous_owner}, cannot also be driven by {owner}"
                    )
        claims.append((owner, access))

    def driver_of(self, logical: str):
        for owner, access in self._claims.get(logical, ()):
            if access == "drive":
                return owner
        return None

    def claims_of(self, logical: str) -> tuple:
        return tuple(self._claims.get(logical, ()))

    def unclaimed(self, access: str = "drive") -> tuple:
        """Return logical ports that have no claim of the requested access."""
        missing = []
        for logical in self._catalog:
            if not any(kind == access for _, kind in self._claims.get(logical, ())):
                missing.append(logical)
        return tuple(missing)


@dataclass(frozen=True)
class TraceBundles:
    """Bound input/output transaction views plus the pin ownership registry."""

    inputs: Bundle
    outputs: Bundle
    ownership: PortOwnership
    ports: MappingProxyType


def build_trace_bundles(dut) -> TraceBundles:
    """Validate the real pin surface and bind the Trace transaction bundles."""
    ports = validate_trace_ports(dut)
    inputs = Bundle.bind(dut, INPUT_SCHEMA, path="trace.inputs")
    outputs = Bundle.bind(dut, OUTPUT_SCHEMA, path="trace.outputs")
    return TraceBundles(
        inputs=inputs,
        outputs=outputs,
        ownership=PortOwnership(),
        ports=ports,
    )


def build_drive_bundle(dut) -> Bundle:
    """Bind the pins driven by the environment's one-cycle input driver."""
    return Bundle.bind(dut, DRIVE_SCHEMA, path="trace.drive")


__all__ = [
    "IN",
    "OUT",
    "INOUT",
    "TracePortError",
    "PortSpec",
    "TRACE_PORT_CATALOG",
    "TRACE_PORT_CATALOG_BY_LOGICAL",
    "INPUT_SCHEMA",
    "OUTPUT_SCHEMA",
    "DRIVE_SCHEMA",
    "PortOwnership",
    "TraceBundles",
    "validate_trace_ports",
    "build_trace_bundles",
    "build_drive_bundle",
]
