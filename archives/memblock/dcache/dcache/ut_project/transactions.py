"""Immutable DCache transaction types and legal-domain validation.

All values are plain integers matching the real exported port widths from
`env/bundle.py`.  Transaction types are keyword-only frozen records:
unknown fields, missing required fields, wrong value types and out-of-range
encodings raise `TransactionError` instead of silently zero-filling.

Only width/range and explicitly documented identity constraints are enforced
here.  Several producer contracts remain open in the design/verification specs
(for example load alignment/mask relation, atomics command encodings, CMO
opcode mapping and prefetch source encodings); those fields are width-checked
but their legal values must be supplied by the scenario/caller until an
independent contract confirms them.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from typing import Any, TypeVar

__all__ = [
    "TransactionError",
    "LoadRequest",
    "StoreRequest",
    "AtomicRequest",
    "CMORequest",
    "PrefetchRequest",
    "L2GrantData",
    "L2Grant",
    "L2ReleaseAck",
    "ProbeRequest",
]

PADDR_BITS = 48
VADDR_BITS = 50
LINE_ALIGN_BITS = 4  # 16-byte load response window base
LINE_BYTES = 64


class TransactionError(ValueError):
    """A transaction field is missing, unknown, or outside its legal domain."""


_T = TypeVar("_T", bound=type)


def _strict_transaction(cls: _T) -> _T:
    """Convert dataclass constructor TypeError into TransactionError.

    Missing required fields, positional arguments and unknown keyword fields
    are rejected at the boundary and never defaulted or ignored.
    """

    original_init = cls.__init__

    @functools.wraps(original_init)
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        try:
            original_init(self, *args, **kwargs)
        except TypeError as exc:
            raise TransactionError(f"{cls.__name__}: {exc}") from None

    cls.__init__ = __init__
    return cls


def _uint(name: str, value: Any, width: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TransactionError(f"{name} must be an integer, got {type(value).__name__}")
    if value < 0 or value >= (1 << width):
        raise TransactionError(f"{name}={value} is outside {width}-bit unsigned range")
    return value


def _bits(name: str, value: Any, width: int) -> int:
    return _uint(name, value, width)


def _aligned_paddr(name: str, value: Any, *, align_16: bool = False) -> int:
    _uint(name, value, PADDR_BITS)
    if align_16 and value & ((1 << LINE_ALIGN_BITS) - 1):
        raise TransactionError(
            f"{name}={value:#x} must be 16-byte aligned for the minimal load transaction"
        )
    return value


@_strict_transaction
@dataclass(frozen=True, kw_only=True)
class LoadRequest:
    """LSU load request; `minimal()` builds the candidate legal first load."""

    lane: int
    cmd: int
    vaddr: int
    vaddr_dup: int
    mask: int
    instrtype: int
    lqIdx_flag: int
    lqIdx_value: int
    s1_paddr_dup_lsu: int = 0
    s1_paddr_dup_dcache: int = 0
    is128Req: int = 0
    s1_kill: int = 0
    s2_kill: int = 0
    uid: int = 0

    def __post_init__(self) -> None:
        _uint("lane", self.lane, 2)
        if self.lane not in (0, 1, 2):
            raise TransactionError(f"load lane must be 0..2, got {self.lane}")
        _bits("cmd", self.cmd, 5)
        _uint("vaddr", self.vaddr, VADDR_BITS)
        _uint("vaddr_dup", self.vaddr_dup, VADDR_BITS)
        _uint("mask", self.mask, 16)
        _bits("instrtype", self.instrtype, 4)
        _bits("lqIdx_flag", self.lqIdx_flag, 1)
        _bits("lqIdx_value", self.lqIdx_value, 7)
        _uint("s1_paddr_dup_lsu", self.s1_paddr_dup_lsu, PADDR_BITS)
        _uint("s1_paddr_dup_dcache", self.s1_paddr_dup_dcache, PADDR_BITS)
        _bits("is128Req", self.is128Req, 1)
        _bits("s1_kill", self.s1_kill, 1)
        _bits("s2_kill", self.s2_kill, 1)
        _uint("uid", self.uid, 32)

    @classmethod
    def minimal(
        cls,
        address: int,
        *,
        lane: int = 0,
        mask: int = 0x00FF,
        cmd: int = 0,
        instrtype: int = 0,
        uid: int = 0,
    ) -> "LoadRequest":
        """Build the conservative minimal legal load for basic API tests.

        The address must be in the 48-bit physical range and 16-byte aligned
        (a legal subset of the 8-byte alignment candidate in S-RST-IDLE), so
        the default mask 0x00FF selects bytes 0..7 of the aligned 16-byte load
        response window.  Duplicate vaddr/paddr fields are derived from the
        same input address; kill/is128/lqIdx fields remain at their idle 0.
        """

        _aligned_paddr("address", address, align_16=True)
        _uint("mask", mask, 16)
        return cls(
            lane=lane,
            cmd=cmd,
            vaddr=address,
            vaddr_dup=address,
            mask=mask,
            instrtype=instrtype,
            lqIdx_flag=0,
            lqIdx_value=0,
            s1_paddr_dup_lsu=address,
            s1_paddr_dup_dcache=address,
            is128Req=0,
            s1_kill=0,
            s2_kill=0,
            uid=uid,
        )


@_strict_transaction
@dataclass(frozen=True, kw_only=True)
class StoreRequest:
    """LSU store request; `minimal()` builds a line-aligned full-line control."""

    vaddr: int
    addr: int
    data: int
    mask: int
    id: int
    uid: int = 0

    def __post_init__(self) -> None:
        _uint("vaddr", self.vaddr, VADDR_BITS)
        _uint("addr", self.addr, PADDR_BITS)
        _uint("data", self.data, 512)
        _uint("mask", self.mask, 64)
        _bits("id", self.id, 6)
        _uint("uid", self.uid, 32)

    @classmethod
    def minimal(
        cls,
        address: int,
        data: int,
        *,
        mask: int = (1 << 64) - 1,
        id: int = 0,
        uid: int = 0,
    ) -> "StoreRequest":
        """Build a line-aligned store with an explicitly supplied mask."""

        _uint("address", address, PADDR_BITS)
        if address & (LINE_BYTES - 1):
            raise TransactionError(
                f"address={address:#x} must be 64-byte aligned for minimal store tests"
            )
        return cls(
            vaddr=address,
            addr=address,
            data=data,
            mask=mask,
            id=id,
            uid=uid,
        )


@_strict_transaction
@dataclass(frozen=True, kw_only=True)
class AtomicRequest:
    cmd: int
    vaddr: int
    addr: int
    word_idx: int
    amo_data: int
    amo_mask: int
    amo_cmp: int
    uid: int = 0

    def __post_init__(self) -> None:
        _bits("cmd", self.cmd, 5)
        _uint("vaddr", self.vaddr, VADDR_BITS)
        _uint("addr", self.addr, PADDR_BITS)
        _bits("word_idx", self.word_idx, 3)
        _uint("amo_data", self.amo_data, 128)
        _uint("amo_mask", self.amo_mask, 16)
        _uint("amo_cmp", self.amo_cmp, 128)
        _uint("uid", self.uid, 32)


@_strict_transaction
@dataclass(frozen=True, kw_only=True)
class CMORequest:
    opcode: int
    address: int
    uid: int = 0

    def __post_init__(self) -> None:
        _bits("opcode", self.opcode, 3)
        _uint("address", self.address, 64)
        _uint("uid", self.uid, 32)


@_strict_transaction
@dataclass(frozen=True, kw_only=True)
class PrefetchRequest:
    paddr: int
    vaddr: int
    pf_source_value: int
    uid: int = 0

    def __post_init__(self) -> None:
        _uint("paddr", self.paddr, PADDR_BITS)
        _uint("vaddr", self.vaddr, VADDR_BITS)
        _bits("pf_source_value", self.pf_source_value, 3)
        _uint("uid", self.uid, 32)


@_strict_transaction
@dataclass(frozen=True, kw_only=True)
class L2GrantData:
    channel: int
    source: int
    data: int  # 512-bit line; beat0 = data[255:0], beat1 = data[511:256]
    denied: int = 0
    corrupt: int = 0
    size: int = 6
    param: int = 0
    sink: int = 0
    echo0: int = 0
    echo1: int = 1

    def __post_init__(self) -> None:
        _uint("channel", self.channel, 1)
        if self.channel not in (0, 1):
            raise TransactionError(f"L2 channel must be 0 or 1, got {self.channel}")
        _bits("source", self.source, 6)
        _uint("data", self.data, 512)
        _bits("denied", self.denied, 1)
        _bits("corrupt", self.corrupt, 1)
        _bits("size", self.size, 3)
        _bits("param", self.param, 2)
        _bits("sink", self.sink, 10)
        _bits("echo0", self.echo0, 1)
        _bits("echo1", self.echo1, 1)

    def beats(self) -> tuple[int, int]:
        return (self.data & ((1 << 256) - 1), (self.data >> 256) & ((1 << 256) - 1))


@_strict_transaction
@dataclass(frozen=True, kw_only=True)
class L2Grant:
    channel: int
    source: int
    param: int = 0
    size: int = 6
    sink: int = 0
    denied: int = 0
    corrupt: int = 0

    def __post_init__(self) -> None:
        _uint("channel", self.channel, 1)
        if self.channel not in (0, 1):
            raise TransactionError(f"L2 channel must be 0 or 1, got {self.channel}")
        _bits("source", self.source, 6)
        _bits("param", self.param, 2)
        _bits("size", self.size, 3)
        _bits("sink", self.sink, 10)
        _bits("denied", self.denied, 1)
        _bits("corrupt", self.corrupt, 1)


@_strict_transaction
@dataclass(frozen=True, kw_only=True)
class L2ReleaseAck:
    channel: int
    source: int
    param: int = 0
    size: int = 6
    sink: int = 0

    def __post_init__(self) -> None:
        _uint("channel", self.channel, 1)
        if self.channel not in (0, 1):
            raise TransactionError(f"L2 channel must be 0 or 1, got {self.channel}")
        _bits("source", self.source, 6)
        _bits("param", self.param, 2)
        _bits("size", self.size, 3)
        _bits("sink", self.sink, 10)


@_strict_transaction
@dataclass(frozen=True, kw_only=True)
class ProbeRequest:
    channel: int
    address: int
    param: int = 0
    data: int = 0

    def __post_init__(self) -> None:
        _uint("channel", self.channel, 1)
        if self.channel not in (0, 1):
            raise TransactionError(f"L2 channel must be 0 or 1, got {self.channel}")
        _uint("address", self.address, PADDR_BITS)
        _bits("param", self.param, 2)
        _uint("data", self.data, 256)
