"""Transaction types, legal-domain validation and cycle snapshots for Uncache.

The types in this module describe protocol-level transactions only.  They do
not access DUT pins or internal state.  CycleSnapshot is the immutable
same-edge observation shared by the independent model, checker and coverage
sampler.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

XRD = 0
XWR = 1

# Candidate legal mask set from the design specification (Q-REQ-MERGE / Q-LEGAL).
# The producer contract is still open (Q-LEGAL), so this is the candidate
# domain enforced at the transaction API boundary and used by tests.
LEGAL_MASKS = frozenset(
    (
        0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80,
        0x03, 0x0C, 0x30, 0xC0,
        0x0F, 0xF0,
        0xFF,
    )
)


class TransactionFieldError(ValueError):
    """Raised when a transaction mapping has unknown or missing fields."""


def _check_mapping_fields(
    name: str,
    values: Any,
    *,
    required: frozenset[str],
    optional: frozenset[str] = frozenset(),
) -> Mapping[str, Any]:
    """Validate an exact field set without filling missing fields with zero."""

    if not isinstance(values, Mapping):
        raise TypeError(
            f"{name} fields must be a mapping, got {type(values).__name__}"
        )
    keys = set(values)
    unknown = sorted(keys - (required | optional))
    if unknown:
        raise TransactionFieldError(
            f"{name} has unknown field(s): {', '.join(unknown)}"
        )
    missing = sorted(required - keys)
    if missing:
        raise TransactionFieldError(
            f"{name} is missing required field(s): {', '.join(missing)}"
        )
    return values


def _require_int(name: str, value: Any, width: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if value < 0 or value >= (1 << width):
        raise ValueError(f"{name}={value} does not fit in {width} bits")
    return value


def _require_bit(name: str, value: Any) -> int:
    return _require_int(name, value, 1)


def is_legal_cmd(cmd: int) -> bool:
    """Return whether cmd is in the candidate XRD/XWR domain."""

    return cmd in (XRD, XWR)


def is_legal_mask(mask: int) -> bool:
    """Return whether mask is in the candidate contiguous aligned domain."""

    return (mask & 0xFF) in LEGAL_MASKS


def mask_lowest_bit(mask: int) -> int:
    value = mask & 0xFF
    if value == 0:
        return 0
    return value & -value


def mask_size_code(mask: int) -> int:
    """Return the TL size code log2(bytes) for a contiguous legal mask."""

    count = (mask & 0xFF).bit_count()
    if count <= 1:
        return 0
    return (count - 1).bit_length()


def merge_data(old_data: int, old_mask: int, new_data: int, new_mask: int) -> int:
    """Merge two 8-byte data words byte-wise according to their masks."""

    # New-mask bytes override old data; other bytes retain the old entry
    # value (unmasked bytes are don't-care for protocol semantics).
    result = old_data
    for byte in range(8):
        bit = 1 << byte
        if new_mask & bit:
            result &= ~(0xFF << (byte * 8))
            result |= ((new_data >> (byte * 8)) & 0xFF) << (byte * 8)
    return result & ((1 << 64) - 1)


def same_block(a: int, b: int) -> bool:
    """Compare 8-byte address blocks."""

    return (a >> 3) == (b >> 3)


LSQ_REQ_FIELDS = frozenset(
    ("cmd", "addr", "vaddr", "data", "mask", "id", "nc", "memBackTypeMM")
)


@dataclass(frozen=True)
class LsqReq:
    """One LSQ uncache request accepted (or offered) at io_lsq_req."""

    cmd: int
    addr: int
    vaddr: int
    data: int
    mask: int
    id: int
    nc: int
    memBackTypeMM: int

    def __post_init__(self) -> None:
        _require_int("cmd", self.cmd, 5)
        _require_int("addr", self.addr, 48)
        _require_int("vaddr", self.vaddr, 50)
        _require_int("data", self.data, 64)
        _require_int("mask", self.mask, 8)
        _require_int("id", self.id, 7)
        _require_bit("nc", self.nc)
        _require_bit("memBackTypeMM", self.memBackTypeMM)
        if not is_legal_cmd(self.cmd):
            raise ValueError(f"cmd={self.cmd} is outside the candidate legal domain")
        if not is_legal_mask(self.mask):
            raise ValueError(
                f"mask=0x{self.mask:02x} is outside the candidate contiguous aligned domain"
            )

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "LsqReq":
        """Build a request from an exact mapping; unknown/missing fields fail."""

        checked = _check_mapping_fields(
            "LsqReq", values, required=LSQ_REQ_FIELDS
        )
        return cls(
            cmd=checked["cmd"],
            addr=checked["addr"],
            vaddr=checked["vaddr"],
            data=checked["data"],
            mask=checked["mask"],
            id=checked["id"],
            nc=checked["nc"],
            memBackTypeMM=checked["memBackTypeMM"],
        )

    def to_mapping(self) -> dict[str, int]:
        """Return the exact request fields for identity/evidence comparisons."""

        return {
            "cmd": self.cmd,
            "addr": self.addr,
            "vaddr": self.vaddr,
            "data": self.data,
            "mask": self.mask,
            "id": self.id,
            "nc": self.nc,
            "memBackTypeMM": self.memBackTypeMM,
        }


@dataclass(frozen=True)
class LsqIdResp:
    valid: int
    mid: int
    sid: int
    is2lq: int

    def __post_init__(self) -> None:
        _require_bit("valid", self.valid)
        _require_int("mid", self.mid, 7)
        _require_int("sid", self.sid, 4)
        _require_bit("is2lq", self.is2lq)


@dataclass(frozen=True)
class LsqResp:
    data: int
    id: int
    is2lq: int
    error: int
    nderr: int

    def __post_init__(self) -> None:
        _require_int("data", self.data, 64)
        _require_int("id", self.id, 4)
        _require_bit("is2lq", self.is2lq)
        _require_bit("error", self.error)
        _require_bit("nderr", self.nderr)


@dataclass(frozen=True)
class TlAReq:
    opcode: int
    size: int
    source: int
    address: int
    nc: int
    mm: int
    mask: int
    data: int

    def __post_init__(self) -> None:
        _require_int("opcode", self.opcode, 4)
        _require_int("size", self.size, 2)
        _require_int("source", self.source, 4)
        _require_int("address", self.address, 48)
        _require_bit("nc", self.nc)
        _require_bit("mm", self.mm)
        _require_int("mask", self.mask, 8)
        _require_int("data", self.data, 64)


TL_D_RESP_FIELDS = frozenset(("source", "denied", "data", "corrupt"))


@dataclass(frozen=True)
class TlDResp:
    source: int
    denied: int
    data: int
    corrupt: int

    def __post_init__(self) -> None:
        _require_int("source", self.source, 4)
        _require_bit("denied", self.denied)
        _require_int("data", self.data, 64)
        _require_bit("corrupt", self.corrupt)

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "TlDResp":
        """Build a TL D response from an exact mapping."""

        checked = _check_mapping_fields(
            "TlDResp", values, required=TL_D_RESP_FIELDS
        )
        return cls(
            source=checked["source"],
            denied=checked["denied"],
            data=checked["data"],
            corrupt=checked["corrupt"],
        )


FORWARD_REQ_REQUIRED = frozenset(("port", "vaddr", "paddr"))
FORWARD_REQ_OPTIONAL = frozenset(("kill",))


@dataclass(frozen=True)
class ForwardReq:
    port: int
    vaddr: int
    paddr: int
    kill: int = 0

    def __post_init__(self) -> None:
        _require_int("port", self.port, 2)
        if self.port > 2:
            raise ValueError(f"forward port must be 0..2, got {self.port}")
        _require_int("vaddr", self.vaddr, 50)
        _require_int("paddr", self.paddr, 48)
        _require_bit("kill", self.kill)

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "ForwardReq":
        """Build a forward request from an exact mapping."""

        checked = _check_mapping_fields(
            "ForwardReq",
            values,
            required=FORWARD_REQ_REQUIRED,
            optional=FORWARD_REQ_OPTIONAL,
        )
        return cls(
            port=checked["port"],
            vaddr=checked["vaddr"],
            paddr=checked["paddr"],
            kill=checked.get("kill", 0),
        )


def _require_forward_data(values: tuple[int, ...]) -> None:
    if not isinstance(values, tuple) or len(values) != 16:
        raise ValueError(
            f"forward_data must be a 16-byte tuple, got {type(values).__name__}"
            f" with length {len(values) if hasattr(values, '__len__') else 'n/a'}"
        )
    for index, byte in enumerate(values):
        _require_int(f"forward_data[{index}]", byte, 8)


@dataclass(frozen=True)
class ForwardResp:
    port: int
    forward_mask: int
    forward_data: tuple[int, ...]
    match_invalid: int

    def __post_init__(self) -> None:
        _require_int("port", self.port, 2)
        if self.port > 2:
            raise ValueError(f"forward port must be 0..2, got {self.port}")
        _require_int("forward_mask", self.forward_mask, 16)
        _require_forward_data(self.forward_data)
        _require_bit("match_invalid", self.match_invalid)


@dataclass(frozen=True)
class ReriError:
    valid: int
    error_paddr: int
    severity: int
    error_source: int

    def __post_init__(self) -> None:
        _require_bit("valid", self.valid)
        _require_int("error_paddr", self.error_paddr, 48)
        _require_int("severity", self.severity, 2)
        _require_bit("error_source", self.error_source)


@dataclass(frozen=True)
class ForwardSample:
    s0_valid: int
    s0_vaddr: int
    s1_paddr: int
    s1_kill: int
    s2_valid: int
    forward_mask: int
    forward_data: tuple[int, ...]
    match_invalid: int

    def __post_init__(self) -> None:
        _require_bit("s0_valid", self.s0_valid)
        _require_int("s0_vaddr", self.s0_vaddr, 50)
        _require_int("s1_paddr", self.s1_paddr, 48)
        _require_bit("s1_kill", self.s1_kill)
        _require_bit("s2_valid", self.s2_valid)
        _require_int("forward_mask", self.forward_mask, 16)
        _require_forward_data(self.forward_data)
        _require_bit("match_invalid", self.match_invalid)


def _int(value: Any) -> int:
    if hasattr(value, "as_int"):
        return int(value.as_int())
    return int(value)


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable pre-edge snapshot of all relevant Uncache ports."""

    tick: int
    reset: int
    enable_outstanding: int
    flush_valid: int
    flush_empty: int
    lsq_req_valid: int
    lsq_req_ready: int
    lsq_req_cmd: int
    lsq_req_addr: int
    lsq_req_vaddr: int
    lsq_req_data: int
    lsq_req_mask: int
    lsq_req_id: int
    lsq_req_nc: int
    lsq_req_mm: int
    idresp_valid: int
    idresp_mid: int
    idresp_sid: int
    idresp_is2lq: int
    resp_valid: int
    resp_ready: int
    resp_data: int
    resp_id: int
    resp_is2lq: int
    resp_error: int
    resp_nderr: int
    tl_a_ready: int
    tl_a_valid: int
    tl_a_opcode: int
    tl_a_size: int
    tl_a_source: int
    tl_a_address: int
    tl_a_nc: int
    tl_a_mm: int
    tl_a_mask: int
    tl_a_data: int
    tl_d_valid: int
    tl_d_source: int
    tl_d_denied: int
    tl_d_data: int
    tl_d_corrupt: int
    forward: tuple[ForwardSample, ...]
    wfi_req: int
    wfi_safe: int
    reri_valid: int
    reri_error_paddr: int
    reri_severity: int
    reri_error_source: int

    @property
    def lsq_req_fire(self) -> bool:
        return bool(self.lsq_req_valid and self.lsq_req_ready)

    @property
    def tl_a_fire(self) -> bool:
        return bool(self.tl_a_valid and self.tl_a_ready)

    @property
    def tl_d_fire(self) -> bool:
        return bool(self.tl_d_valid)

    @property
    def lsq_resp_fire(self) -> bool:
        return bool(self.resp_valid and self.resp_ready)

    def lsq_req_transaction(self) -> LsqReq:
        return LsqReq(
            cmd=self.lsq_req_cmd,
            addr=self.lsq_req_addr,
            vaddr=self.lsq_req_vaddr,
            data=self.lsq_req_data,
            mask=self.lsq_req_mask,
            id=self.lsq_req_id,
            nc=self.lsq_req_nc,
            memBackTypeMM=self.lsq_req_mm,
        )

    def idresp_transaction(self) -> LsqIdResp:
        return LsqIdResp(
            valid=self.idresp_valid,
            mid=self.idresp_mid,
            sid=self.idresp_sid,
            is2lq=self.idresp_is2lq,
        )

    def resp_transaction(self) -> LsqResp:
        return LsqResp(
            data=self.resp_data,
            id=self.resp_id,
            is2lq=self.resp_is2lq,
            error=self.resp_error,
            nderr=self.resp_nderr,
        )

    def tl_a_transaction(self) -> TlAReq:
        return TlAReq(
            opcode=self.tl_a_opcode,
            size=self.tl_a_size,
            source=self.tl_a_source,
            address=self.tl_a_address,
            nc=self.tl_a_nc,
            mm=self.tl_a_mm,
            mask=self.tl_a_mask,
            data=self.tl_a_data,
        )

    def tl_d_transaction(self) -> TlDResp:
        return TlDResp(
            source=self.tl_d_source,
            denied=self.tl_d_denied,
            data=self.tl_d_data,
            corrupt=self.tl_d_corrupt,
        )

    def reri_transaction(self) -> ReriError:
        return ReriError(
            valid=self.reri_valid,
            error_paddr=self.reri_error_paddr,
            severity=self.reri_severity,
            error_source=self.reri_error_source,
        )

    def forward_resp(self, port: int) -> ForwardResp:
        sample = self.forward[port]
        return ForwardResp(
            port=port,
            forward_mask=sample.forward_mask,
            forward_data=sample.forward_data,
            match_invalid=sample.match_invalid,
        )

    @classmethod
    def from_sample(cls, tick: int, data: Mapping[str, Any]) -> "CycleSnapshot":
        control = data["control"]
        req = data["lsq_req"]
        req_bits = req["bits"]
        idresp = data["lsq_idresp"]
        idresp_bits = idresp["bits"]
        resp = data["lsq_resp"]
        resp_bits = resp["bits"]
        tl_a = data["tl_a"]
        tl_a_bits = tl_a["bits"]
        tl_d = data["tl_d"]
        tl_d_bits = tl_d["bits"]
        wfi = data["wfi"]
        reri = data["reri"]
        reri_bits = reri["bits"]
        forward: list[ForwardSample] = []
        for port_data in data["forward"]:
            s2 = port_data["s2_resp"]
            masks = tuple(_int(bit) for bit in s2["forward_mask"])
            forward_mask = 0
            for index, bit in enumerate(masks):
                forward_mask |= (bit & 1) << index
            forward_data = tuple(_int(byte) for byte in s2["forward_data"])
            forward.append(
                ForwardSample(
                    s0_valid=_int(port_data["s0_req"]["valid"]),
                    s0_vaddr=_int(port_data["s0_req"]["vaddr"]),
                    s1_paddr=_int(port_data["s1_req"]["paddr"]),
                    s1_kill=_int(port_data["s1_req"]["kill"]),
                    s2_valid=_int(s2["valid"]),
                    forward_mask=forward_mask,
                    forward_data=forward_data,
                    match_invalid=_int(s2["match_invalid"]),
                )
            )
        return cls(
            tick=int(tick),
            reset=_int(data["reset"]),
            enable_outstanding=_int(control["enable_outstanding"]),
            flush_valid=_int(control["flush_valid"]),
            flush_empty=_int(control["flush_empty"]),
            lsq_req_valid=_int(req["valid"]),
            lsq_req_ready=_int(req["ready"]),
            lsq_req_cmd=_int(req_bits["cmd"]),
            lsq_req_addr=_int(req_bits["addr"]),
            lsq_req_vaddr=_int(req_bits["vaddr"]),
            lsq_req_data=_int(req_bits["data"]),
            lsq_req_mask=_int(req_bits["mask"]),
            lsq_req_id=_int(req_bits["id"]),
            lsq_req_nc=_int(req_bits["nc"]),
            lsq_req_mm=_int(req_bits["memBackTypeMM"]),
            idresp_valid=_int(idresp["valid"]),
            idresp_mid=_int(idresp_bits["mid"]),
            idresp_sid=_int(idresp_bits["sid"]),
            idresp_is2lq=_int(idresp_bits["is2lq"]),
            resp_valid=_int(resp["valid"]),
            resp_ready=_int(resp["ready"]),
            resp_data=_int(resp_bits["data"]),
            resp_id=_int(resp_bits["id"]),
            resp_is2lq=_int(resp_bits["is2lq"]),
            resp_error=_int(resp_bits["error"]),
            resp_nderr=_int(resp_bits["nderr"]),
            tl_a_ready=_int(tl_a["ready"]),
            tl_a_valid=_int(tl_a["valid"]),
            tl_a_opcode=_int(tl_a_bits["opcode"]),
            tl_a_size=_int(tl_a_bits["size"]),
            tl_a_source=_int(tl_a_bits["source"]),
            tl_a_address=_int(tl_a_bits["address"]),
            tl_a_nc=_int(tl_a_bits["nc"]),
            tl_a_mm=_int(tl_a_bits["mm"]),
            tl_a_mask=_int(tl_a_bits["mask"]),
            tl_a_data=_int(tl_a_bits["data"]),
            tl_d_valid=_int(tl_d["valid"]),
            tl_d_source=_int(tl_d_bits["source"]),
            tl_d_denied=_int(tl_d_bits["denied"]),
            tl_d_data=_int(tl_d_bits["data"]),
            tl_d_corrupt=_int(tl_d_bits["corrupt"]),
            forward=tuple(forward),
            wfi_req=_int(wfi["req"]),
            wfi_safe=_int(wfi["safe"]),
            reri_valid=_int(reri["valid"]),
            reri_error_paddr=_int(reri_bits["error_paddr"]),
            reri_severity=_int(reri_bits["severity"]),
            reri_error_source=_int(reri_bits["error_source"]),
        )
