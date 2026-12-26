"""Port map, direction/width contract and unique leaf ownership for ICacheCtrlBuffer.

The schema follows ut_project/docs/spec/design/ICacheCtrlBuffer.md
("接口、配置与合法输入域") and the generated top ICacheCtrlBuffer.sv.
Every exported pin is bound exactly once through one Toffee Bundle.

Missing fields, unexpected extra pins, width/direction mismatches and aliased
signal leaves raise ValueError instead of being zero-filled or rebound
silently.  Fields that the generated top crops or binds to zero are not added
to the Bundle; they are recorded explicitly in OBSERVATION_LIMITS so tests and
checkers keep the open observation boundaries visible.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from toffee import Bundle, Field
from toffee.signals import signal_identity, signal_width

DIR_IN = "in"
DIR_OUT = "out"


@dataclass(frozen=True, slots=True)
class PortSpec:
    """Expected width and DUT-relative direction of one exported pin."""

    width: int
    direction: str

    def __post_init__(self) -> None:
        if not isinstance(self.width, int) or isinstance(self.width, bool) or self.width <= 0:
            raise ValueError(f"port width must be a positive integer: {self.width!r}")
        if self.direction not in (DIR_IN, DIR_OUT):
            raise ValueError(f"port direction must be {DIR_IN!r} or {DIR_OUT!r}: {self.direction!r}")


_PORT_SPECS = {
    "clock": PortSpec(1, DIR_IN),
    "reset": PortSpec(1, DIR_IN),
    # Upstream A producer -> DUT consumer.
    "auto_in_a_ready": PortSpec(1, DIR_OUT),
    "auto_in_a_valid": PortSpec(1, DIR_IN),
    "auto_in_a_bits_opcode": PortSpec(4, DIR_IN),
    "auto_in_a_bits_param": PortSpec(3, DIR_IN),
    "auto_in_a_bits_size": PortSpec(2, DIR_IN),
    "auto_in_a_bits_source": PortSpec(5, DIR_IN),
    "auto_in_a_bits_address": PortSpec(30, DIR_IN),
    "auto_in_a_bits_mask": PortSpec(8, DIR_IN),
    "auto_in_a_bits_data": PortSpec(64, DIR_IN),
    "auto_in_a_bits_corrupt": PortSpec(1, DIR_IN),
    # DUT A producer -> downstream A consumer.
    "auto_out_a_ready": PortSpec(1, DIR_IN),
    "auto_out_a_valid": PortSpec(1, DIR_OUT),
    "auto_out_a_bits_opcode": PortSpec(4, DIR_OUT),
    "auto_out_a_bits_size": PortSpec(2, DIR_OUT),
    "auto_out_a_bits_source": PortSpec(5, DIR_OUT),
    "auto_out_a_bits_address": PortSpec(30, DIR_OUT),
    "auto_out_a_bits_mask": PortSpec(8, DIR_OUT),
    "auto_out_a_bits_data": PortSpec(64, DIR_OUT),
    # Downstream D producer -> DUT consumer.
    "auto_out_d_ready": PortSpec(1, DIR_OUT),
    "auto_out_d_valid": PortSpec(1, DIR_IN),
    "auto_out_d_bits_opcode": PortSpec(4, DIR_IN),
    "auto_out_d_bits_size": PortSpec(2, DIR_IN),
    "auto_out_d_bits_source": PortSpec(5, DIR_IN),
    "auto_out_d_bits_data": PortSpec(64, DIR_IN),
    # DUT D producer -> upstream D consumer.
    "auto_in_d_ready": PortSpec(1, DIR_IN),
    "auto_in_d_valid": PortSpec(1, DIR_OUT),
    "auto_in_d_bits_opcode": PortSpec(4, DIR_OUT),
    "auto_in_d_bits_param": PortSpec(2, DIR_OUT),
    "auto_in_d_bits_size": PortSpec(2, DIR_OUT),
    "auto_in_d_bits_source": PortSpec(5, DIR_OUT),
    "auto_in_d_bits_sink": PortSpec(1, DIR_OUT),
    "auto_in_d_bits_denied": PortSpec(1, DIR_OUT),
    "auto_in_d_bits_data": PortSpec(64, DIR_OUT),
    "auto_in_d_bits_corrupt": PortSpec(1, DIR_OUT),
}

PORT_SPECS = MappingProxyType(_PORT_SPECS)

# The peer/testbench role over each DUT ReadyValid channel (Toffee Role terms):
# in_a and out_d are driven by the peer producer; out_a and in_d are consumed
# by the peer consumer.  Kept explicit so later ReadyValid bindings cannot
# silently swap channel ownership.
CHANNEL_ROLES = MappingProxyType(
    {
        "in_a": "producer",
        "out_a": "consumer",
        "in_d": "consumer",
        "out_d": "producer",
    }
)

_GROUP_TREE = {
    "clock": "clock",
    "reset": "reset",
    "in_a": {
        "valid": "auto_in_a_valid",
        "ready": "auto_in_a_ready",
        "bits": {
            "opcode": "auto_in_a_bits_opcode",
            "param": "auto_in_a_bits_param",
            "size": "auto_in_a_bits_size",
            "source": "auto_in_a_bits_source",
            "address": "auto_in_a_bits_address",
            "mask": "auto_in_a_bits_mask",
            "data": "auto_in_a_bits_data",
            "corrupt": "auto_in_a_bits_corrupt",
        },
    },
    "out_a": {
        "valid": "auto_out_a_valid",
        "ready": "auto_out_a_ready",
        "bits": {
            "opcode": "auto_out_a_bits_opcode",
            "size": "auto_out_a_bits_size",
            "source": "auto_out_a_bits_source",
            "address": "auto_out_a_bits_address",
            "mask": "auto_out_a_bits_mask",
            "data": "auto_out_a_bits_data",
        },
    },
    "in_d": {
        "valid": "auto_in_d_valid",
        "ready": "auto_in_d_ready",
        "bits": {
            "opcode": "auto_in_d_bits_opcode",
            "param": "auto_in_d_bits_param",
            "size": "auto_in_d_bits_size",
            "source": "auto_in_d_bits_source",
            "sink": "auto_in_d_bits_sink",
            "denied": "auto_in_d_bits_denied",
            "data": "auto_in_d_bits_data",
            "corrupt": "auto_in_d_bits_corrupt",
        },
    },
    "out_d": {
        "valid": "auto_out_d_valid",
        "ready": "auto_out_d_ready",
        "bits": {
            "opcode": "auto_out_d_bits_opcode",
            "size": "auto_out_d_bits_size",
            "source": "auto_out_d_bits_source",
            "data": "auto_out_d_bits_data",
        },
    },
}


def _flatten_tree(tree: Mapping[str, Any], prefix: str = "") -> dict[str, str]:
    leaves: dict[str, str] = {}
    for key, value in tree.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, Mapping):
            leaves.update(_flatten_tree(value, path))
        else:
            leaves[path] = value
    return leaves


GROUP_LEAF_SOURCES = MappingProxyType(_flatten_tree(_GROUP_TREE))
GROUP_PORT_NAMES = frozenset(GROUP_LEAF_SOURCES.values())

if len(GROUP_LEAF_SOURCES) != len(GROUP_PORT_NAMES):
    raise RuntimeError("Bundle group tree maps multiple field paths to one pin")
if GROUP_PORT_NAMES != frozenset(PORT_SPECS):
    raise RuntimeError("Bundle group tree and declared port contract diverge")

# Observation boundaries from design spec OBS-A-PARAM-CORRUPT / OBS-D-ZERO.
# These are facts about the exported port shape, not functional PASS credit.
OBSERVATION_LIMITS = MappingProxyType(
    {
        "OBS-A-PARAM-CORRUPT": MappingProxyType(
            {
                "exported": False,
                "internal_fields": MappingProxyType(
                    {"auto_out_a_bits_param": 3, "auto_out_a_bits_corrupt": 1}
                ),
                "basis": "open",
                "requirement": "REQ-FIELD-A-CROP",
                "next_action": (
                    "Ask the design/interface owner to confirm the A-channel crop; "
                    "no exported port may be invented or zero-filled."
                ),
            }
        ),
        "OBS-D-ZERO": MappingProxyType(
            {
                "exported": True,
                "zero_bound_fields": MappingProxyType(
                    {
                        "auto_in_d_bits_param": 2,
                        "auto_in_d_bits_sink": 1,
                        "auto_in_d_bits_denied": 1,
                        "auto_in_d_bits_corrupt": 1,
                    }
                ),
                "basis": "open",
                "requirement": "REQ-FIELD-D-ZERO",
                "next_action": (
                    "Ask the design/interface owner whether constant-zero D fields are "
                    "the intended interface cut; observe them without claiming non-zero semantics."
                ),
            }
        ),
    }
)

_CROPPED_A_OUT_FIELDS = ("auto_out_a_bits_param", "auto_out_a_bits_corrupt")
_CROPPED_D_IN_FIELDS = (
    "auto_out_d_bits_param",
    "auto_out_d_bits_sink",
    "auto_out_d_bits_denied",
    "auto_out_d_bits_corrupt",
)
_ZERO_BOUND_D_OUT_FIELDS = (
    "auto_in_d_bits_param",
    "auto_in_d_bits_sink",
    "auto_in_d_bits_denied",
    "auto_in_d_bits_corrupt",
)


def _looks_like_pin(value: Any) -> bool:
    return all(
        callable(getattr(value, name, None))
        for name in ("IsInIO", "IsOutIO", "IsBiIO", "W")
    )


def actual_port_names(dut: Any) -> tuple[str, ...]:
    """Return every exported xspcomm pin attribute visible on the DUT wrapper."""

    names = []
    for name in dir(dut):
        if name.startswith("__"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:
            continue
        if _looks_like_pin(value):
            names.append(name)
    return tuple(sorted(names))


def _signal_direction(signal: Any) -> str:
    if signal.IsBiIO():
        return "inout"
    if signal.IsInIO():
        return DIR_IN
    if signal.IsOutIO():
        return DIR_OUT
    return "unknown"


def _validate_specs_cover_tree(port_specs: Mapping[str, PortSpec]) -> None:
    if not isinstance(port_specs, Mapping):
        raise TypeError("port_specs must be a mapping of pin name to PortSpec")
    names = set(port_specs)
    missing = sorted(GROUP_PORT_NAMES - names)
    extra = sorted(names - GROUP_PORT_NAMES)
    if missing:
        raise ValueError(
            f"port contract omits required exported pins (no silent zero-fill): {missing}"
        )
    if extra:
        raise ValueError(f"port contract declares pins not mapped by the Bundle tree: {extra}")
    for name, spec in port_specs.items():
        if not isinstance(spec, PortSpec):
            raise TypeError(f"port contract entry {name!r} must be a PortSpec")


def validate_port_contract(
    dut: Any, port_specs: Mapping[str, PortSpec] | None = None
) -> dict[str, Any]:
    """Check completeness, width and direction against the real DUT pins."""

    specs = PORT_SPECS if port_specs is None else port_specs
    _validate_specs_cover_tree(specs)

    actual = set(actual_port_names(dut))
    expected = set(specs)
    missing_on_dut = sorted(expected - actual)
    if missing_on_dut:
        raise ValueError(
            "DUT is missing pins required by the port contract; review RTL/interface "
            f"before binding (no zero-fill): {missing_on_dut}"
        )
    undeclared = sorted(actual - expected)
    if undeclared:
        raise ValueError(
            "DUT exposes undeclared pins; update the observed port contract and "
            f"observation boundary before binding: {undeclared}"
        )

    signals: dict[str, Any] = {}
    for name in sorted(specs):
        spec = specs[name]
        try:
            signal = getattr(dut, name)
        except AttributeError as error:
            raise ValueError(f"required DUT pin is not available: {name}") from error
        width = signal_width(signal)
        if width != spec.width:
            raise ValueError(
                f"width mismatch for {name}: expected={spec.width}, actual={width}"
            )
        direction = _signal_direction(signal)
        if direction != spec.direction:
            raise ValueError(
                f"direction mismatch for {name}: expected={spec.direction}, actual={direction}"
            )
        signals[name] = signal
    return signals


def validate_observation_boundary(port_names: tuple[str, ...] | set[str] | None = None) -> None:
    """Fail if the exported shape crosses a recorded open observation boundary."""

    if port_names is None:
        actual = set(PORT_SPECS)
    else:
        actual = set(port_names)
    for name in _CROPPED_A_OUT_FIELDS + _CROPPED_D_IN_FIELDS:
        if name in actual:
            raise ValueError(
                f"observation boundary changed: {name} is now exported; revisit "
                "OBS-A-PARAM-CORRUPT / OBS-D-ZERO and open items O-2 before binding"
            )
    missing_zero = [name for name in _ZERO_BOUND_D_OUT_FIELDS if name not in actual]
    if missing_zero:
        raise ValueError(
            f"expected observable D zero-bound fields are missing: {sorted(missing_zero)}"
        )


def validate_unique_leaf_ownership(bundle: Bundle) -> dict[tuple[str, int], str]:
    """Reject any Bundle whose field paths alias the same physical signal leaf."""

    if not isinstance(bundle, Bundle):
        raise TypeError("validate_unique_leaf_ownership requires a Toffee Bundle")
    owners: dict[tuple[str, int], str] = {}
    for path, signal in bundle.leaves():
        identity = signal_identity(signal)
        previous = owners.get(identity)
        if previous is not None:
            raise ValueError(
                "duplicate signal ownership in Bundle: "
                f"{previous!r} and {path!r} bind the same physical leaf"
            )
        owners[identity] = path
    return owners


def _build_schema(
    specs: Mapping[str, PortSpec], tree: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    tree = _GROUP_TREE if tree is None else tree
    schema: dict[str, Any] = {}
    for key, value in tree.items():
        if isinstance(value, Mapping):
            schema[key] = _build_schema(specs, value)
        else:
            schema[key] = Field(value, width=specs[value].width)
    return schema


def _verify_bound_identities(bundle: Bundle, signals: Mapping[str, Any]) -> None:
    bound_paths: dict[tuple[str, int], str] = {}
    for path, signal in bundle.leaves():
        bound_paths[signal_identity(signal)] = path
    expected = {signal_identity(signal): name for name, signal in signals.items()}
    if set(bound_paths) != set(expected):
        missing = sorted(set(expected) - set(bound_paths))
        extra = sorted(set(bound_paths) - set(expected))
        raise ValueError(
            f"Bundle leaf coverage mismatch: missing={missing}, extra={extra}"
        )
    if len(bound_paths) != len(signals):
        raise ValueError(
            f"Bundle leaf count {len(bound_paths)} != exported pin count {len(signals)}"
        )


def bind_icache_ctrl_buffer_bundle(
    dut: Any,
    *,
    port_specs: Mapping[str, PortSpec] | None = None,
    path: str = "ICacheCtrlBufferBundle",
) -> Bundle:
    """Bind every real exported pin once through a Toffee Bundle.

    Raises ValueError/TypeError on missing fields, extra pins, width or
    direction mismatch, or duplicate ownership instead of silently padding.
    """

    specs = PORT_SPECS if port_specs is None else port_specs
    signals = validate_port_contract(dut, specs)
    validate_observation_boundary(actual_port_names(dut))
    schema = _build_schema(specs)
    bundle = Bundle.bind(dut, schema, path=path)
    validate_unique_leaf_ownership(bundle)
    _verify_bound_identities(bundle, signals)
    return bundle


__all__ = [
    "CHANNEL_ROLES",
    "DIR_IN",
    "DIR_OUT",
    "GROUP_LEAF_SOURCES",
    "GROUP_PORT_NAMES",
    "OBSERVATION_LIMITS",
    "PORT_SPECS",
    "PortSpec",
    "actual_port_names",
    "bind_icache_ctrl_buffer_bundle",
    "validate_observation_boundary",
    "validate_port_contract",
    "validate_unique_leaf_ownership",
]
