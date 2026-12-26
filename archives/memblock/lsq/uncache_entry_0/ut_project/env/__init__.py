"""Toffee test environment and port bindings for the UncacheEntry DUT.

The bindings below are derived from the generated Picker top
(UncacheEntry/UncacheEntry.sv lines 46-142) and the design specification
(ut_project/docs/spec/design/UncacheEntry.md).  Every generated port is
accounted for exactly once:

* CONTROL_PORT_WIDTHS: \`clock\` (owned by XCommClockBackend) and \`reset\`
  (owned by the environment reset sequence).
* INPUT_PORT_WIDTHS: upstream request, redirect, ROB, bus and response inputs.
* OUTPUT_PORT_WIDTHS: every DUT output, including all valid, payload, wakeup,
  consume and exception observation ports.

Widths are the specification widths from the design contract; Bundle.bind
with Field(source, width) fails immediately if the compiled port changes.
"""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from dataclasses import dataclass, fields as dataclass_fields

from toffee import (
    AsyncSingleCycleDriver,
    Bundle,
    CombStable,
    Execution,
    Field,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    XCommClockBackend,
)


# Port -> specification width (bits).  Field widths are checked at bind time.
CONTROL_PORT_WIDTHS = {
    "clock": 1,
    "reset": 1,
}

INPUT_PORT_WIDTHS = {
    # Redirect broadcast.
    "io_redirect_valid": 1,
    "io_redirect_bits_level": 1,
    "io_redirect_bits_robIdx_flag": 1,
    "io_redirect_bits_robIdx_value": 8,
    "io_redirect_bits_robIdx_isFormer": 1,
    # ROB pending pointer (registered copy inside the DUT).
    "io_rob_pendingPtr_flag": 1,
    "io_rob_pendingPtr_value": 8,
    "io_rob_pendingPtr_isFormer": 1,
    # Request save interface (valid-only, no ready).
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
    # Consumer ready / backpressure inputs.
    "io_mmioOut_ready": 1,
    "io_ncOut_ready": 1,
    # Bus request ready.
    "io_uncache_req_ready": 1,
    # Bus id response.
    "io_uncache_idResp_valid": 1,
    "io_uncache_idResp_bits_mid": 7,
    "io_uncache_idResp_bits_sid": 4,
    # Bus data response (no resp.ready on this top; always accepted).
    "io_uncache_resp_valid": 1,
    "io_uncache_resp_bits_data": 64,
    "io_uncache_resp_bits_error": 1,
    "io_uncache_resp_bits_nderr": 1,
}

OUTPUT_PORT_WIDTHS = {
    # Occupancy / selection / ID binding.
    "io_allocated": 1,
    "io_mmioSelect": 1,
    "io_slaveId_valid": 1,
    "io_slaveId_bits": 4,
    # Wakeups (ID0 has no ready backpressure; always accepted).
    "io_mmioWakeup_valid": 1,
    "io_mmioWakeup_bits_flag": 1,
    "io_mmioWakeup_bits_value": 7,
    "io_ncWakeup_valid": 1,
    "io_ncWakeup_bits_flag": 1,
    "io_ncWakeup_bits_value": 7,
    # MMIO consume output (data via io_mmioRawData_lqData).
    "io_mmioOut_valid": 1,
    "io_mmioOut_bits_uop_exceptionVec_19": 1,
    "io_mmioOut_bits_uop_exceptionVec_5": 1,
    "io_mmioOut_bits_uop_lqIdx_flag": 1,
    "io_mmioOut_bits_uop_lqIdx_value": 7,
    "io_mmioOut_bits_debug_paddr": 48,
    "io_mmioRawData_lqData": 64,
    # NC consume output.
    "io_ncOut_valid": 1,
    "io_ncOut_bits_uop_exceptionVec_19": 1,
    "io_ncOut_bits_uop_exceptionVec_5": 1,
    "io_ncOut_bits_uop_lqIdx_flag": 1,
    "io_ncOut_bits_uop_lqIdx_value": 7,
    "io_ncOut_bits_paddr": 48,
    "io_ncOut_bits_data": 64,
    # Bus request output (uncache.req.id is trimmed on this top).
    "io_uncache_req_valid": 1,
    "io_uncache_req_bits_robIdx_flag": 1,
    "io_uncache_req_bits_robIdx_value": 8,
    "io_uncache_req_bits_robIdx_isFormer": 1,
    "io_uncache_req_bits_addr": 48,
    "io_uncache_req_bits_vaddr": 50,
    "io_uncache_req_bits_mask": 8,
    "io_uncache_req_bits_nc": 1,
    "io_uncache_req_bits_memBackTypeMM": 1,
    # Exception report (one cycle after writeback).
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

EXCEPTION_IN_BITS = (23, 21, 15, 13, 7, 6, 4, 3)

IDLE_OUTPUTS = (
    "io_allocated",
    "io_slaveId_valid",
    "io_uncache_req_valid",
    "io_ncWakeup_valid",
    "io_mmioWakeup_valid",
    "io_ncOut_valid",
    "io_mmioOut_valid",
    "io_exception_valid",
)


def _schema(widths: dict[str, int]) -> dict[str, Field]:
    """Build a Bundle.bind schema that checks each source port's width."""
    return {name: Field(name, width=width) for name, width in widths.items()}


def _subset(bundle: Bundle, names: tuple[str, ...]) -> Bundle:
    """Build a flat Bundle view over a named subset of bound ports."""
    return Bundle({name: getattr(bundle, name) for name in names})


def port_metadata(dut) -> dict[str, dict[str, object]]:
    """Return {port_name: {direction, width}} from Picker port metadata."""
    raw = json.loads(dut.xcfg.Metadata("ports"))
    leaves: dict[str, dict[str, object]] = {}

    def walk(node: dict, prefix: str) -> None:
        for key, value in node.items():
            name = f"{prefix}_{key}" if prefix else key
            if isinstance(value, dict) and "Pin" in value:
                high, low = int(value["High"]), int(value["Low"])
                width = 1 if high < low else high - low + 1
                leaves[name] = {"direction": value["Pin"], "width": width}
            elif isinstance(value, dict):
                walk(value, name)
            else:
                raise ValueError(f"unexpected port metadata entry: {name}={value!r}")

    walk(raw, "")
    return leaves


class UncacheEntryPorts:
    """Single owner of every physical UncacheEntry port binding.

    Inputs and outputs are bound separately so that direction and ownership
    are explicit: the driver path writes only \`inputs\` / \`control\`, and
    the monitor path reads only \`outputs\`.
    """

    def __init__(self, dut):
        self.dut = dut
        self.control = Bundle.bind(dut, _schema(CONTROL_PORT_WIDTHS))
        self.inputs = Bundle.bind(dut, _schema(INPUT_PORT_WIDTHS))
        self.outputs = Bundle.bind(dut, _schema(OUTPUT_PORT_WIDTHS))

    def input_names(self) -> tuple[str, ...]:
        return tuple(self.inputs.fields.keys())

    def output_names(self) -> tuple[str, ...]:
        return tuple(self.outputs.fields.keys())


# ---------------------------------------------------------------------------
# Transaction descriptions (validated at the environment boundary)
# ---------------------------------------------------------------------------


def _check_uint(field: str, value: int, width: int) -> None:
    if type(value) is not int:
        raise ValueError(f"invalid {field}: {value!r} is not an int")
    if not 0 <= value < (1 << width):
        raise ValueError(f"invalid {field}: {value!r} does not fit in {width} bits")


def _from_dict_exact(cls, data: dict):
    """Build a transaction from a dict, rejecting unknown and missing fields."""
    if not isinstance(data, dict):
        raise TypeError(f"{cls.__name__} expects a dict, got {type(data).__name__}")
    names = {item.name for item in dataclass_fields(cls)}
    unknown = sorted(set(data) - names)
    missing = sorted(names - set(data))
    if unknown:
        raise ValueError(f"unknown {cls.__name__} field(s): {', '.join(unknown)}")
    if missing:
        raise ValueError(f"missing {cls.__name__} field(s): {', '.join(missing)}")
    return cls(**data)


@dataclass(frozen=True)
class Request:
    """One legal UncacheEntry request save transaction.

    All 16 request fields are required; omitting a field is an error rather
    than an implicit zero.  Use Request.from_dict for strict dict input.
    """

    nc: int
    mmio: int
    robIdx_flag: int
    robIdx_value: int
    robIdx_isFormer: int
    lqIdx_flag: int
    lqIdx_value: int
    vaddr: int
    fullva: int
    paddr: int
    gpaddr: int
    mask: int
    memBackTypeMM: int
    isHyper: int
    isForVSnonLeafPTE: int
    exception_bits: tuple[int, ...]

    @classmethod
    def from_dict(cls, data: dict) -> "Request":
        return _from_dict_exact(cls, data)

    def __post_init__(self) -> None:
        for name in ("nc", "mmio", "robIdx_flag", "robIdx_isFormer", "lqIdx_flag",
                     "memBackTypeMM", "isHyper", "isForVSnonLeafPTE"):
            value = getattr(self, name)
            if type(value) is not int or value not in (0, 1):
                raise ValueError(f"invalid {name}: {value!r} must be 0 or 1")
        if not (self.nc or self.mmio):
            raise ValueError("request must be MMIO or NC (at least one type bit set)")
        _check_uint("robIdx_value", self.robIdx_value, 8)
        _check_uint("lqIdx_value", self.lqIdx_value, 7)
        _check_uint("vaddr", self.vaddr, 50)
        _check_uint("fullva", self.fullva, 64)
        _check_uint("paddr", self.paddr, 48)
        _check_uint("gpaddr", self.gpaddr, 64)
        _check_uint("mask", self.mask, 16)
        bits = tuple(sorted(set(self.exception_bits)))
        if len(bits) != len(self.exception_bits) or any(b not in EXCEPTION_IN_BITS for b in bits):
            raise ValueError(f"invalid exception_bits: {self.exception_bits!r}")
        object.__setattr__(self, "exception_bits", bits)

    @property
    def is_nc(self) -> bool:
        return bool(self.nc)

    @property
    def is_mmio(self) -> bool:
        return bool(self.mmio)

    def to_input_dict(self) -> dict[str, int]:
        data = {
            "io_req_bits_nc": self.nc,
            "io_req_bits_mmio": self.mmio,
            "io_req_bits_uop_robIdx_flag": self.robIdx_flag,
            "io_req_bits_uop_robIdx_value": self.robIdx_value,
            "io_req_bits_uop_robIdx_isFormer": self.robIdx_isFormer,
            "io_req_bits_uop_lqIdx_flag": self.lqIdx_flag,
            "io_req_bits_uop_lqIdx_value": self.lqIdx_value,
            "io_req_bits_vaddr": self.vaddr,
            "io_req_bits_fullva": self.fullva,
            "io_req_bits_paddr": self.paddr,
            "io_req_bits_gpaddr": self.gpaddr,
            "io_req_bits_mask": self.mask,
            "io_req_bits_memBackTypeMM": self.memBackTypeMM,
            "io_req_bits_isHyper": self.isHyper,
            "io_req_bits_isForVSnonLeafPTE": self.isForVSnonLeafPTE,
        }
        for bit in EXCEPTION_IN_BITS:
            data[f"io_req_bits_uop_exceptionVec_{bit}"] = int(bit in self.exception_bits)
        return data


@dataclass(frozen=True)
class IdResponse:
    mid: int
    sid: int

    @classmethod
    def from_dict(cls, data: dict) -> "IdResponse":
        return _from_dict_exact(cls, data)

    def __post_init__(self) -> None:
        _check_uint("mid", self.mid, 7)
        _check_uint("sid", self.sid, 4)

    def to_input_dict(self) -> dict[str, int]:
        return {
            "io_uncache_idResp_valid": 1,
            "io_uncache_idResp_bits_mid": self.mid,
            "io_uncache_idResp_bits_sid": self.sid,
        }


@dataclass(frozen=True)
class Response:
    data: int
    nderr: int
    error: int

    @classmethod
    def from_dict(cls, data: dict) -> "Response":
        return _from_dict_exact(cls, data)

    def __post_init__(self) -> None:
        _check_uint("data", self.data, 64)
        for name in ("nderr", "error"):
            if type(getattr(self, name)) is not int or getattr(self, name) not in (0, 1):
                raise ValueError(f"invalid {name}: {getattr(self, name)!r} must be 0 or 1")

    def to_input_dict(self) -> dict[str, int]:
        return {
            "io_uncache_resp_valid": 1,
            "io_uncache_resp_bits_data": self.data,
            "io_uncache_resp_bits_error": self.error,
            "io_uncache_resp_bits_nderr": self.nderr,
        }


@dataclass(frozen=True)
class Redirect:
    valid: int
    level: int
    robIdx_flag: int
    robIdx_value: int
    robIdx_isFormer: int

    @classmethod
    def from_dict(cls, data: dict) -> "Redirect":
        return _from_dict_exact(cls, data)

    def __post_init__(self) -> None:
        for name in ("valid", "level", "robIdx_flag", "robIdx_isFormer"):
            if type(getattr(self, name)) is not int or getattr(self, name) not in (0, 1):
                raise ValueError(f"invalid {name}: {getattr(self, name)!r} must be 0 or 1")
        _check_uint("robIdx_value", self.robIdx_value, 8)

    def to_input_dict(self) -> dict[str, int]:
        return {
            "io_redirect_valid": self.valid,
            "io_redirect_bits_level": self.level,
            "io_redirect_bits_robIdx_flag": self.robIdx_flag,
            "io_redirect_bits_robIdx_value": self.robIdx_value,
            "io_redirect_bits_robIdx_isFormer": self.robIdx_isFormer,
        }


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable per-edge observation shared by comparison and coverage."""

    tick: int | None
    phase: str | None
    outputs: dict[str, int]
    inputs: dict[str, int]
    output_widths: dict[str, int]
    input_widths: dict[str, int]
    width_issues: tuple[str, ...]
    reset: int | None = None

    def out(self, name: str) -> int:
        return self.outputs[name]

    def inp(self, name: str) -> int:
        return self.inputs[name]

    def summary(self, fields: tuple[str, ...] = ()) -> dict[str, int]:
        keys = fields if fields else tuple(self.outputs)
        return {name: self.outputs[name] for name in keys}

    def sampled_width(self, name: str) -> int:
        """Return the width actually sampled for an output or input port."""
        if name in self.output_widths:
            return self.output_widths[name]
        if name in self.input_widths:
            return self.input_widths[name]
        raise KeyError(f"unknown sampled port: {name}")

    def assert_widths(self) -> None:
        """Fail if any sampled port width differs from the specification."""
        if self.width_issues:
            raise AssertionError(f"sampled port width mismatch: {list(self.width_issues)}")


@dataclass(frozen=True)
class RequestPhases:
    """Request drive and acceptance observations kept distinct."""

    sent: CycleSnapshot
    accepted: CycleSnapshot


# ---------------------------------------------------------------------------
# Independent expected-value helpers (design spec, not RTL internals)
# ---------------------------------------------------------------------------


def expected_bus_payload(request: Request) -> dict[str, int]:
    """Expected uncache.req payload fields for a saved request."""
    mask_half = (request.mask >> 8) & 0xFF if ((request.paddr >> 3) & 1) else request.mask & 0xFF
    return {
        "io_uncache_req_bits_robIdx_flag": request.robIdx_flag,
        "io_uncache_req_bits_robIdx_value": request.robIdx_value,
        "io_uncache_req_bits_robIdx_isFormer": request.robIdx_isFormer,
        "io_uncache_req_bits_addr": request.paddr,
        "io_uncache_req_bits_vaddr": request.vaddr,
        "io_uncache_req_bits_mask": mask_half,
        "io_uncache_req_bits_nc": request.nc,
        "io_uncache_req_bits_memBackTypeMM": request.memBackTypeMM,
    }


def expected_wakeup(request: Request) -> dict[str, int]:
    """Expected wakeup valid type and lqIdx."""
    return {
        "io_ncWakeup_valid": request.nc,
        "io_mmioWakeup_valid": request.mmio,
        "wakeup_lqidx_flag": request.lqIdx_flag,
        "wakeup_lqidx_value": request.lqIdx_value,
    }


def expected_out(request: Request, response: Response) -> dict[str, int]:
    """Expected consume output valid/payload for the saved request and response."""
    common = {
        "lqIdx_flag": request.lqIdx_flag,
        "lqIdx_value": request.lqIdx_value,
        "paddr": request.paddr,
        "exceptionVec_5": response.nderr,
        "exceptionVec_19": response.error,
    }
    if request.is_nc:
        return {
            "io_ncOut_valid": 1,
            "io_mmioOut_valid": 0,
            "io_mmioSelect": 0,
            "data": response.data,
            **common,
        }
    return {
        "io_mmioOut_valid": 1,
        "io_ncOut_valid": 0,
        "io_mmioSelect": 1,
        "data": response.data,
        **common,
    }


def expected_exception(request: Request, response: Response) -> dict[str, int]:
    """Expected one-cycle exception report payload after writeback."""
    data = {
        "io_exception_valid": 1,
        "io_exception_bits_uop_robIdx_flag": request.robIdx_flag,
        "io_exception_bits_uop_robIdx_value": request.robIdx_value,
        "io_exception_bits_uop_robIdx_isFormer": request.robIdx_isFormer,
        "io_exception_bits_fullva": request.fullva,
        "io_exception_bits_gpaddr": request.gpaddr,
        "io_exception_bits_isHyper": request.isHyper,
        "io_exception_bits_isForVSnonLeafPTE": request.isForVSnonLeafPTE,
        "io_exception_bits_uop_exceptionVec_5": response.nderr,
        "io_exception_bits_uop_exceptionVec_19": response.error,
    }
    for bit in EXCEPTION_IN_BITS:
        data[f"io_exception_bits_uop_exceptionVec_{bit}"] = int(bit in request.exception_bits)
    return data


# ---------------------------------------------------------------------------
# Coverage observation helpers (independent expected values + snapshot views)
# ---------------------------------------------------------------------------

_IDLE_CONTROL_KEYS = tuple(IDLE_OUTPUTS)
_ASYNC_CONTROL_KEYS = tuple(
    name for name in IDLE_OUTPUTS if name != "io_exception_valid"
)


def _controls_clear(outputs: dict[str, int]) -> bool:
    return all(outputs[name] == 0 for name in _IDLE_CONTROL_KEYS)


def _async_controls_clear(outputs: dict[str, int]) -> bool:
    return all(outputs[name] == 0 for name in _ASYNC_CONTROL_KEYS)


def _writeback(snapshot: "CycleSnapshot") -> bool:
    outputs = snapshot.outputs
    inputs = snapshot.inputs
    return bool(
        (outputs["io_ncOut_valid"] == 1 and inputs["io_ncOut_ready"] == 1)
        or (outputs["io_mmioOut_valid"] == 1 and inputs["io_mmioOut_ready"] == 1)
    )


def _out_valid_type(outputs: dict[str, int]) -> str | None:
    nc = outputs["io_ncOut_valid"]
    mmio = outputs["io_mmioOut_valid"]
    if nc == 1 and mmio == 0:
        return "nc"
    if mmio == 1 and nc == 0:
        return "mmio"
    return None


def _out_payload_fields(request: Request, response: Response) -> dict[str, int]:
    common = {
        "lqIdx_flag": request.lqIdx_flag,
        "lqIdx_value": request.lqIdx_value,
        "exceptionVec_5": response.nderr,
        "exceptionVec_19": response.error,
        "paddr": request.paddr,
        "data": response.data,
    }
    if request.is_nc:
        return {
            "io_ncOut_bits_uop_exceptionVec_19": common["exceptionVec_19"],
            "io_ncOut_bits_uop_exceptionVec_5": common["exceptionVec_5"],
            "io_ncOut_bits_uop_lqIdx_flag": common["lqIdx_flag"],
            "io_ncOut_bits_uop_lqIdx_value": common["lqIdx_value"],
            "io_ncOut_bits_paddr": common["paddr"],
            "io_ncOut_bits_data": common["data"],
        }
    return {
        "io_mmioOut_bits_uop_exceptionVec_19": common["exceptionVec_19"],
        "io_mmioOut_bits_uop_exceptionVec_5": common["exceptionVec_5"],
        "io_mmioOut_bits_uop_lqIdx_flag": common["lqIdx_flag"],
        "io_mmioOut_bits_uop_lqIdx_value": common["lqIdx_value"],
        "io_mmioOut_bits_debug_paddr": common["paddr"],
        "io_mmioRawData_lqData": common["data"],
    }


def _out_payload_tuple(snapshot: "CycleSnapshot", out_type: str) -> tuple[int, ...]:
    outputs = snapshot.outputs
    if out_type == "nc":
        keys = (
            "io_ncOut_bits_data",
            "io_ncOut_bits_paddr",
            "io_ncOut_bits_uop_lqIdx_flag",
            "io_ncOut_bits_uop_lqIdx_value",
            "io_ncOut_bits_uop_exceptionVec_5",
            "io_ncOut_bits_uop_exceptionVec_19",
        )
    else:
        keys = (
            "io_mmioRawData_lqData",
            "io_mmioOut_bits_debug_paddr",
            "io_mmioOut_bits_uop_lqIdx_flag",
            "io_mmioOut_bits_uop_lqIdx_value",
            "io_mmioOut_bits_uop_exceptionVec_5",
            "io_mmioOut_bits_uop_exceptionVec_19",
        )
    return tuple(outputs[key] for key in keys)


def _out_data(snapshot: "CycleSnapshot", out_type: str) -> int:
    return snapshot.outputs[
        "io_ncOut_bits_data" if out_type == "nc" else "io_mmioRawData_lqData"
    ]


def _req_payload_tuple(snapshot: "CycleSnapshot") -> tuple[int, ...]:
    keys = (
        "io_uncache_req_bits_robIdx_flag",
        "io_uncache_req_bits_robIdx_value",
        "io_uncache_req_bits_robIdx_isFormer",
        "io_uncache_req_bits_addr",
        "io_uncache_req_bits_vaddr",
        "io_uncache_req_bits_mask",
        "io_uncache_req_bits_nc",
        "io_uncache_req_bits_memBackTypeMM",
    )
    return tuple(snapshot.outputs[key] for key in keys)


def _pending_tuple(snapshot: "CycleSnapshot") -> tuple[int, int, int]:
    return (
        snapshot.inputs["io_rob_pendingPtr_flag"],
        snapshot.inputs["io_rob_pendingPtr_value"],
        snapshot.inputs["io_rob_pendingPtr_isFormer"],
    )


def _request_robidx(request: Request) -> tuple[int, int, int]:
    return (request.robIdx_flag, request.robIdx_value, request.robIdx_isFormer)


def _out_error_bits(outputs: dict[str, int], out_type: str) -> tuple[int, int]:
    if out_type == "nc":
        return (
            outputs["io_ncOut_bits_uop_exceptionVec_5"],
            outputs["io_ncOut_bits_uop_exceptionVec_19"],
        )
    return (
        outputs["io_mmioOut_bits_uop_exceptionVec_5"],
        outputs["io_mmioOut_bits_uop_exceptionVec_19"],
    )


# ---------------------------------------------------------------------------
# Test environment
# ---------------------------------------------------------------------------

_REQ_DRIVER_PREFIX = "io_req_"
_ID_DRIVER_PREFIX = "io_uncache_idResp_"
_RESP_DRIVER_PREFIX = "io_uncache_resp_"


class UncacheEntryEnv:
    """Transaction environment for one native UncacheEntry instance.

    A single \`Execution\` owns one \`XCommClockBackend\`, the three single-cycle
    input drivers and the per-edge \`SamplingMonitor\`.  Tests use the public
    transaction methods below and never drive or read physical pins directly.
    """

    def __init__(self, dut, ut_check=None, coverage=None):
        self.dut = dut
        self.ut_check = ut_check
        self.coverage = coverage
        self.ports = UncacheEntryPorts(dut)
        self.dut.InitClock("clock")
        self.clock = dut.clock
        self.xclock = dut.GetXClock()
        self.backend = XCommClockBackend(dut)
        self.scoreboard = Scoreboard("UncacheEntry")

        self._reset_pin = getattr(self.ports.control, "reset")
        # Reset is an asynchronous level: write it immediately so it can be
        # asserted and checked between two clock edges.
        self._reset_pin.AsImmWrite()

        self._req_names = tuple(n for n in INPUT_PORT_WIDTHS if n.startswith(_REQ_DRIVER_PREFIX))
        self._id_names = tuple(n for n in INPUT_PORT_WIDTHS if n.startswith(_ID_DRIVER_PREFIX))
        self._resp_names = tuple(n for n in INPUT_PORT_WIDTHS if n.startswith(_RESP_DRIVER_PREFIX))
        driven = set(self._req_names) | set(self._id_names) | set(self._resp_names)
        self._static_input_names = tuple(n for n in INPUT_PORT_WIDTHS if n not in driven)

        self._req_driver = AsyncSingleCycleDriver(
            self.clock,
            _subset(self.ports.inputs, self._req_names),
            idle={name: 0 for name in self._req_names},
            encoder=self._encode_request,
            name="req",
        )
        self._id_driver = AsyncSingleCycleDriver(
            self.clock,
            _subset(self.ports.inputs, self._id_names),
            idle={name: 0 for name in self._id_names},
            encoder=self._encode_id_response,
            name="id_resp",
        )
        self._resp_driver = AsyncSingleCycleDriver(
            self.clock,
            _subset(self.ports.inputs, self._resp_names),
            idle={name: 0 for name in self._resp_names},
            encoder=self._encode_response,
            name="resp",
        )

        self._monitor = SamplingMonitor(
            RisingEdge(self.clock),
            capture=self._capture_event,
            delivery="lossless",
            capacity=16384,
        )
        self._execution = None
        self._current: CycleSnapshot | None = None
        self._history: list[CycleSnapshot] = []
        self._closed = False
        self._initializing = False
        self._cov = self._new_cov_state() if coverage is not None else None

    # -- driver encoders ---------------------------------------------------

    def _encode_request(self, request: Request | dict) -> dict[str, int]:
        if isinstance(request, dict):
            request = Request.from_dict(request)
        if not isinstance(request, Request):
            raise TypeError(f"request must be Request or dict, got {type(request).__name__}")
        payload = request.to_input_dict()
        payload["io_req_valid"] = 1
        return payload

    def _encode_id_response(self, id_resp: IdResponse | dict) -> dict[str, int]:
        if isinstance(id_resp, dict):
            id_resp = IdResponse.from_dict(id_resp)
        if not isinstance(id_resp, IdResponse):
            raise TypeError(f"id response must be IdResponse or dict, got {type(id_resp).__name__}")
        return id_resp.to_input_dict()

    def _encode_response(self, response: Response | dict) -> dict[str, int]:
        if isinstance(response, dict):
            response = Response.from_dict(response)
        if not isinstance(response, Response):
            raise TypeError(f"response must be Response or dict, got {type(response).__name__}")
        return response.to_input_dict()

    # -- snapshot capture --------------------------------------------------

    def _capture_event(self, event) -> CycleSnapshot:
        return self._build_snapshot(event.tick, getattr(event.phase, "name", None))

    def _build_snapshot(self, tick: int | None, phase: str | None) -> CycleSnapshot:
        out_val = self.ports.outputs.sample()
        in_val = self.ports.inputs.sample()
        ctl_val = self.ports.control.sample()
        outputs: dict[str, int] = {}
        out_widths: dict[str, int] = {}
        in_widths: dict[str, int] = {}
        inputs: dict[str, int] = {}
        issues: list[str] = []
        for name, spec_width in OUTPUT_PORT_WIDTHS.items():
            value = out_val[name]
            out_widths[name] = value.width
            if value.width != spec_width:
                issues.append(f"output {name} width {value.width} != spec {spec_width}")
            outputs[name] = value.as_int()
        for name, spec_width in INPUT_PORT_WIDTHS.items():
            value = in_val[name]
            in_widths[name] = value.width
            if value.width != spec_width:
                issues.append(f"input {name} width {value.width} != spec {spec_width}")
            inputs[name] = value.as_int()
        return CycleSnapshot(
            tick=tick,
            phase=phase,
            outputs=outputs,
            inputs=inputs,
            output_widths=out_widths,
            input_widths=in_widths,
            width_issues=tuple(issues),
            reset=ctl_val["reset"].as_int(),
        )

    def sample_now(self, *, record: bool = True) -> CycleSnapshot:
        """Read an immutable snapshot at the current (possibly non-edge) time."""
        snap = self._build_snapshot(None, "IMMEDIATE")
        if record:
            self._current = snap
            self._history.append(snap)
            self._observe_coverage(snap, edge=False)
        return snap

    async def cycle(self) -> CycleSnapshot:
        """Advance to the next rising edge and return its monitor snapshot."""
        transfer = await self._monitor.recv()
        snap = transfer.value
        self._current = snap
        self._history.append(snap)
        self._observe_coverage(snap, edge=True)
        return snap

    @property
    def current(self) -> CycleSnapshot:
        if self._current is None:
            raise RuntimeError("no cycle snapshot captured yet")
        return self._current

    # -- lifecycle ---------------------------------------------------------

    @asynccontextmanager
    async def run(self):
        try:
            async with Execution(
                self.backend,
                drivers=[self._req_driver, self._id_driver, self._resp_driver],
                monitors=[self._monitor],
            ) as execution:
                self._execution = execution
                self._initializing = True
                try:
                    await self.reset()
                finally:
                    self._initializing = False
                yield self
        finally:
            self._execution = None
            if not self._closed:
                self.close()

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            try:
                self.backend.close()
            except Exception:
                pass

    # -- input control -----------------------------------------------------

    def set_inputs(self, **values: int) -> None:
        for name, value in values.items():
            if name not in INPUT_PORT_WIDTHS:
                raise KeyError(f"unknown input port: {name}")
            _check_uint(name, value, INPUT_PORT_WIDTHS[name])
            getattr(self.ports.inputs, name).Set(value)

    def set_redirect(self, redirect: Redirect | None = None, **kwargs: int) -> None:
        if redirect is not None and kwargs:
            raise ValueError("pass either redirect or keyword fields, not both")
        if redirect is None:
            redirect = Redirect.from_dict(kwargs)
        elif not isinstance(redirect, Redirect):
            raise TypeError(f"redirect must be Redirect or fields, got {type(redirect).__name__}")
        self.set_inputs(**redirect.to_input_dict())

    def set_ready(self, *, uncache_req: int | None = None,
                  nc_out: int | None = None, mmio_out: int | None = None) -> None:
        if uncache_req is not None:
            self.set_inputs(io_uncache_req_ready=uncache_req)
        if nc_out is not None:
            self.set_inputs(io_ncOut_ready=nc_out)
        if mmio_out is not None:
            self.set_inputs(io_mmioOut_ready=mmio_out)

    # -- reset -------------------------------------------------------------

    async def reset(self, cycles: int = 2) -> CycleSnapshot:
        """Assert asynchronous reset, hold it across edges, then release it."""
        for name in self._static_input_names:
            getattr(self.ports.inputs, name).Set(0)
        self._reset_pin.Set(1)
        await CombStable()
        immediate = self.sample_now()
        for _ in range(cycles):
            await self.cycle()
        self._reset_pin.Set(0)
        await CombStable()
        released = self.sample_now()
        await self.cycle()
        return released

    async def assert_reset_immediate(self, cycles: int = 0) -> CycleSnapshot:
        """Assert reset and return the immediate (pre-edge) observation."""
        self._reset_pin.Set(1)
        await CombStable()
        snap = self.sample_now()
        for _ in range(cycles):
            await self.cycle()
        return snap

    async def release_reset(self, cycles: int = 1) -> CycleSnapshot:
        self._reset_pin.Set(0)
        await CombStable()
        snap = self.sample_now()
        for _ in range(cycles):
            snap = await self.cycle()
        return snap

    # -- transactions ------------------------------------------------------

    async def send_request_phases(
        self, request: Request | dict, max_cycles: int = 8
    ) -> RequestPhases:
        """Drive one request and keep the sent cycle distinct from acceptance."""
        if isinstance(request, dict):
            request = Request.from_dict(request)
        if not isinstance(request, Request):
            raise TypeError(f"request must be Request or dict, got {type(request).__name__}")
        if self._cov is not None:
            self._begin_coverage_request(request)
        await self._req_driver.send(request)
        sent: CycleSnapshot | None = None
        snap = await self.cycle()
        for _ in range(max_cycles + 2):
            if sent is None and snap.inputs["io_req_valid"] == 1:
                sent = snap
            if snap.outputs["io_allocated"] == 1:
                return RequestPhases(sent=sent if sent is not None else snap, accepted=snap)
            snap = await self.cycle()
        raise TimeoutError(
            f"request was not saved (allocated never became 1); last outputs: {snap.outputs}"
        )

    async def send_request(self, request: Request | dict, max_cycles: int = 8) -> CycleSnapshot:
        """Drive a valid-only request and return the accepted (allocated=1) edge.

        Acceptance is not completion: bus handshake, response, wakeup,
        consume/writeback and exception are still outstanding obligations.
        """
        return (await self.send_request_phases(request, max_cycles=max_cycles)).accepted

    async def drive_request_once(
        self, request: Request | dict, *, track_coverage: bool = True
    ) -> CycleSnapshot:
        """Drive io_req_valid for one cycle and return that edge snapshot.

        Unlike send_request_phases this does not wait for allocated=1, so a
        request dropped by a same-cycle flush can be observed without a timeout.
        """
        if isinstance(request, dict):
            request = Request.from_dict(request)
        if not isinstance(request, Request):
            raise TypeError(f"request must be Request or dict, got {type(request).__name__}")
        if track_coverage and self._cov is not None:
            self._begin_coverage_request(request)
        await self._req_driver.send(request)
        return await self.cycle()

    async def send_id_response(self, mid: int = 0, sid: int = 0) -> tuple[CycleSnapshot, CycleSnapshot]:
        """Drive one idResp cycle; return (drive snapshot, post-edge snapshot)."""
        await self._id_driver.send(IdResponse(mid=mid, sid=sid))
        setup = await self.cycle()
        result = await self.cycle()
        return setup, result

    async def send_response(
        self,
        data: int,
        nderr: int = 0,
        error: int = 0,
        *,
        redirect_after_setup: Redirect | None = None,
    ) -> tuple[CycleSnapshot, CycleSnapshot]:
        """Drive one uncache response cycle; return (drive snapshot, post-edge snapshot).

        `redirect_after_setup` drives a redirect on the post-response cycle
        (used to observe s_wakeup same-cycle cancellation) without changing
        existing callers.
        """
        await self._resp_driver.send(Response(data=data, nderr=nderr, error=error))
        setup = await self.cycle()
        if redirect_after_setup is not None:
            self.set_redirect(redirect_after_setup)
        result = await self.cycle()
        return setup, result

    async def wait_until(self, predicate, *, max_cycles: int, description: str) -> CycleSnapshot:
        for _ in range(max_cycles):
            if predicate(self.current):
                return self.current
            await self.cycle()
        if predicate(self.current):
            return self.current
        raise TimeoutError(f"timeout waiting for {description} within {max_cycles} cycles")

    async def wait_bus_request(self, *, max_cycles: int = 12) -> CycleSnapshot:
        return await self.wait_until(
            lambda s: s.outputs["io_uncache_req_valid"] == 1,
            max_cycles=max_cycles,
            description="io_uncache_req_valid",
        )

    async def handshake_bus_request(self, *, max_cycles: int = 12) -> dict[str, CycleSnapshot]:
        """Wait for the bus request and complete a valid&&ready handshake."""
        valid_snap = await self.wait_bus_request(max_cycles=max_cycles)
        self.set_ready(uncache_req=1)
        ready_snap = await self.cycle()
        accepted_snap = await self.cycle()
        self.set_ready(uncache_req=0)
        return {"valid": valid_snap, "ready": ready_snap, "accepted": accepted_snap}

    async def wait_wakeup(self, *, max_cycles: int = 12) -> CycleSnapshot:
        return await self.wait_until(
            lambda s: bool(s.outputs["io_ncWakeup_valid"] or s.outputs["io_mmioWakeup_valid"]),
            max_cycles=max_cycles,
            description="wakeup valid",
        )

    async def wait_out_valid(self, *, max_cycles: int = 12) -> CycleSnapshot:
        return await self.wait_until(
            lambda s: bool(s.outputs["io_ncOut_valid"] or s.outputs["io_mmioOut_valid"]),
            max_cycles=max_cycles,
            description="ncOut/mmioOut valid",
        )

    async def consume(self, *, ready_hold_cycles: int = 0, max_cycles: int = 12) -> dict[str, object]:
        """Keep consumer ready low, hold for N cycles, then accept one output."""
        out_snap = await self.wait_out_valid(max_cycles=max_cycles)
        self.set_ready(nc_out=0, mmio_out=0)
        held: list[CycleSnapshot] = []
        for _ in range(ready_hold_cycles):
            held.append(await self.cycle())
        is_nc = out_snap.outputs["io_ncOut_valid"] == 1
        self.set_ready(nc_out=int(is_nc), mmio_out=int(not is_nc))
        ready_snap = await self.cycle()
        release_snap = await self.cycle()
        self.set_ready(nc_out=0, mmio_out=0)
        return {
            "valid": out_snap,
            "held": held,
            "ready": ready_snap,
            "release": release_snap,
        }

    async def wait_exception(self, *, max_cycles: int = 12) -> tuple[CycleSnapshot, CycleSnapshot]:
        """Wait for the one-cycle exception report and its withdrawal."""
        report = await self.wait_until(
            lambda s: s.outputs["io_exception_valid"] == 1,
            max_cycles=max_cycles,
            description="io_exception_valid",
        )
        withdrew = await self.cycle()
        return report, withdrew

    async def finish(self, *, timeout_cycles: int = 8, observe_cycles: int = 2) -> CycleSnapshot:
        """Check that no completion obligation or extra output remains.

        Waits at most timeout_cycles for the DUT to become idle, then observes
        observe_cycles further edges.  It never resets the DUT or fabricates
        missing responses to clear debt.
        """
        if timeout_cycles < 0 or observe_cycles < 0:
            raise ValueError("finish cycle budgets must be non-negative")
        issues = sorted({issue for snap in self._history for issue in snap.width_issues})
        if issues:
            raise AssertionError(f"sampled port width mismatch: {issues}")

        def idle(snapshot: CycleSnapshot) -> bool:
            return all(snapshot.outputs[name] == 0 for name in IDLE_OUTPUTS)

        try:
            await self.wait_until(
                idle,
                max_cycles=timeout_cycles,
                description="no outstanding completion obligations",
            )
        except TimeoutError as exc:
            residual = {
                name: self.current.outputs[name]
                for name in IDLE_OUTPUTS
                if self.current.outputs[name]
            }
            raise AssertionError(f"unsettled completion obligations: {residual}") from exc
        for _ in range(observe_cycles):
            snap = await self.cycle()
            snap.assert_widths()
            residual = {name: snap.outputs[name] for name in IDLE_OUTPUTS if snap.outputs[name]}
            if residual:
                raise AssertionError(f"unexpected completion output: {residual}")
        return self.current

    async def idle_cycles(self, count: int) -> list[CycleSnapshot]:
        """Advance \`count\` rising edges without driving new transactions."""
        return [await self.cycle() for _ in range(count)]

    async def run_transaction(
        self,
        request: Request | dict,
        response: Response | dict,
        *,
        sid: int = 0,
        ready_hold_cycles: int = 0,
        id_mid: int = 0,
        finish_timeout_cycles: int = 8,
        finish_observe_cycles: int = 2,
    ) -> dict[str, object]:
        """Run one complete legal transaction and check its final idle state."""
        if isinstance(response, dict):
            response = Response.from_dict(response)
        if not isinstance(response, Response):
            raise TypeError(f"response must be Response or dict, got {type(response).__name__}")
        phases = await self.send_request_phases(request)
        save = phases.accepted
        bus = await self.handshake_bus_request()
        id_setup, id_result = await self.send_id_response(mid=id_mid, sid=sid)
        resp_setup, resp_result = await self.send_response(
            response.data, response.nderr, response.error
        )
        wake = await self.wait_wakeup()
        out = await self.wait_out_valid()
        fire = await self.consume(ready_hold_cycles=ready_hold_cycles)
        report, withdrew = await self.wait_exception()
        finished = await self.finish(
            timeout_cycles=finish_timeout_cycles,
            observe_cycles=finish_observe_cycles,
        )
        return {
            "sent": phases.sent,
            "save": save,
            "bus": bus,
            "id_setup": id_setup,
            "id_result": id_result,
            "resp_setup": resp_setup,
            "resp_result": resp_result,
            "wake": wake,
            "out": out,
            "fire": fire,
            "exception": report,
            "withdrew": withdrew,
            "finished": finished,
        }

    # -- coverage observation ---------------------------------------------

    def _new_cov_state(self) -> dict[str, object]:
        return {
            "last_edge": None,
            "last_ready": None,
            "reset_active": False,
            "reset_context": None,
            "awaiting_reset_new": False,
            "reset_new_armed": False,
            "in_flight": False,
            "active_request": None,
            "save_seen": False,
            "save_snap": None,
            "save_type": None,
            "save_clean_controls": False,
            "save_pending": None,
            "issue_seen": False,
            "pending_changed_wait": False,
            "req_state": None,
            "req_handshake_done": False,
            "resp_accepted": False,
            "resp": None,
            "pending_wake": None,
            "pending_exc": None,
            "out_state": None,
            "pending_out_release": None,
            "redirect_seen_for_active": False,
            "completed_count": 0,
            "prev_completed": None,
        }

    def _begin_coverage_request(self, request: Request) -> None:
        """Start per-transaction observation when a legal request is driven."""
        st = self._cov
        st["active_request"] = request
        st["in_flight"] = False
        st["save_seen"] = False
        st["save_snap"] = None
        st["save_type"] = None
        st["save_clean_controls"] = False
        st["save_pending"] = None
        st["issue_seen"] = False
        st["pending_changed_wait"] = False
        st["req_state"] = None
        st["req_handshake_done"] = False
        st["resp_accepted"] = False
        st["resp"] = None
        st["out_state"] = None
        st["pending_out_release"] = None
        st["redirect_seen_for_active"] = False

    def _observe_coverage(self, snap: CycleSnapshot, *, edge: bool) -> None:
        """Sample formal coverage from the single monitor snapshot path.

        Every hit is derived from the real DUT output/input snapshot captured
        at this edge.  Match flags are computed against the independent
        expected-value helpers in this module, so a wrong DUT value does not
        earn a match hit; the same snapshot is checked by the test's ut_check
        comparison.  Reset events also observe immediate (pre-edge) snapshots.
        """
        if self.coverage is None:
            return
        st = self._cov
        if self._initializing:
            if edge:
                st["last_edge"] = snap
            return
        prev = st["last_edge"]

        # ---- asynchronous reset context ---------------------------------
        if snap.reset == 1:
            if not st["reset_active"]:
                active_now = bool(
                    st["in_flight"]
                    or (prev is not None and not _async_controls_clear(prev.outputs))
                )
                context = "inflight" if active_now else "idle"
                self.coverage.sample(
                    "reset",
                    {
                        "reset_context": context,
                        "async_clear": _async_controls_clear(snap.outputs),
                    },
                )
                st["reset_active"] = True
                st["reset_context"] = context
                st["awaiting_reset_new"] = True
                st["reset_new_armed"] = False
                st["in_flight"] = False
                st["active_request"] = None
                st["save_seen"] = False
                st["save_snap"] = None
                st["issue_seen"] = False
                st["req_state"] = None
                st["req_handshake_done"] = False
                st["resp_accepted"] = False
                st["resp"] = None
                st["out_state"] = None
                st["pending_out_release"] = None
                st["pending_wake"] = None
                st["pending_exc"] = None
                st["redirect_seen_for_active"] = False
            elif edge:
                self.coverage.sample(
                    "reset",
                    {
                        "reset_context": st["reset_context"],
                        "exc_clear": snap.outputs["io_exception_valid"] == 0,
                    },
                )
            if edge:
                st["last_edge"] = snap
                st["last_ready"] = (
                    snap.inputs["io_uncache_req_ready"],
                    snap.inputs["io_ncOut_ready"],
                    snap.inputs["io_mmioOut_ready"],
                )
            return

        if st["reset_active"]:
            ctx = st["reset_context"]
            if ctx == "inflight":
                self.coverage.sample(
                    "reset",
                    {
                        "reset_context": ctx,
                        "no_old_complete": _controls_clear(snap.outputs),
                    },
                )
            st["reset_active"] = False
            st["last_edge"] = snap
            st["last_ready"] = (
                snap.inputs["io_uncache_req_ready"],
                snap.inputs["io_ncOut_ready"],
                snap.inputs["io_mmioOut_ready"],
            )
            if not edge:
                return
            prev = snap

        if not edge:
            return

        active = st["active_request"]

        # ---- deferred release observation after writeback handshake -----
        if st["pending_out_release"] is not None:
            info = st["pending_out_release"]
            st["pending_out_release"] = None
            released = bool(
                snap.outputs["io_allocated"] == 0
                and snap.outputs["io_slaveId_valid"] == 0
                and snap.outputs["io_ncOut_valid"] == 0
                and snap.outputs["io_mmioOut_valid"] == 0
                and snap.outputs["io_uncache_req_valid"] == 0
            )
            self.coverage.sample(
                "out",
                {
                    "out_type": info["out_type"],
                    "out_payload_match": info["payload_match"],
                    "out_backpressure": info["backpressure"],
                    "out_hold": info["held"],
                    "out_release": released,
                    "other_out_invalid": info["other_out_invalid"],
                    "mmio_select_state": info["mmio_select_state"],
                },
            )
            self.coverage.sample("alloc", {"writeback_clear": released})
            if released:
                st["in_flight"] = False
                st["completed_count"] += 1
                if active is not None and st["resp"] is not None:
                    st["prev_completed"] = {
                        "type": "nc" if active.is_nc else "mmio",
                        "request": active,
                        "response": st["resp"],
                    }
                self.coverage.sample(
                    "flush",
                    {"no_redirect_complete": not st["redirect_seen_for_active"]},
                )
                if st["awaiting_reset_new"] and st["reset_new_armed"]:
                    new_type = (
                        "nc" if (active is not None and active.is_nc) else "mmio"
                    )
                    self.coverage.sample(
                        "reset",
                        {
                            "reset_context": st["reset_context"],
                            "new_complete": True,
                        },
                    )
                    self.coverage.sample(
                        "reuse",
                        {
                            "round_type": new_type,
                            "after_reset_complete": True,
                        },
                    )
                    st["awaiting_reset_new"] = False
                    st["reset_new_armed"] = False

        # ---- deferred exception pulse withdrawal ------------------------
        if st["pending_exc"] is not None:
            info = st["pending_exc"]
            st["pending_exc"] = None
            pulse = snap.outputs["io_exception_valid"] == 0
            self.coverage.sample(
                "exc",
                {
                    "exc_error": info["error"],
                    "exc_pulse": pulse,
                    "exc_meta": info["meta"],
                    "exc_bit5": info["bit5"],
                    "exc_bit19": info["bit19"],
                },
            )

        # ---- deferred wakeup single-cycle pulse -------------------------
        if st["pending_wake"] is not None:
            info = st["pending_wake"]
            st["pending_wake"] = None
            wake_quiet = (
                snap.outputs["io_ncWakeup_valid"] == 0
                and snap.outputs["io_mmioWakeup_valid"] == 0
            )
            if active is not None:
                if active.is_nc:
                    out_ok = (
                        snap.outputs["io_ncOut_valid"] == 1
                        and snap.outputs["io_mmioOut_valid"] == 0
                    )
                else:
                    out_ok = (
                        snap.outputs["io_mmioOut_valid"] == 1
                        and snap.outputs["io_ncOut_valid"] == 0
                    )
            else:
                out_ok = (
                    snap.outputs["io_ncOut_valid"] == 1
                    or snap.outputs["io_mmioOut_valid"] == 1
                )
            self.coverage.sample(
                "wake",
                {
                    "wake_type": info["type"],
                    "wake_lqidx_match": info["lqidx"],
                    "wake_pulse": bool(wake_quiet and out_ok),
                },
            )

        # ---- first / duplicate response at this result edge -------------
        if prev is not None and prev.inputs["io_uncache_resp_valid"] == 1:
            rdata = prev.inputs["io_uncache_resp_bits_data"]
            rnderr = prev.inputs["io_uncache_resp_bits_nderr"]
            rerror = prev.inputs["io_uncache_resp_bits_error"]
            if not st["resp_accepted"] and active is not None:
                response = Response(data=rdata, nderr=rnderr, error=rerror)
                out_type = "nc" if active.is_nc else "mmio"
                data_ok = _out_data(snap, out_type) == rdata
                if active.is_nc:
                    wake_ok = (
                        snap.outputs["io_ncWakeup_valid"] == 1
                        and snap.outputs["io_mmioWakeup_valid"] == 0
                    )
                else:
                    wake_ok = (
                        snap.outputs["io_mmioWakeup_valid"] == 1
                        and snap.outputs["io_ncWakeup_valid"] == 0
                    )
                self.coverage.sample(
                    "resp",
                    {
                        "response_error": f"{rnderr}{rerror}",
                        "data_captured": data_ok,
                        "enter_wakeup": wake_ok,
                    },
                )
                st["resp_accepted"] = True
                st["resp"] = response
            elif st["resp_accepted"] and active is not None and st["resp"] is not None:
                out_type = "nc" if active.is_nc else "mmio"
                data_ok = _out_data(snap, out_type) == st["resp"].data
                err5, err19 = _out_error_bits(snap.outputs, out_type)
                err_ok = err5 == st["resp"].nderr and err19 == st["resp"].error
                self.coverage.sample(
                    "resp",
                    {
                        "duplicate_data_masked": data_ok,
                        "duplicate_error_masked": err_ok,
                    },
                )

        # ---- current wakeup observation ---------------------------------
        w_nc = snap.outputs["io_ncWakeup_valid"]
        w_mmio = snap.outputs["io_mmioWakeup_valid"]
        if (w_nc or w_mmio) and st["pending_wake"] is None:
            if w_nc == 1 and w_mmio == 0:
                wtype = "nc"
                wflag = snap.outputs["io_ncWakeup_bits_flag"]
                wval = snap.outputs["io_ncWakeup_bits_value"]
                req_type_ok = active is not None and active.is_nc
            elif w_mmio == 1 and w_nc == 0:
                wtype = "mmio"
                wflag = snap.outputs["io_mmioWakeup_bits_flag"]
                wval = snap.outputs["io_mmioWakeup_bits_value"]
                req_type_ok = active is not None and active.is_mmio
            else:
                wtype = "unobserved"
                wflag = 0
                wval = 0
                req_type_ok = False
            lq_ok = bool(
                req_type_ok
                and active is not None
                and wflag == active.lqIdx_flag
                and wval == active.lqIdx_value
            )
            self.coverage.sample(
                "wake",
                {
                    "wake_type": wtype,
                    "wake_lqidx_match": lq_ok,
                    "wake_pulse": False,
                },
            )
            st["pending_wake"] = {"type": wtype, "lqidx": lq_ok}

        # ---- current exception report -----------------------------------
        if snap.outputs["io_exception_valid"] == 1:
            if active is not None and st["resp"] is not None:
                bit5 = snap.outputs["io_exception_bits_uop_exceptionVec_5"]
                bit19 = snap.outputs["io_exception_bits_uop_exceptionVec_19"]
                expected = expected_exception(active, st["resp"])
                excluded = (
                    "io_exception_valid",
                    "io_exception_bits_uop_exceptionVec_5",
                    "io_exception_bits_uop_exceptionVec_19",
                )
                meta_ok = all(
                    snap.outputs[name] == value
                    for name, value in expected.items()
                    if name not in excluded
                )
                bit5_ok = bit5 == st["resp"].nderr
                bit19_ok = bit19 == st["resp"].error
                error_kind = f"{bit5}{bit19}"
                self.coverage.sample(
                    "exc",
                    {
                        "exc_error": error_kind,
                        "exc_pulse": False,
                        "exc_meta": meta_ok,
                        "exc_bit5": bit5_ok,
                        "exc_bit19": bit19_ok,
                    },
                )
                st["pending_exc"] = {
                    "error": error_kind,
                    "meta": meta_ok,
                    "bit5": bit5_ok,
                    "bit19": bit19_ok,
                }

        # ---- consume output valid / backpressure / handshake ------------
        out_type = _out_valid_type(snap.outputs)
        if out_type is not None:
            ready = (
                snap.inputs["io_ncOut_ready"]
                if out_type == "nc"
                else snap.inputs["io_mmioOut_ready"]
            )
            payload_tuple = _out_payload_tuple(snap, out_type)
            payload_match = False
            if active is not None and st["resp"] is not None:
                expected_fields = _out_payload_fields(active, st["resp"])
                payload_match = all(
                    snap.outputs[name] == value
                    for name, value in expected_fields.items()
                )
                if (
                    payload_match
                    and st["prev_completed"] is not None
                    and st["save_clean_controls"]
                ):
                    prev_resp = st["prev_completed"]["response"]
                    if st["resp"].data != prev_resp.data:
                        self.coverage.sample(
                            "reuse", {"start_state_clean": True}
                        )
            if out_type == "nc":
                other_invalid = (
                    "nc_wait_mmio_invalid"
                    if snap.outputs["io_mmioOut_valid"] == 0
                    else "none"
                )
            else:
                other_invalid = (
                    "mmio_wait_nc_invalid"
                    if snap.outputs["io_ncOut_valid"] == 0
                    else "none"
                )
            if out_type == "mmio" and snap.outputs["io_mmioSelect"] == 1:
                mmio_select_state = "mmio_nonidle_1"
            elif out_type == "nc" and snap.outputs["io_mmioSelect"] == 0:
                mmio_select_state = "nc_nonidle_0"
            else:
                mmio_select_state = "none"
            st_out = st["out_state"]
            if st_out is None or st_out["out_type"] != out_type:
                st_out = {"out_type": out_type, "bp_count": 0, "payloads": []}
                st["out_state"] = st_out
            if ready == 1:
                bp = st_out["bp_count"]
                bp_class = (
                    "none" if bp == 0 else ("short" if bp <= 2 else "long")
                )
                held = bp > 0 and all(
                    payload == payload_tuple for payload in st_out["payloads"]
                )
                self.coverage.sample(
                    "out",
                    {
                        "out_type": out_type,
                        "out_payload_match": payload_match,
                        "out_backpressure": bp_class,
                        "out_hold": held,
                        "out_release": False,
                        "other_out_invalid": other_invalid,
                        "mmio_select_state": mmio_select_state,
                    },
                )
                st["pending_out_release"] = {
                    "out_type": out_type,
                    "payload_match": payload_match,
                    "backpressure": bp_class,
                    "held": held,
                    "other_out_invalid": other_invalid,
                    "mmio_select_state": mmio_select_state,
                }
                st["out_state"] = None
            else:
                st_out["bp_count"] += 1
                st_out["payloads"].append(payload_tuple)
                self.coverage.sample(
                    "out",
                    {
                        "out_type": out_type,
                        "out_payload_match": payload_match,
                        "out_backpressure": "unobserved",
                        "other_out_invalid": other_invalid,
                        "mmio_select_state": mmio_select_state,
                    },
                )
        elif st["pending_out_release"] is None:
            if (
                _controls_clear(snap.outputs)
                and snap.outputs["io_mmioSelect"] == 0
            ):
                self.coverage.sample("out", {"mmio_select_state": "idle_0"})

        # ---- idResp bind / hold / release -------------------------------
        if prev is not None and prev.inputs["io_uncache_idResp_valid"] == 1:
            mid = prev.inputs["io_uncache_idResp_bits_mid"]
            sid = prev.inputs["io_uncache_idResp_bits_sid"]
            if mid == 0:
                kind = "match_mid0"
            elif mid == 0x7F:
                kind = "mismatch_allones"
            elif (mid & 0x40) != 0:
                kind = "mismatch_high"
            else:
                kind = "mismatch_low"
            wb_prev = _writeback(prev)
            slave_id_value = (
                snap.outputs["io_slaveId_bits"]
                if snap.outputs["io_slaveId_valid"] == 1
                else -1
            )
            bound = bool(
                mid == 0
                and prev.outputs["io_allocated"] == 1
                and not wb_prev
                and snap.outputs["io_slaveId_valid"] == 1
                and snap.outputs["io_slaveId_bits"] == sid
                and prev.inputs["io_req_valid"] == 0
                and prev.inputs["io_redirect_valid"] == 0
            )
            priority_wb = bool(
                mid == 0
                and prev.outputs["io_allocated"] == 1
                and wb_prev
                and snap.outputs["io_allocated"] == 0
                and snap.outputs["io_slaveId_valid"] == 0
                and snap.outputs["io_exception_valid"] == 1
            )
            self.coverage.sample(
                "id_bind",
                {
                    "id_response_kind": kind,
                    "slave_id_value": slave_id_value,
                    "bind_result": bound,
                    "priority_wb": priority_wb,
                },
            )
        if (
            prev is not None
            and snap.outputs["io_slaveId_valid"] == 1
            and prev.outputs["io_slaveId_valid"] == 1
            and snap.outputs["io_slaveId_bits"] == prev.outputs["io_slaveId_bits"]
            and snap.outputs["io_allocated"] == 1
            and prev.outputs["io_allocated"] == 1
            and snap.inputs["io_uncache_idResp_valid"] == 0
            and prev.inputs["io_uncache_idResp_valid"] == 0
            and snap.inputs["io_req_valid"] == 0
            and snap.inputs["io_redirect_valid"] == 0
        ):
            self.coverage.sample("id_bind", {"hold": True})
        if (
            prev is not None
            and _writeback(prev)
            and prev.outputs["io_slaveId_valid"] == 1
            and snap.outputs["io_allocated"] == 0
            and snap.outputs["io_slaveId_valid"] == 0
        ):
            self.coverage.sample("id_bind", {"release": True})

        # ---- request save, issue and bus request handshake --------------
        if active is not None and not st["save_seen"]:
            if snap.outputs["io_allocated"] == 1:
                st["save_snap"] = snap
                st["save_seen"] = True
                st["in_flight"] = True
                actual_type = (
                    "nc" if snap.outputs["io_uncache_req_bits_nc"] == 1 else "mmio"
                )
                st["save_type"] = actual_type
                nc_mmio = (
                    snap.outputs["io_mmioSelect"] if actual_type == "nc" else -1
                )
                clean = bool(
                    snap.outputs["io_slaveId_valid"] == 0
                    and snap.outputs["io_ncOut_bits_uop_exceptionVec_5"] == 0
                    and snap.outputs["io_ncOut_bits_uop_exceptionVec_19"] == 0
                    and snap.outputs["io_mmioOut_bits_uop_exceptionVec_5"] == 0
                    and snap.outputs["io_mmioOut_bits_uop_exceptionVec_19"] == 0
                )
                st["save_clean_controls"] = bool(
                    snap.outputs["io_allocated"] == 1
                    and snap.outputs["io_slaveId_valid"] == 0
                    and snap.outputs["io_ncWakeup_valid"] == 0
                    and snap.outputs["io_mmioWakeup_valid"] == 0
                    and snap.outputs["io_ncOut_valid"] == 0
                    and snap.outputs["io_mmioOut_valid"] == 0
                    and snap.outputs["io_exception_valid"] == 0
                )
                self.coverage.sample(
                    "alloc",
                    {
                        "save_type": actual_type,
                        "allocated_after_save": snap.outputs["io_allocated"],
                        "nc_mmio_select": nc_mmio,
                        "save_clean": clean,
                    },
                )
                prev_completed = st["prev_completed"]
                if prev_completed is None:
                    transition = "unobserved"
                    clear_old_error = False
                else:
                    prev_type = prev_completed["type"]
                    if prev_type == "nc" and actual_type == "mmio":
                        transition = "nc_to_mmio"
                    elif prev_type == "mmio" and actual_type == "nc":
                        transition = "mmio_to_nc"
                    else:
                        transition = "unobserved"
                    prev_resp = prev_completed["response"]
                    clear_old_error = bool(
                        (prev_resp.nderr or prev_resp.error) and clean
                    )
                self.coverage.sample(
                    "reuse",
                    {
                        "round_type": actual_type,
                        "round_transition": transition,
                        "clear_error_state": clear_old_error,
                    },
                )
                st["save_pending"] = _pending_tuple(snap)
                st["pending_changed_wait"] = False
                if st["awaiting_reset_new"]:
                    st["reset_new_armed"] = True

        if active is not None and st["save_seen"] and not st["issue_seen"]:
            if snap.outputs["io_uncache_req_valid"] == 1:
                save = st["save_snap"]
                save_valid = (
                    save.outputs["io_uncache_req_valid"]
                    if save is not None
                    else -1
                )
                issue_type = (
                    "nc" if snap.outputs["io_uncache_req_bits_nc"] == 1 else "mmio"
                )
                if active.is_nc:
                    timing = (
                        "nc_after_save"
                        if (save is not None and save_valid == 0)
                        else "unobserved"
                    )
                else:
                    pend_now = _pending_tuple(snap)
                    timing = (
                        "mmio_pending_eq"
                        if (
                            save is not None
                            and save_valid == 0
                            and pend_now == _request_robidx(active)
                        )
                        else "unobserved"
                    )
                delayed = bool(
                    active.is_mmio
                    and save is not None
                    and st["save_pending"] is not None
                    and _pending_tuple(snap) != st["save_pending"]
                    and st["pending_changed_wait"]
                )
                self.coverage.sample(
                    "issue",
                    {
                        "issue_type": issue_type,
                        "save_cycle_req_valid": save_valid,
                        "issue_timing": timing,
                        "pending_ptr_delay": "delayed" if delayed else "unobserved",
                    },
                )
                st["issue_seen"] = True
                st["req_state"] = {"bp_count": 0, "payloads": [], "first": None}
            else:
                if (
                    active.is_mmio
                    and st["save_pending"] is not None
                    and _pending_tuple(snap) != st["save_pending"]
                    and snap.outputs["io_uncache_req_valid"] == 0
                ):
                    st["pending_changed_wait"] = True

        if (
            active is not None
            and st["issue_seen"]
            and not st["req_handshake_done"]
            and st["req_state"] is not None
        ):
            if snap.outputs["io_uncache_req_valid"] == 1:
                req_state = st["req_state"]
                payload = _req_payload_tuple(snap)
                if req_state["first"] is None:
                    req_state["first"] = payload
                if snap.inputs["io_uncache_req_ready"] == 1:
                    bp = req_state["bp_count"]
                    bp_class = (
                        "none" if bp == 0 else ("short" if bp <= 2 else "long")
                    )
                    held = bool(
                        bp > 0
                        and all(p == payload for p in req_state["payloads"])
                    )
                    req_type = (
                        "nc"
                        if snap.outputs["io_uncache_req_bits_nc"] == 1
                        else "mmio"
                    )
                    mask_half = "high" if ((active.paddr >> 3) & 1) else "low"
                    self.coverage.sample(
                        "req",
                        {
                            "req_type": req_type,
                            "req_backpressure": bp_class,
                            "payload_hold": held,
                            "req_handshake": True,
                            "mask_half": mask_half,
                        },
                    )
                    st["req_handshake_done"] = True
                    st["req_state"] = None
                else:
                    req_state["bp_count"] += 1
                    req_state["payloads"].append(payload)

        # ---- flush redirect observations --------------------------------
        if active is not None and st["in_flight"] and snap.inputs["io_redirect_valid"] == 1:
            st["redirect_seen_for_active"] = True
        if (
            snap.inputs["io_redirect_valid"] == 1
            and snap.outputs["io_allocated"] == 0
            and snap.inputs["io_req_valid"] == 0
            and _controls_clear(snap.outputs)
            and snap.outputs["io_mmioSelect"] == 0
        ):
            self.coverage.sample("flush", {"idle_redirect_unchanged": True})

        # ---- idle reuse observations ------------------------------------
        if (
            st["completed_count"] > 0
            and not st["in_flight"]
            and snap.inputs["io_req_valid"] == 0
            and snap.inputs["io_uncache_idResp_valid"] == 0
            and snap.inputs["io_uncache_resp_valid"] == 0
            and snap.inputs["io_redirect_valid"] == 0
            and _controls_clear(snap.outputs)
            and snap.outputs["io_mmioSelect"] == 0
        ):
            ready_tuple = (
                snap.inputs["io_uncache_req_ready"],
                snap.inputs["io_ncOut_ready"],
                snap.inputs["io_mmioOut_ready"],
            )
            prev_ready = st["last_ready"]
            changed = prev_ready is not None and ready_tuple != prev_ready
            self.coverage.sample(
                "reuse",
                {
                    "idle_quiet": True,
                    "unrelated_ready": bool(changed),
                },
            )

        st["last_edge"] = snap
        st["last_ready"] = (
            snap.inputs["io_uncache_req_ready"],
            snap.inputs["io_ncOut_ready"],
            snap.inputs["io_mmioOut_ready"],
        )

    # -- comparison --------------------------------------------------------

    def check(self, cell_id: str, *, expected, actual) -> None:
        """Run the project comparison and associate a verification matrix id."""
        if self.ut_check is not None:
            self.ut_check(cell_id, expected=expected, actual=actual)
        else:
            self.scoreboard.check(expected=expected, actual=actual)

    def check_outputs(self, cell_id: str, snapshot: CycleSnapshot, expected: dict[str, int]) -> None:
        """Compare selected output fields from one shared snapshot.

        Expected values keep specification precision: an out-of-range
        expectation or a sampled width differing from the specification fails
        before value comparison can silently truncate.
        """
        if not expected:
            raise ValueError("expected output fields must not be empty")
        actual: dict[str, int] = {}
        for name, value in expected.items():
            if name not in OUTPUT_PORT_WIDTHS:
                raise KeyError(f"unknown output port: {name}")
            width = OUTPUT_PORT_WIDTHS[name]
            _check_uint(f"expected {name}", value, width)
            sampled_width = snapshot.output_widths.get(name)
            if sampled_width != width:
                raise AssertionError(
                    f"{cell_id}: sampled width {sampled_width} for {name} "
                    f"differs from spec width {width}"
                )
            actual[name] = snapshot.outputs[name]
        self.check(cell_id, expected=expected, actual=actual)
