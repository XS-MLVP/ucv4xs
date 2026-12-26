"""LLPTW verification environment: real-port binding, channel wrapper, API.

The binding is driven by the Picker port metadata shipped with the native DUT
package (``dut.xcfg.Metadata("ports")``).  Widths and directions are read from
that metadata and cross-checked against the actual ``XData`` objects exported by
the package; no spec width is baked into the wrapper, so a package that restores
a wider/narrower port is accepted through the same path.

Public transaction API (tests never drive physical pins or call Step)::

    await env.reset()
    env.offer_entry(request)          # offered only, not yet accepted
    accepted = await env.wait_accepted(timeout_cycles=...)
    response = await env.wait_response(timeout_cycles=...)
    summary = await env.finish(timeout_cycles=..., observe_cycles=...)

``submit_entry`` is the shorthand ``offer_entry`` followed by
``wait_accepted``; ``receive_result`` is the result response wait.  An accepted
record carries ``kind == "accepted"`` and the allocated slot; a response record
carries ``kind == "response"``, the full-precision specification ``expected``,
this binding's actual ``sampled_widths`` and any ``missing_bits``.  ``finish``
drains bounded cycles, checks outstanding slot obligations and returns
``kind == "finished"``.  ``EntryRequest`` rejects unknown fields, a missing
required ``vpn`` and out-of-range or ill-typed values at construction time.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable, Mapping

from toffee import Bundle, Field


SCALAR_WIDTH = 1


@dataclass(frozen=True)
class PortInfo:
    """One flattened top-level port derived from Picker metadata."""

    name: str
    direction: str
    width: int
    low: int
    high: int
    owner: str = "env"

    @property
    def is_input(self) -> bool:
        return self.direction == "input"

    @property
    def is_output(self) -> bool:
        return self.direction == "output"


def _looks_like_xdata(value: Any) -> bool:
    return all(
        hasattr(value, attr)
        for attr in ("mWidth", "mIOType", "IsInIO", "IsOutIO", "BindNativeData")
    )


def _metadata_width(node: Mapping[str, Any]) -> tuple[int, int, int]:
    high = int(node.get("High", 0))
    low = int(node.get("Low", 0))
    if high < low:
        # Picker encodes 1-bit scalar ports as High=-1, Low=0.
        return SCALAR_WIDTH, low, high
    return high - low + 1, low, high


def flatten_port_metadata(tree: Mapping[str, Any]) -> dict[str, PortInfo]:
    """Flatten Picker's nested port metadata into full Verilog port names."""
    ports: dict[str, PortInfo] = {}

    def walk(node: Mapping[str, Any], prefix: tuple[str, ...]) -> None:
        for key, value in node.items():
            path = prefix + (str(key),)
            if not isinstance(value, Mapping):
                raise ValueError(f"invalid port metadata node at {'.'.join(path)}: {value!r}")
            if "Pin" in value:
                name = "_".join(path)
                direction = value.get("Pin")
                if direction not in ("input", "output"):
                    raise ValueError(f"port {name} has invalid direction {direction!r}")
                width, low, high = _metadata_width(value)
                if name in ports:
                    raise ValueError(f"duplicate metadata port {name}")
                ports[name] = PortInfo(
                    name=name,
                    direction=direction,
                    width=width,
                    low=low,
                    high=high,
                )
            else:
                walk(value, path)

    walk(tree, ())
    if not ports:
        raise ValueError("port metadata is empty")
    return ports


def _actual_port_width(pin: Any) -> int:
    raw = int(pin.mWidth)
    return raw if raw > 0 else SCALAR_WIDTH


def load_port_catalog(dut: Any) -> dict[str, PortInfo]:
    """Read metadata and verify every port exists with matching direction/width."""
    raw = dut.xcfg.Metadata("ports")
    if not isinstance(raw, str) or not raw:
        raise ValueError("native package does not expose Picker port metadata")
    metadata = flatten_port_metadata(json.loads(raw))

    exported = {
        name: value for name, value in vars(dut).items() if _looks_like_xdata(value)
    }
    missing = sorted(set(metadata) - set(exported))
    extra = sorted(set(exported) - set(metadata))
    if missing:
        raise ValueError(f"ports declared in metadata but missing from DUT: {missing}")
    if extra:
        raise ValueError(f"DUT ports missing from metadata: {extra}")

    catalog: dict[str, PortInfo] = {}
    for name, info in metadata.items():
        pin = exported[name]
        is_in = bool(pin.IsInIO())
        is_out = bool(pin.IsOutIO())
        if info.direction == "input":
            if not is_in or is_out:
                raise ValueError(
                    f"direction mismatch for {name}: metadata=input "
                    f"actual=in:{is_in} out:{is_out}"
                )
        else:
            if not is_out or is_in:
                raise ValueError(
                    f"direction mismatch for {name}: metadata=output "
                    f"actual=in:{is_in} out:{is_out}"
                )
        actual_width = _actual_port_width(pin)
        if actual_width != info.width:
            raise ValueError(
                f"width mismatch for {name}: metadata={info.width} actual={actual_width}"
            )
        owner = "backend" if name == "clock" else info.owner
        catalog[name] = PortInfo(
            name=info.name,
            direction=info.direction,
            width=info.width,
            low=info.low,
            high=info.high,
            owner=owner,
        )
    return catalog


INPUT_CHANNELS: dict[str, tuple[str, ...]] = {
    "backend_clock": ("clock",),
    "reset": ("reset",),
    "config": (
        "io_sfence_valid",
        "io_csr_satp_changed",
        "io_csr_vsatp_changed",
        "io_csr_hgatp_mode",
        "io_csr_hgatp_changed",
        "io_csr_mbmc_BME",
        "io_csr_mbmc_CMODE",
        "io_csr_priv_virtChanged",
        "io_csr_mPBMTE",
        "io_csr_hPBMTE",
    ),
    "entry": (
        "io_in_valid",
        "io_in_bits_req_info_vpn",
        "io_in_bits_req_info_s2xlate",
        "io_in_bits_req_info_source",
        "io_in_bits_ppn",
        "io_in_bits_bitmapCheck_jmp_bitmap_check",
        "io_in_bits_bitmapCheck_ptes_0",
        "io_in_bits_bitmapCheck_ptes_1",
        "io_in_bits_bitmapCheck_ptes_2",
        "io_in_bits_bitmapCheck_ptes_3",
        "io_in_bits_bitmapCheck_ptes_4",
        "io_in_bits_bitmapCheck_ptes_5",
        "io_in_bits_bitmapCheck_ptes_6",
        "io_in_bits_bitmapCheck_ptes_7",
        "io_in_bits_bitmapCheck_cfs_0",
        "io_in_bits_bitmapCheck_cfs_1",
        "io_in_bits_bitmapCheck_cfs_2",
        "io_in_bits_bitmapCheck_cfs_3",
        "io_in_bits_bitmapCheck_cfs_4",
        "io_in_bits_bitmapCheck_cfs_5",
        "io_in_bits_bitmapCheck_cfs_6",
        "io_in_bits_bitmapCheck_cfs_7",
        "io_in_bits_bitmapCheck_hitway",
    ),
    "out_ready": ("io_out_ready",),
    "mem": (
        "io_mem_req_ready",
        "io_mem_resp_valid",
        "io_mem_resp_bits_id",
        "io_mem_resp_bits_value",
        "io_mem_req_mask_0",
        "io_mem_req_mask_1",
        "io_mem_req_mask_2",
        "io_mem_req_mask_3",
        "io_mem_req_mask_4",
        "io_mem_req_mask_5",
        "io_mem_flush_latch_0",
        "io_mem_flush_latch_1",
        "io_mem_flush_latch_2",
        "io_mem_flush_latch_3",
        "io_mem_flush_latch_4",
        "io_mem_flush_latch_5",
    ),
    "cache_ready": ("io_cache_ready",),
    "pmp_resp": (
        "io_pmp_0_resp_ld",
        "io_pmp_0_resp_mmio",
        "io_pmp_1_resp_ld",
        "io_pmp_1_resp_mmio",
    ),
    "hptw": (
        "io_hptw_req_ready",
        "io_hptw_resp_valid",
        "io_hptw_resp_bits_id",
        "io_hptw_resp_bits_h_resp_entry_tag",
        "io_hptw_resp_bits_h_resp_entry_vmid",
        "io_hptw_resp_bits_h_resp_entry_n",
        "io_hptw_resp_bits_h_resp_entry_pbmt",
        "io_hptw_resp_bits_h_resp_entry_ppn",
        "io_hptw_resp_bits_h_resp_entry_perm_d",
        "io_hptw_resp_bits_h_resp_entry_perm_a",
        "io_hptw_resp_bits_h_resp_entry_perm_x",
        "io_hptw_resp_bits_h_resp_entry_perm_w",
        "io_hptw_resp_bits_h_resp_entry_perm_r",
        "io_hptw_resp_bits_h_resp_entry_level",
        "io_hptw_resp_bits_h_resp_gpf",
        "io_hptw_resp_bits_h_resp_gaf",
    ),
    "bitmap": (
        "io_bitmap_req_ready",
        "io_bitmap_resp_valid",
        "io_bitmap_resp_bits_cf",
        "io_bitmap_resp_bits_cfs_0",
        "io_bitmap_resp_bits_cfs_1",
        "io_bitmap_resp_bits_cfs_2",
        "io_bitmap_resp_bits_cfs_3",
        "io_bitmap_resp_bits_cfs_4",
        "io_bitmap_resp_bits_cfs_5",
        "io_bitmap_resp_bits_cfs_6",
        "io_bitmap_resp_bits_cfs_7",
        "io_bitmap_resp_bits_id",
    ),
    "l0_way": ("io_l0_way_info",),
}

OUTPUT_CHANNELS: dict[str, tuple[str, ...]] = {
    "entry_ready": ("io_in_ready",),
    "result": (
        "io_out_valid",
        "io_out_bits_req_info_vpn",
        "io_out_bits_req_info_s2xlate",
        "io_out_bits_req_info_source",
        "io_out_bits_id",
        "io_out_bits_h_resp_entry_tag",
        "io_out_bits_h_resp_entry_vmid",
        "io_out_bits_h_resp_entry_n",
        "io_out_bits_h_resp_entry_pbmt",
        "io_out_bits_h_resp_entry_ppn",
        "io_out_bits_h_resp_entry_perm_d",
        "io_out_bits_h_resp_entry_perm_a",
        "io_out_bits_h_resp_entry_perm_x",
        "io_out_bits_h_resp_entry_perm_w",
        "io_out_bits_h_resp_entry_perm_r",
        "io_out_bits_h_resp_entry_level",
        "io_out_bits_h_resp_gpf",
        "io_out_bits_h_resp_gaf",
        "io_out_bits_first_s2xlate_fault",
        "io_out_bits_af",
        "io_out_bits_bitmapCheck_jmp_bitmap_check",
        "io_out_bits_bitmapCheck_ptes_0",
        "io_out_bits_bitmapCheck_ptes_1",
        "io_out_bits_bitmapCheck_ptes_2",
        "io_out_bits_bitmapCheck_ptes_3",
        "io_out_bits_bitmapCheck_ptes_4",
        "io_out_bits_bitmapCheck_ptes_5",
        "io_out_bits_bitmapCheck_ptes_6",
        "io_out_bits_bitmapCheck_ptes_7",
        "io_out_bits_bitmapCheck_cfs_0",
        "io_out_bits_bitmapCheck_cfs_1",
        "io_out_bits_bitmapCheck_cfs_2",
        "io_out_bits_bitmapCheck_cfs_3",
        "io_out_bits_bitmapCheck_cfs_4",
        "io_out_bits_bitmapCheck_cfs_5",
        "io_out_bits_bitmapCheck_cfs_6",
        "io_out_bits_bitmapCheck_cfs_7",
    ),
    "mem": (
        "io_mem_req_valid",
        "io_mem_req_bits_addr",
        "io_mem_req_bits_id",
        "io_mem_enq_ptr",
        "io_mem_buffer_it_0",
        "io_mem_buffer_it_1",
        "io_mem_buffer_it_2",
        "io_mem_buffer_it_3",
        "io_mem_buffer_it_4",
        "io_mem_buffer_it_5",
        "io_mem_refill_vpn",
        "io_mem_refill_s2xlate",
        "io_mem_refill_source",
    ),
    "cache": (
        "io_cache_valid",
        "io_cache_bits_vpn",
        "io_cache_bits_s2xlate",
        "io_cache_bits_source",
    ),
    "pmp": ("io_pmp_0_req_bits_addr", "io_pmp_1_req_bits_addr"),
    "hptw": (
        "io_hptw_req_valid",
        "io_hptw_req_bits_source",
        "io_hptw_req_bits_id",
        "io_hptw_req_bits_gvpn",
    ),
    "bitmap": (
        "io_bitmap_req_valid",
        "io_bitmap_req_bits_bmppn",
        "io_bitmap_req_bits_id",
        "io_bitmap_req_bits_vpn",
        "io_bitmap_req_bits_way_info",
        "io_bitmap_req_bits_s2xlate",
        "io_bitmap_req_bits_n",
        "io_bitmap_resp_ready",
    ),
    "perf": (
        "io_perf_0_value",
        "io_perf_1_value",
        "io_perf_2_value",
        "io_perf_3_value",
    ),
}


def _validate_channel_maps(catalog: Mapping[str, PortInfo]) -> None:
    declared_inputs = [name for names in INPUT_CHANNELS.values() for name in names]
    declared_outputs = [name for names in OUTPUT_CHANNELS.values() for name in names]
    for label, declared in (("input", declared_inputs), ("output", declared_outputs)):
        if len(declared) != len(set(declared)):
            raise ValueError(f"duplicate port in {label} channel map")
    input_set = set(declared_inputs)
    output_set = set(declared_outputs)
    if input_set & output_set:
        raise ValueError(f"drive conflict: ports in both input and output maps: {sorted(input_set & output_set)}")
    actual_inputs = {name for name, info in catalog.items() if info.is_input}
    actual_outputs = {name for name, info in catalog.items() if info.is_output}
    missing_inputs = sorted(actual_inputs - input_set)
    extra_inputs = sorted(input_set - actual_inputs)
    missing_outputs = sorted(actual_outputs - output_set)
    extra_outputs = sorted(output_set - actual_outputs)
    if missing_inputs or extra_inputs or missing_outputs or extra_outputs:
        raise ValueError(
            "channel map does not match DUT ports: "
            f"missing_inputs={missing_inputs} extra_inputs={extra_inputs} "
            f"missing_outputs={missing_outputs} extra_outputs={extra_outputs}"
        )


class LLPTWPorts:
    """Bind every LLPTW port once and expose per-channel wrappers."""

    def __init__(self, dut: Any):
        self.dut = dut
        self.catalog = load_port_catalog(dut)
        _validate_channel_maps(self.catalog)
        self._input_state: dict[str, dict[str, int]] = {}
        self._output_schema = {
            name: Field(name, width=info.width)
            for name, info in self.catalog.items()
            if info.is_output
        }
        self._input_schema = {
            name: Field(name, width=info.width)
            for name, info in self.catalog.items()
            if info.is_input
        }
        self.inputs = Bundle.bind(dut, self._input_schema)
        self.outputs = Bundle.bind(dut, self._output_schema)
        self.input_channels: dict[str, Bundle] = {}
        self.output_channels: dict[str, Bundle] = {}
        for channel, names in INPUT_CHANNELS.items():
            schema = {name: self._input_schema[name] for name in names}
            self.input_channels[channel] = Bundle.bind(dut, schema)
            self._input_state[channel] = {name: 0 for name in names}
            if channel != "backend_clock":
                for pin in self.input_channels[channel].values():
                    pin.AsImmWrite()
        for channel, names in OUTPUT_CHANNELS.items():
            schema = {name: self._output_schema[name] for name in names}
            self.output_channels[channel] = Bundle.bind(dut, schema)

    @property
    def input_names(self) -> tuple[str, ...]:
        return tuple(name for name, info in self.catalog.items() if info.is_input)

    @property
    def output_names(self) -> tuple[str, ...]:
        return tuple(name for name, info in self.catalog.items() if info.is_output)

    def widths(self) -> dict[str, int]:
        """Widths read from the current binding (never a hard-coded spec)."""
        return {name: info.width for name, info in self.catalog.items()}

    def drive_channel(self, channel: str, **values: int) -> None:
        """Drive one input channel; unknown or backend-owned pins are errors."""
        if channel not in self.input_channels:
            raise KeyError(f"unknown input channel {channel!r}")
        allowed = set(INPUT_CHANNELS[channel])
        owners = {self.catalog[name].owner for name in allowed}
        if owners != {"env"}:
            raise PermissionError(
                f"input channel {channel!r} is not owned by the env driver: {sorted(owners)}"
            )
        unknown = sorted(set(values) - allowed)
        if unknown:
            raise KeyError(f"fields {unknown} are not part of input channel {channel!r}")
        state = self._input_state[channel]
        for name, value in values.items():
            info = self.catalog[name]
            if info.owner != "env":
                raise PermissionError(f"port {name} is owned by {info.owner}, not the env driver")
            if type(value) is not int or not 0 <= value < (1 << info.width):
                raise ValueError(f"invalid value {value!r} for {name} ({info.width} bits)")
            state[name] = value
        self.input_channels[channel].drive(state)

    def sample_outputs(self) -> dict[str, Any]:
        """Capture one immutable snapshot of all output ports."""
        return self.outputs.sample()

    def sample_channel(self, channel: str) -> Any:
        if channel not in self.output_channels:
            raise KeyError(f"unknown output channel {channel!r}")
        return self.output_channels[channel].sample()

    def input_value(self, channel: str, name: str) -> int:
        """Return the value currently staged on one input pin."""
        if channel not in self._input_state or name not in self._input_state[channel]:
            raise KeyError(f"{name!r} is not part of input channel {channel!r}")
        return self._input_state[channel][name]

    def input_channel_state(self, channel: str) -> dict[str, int]:
        if channel not in self._input_state:
            raise KeyError(f"unknown input channel {channel!r}")
        return dict(self._input_state[channel])


# ---------------------------------------------------------------------------
# Transactions, independent expected values and cycle environment
# ---------------------------------------------------------------------------

import asyncio
from collections import deque
from typing import Any as _Any

from toffee import ClockCycles, CombStable, Execution, FallingEdge, RisingEdge, XCommClockBackend

from suites.memblock.mmu.testbenches.llptw import coverage as cov


SLOT_COUNT = 6
PTE_COUNT = 8

SPEC_PORT_WIDTHS: dict[str, int] = {
    "io_in_bits_req_info_vpn": 38,
    "io_in_bits_req_info_s2xlate": 2,
    "io_in_bits_req_info_source": 2,
    "io_in_bits_ppn": 44,
    "io_in_bits_bitmapCheck_jmp_bitmap_check": 1,
    "io_in_bits_bitmapCheck_hitway": 4,
    "io_out_bits_req_info_vpn": 38,
    "io_out_bits_req_info_s2xlate": 2,
    "io_out_bits_req_info_source": 2,
    "io_out_bits_id": 4,
    "io_out_bits_h_resp_entry_tag": 38,
    "io_out_bits_h_resp_entry_vmid": 14,
    "io_out_bits_h_resp_entry_n": 1,
    "io_out_bits_h_resp_entry_pbmt": 2,
    "io_out_bits_h_resp_entry_ppn": 38,
    "io_out_bits_h_resp_entry_perm_d": 1,
    "io_out_bits_h_resp_entry_perm_a": 1,
    "io_out_bits_h_resp_entry_perm_x": 1,
    "io_out_bits_h_resp_entry_perm_w": 1,
    "io_out_bits_h_resp_entry_perm_r": 1,
    "io_out_bits_h_resp_entry_level": 2,
    "io_out_bits_h_resp_gpf": 1,
    "io_out_bits_h_resp_gaf": 1,
    "io_out_bits_first_s2xlate_fault": 1,
    "io_out_bits_af": 1,
    "io_out_bits_bitmapCheck_jmp_bitmap_check": 1,
    "io_mem_req_bits_addr": 48,
    "io_mem_req_bits_id": 4,
    "io_mem_enq_ptr": 3,
    "io_pmp_0_req_bits_addr": 48,
    "io_pmp_1_req_bits_addr": 48,
    "io_hptw_req_bits_source": 2,
    "io_hptw_req_bits_id": 3,
    "io_hptw_req_bits_gvpn": 44,
    "io_bitmap_req_bits_bmppn": 36,
    "io_bitmap_req_bits_id": 3,
    "io_bitmap_req_bits_vpn": 38,
    "io_bitmap_req_bits_way_info": 4,
    "io_bitmap_req_bits_s2xlate": 2,
    "io_bitmap_req_bits_n": 1,
    "io_perf_0_value": 6,
    "io_perf_1_value": 6,
    "io_perf_2_value": 6,
    "io_perf_3_value": 6,
}
for _i in range(PTE_COUNT):
    SPEC_PORT_WIDTHS[f"io_in_bits_bitmapCheck_ptes_{_i}"] = 64
    SPEC_PORT_WIDTHS[f"io_out_bits_bitmapCheck_ptes_{_i}"] = 64
    SPEC_PORT_WIDTHS[f"io_in_bits_bitmapCheck_cfs_{_i}"] = 1
    SPEC_PORT_WIDTHS[f"io_out_bits_bitmapCheck_cfs_{_i}"] = 1


@dataclass(frozen=True)
class EntryRequest:
    """One upstream entry request with boundary validation.

    ``vpn`` is the only required identity field; every other field defaults to
    its zero encoding so a test can describe only the fields it cares about.
    Unknown keyword arguments and a missing ``vpn`` fail at the constructor
    boundary; out-of-range or ill-typed values fail in ``validate`` which runs
    from ``__post_init__``.  ``s2xlate=2`` and ``source=2`` are OPEN-ENV values
    kept constructible for deferred contract work, not confirmed stimulus.
    """

    vpn: int
    s2xlate: int = 0
    source: int = 0
    ppn: int = 0
    jmp_bitmap_check: int = 0
    ptes: tuple[int, ...] = (0,) * PTE_COUNT
    cfs: tuple[int, ...] = (0,) * PTE_COUNT
    hitway: int = 0

    def __post_init__(self) -> None:
        self.validate()

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "EntryRequest":
        """Build from a field mapping, rejecting unknown or missing fields."""
        if not isinstance(values, Mapping):
            raise TypeError(f"EntryRequest mapping expected, got {type(values).__name__}")
        allowed = {
            "vpn",
            "s2xlate",
            "source",
            "ppn",
            "jmp_bitmap_check",
            "ptes",
            "cfs",
            "hitway",
        }
        unknown = sorted(set(values) - allowed)
        if unknown:
            raise ValueError(f"EntryRequest unknown fields: {unknown}")
        if "vpn" not in values:
            raise ValueError("EntryRequest missing required field: 'vpn'")
        return cls(**dict(values))

    def validate(self) -> None:
        for name, value, width in (
            ("vpn", self.vpn, 38),
            ("s2xlate", self.s2xlate, 2),
            ("source", self.source, 2),
            ("ppn", self.ppn, 44),
            ("jmp_bitmap_check", self.jmp_bitmap_check, 1),
            ("hitway", self.hitway, 4),
        ):
            if type(value) is not int or not 0 <= value < (1 << width):
                raise ValueError(f"EntryRequest.{name}={value!r} is outside {width}-bit range")
        if not isinstance(self.ptes, tuple):
            raise TypeError("EntryRequest.ptes must be a tuple of 8 ints")
        if not isinstance(self.cfs, tuple):
            raise TypeError("EntryRequest.cfs must be a tuple of 8 ints")
        if len(self.ptes) != PTE_COUNT or len(self.cfs) != PTE_COUNT:
            raise ValueError("EntryRequest requires exactly 8 ptes and 8 cfs")
        for index, pte in enumerate(self.ptes):
            if type(pte) is not int or not 0 <= pte < (1 << 64):
                raise ValueError(f"EntryRequest.ptes[{index}]={pte!r} is outside 64-bit range")
        for index, cf in enumerate(self.cfs):
            if type(cf) is not int or not 0 <= cf < 2:
                raise ValueError(f"EntryRequest.cfs[{index}]={cf!r} is not 1-bit")

    def entry_values(self) -> dict[str, int]:
        values: dict[str, int] = {
            "io_in_bits_req_info_vpn": self.vpn,
            "io_in_bits_req_info_s2xlate": self.s2xlate,
            "io_in_bits_req_info_source": self.source,
            "io_in_bits_ppn": self.ppn,
            "io_in_bits_bitmapCheck_jmp_bitmap_check": self.jmp_bitmap_check,
            "io_in_bits_bitmapCheck_hitway": self.hitway,
        }
        for index, pte in enumerate(self.ptes):
            values[f"io_in_bits_bitmapCheck_ptes_{index}"] = pte
        for index, cf in enumerate(self.cfs):
            values[f"io_in_bits_bitmapCheck_cfs_{index}"] = cf
        return values


def direct_pmp_addr(request: EntryRequest) -> int:
    """P-MEM direct protection address: {ppn[35:0], vpn[8:0], 3'b0}."""
    ppn_low36 = request.ppn & ((1 << 36) - 1)
    vpn_low9 = request.vpn & 0x1FF
    return ((ppn_low36 << 12) | (vpn_low9 << 3)) & ((1 << 48) - 1)


def extract_pte(value: int, vpn: int) -> int:
    """Select the 64-bit PTE item addressed by vpn[2:0] from a 512-bit return."""
    index = vpn & 0x7
    return (value >> (64 * index)) & ((1 << 64) - 1)


def minimal_legal_request(
    *,
    vpn: int = 0x100,
    ppn: int = 0x2000,
    cfs: tuple[int, ...] = (0,) * PTE_COUNT,
) -> EntryRequest:
    """Smallest legal direct-read transaction from P-SLOT/P-MEM/P-BIT."""
    return EntryRequest(
        vpn=vpn,
        s2xlate=0,
        source=0,
        ppn=ppn,
        jmp_bitmap_check=0,
        cfs=cfs,
        hitway=0,
    )


def expected_direct_result(
    request: EntryRequest,
    slot: int,
    *,
    pmp_fault: bool = False,
) -> dict[str, int]:
    """Independent full-precision expected result for a direct read.

    Derived from the confirmed P-SLOT/P-MEM/P-BIT contract (component_spec),
    never from DUT outputs: id is the zero-extended slot number, a direct read
    clears jump PTEs, cfs starts from the entry value, and af is the protection
    fault with bitmap disabled.  Translation-side result fields stay in the
    FC-RTL-FIELDS gap and are intentionally not predicted here.
    """
    if not isinstance(request, EntryRequest):
        raise TypeError(f"expected_direct_result requires EntryRequest, got {type(request).__name__}")
    if type(slot) is not int or not 0 <= slot < SLOT_COUNT:
        raise ValueError(f"slot={slot!r} is outside 0..{SLOT_COUNT - 1}")
    fault = 1 if pmp_fault else 0
    expected: dict[str, int] = {
        "io_out_bits_id": slot,
        "io_out_bits_req_info_vpn": request.vpn,
        "io_out_bits_req_info_s2xlate": request.s2xlate,
        "io_out_bits_req_info_source": request.source,
        "io_out_bits_af": fault,
        "io_out_bits_bitmapCheck_jmp_bitmap_check": request.jmp_bitmap_check,
    }
    for index in range(PTE_COUNT):
        expected[f"io_out_bits_bitmapCheck_ptes_{index}"] = (
            request.ptes[index] if request.jmp_bitmap_check else 0
        )
        expected[f"io_out_bits_bitmapCheck_cfs_{index}"] = request.cfs[index]
    return expected


def _logic_int(word: _Any) -> int:
    if int(getattr(word, "x_mask", 0)) != 0:
        return word.as_int()
    return int(word.as_int())


def masked_result_fields(
    expected: Mapping[str, int],
    snapshot: Mapping[str, _Any],
    spec_widths: Mapping[str, int] | None = None,
) -> tuple[dict[str, int], dict[str, int], dict[str, tuple[int, int]]]:
    """Project expected and sampled values onto the readable width of this binding."""
    widths = SPEC_PORT_WIDTHS if spec_widths is None else spec_widths
    expected_masked: dict[str, int] = {}
    observed: dict[str, int] = {}
    missing: dict[str, tuple[int, int]] = {}
    for name, value in expected.items():
        word = snapshot[name]
        actual_width = int(getattr(word, "width", 0))
        spec_width = int(widths.get(name, actual_width))
        readable = min(actual_width, spec_width)
        mask = (1 << readable) - 1 if readable > 0 else 0
        observed[name] = _logic_int(word) & mask
        expected_masked[name] = value & mask
        if actual_width < spec_width:
            missing[name] = (actual_width, spec_width)
    return expected_masked, observed, missing


def compare_result_fields(
    check: Callable[[str, dict[str, int], dict[str, int]], _Any],
    check_id: str,
    expected: Mapping[str, int],
    snapshot: Mapping[str, _Any],
    spec_widths: Mapping[str, int] | None = None,
) -> dict[str, tuple[int, int]]:
    """Compare all expected result fields; missing high bits are reported separately."""
    expected_masked, observed, missing = masked_result_fields(expected, snapshot, spec_widths)
    check(check_id, expected_masked, observed)
    return missing


@dataclass
class SlotRecord:
    slot: int
    request: EntryRequest
    accept_edge: int
    pmp_checked: bool = False
    pmp_fault: bool = False
    pmp_addr: int | None = None
    read_candidate: bool = False
    mem_issued: bool = False
    shared: bool = False
    wait_id: int | None = None
    mem_returned: bool = False
    pte: int | None = None
    expected_result: dict[str, int] | None = None
    released: bool = False
    release_edge: int | None = None
    cov_phase: str = "accepted"
    cov_first_resp: dict | None = None
    cov_last_resp: dict | None = None
    cov_first_resp_edge: int | None = None
    cov_pte_page: int | None = None
    cov_mem_issued_edge: int | None = None
    cov_mem_returned_edge: int | None = None
    cov_config_at_accept: dict | None = None
    cov_way_at_buffer: int | None = None
    cov_bitmap_wait_id: int | None = None
    cov_bitmap_source: str | None = None
    cov_bitmap_cf: int | None = None
    cov_bmppn: int | None = None
    cov_pmp1_fault: bool = False


@dataclass
class CycleEvent:
    edge: int
    snapshot: _Any
    entry_accept: dict[str, _Any] | None = None
    entry_full_wait: str | None = None
    pmp_decision: dict[str, _Any] | None = None
    mem_handshake: dict[str, _Any] | None = None
    mem_backpressured: bool = False
    mem_response_sent: dict[str, _Any] | None = None
    result_handshake: dict[str, _Any] | None = None
    result_backpressured: bool = False
    cache_handshake: dict[str, _Any] | None = None
    hptw_handshake: dict[str, _Any] | None = None
    bitmap_handshake: dict[str, _Any] | None = None
    bitmap_resp_handshake: dict[str, _Any] | None = None
    flush_active: bool = False
    flush_source: str | None = None
    buffer_any: bool = False
    perf: tuple[int, int, int, int] = (0, 0, 0, 0)


def load_scenario_matrix_ids() -> dict[str, frozenset[str]]:
    """Map each verification scenario to its planned matrix unit ids."""
    from suites.memblock.mmu import ROOT

    spec = ROOT / "docs/spec/verification/llptw-ucagent.md"
    try:
        text = spec.read_text(encoding="utf-8")
    except OSError:
        return {}
    mapping: dict[str, set[str]] = {}
    in_matrix = False
    unit: dict[str, str] = {}

    def flush_unit() -> None:
        if unit.get("id") and unit.get("scenario") and unit.get("status") == "planned":
            mapping.setdefault(unit["scenario"], set()).add(unit["id"])

    for raw in text.splitlines():
        line = raw.strip()
        if line == "behavior_matrix:":
            in_matrix = True
            continue
        if in_matrix and (line == "scenarios:" or line.startswith("```")):
            flush_unit()
            unit = {}
            in_matrix = False
            continue
        if not in_matrix:
            continue
        if line.startswith("- id:"):
            flush_unit()
            unit = {"id": line.split(":", 1)[1].strip()}
        elif line.startswith("scenario:"):
            unit["scenario"] = line.split(":", 1)[1].strip()
        elif line.startswith("status:"):
            unit["status"] = line.split(":", 1)[1].strip()
    flush_unit()
    return {key: frozenset(value) for key, value in mapping.items()}


class LLPTWEnv:
    """Cycle-accurate LLPTW test environment.

    The environment is the single owner of the cycle loop inside one Toffee
    ``Execution``.  Each cycle drives the pending input channels at the falling
    edge, settles combinational logic with ``CombStable``, captures a full
    output snapshot at the upcoming rising edge, updates the independent slot
    ledger/checker, and then advances the rising edge.  External services
    (PMP, memory, HPTW, bitmap) are modeled as reactive responders so tests only
    describe transactions.
    """

    def __init__(
        self,
        dut: _Any,
        *,
        ut_check: Callable[..., _Any] | None = None,
        active_scenarios: tuple[str, ...] | None = None,
    ):
        self.dut = dut
        self.ut_check = ut_check
        self._allowed_checks: frozenset[str] | None = None
        if active_scenarios is not None:
            matrix = load_scenario_matrix_ids()
            unknown = sorted(set(active_scenarios) - set(matrix))
            if unknown:
                raise ValueError(f"unknown verification scenarios: {unknown}")
            allowed: set[str] = set()
            for scenario in active_scenarios:
                allowed.update(matrix[scenario])
            self._allowed_checks = frozenset(allowed)
        self.ports = LLPTWPorts(dut)
        self._clock_ready = self._ensure_clock_registered()
        self.cycle = 0
        self.slots: dict[int, SlotRecord] = {}
        self.result_records: list[dict[str, _Any]] = []
        self.mem_req_records: list[dict[str, _Any]] = []
        self.cache_records: list[dict[str, _Any]] = []
        self.entry_records: list[dict[str, _Any]] = []
        self.hptw_req_records: list[dict[str, _Any]] = []
        self.bitmap_req_records: list[dict[str, _Any]] = []
        self.coverage_errors: list[str] = []
        self.history: deque[CycleEvent] = deque(maxlen=512)

        self.mem_ready = 1
        self.hptw_ready = 0
        self.bitmap_ready = 0
        self.out_ready = 1
        self.cache_ready = 0
        self.pmp0_policy: Callable[[int], tuple[int, int]] = lambda addr: (0, 0)
        self.pmp1_policy: Callable[[int], tuple[int, int]] = lambda addr: (0, 0)
        self.auto_mem = True
        self.mem_response_fn: Callable[[dict[str, _Any]], tuple[int, int] | None] | None = None
        self.mem_response_delay = 1
        self.mem_default_value = 0
        self.hptw_response_fn: Callable[[dict[str, _Any]], dict[str, _Any] | None] | None = None
        self.bitmap_response_fn: Callable[[dict[str, _Any]], dict[str, _Any] | None] | None = None
        self.config = {
            "io_sfence_valid": 0,
            "io_csr_satp_changed": 0,
            "io_csr_vsatp_changed": 0,
            "io_csr_hgatp_mode": 0,
            "io_csr_hgatp_changed": 0,
            "io_csr_mbmc_BME": 0,
            "io_csr_mbmc_CMODE": 0,
            "io_csr_priv_virtChanged": 0,
            "io_csr_mPBMTE": 0,
            "io_csr_hPBMTE": 0,
        }
        self.mem_mask = [0] * SLOT_COUNT
        self.flush_latch = [0] * SLOT_COUNT
        self.l0_way_info = 0

        self._pending_inputs: dict[str, dict[str, int]] = {}
        self._current_entry: EntryRequest | None = None
        self._result_queue: deque[dict[str, _Any]] = deque()
        self._mem_pending: deque[dict[str, _Any]] = deque()
        self._mem_resp_this_edge: dict[str, _Any] | None = None
        self._hptw_pending: deque[dict[str, _Any]] = deque()
        self._hptw_resp_this_edge: dict[str, _Any] | None = None
        self._bitmap_pending: deque[dict[str, _Any]] = deque()
        self._bitmap_active: dict[str, _Any] | None = None
        self._bitmap_resp_this_edge: dict[str, _Any] | None = None
        self._pmp0_response_now: tuple[int, int] = (0, 0)
        self._pmp1_response_now: tuple[int, int] = (0, 0)
        self._in_reset = False
        self._prev_offer: tuple[dict[str, int], int] | None = None
        self._prev_buffer_any = False
        self._prev_buffer_bits = [0] * SLOT_COUNT
        self._initial_inputs_driven = False
        self._last_snapshot: _Any | None = None
        self._perf_events: deque[dict[str, int]] = deque(maxlen=16)
        self._cov_prev_config: dict[str, int] = dict(self.config)
        self._cov_last_issue: dict | None = None
        self._cov_flush_after: dict | None = None
        self._cov_last_flush_source: str | None = None
        self._cov_flush_recovery_pending: bool = False
        self._cov_reset_active: dict | None = None
        self._cov_reset_release_pending: bool = False
        self._cov_mem_last_grant: int | None = 0
        self._cov_mem_grants_since_reset: int = 0
        self._cov_mem_reset_check: bool = False
        self._cov_mem_flush_check: bool = False
        self._cov_bitmap_sel_low: bool = False
        self._cov_bitmap_group_state = {
            "low": {"pending": 0, "rr": 0},
            "high": {"pending": 0, "rr": 0},
        }
        self._cov_bitmap_reset_pending: bool = True
        self._cov_bitmap_handshakes_since_reset: int = 0
        self._perf_hist: list[dict] = []

    # -- low level helpers -------------------------------------------------

    def _ensure_clock_registered(self) -> bool:
        xclock = getattr(self.dut, "xclock", None)
        clock_pin = getattr(self.dut, "clock", None)
        if xclock is None or clock_pin is None:
            return False
        has_clock_pin = getattr(xclock, "HasClockPin", None)
        if callable(has_clock_pin):
            try:
                if has_clock_pin(clock_pin):
                    return True
            except Exception:
                pass
        init_clock = getattr(self.dut, "InitClock", None)
        if callable(init_clock):
            init_clock("clock")
            return True
        return False

    def _check(self, check_id: str, expected: _Any, actual: _Any) -> _Any:
        if self._allowed_checks is not None and check_id not in self._allowed_checks:
            return None
        if self.ut_check is not None:
            return self.ut_check(check_id, expected=expected, actual=actual)
        from toffee import Scoreboard

        return Scoreboard(check_id).check(expected=expected, actual=actual)

    def _cov(self, func: Callable[..., _Any], **kwargs: _Any) -> None:
        try:
            func(**kwargs)
        except Exception as exc:  # coverage classifiers must not block comparison
            self.coverage_errors.append(f"{getattr(func, '__name__', func)}: {type(exc).__name__}: {exc}")

    def _stage(self, channel: str, **values: int) -> None:
        bucket = self._pending_inputs.setdefault(channel, {})
        bucket.update(values)

    def _entry_request_from_inputs(self) -> EntryRequest:
        state = self.ports.input_channel_state("entry")
        ptes = tuple(state[f"io_in_bits_bitmapCheck_ptes_{i}"] for i in range(PTE_COUNT))
        cfs = tuple(state[f"io_in_bits_bitmapCheck_cfs_{i}"] for i in range(PTE_COUNT))
        return EntryRequest(
            vpn=state["io_in_bits_req_info_vpn"],
            s2xlate=state["io_in_bits_req_info_s2xlate"],
            source=state["io_in_bits_req_info_source"],
            ppn=state["io_in_bits_ppn"],
            jmp_bitmap_check=state["io_in_bits_bitmapCheck_jmp_bitmap_check"],
            ptes=ptes,
            cfs=cfs,
            hitway=state["io_in_bits_bitmapCheck_hitway"],
        )

    def _flush_sources(self) -> list[str]:
        mapping = (
            ("sfence", "io_sfence_valid"),
            ("satp", "io_csr_satp_changed"),
            ("vsatp", "io_csr_vsatp_changed"),
            ("hgatp", "io_csr_hgatp_changed"),
            ("priv_virt", "io_csr_priv_virtChanged"),
        )
        return [name for name, pin in mapping if self.ports.input_value("config", pin)]

    def _bitmap_enable(self) -> int:
        bme = self.ports.input_value("config", "io_csr_mbmc_BME")
        cmode = self.ports.input_value("config", "io_csr_mbmc_CMODE")
        return 1 if (bme and not cmode) else 0

    # -- coverage classification helpers (never used as expected values) --

    def _cov_config_values(self) -> dict[str, int]:
        keys = (
            "io_csr_mbmc_BME",
            "io_csr_mbmc_CMODE",
            "io_csr_mPBMTE",
            "io_csr_hPBMTE",
            "io_csr_hgatp_mode",
        )
        return {key: self.ports.input_value("config", key) for key in keys}

    @staticmethod
    def _cov_fast_arb_rr_sel(rr_mask: int, pending_mask: int) -> int:
        bit0 = (rr_mask & 1) and (pending_mask & 1)
        bit1 = (rr_mask & 2) and (pending_mask & 2)
        if bit0:
            return 0b001
        if bit1:
            return 0b010
        if (rr_mask & 4) and (pending_mask & 4):
            return 0b100
        return 0b000

    def _cov_pte_gate(self, pte: int, request: EntryRequest) -> tuple[str, str, str]:
        cfg = self._cov_config_values()
        reserved = (pte >> 54) & 0x7F
        pbmt = (pte >> 61) & 0x3
        v = pte & 1
        r = (pte >> 1) & 1
        w = (pte >> 2) & 1
        n = (pte >> 63) & 1
        ppn = (pte >> 10) & ((1 << 44) - 1)
        if reserved:
            reason = "reserved_nz"
        elif pbmt == 3:
            reason = "pbmt3"
        elif w and not r:
            reason = "write_only"
        elif not v or not r:
            reason = "invalid_nonleaf"
        elif n and (ppn & 0xF) != 8:
            reason = "n_low4_not8"
        elif pbmt != 0:
            permitted = (
                cfg["io_csr_mPBMTE"] if request.s2xlate == 0 else cfg["io_csr_hPBMTE"]
            )
            reason = "pass" if permitted else "unlicensed_pbmt"
        else:
            reason = "pass"
        pbmte_bin = "na"
        if pbmt != 0:
            pbmte_bin = (
                "mpbmte_mode0" if request.s2xlate == 0 else "hpbmte_nonzero"
            )
        mode = cfg["io_csr_hgatp_mode"]
        if mode == 8:
            mode_range = (
                "mode8_out" if ((ppn >> 29) & ((1 << 15) - 1)) else "mode8_inrange"
            )
        elif mode == 9:
            mode_range = (
                "mode9_out" if ((ppn >> 38) & ((1 << 6) - 1)) else "mode9_inrange"
            )
        else:
            mode_range = "other_mode_no_range"
        return reason, mode_range, pbmte_bin

    def _cov_bitmap_page36(self, slot: SlotRecord) -> int | None:
        if slot.request.jmp_bitmap_check:
            selected = slot.request.ptes[slot.request.vpn & 0x7]
            return (selected >> 10) & ((1 << 36) - 1)
        if slot.pte is None:
            return None
        page = (slot.pte >> 10) & ((1 << 36) - 1)
        if (slot.pte >> 63) & 1:
            page = ((page >> 4) << 4) | (slot.request.vpn & 0xF)
        return page & ((1 << 36) - 1)

    def _cov_share_key(self, slot: SlotRecord) -> tuple[int, int]:
        return (slot.request.vpn >> 3, slot.request.s2xlate)

    def _cov_cache_candidate_kind(self, slot: SlotRecord) -> str | None:
        if slot.request.jmp_bitmap_check:
            return None
        key = self._cov_share_key(slot)
        kinds: set[str] = set()
        for peer in self.slots.values():
            if peer.slot == slot.slot:
                continue
            if self._cov_share_key(peer) != key:
                continue
            if peer.cov_phase in ("read_ready", "mem_waiting"):
                return "share"
            if (
                peer.cov_phase == "deliverable"
                or (
                    peer.expected_result is not None
                    and not peer.released
                    and peer.mem_returned
                )
            ):
                kinds.add("result")
            if peer.cov_phase in ("bitmap_pending", "bitmap_waiting"):
                kinds.add("bitmap")
            if peer.cov_phase == "last_pending":
                kinds.add("last_hptw")
        if "result" in kinds:
            return "result"
        if "bitmap" in kinds:
            return "bitmap"
        if "last_hptw" in kinds:
            return "last_hptw"
        return None

    def _cov_cache_candidate_present(self) -> tuple[str | None, int | None]:
        for slot in self.slots.values():
            if slot.request.jmp_bitmap_check:
                continue
            if slot.cov_phase not in (
                "accepted",
                "pmp_pending",
                "read_ready",
                "first_pending",
            ):
                continue
            kind = self._cov_cache_candidate_kind(slot)
            if kind in ("result", "bitmap", "last_hptw"):
                return kind, slot.slot
        return None, None

    def _cov_pmp_code(self, response: tuple[int, int]) -> int:
        return (int(response[0]) & 1) | ((int(response[1]) & 1) << 1)

    _PMP_CODE_NAME = {
        0: "ok",
        1: "ld_only",
        2: "mmio_only",
        3: "both",
    }

    def _cov_perf_cycle(
        self,
        perf: tuple[int, int, int, int],
        cov_event: dict[str, int],
        in_reset: bool,
        flush_active: bool,
    ) -> None:
        if len(self._perf_hist) >= 2:
            expected = self._perf_hist[-2]
            expected_tuple = (
                expected["entry_handshake"],
                expected["entry_blocked"],
                expected["public_read_handshake"],
                expected["waiting_slots"],
            )
            if tuple(perf) == expected_tuple:
                self._cov(cov.sample_perf, delay="two_cycle_delay_checked")
                self._cov(cov.sample_perf, width="zero_extended_6bit")
                if expected.get("flush_active"):
                    self._cov(cov.sample_perf, special="counted_on_flush_cycle")
                if in_reset or expected.get("in_reset"):
                    self._cov(cov.sample_perf, special="not_cleared_by_reset")
        record = dict(cov_event)
        record["in_reset"] = bool(in_reset)
        record["flush_active"] = bool(flush_active)
        self._perf_hist.append(record)
        if len(self._perf_hist) > 16:
            del self._perf_hist[:-16]

    # -- input application ------------------------------------------------

    def _apply_inputs(self) -> None:
        edge = self.cycle + 1
        # PMP reacts to the currently registered protection address.
        pmp0_addr = int(self.dut.io_pmp_0_req_bits_addr.U())
        pmp1_addr = int(self.dut.io_pmp_1_req_bits_addr.U())
        self._pmp0_response_now = tuple(int(x) for x in self.pmp0_policy(pmp0_addr))
        self._pmp1_response_now = tuple(int(x) for x in self.pmp1_policy(pmp1_addr))
        self._stage(
            "pmp_resp",
            io_pmp_0_resp_ld=self._pmp0_response_now[0],
            io_pmp_0_resp_mmio=self._pmp0_response_now[1],
            io_pmp_1_resp_ld=self._pmp1_response_now[0],
            io_pmp_1_resp_mmio=self._pmp1_response_now[1],
        )

        self._stage(
            "mem",
            io_mem_req_ready=self.mem_ready,
            io_mem_req_mask_0=self.mem_mask[0],
            io_mem_req_mask_1=self.mem_mask[1],
            io_mem_req_mask_2=self.mem_mask[2],
            io_mem_req_mask_3=self.mem_mask[3],
            io_mem_req_mask_4=self.mem_mask[4],
            io_mem_req_mask_5=self.mem_mask[5],
            io_mem_flush_latch_0=self.flush_latch[0],
            io_mem_flush_latch_1=self.flush_latch[1],
            io_mem_flush_latch_2=self.flush_latch[2],
            io_mem_flush_latch_3=self.flush_latch[3],
            io_mem_flush_latch_4=self.flush_latch[4],
            io_mem_flush_latch_5=self.flush_latch[5],
        )

        mem_resp = None
        while self._mem_pending and self._mem_pending[0]["due_edge"] <= edge:
            mem_resp = self._mem_pending.popleft()
            break
        self._mem_resp_this_edge = mem_resp
        if mem_resp is not None:
            self._stage(
                "mem",
                io_mem_resp_valid=1,
                io_mem_resp_bits_id=mem_resp["id"],
                io_mem_resp_bits_value=mem_resp["value"],
            )
        else:
            self._stage("mem", io_mem_resp_valid=0, io_mem_resp_bits_id=0, io_mem_resp_bits_value=0)

        self._stage("out_ready", io_out_ready=self.out_ready)
        self._stage("cache_ready", io_cache_ready=self.cache_ready)
        self._stage("l0_way", io_l0_way_info=self.l0_way_info)
        self._stage("config", **self.config)

        # HPTW responder: drive a response when due; otherwise idle.
        hptw_resp = None
        while self._hptw_pending and self._hptw_pending[0]["due_edge"] <= edge:
            hptw_resp = self._hptw_pending.popleft()
            break
        self._hptw_resp_this_edge = hptw_resp
        hptw_values = {"io_hptw_req_ready": self.hptw_ready}
        if hptw_resp is not None:
            hptw_values.update(self._hptw_resp_values(hptw_resp, valid=1))
        else:
            hptw_values.update(self._hptw_resp_values({}, valid=0))
        self._stage("hptw", **hptw_values)

        # Bitmap responder: hold valid until resp_ready handshake.
        bitmap_values = {"io_bitmap_req_ready": self.bitmap_ready}
        if self._bitmap_active is None and self._bitmap_pending:
            if self._bitmap_pending[0]["due_edge"] <= edge:
                self._bitmap_active = self._bitmap_pending.popleft()
        if self._bitmap_active is not None:
            bitmap_values.update(self._bitmap_resp_values(self._bitmap_active, valid=1))
        else:
            bitmap_values.update(self._bitmap_resp_values({}, valid=0))
        self._stage("bitmap", **bitmap_values)

        # Entry driver keeps valid and payload stable until accepted.
        if self._current_entry is not None:
            entry_values = {"io_in_valid": 1, **self._current_entry.entry_values()}
        else:
            entry_values = {"io_in_valid": 0}
        self._stage("entry", **entry_values)

        if not self._initial_inputs_driven:
            for channel in ("reset", "config", "entry", "out_ready", "mem", "cache_ready", "pmp_resp", "hptw", "bitmap", "l0_way"):
                self._pending_inputs.setdefault(channel, {})
            self._initial_inputs_driven = True

        for channel, values in list(self._pending_inputs.items()):
            self.ports.drive_channel(channel, **values)
        self._pending_inputs.clear()

    @staticmethod
    def _hptw_resp_values(response: Mapping[str, _Any], *, valid: int) -> dict[str, int]:
        keys = {
            "io_hptw_resp_valid": valid,
            "io_hptw_resp_bits_id": response.get("id", 0),
            "io_hptw_resp_bits_h_resp_entry_tag": response.get("tag", 0),
            "io_hptw_resp_bits_h_resp_entry_vmid": response.get("vmid", 0),
            "io_hptw_resp_bits_h_resp_entry_n": response.get("n", 0),
            "io_hptw_resp_bits_h_resp_entry_pbmt": response.get("pbmt", 0),
            "io_hptw_resp_bits_h_resp_entry_ppn": response.get("ppn", 0),
            "io_hptw_resp_bits_h_resp_entry_perm_d": response.get("perm_d", 0),
            "io_hptw_resp_bits_h_resp_entry_perm_a": response.get("perm_a", 0),
            "io_hptw_resp_bits_h_resp_entry_perm_x": response.get("perm_x", 0),
            "io_hptw_resp_bits_h_resp_entry_perm_w": response.get("perm_w", 0),
            "io_hptw_resp_bits_h_resp_entry_perm_r": response.get("perm_r", 0),
            "io_hptw_resp_bits_h_resp_entry_level": response.get("level", 0),
            "io_hptw_resp_bits_h_resp_gpf": response.get("gpf", 0),
            "io_hptw_resp_bits_h_resp_gaf": response.get("gaf", 0),
        }
        if valid == 0:
            for key in list(keys):
                if key != "io_hptw_resp_valid":
                    keys[key] = 0
        return keys

    @staticmethod
    def _bitmap_resp_values(response: Mapping[str, _Any], *, valid: int) -> dict[str, int]:
        cfs = response.get("cfs", (0,) * PTE_COUNT)
        values = {
            "io_bitmap_resp_valid": valid,
            "io_bitmap_resp_bits_cf": response.get("cf", 0),
            "io_bitmap_resp_bits_id": response.get("id", 0),
        }
        for index in range(PTE_COUNT):
            values[f"io_bitmap_resp_bits_cfs_{index}"] = int(cfs[index]) if valid else 0
        if valid == 0:
            values["io_bitmap_resp_bits_cf"] = 0
            values["io_bitmap_resp_bits_id"] = 0
        return values

    # -- public control ---------------------------------------------------

    def schedule_mem_response(self, resp_id: int, value: int, delay: int = 1) -> None:
        """Queue one memory return driven at ``cycle + delay``."""
        self._mem_pending.append(
            {
                "due_edge": self.cycle + max(1, int(delay)),
                "id": int(resp_id),
                "value": int(value),
            }
        )

    def schedule_hptw_response(self, response: Mapping[str, _Any], delay: int = 1) -> None:
        """Queue one HPTW response driven at ``cycle + delay``."""
        payload = dict(response)
        self._hptw_pending.append(
            {"due_edge": self.cycle + max(1, int(delay)), **payload}
        )

    def schedule_bitmap_response(self, response: Mapping[str, _Any], delay: int = 1) -> None:
        """Queue one bitmap response driven at ``cycle + delay``."""
        payload = dict(response)
        self._bitmap_pending.append(
            {"due_edge": self.cycle + max(1, int(delay)), **payload}
        )

    async def reset(self, cycles: int = 3, offer: EntryRequest | None = None):
        had_slots = bool(self.slots)
        had_out_valid = False
        if self._last_snapshot is not None:
            try:
                had_out_valid = bool(int(self._last_snapshot["io_out_valid"].as_int()))
            except Exception:
                had_out_valid = False
        self._cov_reset_active = {
            "had_slots": had_slots,
            "had_out_valid": had_out_valid,
            "sampled_occupied": False,
        }
        self._in_reset = True
        self._stage("reset", reset=1)
        events = []
        for _ in range(cycles):
            events.append(await self.tick())
        self._stage("reset", reset=0)
        self._in_reset = False
        self._reset_model_state()
        if offer is not None:
            self._require_request(offer)
            self._current_entry = offer
        events.append(await self.tick())
        self._cov_reset_active = None
        self._cov(cov.sample_env_legal, rule="reset_phase_checked", legal=True)
        return events

    def _reset_model_state(self) -> None:
        self.slots.clear()
        self._result_queue.clear()
        self._mem_pending.clear()
        self._hptw_pending.clear()
        self._bitmap_pending.clear()
        self._bitmap_active = None
        self._mem_resp_this_edge = None
        self._hptw_resp_this_edge = None
        self._bitmap_resp_this_edge = None
        self._prev_offer = None
        self._prev_buffer_any = False
        self._prev_buffer_bits = [0] * SLOT_COUNT
        self._current_entry = None
        self._stage("entry", io_in_valid=0)
        self._cov_bitmap_sel_low = False
        self._cov_bitmap_group_state = {
            "low": {"pending": 0, "rr": 0},
            "high": {"pending": 0, "rr": 0},
        }
        self._cov_bitmap_reset_pending = True
        self._cov_bitmap_handshakes_since_reset = 0
        self._cov_mem_reset_check = self._cov_mem_grants_since_reset > 0
        self._cov_mem_grants_since_reset = 0
        self._cov_mem_last_grant = 0
        self._cov_mem_flush_check = False
        self._cov_reset_release_pending = True
        self._cov_flush_after = None
        self._cov_flush_recovery_pending = False

    async def tick(self, cycles: int = 1) -> CycleEvent | None:
        last: CycleEvent | None = None
        for _ in range(cycles):
            await FallingEdge(self.dut.clock)
            self._apply_inputs()
            await CombStable()
            snap = self.ports.sample_outputs()
            edge = self.cycle + 1
            event = self._observe(edge, snap)
            await RisingEdge(self.dut.clock)
            self.cycle = edge
            self._last_snapshot = snap
            self.history.append(event)
            last = event
        return last

    def _require_request(self, request: EntryRequest) -> EntryRequest:
        if not isinstance(request, EntryRequest):
            raise TypeError(
                f"transaction request must be EntryRequest, got {type(request).__name__}"
            )
        request.validate()
        return request

    def offer_entry(self, request: EntryRequest) -> dict[str, _Any]:
        """Stage an entry offer; the clock does not advance and it is not accepted yet."""
        request = self._require_request(request)
        self._current_entry = request
        return {"kind": "offer", "request": request, "accepted": False}

    def start_entry(self, request: EntryRequest) -> None:
        """Backward-compatible offer-only alias; see ``offer_entry``."""
        self.offer_entry(request)

    def stop_entry(self) -> dict[str, _Any]:
        """Withdraw a staged offer before an acceptance edge."""
        had_offer = self._current_entry is not None
        self._current_entry = None
        self._stage("entry", io_in_valid=0)
        return {"kind": "cancelled", "had_offer": had_offer}

    async def wait_accepted(self, timeout_cycles: int = 100) -> dict[str, _Any]:
        """Advance until the staged offer is accepted and return the acceptance record."""
        if self._current_entry is None:
            raise RuntimeError("wait_accepted requires an outstanding offer_entry call")
        try:
            for _ in range(timeout_cycles):
                event = await self.tick()
                if event is not None and event.entry_accept is not None:
                    record = dict(event.entry_accept)
                    record.setdefault("kind", "accepted")
                    self._current_entry = None
                    self._stage("entry", io_in_valid=0)
                    return record
        except BaseException:
            self._current_entry = None
            self._stage("entry", io_in_valid=0)
            raise
        self._current_entry = None
        self._stage("entry", io_in_valid=0)
        raise TimeoutError(f"entry request was not accepted within {timeout_cycles} cycles")

    async def submit_entry(self, request: EntryRequest, timeout_cycles: int = 100) -> dict[str, _Any]:
        """Offer one request and wait for acceptance (offer + accept)."""
        self.offer_entry(request)
        return await self.wait_accepted(timeout_cycles=timeout_cycles)

    async def receive_result(self, timeout_cycles: int = 100) -> dict[str, _Any]:
        """Return the next result-handshake response record from the monitor."""
        for _ in range(timeout_cycles):
            if self._result_queue:
                return self._result_queue.popleft()
            await self.tick()
        if self._result_queue:
            return self._result_queue.popleft()
        raise TimeoutError(f"no result handshake within {timeout_cycles} cycles")

    async def wait_response(self, timeout_cycles: int = 100) -> dict[str, _Any]:
        """Explicit response-wait alias; the record carries sampled widths."""
        return await self.receive_result(timeout_cycles=timeout_cycles)

    async def finish(self, timeout_cycles: int = 100, observe_cycles: int = 2) -> dict[str, _Any]:
        """Drain bounded cycles and enforce the outstanding-slot obligation."""
        waited = 0
        while waited < timeout_cycles and (
            self.slots or self._mem_pending or self._hptw_pending or self._bitmap_pending or self._bitmap_active
        ):
            await self.tick()
            waited += 1
        if self.slots:
            self._check(
                "M-SLOT-RESULT",
                expected={"outstanding_slots": 0},
                actual={"outstanding_slots": sorted(self.slots)},
            )
        for _ in range(observe_cycles):
            await self.tick()
        if self.slots:
            self._check(
                "M-SLOT-RESULT",
                expected={"outstanding_slots": 0},
                actual={"outstanding_slots": sorted(self.slots)},
            )
        return {
            "kind": "finished",
            "cycles": waited + observe_cycles,
            "outstanding_slots": sorted(self.slots),
            "results": len(self.result_records),
            "entries": len(self.entry_records),
            "coverage_errors": list(self.coverage_errors),
        }

    def close(self) -> None:
        pass

    # -- independent expected values -------------------------------------

    def _expected_result_for_direct(self, slot: SlotRecord) -> dict[str, int]:
        return expected_direct_result(slot.request, slot.slot, pmp_fault=slot.pmp_fault)

    # -- cycle observation and ledger update -----------------------------

    def _observe(self, edge: int, snap: _Any) -> CycleEvent:
        out = lambda name: _logic_int(snap[name])
        event = CycleEvent(edge=edge, snapshot=snap)

        entry_valid = self.ports.input_value("entry", "io_in_valid")
        out_ready = self.ports.input_value("out_ready", "io_out_ready")
        mem_ready = self.ports.input_value("mem", "io_mem_req_ready")
        cache_ready = self.ports.input_value("cache_ready", "io_cache_ready")
        hptw_ready = self.ports.input_value("hptw", "io_hptw_req_ready")
        bitmap_ready = self.ports.input_value("bitmap", "io_bitmap_req_ready")
        bitmap_resp_valid = self.ports.input_value("bitmap", "io_bitmap_resp_valid")
        flush_sources = self._flush_sources()
        event.flush_active = bool(flush_sources)
        event.flush_source = flush_sources[0] if len(flush_sources) == 1 else None
        in_reset = self._in_reset

        # Snapshot values needed for several checks.
        in_ready = out("io_in_ready")
        out_valid = out("io_out_valid")
        mem_valid = out("io_mem_req_valid")
        cache_valid = out("io_cache_valid")
        buffer_bits = [out(f"io_mem_buffer_it_{i}") for i in range(SLOT_COUNT)]
        event.buffer_any = any(buffer_bits)
        event.perf = tuple(out(f"io_perf_{i}_value") for i in range(4))

        # Coverage classification pre-state (never used as an expected value).
        pre_waiting = sum(
            1 for slot in self.slots.values() if slot.mem_issued and not slot.mem_returned
        )
        cov_perf_event = {
            "entry_handshake": 1 if (entry_valid and in_ready) else 0,
            "entry_blocked": 1 if (entry_valid and not in_ready) else 0,
            "public_read_handshake": 1 if (mem_valid and mem_ready) else 0,
            "waiting_slots": pre_waiting,
        }
        cur_cfg = self._cov_config_values()
        if (
            not in_reset
            and not event.flush_active
            and self.slots
            and cur_cfg != self._cov_prev_config
        ):
            diff_keys = [
                k for k in cur_cfg if cur_cfg[k] != self._cov_prev_config.get(k, 0)
            ]
            if len(diff_keys) == 1:
                cfg_bin = {
                    "io_csr_mbmc_BME": "bme",
                    "io_csr_mbmc_CMODE": "cmode",
                    "io_csr_mPBMTE": "mpbmte",
                    "io_csr_hPBMTE": "hpbmte",
                    "io_csr_hgatp_mode": "hgatp_mode",
                }[diff_keys[0]]
                self._cov(cov.sample_flush, cfg_change=cfg_bin)

        # Legal-domain hold check for the upstream entry channel.
        current_offer = None
        if entry_valid:
            current_offer = (self.ports.input_channel_state("entry"), edge)
        if self._prev_offer is not None and not in_reset:
            prev_payload, _ = self._prev_offer
            hold_ok = bool(entry_valid) and self.ports.input_channel_state("entry") == prev_payload
            self._cov(cov.sample_env_legal, rule="hold_checked", legal=hold_ok, violation=not hold_ok)
            if not hold_ok:
                self._check(
                    "M-SLOT-ENV-HOLD",
                    expected={"entry_valid": 1, "payload": prev_payload},
                    actual={"entry_valid": entry_valid, "payload": self.ports.input_channel_state("entry")},
                )
        elif not in_reset:
            self._cov(cov.sample_env_legal, rule="hold_checked", legal=True)

        self._cov_perf_cycle(event.perf, cov_perf_event, in_reset, event.flush_active)
        if in_reset:
            info = self._cov_reset_active
            if info is not None and not info.get("sampled_occupied"):
                if (
                    info.get("had_slots")
                    and out("io_out_valid") == 0
                    and out("io_cache_valid") == 0
                ):
                    self._cov(cov.sample_flush, reset_event="reset_cleared_occupied")
                    info["sampled_occupied"] = True
            self._cov_prev_config = cur_cfg
            self._prev_offer = None
            return event

        free_before = sorted(set(range(SLOT_COUNT)) - set(self.slots))
        deliverable_before = {
            slot_id
            for slot_id, rec in self.slots.items()
            if rec.expected_result is not None and not rec.released
        }
        out_handshake_pre = bool(out_valid and out_ready)
        cache_handshake_pre = bool(cache_valid and cache_ready)
        event.result_backpressured = bool(out_valid and not out_ready)
        event.mem_backpressured = bool(mem_valid and not mem_ready)

        # 1. Memory response driven for this edge (no ready; always sampled).
        mem_resp = self._mem_resp_this_edge
        if mem_resp is not None:
            event.mem_response_sent = dict(mem_resp)
            resp_id = mem_resp["id"]
            resp_value = mem_resp["value"]
            matched = False
            rt_bin_map = {
                "io_csr_mbmc_BME": "bme",
                "io_csr_mbmc_CMODE": "cmode",
                "io_csr_mPBMTE": "mpbmte",
                "io_csr_hPBMTE": "hpbmte",
                "io_csr_hgatp_mode": "hgatp_mode",
            }
            for slot in self.slots.values():
                if slot.mem_issued and not slot.mem_returned and slot.wait_id is not None:
                    if slot.wait_id == resp_id:
                        slot.mem_returned = True
                        slot.cov_mem_returned_edge = edge
                        slot.pte = extract_pte(resp_value, slot.request.vpn)
                        matched = True
                        self._cov(
                            cov.sample_read_value,
                            pte_index=slot.request.vpn & 0x7,
                            n_flag=(slot.pte >> 63) & 1,
                        )
                        if slot.cov_config_at_accept is not None:
                            diff = [
                                k
                                for k in cur_cfg
                                if cur_cfg[k] != slot.cov_config_at_accept.get(k, 0)
                            ]
                            if len(diff) == 0:
                                self._cov(
                                    cov.sample_read_value,
                                    rt_config="unchanged_control",
                                )
                            elif len(diff) == 1:
                                self._cov(
                                    cov.sample_read_value,
                                    rt_config=rt_bin_map[diff[0]],
                                )
                        reason, mode_range, pbmte_bin = self._cov_pte_gate(
                            slot.pte, slot.request
                        )
                        self._cov(
                            cov.sample_hyp_fault,
                            pte_gate_reason=reason,
                            pbmte_select=pbmte_bin,
                        )
                        if reason == "pass":
                            self._cov(cov.sample_hyp_fault, mode_range=mode_range)
                        blocked = reason != "pass" or mode_range in (
                            "mode8_out",
                            "mode9_out",
                        )
                        if slot.request.s2xlate in (0, 1):
                            slot.expected_result = self._expected_result_for_direct(slot)
                        else:
                            slot.cov_pte_page = (slot.pte >> 10) & ((1 << 44) - 1)
                        if blocked:
                            slot.cov_phase = "deliverable"
                        elif slot.request.s2xlate == 3:
                            slot.cov_phase = "last_pending"
                        elif self._bitmap_enable():
                            slot.cov_phase = "bitmap_pending"
                            slot.cov_bmppn = self._cov_bitmap_page36(slot)
                        else:
                            slot.cov_phase = "deliverable"
            if not matched:
                self._check(
                    "M-READ-ISSUE-ADDR",
                    expected={"response_id_known": True},
                    actual={"response_id_known": False, "response_id": resp_id},
                )
            self._cov(cov.sample_env_legal, rule="response_checked", legal=True)

        # 2. Protection decision for the entry accepted on the previous edge.
        for slot in list(self.slots.values()):
            if slot.pmp_checked or slot.accept_edge != edge - 1:
                continue
            request = slot.request
            if request.jmp_bitmap_check or request.s2xlate not in (0, 1):
                continue
            expected_addr = direct_pmp_addr(request)
            observed_addr = out("io_pmp_0_req_bits_addr")
            slot.pmp_addr = expected_addr
            slot.pmp_checked = True
            slot.pmp_fault = bool(self._pmp0_response_now[0] or self._pmp0_response_now[1])
            event.pmp_decision = {
                "slot": slot.slot,
                "expected_addr": expected_addr,
                "observed_addr": observed_addr,
                "response": self._pmp0_response_now,
                "fault": slot.pmp_fault,
            }
            self._check(
                "M-READ-DIRECT-ADDR",
                expected={"addr": expected_addr},
                actual={"addr": observed_addr},
            )
            pmp_code = (self._pmp0_response_now[0] & 1) | ((self._pmp0_response_now[1] & 1) << 1)
            self._cov(
                cov.sample_read_protect,
                pmp0_code=pmp_code,
                path_mode=request.s2xlate,
                vpn_low3=request.vpn & 0x7,
                fault_result="protect_fault" if slot.pmp_fault else "normal_read",
            )
            if slot.pmp_fault:
                slot.expected_result = self._expected_result_for_direct(slot)
                slot.cov_phase = "deliverable"
            else:
                slot.read_candidate = True
                slot.cov_phase = "read_ready"

        # 2b. Protection channel 1 decision for a first translation that just matched.
        for slot in list(self.slots.values()):
            if slot.cov_phase != "pmp1_pending":
                continue
            if slot.cov_first_resp_edge != edge - 1:
                continue
            pmp1_code = self._cov_pmp_code(self._pmp1_response_now)
            pmp1_name = self._PMP_CODE_NAME[pmp1_code]
            self._cov(cov.sample_read_value, pmp1_resp=pmp1_name)
            self._cov(cov.sample_hyp_fault, pmp1_resp=pmp1_name)
            if pmp1_code:
                slot.cov_pmp1_fault = True
                slot.cov_phase = "deliverable"
                slot.read_candidate = False
            else:
                slot.read_candidate = True
                slot.cov_phase = "read_ready"

        # 3. Memory read issue handshake.
        if mem_valid and mem_ready:
            addr = out("io_mem_req_bits_addr")
            id4 = out("io_mem_req_bits_id")
            slot_id = id4 & 0x7
            record = {"edge": edge, "addr": addr, "id": id4, "slot": slot_id}
            event.mem_handshake = record
            self.mem_req_records.append(record)
            slot = self.slots.get(slot_id)
            if slot is None or id4 != slot_id or not slot.read_candidate or slot.mem_issued:
                self._check(
                    "M-READ-ISSUE-ADDR",
                    expected={"issued_slot_valid": True, "id": slot_id},
                    actual={"issued_slot_valid": False, "id": id4, "occupied": sorted(self.slots)},
                )
            else:
                if slot.request.s2xlate in (0, 1):
                    expected_addr = direct_pmp_addr(slot.request)
                    self._check(
                        "M-READ-ISSUE-ADDR",
                        expected={"addr": expected_addr, "id": slot_id},
                        actual={"addr": addr, "id": id4},
                    )
                slot.mem_issued = True
                slot.wait_id = slot_id
                slot.cov_mem_issued_edge = edge
                slot.cov_phase = "mem_waiting"
                # Schedule the memory response.
                response = None
                if self.mem_response_fn is not None:
                    response = self.mem_response_fn(record)
                if (
                    response is None
                    and self.auto_mem
                    and slot.request.s2xlate in (0, 1)
                ):
                    response = (self.mem_response_delay, self.mem_default_value)
                if response is not None:
                    delay, value = response
                    delay = max(1, int(delay))
                    self._mem_pending.append(
                        {"due_edge": edge + delay, "id": slot_id, "value": int(value)}
                    )
                self._cov(
                    cov.sample_read_issue,
                    event="issue_first",
                    slot=slot_id,
                    mask_state="unmasked_slot_granted",
                    bypass_kind="na",
                    flush_latch="na",
                )
                masked_present = any(
                    self.mem_mask[s.slot]
                    for s in self.slots.values()
                    if s.slot != slot_id
                    and s.read_candidate
                    and not s.mem_issued
                    and not s.mem_returned
                )
                if masked_present:
                    self._cov(cov.sample_read_issue, event="mask_blocks_slot")
                    self._cov(cov.sample_read_issue, mask_state="masked_slot_excluded")
                same_high_diff_mode = any(
                    s.slot != slot_id
                    and s.read_candidate
                    and not s.mem_issued
                    and not s.mem_returned
                    and (s.request.vpn >> 3) == (slot.request.vpn >> 3)
                    and s.request.s2xlate != slot.request.s2xlate
                    for s in self.slots.values()
                )
                diff_high_same_mode = any(
                    s.slot != slot_id
                    and s.read_candidate
                    and not s.mem_issued
                    and not s.mem_returned
                    and s.request.s2xlate == slot.request.s2xlate
                    and (s.request.vpn >> 3) != (slot.request.vpn >> 3)
                    for s in self.slots.values()
                )
                if same_high_diff_mode:
                    self._cov(cov.sample_read_issue, event="no_share_diff_s2xlate")
                if diff_high_same_mode:
                    self._cov(cov.sample_read_issue, event="no_share_diff_vpn_high")
                self._cov_last_issue = {
                    "edge": edge,
                    "slot": slot_id,
                    "key": (slot.request.vpn >> 3, slot.request.s2xlate),
                    "source": slot.request.source,
                    "ppn": slot.request.ppn,
                    "wait_id": slot.wait_id,
                }
                if slot.request.s2xlate == 3 and slot.cov_first_resp is not None:
                    level = int(slot.cov_first_resp.get("level", 0)) & 0x3
                    n_flag = int(slot.cov_first_resp.get("n", 0)) & 0x1
                    self._cov(cov.sample_read_value, level=level)
                    if level == 0:
                        self._cov(
                            cov.sample_read_value,
                            l0_n_replace=(
                                "l0_n1_replace_low4" if n_flag else "l0_n0_no_replace"
                            ),
                        )
                eligible = sorted(
                    {
                        s.slot
                        for s in self.slots.values()
                        if s.read_candidate
                        and not s.mem_issued
                        and not s.mem_returned
                        and not self.mem_mask[s.slot]
                    }
                    | {slot_id}
                )
                prior = (
                    self._cov_mem_last_grant
                    if self._cov_mem_last_grant is not None
                    else 0
                )
                expected = next(
                    (
                        idx
                        for offset in range(1, SLOT_COUNT + 1)
                        for idx in [(prior + offset) % SLOT_COUNT]
                        if idx in eligible
                    ),
                    None,
                )
                if expected == slot_id:
                    if self._cov_mem_reset_check:
                        self._cov(
                            cov.sample_flush,
                            reset_event="reset_cleared_arb_history",
                        )
                        self._cov(cov.sample_flush, arb_history="reset_clears_history")
                        self._cov_mem_reset_check = False
                    if self._cov_mem_flush_check:
                        self._cov(
                            cov.sample_flush, arb_history="flush_preserves_history"
                        )
                        self._cov_mem_flush_check = False
                self._cov_mem_last_grant = slot_id
                self._cov_mem_grants_since_reset += 1
        elif mem_valid and not mem_ready:
            self._cov(cov.sample_read_issue, event="backpressure_no_issue", slot=-1)

        # 4. Same-key sharing after issue (covers waiting and same-edge issue).
        for slot in list(self.slots.values()):
            if not slot.read_candidate or slot.mem_issued or slot.mem_returned:
                continue
            key = (slot.request.vpn >> 3, slot.request.s2xlate)
            peers = [
                peer
                for peer in self.slots.values()
                if peer.slot != slot.slot
                and peer.mem_issued
                and not peer.mem_returned
                and peer.wait_id is not None
                and (peer.request.vpn >> 3, peer.request.s2xlate) == key
            ]
            if peers:
                wait_id = 0
                for peer in peers:
                    wait_id |= peer.wait_id
                slot.wait_id = wait_id
                slot.mem_issued = True
                slot.shared = True
                self._cov(cov.sample_env_legal, rule="share_checked", legal=True)
                self._cov(cov.sample_read_issue, event="share_wait_merge")
                if (
                    slot.request.source != peers[0].request.source
                    or slot.request.ppn != peers[0].request.ppn
                ):
                    self._cov(
                        cov.sample_read_issue,
                        event="source_ppn_diff_still_share",
                    )

        # 5. Result handshake / backpressure.
        if out_valid:
            id4 = out("io_out_bits_id")
            slot_id = id4 & 0x7
            slot = self.slots.get(slot_id)
            if (
                slot is None
                or id4 != slot_id
                or slot.released
                or (
                    slot.expected_result is None
                    and self._allowed_checks is not None
                    and "M-SLOT-RESULT" in self._allowed_checks
                )
            ):
                self._check(
                    "M-SLOT-RESULT",
                    expected={"deliverable_slot": True, "id": slot_id},
                    actual={
                        "deliverable_slot": False,
                        "id": id4,
                        "occupied": sorted(self.slots),
                    },
                )
            elif (
                slot.expected_result is not None
                and slot_id not in deliverable_before
            ):
                self._check(
                    "M-SLOT-RESULT",
                    expected={"deliverable_slot": True, "id": slot_id},
                    actual={
                        "deliverable_slot": False,
                        "id": id4,
                        "occupied": sorted(self.slots),
                    },
                )
            elif out_ready:
                missing: dict[str, tuple[int, int]] = {}
                if slot.expected_result is not None:
                    missing = compare_result_fields(
                        lambda cid, exp, act: self._check(cid, expected=exp, actual=act),
                        "M-SLOT-RESULT",
                        slot.expected_result,
                        snap,
                    )
                    sampled_widths = {
                        name: int(getattr(snap[name], "width", 0))
                        for name in slot.expected_result
                    }
                    spec_widths = {
                        name: int(SPEC_PORT_WIDTHS.get(name, sampled_widths[name]))
                        for name in slot.expected_result
                    }
                else:
                    sampled_widths = {}
                    spec_widths = {}
                record = {
                    "kind": "response",
                    "edge": edge,
                    "slot": slot_id,
                    "expected": slot.expected_result,
                    "sampled_widths": sampled_widths,
                    "spec_widths": spec_widths,
                    "missing_bits": missing,
                    "snapshot": snap,
                }
                slot.released = True
                slot.release_edge = edge
                self.result_records.append(record)
                self._result_queue.append(record)
                event.result_handshake = record
                enable_str = "enabled" if self._bitmap_enable() else "disabled"
                cf_str: str | None = None
                if slot.cov_bitmap_cf is not None:
                    cf_str = "cf1" if slot.cov_bitmap_cf else "cf0"
                    self._cov(
                        cov.sample_bitmap,
                        enable=enable_str,
                        cf=cf_str,
                    )
                af_val = out("io_out_bits_af")
                if slot.pmp_fault or slot.cov_pmp1_fault:
                    cause = "protect_af" if af_val else "no_af"
                elif slot.cov_bitmap_cf is not None:
                    if af_val:
                        cause = (
                            "cf_af_enabled"
                            if (enable_str == "enabled" and cf_str == "cf1")
                            else "na"
                        )
                    else:
                        cause = (
                            "cf_ignored_disabled"
                            if (enable_str == "disabled" and cf_str == "cf1")
                            else "no_af"
                        )
                else:
                    cause = "no_af" if af_val == 0 else "na"
                if cause in (
                    "no_af",
                    "protect_af",
                    "cf_af_enabled",
                    "cf_ignored_disabled",
                ):
                    self._cov(cov.sample_bitmap, af_cause=cause)
                self.slots.pop(slot_id, None)
                self._cov(cov.sample_slot_event, event="result_handshake", release_slot=slot_id)
            else:
                self._cov(cov.sample_slot_event, event="result_backpressured", release_slot=-1)

        # 6. Cache candidate classification (observed cache_valid snapshot).
        if cache_valid:
            cand_kind, _ = self._cov_cache_candidate_present()
            if cand_kind == "result":
                self._cov(cov.sample_slot_event, event="cache_candidate_result")
            elif cand_kind == "bitmap":
                self._cov(cov.sample_slot_event, event="cache_candidate_bitmap")
            elif cand_kind == "last_hptw":
                self._cov(cov.sample_slot_event, event="cache_candidate_last_hptw")
        elif cache_ready:
            self._cov(cov.sample_slot_event, event="no_candidate_idle")

        # 6. Cache handshake.
        if cache_valid and cache_ready:
            cache_vpn = out("io_cache_bits_vpn")
            cache_s2xlate = out("io_cache_bits_s2xlate")
            cache_source = out("io_cache_bits_source")
            record = {
                "edge": edge,
                "vpn": cache_vpn,
                "s2xlate": cache_s2xlate,
                "source": cache_source,
            }
            matches = [
                sid
                for sid, rec in self.slots.items()
                if rec.request.vpn == cache_vpn
                and rec.request.s2xlate == cache_s2xlate
                and rec.request.source == cache_source
            ]
            released = matches[0] if len(matches) == 1 else -1
            if released >= 0:
                slot_record = self.slots.pop(released)
                slot_record.released = True
                slot_record.release_edge = edge
                record["released_slot"] = released
            self.cache_records.append(record)
            event.cache_handshake = record
            self._cov(cov.sample_slot_event, event="cache_handshake", release_slot=released)

        # 6b. HPTW request/response observation and service responder.
        hptw_valid = out("io_hptw_req_valid")
        if hptw_valid and hptw_ready:
            hptw_id = out("io_hptw_req_bits_id")
            record = {
                "edge": edge,
                "source": out("io_hptw_req_bits_source"),
                "id": hptw_id,
                "gvpn": out("io_hptw_req_bits_gvpn"),
            }
            self.hptw_req_records.append(record)
            event.hptw_handshake = record
            slot = self.slots.get(hptw_id & 0x7)
            first_candidates = [
                s for s in self.slots.values() if s.cov_phase == "first_pending"
            ]
            last_candidates = [
                s for s in self.slots.values() if s.cov_phase == "last_pending"
            ]
            if first_candidates and last_candidates:
                candidate_class = "both"
            elif first_candidates:
                candidate_class = "first_only"
            elif last_candidates:
                candidate_class = "last_only"
            else:
                candidate_class = "na"
            grant_class = "na"
            payload_source = "na"
            if slot is not None:
                if slot.cov_phase == "first_pending":
                    grant_class = "first"
                    payload_source = "from_entry_ppn"
                elif slot.cov_phase == "last_pending":
                    grant_class = "last"
                    payload_source = "from_pte_ppn"
                elif slot.cov_mem_returned_edge is not None:
                    payload_source = "from_pte_ppn"
                else:
                    payload_source = "from_entry_ppn"
            self._cov(
                cov.sample_hyp_request,
                phase="ready_high_valid",
                candidate_class=candidate_class,
                grant_class=grant_class,
                grant_slot=hptw_id,
                payload_source=payload_source,
            )
            if slot is not None:
                if grant_class == "first":
                    slot.cov_phase = "first_waiting"
                elif grant_class == "last":
                    slot.cov_phase = "last_waiting"
            if self.hptw_response_fn is not None:
                response = self.hptw_response_fn(record)
                if response:
                    payload = dict(response)
                    delay = max(1, int(payload.pop("delay", 1)))
                    payload.setdefault("id", hptw_id)
                    self._hptw_pending.append({"due_edge": edge + delay, **payload})
        elif hptw_ready and not hptw_valid:
            self._cov(cov.sample_hyp_request, phase="ready_high_flushed" if event.flush_active else "na")
        elif not hptw_ready:
            self._cov(cov.sample_hyp_request, phase="ready_low_no_valid")

        hptw_resp = self._hptw_resp_this_edge
        if hptw_resp is not None:
            resp_id = int(hptw_resp.get("id", 0))
            resp_tag = int(hptw_resp.get("tag", 0))
            wait_slot = None
            for s in self.slots.values():
                if s.cov_phase in ("first_waiting", "last_waiting") and (resp_id & 0x7) == s.slot:
                    wait_slot = s
                    break
            if wait_slot is None:
                resp_match = "wrong_id"
            else:
                expected_page = (
                    wait_slot.request.ppn
                    if wait_slot.cov_phase == "first_waiting"
                    else (wait_slot.cov_pte_page or 0)
                )
                if (expected_page >> 38) != 0 or resp_tag != (expected_page & ((1 << 38) - 1)):
                    resp_match = "wrong_tag"
                else:
                    resp_match = "match"
            self._cov(cov.sample_hyp_request, resp_match=resp_match)
            gpf = int(hptw_resp.get("gpf", 0))
            gaf = int(hptw_resp.get("gaf", 0))
            perm_r = int(hptw_resp.get("perm_r", 0))
            if resp_match == "match" and wait_slot is not None:
                if wait_slot.cov_phase == "first_waiting":
                    wait_slot.cov_first_resp = dict(hptw_resp)
                    wait_slot.cov_first_resp_edge = edge
                    if gpf:
                        first_fault = "gpf"
                    elif gaf:
                        first_fault = "gaf"
                    elif not perm_r:
                        first_fault = "no_read_perm_gpf"
                    else:
                        first_fault = "none"
                    self._cov(cov.sample_hyp_fault, first_fault_kind=first_fault)
                    if first_fault == "none":
                        wait_slot.cov_phase = "pmp1_pending"
                    else:
                        wait_slot.cov_phase = "deliverable"
                elif wait_slot.cov_phase == "last_waiting":
                    wait_slot.cov_last_resp = dict(hptw_resp)
                    if gpf and gaf:
                        last_fault = "both"
                    elif gpf:
                        last_fault = "gpf"
                    elif gaf:
                        last_fault = "gaf"
                    else:
                        last_fault = "none"
                    self._cov(cov.sample_hyp_fault, last_fault_kind=last_fault)
                    wait_slot.cov_phase = "deliverable"

        # 6c. Bitmap request/response observation and service responder.
        bitmap_valid = out("io_bitmap_req_valid")
        bitmap_req_id = out("io_bitmap_req_bits_id")
        if bitmap_valid and bitmap_ready:
            record = {
                "edge": edge,
                "bmppn": out("io_bitmap_req_bits_bmppn"),
                "id": bitmap_req_id,
                "vpn": out("io_bitmap_req_bits_vpn"),
                "way_info": out("io_bitmap_req_bits_way_info"),
                "s2xlate": out("io_bitmap_req_bits_s2xlate"),
                "n": out("io_bitmap_req_bits_n"),
            }
            self.bitmap_req_records.append(record)
            event.bitmap_handshake = record
            slot = self.slots.get(bitmap_req_id & 0x7)
            source_kind = "jmp_entry" if (slot is not None and slot.request.jmp_bitmap_check) else "read_derived"
            if (
                source_kind == "read_derived"
                and slot is not None
                and slot.cov_way_at_buffer is not None
                and self.l0_way_info != slot.cov_way_at_buffer
                and record["way_info"] == slot.cov_way_at_buffer
            ):
                self._cov(cov.sample_read_value, way_info_latch="changed_after_latch")
            pending_slots = [
                s for s in self.slots.values() if s.cov_phase == "bitmap_pending"
            ]
            granted_bmppn = slot.cov_bmppn if slot is not None else None
            if slot is not None and granted_bmppn is None:
                granted_bmppn = self._cov_bitmap_page36(slot)
                slot.cov_bmppn = granted_bmppn
            same_page_peers = [
                s
                for s in pending_slots
                if slot is not None
                and s.slot != slot.slot
                and s.cov_bmppn is not None
                and s.cov_bmppn == granted_bmppn
            ]
            diff_page_peers = [
                s
                for s in pending_slots
                if slot is not None
                and s.slot != slot.slot
                and s.cov_bmppn != granted_bmppn
            ]
            if same_page_peers:
                share_kind = "shared_same_page"
            elif diff_page_peers:
                share_kind = "not_shared_diff_page"
            else:
                share_kind = "single"
            grant_slot = bitmap_req_id & 0x7
            group = "high_group" if grant_slot >= 3 else "low_group"
            low_valids = 0
            high_valids = 0
            for s in pending_slots:
                if s.slot >= 3:
                    high_valids |= 1 << (s.slot - 3)
                else:
                    low_valids |= 1 << s.slot
            both_valid = bool(low_valids and high_valids)
            grp_key = "high" if group == "high_group" else "low"
            st = self._cov_bitmap_group_state[grp_key]
            valids = high_valids if group == "high_group" else low_valids
            chosen_index = (
                (grant_slot - 3) if group == "high_group" else grant_slot
            )
            chosen_oh = (1 << chosen_index) if 0 <= chosen_index < 3 else 0
            rr_sel = self._cov_fast_arb_rr_sel(st["rr"], st["pending"])
            within_turn = (
                "within_group_history_hit"
                if (rr_sel & valids)
                else "within_group_fallback_low"
            )
            enable_str = "enabled" if self._bitmap_enable() else "disabled"
            self._cov(
                cov.sample_bitmap,
                source=source_kind,
                enable=enable_str,
                arb_group=group,
                arb_turn=within_turn,
                req_phase="handshaked",
                share_kind=share_kind,
            )
            if both_valid:
                if (
                    self._cov_bitmap_reset_pending
                    and self._cov_bitmap_handshakes_since_reset == 0
                ):
                    cross_turn = (
                        "reset_high_first"
                        if group == "high_group"
                        else "alternate_low"
                    )
                else:
                    cross_turn = (
                        "alternate_high"
                        if group == "high_group"
                        else "alternate_low"
                    )
                self._cov(cov.sample_bitmap, arb_group=group, arb_turn=cross_turn)
            if chosen_oh:
                st["pending"] = valids & ~chosen_oh
                new_rr = 0
                if chosen_oh & 0b110:
                    new_rr |= 1 << 2
                if chosen_oh & 0b001:
                    new_rr |= 1 << 1
                st["rr"] = new_rr
            final_low = bool(
                (low_valids & high_valids & self._cov_bitmap_sel_low)
                or (low_valids and not high_valids)
            )
            if final_low:
                self._cov_bitmap_sel_low = not bool(high_valids)
            else:
                self._cov_bitmap_sel_low = bool(low_valids)
            self._cov_bitmap_reset_pending = False
            self._cov_bitmap_handshakes_since_reset += 1
            if slot is not None and slot.cov_phase == "bitmap_pending":
                slot.cov_phase = "bitmap_waiting"
                slot.cov_bitmap_wait_id = grant_slot
                slot.cov_bitmap_source = source_kind
                slot.cov_bitmap_cf = None
            for peer in same_page_peers:
                peer.cov_phase = "bitmap_waiting"
                peer.cov_bitmap_wait_id = grant_slot
                peer.cov_bitmap_source = source_kind
                peer.cov_bitmap_cf = None
            if self.bitmap_response_fn is not None:
                response = self.bitmap_response_fn(record)
                if response:
                    payload = dict(response)
                    delay = max(1, int(payload.pop("delay", 1)))
                    payload.setdefault("id", bitmap_req_id)
                    self._bitmap_pending.append({"due_edge": edge + delay, **payload})
        elif bitmap_valid and not bitmap_ready:
            self._cov(cov.sample_bitmap, req_phase="backpressured")

        if bitmap_resp_valid and out("io_bitmap_resp_ready"):
            resp_id = self.ports.input_value("bitmap", "io_bitmap_resp_bits_id")
            resp_cf = self.ports.input_value("bitmap", "io_bitmap_resp_bits_cf")
            waiting_ids = {
                s.cov_bitmap_wait_id
                for s in self.slots.values()
                if s.cov_phase == "bitmap_waiting"
                and s.cov_bitmap_wait_id is not None
            }
            matched = resp_id in waiting_ids
            record = {
                "edge": edge,
                "id": resp_id,
                "cf": resp_cf,
            }
            event.bitmap_resp_handshake = record
            self._cov(
                cov.sample_bitmap,
                resp_id_match="matched" if matched else "mismatched",
                enable="enabled" if self._bitmap_enable() else "disabled",
            )
            if matched:
                for s in self.slots.values():
                    if (
                        s.cov_phase == "bitmap_waiting"
                        and s.cov_bitmap_wait_id == resp_id
                    ):
                        s.cov_bitmap_cf = resp_cf & 1
                        s.cov_phase = "deliverable"
                self._cov(
                    cov.sample_bitmap,
                    cf="cf1" if (resp_cf & 1) else "cf0",
                )
            self._bitmap_active = None

        # 7. Entry accept or full-slot wait.
        if entry_valid and in_ready:
            request = self._entry_request_from_inputs()
            enq_ptr = out("io_mem_enq_ptr")
            expected_slot = free_before[0] if free_before else None
            if expected_slot is None:
                self._check(
                    "M-SLOT-ALLOC",
                    expected={"free_slot": True},
                    actual={"free_slot": False, "in_ready": in_ready},
                )
            else:
                self._check(
                    "M-SLOT-ALLOC",
                    expected={"enq_ptr": expected_slot},
                    actual={"enq_ptr": enq_ptr},
                )
                if event.flush_active:
                    self._cov(
                        cov.sample_slot_event,
                        event="accept_empty",
                        alloc_slot=expected_slot,
                        full_wait="none",
                    )
                else:
                    slot = SlotRecord(slot=expected_slot, request=request, accept_edge=edge)
                    if request.jmp_bitmap_check:
                        slot.cov_phase = "bitmap_pending"
                        slot.cov_bmppn = self._cov_bitmap_page36(slot)
                    elif request.s2xlate in (0, 1):
                        slot.cov_phase = "pmp_pending"
                    elif request.s2xlate == 3:
                        slot.cov_phase = "first_pending"
                    else:
                        slot.cov_phase = "accepted"
                    slot.cov_config_at_accept = dict(cur_cfg)
                    self.slots[expected_slot] = slot
                    accept_record = {
                        "kind": "accepted",
                        "edge": edge,
                        "slot": expected_slot,
                        "request": request,
                    }
                    self.entry_records.append(accept_record)
                    event.entry_accept = accept_record
                    self._cov(
                        cov.sample_slot_event,
                        event="accept_empty",
                        alloc_slot=expected_slot,
                        full_wait="none",
                    )
                    if self._cov_reset_release_pending:
                        self._cov(cov.sample_flush, reset_event="reset_released_accept")
                        self._cov_reset_release_pending = False
                    if (
                        self._cov_flush_recovery_pending
                        and self._cov_last_flush_source is not None
                    ):
                        self._cov(
                            cov.sample_flush,
                            source=self._cov_last_flush_source,
                            phase="recovered",
                            cancel_effect="recovered_new_accept",
                        )
                        self._cov_flush_recovery_pending = False
                    share_peer = None
                    if (
                        self._cov_last_issue is not None
                        and self._cov_last_issue.get("edge") == edge
                        and not request.jmp_bitmap_check
                        and request.s2xlate == self._cov_last_issue["key"][1]
                        and (request.vpn >> 3) == self._cov_last_issue["key"][0]
                    ):
                        issued_slot = self.slots.get(self._cov_last_issue["slot"])
                        if issued_slot is not None and issued_slot.slot != slot.slot:
                            share_peer = issued_slot
                    if share_peer is not None:
                        slot.wait_id = self._cov_last_issue["wait_id"]
                        slot.mem_issued = True
                        slot.shared = True
                        self._cov(cov.sample_read_issue, event="share_same_cycle")
                        if (
                            request.source != share_peer.request.source
                            or request.ppn != share_peer.request.ppn
                        ):
                            self._cov(
                                cov.sample_read_issue,
                                event="source_ppn_diff_still_share",
                            )
                        self._cov(
                            cov.sample_slot_event,
                            event="share_opportunity_no_cache",
                        )
                    if (
                        self._mem_resp_this_edge is not None
                        and not request.jmp_bitmap_check
                    ):
                        resp_id = int(self._mem_resp_this_edge["id"])
                        resp_value = int(self._mem_resp_this_edge["value"])
                        return_peers = [
                            s
                            for s in self.slots.values()
                            if s.slot != slot.slot
                            and self._cov_share_key(s) == self._cov_share_key(slot)
                            and s.wait_id == resp_id
                            and s.cov_mem_returned_edge == edge
                        ]
                        if return_peers:
                            latch_state = (
                                "latch_high"
                                if self.flush_latch[resp_id]
                                else "latch_low"
                            )
                            if self.flush_latch[resp_id]:
                                bypass_kind = "blocked_by_latch"
                            elif request.s2xlate in (0, 1):
                                bypass_kind = (
                                    "bitmap"
                                    if self._bitmap_enable()
                                    else "direct_result"
                                )
                            elif request.s2xlate == 3:
                                pte_new = extract_pte(resp_value, request.vpn)
                                reason_new, range_new, _ = self._cov_pte_gate(
                                    pte_new, request
                                )
                                blocked_new = reason_new != "pass" or range_new in (
                                    "mode8_out",
                                    "mode9_out",
                                )
                                if blocked_new:
                                    bypass_kind = (
                                        "bitmap"
                                        if self._bitmap_enable()
                                        else "direct_result"
                                    )
                                else:
                                    bypass_kind = "last_hptw"
                            else:
                                bypass_kind = "no_bypass"
                            if bypass_kind == "bitmap":
                                slot.pte = extract_pte(resp_value, request.vpn)
                                slot.mem_returned = True
                                slot.cov_mem_returned_edge = edge
                                slot.cov_phase = "bitmap_pending"
                                slot.cov_bmppn = self._cov_bitmap_page36(slot)
                                slot.mem_issued = True
                                slot.wait_id = resp_id
                                slot.shared = True
                            elif bypass_kind == "last_hptw":
                                slot.pte = extract_pte(resp_value, request.vpn)
                                slot.cov_pte_page = (slot.pte >> 10) & (
                                    (1 << 44) - 1
                                )
                                slot.mem_returned = True
                                slot.cov_mem_returned_edge = edge
                                slot.cov_phase = "last_pending"
                                slot.mem_issued = True
                                slot.wait_id = resp_id
                                slot.shared = True
                            elif bypass_kind == "direct_result":
                                slot.pte = extract_pte(resp_value, request.vpn)
                                slot.mem_returned = True
                                slot.cov_mem_returned_edge = edge
                                slot.cov_phase = "deliverable"
                                slot.mem_issued = True
                                slot.wait_id = resp_id
                                slot.shared = True
                            self._cov(
                                cov.sample_read_issue,
                                bypass_kind=bypass_kind,
                                flush_latch=latch_state,
                            )
                        else:
                            latch_state = (
                                "latch_high"
                                if self.flush_latch[resp_id]
                                else "latch_low"
                            )
                            self._cov(
                                cov.sample_read_issue,
                                bypass_kind="no_bypass",
                                flush_latch=latch_state,
                            )
                    elif not request.jmp_bitmap_check and self._mem_resp_this_edge is None:
                        latch_state = "latch_low"
                        for peer in self.slots.values():
                            if (
                                peer.slot != slot.slot
                                and self._cov_share_key(peer) == self._cov_share_key(slot)
                                and peer.wait_id is not None
                                and self.flush_latch[peer.wait_id]
                            ):
                                latch_state = "latch_high"
                                break
                        self._cov(
                            cov.sample_read_issue,
                            bypass_kind="no_bypass",
                            flush_latch=latch_state,
                        )
        elif entry_valid and not in_ready:
            full_wait = "wait_with_handshake" if (out_handshake_pre or cache_handshake_pre) else "wait_no_handshake"
            event.entry_full_wait = full_wait
            self._cov(
                cov.sample_slot_event,
                event="full_reject_same_release" if (out_handshake_pre or cache_handshake_pre) else "full_reject_no_release",
                full_wait=full_wait,
            )

        # 8. Flush clears all remaining slots at this edge.
        if event.flush_active:
            src = event.flush_source or "na"
            self._check(
                "M-FLUSH-GATE",
                expected={"mem_req_valid": 0, "hptw_req_valid": 0, "bitmap_req_valid": 0},
                actual={
                    "mem_req_valid": mem_valid,
                    "hptw_req_valid": out("io_hptw_req_valid"),
                    "bitmap_req_valid": out("io_bitmap_req_valid"),
                },
            )
            self._cov(cov.sample_flush, source=src, phase="during")
            mem_candidate = any(
                s.cov_phase in ("read_ready", "mem_waiting")
                for s in self.slots.values()
            )
            hptw_candidate = any(
                s.cov_phase in ("first_pending", "last_pending")
                for s in self.slots.values()
            )
            bitmap_candidate = any(
                s.cov_phase == "bitmap_pending" for s in self.slots.values()
            )
            if mem_candidate and mem_valid == 0:
                self._cov(
                    cov.sample_flush,
                    source=src,
                    phase="during",
                    target_masked="mem_masked",
                )
            if hptw_candidate and out("io_hptw_req_valid") == 0:
                self._cov(
                    cov.sample_flush,
                    source=src,
                    phase="during",
                    target_masked="hptw_masked",
                )
            if bitmap_candidate and out("io_bitmap_req_valid") == 0:
                self._cov(
                    cov.sample_flush,
                    source=src,
                    phase="during",
                    target_masked="bitmap_masked",
                )
            if entry_valid and in_ready:
                self._cov(
                    cov.sample_flush,
                    source=src,
                    phase="during",
                    cancel_effect="entry_hs_dropped",
                )
            if in_ready == 1 and len(self.slots) < SLOT_COUNT:
                self._cov(
                    cov.sample_flush,
                    source=src,
                    phase="during",
                    ready_preserved="entry_ready_preserved",
                )
            if out_valid == 1 and any(
                s.cov_phase == "deliverable" or s.expected_result is not None
                for s in self.slots.values()
            ):
                self._cov(
                    cov.sample_flush,
                    source=src,
                    phase="during",
                    ready_preserved="out_valid_preserved",
                )
            cand_kind, _ = self._cov_cache_candidate_present()
            if cache_valid == 1 and cand_kind in ("result", "bitmap", "last_hptw"):
                self._cov(
                    cov.sample_flush,
                    source=src,
                    phase="during",
                    ready_preserved="cache_valid_preserved",
                )
            if out("io_bitmap_resp_ready") == 1 and any(
                s.cov_phase == "bitmap_waiting" for s in self.slots.values()
            ):
                self._cov(
                    cov.sample_flush,
                    source=src,
                    phase="during",
                    ready_preserved="bitmap_resp_ready_preserved",
                )
            cancelled = len(self.slots)
            self._cov_flush_after = {
                "edge": edge,
                "source": src,
                "cancelled": cancelled,
                "had_out_valid": bool(out_valid),
                "had_cache_valid": bool(cache_valid),
            }
            if cancelled and src != "na":
                self._cov_last_flush_source = src
                self._cov_flush_recovery_pending = True
            if (
                self._cov_mem_last_grant is not None
                and self._cov_mem_grants_since_reset > 0
            ):
                self._cov_mem_flush_check = True
            self.slots.clear()

        # 9. Buffer indicator timing coverage and per-slot consecutive suppression.
        consecutive = [index for index in range(SLOT_COUNT) if buffer_bits[index] and self._prev_buffer_bits[index]]
        if consecutive:
            self._check(
                "M-READ-BUFFER",
                expected={"consecutive_buffer_high": 0},
                actual={"consecutive_buffer_high": 1, "slots": consecutive},
            )
        if event.buffer_any:
            self._cov(cov.sample_read_value, buffer_indicator="buffer_high")
            for index in range(SLOT_COUNT):
                if buffer_bits[index]:
                    bslot = self.slots.get(index)
                    if bslot is not None and not bslot.request.jmp_bitmap_check:
                        bslot.cov_way_at_buffer = self.l0_way_info
                        self._cov(
                            cov.sample_read_value,
                            way_info_latch="latched_on_buffer",
                        )
        elif self._prev_buffer_any:
            self._cov(cov.sample_read_value, buffer_indicator="buffer_suppressed_consecutive")
        self._prev_buffer_any = event.buffer_any
        self._prev_buffer_bits = buffer_bits

        # 10. Performance observation coverage (observed nonzero only).
        for index, name in enumerate(
            ("entry_handshake", "entry_blocked", "public_read_handshake", "waiting_slots")
        ):
            if event.perf[index]:
                self._cov(cov.sample_perf, event_seen=name)

        if (
            self._cov_flush_after is not None
            and self._cov_flush_after.get("edge") != edge
        ):
            info = self._cov_flush_after
            self._cov_flush_after = None
            src = info["source"]
            post_out_valid = out("io_out_valid")
            post_cache_valid = out("io_cache_valid")
            base_effect = (
                "old_result_invalid"
                if (info["had_out_valid"] and post_out_valid == 0)
                else "na"
            )
            self._cov(
                cov.sample_flush,
                source=src,
                phase="after",
                cancel_effect=base_effect,
            )
            if info["had_cache_valid"] and post_cache_valid == 0:
                self._cov(
                    cov.sample_flush,
                    source=src,
                    phase="after",
                    cancel_effect="old_cache_invalid",
                )

        self._cov_prev_config = cur_cfg

        # Legal-domain offer tracking for the next edge.
        if entry_valid and not in_ready and not event.flush_active:
            self._prev_offer = (self.ports.input_channel_state("entry"), edge)
        else:
            self._prev_offer = None

        return event


__all__ = [
    "PortInfo",
    "LLPTWPorts",
    "INPUT_CHANNELS",
    "OUTPUT_CHANNELS",
    "flatten_port_metadata",
    "load_port_catalog",
    "EntryRequest",
    "SlotRecord",
    "CycleEvent",
    "LLPTWEnv",
    "SPEC_PORT_WIDTHS",
    "direct_pmp_addr",
    "extract_pte",
    "minimal_legal_request",
    "expected_direct_result",
    "masked_result_fields",
    "compare_result_fields",
]
