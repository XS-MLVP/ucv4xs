"""Transaction records for DCacheWrapper channel interfaces.

Each request/response record validates its own field widths and exposes the
nested payload shape used by the bound Toffee Bundle.  No missing field is
silently filled with zero: callers must supply every active field.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


class MissingFieldError(ValueError):
    """A required transaction or payload field is absent."""


class UnknownFieldError(ValueError):
    """A transaction or payload mapping contains an unknown field."""


def _require_int(name: str, value: Any, width: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if value < 0 or value >= (1 << width):
        raise ValueError(f"{name}={value} is outside the {width}-bit range")
    return value


def _require_nonzero_mask(name: str, value: int) -> int:
    if value == 0:
        raise ValueError(
            f"{name}=0 is outside the legal domain: all-zero byte mask is not a legal transaction"
        )
    return value


def validate_payload_mapping(payload: Any, shape: Any, name: str) -> None:
    """Reject missing/unknown keys and non-int leaves before any pin write.

    The shape is the nested mapping produced from the bound Bundle node: a
    mapping for intermediate nodes and 0 for leaves.  Missing fields are never
    filled with zero and unknown fields are never silently ignored.
    """
    if isinstance(shape, Mapping):
        if not isinstance(payload, Mapping):
            raise TypeError(
                f"{name}: expected mapping with keys {sorted(shape)}, "
                f"got {type(payload).__name__}"
            )
        missing = sorted(set(shape) - set(payload))
        if missing:
            raise MissingFieldError(f"{name}: missing fields {missing}")
        unknown = sorted(set(payload) - set(shape))
        if unknown:
            raise UnknownFieldError(f"{name}: unknown fields {unknown}")
        for key, child_shape in shape.items():
            validate_payload_mapping(payload[key], child_shape, f"{name}.{key}")
        return
    if isinstance(payload, bool) or not isinstance(payload, int):
        raise TypeError(f"{name}: expected int, got {type(payload).__name__}")
    if payload < 0:
        raise ValueError(f"{name}={payload} must be non-negative")


@dataclass(frozen=True)
class LoadRequest:
    lane: int
    cmd: int
    vaddr: int
    vaddr_dup: int
    mask: int
    instrtype: int
    lqIdx_flag: int
    lqIdx_value: int
    is128Req: int
    s1_kill: int
    s2_kill: int
    s1_paddr_dup_lsu: int
    s1_paddr_dup_dcache: int

    def __post_init__(self) -> None:
        if self.lane not in (0, 1, 2):
            raise ValueError(f"lane must be 0, 1 or 2, got {self.lane}")
        _require_int("cmd", self.cmd, 5)
        _require_int("vaddr", self.vaddr, 50)
        _require_int("vaddr_dup", self.vaddr_dup, 50)
        _require_int("mask", self.mask, 16)
        _require_nonzero_mask("mask", self.mask)
        _require_int("instrtype", self.instrtype, 4)
        _require_int("lqIdx_flag", self.lqIdx_flag, 1)
        _require_int("lqIdx_value", self.lqIdx_value, 7)
        _require_int("is128Req", self.is128Req, 1)
        _require_int("s1_kill", self.s1_kill, 1)
        _require_int("s2_kill", self.s2_kill, 1)
        _require_int("s1_paddr_dup_lsu", self.s1_paddr_dup_lsu, 48)
        _require_int("s1_paddr_dup_dcache", self.s1_paddr_dup_dcache, 48)

    def to_bits(self) -> dict[str, int]:
        return {
            "cmd": self.cmd,
            "vaddr": self.vaddr,
            "vaddr_dup": self.vaddr_dup,
            "mask": self.mask,
            "instrtype": self.instrtype,
            "lqIdx_flag": self.lqIdx_flag,
            "lqIdx_value": self.lqIdx_value,
        }

    def side_fields(self) -> dict[str, int]:
        return {
            "is128Req": self.is128Req,
            "s1_kill": self.s1_kill,
            "s2_kill": self.s2_kill,
            "s1_paddr_dup_lsu": self.s1_paddr_dup_lsu,
            "s1_paddr_dup_dcache": self.s1_paddr_dup_dcache,
        }


@dataclass(frozen=True)
class LoadResponse:
    lane: int
    data: int
    miss: int
    mshr_id: int
    meta_prefetch: int
    handled: int
    error_delayed: int
    ecc_replay_delayed: int
    tl_denied: int
    tl_corrupt: int
    s2_bank_conflict: int
    s2_rr_bank_conflict: int
    s2_mq_nack: int

    def __post_init__(self) -> None:
        if self.lane not in (0, 1, 2):
            raise ValueError(f"lane must be 0, 1 or 2, got {self.lane}")
        _require_int("data", self.data, 128)
        _require_int("miss", self.miss, 1)
        _require_int("mshr_id", self.mshr_id, 4)
        _require_int("meta_prefetch", self.meta_prefetch, 3)
        _require_int("handled", self.handled, 1)
        _require_int("error_delayed", self.error_delayed, 1)
        _require_int("ecc_replay_delayed", self.ecc_replay_delayed, 1)
        _require_int("tl_denied", self.tl_denied, 1)
        _require_int("tl_corrupt", self.tl_corrupt, 1)
        _require_int("s2_bank_conflict", self.s2_bank_conflict, 1)
        _require_int("s2_rr_bank_conflict", self.s2_rr_bank_conflict, 1)
        _require_int("s2_mq_nack", self.s2_mq_nack, 1)


@dataclass(frozen=True)
class StoreRequest:
    vaddr: int
    addr: int
    data: int
    mask: int
    id: int

    def __post_init__(self) -> None:
        _require_int("vaddr", self.vaddr, 50)
        _require_int("addr", self.addr, 48)
        _require_int("data", self.data, 512)
        _require_int("mask", self.mask, 64)
        _require_nonzero_mask("mask", self.mask)
        _require_int("id", self.id, 6)

    def to_bits(self) -> dict[str, int]:
        return {
            "vaddr": self.vaddr,
            "addr": self.addr,
            "data": self.data,
            "mask": self.mask,
            "id": self.id,
        }


@dataclass(frozen=True)
class StoreHitResponse:
    id: int

    def __post_init__(self) -> None:
        _require_int("id", self.id, 6)


@dataclass(frozen=True)
class StoreReplayResponse:
    id: int

    def __post_init__(self) -> None:
        _require_int("id", self.id, 6)


@dataclass(frozen=True)
class AtomicRequest:
    cmd: int
    vaddr: int
    addr: int
    word_idx: int
    amo_data: int
    amo_mask: int
    amo_cmp: int

    def __post_init__(self) -> None:
        _require_int("cmd", self.cmd, 5)
        _require_int("vaddr", self.vaddr, 50)
        _require_int("addr", self.addr, 48)
        _require_int("word_idx", self.word_idx, 3)
        _require_int("amo_data", self.amo_data, 128)
        _require_int("amo_mask", self.amo_mask, 16)
        _require_int("amo_cmp", self.amo_cmp, 128)

    def to_bits(self) -> dict[str, int]:
        return {
            "cmd": self.cmd,
            "vaddr": self.vaddr,
            "addr": self.addr,
            "word_idx": self.word_idx,
            "amo_data": self.amo_data,
            "amo_mask": self.amo_mask,
            "amo_cmp": self.amo_cmp,
        }


@dataclass(frozen=True)
class AtomicResponse:
    data: int
    miss: int
    replay: int
    error: int
    tl_denied: int
    tl_corrupt: int
    id: int
    block_lr: int

    def __post_init__(self) -> None:
        _require_int("data", self.data, 128)
        _require_int("miss", self.miss, 1)
        _require_int("replay", self.replay, 1)
        _require_int("error", self.error, 1)
        _require_int("tl_denied", self.tl_denied, 1)
        _require_int("tl_corrupt", self.tl_corrupt, 1)
        _require_int("id", self.id, 6)
        _require_int("block_lr", self.block_lr, 1)


@dataclass(frozen=True)
class CmoRequest:
    opcode: int
    address: int

    def __post_init__(self) -> None:
        _require_int("opcode", self.opcode, 3)
        _require_int("address", self.address, 64)

    def to_bits(self) -> dict[str, int]:
        return {"opcode": self.opcode, "address": self.address}


@dataclass(frozen=True)
class CmoResponse:
    denied: int
    corrupt: int

    def __post_init__(self) -> None:
        _require_int("denied", self.denied, 1)
        _require_int("corrupt", self.corrupt, 1)


@dataclass(frozen=True)
class PrefetchRequest:
    paddr: int
    vaddr: int
    pf_source_value: int

    def __post_init__(self) -> None:
        _require_int("paddr", self.paddr, 48)
        _require_int("vaddr", self.vaddr, 50)
        _require_int("pf_source_value", self.pf_source_value, 3)

    def to_bits(self) -> dict[str, int]:
        return {
            "paddr": self.paddr,
            "vaddr": self.vaddr,
            "pf_source_value": self.pf_source_value,
        }


@dataclass(frozen=True)
class L2ARequest:
    opcode: int
    param: int
    size: int
    source: int
    address: int
    user_alias: int
    user_vaddr: int
    user_reqSource: int
    user_needHint: int

    def __post_init__(self) -> None:
        _require_int("opcode", self.opcode, 4)
        _require_int("param", self.param, 3)
        _require_int("size", self.size, 3)
        _require_int("source", self.source, 6)
        _require_int("address", self.address, 48)
        _require_int("user_alias", self.user_alias, 2)
        _require_int("user_vaddr", self.user_vaddr, 44)
        _require_int("user_reqSource", self.user_reqSource, 5)
        _require_int("user_needHint", self.user_needHint, 1)


@dataclass(frozen=True)
class L2BRequest:
    param: int
    address: int
    data: int

    def __post_init__(self) -> None:
        _require_int("param", self.param, 2)
        _require_int("address", self.address, 48)
        _require_int("data", self.data, 256)

    def to_bits(self) -> dict[str, int]:
        return {"param": self.param, "address": self.address, "data": self.data}


@dataclass(frozen=True)
class L2CRequest:
    opcode: int
    param: int
    size: int
    source: int
    address: int
    data: int
    corrupt: int

    def __post_init__(self) -> None:
        _require_int("opcode", self.opcode, 3)
        _require_int("param", self.param, 3)
        _require_int("size", self.size, 3)
        _require_int("source", self.source, 6)
        _require_int("address", self.address, 48)
        _require_int("data", self.data, 256)
        _require_int("corrupt", self.corrupt, 1)


@dataclass(frozen=True)
class L2DRequest:
    opcode: int
    param: int
    size: int
    source: int
    sink: int
    denied: int
    echo_isKeyword: int
    data: int
    corrupt: int

    def __post_init__(self) -> None:
        _require_int("opcode", self.opcode, 4)
        _require_int("param", self.param, 2)
        _require_int("size", self.size, 3)
        _require_int("source", self.source, 6)
        _require_int("sink", self.sink, 10)
        _require_int("denied", self.denied, 1)
        _require_int("echo_isKeyword", self.echo_isKeyword, 1)
        _require_int("data", self.data, 256)
        _require_int("corrupt", self.corrupt, 1)

    def to_bits(self) -> dict[str, int]:
        return {
            "opcode": self.opcode,
            "param": self.param,
            "size": self.size,
            "source": self.source,
            "sink": self.sink,
            "denied": self.denied,
            "echo_isKeyword": self.echo_isKeyword,
            "data": self.data,
            "corrupt": self.corrupt,
        }


@dataclass(frozen=True)
class L2EResponse:
    sink: int

    def __post_init__(self) -> None:
        _require_int("sink", self.sink, 10)


@dataclass(frozen=True)
class SpecCandidate:
    vaddr: int
    paddr: int
    grow: int
    id: int
    alias: int
    prefetch: int
    channel: int

    def __post_init__(self) -> None:
        _require_int("vaddr", self.vaddr, 50)
        _require_int("paddr", self.paddr, 48)
        _require_int("grow", self.grow, 2)
        _require_int("id", self.id, 4)
        _require_int("alias", self.alias, 50)
        _require_int("prefetch", self.prefetch, 1)
        _require_int("channel", self.channel, 2)


@dataclass(frozen=True)
class SpecResolve:
    id: int
    commit: int

    def __post_init__(self) -> None:
        _require_int("id", self.id, 4)
        _require_int("commit", self.commit, 1)


@dataclass(frozen=True)
class ErrorReport:
    errorPaddr: int
    severity: int
    errorSource: int

    def __post_init__(self) -> None:
        _require_int("errorPaddr", self.errorPaddr, 48)
        _require_int("severity", self.severity, 2)
        _require_int("errorSource", self.errorSource, 1)


@dataclass(frozen=True)
class LoadWakeup:
    mshrId: int

    def __post_init__(self) -> None:
        _require_int("mshrId", self.mshrId, 4)


@dataclass(frozen=True)
class LsuRelease:
    paddr: int

    def __post_init__(self) -> None:
        _require_int("paddr", self.paddr, 48)


def minimal_load_request(lane: int = 0, **overrides: Any) -> LoadRequest:
    values = dict(
        lane=lane,
        cmd=0,
        vaddr=0x1000,
        vaddr_dup=0x1000,
        mask=0xFF,
        instrtype=0,
        lqIdx_flag=0,
        lqIdx_value=0,
        is128Req=0,
        s1_kill=0,
        s2_kill=0,
        s1_paddr_dup_lsu=0x1000,
        s1_paddr_dup_dcache=0x1000,
    )
    values.update(overrides)
    return LoadRequest(**values)


def minimal_store_request(**overrides: Any) -> StoreRequest:
    values = dict(
        vaddr=0x1000,
        addr=0x1000,
        data=0,
        mask=0x1,
        id=1,
    )
    values.update(overrides)
    return StoreRequest(**values)


def minimal_atomic_request(**overrides: Any) -> AtomicRequest:
    values = dict(
        cmd=0,
        vaddr=0x1000,
        addr=0x1000,
        word_idx=0,
        amo_data=0,
        amo_mask=0x1,
        amo_cmp=0,
    )
    values.update(overrides)
    return AtomicRequest(**values)


def minimal_cmo_request(**overrides: Any) -> CmoRequest:
    values = dict(opcode=0, address=0x1000)
    values.update(overrides)
    return CmoRequest(**values)


def minimal_prefetch_request(**overrides: Any) -> PrefetchRequest:
    values = dict(paddr=0x1000, vaddr=0x1000, pf_source_value=0)
    values.update(overrides)
    return PrefetchRequest(**values)


def minimal_l2_b_request(**overrides: Any) -> L2BRequest:
    values = dict(param=0, address=0x1000, data=0)
    values.update(overrides)
    return L2BRequest(**values)


def minimal_l2_d_request(**overrides: Any) -> L2DRequest:
    values = dict(
        opcode=0,
        param=0,
        size=5,
        source=0,
        sink=0,
        denied=0,
        echo_isKeyword=0,
        data=0,
        corrupt=0,
    )
    values.update(overrides)
    return L2DRequest(**values)


def plain_dict(value: Any) -> Any:
    """Convert a sampled BundleValue to nested plain Python values."""
    if hasattr(value, "as_dict"):
        return value.as_dict()
    if isinstance(value, Mapping):
        return {key: plain_dict(child) for key, child in value.items()}
    return value
