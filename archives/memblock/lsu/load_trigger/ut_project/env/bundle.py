"""Toffee Bundle port map, direction/width checks and ownership for MemTrigger.

The real exported port surface of MemTrigger/MemTrigger.sv contains 39 leaf
ports: 38 combinational inputs and the single 4-bit output
tdataVec_io_toLoadStore_triggerAction.  The port table below is copied from the
design specification (ut_project/docs/spec/design/MemTrigger.md, section
"端口、方向与位宽") and checked against the live native DUT wrapper.

Missing ports, unexpected extra ports, width mismatches, wrong directions,
duplicate source bindings and duplicate driver claims are hard errors.  No
field is silently zero-filled and no exported interface is invented.  The
consumer-required triggerVaddr/triggerMask outputs are absent from this DUT
and remain an observation gap in the design spec; they are deliberately not
added here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field
from toffee.signals import signal_identity, signal_width

__all__ = [
    "BundleBindingError",
    "PortSpec",
    "PORT_SPECS",
    "INPUT_PORT_NAMES",
    "OUTPUT_PORT_NAMES",
    "FULL_SCHEMA",
    "INPUT_SCHEMA",
    "OUTPUT_SCHEMA",
    "MemTriggerPorts",
    "bind_memtrigger_ports",
    "idle_input_values",
    "leaf_source_map",
    "read_flat_ports",
]


class BundleBindingError(ValueError):
    """Raised when the real DUT port surface or ownership contract is violated."""


@dataclass(frozen=True)
class PortSpec:
    """One physical MemTrigger port leaf with its contract metadata."""

    source: str
    direction: str
    width: int
    channel: str
    owner: str


def _slot_specs(slot: int) -> tuple[PortSpec, ...]:
    prefix = f"tdataVec_io_fromCsrTrigger_tdataVec_{slot}_"
    channel = f"csr.tdataVec_{slot}"
    return (
        PortSpec(prefix + "matchType", "input", 2, channel, "input_driver"),
        PortSpec(prefix + "select", "input", 1, channel, "input_driver"),
        PortSpec(prefix + "timing", "input", 1, channel, "input_driver"),
        PortSpec(prefix + "action", "input", 4, channel, "input_driver"),
        PortSpec(prefix + "chain", "input", 1, channel, "input_driver"),
        PortSpec(prefix + "load", "input", 1, channel, "input_driver"),
        PortSpec(prefix + "tdata2", "input", 64, channel, "input_driver"),
    )


PORT_SPECS: tuple[PortSpec, ...] = (
    tuple(spec for slot in range(4) for spec in _slot_specs(slot))
    + tuple(
        PortSpec(
            f"tdataVec_io_fromCsrTrigger_tEnableVec_{slot}",
            "input",
            1,
            f"csr.tEnableVec_{slot}",
            "input_driver",
        )
        for slot in range(4)
    )
    + (
        PortSpec(
            "tdataVec_io_fromCsrTrigger_debugMode",
            "input",
            1,
            "csr",
            "input_driver",
        ),
        PortSpec(
            "tdataVec_io_fromCsrTrigger_triggerCanRaiseBpExp",
            "input",
            1,
            "csr",
            "input_driver",
        ),
        PortSpec(
            "tdataVec_io_fromLoadStore_vaddr",
            "input",
            50,
            "loadStore",
            "input_driver",
        ),
        PortSpec(
            "tdataVec_io_fromLoadStore_isVectorUnitStride",
            "input",
            1,
            "loadStore",
            "input_driver",
        ),
        PortSpec(
            "tdataVec_io_fromLoadStore_mask",
            "input",
            16,
            "loadStore",
            "input_driver",
        ),
        PortSpec(
            "tdataVec_io_isPrf",
            "input",
            1,
            "loadStore",
            "input_driver",
        ),
        PortSpec(
            "tdataVec_io_toLoadStore_triggerAction",
            "output",
            4,
            "toLoadStore",
            "observer",
        ),
    )
)

_SPEC_BY_SOURCE: Mapping[str, PortSpec] = {
    spec.source: spec for spec in PORT_SPECS
}
INPUT_PORT_NAMES: tuple[str, ...] = tuple(
    spec.source for spec in PORT_SPECS if spec.direction == "input"
)
OUTPUT_PORT_NAMES: tuple[str, ...] = tuple(
    spec.source for spec in PORT_SPECS if spec.direction == "output"
)


def _field(source: str) -> Field:
    try:
        spec = _SPEC_BY_SOURCE[source]
    except KeyError as error:
        raise BundleBindingError(
            f"bundle schema references undeclared port {source!r}"
        ) from error
    return Field(source, spec.width)


def _build_full_schema() -> dict[str, Any]:
    return {
        "csr": {
            "slots": tuple(
                {
                    "matchType": _field(
                        f"tdataVec_io_fromCsrTrigger_tdataVec_{slot}_matchType"
                    ),
                    "select": _field(
                        f"tdataVec_io_fromCsrTrigger_tdataVec_{slot}_select"
                    ),
                    "timing": _field(
                        f"tdataVec_io_fromCsrTrigger_tdataVec_{slot}_timing"
                    ),
                    "action": _field(
                        f"tdataVec_io_fromCsrTrigger_tdataVec_{slot}_action"
                    ),
                    "chain": _field(
                        f"tdataVec_io_fromCsrTrigger_tdataVec_{slot}_chain"
                    ),
                    "load": _field(
                        f"tdataVec_io_fromCsrTrigger_tdataVec_{slot}_load"
                    ),
                    "tdata2": _field(
                        f"tdataVec_io_fromCsrTrigger_tdataVec_{slot}_tdata2"
                    ),
                }
                for slot in range(4)
            ),
            "tEnableVec": tuple(
                _field(f"tdataVec_io_fromCsrTrigger_tEnableVec_{slot}")
                for slot in range(4)
            ),
            "debugMode": _field("tdataVec_io_fromCsrTrigger_debugMode"),
            "triggerCanRaiseBpExp": _field(
                "tdataVec_io_fromCsrTrigger_triggerCanRaiseBpExp"
            ),
        },
        "loadStore": {
            "vaddr": _field("tdataVec_io_fromLoadStore_vaddr"),
            "isVectorUnitStride": _field(
                "tdataVec_io_fromLoadStore_isVectorUnitStride"
            ),
            "mask": _field("tdataVec_io_fromLoadStore_mask"),
            "isPrf": _field("tdataVec_io_isPrf"),
        },
        "toLoadStore": {
            "triggerAction": _field(
                "tdataVec_io_toLoadStore_triggerAction"
            ),
        },
    }


FULL_SCHEMA: dict[str, Any] = _build_full_schema()
INPUT_SCHEMA: dict[str, Any] = {
    "csr": FULL_SCHEMA["csr"],
    "loadStore": FULL_SCHEMA["loadStore"],
}
OUTPUT_SCHEMA: dict[str, Any] = {
    "toLoadStore": FULL_SCHEMA["toLoadStore"],
}


def _iter_schema_fields(
    schema: Mapping[str, Any], prefix: str
) -> Iterable[tuple[str, Field]]:
    for name, value in schema.items():
        path = f"{prefix}.{name}"
        if isinstance(value, Field):
            yield path, value
        elif isinstance(value, Mapping):
            yield from _iter_schema_fields(value, path)
        elif isinstance(value, tuple):
            for index, child in enumerate(value):
                child_path = f"{path}[{index}]"
                if isinstance(child, Field):
                    yield child_path, child
                elif isinstance(child, Mapping):
                    yield from _iter_schema_fields(child, child_path)
                else:
                    raise BundleBindingError(
                        f"unsupported schema node at {child_path}"
                    )
        else:
            raise BundleBindingError(f"unsupported schema node at {path}")


def _is_signal_leaf(value: Any) -> bool:
    return (
        callable(getattr(value, "IsOutIO", None))
        and callable(getattr(value, "W", None))
        and hasattr(value, "value")
    )


def _actual_leaf_ports(dut: Any) -> dict[str, Any]:
    ports: dict[str, Any] = {}
    for name in dir(dut):
        if name.startswith("__"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:
            continue
        if _is_signal_leaf(value):
            ports[name] = value
    return ports


def _validate_direction(spec: PortSpec, signal: Any) -> None:
    is_out = bool(signal.IsOutIO())
    is_in_fn = getattr(signal, "IsInIO", None)
    is_in = bool(is_in_fn()) if callable(is_in_fn) else not is_out
    if is_out == is_in:
        raise BundleBindingError(
            f"port {spec.source!r} has ambiguous direction "
            f"(IsOutIO={is_out}, IsInIO={is_in})"
        )
    actual = "output" if is_out else "input"
    if actual != spec.direction:
        raise BundleBindingError(
            f"port {spec.source!r} direction mismatch: "
            f"contract={spec.direction}, actual={actual}"
        )


def _validate_width(spec: PortSpec, signal: Any) -> None:
    actual = signal_width(signal)
    if actual != spec.width:
        raise BundleBindingError(
            f"port {spec.source!r} width mismatch: "
            f"contract={spec.width}, actual={actual}"
        )


@dataclass(frozen=True)
class MemTriggerPorts:
    """Validated live Bundle views and ownership split of the real DUT ports."""

    full: Bundle
    inputs: Bundle
    outputs: Bundle
    specs: tuple[PortSpec, ...] = PORT_SPECS

    def input_leaves(self) -> tuple[tuple[str, Any], ...]:
        return tuple(self.inputs.leaves())

    def output_leaves(self) -> tuple[tuple[str, Any], ...]:
        return tuple(self.outputs.leaves())

    def input_signals(self) -> tuple[Any, ...]:
        return tuple(signal for _, signal in self.inputs.leaves())

    def output_signals(self) -> tuple[Any, ...]:
        return tuple(signal for _, signal in self.outputs.leaves())

    def input_names(self) -> tuple[str, ...]:
        return tuple(
            spec.source for spec in self.specs if spec.direction == "input"
        )

    def output_names(self) -> tuple[str, ...]:
        return tuple(
            spec.source for spec in self.specs if spec.direction == "output"
        )

    def snapshot(self) -> dict[str, Any]:
        return {
            "inputs": self.inputs.sample().as_dict(),
            "outputs": self.outputs.sample().as_dict(),
        }


def bind_memtrigger_ports(dut: Any) -> MemTriggerPorts:
    """Bind and validate all real MemTrigger ports through a Toffee Bundle.

    The validation is deliberately strict: the live DUT leaf set must equal
    the contract port table (no missing and no extra fields), every direction
    and width must match, every physical signal may appear only once, and the
    input/output ownership sets must be disjoint.
    """

    if dut is None:
        raise BundleBindingError("MemTrigger bundle requires a live native DUT")
    actual = _actual_leaf_ports(dut)
    expected = set(_SPEC_BY_SOURCE)
    missing = sorted(expected - set(actual))
    extra = sorted(set(actual) - expected)
    if missing:
        raise BundleBindingError(
            "missing real MemTrigger port(s) required by contract: "
            + ", ".join(missing)
        )
    if extra:
        raise BundleBindingError(
            "unexpected real MemTrigger port(s) outside contract: "
            + ", ".join(extra)
        )

    for spec in PORT_SPECS:
        signal = actual[spec.source]
        _validate_direction(spec, signal)
        _validate_width(spec, signal)

    try:
        full = Bundle.bind(dut, FULL_SCHEMA, path="memtrigger")
        inputs = Bundle.bind(dut, INPUT_SCHEMA, path="memtrigger.inputs")
        outputs = Bundle.bind(dut, OUTPUT_SCHEMA, path="memtrigger.outputs")
    except (AttributeError, ValueError, TypeError) as error:
        raise BundleBindingError(
            f"Bundle.bind rejected the real MemTrigger ports: {error}"
        ) from error

    expected_leaves = dict(_iter_schema_fields(FULL_SCHEMA, "memtrigger"))
    leaf_entries = list(full.leaves())
    if len(leaf_entries) != len(PORT_SPECS):
        raise BundleBindingError(
            f"bundle leaf count mismatch: contract={len(PORT_SPECS)}, "
            f"actual={len(leaf_entries)}"
        )

    seen_identity: dict[tuple[str, int], str] = {}
    for path, leaf in leaf_entries:
        field = expected_leaves.get(path)
        if field is None:
            raise BundleBindingError(f"unexpected bundle leaf path {path!r}")
        source = field.source
        identity = signal_identity(leaf)
        if identity in seen_identity:
            raise BundleBindingError(
                f"duplicate source binding: {seen_identity[identity]!r} and "
                f"{source!r} refer to the same physical DUT port"
            )
        seen_identity[identity] = source
        if identity != signal_identity(actual[source]):
            raise BundleBindingError(
                f"bundle leaf {path!r} resolved to a different physical "
                f"signal than {source!r}"
            )
        spec = _SPEC_BY_SOURCE[source]
        _validate_direction(spec, leaf)
        _validate_width(spec, leaf)

    missing_leaves = sorted(
        set(INPUT_PORT_NAMES + OUTPUT_PORT_NAMES)
        - set(seen_identity.values())
    )
    if missing_leaves:
        raise BundleBindingError(
            "bundle omits real ports: " + ", ".join(missing_leaves)
        )

    input_ids = {signal_identity(sig) for _, sig in inputs.leaves()}
    output_ids = {signal_identity(sig) for _, sig in outputs.leaves()}
    expected_input_ids = {
        signal_identity(actual[name]) for name in INPUT_PORT_NAMES
    }
    expected_output_ids = {
        signal_identity(actual[name]) for name in OUTPUT_PORT_NAMES
    }
    if input_ids != expected_input_ids:
        raise BundleBindingError(
            "input bundle does not cover exactly the contract input ports"
        )
    if output_ids != expected_output_ids:
        raise BundleBindingError(
            "output bundle does not cover exactly the contract output ports"
        )
    overlap = input_ids & output_ids
    if overlap:
        raise BundleBindingError(
            f"input/output ownership overlap on {len(overlap)} physical signal(s)"
        )

    return MemTriggerPorts(
        full=full, inputs=inputs, outputs=outputs, specs=PORT_SPECS
    )


_LEAF_SOURCE_MAP: dict[str, str] = {
    path: field.source
    for path, field in _iter_schema_fields(FULL_SCHEMA, "memtrigger")
}


def leaf_source_map() -> dict[str, str]:
    """Return the read-only mapping from Bundle leaf path to real port name."""

    return dict(_LEAF_SOURCE_MAP)


def read_flat_ports(ports: MemTriggerPorts) -> dict[str, int]:
    """Read every bound port leaf into an exact-name immutable value mapping."""

    values: dict[str, int] = {}
    for path, leaf in ports.full.leaves():
        source = _LEAF_SOURCE_MAP.get(path)
        if source is None:
            raise BundleBindingError(
                f"bundle leaf path {path!r} has no contract source"
            )
        values[source] = int(leaf.value)
    missing = sorted(set(_SPEC_BY_SOURCE) - set(values))
    if missing:
        raise BundleBindingError(
            "flat port snapshot is missing: " + ", ".join(missing)
        )
    return values


def idle_input_values() -> dict[str, Any]:
    """Return a complete zero input vector matching the input Bundle shape."""

    return {
        "csr": {
            "slots": tuple(
                {
                    "matchType": 0,
                    "select": 0,
                    "timing": 0,
                    "action": 0,
                    "chain": 0,
                    "load": 0,
                    "tdata2": 0,
                }
                for _ in range(4)
            ),
            "tEnableVec": (0, 0, 0, 0),
            "debugMode": 0,
            "triggerCanRaiseBpExp": 0,
        },
        "loadStore": {
            "vaddr": 0,
            "isVectorUnitStride": 0,
            "mask": 0,
            "isPrf": 0,
        },
    }

