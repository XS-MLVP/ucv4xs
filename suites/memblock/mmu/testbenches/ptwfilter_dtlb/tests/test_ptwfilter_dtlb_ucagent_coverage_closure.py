"""Deterministic real-DUT coverage-closure case for PTWFilter_1.

Every cycle is driven with legal transactions and compared against the
independent oracle at the documented sampling phases. The case batches the
reachable native line/branch/toggle zeros: full slot-partition allocation and
walk for all groups, cross-partition duplicate encoder paths, single- and
multi-slot return matching, payload/attribute toggles and output hint ids.
"""

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_dtlb.checker import PTWFilterChecker
from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.oracle import (
    LIVE_CTX,
    OracleHarness,
    ctx_with,
    make_reply,
    submit,
)
from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.transactions import (
    REPLY_FIELD_WIDTHS,
    CtxInput,
    CycleInputs,
)

PARTITIONS = {
    0: (0, 4),
    1: (4, 4),
    2: (8, 4),
    3: (12, 4),
    4: (0, 4),
    5: (4, 4),
    6: (0, 5),
    7: (5, 5),
    8: (10, 6),
}
GROUP_OF_LANE = {0: 0, 1: 0, 2: 0, 3: 0, 4: 1, 5: 1, 6: 2, 7: 2, 8: 2}
GROUP_SIZE = {0: 16, 1: 8, 2: 16}
ALL_ONES = (1 << 38) - 1
PAYLOAD_FIELDS = {
    name: width for name, width in REPLY_FIELD_WIDTHS.items() if name != "valid"
}


def cyc(*, submits=(), reply=None, ctx=LIVE_CTX, walk_ready=0, reset=0):
    return CycleInputs(
        submits=tuple(submits),
        reply=reply,
        ctx=ctx,
        walk_ready=walk_ready,
        reset=reset,
    )


def key_of(group: int, slot: int) -> int:
    return ((group + 1) << 34) | (slot << 10) | 0x55


def pattern_reply(bits: int):
    extra = {
        name: ((1 << width) - 1 if bits else 0)
        for name, width in PAYLOAD_FIELDS.items()
    }
    return make_reply(0, 0x123, extra=extra)


def full_checks():
    return [
        ("walk", "M-SEND-GROUP-LOWEST"),
        ("fill", "M-FILL-HIT-VECTOR"),
        ("fill_payload", "M-FILL-PAYLOAD"),
        ("fill_prefetch", "M-FILL-ATTRIB-PREFETCH"),
        ("fill_attrs", "M-FILL-ATTRIB-GPA"),
        ("hint_req", "M-HINT-REQ-ID", (0, 1, 2)),
        ("hint_resp", "M-HINT-RESP"),
        ("fast", "M-FASTHINT-VALID"),
    ]


@pytest.mark.scenario(
    "SC-SEND-ALLOC",
    "SC-SEND-ARB",
    "SC-FILL-MATCH",
    "SC-FILL-BROADCAST",
    "SC-FILL-HINT",
)
async def test_coverage_closure_slot_port_toggles_and_encoders(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()

    for phase, (mode, gpa, pf) in enumerate(((3, 1, 0), (0, 0, 1), (3, 1, 0))):
        for tick in range(6):
            requests = []
            for lane in range(9):
                base, size = PARTITIONS[lane]
                if tick < size:
                    slot = base + tick
                    group = GROUP_OF_LANE[lane]
                    key = (ALL_ONES ^ slot) if phase != 1 else slot
                    requests.append(submit(lane, key, mode, gpa, pf))
            await h.step(cyc(submits=requests), full_checks())
        for _ in range(60):
            _, exp = await h.step(cyc(walk_ready=1), full_checks())
            if exp.walk.valid == 0:
                break
        await h.reset()

    for bits in (0, 1, 0):
        await h.step(cyc(reply=pattern_reply(bits)), full_checks())
    await h.step(cyc(), full_checks())

    ctx_zero = CtxInput()
    ctx_all_ones = CtxInput(
        satp_asid=0xFFFF,
        vsatp_asid=0xFFFF,
        hgatp_vmid=0xFFFF,
    )
    await h.step(cyc(ctx=ctx_zero), full_checks())
    await h.step(cyc(ctx=ctx_all_ones), full_checks())
    await h.step(cyc(ctx=ctx_zero), full_checks())
    for event in (
        "sfence_valid",
        "satp_changed",
        "vsatp_changed",
        "hgatp_changed",
        "priv_virt_changed",
    ):
        await h.step(cyc(ctx=ctx_with(ctx_zero, **{event: 1})), full_checks())
        await h.step(cyc(ctx=ctx_zero), full_checks())
    await h.step(cyc(), full_checks())

    await h.reset()
    await h.step(
        cyc(submits=(submit(7, 0x2000000001, 0), submit(8, 0x2000000001, 0))),
        full_checks(),
    )
    await h.step(cyc(walk_ready=1), full_checks())

    await h.reset()
    for tick in range(6):
        requests = []
        for lane in range(9):
            base, size = PARTITIONS[lane]
            if tick < size:
                slot = base + tick
                group = GROUP_OF_LANE[lane]
                requests.append(
                    submit(
                        lane,
                        key_of(group, slot),
                        0,
                        slot & 1,
                        (slot >> 1) & 1,
                    )
                )
        await h.step(cyc(submits=requests), full_checks())

    for lane in range(9):
        group = GROUP_OF_LANE[lane]
        for slot in range(GROUP_SIZE[group]):
            await h.step(
                cyc(submits=(submit(lane, key_of(group, slot), 0),)),
                full_checks(),
            )

    for group in (0, 1, 2):
        for slot in range(GROUP_SIZE[group]):
            key = key_of(group, slot)
            reply = make_reply(
                0,
                key,
                s1_level=0,
                s1_asid=0,
                perm_g=1,
                valididx=0xFF,
            )
            await h.step(cyc(reply=reply), full_checks())
            await h.step(cyc(), full_checks())
            await h.step(cyc(), full_checks())

    prefix = 1 << 27
    key_a = prefix | 0x11
    key_b = prefix | 0x22
    await h.step(cyc(submits=(submit(0, key_a, 0),)), full_checks())
    await h.step(cyc(submits=(submit(0, key_b, 0),)), full_checks())
    multi_reply = make_reply(0, key_a, s1_level=3, perm_g=1)
    await h.step(cyc(reply=multi_reply), full_checks())
    await h.step(cyc(), full_checks())
    await h.step(cyc(), full_checks())
    await h.step(cyc(submits=(submit(0, key_a, 0),)), full_checks())
    await h.step(cyc(reply=multi_reply), full_checks())
    await h.step(cyc(), full_checks())
    await h.step(cyc(), full_checks())
