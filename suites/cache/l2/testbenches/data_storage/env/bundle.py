"""Typed binding for the DataStorage Picker export."""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Iterable, Literal

from toffee import Bundle, Field


Direction = Literal["input", "output"]


@dataclass(frozen=True, slots=True)
class PortSpec:
    name: str
    direction: Direction
    width: int


_BASE_PORTS = (
    PortSpec("clock", "input", 1),
    PortSpec("reset", "input", 1),
    PortSpec("io_en", "input", 1),
    PortSpec("io_error", "output", 1),
    PortSpec("io_req_valid", "input", 1),
    PortSpec("io_req_bits_way", "input", 3),
    PortSpec("io_req_bits_set", "input", 10),
    PortSpec("io_req_bits_wen", "input", 1),
    PortSpec("io_rdata_data", "output", 512),
    PortSpec("io_wdata_data", "input", 512),
    PortSpec("boreChildrenBd_bore_array", "input", 6),
    PortSpec("boreChildrenBd_bore_all", "input", 1),
    PortSpec("boreChildrenBd_bore_req", "input", 1),
    PortSpec("boreChildrenBd_bore_ack", "output", 1),
    PortSpec("boreChildrenBd_bore_writeen", "input", 1),
    PortSpec("boreChildrenBd_bore_be", "input", 1),
    PortSpec("boreChildrenBd_bore_addr", "input", 13),
    PortSpec("boreChildrenBd_bore_indata", "input", 137),
    PortSpec("boreChildrenBd_bore_readen", "input", 1),
    PortSpec("boreChildrenBd_bore_addr_rd", "input", 13),
    PortSpec("boreChildrenBd_bore_outdata", "output", 137),
)

_SLICE_FIELDS = (
    ("ram_hold", 1),
    ("ram_bypass", 1),
    ("ram_bp_clken", 1),
    ("ram_aux_clk", 1),
    ("ram_aux_ckbp", 1),
    ("ram_mcp_hold", 1),
    ("cgen", 1),
)


def _slice_prefix(index: int) -> str:
    if index == 0:
        return "sigFromSrams_bore_"
    return f"sigFromSrams_bore_{index}_"


_slice_ports = tuple(
    PortSpec(f"{_slice_prefix(index)}{field}", "input", width)
    for index in range(8)
    for field, width in _SLICE_FIELDS
)

PORT_SPECS = MappingProxyType({
    spec.name: spec for spec in (*_BASE_PORTS, *_slice_ports)
})
_BUNDLE_SCHEMA = {
    name: Field(name, width=spec.width)
    for name, spec in PORT_SPECS.items()
}


class DataStorageBundle:
    """Bind every exported leaf and enforce input-only driver ownership."""

    def __init__(self, dut: object) -> None:
        expected_names = frozenset(PORT_SPECS)
        actual_names = frozenset(dut.GetXPort().GetKeys(raw_key=True))
        if actual_names != expected_names:
            missing = sorted(expected_names - actual_names)
            extra = sorted(actual_names - expected_names)
            raise ValueError(
                f"DataStorage export mismatch: missing={missing}, extra={extra}"
            )
        self._signals = Bundle.bind(dut, _BUNDLE_SCHEMA, path="DataStorage")
        self._claims: dict[str, tuple[str, ...]] = {}
        for name, spec in PORT_SPECS.items():
            signal = self._signals[name]
            actual_direction = (bool(signal.IsInIO()), bool(signal.IsOutIO()))
            expected_direction = (spec.direction == "input", spec.direction == "output")
            if actual_direction != expected_direction:
                raise ValueError(
                    f"DataStorage.{name} direction mismatch: "
                    f"expected={spec.direction}, actual={actual_direction}"
                )

    def __getitem__(self, name: str):
        try:
            PORT_SPECS[name]
        except KeyError as error:
            raise KeyError(f"unknown DataStorage port {name!r}") from error
        return self._signals[name]

    def snapshot_values(self) -> tuple[tuple[str, int], ...]:
        """Copy every exported pin value into a stable, ordered snapshot."""
        return tuple(
            (name, int(self._signals[name].value))
            for name in PORT_SPECS
        )

    def claim_inputs(self, owner: str, names: Iterable[str]) -> tuple[object, ...]:
        """Claim distinct input leaves for one driver owner."""
        if not owner:
            raise ValueError("driver owner must be non-empty")
        if owner in self._claims:
            raise ValueError(f"driver owner {owner!r} already has a claim")

        selected = tuple(names)
        if not selected:
            raise ValueError("driver claim must include at least one input")
        if len(set(selected)) != len(selected):
            raise ValueError(f"driver {owner!r} repeats a port in its claim")

        claimed = {
            port_name
            for port_names in self._claims.values()
            for port_name in port_names
        }
        for name in selected:
            try:
                spec = PORT_SPECS[name]
            except KeyError as error:
                raise KeyError(f"unknown DataStorage port {name!r}") from error
            if spec.direction != "input":
                raise ValueError(f"driver {owner!r} cannot claim output {name!r}")
            if name in claimed:
                raise ValueError(f"DataStorage input {name!r} is already claimed")

        self._claims[owner] = selected
        return tuple(self._signals[name] for name in selected)

    def release_inputs(self, owner: str) -> None:
        try:
            del self._claims[owner]
        except KeyError as error:
            raise KeyError(f"driver owner {owner!r} has no input claim") from error
