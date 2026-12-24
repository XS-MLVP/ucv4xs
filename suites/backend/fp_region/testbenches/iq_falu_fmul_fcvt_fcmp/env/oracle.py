"""Independent scenario oracle helpers for the IssueQueue DUT.

These helpers let scenario tests build legal producer payloads and derive
expected outcomes from the *input history* plus the accepted contract, never
from a DUT output.

The flush-clear predicate below is derived from the accepted specification
``IssueQueueFaluFmulFcvtFcmp_RTL/IssueQueueFaluFmulFcvtFcmp.md`` P-FLUSH
("flag 相同时序号大于清除点命中；flag 不同时序号不大于清除点命中；序号相同时
由 level 与 isFormer 决定是否含清除点自身", evidence E-FLUSH). It is modelled
explicitly as an independent predicate and is not read back from the DUT.

Item payloads use ``srcType`` bits that select the FP read-enable and a
``srcState`` that leaves the source waiting, so an item is only made issuable
by an explicit ``wen & pdest == psrc`` wakeup (R-WAKEUP-MATCH). ``srcState``
polarity is inferred/open; it is used only to reach a legal waiting/ready
state, never as a readiness oracle.
"""

from __future__ import annotations

from .transactions import DEQ_IDENTITY_FIELDS, make_enq_fields


SRC_TYPE_FP = 2  # bit1: FP read-enable
SRC_STATE_WAITING = 0


def waiting_item(
    *,
    robIdx_value: int,
    psrc_0: int,
    psrc_1: int,
    psrc_2: int,
    robIdx_flag: int = 0,
    robIdx_isFormer: int = 0,
    opcode: int = 0x21,
    uopIdx: int = 0,
    chanelIdx: int = 1,
    pdest: int = 1,
    fuType: int = 0x00000004,
    latency: int = 2,
    gpWen: int = 0,
    fpWen: int = 1,
    fflagsWen: int = 0,
    src12Rev: int = 0,
    frm: int = 0,
) -> dict[str, int]:
    """One legal FP-sourced item whose three sources start not ready."""
    return make_enq_fields(
        fuType=fuType,
        opcode=opcode,
        uopIdx=uopIdx,
        robIdx_flag=robIdx_flag,
        robIdx_value=robIdx_value,
        robIdx_isFormer=robIdx_isFormer,
        chanelIdx=chanelIdx,
        psrc_0=psrc_0,
        psrc_1=psrc_1,
        psrc_2=psrc_2,
        pdest=pdest,
        latency=latency,
        gpWen=gpWen,
        fpWen=fpWen,
        fflagsWen=fflagsWen,
        src12Rev=src12Rev,
        frm=frm,
        srcType_0=SRC_TYPE_FP,
        srcType_1=SRC_TYPE_FP,
        srcType_2=SRC_TYPE_FP,
        srcState_0=SRC_STATE_WAITING,
        srcState_1=SRC_STATE_WAITING,
        srcState_2=SRC_STATE_WAITING,
    )


def sources(fields) -> tuple[int, int, int]:
    return (
        int(fields["psrc_0"]),
        int(fields["psrc_1"]),
        int(fields["psrc_2"]),
    )


def identity(fields) -> tuple:
    return tuple(int(fields.get(name, 0)) for name in DEQ_IDENTITY_FIELDS)


def emitted_identities(snapshot) -> tuple | None:
    if not snapshot.deq_valid():
        return None
    return tuple(int(snapshot.deq.get(name, 0)) for name in DEQ_IDENTITY_FIELDS)


def flush_hits(
    item,
    *,
    level: int,
    robIdx_flag: int,
    robIdx_value: int,
    robIdx_isFormer: int,
) -> bool:
    """Independent robIdx clear predicate for one queued item.

    * same flag: hit when the item sequence is greater than the clear point;
    * different flag: hit under the wrap relation (sequence not greater);
    * equal sequence (same flag): term1 includes the clear point itself when
      ``level`` is set and the ``isFormer`` bits agree, term3 includes it when
      the item is not former and the clear point is former.
    """
    same_flag = int(item["robIdx_flag"]) == int(robIdx_flag)
    different_flag = not same_flag
    greater = int(item["robIdx_value"]) > int(robIdx_value)
    equal = same_flag and int(item["robIdx_value"]) == int(robIdx_value)
    term2 = bool(different_flag) ^ bool(greater)
    term1 = bool(level) and equal and (
        int(item["robIdx_isFormer"]) == int(robIdx_isFormer)
    )
    term3 = equal and not int(item["robIdx_isFormer"]) and bool(robIdx_isFormer)
    return bool(term1 or term2 or term3)


def flush_hit_items(items, *, level, robIdx_flag, robIdx_value, robIdx_isFormer):
    return [
        item
        for item in items
        if flush_hits(
            item,
            level=level,
            robIdx_flag=robIdx_flag,
            robIdx_value=robIdx_value,
            robIdx_isFormer=robIdx_isFormer,
        )
    ]


__all__ = [
    "SRC_TYPE_FP",
    "SRC_STATE_WAITING",
    "waiting_item",
    "sources",
    "identity",
    "emitted_identities",
    "flush_hits",
    "flush_hit_items",
]
