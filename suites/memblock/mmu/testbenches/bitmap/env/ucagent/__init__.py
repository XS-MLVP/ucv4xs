"""Bitmap ToffeeUT environment.

This module owns the six environment responsibilities for the Bitmap DUT:

* port binding   - every non-clock Bitmap port is bound through ``Bundle.bind``
                   with its real direction and width from the DUT package.
* driver         - ``BitmapDriver`` is the single owner of every input pin.
                   Generic Toffee drivers target one request stream; Bitmap has
                   eight independent channels (req, pmp, cache, mem, masks, resp
                   ready, wakeup ready and sys control) that are driven together
                   on each cycle, so the driver is a documented custom component
                   that still uses ``Bundle.drive`` and exclusive pin claims.
* monitor        - ``BitmapMonitor`` wraps ``SamplingMonitor`` and captures one
                   immutable output snapshot per rising clock edge.
* checker        - ``BitmapChecker`` exposes Toffee ``Scoreboard`` comparison
                   and an optional matrix-id ``ut_check`` entry.
* coverage       - ``BitmapCoverageCollector`` from ``ut_project/coverage.py``
                   is owned by the environment and sampled on the single
                   observation path.
* env            - ``BitmapEnv`` owns reset, cycle stepping and session
                   lifecycle (Execution, Backend and DUT release order).
"""

from __future__ import annotations

import copy
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from toffee import (
    Bundle,
    Execution,
    FallingEdge,
    Field,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    XCommClockBackend,
)

from suites.memblock.mmu.testbenches.bitmap.env.ucagent.coverage import BitmapCoverageCollector

from .coverage_model import BitmapRefModel


INPUT_LAYOUT: dict[str, dict[str, tuple[str, int]]] = {
    "sys": {
        "reset": ("reset", 1),
        "sfence_valid": ("io_sfence_valid", 1),
        "csr_satp_changed": ("io_csr_satp_changed", 1),
        "csr_vsatp_changed": ("io_csr_vsatp_changed", 1),
        "csr_hgatp_changed": ("io_csr_hgatp_changed", 1),
        "csr_priv_virt_changed": ("io_csr_priv_virtChanged", 1),
        "mbmc_bma": ("io_csr_mbmc_BMA", 58),
    },
    "req": {
        "valid": ("io_req_valid", 1),
        "bmppn": ("io_req_bits_bmppn", 36),
        "id": ("io_req_bits_id", 3),
        "vpn": ("io_req_bits_vpn", 38),
        "level": ("io_req_bits_level", 2),
        "way_info": ("io_req_bits_way_info", 4),
        "hptw_bypassed": ("io_req_bits_hptw_bypassed", 1),
        "s2xlate": ("io_req_bits_s2xlate", 2),
        "n": ("io_req_bits_n", 1),
    },
    "pmp": {
        "resp_ld": ("io_pmp_resp_ld", 1),
        "resp_mmio": ("io_pmp_resp_mmio", 1),
    },
    "cache": {
        "req_ready": ("io_cache_req_ready", 1),
        "resp_valid": ("io_cache_resp_valid", 1),
        "resp_hit": ("io_cache_resp_bits_hit", 1),
        "resp_cfs_0": ("io_cache_resp_bits_cfs_0", 1),
        "resp_cfs_1": ("io_cache_resp_bits_cfs_1", 1),
        "resp_cfs_2": ("io_cache_resp_bits_cfs_2", 1),
        "resp_cfs_3": ("io_cache_resp_bits_cfs_3", 1),
        "resp_cfs_4": ("io_cache_resp_bits_cfs_4", 1),
        "resp_cfs_5": ("io_cache_resp_bits_cfs_5", 1),
        "resp_cfs_6": ("io_cache_resp_bits_cfs_6", 1),
        "resp_cfs_7": ("io_cache_resp_bits_cfs_7", 1),
        "resp_order": ("io_cache_resp_bits_order", 8),
    },
    "mem": {
        "req_ready": ("io_mem_req_ready", 1),
        "resp_valid": ("io_mem_resp_valid", 1),
        "resp_id": ("io_mem_resp_bits_id", 4),
        "resp_value": ("io_mem_resp_bits_value", 512),
        "req_mask_0": ("io_mem_req_mask_0", 1),
        "req_mask_1": ("io_mem_req_mask_1", 1),
        "req_mask_2": ("io_mem_req_mask_2", 1),
        "req_mask_3": ("io_mem_req_mask_3", 1),
        "req_mask_4": ("io_mem_req_mask_4", 1),
        "req_mask_5": ("io_mem_req_mask_5", 1),
        "req_mask_6": ("io_mem_req_mask_6", 1),
        "req_mask_7": ("io_mem_req_mask_7", 1),
    },
    "resp": {
        "ready": ("io_resp_ready", 1),
    },
    "wakeup": {
        "ready": ("io_wakeup_ready", 1),
    },
}


OUTPUT_LAYOUT: dict[str, dict[str, tuple[str, int]]] = {
    "req": {
        "ready": ("io_req_ready", 1),
    },
    "pmp": {
        "req_addr": ("io_pmp_req_bits_addr", 48),
    },
    "cache": {
        "req_valid": ("io_cache_req_valid", 1),
        "req_order": ("io_cache_req_bits_order", 8),
        "req_tag": ("io_cache_req_bits_tag", 36),
        "resp_ready": ("io_cache_resp_ready", 1),
    },
    "mem": {
        "req_valid": ("io_mem_req_valid", 1),
        "req_addr": ("io_mem_req_bits_addr", 48),
        "req_id": ("io_mem_req_bits_id", 4),
    },
    "resp": {
        "valid": ("io_resp_valid", 1),
        "cf": ("io_resp_bits_cf", 1),
        "cfs_0": ("io_resp_bits_cfs_0", 1),
        "cfs_1": ("io_resp_bits_cfs_1", 1),
        "cfs_2": ("io_resp_bits_cfs_2", 1),
        "cfs_3": ("io_resp_bits_cfs_3", 1),
        "cfs_4": ("io_resp_bits_cfs_4", 1),
        "cfs_5": ("io_resp_bits_cfs_5", 1),
        "cfs_6": ("io_resp_bits_cfs_6", 1),
        "cfs_7": ("io_resp_bits_cfs_7", 1),
        "id": ("io_resp_bits_id", 3),
    },
    "wakeup": {
        "valid": ("io_wakeup_valid", 1),
        "set_index": ("io_wakeup_bits_setIndex", 6),
        "tag": ("io_wakeup_bits_tag", 38),
        "way_info": ("io_wakeup_bits_way_info", 4),
        "pte_index": ("io_wakeup_bits_pte_index", 3),
        "check_success": ("io_wakeup_bits_check_success", 1),
        "s2xlate": ("io_wakeup_bits_s2xlate", 2),
    },
    "refill": {
        "valid": ("io_refill_valid", 1),
        "tag": ("io_refill_bits_tag", 36),
        "data": ("io_refill_bits_data", 64),
    },
}


SPEC_RESPONSE_WIDTHS: dict[str, int] = {"id": 3, "cf": 1, "cfs": 8}


def _require_int(value: Any, name: str, width: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name}={value} exceeds width {width}")
    return value


def _require_flag(value: Any, name: str) -> int:
    if isinstance(value, bool):
        return int(value)
    if not isinstance(value, int):
        raise TypeError(f"{name} must be an int or bool")
    if value not in (0, 1):
        raise ValueError(f"{name}={value} must be 0 or 1")
    return value


def _schema_from_layout(layout: Mapping[str, Mapping[str, tuple[str, int]]]) -> dict[str, dict[str, Field]]:
    return {
        channel: {
            name: Field(source, width=width)
            for name, (source, width) in fields.items()
        }
        for channel, fields in layout.items()
    }


def bind_inputs(dut: Any) -> Bundle:
    """Bind every Bitmap input port with its declared width and direction."""
    return Bundle.bind(dut, _schema_from_layout(INPUT_LAYOUT), path="bitmap.inputs")


def bind_outputs(dut: Any) -> Bundle:
    """Bind every Bitmap output port with its declared width and direction."""
    return Bundle.bind(dut, _schema_from_layout(OUTPUT_LAYOUT), path="bitmap.outputs")


def _get(node: Any, key: str) -> Any:
    try:
        return node[key]
    except (TypeError, KeyError, IndexError):
        return getattr(node, key)


def _leaf_int(node: Any) -> int:
    return int(node.as_int())


def _cfs_byte(node: Any) -> int:
    value = 0
    for index in range(8):
        value |= _leaf_int(_get(node, f"cfs_{index}")) << index
    return value


@dataclass(frozen=True)
class ReqRequest:
    """One traversal request accepted through the io_req channel."""

    id: int
    bmppn: int
    vpn: int
    level: int = 0
    way_info: int = 0
    hptw_bypassed: int = 0
    s2xlate: int = 0
    n: int = 0

    REQUIRED_FIELDS = ("id", "bmppn", "vpn")
    FIELD_WIDTHS = {
        "id": 3,
        "bmppn": 36,
        "vpn": 38,
        "level": 2,
        "way_info": 4,
        "hptw_bypassed": 1,
        "s2xlate": 2,
        "n": 1,
    }

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        for name, width in self.FIELD_WIDTHS.items():
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError(f"request field {name} must be an int")
            if not 0 <= value < (1 << width):
                raise ValueError(f"request field {name}={value} exceeds width {width}")

    @classmethod
    def from_mapping(
        cls, fields: Mapping[str, Any], *, require_all: bool = False
    ) -> "ReqRequest":
        """Validate unknown and missing fields before constructing a request."""
        unknown = sorted(set(fields) - set(cls.FIELD_WIDTHS))
        if unknown:
            raise KeyError(f"unknown request fields: {', '.join(unknown)}")
        missing = [name for name in cls.REQUIRED_FIELDS if name not in fields]
        if missing:
            raise ValueError(f"missing required request fields: {', '.join(missing)}")
        if require_all:
            missing_all = [name for name in cls.FIELD_WIDTHS if name not in fields]
            if missing_all:
                raise ValueError(
                    f"missing request fields: {', '.join(missing_all)}"
                )
        return cls(**{name: fields[name] for name in cls.FIELD_WIDTHS if name in fields})

    def as_req_fields(self) -> dict[str, int]:
        return {
            "id": self.id,
            "bmppn": self.bmppn,
            "vpn": self.vpn,
            "level": self.level,
            "way_info": self.way_info,
            "hptw_bypassed": self.hptw_bypassed,
            "s2xlate": self.s2xlate,
            "n": self.n,
        }

    def to_mapping(self) -> dict[str, int]:
        return dict(self.as_req_fields())


@dataclass(frozen=True)
class ExpectedResponse:
    """Independent expected response at specification precision."""

    id: int
    cf: int
    cfs: int

    def __post_init__(self) -> None:
        for name, width in SPEC_RESPONSE_WIDTHS.items():
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError(f"expected response field {name} must be an int")
            if not 0 <= value < (1 << width):
                raise ValueError(
                    f"expected response field {name}={value} exceeds spec width {width}"
                )

    @classmethod
    def from_mapping(cls, fields: Mapping[str, Any]) -> "ExpectedResponse":
        unknown = sorted(set(fields) - set(SPEC_RESPONSE_WIDTHS))
        if unknown:
            raise KeyError(f"unknown expected response fields: {', '.join(unknown)}")
        missing = [name for name in SPEC_RESPONSE_WIDTHS if name not in fields]
        if missing:
            raise ValueError(
                f"missing expected response fields: {', '.join(missing)}"
            )
        return cls(**{name: fields[name] for name in SPEC_RESPONSE_WIDTHS})

    def as_fields(self) -> dict[str, int]:
        return {"id": self.id, "cf": self.cf, "cfs": self.cfs}

    def widths(self) -> dict[str, int]:
        return dict(SPEC_RESPONSE_WIDTHS)


def independent_q(request: ReqRequest) -> int:
    """Spec-level page number construction from FC-QADDR (not copied from RTL)."""
    if request.level == 0:
        if request.n:
            return (request.bmppn & ~0xF) | (request.vpn & 0xF)
        return request.bmppn & ((1 << 36) - 1)
    low = {1: 9, 2: 18, 3: 27}[request.level]
    mask = (1 << low) - 1
    return (request.bmppn & ~mask) | (request.vpn & mask)


def independent_pmp_addr(base: int, q: int) -> int:
    """Spec formula A=(B[41:0]*64 + floor(Q/64)*8) mod 2^48."""
    return (((base & ((1 << 42) - 1)) << 6) + ((q >> 6) << 3)) & ((1 << 48) - 1)


def independent_fault_response(request: ReqRequest) -> ExpectedResponse:
    """Expected result when the protection decision ld|mmio is true (FC-PMP)."""
    return ExpectedResponse(id=request.id, cf=1, cfs=0xFF)


def independent_bitmap_response(request: ReqRequest, line: int) -> ExpectedResponse:
    """Expected extraction from a 512-bit row at spec precision (FC-MEMDATA)."""
    if isinstance(line, bool) or not isinstance(line, int) or not 0 <= line < (1 << 512):
        raise ValueError("line must be a 512-bit int")
    q = independent_q(request)
    word = (line >> (64 * ((q >> 6) & 0x7))) & ((1 << 64) - 1)
    cfs = (word >> (8 * ((q >> 3) & 0x7))) & 0xFF
    cf = (word >> (q & 0x3F)) & 0x1
    return ExpectedResponse(id=request.id, cf=cf, cfs=cfs)


def minimal_legal_request(**overrides: int) -> ReqRequest:
    """Smallest legal request payload: all fields zero unless overridden."""
    defaults = {name: 0 for name in ReqRequest.FIELD_WIDTHS}
    unknown = sorted(set(overrides) - set(defaults))
    if unknown:
        raise KeyError(f"unknown request fields: {', '.join(unknown)}")
    defaults.update(overrides)
    return ReqRequest(**defaults)


@dataclass(frozen=True)
class OutputSnapshot:
    """Immutable snapshot of every Bitmap output at one observation phase."""

    req_ready: int
    pmp_addr: int
    cache_req_valid: int
    cache_req_order: int
    cache_req_tag: int
    cache_resp_ready: int
    mem_req_valid: int
    mem_req_addr: int
    mem_req_id: int
    resp_valid: int
    resp_cf: int
    resp_cfs: int
    resp_id: int
    wakeup_valid: int
    wakeup_set_index: int
    wakeup_tag: int
    wakeup_way_info: int
    wakeup_pte_index: int
    wakeup_check_success: int
    wakeup_s2xlate: int
    refill_valid: int
    refill_tag: int
    refill_data: int
    widths: tuple[tuple[str, int], ...] = ()

    def width_of(self, name: str) -> int:
        for field_name, width in self.widths:
            if field_name == name:
                return width
        raise KeyError(name)

    def width_map(self) -> dict[str, int]:
        return dict(self.widths)

    @classmethod
    def from_value(cls, value: Any) -> "OutputSnapshot":
        req = _get(value, "req")
        pmp = _get(value, "pmp")
        cache = _get(value, "cache")
        mem = _get(value, "mem")
        resp = _get(value, "resp")
        wakeup = _get(value, "wakeup")
        refill = _get(value, "refill")
        widths = tuple(
            (
                f"{channel}.{name}",
                int(_get(_get(value, channel), name).width),
            )
            for channel, fields in OUTPUT_LAYOUT.items()
            for name in fields
        )
        return cls(
            req_ready=_leaf_int(_get(req, "ready")),
            pmp_addr=_leaf_int(_get(pmp, "req_addr")),
            cache_req_valid=_leaf_int(_get(cache, "req_valid")),
            cache_req_order=_leaf_int(_get(cache, "req_order")),
            cache_req_tag=_leaf_int(_get(cache, "req_tag")),
            cache_resp_ready=_leaf_int(_get(cache, "resp_ready")),
            mem_req_valid=_leaf_int(_get(mem, "req_valid")),
            mem_req_addr=_leaf_int(_get(mem, "req_addr")),
            mem_req_id=_leaf_int(_get(mem, "req_id")),
            resp_valid=_leaf_int(_get(resp, "valid")),
            resp_cf=_leaf_int(_get(resp, "cf")),
            resp_cfs=_cfs_byte(resp),
            resp_id=_leaf_int(_get(resp, "id")),
            wakeup_valid=_leaf_int(_get(wakeup, "valid")),
            wakeup_set_index=_leaf_int(_get(wakeup, "set_index")),
            wakeup_tag=_leaf_int(_get(wakeup, "tag")),
            wakeup_way_info=_leaf_int(_get(wakeup, "way_info")),
            wakeup_pte_index=_leaf_int(_get(wakeup, "pte_index")),
            wakeup_check_success=_leaf_int(_get(wakeup, "check_success")),
            wakeup_s2xlate=_leaf_int(_get(wakeup, "s2xlate")),
            refill_valid=_leaf_int(_get(refill, "valid")),
            refill_tag=_leaf_int(_get(refill, "tag")),
            refill_data=_leaf_int(_get(refill, "data")),
            widths=widths,
        )

    def response_fields(self) -> dict[str, int]:
        return {
            "id": self.resp_id,
            "cf": self.resp_cf,
            "cfs": self.resp_cfs,
        }


@dataclass(frozen=True)
class CycleRecord:
    """One driven cycle: pre-edge combinational outputs and post-edge outputs."""

    cycle: int
    pre: OutputSnapshot
    post: OutputSnapshot
    input_state: dict[str, dict[str, int]]


@dataclass(frozen=True)
class RequestOffer:
    """A request offered on io_req; offered is distinct from accepted."""

    request: ReqRequest
    offered_cycle: int
    accepted: bool = False


@dataclass(frozen=True)
class AcceptedRequest:
    """A request accepted at an io_req handshake edge."""

    request: ReqRequest
    offered_cycle: int
    accept_cycle: int
    record: CycleRecord
    accepted: bool = True

    @property
    def pre(self) -> OutputSnapshot:
        return self.record.pre

    @property
    def post(self) -> OutputSnapshot:
        return self.record.post

    @property
    def input_state(self) -> dict[str, dict[str, int]]:
        return self.record.input_state


@dataclass(frozen=True)
class Response:
    """One completed io_resp handshake with the widths sampled in this run."""

    id: int
    cf: int
    cfs: int
    sampled_widths: tuple[tuple[str, int], ...]
    cycle: int
    snapshot: OutputSnapshot

    def as_fields(self) -> dict[str, int]:
        return {"id": self.id, "cf": self.cf, "cfs": self.cfs}

    def widths(self) -> dict[str, int]:
        return dict(self.sampled_widths)


@dataclass(frozen=True)
class FinishReport:
    """End-of-transaction conservation and idle check result."""

    accepted: int
    completed: int
    observed_cycles: int
    idle: bool


class DriverClaimError(RuntimeError):
    """Raised when two drivers try to own the same input pin."""


_CLAIMED_PINS: dict[int, str] = {}


def _iter_leaf_pins(bundle: Bundle, layout: Mapping[str, Mapping[str, tuple[str, int]]]) -> Iterable[Any]:
    for channel, fields in layout.items():
        channel_bundle = _get(bundle, channel)
        for name in fields:
            yield _get(channel_bundle, name)


class BitmapDriver:
    """Single owner of every Bitmap input pin, driving full frames per cycle."""

    def __init__(self, inputs: Bundle) -> None:
        self.inputs = inputs
        self._leaves = list(_iter_leaf_pins(inputs, INPUT_LAYOUT))
        for pin in self._leaves:
            pin.AsImmWrite()
        self.state = self._zero_state()
        self._claimed = False

    @staticmethod
    def _zero_state() -> dict[str, dict[str, int]]:
        return {
            channel: {name: 0 for name in fields}
            for channel, fields in INPUT_LAYOUT.items()
        }

    def claim(self) -> None:
        if self._claimed:
            raise DriverClaimError("BitmapDriver is already claimed")
        for pin in self._leaves:
            owner = _CLAIMED_PINS.get(id(pin))
            if owner is not None:
                raise DriverClaimError(
                    f"input pin {getattr(pin, 'mName', pin)} is already owned by {owner}"
                )
        for pin in self._leaves:
            _CLAIMED_PINS[id(pin)] = "bitmap.driver"
        self._claimed = True

    def release(self) -> None:
        if not self._claimed:
            return
        for pin in self._leaves:
            _CLAIMED_PINS.pop(id(pin), None)
        self._claimed = False

    def reset_idle(self) -> None:
        self.state = self._zero_state()

    def set_fields(self, channel: str, **fields: int) -> None:
        if channel not in INPUT_LAYOUT:
            raise KeyError(f"unknown input channel {channel!r}")
        layout = INPUT_LAYOUT[channel]
        for name, value in fields.items():
            if name not in layout:
                raise KeyError(f"unknown input field {channel}.{name}")
            if not isinstance(value, int):
                raise TypeError(f"input field {channel}.{name} must be an int")
            width = layout[name][1]
            if not 0 <= value < (1 << width):
                raise ValueError(
                    f"input field {channel}.{name}={value} exceeds width {width}"
                )
            self.state[channel][name] = int(value)

    def set_request(self, request: ReqRequest, *, valid: bool = True) -> None:
        self.set_fields("req", valid=int(bool(valid)), **request.as_req_fields())

    def clear_request(self) -> None:
        self.set_fields("req", valid=0)

    def set_pmp(self, *, ld: int = 0, mmio: int = 0) -> None:
        self.set_fields(
            "pmp",
            resp_ld=_require_flag(ld, "pmp ld"),
            resp_mmio=_require_flag(mmio, "pmp mmio"),
        )

    def set_cache_req_ready(self, ready: int) -> None:
        self.set_fields("cache", req_ready=_require_flag(ready, "cache req_ready"))

    def set_cache_resp(
        self,
        *,
        valid: bool = True,
        order: int = 0,
        hit: int = 0,
        cfs: int = 0,
    ) -> None:
        order = _require_int(order, "cache resp order", 8)
        cfs = _require_int(cfs, "cache resp cfs", 8)
        fields: dict[str, int] = {
            "resp_valid": _require_flag(valid, "cache resp valid"),
            "resp_order": order,
            "resp_hit": _require_flag(hit, "cache resp hit"),
        }
        for index in range(8):
            fields[f"resp_cfs_{index}"] = (cfs >> index) & 1
        self.set_fields("cache", **fields)

    def clear_cache_resp(self) -> None:
        self.set_fields(
            "cache",
            resp_valid=0,
            resp_order=0,
            resp_hit=0,
            **{f"resp_cfs_{index}": 0 for index in range(8)},
        )

    def set_mem_req_ready(self, ready: int) -> None:
        self.set_fields("mem", req_ready=_require_flag(ready, "mem req_ready"))

    def set_mem_resp(self, *, valid: bool = True, resp_id: int = 0, value: int = 0) -> None:
        self.set_fields(
            "mem",
            resp_valid=_require_flag(valid, "mem resp valid"),
            resp_id=_require_int(resp_id, "mem resp id", 4),
            resp_value=_require_int(value, "mem resp value", 512),
        )

    def clear_mem_resp(self) -> None:
        self.set_fields("mem", resp_valid=0, resp_id=0, resp_value=0)

    def set_mem_masks(self, mask: int) -> None:
        if not isinstance(mask, int) or not 0 <= mask <= 0xFF:
            raise ValueError(f"mask must be an 8-bit int, got {mask!r}")
        self.set_fields(
            "mem",
            **{f"req_mask_{index}": (mask >> index) & 1 for index in range(8)},
        )

    def set_resp_ready(self, ready: int) -> None:
        self.set_fields("resp", ready=_require_flag(ready, "resp ready"))

    def set_wakeup_ready(self, ready: int) -> None:
        self.set_fields("wakeup", ready=_require_flag(ready, "wakeup ready"))

    def set_base(self, base: int) -> None:
        self.set_fields("sys", mbmc_bma=_require_int(base, "base", 58))

    def set_refresh(
        self,
        *,
        sfence: int = 0,
        satp: int = 0,
        vsatp: int = 0,
        hgatp: int = 0,
        priv_virt: int = 0,
    ) -> None:
        self.set_fields(
            "sys",
            sfence_valid=_require_flag(sfence, "sfence"),
            csr_satp_changed=_require_flag(satp, "satp"),
            csr_vsatp_changed=_require_flag(vsatp, "vsatp"),
            csr_hgatp_changed=_require_flag(hgatp, "hgatp"),
            csr_priv_virt_changed=_require_flag(priv_virt, "priv_virt"),
        )

    def drive_current(self) -> None:
        self.inputs.drive(self.state)


class BitmapMonitor:
    """Capture one immutable output snapshot at every rising clock edge."""

    def __init__(self, clock: Any, outputs: Bundle) -> None:
        self.clock = clock
        self.outputs = outputs
        self._monitor = SamplingMonitor(
            RisingEdge(clock),
            capture=self._capture,
            delivery="lossless",
            capacity=4096,
        )

    def _capture(self, _event: Any) -> OutputSnapshot:
        return OutputSnapshot.from_value(self.outputs.sample())

    def start(self, execution: Execution) -> Any:
        return self._monitor.start(execution)

    async def recv(self) -> Any:
        return await self._monitor.recv()


class BitmapChecker:
    """Compare independent expected values against observed DUT snapshots."""

    def __init__(self, ut_check: Any | None = None) -> None:
        self._ut_check = ut_check
        self._scoreboard = Scoreboard("bitmap")

    def compare(self, expected: Any, actual: Any) -> None:
        self._scoreboard.check(expected=expected, actual=actual)

    def check(self, matrix_id: str, *, expected: Any, actual: Any) -> None:
        if self._ut_check is not None:
            self._ut_check(matrix_id, expected=expected, actual=actual)
            return
        Scoreboard(matrix_id).check(expected=expected, actual=actual)

    def check_response(self, matrix_id: str, expected: Mapping[str, int], snapshot: OutputSnapshot) -> None:
        self.check(matrix_id, expected=dict(expected), actual=snapshot.response_fields())


class BitmapEnv:
    """Public Bitmap environment: reset, cycle stepping and channel helpers."""

    FLUSH_SOURCE_FIELDS = (
        ("sfence", "sfence_valid"),
        ("satp", "csr_satp_changed"),
        ("vsatp", "csr_vsatp_changed"),
        ("hgatp", "csr_hgatp_changed"),
        ("priv_virt", "csr_priv_virt_changed"),
    )

    def __init__(
        self,
        dut: Any,
        *,
        ut_check: Any | None = None,
        instance_prefix: str = "bitmap",
        functional_coverage: bool = True,
    ) -> None:
        self.dut = dut
        self.inputs = bind_inputs(dut)
        self.outputs = bind_outputs(dut)
        self.driver = BitmapDriver(self.inputs)
        self.monitor = BitmapMonitor(dut.clock, self.outputs)
        self.checker = BitmapChecker(ut_check)
        self.coverage = BitmapCoverageCollector(instance_prefix)
        self._ref_model = BitmapRefModel(self.coverage, enabled=functional_coverage)
        self.cycle = 0
        self.trace: deque[CycleRecord] = deque(maxlen=4096)
        self._backend: XCommClockBackend | None = None
        self._execution: Execution | None = None
        self._in_reset = False
        self._pending_offer: RequestOffer | None = None
        self._accepted_count = 0
        self._completed_count = 0
        self._cancelled_count = 0

    def _reset_transaction_state(self) -> None:
        self._pending_offer = None
        self._accepted_count = 0
        self._completed_count = 0
        self._cancelled_count = 0

    @asynccontextmanager
    async def session(self):
        """Own Backend, Execution, monitor and input claims for one test."""
        if hasattr(self.dut, "InitClock"):
            self.dut.InitClock("clock")
        backend = XCommClockBackend(self.dut)
        try:
            async with Execution(backend) as execution:
                self._backend = backend
                self._execution = execution
                async with self.monitor.start(execution):
                    self.driver.claim()
                    try:
                        yield self
                    finally:
                        self.driver.release()
        finally:
            self._execution = None
            self._backend = None
            backend.close()

    def reset_idle(self) -> None:
        self.driver.reset_idle()

    def set_reset(self, value: int) -> None:
        """Drive the high-active asynchronous reset input directly."""
        self.driver.set_fields("sys", reset=_require_flag(value, "reset"))

    def set_request(self, request: ReqRequest, *, valid: bool = True) -> None:
        self.driver.set_request(request, valid=valid)

    def clear_request(self) -> None:
        self.driver.clear_request()

    def set_pmp(self, *, ld: int = 0, mmio: int = 0) -> None:
        self.driver.set_pmp(ld=ld, mmio=mmio)

    def set_cache_req_ready(self, ready: int) -> None:
        self.driver.set_cache_req_ready(ready)

    def set_cache_resp(self, *, valid: bool = True, order: int = 0, hit: int = 0, cfs: int = 0) -> None:
        self.driver.set_cache_resp(valid=valid, order=order, hit=hit, cfs=cfs)

    def clear_cache_resp(self) -> None:
        self.driver.clear_cache_resp()

    def set_mem_req_ready(self, ready: int) -> None:
        self.driver.set_mem_req_ready(ready)

    def set_mem_resp(self, *, valid: bool = True, resp_id: int = 0, value: int = 0) -> None:
        self.driver.set_mem_resp(valid=valid, resp_id=resp_id, value=value)

    def clear_mem_resp(self) -> None:
        self.driver.clear_mem_resp()

    def set_mem_masks(self, mask: int) -> None:
        self.driver.set_mem_masks(mask)

    def set_resp_ready(self, ready: int) -> None:
        self.driver.set_resp_ready(ready)

    def set_wakeup_ready(self, ready: int) -> None:
        self.driver.set_wakeup_ready(ready)

    def set_base(self, base: int) -> None:
        self.driver.set_base(base)

    def set_refresh(
        self,
        *,
        sfence: int = 0,
        satp: int = 0,
        vsatp: int = 0,
        hgatp: int = 0,
        priv_virt: int = 0,
    ) -> None:
        self.driver.set_refresh(
            sfence=sfence, satp=satp, vsatp=vsatp, hgatp=hgatp, priv_virt=priv_virt
        )

    async def step(self, cycles: int = 1) -> CycleRecord | list[CycleRecord]:
        """Advance the DUT by ``cycles`` rising edges, returning cycle records."""
        records: list[CycleRecord] = []
        for _ in range(cycles):
            self.driver.drive_current()
            await FallingEdge(self.dut.clock)
            pre = OutputSnapshot.from_value(self.outputs.sample())
            await RisingEdge(self.dut.clock)
            transfer = await self.monitor.recv()
            post = transfer.value
            record = CycleRecord(
                cycle=self.cycle,
                pre=pre,
                post=post,
                input_state=copy.deepcopy(self.driver.state),
            )
            self.cycle += 1
            self.trace.append(record)
            self._sample_coverage(record)
            records.append(record)
        return records[0] if cycles == 1 else records

    async def reset(self, *, hold_cycles: int = 2, release_cycles: int = 1) -> CycleRecord:
        """Apply the high-active asynchronous reset and release it cleanly."""
        self._reset_transaction_state()
        self.driver.reset_idle()
        self.driver.set_fields("sys", reset=1)
        await self.step(hold_cycles)
        self.driver.set_fields("sys", reset=0)
        result = await self.step(release_cycles)
        if isinstance(result, list):
            return result[-1]
        return result

    def send_request(self, request: ReqRequest) -> RequestOffer:
        """Offer a request on io_req without yet claiming it was accepted."""
        if not isinstance(request, ReqRequest):
            raise TypeError("request must be a ReqRequest")
        if self._pending_offer is not None:
            raise RuntimeError(
                f"request id={self._pending_offer.request.id} is still pending acceptance"
            )
        self.driver.set_request(request, valid=True)
        offer = RequestOffer(request=request, offered_cycle=self.cycle)
        self._pending_offer = offer
        return offer

    async def wait_accepted(
        self, offer: RequestOffer | None = None, *, max_cycles: int = 32
    ) -> AcceptedRequest:
        """Wait for the io_req handshake and return the accepted transaction."""
        if offer is None:
            offer = self._pending_offer
        if offer is None:
            raise RuntimeError("no offered request is pending acceptance")
        if offer is not self._pending_offer:
            raise RuntimeError("offer does not match the pending request offer")
        if offer.accepted:
            raise RuntimeError("request offer was already accepted")
        for _ in range(max_cycles):
            record = await self.step()
            if record.pre.req_ready and record.input_state["req"]["valid"]:
                self.driver.clear_request()
                self._pending_offer = None
                self._accepted_count += 1
                return AcceptedRequest(
                    request=offer.request,
                    offered_cycle=offer.offered_cycle,
                    accept_cycle=record.cycle,
                    record=record,
                )
        self.driver.clear_request()
        self._pending_offer = None
        raise TimeoutError(
            f"io_req was not accepted within {max_cycles} cycles for id={offer.request.id}"
        )

    async def offer_request(
        self, request: ReqRequest, *, max_cycles: int = 32
    ) -> AcceptedRequest:
        """Offer a request and wait for its io_req handshake."""
        offer = self.send_request(request)
        return await self.wait_accepted(offer, max_cycles=max_cycles)

    async def receive_response(self, *, timeout_cycles: int = 32) -> Response:
        """Consume the next io_resp handshake and return its sampled snapshot."""
        self.driver.set_resp_ready(1)
        try:
            for _ in range(timeout_cycles):
                record = await self.step()
                if record.pre.resp_valid and record.input_state["resp"]["ready"]:
                    snapshot = record.pre
                    widths = (
                        ("id", snapshot.width_of("resp.id")),
                        ("cf", snapshot.width_of("resp.cf")),
                        (
                            "cfs",
                            sum(
                                snapshot.width_of(f"resp.cfs_{index}")
                                for index in range(8)
                            ),
                        ),
                    )
                    self._completed_count += 1
                    return Response(
                        id=snapshot.resp_id,
                        cf=snapshot.resp_cf,
                        cfs=snapshot.resp_cfs,
                        sampled_widths=widths,
                        cycle=record.cycle,
                        snapshot=snapshot,
                    )
            raise TimeoutError(
                f"io_resp handshake did not occur within {timeout_cycles} cycles"
            )
        finally:
            self.driver.set_resp_ready(0)

    async def step_events(
        self,
        *,
        accept_request: bool = False,
        consume_response: bool = False,
        cancelled_accept: bool = False,
    ) -> CycleRecord:
        """Advance one edge and account for exact handshakes observed on that edge."""
        record = await self.step()
        if accept_request or cancelled_accept:
            if not (record.pre.req_ready and record.input_state["req"]["valid"]):
                raise RuntimeError("io_req handshake did not occur on this edge")
            if self._pending_offer is not None:
                self._pending_offer = None
            self.driver.clear_request()
            self._accepted_count += 1
            if cancelled_accept:
                self._cancelled_count += 1
        if consume_response:
            if not (record.pre.resp_valid and record.input_state["resp"]["ready"]):
                raise RuntimeError("io_resp handshake did not occur on this edge")
            self._completed_count += 1
        return record

    def cancel_outstanding(self) -> int:
        """Mark all accepted-but-uncompleted obligations as cancelled by flush/reset."""
        outstanding = (
            self._accepted_count - self._completed_count - self._cancelled_count
        )
        if outstanding < 0:
            raise RuntimeError("cancelled count exceeds accepted obligations")
        self._cancelled_count += outstanding
        return outstanding

    def check_response(
        self, matrix_id: str, expected: ExpectedResponse, response: Response
    ) -> None:
        """Check an independent spec-precision expectation against a response."""
        if not isinstance(expected, ExpectedResponse):
            raise TypeError("expected must be an ExpectedResponse at spec precision")
        if not isinstance(response, Response):
            raise TypeError("response must be a Response from receive_response")
        expected_widths = {
            name: expected.widths()[name] for name in SPEC_RESPONSE_WIDTHS
        }
        actual_widths = {
            name: response.widths().get(name) for name in SPEC_RESPONSE_WIDTHS
        }
        self.checker.compare(expected_widths, actual_widths)
        self.checker.check(
            matrix_id,
            expected=expected.as_fields(),
            actual=response.as_fields(),
        )

    async def finish(
        self,
        *,
        timeout_cycles: int = 32,
        observe_cycles: int = 1,
        expect_idle: bool = True,
    ) -> FinishReport:
        """Check that all accepted requests completed and the DUT drained idle."""
        if self._pending_offer is not None:
            raise RuntimeError(
                f"request id={self._pending_offer.request.id} was offered but not accepted"
            )
        outstanding = (
            self._accepted_count - self._completed_count - self._cancelled_count
        )
        if outstanding != 0:
            raise RuntimeError(
                f"unsettled responses: accepted={self._accepted_count} "
                f"completed={self._completed_count} outstanding={outstanding}"
            )
        if observe_cycles > timeout_cycles:
            raise ValueError("observe_cycles must not exceed timeout_cycles")
        observed = 0
        last_record: CycleRecord | None = None
        for _ in range(observe_cycles):
            record = await self.step()
            observed += 1
            last_record = record
            if record.pre.resp_valid and record.input_state["resp"]["ready"]:
                raise RuntimeError(
                    f"unexpected response handshake at cycle {record.cycle} "
                    "after all obligations settled"
                )
        idle = True
        if expect_idle and last_record is not None:
            post = last_record.post
            idle = (
                post.req_ready == 1
                and post.cache_req_valid == 0
                and post.mem_req_valid == 0
                and post.resp_valid == 0
                and post.wakeup_valid == 0
                and post.refill_valid == 0
                and post.cache_resp_ready == 0
            )
            if not idle:
                raise RuntimeError(
                    f"DUT is not idle after finish at cycle {last_record.cycle}: "
                    f"req_ready={post.req_ready}, "
                    f"cache_req_valid={post.cache_req_valid}, "
                    f"mem_req_valid={post.mem_req_valid}, "
                    f"resp_valid={post.resp_valid}, "
                    f"wakeup_valid={post.wakeup_valid}, "
                    f"refill_valid={post.refill_valid}, "
                    f"cache_resp_ready={post.cache_resp_ready}"
                )
        return FinishReport(
            accepted=self._accepted_count,
            completed=self._completed_count,
            observed_cycles=observed,
            idle=idle,
        )

    def check(self, matrix_id: str, *, expected: Any, actual: Any) -> None:
        self.checker.check(matrix_id, expected=expected, actual=actual)

    def compare(self, expected: Any, actual: Any) -> None:
        self.checker.compare(expected, actual)

    def output_widths(self) -> dict[str, int]:
        snapshot = self.outputs.sample()
        widths: dict[str, int] = {}
        for channel, fields in OUTPUT_LAYOUT.items():
            channel_value = _get(snapshot, channel)
            for name in fields:
                widths[f"{channel}.{name}"] = int(_get(channel_value, name).width)
        return widths

    def input_widths(self) -> dict[str, int]:
        snapshot = self.inputs.sample()
        widths: dict[str, int] = {}
        for channel, fields in INPUT_LAYOUT.items():
            channel_value = _get(snapshot, channel)
            for name in fields:
                widths[f"{channel}.{name}"] = int(_get(channel_value, name).width)
        return widths

    def check_port_widths(self) -> None:
        expected = {
            f"{channel}.{name}": width
            for channel, fields in OUTPUT_LAYOUT.items()
            for name, (_source, width) in fields.items()
        }
        self.compare(expected, self.output_widths())
        expected_inputs = {
            f"{channel}.{name}": width
            for channel, fields in INPUT_LAYOUT.items()
            for name, (_source, width) in fields.items()
        }
        self.compare(expected_inputs, self.input_widths())

    def _sample_coverage(self, record: CycleRecord) -> None:
        self._ref_model.on_edge(record.pre, record.post, record.input_state)


__all__ = [
    "AcceptedRequest",
    "BitmapChecker",
    "BitmapDriver",
    "BitmapEnv",
    "BitmapMonitor",
    "CycleRecord",
    "DriverClaimError",
    "ExpectedResponse",
    "FinishReport",
    "INPUT_LAYOUT",
    "OUTPUT_LAYOUT",
    "OutputSnapshot",
    "ReqRequest",
    "RequestOffer",
    "Response",
    "SPEC_RESPONSE_WIDTHS",
    "bind_inputs",
    "bind_outputs",
    "independent_bitmap_response",
    "independent_fault_response",
    "independent_pmp_addr",
    "independent_q",
    "minimal_legal_request",
]
