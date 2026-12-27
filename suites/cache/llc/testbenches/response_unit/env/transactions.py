"""Typed transactions, port field widths and immutable observations for ResponseUnit.

Every field width mirrors ``docs/spec/design/response_unit.md`` and the generated
Picker port list (``ut_project/dut/response_unit/response_unit_top.sv``).  The
schema here is shared by the port binder, the driver, the monitor and the
comparison path so a single width/field change is visible everywhere.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Mapping


# ---------------------------------------------------------------------------
# Field widths from the reviewed contract (docs/spec/design/response_unit.md)
# ---------------------------------------------------------------------------

TASK_WIDTHS: Mapping[str, int] = {
    "set": 13,
    "bank": 2,
    "tag": 27,
    "off": 6,
    "size": 3,
    "refillTask": 1,
    "bufID": 4,
    "reqID": 12,
    "replSnp": 1,
    "snpVec_0": 1,
    "tgtID": 11,
    "srcID": 11,
    "txnID": 12,
    "homeNID": 11,
    "dbID": 12,
    "fwdNID": 11,
    "fwdTxnID": 12,
    "chiOpcode": 7,
    "resp": 3,
    "fwdState": 3,
    "pCrdType": 4,
    "retToSrc": 1,
    "doNotGoToSD": 1,
    "expCompAck": 1,
    "allowRetry": 1,
    "order": 2,
    "memAttr_allocate": 1,
    "memAttr_cacheable": 1,
    "memAttr_device": 1,
    "memAttr_ewa": 1,
    "snpAttr": 1,
}

DATA_WIDTH = 256


def _check_width(name: str, value: int, width: int) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} must be int, got {type(value).__name__}")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name}={value!r} does not fit in {width} bits")


@dataclass(frozen=True)
class Task:
    """Common task payload carried by both MainPipe allocation channels."""

    set: int = 0
    bank: int = 0
    tag: int = 0
    off: int = 0
    size: int = 0
    refillTask: int = 0
    bufID: int = 0
    reqID: int = 0
    replSnp: int = 0
    snpVec_0: int = 0
    tgtID: int = 0
    srcID: int = 0
    txnID: int = 0
    homeNID: int = 0
    dbID: int = 0
    fwdNID: int = 0
    fwdTxnID: int = 0
    chiOpcode: int = 0
    resp: int = 0
    fwdState: int = 0
    pCrdType: int = 0
    retToSrc: int = 0
    doNotGoToSD: int = 0
    expCompAck: int = 0
    allowRetry: int = 0
    order: int = 0
    memAttr_allocate: int = 0
    memAttr_cacheable: int = 0
    memAttr_device: int = 0
    memAttr_ewa: int = 0
    snpAttr: int = 0

    def __post_init__(self) -> None:
        for name, width in TASK_WIDTHS.items():
            _check_width(f"task.{name}", getattr(self, name), width)

    def as_port_fields(self, prefix: str = "") -> dict[str, int]:
        """Flatten task fields for a Bundle payload."""
        return {f"{prefix}{name}": getattr(self, name) for name in TASK_WIDTHS}

    def with_fields(self, **changes: int) -> "Task":
        return replace(self, **changes)


@dataclass(frozen=True)
class AllocS4:
    """MainPipe s4 allocation event (no data beats, no ready/ack)."""

    task: Task
    state_w_datRsp: int = 0
    state_w_snpRsp: int = 0
    state_w_compack: int = 0
    state_w_comp: int = 0
    is_miss: int = 0

    def __post_init__(self) -> None:
        for name in ("state_w_datRsp", "state_w_snpRsp", "state_w_compack",
                     "state_w_comp", "is_miss"):
            _check_width(f"alloc_s4.{name}", getattr(self, name), 1)


@dataclass(frozen=True)
class AllocS6:
    """MainPipe s6 allocation event (carries both 256-bit data beats)."""

    task: Task
    state_w_snpRsp: int = 0
    data_0: int = 0
    data_1: int = 0

    def __post_init__(self) -> None:
        _check_width("alloc_s6.state_w_snpRsp", self.state_w_snpRsp, 1)
        _check_width("alloc_s6.data_0", self.data_0, DATA_WIDTH)
        _check_width("alloc_s6.data_1", self.data_1, DATA_WIDTH)


@dataclass(frozen=True)
class SnRxdat:
    txnID: int = 0
    opcode: int = 0
    dataID: int = 0
    data: int = 0

    def __post_init__(self) -> None:
        _check_width("snRxdat.txnID", self.txnID, 12)
        _check_width("snRxdat.opcode", self.opcode, 7)
        _check_width("snRxdat.dataID", self.dataID, 2)
        _check_width("snRxdat.data", self.data, DATA_WIDTH)


@dataclass(frozen=True)
class SnRxrsp:
    txnID: int = 0
    opcode: int = 0

    def __post_init__(self) -> None:
        _check_width("snRxrsp.txnID", self.txnID, 12)
        _check_width("snRxrsp.opcode", self.opcode, 7)


@dataclass(frozen=True)
class Bypass0:
    txnID: int = 0
    opcode: int = 0
    data: int = 0

    def __post_init__(self) -> None:
        _check_width("bypassData_0.txnID", self.txnID, 12)
        _check_width("bypassData_0.opcode", self.opcode, 7)
        _check_width("bypassData_0.data", self.data, DATA_WIDTH)


@dataclass(frozen=True)
class Bypass1:
    txnID: int = 0
    opcode: int = 0
    dataID: int = 0
    data: int = 0

    def __post_init__(self) -> None:
        _check_width("bypassData_1.txnID", self.txnID, 12)
        _check_width("bypassData_1.opcode", self.opcode, 7)
        _check_width("bypassData_1.dataID", self.dataID, 2)
        _check_width("bypassData_1.data", self.data, DATA_WIDTH)


@dataclass(frozen=True)
class RnRxdat:
    txnID: int = 0
    opcode: int = 0
    resp: int = 0
    srcID: int = 0
    dataID: int = 0
    data: int = 0

    def __post_init__(self) -> None:
        _check_width("rnRxdat.txnID", self.txnID, 12)
        _check_width("rnRxdat.opcode", self.opcode, 7)
        _check_width("rnRxdat.resp", self.resp, 3)
        _check_width("rnRxdat.srcID", self.srcID, 11)
        _check_width("rnRxdat.dataID", self.dataID, 2)
        _check_width("rnRxdat.data", self.data, DATA_WIDTH)


@dataclass(frozen=True)
class RnRxrsp:
    txnID: int = 0
    opcode: int = 0
    srcID: int = 0

    def __post_init__(self) -> None:
        _check_width("rnRxrsp.txnID", self.txnID, 12)
        _check_width("rnRxrsp.opcode", self.opcode, 7)
        _check_width("rnRxrsp.srcID", self.srcID, 11)


@dataclass(frozen=True)
class ReadyLevels:
    """Downstream ready levels held for the cycle."""

    txrsp: int = 0
    txdat: int = 0
    urgentRead: int = 0

    def __post_init__(self) -> None:
        for name in ("txrsp", "txdat", "urgentRead"):
            _check_width(f"ready.{name}", getattr(self, name), 1)


# Outputs -------------------------------------------------------------------


@dataclass(frozen=True)
class TxrspOut:
    valid: int = 0
    tgtID: int = 0
    srcID: int = 0
    txnID: int = 0
    dbID: int = 0
    chiOpcode: int = 0
    resp: int = 0
    fwdState: int = 0
    pCrdType: int = 0


@dataclass(frozen=True)
class TxdatOut:
    valid: int = 0
    tgtID: int = 0
    srcID: int = 0
    txnID: int = 0
    homeNID: int = 0
    dbID: int = 0
    resp: int = 0
    fwdState: int = 0
    data_0: int = 0
    data_1: int = 0


@dataclass(frozen=True)
class UrgentOut:
    valid: int = 0
    set: int = 0
    bank: int = 0
    tag: int = 0
    tgtID: int = 0
    srcID: int = 0
    txnID: int = 0
    pCrdType: int = 0


@dataclass(frozen=True)
class RespInfoOut:
    valid: int = 0
    set: int = 0
    tag: int = 0
    opcode: int = 0
    reqID: int = 0
    w_snpRsp: int = 0
    w_compdata: int = 0
    w_compack: int = 0
    is_miss: int = 0


@dataclass(frozen=True)
class RespInfoSnapshot:
    """Same-cycle snapshot of one slot's respInfo view plus readable widths."""

    slots: tuple[RespInfoOut, ...]
    slot_widths: tuple[Mapping[str, int], ...]

    def slot(self, index: int) -> RespInfoOut:
        return self.slots[index]

    @property
    def valid_mask(self) -> int:
        mask = 0
        for index, slot in enumerate(self.slots):
            if slot.valid:
                mask |= 1 << index
        return mask


@dataclass(frozen=True)
class OutputSnapshot:
    """Immutable same-cycle capture of every output channel."""

    cycle: int
    txrsp: TxrspOut
    txdat: TxdatOut
    urgentRead: UrgentOut
    respinfo: RespInfoSnapshot
    widths: Mapping[str, int] = field(default_factory=dict)

    def as_compare_dict(self) -> dict[str, Any]:
        """Canonical dictionary used by independent comparisons."""
        return {
            "txrsp": self.txrsp,
            "txdat": self.txdat,
            "urgentRead": self.urgentRead,
            "respinfo": self.respinfo.slots,
        }


# Convenience cycle bundle ------------------------------------------------


@dataclass(frozen=True)
class CycleInputs:
    """All input channels driven for one clock cycle."""

    s4: AllocS4 | None = None
    s6: AllocS6 | None = None
    snRxdat: SnRxdat | None = None
    snRxrsp: SnRxrsp | None = None
    bypass0: Bypass0 | None = None
    bypass1: Bypass1 | None = None
    rnRxdat: RnRxdat | None = None
    rnRxrsp: RnRxrsp | None = None
    ready: ReadyLevels = field(default_factory=ReadyLevels)

    def merged(self, other: "CycleInputs") -> "CycleInputs":
        """Return a copy where non-None fields of ``other`` override self."""
        return CycleInputs(
            s4=other.s4 if other.s4 is not None else self.s4,
            s6=other.s6 if other.s6 is not None else self.s6,
            snRxdat=other.snRxdat if other.snRxdat is not None else self.snRxdat,
            snRxrsp=other.snRxrsp if other.snRxrsp is not None else self.snRxrsp,
            bypass0=other.bypass0 if other.bypass0 is not None else self.bypass0,
            bypass1=other.bypass1 if other.bypass1 is not None else self.bypass1,
            rnRxdat=other.rnRxdat if other.rnRxdat is not None else self.rnRxdat,
            rnRxrsp=other.rnRxrsp if other.rnRxrsp is not None else self.rnRxrsp,
            ready=other.ready,
        )
