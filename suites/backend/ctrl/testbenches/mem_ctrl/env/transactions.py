"""Immutable transaction values and same-edge port snapshots for MemCtrl.

Driving-side dataclasses validate every field against the real exported width
before a value ever reaches a pin.  Snapshot-side views expose the exact
153-port sample together with the X (unknown) state of each pin.  No expected
value is ever derived from a snapshot: the checker builds expected values from
its own input/register model instead.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping, Optional

from .bundle import PORT_INDEX


def _bits(value: object, width: int, name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("%s must be an int, got %r" % (name, value))
    if value < 0 or value >= (1 << width):
        raise ValueError("%s must fit in %d bit(s), got %d" % (name, width, value))
    return value


# ---------------------------------------------------------------------------
# Driving side.  One value object per logical channel.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SqIdx:
    """The 8-bit {first_flag, second_flag, value} ring position."""

    first_flag: int = 0
    second_flag: int = 0
    value: int = 0

    def __post_init__(self) -> None:
        _bits(self.first_flag, 1, "sqIdx.first_flag")
        _bits(self.second_flag, 1, "sqIdx.second_flag")
        _bits(self.value, 6, "sqIdx.value")

    def pins(self, prefix: str) -> dict:
        return {
            prefix + "_first_flag": self.first_flag,
            prefix + "_second_flag": self.second_flag,
            prefix + "_value": self.value,
        }


@dataclass(frozen=True)
class CsrConfig:
    """The four CSR fields; three 1-bit switches plus the 5-bit timeout."""

    lvpred_disable: int = 0
    no_spec_load: int = 0
    storeset_wait_store: int = 0
    lvpred_timeout: int = 0

    def __post_init__(self) -> None:
        _bits(self.lvpred_disable, 1, "csr.lvpred_disable")
        _bits(self.no_spec_load, 1, "csr.no_spec_load")
        _bits(self.storeset_wait_store, 1, "csr.storeset_wait_store")
        _bits(self.lvpred_timeout, 5, "csr.lvpred_timeout")

    def pins(self) -> dict:
        return {
            "io_csrCtrl_lvpredDisable": self.lvpred_disable,
            "io_csrCtrl_noSpecLoad": self.no_spec_load,
            "io_csrCtrl_storesetWaitStore": self.storeset_wait_store,
            "io_csrCtrl_lvpredTimeout": self.lvpred_timeout,
        }


@dataclass(frozen=True)
class DispatchReq:
    """One of the eight LFST dispatch requests (direct, no top register)."""

    valid: int = 0
    isstore: int = 0
    ssid: int = 0
    sqidx: SqIdx = SqIdx()

    def __post_init__(self) -> None:
        _bits(self.valid, 1, "dispatch.valid")
        _bits(self.isstore, 1, "dispatch.isstore")
        _bits(self.ssid, 6, "dispatch.ssid")

    def pins(self, lane: int) -> dict:
        base = "io_dispatchLFSTio_req_%d_bits" % lane
        values = {
            "io_dispatchLFSTio_req_%d_valid" % lane: self.valid,
            base + "_isstore": self.isstore,
            base + "_ssid": self.ssid,
        }
        values.update(self.sqidx.pins(base + "_sqIdx"))
        return values


@dataclass(frozen=True)
class StoreIssue:
    """One of the two store.issue lanes (registered by the top level)."""

    valid: int = 0
    ssid: int = 0
    sqidx: SqIdx = SqIdx()
    store_set_hit: int = 0

    def __post_init__(self) -> None:
        _bits(self.valid, 1, "store.valid")
        _bits(self.ssid, 6, "store.ssid")
        _bits(self.store_set_hit, 1, "store.storeSetHit")

    def pins(self, lane: int) -> dict:
        base = "io_stIn_%d_bits" % lane
        values = {
            "io_stIn_%d_valid" % lane: self.valid,
            base + "_ssid": self.ssid,
            base + "_storeSetHit": self.store_set_hit,
        }
        values.update(self.sqidx.pins(base + "_sqIdx"))
        return values


@dataclass(frozen=True)
class MemPredUpdate:
    """The registered dual-port SSIT update request."""

    valid: int = 0
    ldpc: int = 0
    stpc: int = 0

    def __post_init__(self) -> None:
        _bits(self.valid, 1, "update.valid")
        _bits(self.ldpc, 10, "update.ldpc")
        _bits(self.stpc, 10, "update.stpc")

    def pins(self) -> dict:
        return {
            "io_memPredUpdate_valid": self.valid,
            "io_memPredUpdate_ldpc": self.ldpc,
            "io_memPredUpdate_stpc": self.stpc,
        }


@dataclass(frozen=True)
class RedirectPtr:
    """The direct LFST redirect pointer."""

    valid: int = 0
    sqidx: SqIdx = SqIdx()

    def __post_init__(self) -> None:
        _bits(self.valid, 1, "redirect.valid")

    def pins(self) -> dict:
        values = {"io_sqRedirectPtr_valid": self.valid}
        values.update(self.sqidx.pins("io_sqRedirectPtr_bits"))
        return values


@dataclass(frozen=True)
class ReadLane:
    """One direct SSIT read lane (ren + 10-bit folded PC)."""

    ren: int = 0
    raddr: int = 0

    def __post_init__(self) -> None:
        _bits(self.ren, 1, "read.ren")
        _bits(self.raddr, 10, "read.raddr")

    def pins(self, lane: int) -> dict:
        return {
            "io_mdpFoldPcVecVld_%d" % lane: self.ren,
            "io_mdpFlodPcVec_%d" % lane: self.raddr,
        }


@dataclass(frozen=True)
class MemCtrlDrive:
    """A driver transaction: optional pin updates plus a hold/advance count."""

    values: Mapping[str, int]
    cycles: int = 1

    def __post_init__(self) -> None:
        if not isinstance(self.cycles, int) or self.cycles < 0:
            raise ValueError("cycles must be a nonnegative int")
        object.__setattr__(self, "values", MappingProxyType(dict(self.values)))


# ---------------------------------------------------------------------------
# Snapshot side.  Optional[int] means the pin sampled an X (unknown) value.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SqIdxView:
    first_flag: Optional[int]
    second_flag: Optional[int]
    value: Optional[int]


@dataclass(frozen=True)
class CsrView:
    lvpred_disable: Optional[int]
    no_spec_load: Optional[int]
    storeset_wait_store: Optional[int]
    lvpred_timeout: Optional[int]


@dataclass(frozen=True)
class UpdateView:
    valid: Optional[int]
    ldpc: Optional[int]
    stpc: Optional[int]


@dataclass(frozen=True)
class ReadView:
    ren: Optional[int]
    raddr: Optional[int]


@dataclass(frozen=True)
class DispatchReqView:
    valid: Optional[int]
    isstore: Optional[int]
    ssid: Optional[int]
    sqidx: SqIdxView


@dataclass(frozen=True)
class DispatchRespView:
    should_wait: Optional[int]
    strict_should_wait: Optional[int]
    sqidx: SqIdxView


@dataclass(frozen=True)
class StoreView:
    valid: Optional[int]
    ssid: Optional[int]
    sqidx: SqIdxView
    store_set_hit: Optional[int]


@dataclass(frozen=True)
class RedirectView:
    valid: Optional[int]
    sqidx: SqIdxView


@dataclass(frozen=True)
class SsitView:
    valid: Optional[int]
    ssid: Optional[int]
    strict: Optional[int]


def _sqidx_view(values: Mapping[str, Optional[int]], prefix: str) -> SqIdxView:
    return SqIdxView(
        first_flag=values[prefix + "_first_flag"],
        second_flag=values[prefix + "_second_flag"],
        value=values[prefix + "_value"],
    )


@dataclass(frozen=True)
class MemCtrlSnapshot:
    """One immutable same-edge sample of all 153 real MemCtrl pins."""

    index: int
    tick: int
    values: Mapping[str, Optional[int]]

    def pin(self, name: str) -> Optional[int]:
        try:
            return self.values[name]
        except KeyError:
            raise KeyError("unknown MemCtrl pin %r" % (name,))

    def x_fields(self) -> frozenset:
        return frozenset(name for name, value in self.values.items() if value is None)

    def csr(self) -> CsrView:
        return CsrView(
            lvpred_disable=self.values["io_csrCtrl_lvpredDisable"],
            no_spec_load=self.values["io_csrCtrl_noSpecLoad"],
            storeset_wait_store=self.values["io_csrCtrl_storesetWaitStore"],
            lvpred_timeout=self.values["io_csrCtrl_lvpredTimeout"],
        )

    def update(self) -> UpdateView:
        return UpdateView(
            valid=self.values["io_memPredUpdate_valid"],
            ldpc=self.values["io_memPredUpdate_ldpc"],
            stpc=self.values["io_memPredUpdate_stpc"],
        )

    def read_lane(self, lane: int) -> ReadView:
        return ReadView(
            ren=self.values["io_mdpFoldPcVecVld_%d" % lane],
            raddr=self.values["io_mdpFlodPcVec_%d" % lane],
        )

    def redirect(self) -> RedirectView:
        return RedirectView(
            valid=self.values["io_sqRedirectPtr_valid"],
            sqidx=_sqidx_view(self.values, "io_sqRedirectPtr_bits"),
        )

    def store(self, lane: int) -> StoreView:
        base = "io_stIn_%d_bits" % lane
        return StoreView(
            valid=self.values["io_stIn_%d_valid" % lane],
            ssid=self.values[base + "_ssid"],
            sqidx=_sqidx_view(self.values, base + "_sqIdx"),
            store_set_hit=self.values[base + "_storeSetHit"],
        )

    def dispatch_req(self, lane: int) -> DispatchReqView:
        base = "io_dispatchLFSTio_req_%d_bits" % lane
        return DispatchReqView(
            valid=self.values["io_dispatchLFSTio_req_%d_valid" % lane],
            isstore=self.values[base + "_isstore"],
            ssid=self.values[base + "_ssid"],
            sqidx=_sqidx_view(self.values, base + "_sqIdx"),
        )

    def dispatch_resp(self, lane: int) -> DispatchRespView:
        base = "io_dispatchLFSTio_resp_%d_bits" % lane
        return DispatchRespView(
            should_wait=self.values[base + "_shouldWait"],
            strict_should_wait=self.values[base + "_strictShouldWait"],
            sqidx=_sqidx_view(self.values, base + "_sqIdx"),
        )

    def ssit(self, lane: int) -> SsitView:
        return SsitView(
            valid=self.values["io_ssit2Rename_%d_valid" % lane],
            ssid=self.values["io_ssit2Rename_%d_ssid" % lane],
            strict=self.values["io_ssit2Rename_%d_strict" % lane],
        )


def _coerce(raw: object) -> Optional[int]:
    """Convert a sampled leaf to an int, or None when any bit is X.

    Bundle.sample() has returned different leaf shapes across Toffee
    versions (XData, LogicValue, plain int), so every shape is handled without
    guessing: an unknown bit is always None, never 0.
    """

    if raw is None:
        return None
    if isinstance(raw, bool):
        return int(raw)
    if isinstance(raw, int):
        return int(raw)
    for attribute in ("x_mask", "xmask"):
        mask = getattr(raw, attribute, None)
        if mask is not None:
            try:
                if int(mask() if callable(mask) else mask) != 0:
                    return None
            except (TypeError, ValueError):
                pass
    for attribute in ("is_x", "is_unknown"):
        flag = getattr(raw, attribute, None)
        if flag is not None:
            try:
                if bool(flag() if callable(flag) else flag):
                    return None
            except (TypeError, ValueError):
                pass
    value = getattr(raw, "value", None)
    if value is not None and not isinstance(value, bool):
        try:
            return int(value)
        except (TypeError, ValueError):
            return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def snapshot_from_bundle(bundle: object, index: int, tick: int = -1) -> MemCtrlSnapshot:
    """Read every declared pin once and freeze the values into a snapshot."""

    sampled = bundle.sample()
    values = {name: _coerce(sampled.get(name)) for name in PORT_INDEX}
    return MemCtrlSnapshot(index=index, tick=tick, values=MappingProxyType(values))


__all__ = [
    "CsrConfig",
    "CsrView",
    "DispatchReq",
    "DispatchReqView",
    "DispatchRespView",
    "MemCtrlDrive",
    "MemCtrlSnapshot",
    "MemPredUpdate",
    "ReadLane",
    "ReadView",
    "RedirectPtr",
    "RedirectView",
    "SqIdx",
    "SqIdxView",
    "SsitView",
    "StoreIssue",
    "StoreView",
    "UpdateView",
    "snapshot_from_bundle",
]
