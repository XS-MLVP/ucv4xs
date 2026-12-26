"""Port bundle and ownership checks for EnterSbufferQueue.

The bundle binds the real exported ports of the generated
`DUTEnterSbufferQueue` package.  Every exported port is declared exactly once
with its direction and width; missing ports, unexpected extra ports, width or
direction mismatches, duplicate source bindings and ownership conflicts raise
an error instead of silently filling zeroes.

The generated RTL scalar pins are 1-bit signals.  xspcomm represents a scalar
1-bit `XData` with `W() == 0`; Toffee's `signal_width()` normalises that to
1 bit, which is the width checked here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field
from toffee.signals import signal_width


# Payload fields are shared by both input lanes and both output lanes.
ADDR_WIDTH = 48
VADDR_WIDTH = 50
DATA_WIDTH = 128
MASK_WIDTH = 16
WLINE_WIDTH = 1

# Only lane 0 of the input interface has a deqPtrMove credit input.  Lane 1
# credit is constant true in the RTL and that pin was removed by the generator.
CREDIT_WIDTH = 1
EMPTY_WIDTH = 1
READY_WIDTH = 1
VALID_WIDTH = 1

DIRECTION_INPUT = "input"
DIRECTION_OUTPUT = "output"


class PortBindingError(ValueError):
    """The real exported ports do not match the declared bundle contract."""


class PortOwnershipError(PortBindingError):
    """A port is claimed more than once or claimed by the wrong owner."""


@dataclass(frozen=True)
class PortSpec:
    """Declaration of one logical bundle field and its real physical port."""

    source: str
    width: int
    direction: str
    owner: str


def _payload_fields(port_prefix: str) -> dict[str, Field]:
    """Bind one 5-field payload channel to its real exported port names."""
    return {
        "addr": Field(f"{port_prefix}_bits_addr", ADDR_WIDTH),
        "wline": Field(f"{port_prefix}_bits_wline", WLINE_WIDTH),
        "vaddr": Field(f"{port_prefix}_bits_vaddr", VADDR_WIDTH),
        "data": Field(f"{port_prefix}_bits_data", DATA_WIDTH),
        "mask": Field(f"{port_prefix}_bits_mask", MASK_WIDTH),
    }


def _payload_specs(port_prefix: str, direction: str, owner: str) -> dict[str, PortSpec]:
    return {
        "addr": PortSpec(f"{port_prefix}_bits_addr", ADDR_WIDTH, direction, owner),
        "wline": PortSpec(f"{port_prefix}_bits_wline", WLINE_WIDTH, direction, owner),
        "vaddr": PortSpec(f"{port_prefix}_bits_vaddr", VADDR_WIDTH, direction, owner),
        "data": PortSpec(f"{port_prefix}_bits_data", DATA_WIDTH, direction, owner),
        "mask": PortSpec(f"{port_prefix}_bits_mask", MASK_WIDTH, direction, owner),
    }


def _input_lane_schema(lane: int) -> dict[str, Any]:
    prefix = f"io_fromDeqModule_{lane}"
    schema: dict[str, Any] = {
        "ready": Field(f"{prefix}_ready", READY_WIDTH),
        "valid": Field(f"{prefix}_valid", VALID_WIDTH),
        "bits": _payload_fields(prefix),
    }
    if lane == 0:
        schema["bits"]["deqPtrMove"] = Field(
            f"{prefix}_bits_deqPtrMove", CREDIT_WIDTH
        )
    return schema


def _input_lane_specs(lane: int) -> dict[str, Any]:
    prefix = f"io_fromDeqModule_{lane}"
    specs: dict[str, Any] = {
        "ready": PortSpec(
            f"{prefix}_ready", READY_WIDTH, DIRECTION_OUTPUT, "monitor"
        ),
        "valid": PortSpec(
            f"{prefix}_valid", VALID_WIDTH, DIRECTION_INPUT, "input_driver"
        ),
        "bits": _payload_specs(prefix, DIRECTION_INPUT, "input_driver"),
    }
    if lane == 0:
        specs["bits"]["deqPtrMove"] = PortSpec(
            f"{prefix}_bits_deqPtrMove",
            CREDIT_WIDTH,
            DIRECTION_INPUT,
            "input_driver",
        )
    return specs


def _output_lane_schema(lane: int) -> dict[str, Any]:
    prefix = f"io_toSbuffer_req_{lane}"
    return {
        "ready": Field(f"{prefix}_ready", READY_WIDTH),
        "valid": Field(f"{prefix}_valid", VALID_WIDTH),
        "bits": _payload_fields(prefix),
    }


def _output_lane_specs(lane: int) -> dict[str, Any]:
    prefix = f"io_toSbuffer_req_{lane}"
    return {
        "ready": PortSpec(
            f"{prefix}_ready", READY_WIDTH, DIRECTION_INPUT, "sink_ready_driver"
        ),
        "valid": PortSpec(
            f"{prefix}_valid", VALID_WIDTH, DIRECTION_OUTPUT, "monitor"
        ),
        "bits": _payload_specs(prefix, DIRECTION_OUTPUT, "monitor"),
    }


def build_schema() -> dict[str, Any]:
    """Build the complete nested Bundle schema for the real DUT ports."""
    return {
        "clock": Field("clock", 1),
        "reset": Field("reset", 1),
        "from_deq0": _input_lane_schema(0),
        "from_deq1": _input_lane_schema(1),
        "to_sbuffer0": _output_lane_schema(0),
        "to_sbuffer1": _output_lane_schema(1),
        "deq_ptr_move_0": Field("io_deqPtrMove_0", 1),
        "deq_ptr_move_1": Field("io_deqPtrMove_1", 1),
        "empty": Field("io_empty", EMPTY_WIDTH),
    }


def build_specs() -> dict[str, Any]:
    """Build the matching direction/width/owner declaration tree."""
    return {
        "clock": PortSpec("clock", 1, DIRECTION_INPUT, "execution"),
        "reset": PortSpec("reset", 1, DIRECTION_INPUT, "reset"),
        "from_deq0": _input_lane_specs(0),
        "from_deq1": _input_lane_specs(1),
        "to_sbuffer0": _output_lane_specs(0),
        "to_sbuffer1": _output_lane_specs(1),
        "deq_ptr_move_0": PortSpec(
            "io_deqPtrMove_0", 1, DIRECTION_OUTPUT, "monitor"
        ),
        "deq_ptr_move_1": PortSpec(
            "io_deqPtrMove_1", 1, DIRECTION_OUTPUT, "monitor"
        ),
        "empty": PortSpec("io_empty", EMPTY_WIDTH, DIRECTION_OUTPUT, "monitor"),
    }


def _is_spec_tree(value: Any) -> bool:
    return isinstance(value, Mapping)


def _iter_specs(
    tree: Mapping[str, Any], prefix: tuple[str, ...] = ()
) -> Iterable[tuple[tuple[str, ...], PortSpec]]:
    for key, value in tree.items():
        path = prefix + (key,)
        if _is_spec_tree(value):
            yield from _iter_specs(value, path)
        else:
            if not isinstance(value, PortSpec):
                raise PortBindingError(f"{'.'.join(path)} is not a PortSpec")
            yield path, value


def _iter_schema_fields(
    tree: Mapping[str, Any], prefix: tuple[str, ...] = ()
) -> Iterable[tuple[tuple[str, ...], Field]]:
    for key, value in tree.items():
        path = prefix + (key,)
        if _is_schema_tree(value):
            yield from _iter_schema_fields(value, path)
        else:
            if not isinstance(value, Field):
                raise PortBindingError(f"{'.'.join(path)} is not a Field")
            yield path, value


def _is_schema_tree(value: Any) -> bool:
    return isinstance(value, Mapping)


def _get_path(bound: Any, path: tuple[str, ...]) -> Any:
    node = bound
    for part in path:
        node = node[part]
    return node


def _exported_pin_names(dut: Any) -> set[str]:
    """Return every real pin attribute exported by the generated DUT."""
    try:
        pin_type = type(dut.clock)
    except AttributeError as error:
        raise PortBindingError("DUT does not expose the required clock pin") from error
    return {
        name
        for name, value in vars(dut).items()
        if isinstance(value, pin_type)
    }


def _check_declared_ports(
    schema: Mapping[str, Any], specs: Mapping[str, Any], dut: Any
) -> dict[tuple[str, ...], PortSpec]:
    schema_fields = dict(_iter_schema_fields(schema))
    spec_leaves = dict(_iter_specs(specs))
    if set(schema_fields) != set(spec_leaves):
        missing = sorted(".".join(p) for p in set(schema_fields) ^ set(spec_leaves))
        raise PortBindingError(f"schema/spec field mismatch: {missing}")

    # Duplicate source bindings are a hard error (they indicate double
    # ownership or a copy/paste alias); never collapse them silently.
    by_source: dict[str, list[tuple[str, ...]]] = {}
    for path, spec in spec_leaves.items():
        by_source.setdefault(spec.source, []).append(path)
    duplicates = {src: paths for src, paths in by_source.items() if len(paths) > 1}
    if duplicates:
        detail = ", ".join(
            f"{src} <- {[ '.'.join(p) for p in paths ]}"
            for src, paths in sorted(duplicates.items())
        )
        raise PortOwnershipError(f"duplicate physical port bindings: {detail}")

    declared = set(by_source)
    exported = _exported_pin_names(dut)
    missing = sorted(declared - exported)
    extra = sorted(exported - declared)
    if missing:
        raise PortBindingError(f"declared ports missing from DUT: {missing}")
    if extra:
        raise PortBindingError(f"unclaimed exported DUT ports: {extra}")

    # One owner per physical port; assigning two owners to the same port is a
    # claim conflict even if the binding names differ.
    owners_by_source: dict[str, set[str]] = {}
    for spec in spec_leaves.values():
        owners_by_source.setdefault(spec.source, set()).add(spec.owner)
    conflicts = {
        src: sorted(owners)
        for src, owners in owners_by_source.items()
        if len(owners) != 1
    }
    if conflicts:
        raise PortOwnershipError(f"port ownership conflict: {conflicts}")

    # Inputs may only be owned by their driver/reset/execution roles; outputs
    # are observation-only and must never be assigned to a driving role.
    for path, spec in spec_leaves.items():
        logical = ".".join(path)
        if spec.direction == DIRECTION_OUTPUT and spec.owner not in {"monitor"}:
            raise PortOwnershipError(
                f"output port {logical} ({spec.source}) cannot be owned by "
                f"driving role {spec.owner!r}"
            )
        if spec.direction == DIRECTION_INPUT and spec.owner == "monitor":
            raise PortOwnershipError(
                f"input port {logical} ({spec.source}) needs an explicit driver owner"
            )
    return spec_leaves


class EnterSbufferPorts:
    """Bound live Bundle plus the metadata used by drivers and monitors."""

    def __init__(self, bundle: Bundle, specs: Mapping[tuple[str, ...], PortSpec]):
        self.bundle = bundle
        self._specs = dict(specs)

    @property
    def specs(self) -> Mapping[tuple[str, ...], PortSpec]:
        return self._specs

    def signals_for_owner(self, owner: str) -> tuple[Any, ...]:
        """Return bound signals owned by one role in deterministic order."""
        result = []
        for path in sorted(self._specs):
            spec = self._specs[path]
            if spec.owner == owner:
                result.append(_get_path(self.bundle, path))
        return tuple(result)

    def sources_for_owner(self, owner: str) -> tuple[str, ...]:
        return tuple(
            self._specs[path].source
            for path in sorted(self._specs)
            if self._specs[path].owner == owner
        )

    def owners(self) -> tuple[str, ...]:
        return tuple(sorted({spec.owner for spec in self._specs.values()}))

    @property
    def clock(self) -> Any:
        return self.bundle.clock

    @property
    def reset(self) -> Any:
        return self.bundle.reset

    @property
    def inputs(self) -> tuple[Any, Any]:
        return self.bundle.from_deq0, self.bundle.from_deq1

    @property
    def outputs(self) -> tuple[Any, Any]:
        return self.bundle.to_sbuffer0, self.bundle.to_sbuffer1

    @property
    def deq_ptr_move(self) -> tuple[Any, Any]:
        return self.bundle.deq_ptr_move_0, self.bundle.deq_ptr_move_1

    @property
    def empty(self) -> Any:
        return self.bundle.empty


def bind_dut_ports(dut: Any) -> EnterSbufferPorts:
    """Bind and validate every real exported EnterSbufferQueue port.

    Raises :class:`PortBindingError` (or its `PortOwnershipError` subclass)
    when the exported port set, direction, width or ownership does not match
    the declared contract.
    """
    schema = build_schema()
    specs = build_specs()
    leaves = _check_declared_ports(schema, specs, dut)
    bundle = Bundle.bind(dut, schema, path="entersbufferqueue")
    for path, spec in leaves.items():
        signal = _get_path(bundle, path)
        logical = ".".join(path)
        actual_width = signal_width(signal)
        if actual_width != spec.width:
            raise PortBindingError(
                f"{logical} ({spec.source}) width mismatch: "
                f"declared={spec.width}, actual={actual_width}"
            )
        is_out = getattr(signal, "IsOutIO", None)
        if not callable(is_out):
            raise PortBindingError(
                f"{logical} ({spec.source}) has no direction metadata"
            )
        actual_direction = DIRECTION_OUTPUT if bool(is_out()) else DIRECTION_INPUT
        if actual_direction != spec.direction:
            raise PortBindingError(
                f"{logical} ({spec.source}) direction mismatch: "
                f"declared={spec.direction}, actual={actual_direction}"
            )
    return EnterSbufferPorts(bundle, leaves)


__all__ = [
    "ADDR_WIDTH",
    "DATA_WIDTH",
    "DIRECTION_INPUT",
    "DIRECTION_OUTPUT",
    "EnterSbufferPorts",
    "MASK_WIDTH",
    "PortBindingError",
    "PortOwnershipError",
    "PortSpec",
    "VADDR_WIDTH",
    "WLINE_WIDTH",
    "bind_dut_ports",
    "build_schema",
    "build_specs",
]
