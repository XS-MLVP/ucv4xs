"""Port binding wrapper for the UncacheEntry_1 test environment.

The wrapper binds every exported DUT port exactly once through Toffee
Bundle/Field objects.  Binding checks the physical port name, declared width
and actual direction against the design specification before returning the
channel bundles.  Missing fields, width mismatches, direction changes and
double ownership raise immediately instead of being padded with defaults.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, fields
from types import SimpleNamespace
from typing import Any, Mapping

from toffee import (
    Bundle,
    CombStable,
    FallingEdge,
    Field,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
)

# Design-specification / RTL port widths (UncacheEntry_1.sv:46-144).
INPUT_WIDTHS: dict[str, int] = {
    "clock": 1,
    "reset": 1,
    "io_redirect_valid": 1,
    "io_redirect_bits_level": 1,
    "io_redirect_bits_robIdx_flag": 1,
    "io_redirect_bits_robIdx_value": 8,
    "io_redirect_bits_robIdx_isFormer": 1,
    "io_rob_pendingPtr_flag": 1,
    "io_rob_pendingPtr_value": 8,
    "io_rob_pendingPtr_isFormer": 1,
    "io_req_valid": 1,
    "io_req_bits_uop_exceptionVec_23": 1,
    "io_req_bits_uop_exceptionVec_21": 1,
    "io_req_bits_uop_exceptionVec_15": 1,
    "io_req_bits_uop_exceptionVec_13": 1,
    "io_req_bits_uop_exceptionVec_7": 1,
    "io_req_bits_uop_exceptionVec_6": 1,
    "io_req_bits_uop_exceptionVec_4": 1,
    "io_req_bits_uop_exceptionVec_3": 1,
    "io_req_bits_uop_robIdx_flag": 1,
    "io_req_bits_uop_robIdx_value": 8,
    "io_req_bits_uop_robIdx_isFormer": 1,
    "io_req_bits_uop_lqIdx_flag": 1,
    "io_req_bits_uop_lqIdx_value": 7,
    "io_req_bits_vaddr": 50,
    "io_req_bits_fullva": 64,
    "io_req_bits_paddr": 48,
    "io_req_bits_gpaddr": 64,
    "io_req_bits_mask": 16,
    "io_req_bits_nc": 1,
    "io_req_bits_mmio": 1,
    "io_req_bits_memBackTypeMM": 1,
    "io_req_bits_isHyper": 1,
    "io_req_bits_isForVSnonLeafPTE": 1,
    "io_mmioWakeup_ready": 1,
    "io_mmioOut_ready": 1,
    "io_ncWakeup_ready": 1,
    "io_ncOut_ready": 1,
    "io_uncache_req_ready": 1,
    "io_uncache_idResp_valid": 1,
    "io_uncache_idResp_bits_mid": 7,
    "io_uncache_idResp_bits_sid": 4,
    "io_uncache_resp_valid": 1,
    "io_uncache_resp_bits_data": 64,
    "io_uncache_resp_bits_error": 1,
    "io_uncache_resp_bits_nderr": 1,
}

OUTPUT_WIDTHS: dict[str, int] = {
    "io_allocated": 1,
    "io_mmioSelect": 1,
    "io_slaveId_valid": 1,
    "io_slaveId_bits": 4,
    "io_mmioWakeup_valid": 1,
    "io_mmioWakeup_bits_flag": 1,
    "io_mmioWakeup_bits_value": 7,
    "io_mmioOut_valid": 1,
    "io_mmioOut_bits_uop_exceptionVec_19": 1,
    "io_mmioOut_bits_uop_exceptionVec_5": 1,
    "io_mmioOut_bits_uop_lqIdx_flag": 1,
    "io_mmioOut_bits_uop_lqIdx_value": 7,
    "io_mmioOut_bits_debug_paddr": 48,
    "io_mmioRawData_lqData": 64,
    "io_ncWakeup_valid": 1,
    "io_ncWakeup_bits_flag": 1,
    "io_ncWakeup_bits_value": 7,
    "io_ncOut_valid": 1,
    "io_ncOut_bits_uop_exceptionVec_19": 1,
    "io_ncOut_bits_uop_exceptionVec_5": 1,
    "io_ncOut_bits_uop_lqIdx_flag": 1,
    "io_ncOut_bits_uop_lqIdx_value": 7,
    "io_ncOut_bits_paddr": 48,
    "io_ncOut_bits_data": 64,
    "io_uncache_req_valid": 1,
    "io_uncache_req_bits_robIdx_flag": 1,
    "io_uncache_req_bits_robIdx_value": 8,
    "io_uncache_req_bits_robIdx_isFormer": 1,
    "io_uncache_req_bits_addr": 48,
    "io_uncache_req_bits_vaddr": 50,
    "io_uncache_req_bits_mask": 8,
    "io_uncache_req_bits_nc": 1,
    "io_uncache_req_bits_memBackTypeMM": 1,
    "io_exception_valid": 1,
    "io_exception_bits_uop_exceptionVec_23": 1,
    "io_exception_bits_uop_exceptionVec_21": 1,
    "io_exception_bits_uop_exceptionVec_19": 1,
    "io_exception_bits_uop_exceptionVec_15": 1,
    "io_exception_bits_uop_exceptionVec_13": 1,
    "io_exception_bits_uop_exceptionVec_7": 1,
    "io_exception_bits_uop_exceptionVec_6": 1,
    "io_exception_bits_uop_exceptionVec_5": 1,
    "io_exception_bits_uop_exceptionVec_4": 1,
    "io_exception_bits_uop_exceptionVec_3": 1,
    "io_exception_bits_uop_robIdx_flag": 1,
    "io_exception_bits_uop_robIdx_value": 8,
    "io_exception_bits_uop_robIdx_isFormer": 1,
    "io_exception_bits_fullva": 64,
    "io_exception_bits_gpaddr": 64,
    "io_exception_bits_isHyper": 1,
    "io_exception_bits_isForVSnonLeafPTE": 1,
}

# Channel trees: leaves are exact DUT port names.  The nesting mirrors the
# hardware interface groups used by the transaction layer.
INPUT_TREES: dict[str, dict[str, Any]] = {
    "clock": {
        "clock": "clock",
    },
    "control": {
        "reset": "reset",
    },
    "redirect": {
        "valid": "io_redirect_valid",
        "level": "io_redirect_bits_level",
        "robIdx": {
            "flag": "io_redirect_bits_robIdx_flag",
            "value": "io_redirect_bits_robIdx_value",
            "isFormer": "io_redirect_bits_robIdx_isFormer",
        },
    },
    "pendingPtr": {
        "flag": "io_rob_pendingPtr_flag",
        "value": "io_rob_pendingPtr_value",
        "isFormer": "io_rob_pendingPtr_isFormer",
    },
    "req": {
        "valid": "io_req_valid",
        "uop": {
            "exceptionVec_23": "io_req_bits_uop_exceptionVec_23",
            "exceptionVec_21": "io_req_bits_uop_exceptionVec_21",
            "exceptionVec_15": "io_req_bits_uop_exceptionVec_15",
            "exceptionVec_13": "io_req_bits_uop_exceptionVec_13",
            "exceptionVec_7": "io_req_bits_uop_exceptionVec_7",
            "exceptionVec_6": "io_req_bits_uop_exceptionVec_6",
            "exceptionVec_4": "io_req_bits_uop_exceptionVec_4",
            "exceptionVec_3": "io_req_bits_uop_exceptionVec_3",
            "robIdx": {
                "flag": "io_req_bits_uop_robIdx_flag",
                "value": "io_req_bits_uop_robIdx_value",
                "isFormer": "io_req_bits_uop_robIdx_isFormer",
            },
            "lqIdx": {
                "flag": "io_req_bits_uop_lqIdx_flag",
                "value": "io_req_bits_uop_lqIdx_value",
            },
        },
        "vaddr": "io_req_bits_vaddr",
        "fullva": "io_req_bits_fullva",
        "paddr": "io_req_bits_paddr",
        "gpaddr": "io_req_bits_gpaddr",
        "mask": "io_req_bits_mask",
        "nc": "io_req_bits_nc",
        "mmio": "io_req_bits_mmio",
        "memBackTypeMM": "io_req_bits_memBackTypeMM",
        "isHyper": "io_req_bits_isHyper",
        "isForVSnonLeafPTE": "io_req_bits_isForVSnonLeafPTE",
    },
    "idResp": {
        "valid": "io_uncache_idResp_valid",
        "mid": "io_uncache_idResp_bits_mid",
        "sid": "io_uncache_idResp_bits_sid",
    },
    "resp": {
        "valid": "io_uncache_resp_valid",
        "data": "io_uncache_resp_bits_data",
        "error": "io_uncache_resp_bits_error",
        "nderr": "io_uncache_resp_bits_nderr",
    },
    "ready": {
        "mmioWakeup": "io_mmioWakeup_ready",
        "mmioOut": "io_mmioOut_ready",
        "ncWakeup": "io_ncWakeup_ready",
        "ncOut": "io_ncOut_ready",
        "uncacheReq": "io_uncache_req_ready",
    },
}

OUTPUT_TREES: dict[str, dict[str, Any]] = {
    "status": {
        "allocated": "io_allocated",
        "mmioSelect": "io_mmioSelect",
    },
    "slaveId": {
        "valid": "io_slaveId_valid",
        "bits": "io_slaveId_bits",
    },
    "mmioWakeup": {
        "valid": "io_mmioWakeup_valid",
        "bits": {
            "flag": "io_mmioWakeup_bits_flag",
            "value": "io_mmioWakeup_bits_value",
        },
    },
    "mmioOut": {
        "valid": "io_mmioOut_valid",
        "bits": {
            "uop": {
                "exceptionVec_19": "io_mmioOut_bits_uop_exceptionVec_19",
                "exceptionVec_5": "io_mmioOut_bits_uop_exceptionVec_5",
                "lqIdx": {
                    "flag": "io_mmioOut_bits_uop_lqIdx_flag",
                    "value": "io_mmioOut_bits_uop_lqIdx_value",
                },
            },
            "debug_paddr": "io_mmioOut_bits_debug_paddr",
        },
        "rawData": "io_mmioRawData_lqData",
    },
    "ncWakeup": {
        "valid": "io_ncWakeup_valid",
        "bits": {
            "flag": "io_ncWakeup_bits_flag",
            "value": "io_ncWakeup_bits_value",
        },
    },
    "ncOut": {
        "valid": "io_ncOut_valid",
        "bits": {
            "uop": {
                "exceptionVec_19": "io_ncOut_bits_uop_exceptionVec_19",
                "exceptionVec_5": "io_ncOut_bits_uop_exceptionVec_5",
                "lqIdx": {
                    "flag": "io_ncOut_bits_uop_lqIdx_flag",
                    "value": "io_ncOut_bits_uop_lqIdx_value",
                },
            },
            "paddr": "io_ncOut_bits_paddr",
            "data": "io_ncOut_bits_data",
        },
    },
    "uncacheReq": {
        "valid": "io_uncache_req_valid",
        "bits": {
            "robIdx": {
                "flag": "io_uncache_req_bits_robIdx_flag",
                "value": "io_uncache_req_bits_robIdx_value",
                "isFormer": "io_uncache_req_bits_robIdx_isFormer",
            },
            "addr": "io_uncache_req_bits_addr",
            "vaddr": "io_uncache_req_bits_vaddr",
            "mask": "io_uncache_req_bits_mask",
            "nc": "io_uncache_req_bits_nc",
            "memBackTypeMM": "io_uncache_req_bits_memBackTypeMM",
        },
    },
    "exception": {
        "valid": "io_exception_valid",
        "bits": {
            "uop": {
                "exceptionVec_23": "io_exception_bits_uop_exceptionVec_23",
                "exceptionVec_21": "io_exception_bits_uop_exceptionVec_21",
                "exceptionVec_19": "io_exception_bits_uop_exceptionVec_19",
                "exceptionVec_15": "io_exception_bits_uop_exceptionVec_15",
                "exceptionVec_13": "io_exception_bits_uop_exceptionVec_13",
                "exceptionVec_7": "io_exception_bits_uop_exceptionVec_7",
                "exceptionVec_6": "io_exception_bits_uop_exceptionVec_6",
                "exceptionVec_5": "io_exception_bits_uop_exceptionVec_5",
                "exceptionVec_4": "io_exception_bits_uop_exceptionVec_4",
                "exceptionVec_3": "io_exception_bits_uop_exceptionVec_3",
                "robIdx": {
                    "flag": "io_exception_bits_uop_robIdx_flag",
                    "value": "io_exception_bits_uop_robIdx_value",
                    "isFormer": "io_exception_bits_uop_robIdx_isFormer",
                },
            },
            "fullva": "io_exception_bits_fullva",
            "gpaddr": "io_exception_bits_gpaddr",
            "isHyper": "io_exception_bits_isHyper",
            "isForVSnonLeafPTE": "io_exception_bits_isForVSnonLeafPTE",
        },
    },
}


def _leaves(node: Mapping[str, Any]) -> list[str]:
    out: list[str] = []
    for value in node.values():
        if isinstance(value, Mapping):
            out.extend(_leaves(value))
        else:
            out.append(value)
    return out


def _field_tree(node: Mapping[str, Any], widths: Mapping[str, int]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in node.items():
        if isinstance(value, Mapping):
            out[key] = _field_tree(value, widths)
        else:
            out[key] = Field(value, width=widths[value])
    return out


def _flatten_port_metadata(node: Mapping[str, Any], prefix: tuple[str, ...] = ()) -> dict[str, tuple[str, int]]:
    out: dict[str, tuple[str, int]] = {}
    for key, value in node.items():
        if not isinstance(value, Mapping):
            continue
        path = prefix + (str(key),)
        if "Pin" in value:
            high = int(value.get("High", 0))
            low = int(value.get("Low", 0))
            width = 1 if high < low else high - low + 1
            out["_".join(path)] = (str(value.get("Pin")), width)
        else:
            out.update(_flatten_port_metadata(value, path))
    return out


def check_dut_ports(dut: Any) -> None:
    """Verify metadata, direction and ownership of every expected port.

    Picker metadata encodes each 1-bit leaf with High=-1 (width = High-Low+1),
    so widths are read from xcfg metadata and cross-checked against the actual
    pin direction and the bound channel ownership.
    """
    expected_in = set(INPUT_WIDTHS)
    expected_out = set(OUTPUT_WIDTHS)
    if expected_in & expected_out:
        raise ValueError(f"port declared as both input and output: {sorted(expected_in & expected_out)}")
    expected = expected_in | expected_out
    widths = {**INPUT_WIDTHS, **OUTPUT_WIDTHS}
    directions = {**{name: "input" for name in INPUT_WIDTHS}, **{name: "output" for name in OUTPUT_WIDTHS}}

    actual_keys = set(dut.xport.GetKeys())
    missing = expected - actual_keys
    unexpected = actual_keys - expected
    if missing:
        raise ValueError(f"DUT is missing expected ports: {sorted(missing)}")
    if unexpected:
        raise ValueError(f"DUT exposes unbound ports: {sorted(unexpected)}")

    metadata = json.loads(dut.xcfg.Metadata("ports"))
    meta_ports = _flatten_port_metadata(metadata)
    meta_missing = expected - set(meta_ports)
    meta_unexpected = set(meta_ports) - expected
    if meta_missing:
        raise ValueError(f"port metadata is missing expected ports: {sorted(meta_missing)}")
    if meta_unexpected:
        raise ValueError(f"port metadata exposes unbound ports: {sorted(meta_unexpected)}")
    for name in sorted(expected):
        pin_dir, metadata_width = meta_ports[name]
        if pin_dir != directions[name]:
            raise ValueError(
                f"port {name!r} direction metadata mismatch: spec={directions[name]}, metadata={pin_dir}"
            )
        if metadata_width != widths[name]:
            raise ValueError(
                f"port {name!r} metadata width mismatch: spec={widths[name]}, metadata={metadata_width}"
            )

    bound: set[str] = set()
    for direction, trees, dir_widths in (
        ("input", INPUT_TREES, INPUT_WIDTHS),
        ("output", OUTPUT_TREES, OUTPUT_WIDTHS),
    ):
        for group, tree in trees.items():
            for name in _leaves(tree):
                if name in bound:
                    raise ValueError(f"port {name!r} is bound more than once (group {group})")
                if name not in dir_widths:
                    raise ValueError(f"group {group} binds unknown {direction} port {name!r}")
                pin = getattr(dut, name, None)
                if pin is None:
                    raise AttributeError(f"DUT has no attribute for port {name!r}")
                if direction == "input" and not bool(pin.IsInIO()):
                    raise ValueError(f"port {name!r} must be an input, actual direction is output")
                if direction == "output" and not bool(pin.IsOutIO()):
                    raise ValueError(f"port {name!r} must be an output, actual direction is input")
                bound.add(name)
    if bound != expected:
        raise ValueError(f"unbound ports: {sorted(expected - bound)}")


class UncacheEntryPorts:
    """Own one binding of every input/output channel for a single DUT."""

    def __init__(self, dut: Any):
        self.dut = dut
        check_dut_ports(dut)
        self.inputs = {
            group: Bundle.bind(dut, _field_tree(tree, INPUT_WIDTHS), path=f"inputs.{group}")
            for group, tree in INPUT_TREES.items()
        }
        self.outputs = {
            group: Bundle.bind(dut, _field_tree(tree, OUTPUT_WIDTHS), path=f"outputs.{group}")
            for group, tree in OUTPUT_TREES.items()
        }
        self.clock_group = self.inputs["clock"]
        self.control = self.inputs["control"]
        self.redirect = self.inputs["redirect"]
        self.pending_ptr = self.inputs["pendingPtr"]
        self.req = self.inputs["req"]
        self.id_resp = self.inputs["idResp"]
        self.resp = self.inputs["resp"]
        self.ready = self.inputs["ready"]

        self.status = self.outputs["status"]
        self.slave_id = self.outputs["slaveId"]
        self.mmio_wakeup = self.outputs["mmioWakeup"]
        self.mmio_out = self.outputs["mmioOut"]
        self.nc_wakeup = self.outputs["ncWakeup"]
        self.nc_out = self.outputs["ncOut"]
        self.uncache_req = self.outputs["uncacheReq"]
        self.exception = self.outputs["exception"]

    def bindings(self) -> dict[str, Any]:
        """Return the public channel groups for inspection."""
        return {"inputs": self.inputs, "outputs": self.outputs}


# ---------------------------------------------------------------------------
# Transaction records and independent expected calculations (inferred spec)
# ---------------------------------------------------------------------------
RESERVED_EXC_BITS = (23, 21, 15, 13, 7, 6, 4, 3)


@dataclass(frozen=True)
class Request:
    """One legal uncache-entry request (MMIO or NC) with bounded fields."""

    kind: str
    rob_idx_value: int
    lq_idx_value: int
    vaddr: int = 0
    fullva: int = 0
    paddr: int = 0
    gpaddr: int = 0
    mask: int = 0
    rob_idx_flag: int = 0
    rob_idx_is_former: int = 0
    lq_idx_flag: int = 0
    mem_back_type_mm: int = 0
    is_hyper: int = 0
    is_for_vs_non_leaf_pte: int = 0
    reserved_exc: int = 0

    def validate(self) -> None:
        if self.kind not in ("nc", "mmio"):
            raise ValueError(f"request kind must be 'nc' or 'mmio', got {self.kind!r}")
        limits = {
            "rob_idx_value": (8, self.rob_idx_value),
            "lq_idx_value": (7, self.lq_idx_value),
            "vaddr": (50, self.vaddr),
            "fullva": (64, self.fullva),
            "paddr": (48, self.paddr),
            "gpaddr": (64, self.gpaddr),
            "mask": (16, self.mask),
            "rob_idx_flag": (1, self.rob_idx_flag),
            "rob_idx_is_former": (1, self.rob_idx_is_former),
            "lq_idx_flag": (1, self.lq_idx_flag),
            "mem_back_type_mm": (1, self.mem_back_type_mm),
            "is_hyper": (1, self.is_hyper),
            "is_for_vs_non_leaf_pte": (1, self.is_for_vs_non_leaf_pte),
            "reserved_exc": (8, self.reserved_exc),
        }
        for name, (width, value) in limits.items():
            if type(value) is not int or not 0 <= value < (1 << width):
                raise ValueError(
                    f"invalid {name}={value!r}: expected unsigned {width}-bit integer"
                )
        if not 0 <= self.lq_idx_value <= 119:
            raise ValueError(
                f"invalid lq_idx_value={self.lq_idx_value}: legal LQ pointer value is 0..119"
            )
        if not 0 <= self.rob_idx_value <= 159:
            raise ValueError(
                f"invalid rob_idx_value={self.rob_idx_value}: ROB slot value is 0..159"
            )

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any]) -> "Request":
        """Validate a request mapping, rejecting unknown and missing fields."""
        if not isinstance(payload, Mapping):
            raise TypeError(
                f"request must be a mapping or Request, got {type(payload).__name__}"
            )
        allowed = {f.name for f in fields(cls)}
        keys = set(payload)
        unknown = sorted(keys - allowed)
        if unknown:
            raise ValueError(f"unknown request fields: {unknown}")
        required = {"kind", "rob_idx_value", "lq_idx_value"}
        missing = sorted(required - keys)
        if missing:
            raise ValueError(f"missing required request fields: {missing}")
        request = cls(**dict(payload))
        request.validate()
        return request


@dataclass(frozen=True)
class ResetObservation:
    asserted: Any
    held: Any
    release_pre: Any
    released: Any


class OutputFrame:
    """Immutable snapshot of every output port captured at one instant."""

    def __init__(self, values, widths, raw, tick=None, phase=None):
        self.values = dict(values)
        self.widths = dict(widths)
        self.raw = dict(raw)
        self.tick = tick
        self.phase = phase

    def __getitem__(self, port_name: str) -> int:
        return self.values[port_name]

    def get(self, port_name: str, default=None):
        return self.values.get(port_name, default)

    def as_dict(self) -> dict[str, int]:
        return dict(self.values)

    @property
    def allocated(self) -> bool:
        return bool(self.values["io_allocated"])

    @property
    def mmio_select(self) -> bool:
        return bool(self.values["io_mmioSelect"])

    @property
    def slave_id_valid(self) -> bool:
        return bool(self.values["io_slaveId_valid"])

    @property
    def slave_id_bits(self) -> int:
        return self.values["io_slaveId_bits"]

    @property
    def mmio_wakeup_valid(self) -> bool:
        return bool(self.values["io_mmioWakeup_valid"])

    @property
    def nc_wakeup_valid(self) -> bool:
        return bool(self.values["io_ncWakeup_valid"])

    @property
    def mmio_out_valid(self) -> bool:
        return bool(self.values["io_mmioOut_valid"])

    @property
    def nc_out_valid(self) -> bool:
        return bool(self.values["io_ncOut_valid"])

    @property
    def uncache_req_valid(self) -> bool:
        return bool(self.values["io_uncache_req_valid"])

    @property
    def exception_valid(self) -> bool:
        return bool(self.values["io_exception_valid"])

    def wakeup_bits(self, kind: str) -> tuple[int, int]:
        prefix = "io_mmioWakeup_bits" if kind == "mmio" else "io_ncWakeup_bits"
        return (
            self.values[f"{prefix}_flag"],
            self.values[f"{prefix}_value"],
        )

    def out_exception_vec(self, kind: str) -> tuple[int, int]:
        prefix = "io_mmioOut_bits_uop_exceptionVec" if kind == "mmio" else "io_ncOut_bits_uop_exceptionVec"
        return (
            self.values[f"{prefix}_19"],
            self.values[f"{prefix}_5"],
        )

    def as_mapping(self) -> Mapping[str, int]:
        return self.values


@dataclass(frozen=True)
class ResponseRecord:
    """Sampled DUT response keeping this run's widths separate from spec widths."""

    kind: str
    wakeup_frame: OutputFrame | None
    out_frame: OutputFrame
    sample_widths: Mapping[str, int]
    spec_widths: Mapping[str, int]
    tick: Any = None
    phase: Any = None

    def width_mismatches(self) -> dict[str, tuple[int, int]]:
        """Return {port: (sampled_width, spec_width)} for every mismatched port."""
        mismatches: dict[str, tuple[int, int]] = {}
        for port, spec in self.spec_widths.items():
            sampled = self.sample_widths.get(port)
            if sampled is None or int(sampled) != int(spec):
                mismatches[port] = (
                    -1 if sampled is None else int(sampled),
                    int(spec),
                )
        return mismatches

    def widths_match_spec(self) -> bool:
        return not self.width_mismatches()


class Transaction:
    """Public handle distinguishing offered, accepted, response and finished."""

    def __init__(self, env: "UncacheEntryEnv", uid: Any, request: Request):
        self.env = env
        self.uid = uid
        self.request = request
        self.offered = False
        self.accepted = False
        self.accept_frame: OutputFrame | None = None
        self.issue_frame: OutputFrame | None = None
        self.request_frame: OutputFrame | None = None
        self.request_handshaked = False
        self.request_handshake_frame: OutputFrame | None = None
        self.request_handshake_post: OutputFrame | None = None
        self.wakeup_frame: OutputFrame | None = None
        self.wakeup_handshake_frame: OutputFrame | None = None
        self.wakeup_post: OutputFrame | None = None
        self.out_frame: OutputFrame | None = None
        self.response: ResponseRecord | None = None
        self.out_consumed = False
        self.out_consume_frame: OutputFrame | None = None
        self.writeback_post: OutputFrame | None = None
        self.exception_frame: OutputFrame | None = None
        self.completed = False
        self.finished = False


def _flatten_sample(tree: Mapping[str, Any], snap: Any, values: dict[str, int], widths: dict[str, int]) -> None:
    for key, spec in tree.items():
        if isinstance(spec, Mapping):
            _flatten_sample(spec, snap[key], values, widths)
        else:
            leaf = snap[key]
            widths[spec] = int(leaf.width)
            values[spec] = int(leaf.as_int())


def _nested_from_state(node: Mapping[str, Any], state: Mapping[str, int]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, spec in node.items():
        if isinstance(spec, Mapping):
            out[key] = _nested_from_state(spec, state)
        else:
            out[key] = state[spec]
    return out


def request_pins(request: Request, *, valid: int = 1) -> dict[str, int]:
    """Map a validated Request record onto exact input port names."""
    request.validate()
    pins = {
        "io_req_valid": int(valid),
        "io_req_bits_nc": 1 if request.kind == "nc" else 0,
        "io_req_bits_mmio": 1 if request.kind == "mmio" else 0,
        "io_req_bits_uop_robIdx_flag": request.rob_idx_flag,
        "io_req_bits_uop_robIdx_value": request.rob_idx_value,
        "io_req_bits_uop_robIdx_isFormer": request.rob_idx_is_former,
        "io_req_bits_uop_lqIdx_flag": request.lq_idx_flag,
        "io_req_bits_uop_lqIdx_value": request.lq_idx_value,
        "io_req_bits_vaddr": request.vaddr,
        "io_req_bits_fullva": request.fullva,
        "io_req_bits_paddr": request.paddr,
        "io_req_bits_gpaddr": request.gpaddr,
        "io_req_bits_mask": request.mask,
        "io_req_bits_memBackTypeMM": request.mem_back_type_mm,
        "io_req_bits_isHyper": request.is_hyper,
        "io_req_bits_isForVSnonLeafPTE": request.is_for_vs_non_leaf_pte,
    }
    for i, bit in enumerate(RESERVED_EXC_BITS):
        pins[f"io_req_bits_uop_exceptionVec_{bit}"] = (request.reserved_exc >> i) & 1
    return pins


def expected_uncache_req_bits(request: Request) -> dict[str, int]:
    """Independent bus-request payload: addr=paddr and mask half selected by paddr[3]."""
    request.validate()
    mask = (request.mask >> 8) if ((request.paddr >> 3) & 1) else (request.mask & 0xFF)
    return {
        "io_uncache_req_bits_robIdx_flag": request.rob_idx_flag,
        "io_uncache_req_bits_robIdx_value": request.rob_idx_value,
        "io_uncache_req_bits_robIdx_isFormer": request.rob_idx_is_former,
        "io_uncache_req_bits_addr": request.paddr,
        "io_uncache_req_bits_vaddr": request.vaddr,
        "io_uncache_req_bits_mask": mask & 0xFF,
        "io_uncache_req_bits_nc": 1 if request.kind == "nc" else 0,
        "io_uncache_req_bits_memBackTypeMM": request.mem_back_type_mm,
    }


def expected_wakeup_bits(request: Request) -> dict[str, int]:
    request.validate()
    return {
        "flag": request.lq_idx_flag,
        "value": request.lq_idx_value,
    }


def expected_out_payload(request: Request, data: int, error: int, nderr: int) -> dict[str, int]:
    """Independent LDU output payload for the latched request type."""
    request.validate()
    if type(data) is not int or not 0 <= data < (1 << 64):
        raise ValueError("response data must be an unsigned 64-bit integer")
    if error not in (0, 1) or nderr not in (0, 1):
        raise ValueError("response error/nderr must be 0 or 1")
    common = {
        "io_mmioOut_bits_uop_lqIdx_flag" if request.kind == "mmio" else "io_ncOut_bits_uop_lqIdx_flag":
            request.lq_idx_flag,
        "io_mmioOut_bits_uop_lqIdx_value" if request.kind == "mmio" else "io_ncOut_bits_uop_lqIdx_value":
            request.lq_idx_value,
        "io_mmioOut_bits_uop_exceptionVec_5" if request.kind == "mmio" else "io_ncOut_bits_uop_exceptionVec_5":
            nderr,
        "io_mmioOut_bits_uop_exceptionVec_19" if request.kind == "mmio" else "io_ncOut_bits_uop_exceptionVec_19":
            error,
    }
    if request.kind == "mmio":
        common.update({
            "io_mmioOut_bits_debug_paddr": request.paddr,
            "io_mmioRawData_lqData": data,
        })
    else:
        common.update({
            "io_ncOut_bits_paddr": request.paddr,
            "io_ncOut_bits_data": data,
        })
    return common


def expected_exception_payload(request: Request, error: int, nderr: int) -> dict[str, int]:
    """Independent next-cycle exception metadata: reserved bits pass through."""
    request.validate()
    if error not in (0, 1) or nderr not in (0, 1):
        raise ValueError("response error/nderr must be 0 or 1")
    payload = {
        "io_exception_bits_uop_robIdx_flag": request.rob_idx_flag,
        "io_exception_bits_uop_robIdx_value": request.rob_idx_value,
        "io_exception_bits_uop_robIdx_isFormer": request.rob_idx_is_former,
        "io_exception_bits_fullva": request.fullva,
        "io_exception_bits_gpaddr": request.gpaddr,
        "io_exception_bits_isHyper": request.is_hyper,
        "io_exception_bits_isForVSnonLeafPTE": request.is_for_vs_non_leaf_pte,
    }
    for i, bit in enumerate(RESERVED_EXC_BITS):
        payload[f"io_exception_bits_uop_exceptionVec_{bit}"] = (request.reserved_exc >> i) & 1
    payload["io_exception_bits_uop_exceptionVec_5"] = nderr
    payload["io_exception_bits_uop_exceptionVec_19"] = error
    return payload


# ---------------------------------------------------------------------------
# Single input driver and environment
# ---------------------------------------------------------------------------
class UncacheEntryDriver:
    """The single owner of the non-clock input pins.

    The design has one valid-only request/redirect/idResp/resp channel and
    explicit ready pins per consumer channel.  A plain single-cycle template
    cannot express the multi-channel hold/backpressure phases, so the driver
    validates legal field widths, applies the complete input state at the
    falling edge and records the real acceptance edge in the ledger.
    """

    def __init__(self, env):
        self.env = env
        self.state = {
            name: 0 for name in INPUT_WIDTHS if name != "clock"
        }

    def set(self, updates: Mapping[str, int]) -> None:
        for name, value in updates.items():
            if name == "clock":
                raise ValueError("clock is driven by the Execution backend, not the driver")
            if name not in self.state:
                raise KeyError(f"unknown input port {name!r}")
            if type(value) is not int:
                raise TypeError(f"input {name!r} must be int, got {value!r}")
            width = INPUT_WIDTHS[name]
            if not 0 <= value < (1 << width):
                raise ValueError(
                    f"input {name!r} value {value} out of range for width {width}"
                )
            self.state[name] = value

    def idle(self, *, keep_reset: bool = False) -> None:
        for name in self.state:
            if keep_reset and name == "reset":
                continue
            self.state[name] = 0

    def apply(self) -> None:
        for group, tree in INPUT_TREES.items():
            if group == "clock":
                continue
            bundle = self.env.ports.inputs[group]
            bundle.drive(_nested_from_state(tree, self.state))


class TransactionLedger:
    """Per-identity offer/accept/complete/cancel accounting."""

    def __init__(self):
        self.offered = 0
        self.accepted = 0
        self.completed = 0
        self.cancelled = 0
        self.outstanding: dict[Any, Any] = {}
        self.history: list[tuple[str, Any]] = []

    def offer(self, uid, request):
        self.offered += 1
        self.history.append(("offered", uid))

    def accept(self, uid, request):
        if uid in self.outstanding:
            raise AssertionError(f"transaction {uid!r} accepted twice")
        self.accepted += 1
        self.outstanding[uid] = request
        self.history.append(("accepted", uid))

    def complete(self, uid):
        if uid not in self.outstanding:
            raise AssertionError(f"transaction {uid!r} completed without acceptance")
        del self.outstanding[uid]
        self.completed += 1
        self.history.append(("completed", uid))

    def cancel(self, uid):
        if uid not in self.outstanding:
            raise AssertionError(f"transaction {uid!r} cancelled without acceptance")
        del self.outstanding[uid]
        self.cancelled += 1
        self.history.append(("cancelled", uid))

    def finish(self):
        if self.outstanding:
            raise AssertionError(f"outstanding accepted transactions: {sorted(self.outstanding)}")


class UncacheEntryEnv:
    """Transaction environment owning one DUT, backend, driver and sampler."""

    def __init__(self, dut, ut_check=None):
        self.dut = dut
        self.ports = UncacheEntryPorts(dut)
        for name in INPUT_WIDTHS:
            if name != "clock":
                getattr(dut, name).AsImmWrite()
        self._ut_check = ut_check
        self.driver = UncacheEntryDriver(self)
        self.monitor = SamplingMonitor(
            RisingEdge(dut.clock),
            capture=self._capture_from_event,
            capacity=2048,
        )
        self.execution = None
        self.ledger = TransactionLedger()
        self._active_handle: Transaction | None = None
        self.current_frame = None
        self.last_pre = None
        self.last_post = None
        self.last_reset = None

    def attach(self, execution):
        self.execution = execution

    async def aclose(self):
        self.current_frame = None

    # -- sampling -----------------------------------------------------------
    def _build_output_frame(self, event=None) -> OutputFrame:
        raw = {}
        values: dict[str, int] = {}
        widths: dict[str, int] = {}
        for group, tree in OUTPUT_TREES.items():
            snap = self.ports.outputs[group].sample()
            raw[group] = snap
            _flatten_sample(tree, snap, values, widths)
        return OutputFrame(
            values=values,
            widths=widths,
            raw=raw,
            tick=getattr(event, "tick", None),
            phase=getattr(event, "phase", None),
        )

    def _capture_from_event(self, event) -> OutputFrame:
        return self._build_output_frame(event)

    def sample_outputs(self) -> OutputFrame:
        """Read one immutable all-channel snapshot at the current stable point."""
        return self._build_output_frame(None)

    async def _next_edge(self) -> OutputFrame:
        await RisingEdge(self.dut.clock)
        transfer = await self.monitor.recv()
        self.current_frame = transfer.value
        return transfer.value

    # -- clock stepping -----------------------------------------------------
    async def step(self, updates: Mapping[str, int] | None = None):
        """Drive the next falling-edge window, settle comb, then one rising edge.

        Returns (pre_edge_frame, post_edge_frame).  The pre-edge snapshot is
        taken after combinational stabilization of the driven inputs; the
        post-edge snapshot is delivered by the SamplingMonitor at the edge.
        """
        if updates:
            self.driver.set(updates)
        await FallingEdge(self.dut.clock)
        self.driver.apply()
        await CombStable()
        pre = self.sample_outputs()
        post = await self._next_edge()
        self.last_pre = pre
        self.last_post = post
        return pre, post

    async def step_frame(self, updates: Mapping[str, int] | None = None) -> OutputFrame:
        _, post = await self.step(updates)
        return post

    # -- reset and channel methods -----------------------------------------
    async def reset(self, hold_cycles: int = 2) -> ResetObservation:
        if hold_cycles < 1:
            raise ValueError("reset must be held for at least one rising edge")
        self.driver.idle()
        self.driver.set({"reset": 1})
        await FallingEdge(self.dut.clock)
        self.driver.apply()
        await CombStable()
        asserted = self.sample_outputs()
        held = None
        for i in range(hold_cycles):
            if i:
                await FallingEdge(self.dut.clock)
                self.driver.apply()
                await CombStable()
            held = await self._next_edge()
        await FallingEdge(self.dut.clock)
        self.driver.set({"reset": 0})
        self.driver.apply()
        await CombStable()
        release_pre = self.sample_outputs()
        released = await self._next_edge()
        obs = ResetObservation(asserted, held, release_pre, released)
        self.last_reset = obs
        self.last_pre = release_pre
        self.last_post = released
        return obs

    async def offer_request(self, request: Request) -> OutputFrame:
        request.validate()
        self.driver.set(request_pins(request, valid=1))
        post = await self.step_frame()
        self.driver.set({"io_req_valid": 0})
        self.driver.apply()
        return post

    async def offer_id_resp(self, sid: int, mid: int = 1) -> OutputFrame:
        if type(mid) is not int or not 0 <= mid < (1 << 7):
            raise ValueError("mid must be an unsigned 7-bit integer")
        if type(sid) is not int or not 0 <= sid < (1 << 4):
            raise ValueError("sid must be an unsigned 4-bit integer")
        self.driver.set({
            "io_uncache_idResp_valid": 1,
            "io_uncache_idResp_bits_mid": mid,
            "io_uncache_idResp_bits_sid": sid,
        })
        post = await self.step_frame()
        self.driver.set({"io_uncache_idResp_valid": 0})
        self.driver.apply()
        return post

    async def offer_response(self, data: int, error: int = 0, nderr: int = 0) -> OutputFrame:
        if type(data) is not int or not 0 <= data < (1 << 64):
            raise ValueError("response data must be an unsigned 64-bit integer")
        if error not in (0, 1) or nderr not in (0, 1):
            raise ValueError("response error/nderr must be 0 or 1")
        self.driver.set({
            "io_uncache_resp_valid": 1,
            "io_uncache_resp_bits_data": data,
            "io_uncache_resp_bits_error": error,
            "io_uncache_resp_bits_nderr": nderr,
        })
        post = await self.step_frame()
        self.driver.set({"io_uncache_resp_valid": 0})
        self.driver.apply()
        return post

    def set_pending_ptr(self, value: int, flag: int = 0, is_former: int = 0) -> None:
        self.driver.set({
            "io_rob_pendingPtr_flag": flag,
            "io_rob_pendingPtr_value": value,
            "io_rob_pendingPtr_isFormer": is_former,
        })

    def set_redirect(
        self,
        valid: int,
        *,
        level: int = 0,
        rob_idx_value: int = 0,
        rob_idx_flag: int = 0,
        rob_idx_is_former: int = 0,
    ) -> None:
        self.driver.set({
            "io_redirect_valid": valid,
            "io_redirect_bits_level": level,
            "io_redirect_bits_robIdx_flag": rob_idx_flag,
            "io_redirect_bits_robIdx_value": rob_idx_value,
            "io_redirect_bits_robIdx_isFormer": rob_idx_is_former,
        })

    def set_ready(
        self,
        *,
        mmio_wakeup: int | None = None,
        mmio_out: int | None = None,
        nc_wakeup: int | None = None,
        nc_out: int | None = None,
        uncache_req: int | None = None,
    ) -> None:
        updates = {}
        if mmio_wakeup is not None:
            updates["io_mmioWakeup_ready"] = mmio_wakeup
        if mmio_out is not None:
            updates["io_mmioOut_ready"] = mmio_out
        if nc_wakeup is not None:
            updates["io_ncWakeup_ready"] = nc_wakeup
        if nc_out is not None:
            updates["io_ncOut_ready"] = nc_out
        if uncache_req is not None:
            updates["io_uncache_req_ready"] = uncache_req
        if updates:
            self.driver.set(updates)

    async def pulse_redirect(self, **kwargs) -> OutputFrame:
        self.set_redirect(1, **kwargs)
        post = await self.step_frame()
        self.set_redirect(0, **kwargs)
        self.driver.apply()
        return post

    async def wait_event(self, predicate, *, timeout_cycles: int = 64, description: str = "event") -> OutputFrame:
        """Step until a protocol-valid event predicate fires (never equality)."""
        for _ in range(timeout_cycles):
            pre, post = await self.step()
            if predicate(pre) or predicate(post):
                return post
        raise TimeoutError(f"{description} not observed within {timeout_cycles} cycles")

    # -- unified public transaction API ------------------------------------
    def make_request(self, payload: Mapping[str, Any] | Request) -> Request:
        """Validate a request mapping/record, rejecting unknown and missing fields."""
        return self._coerce_request(payload)

    def _coerce_request(self, payload: Mapping[str, Any] | Request) -> Request:
        if isinstance(payload, Request):
            payload.validate()
            return payload
        if isinstance(payload, Mapping):
            return Request.from_mapping(payload)
        raise TypeError(
            f"request must be a Request or mapping, got {type(payload).__name__}"
        )

    async def issue_request(
        self, payload: Mapping[str, Any] | Request, *, uid: Any = None
    ) -> Transaction:
        """Offer one legal request and record offered/accepted separately.

        'offered' is set when the request is driven; 'accepted' is set only
        after the rising edge shows io_allocated=1 for the saved request.
        """
        request = self._coerce_request(payload)
        if self.ledger.outstanding:
            raise RuntimeError(
                f"entry already has accepted transactions: {sorted(self.ledger.outstanding)}"
            )
        idle = self.sample_outputs()
        if idle.allocated:
            raise RuntimeError(
                "issue_request requires an idle entry (io_allocated=0 before the request)"
            )
        if uid is None:
            uid = f"tx-{self.ledger.offered + 1}"
        handle = Transaction(self, uid, request)
        self.ledger.offer(uid, request)
        handle.offered = True
        self._active_handle = handle
        self.driver.set(request_pins(request, valid=1))
        _, post = await self.step()
        self.driver.set({"io_req_valid": 0})
        self.driver.apply()
        handle.issue_frame = post
        handle.accept_frame = post if post.allocated else None
        handle.accepted = bool(post.allocated)
        if handle.accepted:
            self.ledger.accept(uid, request)
        return handle

    def _require_handle(self, handle: Transaction) -> None:
        if not isinstance(handle, Transaction) or handle.env is not self:
            raise TypeError("handle must be a Transaction created by this environment")
        if handle.finished:
            raise RuntimeError(f"transaction {handle.uid!r} is already finished")

    def _wakeup_valid(self, kind: str, frame: OutputFrame) -> bool:
        return frame.nc_wakeup_valid if kind == "nc" else frame.mmio_wakeup_valid

    def _out_valid(self, kind: str, frame: OutputFrame) -> bool:
        return frame.nc_out_valid if kind == "nc" else frame.mmio_out_valid

    async def wait_request_valid(
        self, handle: Transaction, *, timeout_cycles: int = 8,
        description: str = "uncache_req_valid",
    ) -> OutputFrame:
        """Wait a bounded number of cycles for the bus request valid event."""
        self._require_handle(handle)
        if not handle.accepted:
            raise RuntimeError(f"transaction {handle.uid!r} was not accepted by the DUT")
        if handle.request_frame is not None:
            return handle.request_frame
        if self.last_post is not None and self.last_post.uncache_req_valid:
            handle.request_frame = self.last_post
            return self.last_post
        for _ in range(timeout_cycles):
            pre, post = await self.step()
            if pre.uncache_req_valid:
                handle.request_frame = pre
                return pre
            if post.uncache_req_valid:
                handle.request_frame = post
                return post
        raise TimeoutError(
            f"{description} not observed within {timeout_cycles} cycles for uid {handle.uid!r}"
        )

    async def handshake_request(
        self, handle: Transaction, *, timeout_cycles: int = 8,
        description: str = "uncache_req handshake",
    ) -> OutputFrame:
        """Set uncache_req_ready=1 and return the bounded valid&ready frame."""
        self._require_handle(handle)
        if not handle.accepted:
            raise RuntimeError(f"transaction {handle.uid!r} was not accepted by the DUT")
        if handle.request_handshake_frame is not None:
            return handle.request_handshake_frame
        self.set_ready(uncache_req=1)
        try:
            for _ in range(timeout_cycles):
                pre, post = await self.step()
                if pre.uncache_req_valid:
                    if handle.request_frame is None:
                        handle.request_frame = pre
                    handle.request_handshaked = True
                    handle.request_handshake_frame = pre
                    handle.request_handshake_post = post
                    return pre
                if handle.request_frame is None and post.uncache_req_valid:
                    handle.request_frame = post
            raise TimeoutError(
                f"{description} not observed within {timeout_cycles} cycles for uid {handle.uid!r}"
            )
        finally:
            self.set_ready(uncache_req=0)

    async def wait_wakeup(
        self, handle: Transaction, *, timeout_cycles: int = 8,
        description: str = "wakeup valid",
    ) -> OutputFrame:
        """Wait a bounded number of cycles for the matching wakeup valid event."""
        self._require_handle(handle)
        if handle.wakeup_frame is not None:
            return handle.wakeup_frame
        kind = handle.request.kind
        if self.last_post is not None and self._wakeup_valid(kind, self.last_post):
            handle.wakeup_frame = self.last_post
            return self.last_post
        for _ in range(timeout_cycles):
            pre, post = await self.step()
            if self._wakeup_valid(kind, pre):
                handle.wakeup_frame = pre
                return pre
            if self._wakeup_valid(kind, post):
                handle.wakeup_frame = post
                return post
        raise TimeoutError(
            f"{description} not observed within {timeout_cycles} cycles for uid {handle.uid!r}"
        )

    async def handshake_wakeup(
        self, handle: Transaction, *, timeout_cycles: int = 8,
        description: str = "wakeup handshake",
    ) -> OutputFrame:
        """Set the matching wakeup ready=1 and return the bounded handshake frame."""
        self._require_handle(handle)
        if handle.wakeup_handshake_frame is not None:
            return handle.wakeup_handshake_frame
        kind = handle.request.kind
        ready_name = "nc_wakeup" if kind == "nc" else "mmio_wakeup"
        self.set_ready(**{ready_name: 1})
        try:
            for _ in range(timeout_cycles):
                pre, post = await self.step()
                if self._wakeup_valid(kind, pre):
                    if handle.wakeup_frame is None:
                        handle.wakeup_frame = pre
                    handle.wakeup_handshake_frame = pre
                    handle.wakeup_post = post
                    return pre
                if handle.wakeup_frame is None and self._wakeup_valid(kind, post):
                    handle.wakeup_frame = post
            raise TimeoutError(
                f"{description} not observed within {timeout_cycles} cycles for uid {handle.uid!r}"
            )
        finally:
            self.set_ready(**{ready_name: 0})

    async def wait_out(
        self, handle: Transaction, *, timeout_cycles: int = 8,
        description: str = "Out valid",
    ) -> ResponseRecord:
        """Wait a bounded number of cycles for the matching Out response and record widths."""
        self._require_handle(handle)
        if handle.response is not None:
            return handle.response
        kind = handle.request.kind
        out_frame: OutputFrame | None = None
        if self.last_post is not None and self._out_valid(kind, self.last_post):
            out_frame = self.last_post
        if out_frame is None:
            for _ in range(timeout_cycles):
                pre, post = await self.step()
                if self._out_valid(kind, pre):
                    out_frame = pre
                    break
                if self._out_valid(kind, post):
                    out_frame = post
                    break
        if out_frame is None:
            raise TimeoutError(
                f"{description} not observed within {timeout_cycles} cycles for uid {handle.uid!r}"
            )
        handle.out_frame = out_frame
        record = ResponseRecord(
            kind=kind,
            wakeup_frame=handle.wakeup_frame,
            out_frame=out_frame,
            sample_widths=dict(out_frame.widths),
            spec_widths=dict(OUTPUT_WIDTHS),
            tick=out_frame.tick,
            phase=out_frame.phase,
        )
        handle.response = record
        return record

    async def handshake_out(
        self, handle: Transaction, *, timeout_cycles: int = 8,
        description: str = "Out handshake",
    ) -> OutputFrame:
        """Set the matching Out ready=1, consume once, and record completion."""
        self._require_handle(handle)
        if handle.out_consume_frame is not None:
            return handle.out_consume_frame
        kind = handle.request.kind
        ready_name = "nc_out" if kind == "nc" else "mmio_out"
        self.set_ready(**{ready_name: 1})
        try:
            for _ in range(timeout_cycles):
                pre, post = await self.step()
                if self._out_valid(kind, pre):
                    if handle.out_frame is None:
                        handle.out_frame = pre
                    handle.out_consume_frame = pre
                    handle.writeback_post = post
                    handle.out_consumed = True
                    handle.completed = True
                    self.ledger.complete(handle.uid)
                    if post.exception_valid:
                        handle.exception_frame = post
                    return pre
                if handle.out_frame is None and self._out_valid(kind, post):
                    handle.out_frame = post
            raise TimeoutError(
                f"{description} not observed within {timeout_cycles} cycles for uid {handle.uid!r}"
            )
        finally:
            self.set_ready(**{ready_name: 0})

    async def wait_exception(
        self, handle: Transaction, *, timeout_cycles: int = 8,
        description: str = "exception valid",
    ) -> OutputFrame:
        """Wait a bounded number of cycles for the single-cycle exception event."""
        self._require_handle(handle)
        if handle.exception_frame is not None:
            return handle.exception_frame
        if self.last_post is not None and self.last_post.exception_valid:
            handle.exception_frame = self.last_post
            return self.last_post
        for _ in range(timeout_cycles):
            pre, post = await self.step()
            if pre.exception_valid:
                handle.exception_frame = pre
                return pre
            if post.exception_valid:
                handle.exception_frame = post
                return post
        raise TimeoutError(
            f"{description} not observed within {timeout_cycles} cycles for uid {handle.uid!r}"
        )

    # -- comparison helpers -------------------------------------------------
    def compare(self, check_id: str, expected, actual) -> None:
        if self._ut_check is not None:
            self._ut_check(check_id, expected=expected, actual=actual)
        else:
            Scoreboard(check_id).check(expected=expected, actual=actual)

    def compare_fields(self, check_id: str, expected: Mapping[str, int], frame: OutputFrame) -> None:
        actual = {name: frame[name] for name in expected}
        self.compare(check_id, expected=dict(expected), actual=actual)

    def check_output_widths(self, check_id: str = "ENV-WIDTH") -> None:
        frame = self.sample_outputs()
        self.compare(check_id, expected=dict(OUTPUT_WIDTHS), actual=dict(frame.widths))

    def check_uncache_req(self, check_id: str, request: Request, frame: OutputFrame) -> None:
        self.compare_fields(check_id, expected_uncache_req_bits(request), frame)

    def check_wakeup(self, check_id: str, request: Request, frame: OutputFrame) -> None:
        expected = expected_wakeup_bits(request)
        port_prefix = "io_mmioWakeup_bits" if request.kind == "mmio" else "io_ncWakeup_bits"
        self.compare_fields(
            check_id,
            {
                f"{port_prefix}_flag": expected["flag"],
                f"{port_prefix}_value": expected["value"],
            },
            frame,
        )

    def check_out(self, check_id: str, request: Request, frame: OutputFrame, data: int, error: int, nderr: int) -> None:
        self.compare_fields(check_id, expected_out_payload(request, data, error, nderr), frame)

    def check_exception(self, check_id: str, request: Request, frame: OutputFrame, error: int, nderr: int) -> None:
        self.compare_fields(check_id, expected_exception_payload(request, error, nderr), frame)

    # -- completion ---------------------------------------------------------
    async def finish(
        self, *, timeout_cycles: int = 0, observe_cycles: int = 0,
        handles: tuple[Transaction, ...] = (),
    ) -> OutputFrame | None:
        last = self.current_frame
        elapsed = 0
        while self.ledger.outstanding and elapsed < timeout_cycles:
            _, last = await self.step()
            elapsed += 1
        self.ledger.finish()
        for handle in handles:
            if not isinstance(handle, Transaction) or handle.env is not self:
                raise TypeError("handles must be Transaction objects created by this environment")
            handle.finished = True
        for _ in range(observe_cycles):
            _, last = await self.step()
        return last
