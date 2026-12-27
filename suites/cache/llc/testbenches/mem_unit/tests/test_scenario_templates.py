"""Real-DUT scenario cases for the active mem_unit verification scenarios.

Implemented scenarios in this module drive legal stimulus through the real
mem_unit DUT, compare independent expected values derived from the verification
spec via ``ut_check`` and settle their completion obligations.  Open
characterization scenarios still execute and compare against the independent
inferred model, but carry an explicit uncertain marker so they cannot be
mistaken for confirmed PASS results.
"""

from dataclasses import replace

import pytest

from suites.cache.llc.testbenches.mem_unit.env import (
    Task,
    build_alloc_s4_request,
    build_alloc_s6_request,
    build_rn_rxrsp_request,
    build_urgent_read_request,
)

DATA0 = 0xA5A55A5A123456789ABCDEF0F0E1D2C3
DATA1 = 0x0123456789ABCDEF0123456789ABCDEF
DATA2 = 0xDEADBEEFCAFEBABE0011223344556677
DATA3 = 0x0F1E2D3C4B5A69788776655443322110

S6_TXREQ_FIELDS = (
    "set",
    "bank",
    "tag",
    "size",
    "tgtID",
    "srcID",
    "txnID",
    "chiOpcode",
    "pCrdType",
    "expCompAck",
    "allowRetry",
    "order",
    "memAttr_allocate",
    "memAttr_cacheable",
    "memAttr_device",
    "memAttr_ewa",
    "snpAttr",
)
S4_TXREQ_PASSTHROUGH = (
    "set",
    "bank",
    "tag",
    "tgtID",
    "srcID",
    "txnID",
    "chiOpcode",
    "pCrdType",
)
S4_TXREQ_FORCED = {
    "size": 0x6,
    "expCompAck": 0,
    "allowRetry": 1,
    "order": 0,
    "memAttr_allocate": 0,
    "memAttr_cacheable": 0,
    "memAttr_device": 0,
    "memAttr_ewa": 0,
    "snpAttr": 0,
}
BYPASS0_FIELDS = ("valid", "txnID", "opcode", "data")
BYPASS1_FIELDS = ("valid", "txnID", "opcode", "dataID", "data")
URGENT_PASSTHROUGH = ("set", "bank", "tag", "tgtID", "srcID", "txnID", "pCrdType")
URGENT_FIXED = {
    "size": 0x6,
    "chiOpcode": 0x04,
    "expCompAck": 0,
    "allowRetry": 1,
    "order": 0,
    "memAttr_allocate": 0,
    "memAttr_cacheable": 0,
    "memAttr_device": 0,
    "memAttr_ewa": 0,
    "snpAttr": 0,
}


def _zero_slot():
    return {"valid": 0, "set": 0, "tag": 0, "opcode": 0, "reqID": 0, "w_datRsp": 0}


def _mem_info(slots):
    out = [_zero_slot() for _ in range(16)]
    for index, slot in slots.items():
        out[index] = dict(slot)
    return out


def _slot(task, *, valid=1, w_datRsp=1):
    return {
        "valid": valid,
        "set": task.set,
        "tag": task.tag,
        "opcode": task.chiOpcode,
        "reqID": task.reqID,
        "w_datRsp": w_datRsp,
    }


def _txreq_from_s6(task, *, valid=1):
    return {"valid": valid, **{name: getattr(task, name) for name in S6_TXREQ_FIELDS}}


def _txreq_from_s4(task, *, valid=1):
    out = {
        "valid": valid,
        **{name: getattr(task, name) for name in S4_TXREQ_PASSTHROUGH},
    }
    out.update(S4_TXREQ_FORCED)
    return out


def _zero_txreq():
    return {"valid": 0, **{name: 0 for name in S6_TXREQ_FIELDS}}


TXDAT_FIELDS = (
    "tgtID",
    "srcID",
    "txnID",
    "homeNID",
    "dbID",
    "resp",
    "fwdState",
    "data_0",
    "data_1",
)


def _zero_txdat():
    return {"valid": 0, **{name: 0 for name in TXDAT_FIELDS}}


def _txdat(task, *, txnID=None, data_0=0, data_1=0, valid=1):
    return {
        "valid": valid,
        "tgtID": task.tgtID,
        "srcID": task.srcID,
        "txnID": task.txnID if txnID is None else txnID,
        "homeNID": task.homeNID,
        "dbID": task.dbID,
        "resp": task.resp,
        "fwdState": task.fwdState,
        "data_0": data_0,
        "data_1": data_1,
    }


def _urgent_txreq(urgent_args, *, valid=1):
    out = {"valid": valid, **{name: urgent_args[name] for name in URGENT_PASSTHROUGH}}
    out.update(URGENT_FIXED)
    return out


def _zero_bypass():
    return {
        "bypass_data_0": {name: 0 for name in BYPASS0_FIELDS},
        "bypass_data_1": {name: 0 for name in BYPASS1_FIELDS},
    }


def _bypass_expected(txn_id, data_0, data_1, *, opcode=0x04):
    return {
        "bypass_data_0": {
            "valid": 1,
            "txnID": txn_id,
            "opcode": opcode,
            "data": data_0,
        },
        "bypass_data_1": {
            "valid": 1,
            "txnID": txn_id,
            "opcode": opcode,
            "dataID": 2,
            "data": data_1,
        },
    }


def _bypass_held(expected):
    held = {channel: dict(payload) for channel, payload in expected.items()}
    for payload in held.values():
        payload["valid"] = 0
    return held


def _bypass_actual(snapshot):
    return {
        "bypass_data_0": dict(snapshot.bypass_data_0),
        "bypass_data_1": dict(snapshot.bypass_data_1),
    }


def _urgent_args(*, set, tag, bank=1, txnID=0x155, tgtID=0x21, srcID=0x42, pCrdType=0x6):
    return dict(
        set=set,
        bank=bank,
        tag=tag,
        tgtID=tgtID,
        srcID=srcID,
        txnID=txnID,
        pCrdType=pCrdType,
    )


def _s6_task(*, set=0x100, tag=0x200, reqID=0x300, txnID=0x400, chiOpcode=0x01, **kw):
    return Task(
        set=set, tag=tag, reqID=reqID, txnID=txnID, chiOpcode=chiOpcode, **kw
    )


def _s4_task(*, set=0x100, tag=0x200, reqID=0x300, txnID=0x400, chiOpcode=0x01, **kw):
    return Task(
        set=set, tag=tag, reqID=reqID, txnID=txnID, chiOpcode=chiOpcode, **kw
    )


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-FULL")
async def test_alloc_full_rejects_new_s6_and_s4(mem_unit_env):
    """FC-ALLOC-FULL: full 16-slot buffer rejects further allocations."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)

    filled = {}
    for index in range(16):
        task = _s6_task(
            set=0x100 + index,
            tag=0x2000 + index,
            reqID=0x300 + index,
            txnID=0x400 + index,
            chiOpcode=0x01,
        )
        snap = await mem_unit_env.alloc_s6(
            task, data_0=DATA0 ^ index, data_1=DATA1 ^ index
        )
        filled[index] = task
        assert snap.valid_slots() == list(range(index + 1))

    full_mem = _mem_info({index: _slot(task) for index, task in filled.items()})
    full_snapshot = mem_unit_env.history[-1]
    mem_unit_env.check_mem_info("M-ALLOC-FULL-COUNT", full_mem, full_snapshot)
    count_before = {
        "valid_count": len(full_snapshot.valid_slots()),
        "reqIDs": sorted(slot.reqID for slot in full_snapshot.mem_info if slot.valid),
    }
    mem_unit_env.check(
        "M-ALLOC-FULL-COUNT",
        {"valid_count": 16, "reqIDs": sorted(t.reqID for t in filled.values())},
        count_before,
    )

    rejected_s6 = _s6_task(
        set=0x1FF, tag=0x2FFF, reqID=0x3FF, txnID=0x4FF, chiOpcode=0x1D
    )
    snap_s6 = await mem_unit_env.alloc_s6(rejected_s6, data_0=DATA2, data_1=DATA3)
    mem_unit_env.check_mem_info("M-ALLOC-FULL-S6", full_mem, snap_s6)

    rejected_s4 = _s4_task(
        set=0x1FE, tag=0x2FFE, reqID=0x3FE, txnID=0x4FE, chiOpcode=0x01
    )
    snap_s4 = await mem_unit_env.alloc_s4(
        rejected_s4, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0
    )
    mem_unit_env.check_mem_info("M-ALLOC-FULL-S4", full_mem, snap_s4)

    stable = await mem_unit_env.tick(cycles=2)
    mem_unit_env.check_mem_info("M-ALLOC-FULL-COUNT", full_mem, stable)
    assert len(mem_unit_env.outstanding) == 16
    assert [record.state for record in mem_unit_env.obligations[-2:]] == [
        "unaccepted",
        "unaccepted",
    ]

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-FREE-NEXT")
async def test_alloc_after_release_takes_freed_slot_next_cycle(mem_unit_env):
    """FC-ALLOC-FULL: a same-cycle freed slot is only allocatable next cycle."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)

    releasable = _s6_task(
        set=0x001, tag=0x010, reqID=0x011, txnID=0x012, chiOpcode=0x01
    )
    first = await mem_unit_env.alloc_s6(releasable, data_0=DATA0, data_1=DATA1)
    assert first.valid_slots() == [0]

    s4_slots = {}
    for offset in range(15):
        index = 1 + offset
        task = _s4_task(
            set=0x100 + offset,
            tag=0x200 + offset,
            reqID=0x300 + offset,
            txnID=0x400 + offset,
            chiOpcode=0x1D,
        )
        snap = await mem_unit_env.alloc_s4(
            task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0
        )
        s4_slots[index] = _slot(task, w_datRsp=0)
    assert snap.valid_slots() == list(range(16))
    assert len(mem_unit_env.outstanding) == 16

    pre = await mem_unit_env.tick()
    assert pre.txreq["valid"] == 1
    assert pre.txreq["txnID"] == releasable.txnID

    new_task = _s6_task(
        set=0x077, tag=0x088, reqID=0x099, txnID=0x0AA, chiOpcode=0x01
    )
    mem_unit_env.set_txreq_ready(1)
    results = await mem_unit_env.offer_together(
        [build_alloc_s6_request(new_task, data_0=DATA2, data_1=DATA3)]
    )
    same_cycle = results[0].snapshot
    released_only = _mem_info({0: _slot(releasable, valid=0), **s4_slots})
    mem_unit_env.check_mem_info("M-ALLOC-FREE-NEXT-NOSAME", released_only, same_cycle)
    assert same_cycle.valid_slots() == list(range(1, 16))
    assert mem_unit_env.obligations[-1].state == "unaccepted"

    mem_unit_env.set_txreq_ready(0)
    later = await mem_unit_env.alloc_s6(new_task, data_0=DATA2, data_1=DATA3)
    expected_later = _mem_info({0: _slot(new_task), **s4_slots})
    mem_unit_env.check_mem_info("M-ALLOC-FREE-NEXT-LATER", expected_later, later)
    assert later.valid_slots() == list(range(16))

    stable = await mem_unit_env.tick(cycles=2)
    mem_unit_env.check_mem_info("M-ALLOC-FREE-NEXT-LATER", expected_later, stable)
    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-ONLYONE")
async def test_alloc_only_one_free_slot_s6_wins_over_s4(mem_unit_env):
    """FC-ALLOC-FULL: s6 takes the only free slot, s4 is silently dropped."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)

    occupied = {}
    for index in range(15):
        task = _s4_task(
            set=0x100 + index,
            tag=0x200 + index,
            reqID=0x300 + index,
            txnID=0x400 + index,
            chiOpcode=0x1D,
        )
        snap = await mem_unit_env.alloc_s4(
            task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0
        )
        occupied[index] = _slot(task, w_datRsp=0)
    assert snap.valid_slots() == list(range(15))

    s6_task = _s6_task(
        set=0x1A1, tag=0x2B2, reqID=0x3C3, txnID=0x4D4, chiOpcode=0x01
    )
    s4_task = _s4_task(
        set=0x1E1, tag=0x2F2, reqID=0x3C4, txnID=0x4D5, chiOpcode=0x01
    )
    _, s4_result = await mem_unit_env.offer_together(
        [
            build_alloc_s6_request(s6_task, data_0=DATA0, data_1=DATA1),
            build_alloc_s4_request(
                s4_task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0
            ),
        ]
    )
    snap = s4_result.snapshot
    expected = _mem_info({**occupied, 15: _slot(s6_task)})
    mem_unit_env.check_mem_info("M-ALLOC-ONLYONE-S6", expected, snap)
    mem_unit_env.check(
        "M-ALLOC-ONLYONE-S4",
        {"valid_count": 16, "s4_reqID_present": False},
        {
            "valid_count": len(snap.valid_slots()),
            "s4_reqID_present": any(
                slot.reqID == s4_task.reqID for slot in snap.mem_info
            ),
        },
    )
    assert [record.state for record in mem_unit_env.obligations[-2:]] == [
        "accepted",
        "unaccepted",
    ]

    stable = await mem_unit_env.tick(cycles=2)
    mem_unit_env.check_mem_info("M-ALLOC-ONLYONE-S6", expected, stable)
    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-SIMUL")
async def test_alloc_simultaneous_s6_s4_distinct_slots(mem_unit_env):
    """FC-ALLOC-SIMUL: simultaneous s6 and s4 take two distinct lowest slots."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)

    s6_task = _s6_task(
        set=0x111, tag=0x222, reqID=0x333, txnID=0x444, chiOpcode=0x01
    )
    s4_task = _s4_task(
        set=0x555, tag=0x666, reqID=0x777, txnID=0x888, chiOpcode=0x01
    )
    r6, r4 = await mem_unit_env.offer_together(
        [
            build_alloc_s6_request(s6_task, data_0=DATA0, data_1=DATA1),
            build_alloc_s4_request(
                s4_task, s_issueDat=1, w_datRsp=0, w_dbid=1, w_comp=0
            ),
        ]
    )
    empty_snap = r6.snapshot
    mem_unit_env.check(
        "M-ALLOC-SIMUL-PAIR",
        {"valid_slots": [0, 1]},
        {"valid_slots": empty_snap.valid_slots()},
    )
    mem_unit_env.check(
        "M-ALLOC-SIMUL-FIELDS",
        {"slot0": _slot(s6_task), "slot1": _slot(s4_task, w_datRsp=0)},
        {
            "slot0": empty_snap.mem_info[0].as_dict(),
            "slot1": empty_snap.mem_info[1].as_dict(),
        },
    )

    # Hole pre-state: slots 0 and 2 occupied, slot 1 freed by a txreq handshake.
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    low = _s4_task(
        set=0x131, tag=0x232, reqID=0x333, txnID=0x434, chiOpcode=0x1D
    )
    middle = _s6_task(
        set=0x141, tag=0x242, reqID=0x343, txnID=0x444, chiOpcode=0x01
    )
    high = _s4_task(
        set=0x151, tag=0x252, reqID=0x353, txnID=0x454, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(low, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    await mem_unit_env.alloc_s6(middle, data_0=DATA0, data_1=DATA1)
    await mem_unit_env.alloc_s4(high, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    mem_unit_env.set_txreq_ready(1)
    released = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert released.payload == _txreq_from_s6(middle)
    assert released.post_snapshot.valid_slots() == [0, 2]
    mem_unit_env.set_txreq_ready(0)

    s6_hole = _s6_task(
        set=0x161, tag=0x262, reqID=0x363, txnID=0x464, chiOpcode=0x01
    )
    s4_hole = _s4_task(
        set=0x171, tag=0x272, reqID=0x373, txnID=0x474, chiOpcode=0x01
    )
    r6h, r4h = await mem_unit_env.offer_together(
        [
            build_alloc_s6_request(s6_hole, data_0=DATA2, data_1=DATA3),
            build_alloc_s4_request(
                s4_hole, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=1
            ),
        ]
    )
    hole_snap = r6h.snapshot
    mem_unit_env.check_mem_info(
        "M-ALLOC-SIMUL-HOLE",
        _mem_info(
            {
                0: _slot(low, w_datRsp=0),
                1: _slot(s6_hole),
                2: _slot(high, w_datRsp=0),
                3: _slot(s4_hole, w_datRsp=0),
            }
        ),
        hole_snap,
    )
    assert hole_snap.valid_slots() == [0, 1, 2, 3]

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-ISSUEREQ-NON1D")
async def test_state_issuereq_non1d_releases_on_txreq_handshake(mem_unit_env):
    """FC-STATE-ISSUEREQ: non-0x1D txreq handshake completes and releases."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    task = _s6_task(
        set=0x501, tag=0x511, reqID=0x521, txnID=0x531, chiOpcode=0x01
    )
    allocated = await mem_unit_env.alloc_s6(task, data_0=DATA0, data_1=DATA1)
    assert allocated.valid_slots() == [0]
    assert allocated.txreq["valid"] == 1
    assert allocated.txreq["txnID"] == task.txnID

    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert txreq_resp.payload == _txreq_from_s6(task)

    post = txreq_resp.post_snapshot
    mem_unit_env.check(
        "M-STATE-ISSUEREQ-NON1D",
        {
            "mem_info": _mem_info({0: _slot(task, valid=0)}),
            "valid_slots": [],
            "txdat": _zero_txdat(),
            "outstanding": 0,
        },
        {
            "mem_info": post.mem_info_dicts(),
            "valid_slots": post.valid_slots(),
            "txdat": dict(post.txdat),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    quiet = await mem_unit_env.tick(cycles=3)
    mem_unit_env.check(
        "M-STATE-ISSUEREQ-NON1D",
        {
            "mem_info": _mem_info({0: _slot(task, valid=0)}),
            "valid_slots": [],
            "txreq": _zero_txreq(),
            "txdat": _zero_txdat(),
        },
        {
            "mem_info": quiet.mem_info_dicts(),
            "valid_slots": quiet.valid_slots(),
            "txreq": dict(quiet.txreq),
            "txdat": dict(quiet.txdat),
        },
    )

    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-ISSUEREQ-URGENT")
async def test_state_issuereq_urgent_handshake_has_no_slot_side_effect(mem_unit_env):
    """FC-STATE-ISSUEREQ: urgentRead handshake does not advance buffered slot."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    buffered = _s4_task(
        set=0x5C1, tag=0x5D1, reqID=0x5E1, txnID=0x5F1, chiOpcode=0x1D
    )
    initial = await mem_unit_env.alloc_s4(
        buffered, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=1
    )
    assert initial.valid_slots() == [0]
    mem_unit_env.check(
        "M-STATE-ISSUEREQ-URGENT",
        {
            "mem_info": _mem_info({0: _slot(buffered)}),
            "txreq": _txreq_from_s4(buffered),
            "txdat": _zero_txdat(),
        },
        {
            "mem_info": initial.mem_info_dicts(),
            "txreq": dict(initial.txreq),
            "txdat": dict(initial.txdat),
        },
    )

    urgent = _urgent_args(set=0x5C2, tag=0x5D2, bank=buffered.bank, txnID=0x5F2)
    assert (urgent["set"], urgent["tag"]) != (buffered.set, buffered.tag)
    mem_unit_env.set_txreq_ready(1)
    accepted = await mem_unit_env.offer(build_urgent_read_request(**urgent))
    assert accepted.accepted is True
    assert accepted.acceptance_basis == "urgent-read-ready"
    assert accepted.snapshot.urgent_read_ready == 1
    mem_unit_env.check(
        "M-STATE-ISSUEREQ-URGENT",
        {
            "urgent_ready": 1,
            "txreq": _urgent_txreq(urgent),
            "mem_info": _mem_info({0: _slot(buffered)}),
            "txdat": _zero_txdat(),
        },
        {
            "urgent_ready": accepted.snapshot.urgent_read_ready,
            "txreq": dict(accepted.snapshot.txreq),
            "mem_info": accepted.snapshot.mem_info_dicts(),
            "txdat": dict(accepted.snapshot.txdat),
        },
    )

    mem_unit_env.set_txreq_ready(0)
    after_urgent = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-STATE-ISSUEREQ-URGENT",
        {
            "mem_info": _mem_info({0: _slot(buffered)}),
            "txreq": _txreq_from_s4(buffered),
            "txdat": _zero_txdat(),
            "outstanding": 1,
        },
        {
            "mem_info": after_urgent.mem_info_dicts(),
            "txreq": dict(after_urgent.txreq),
            "txdat": dict(after_urgent.txdat),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    expected_txdat = _txdat(buffered, data_0=0, data_1=0)
    mem_unit_env.set_txreq_ready(1)
    normal = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert normal.payload == _txreq_from_s4(buffered)
    post = normal.post_snapshot
    mem_unit_env.check(
        "M-STATE-ISSUEREQ-URGENT",
        {
            "txreq": _zero_txreq(),
            "txdat": expected_txdat,
            "mem_info": _mem_info({0: _slot(buffered)}),
            "outstanding": 1,
        },
        {
            "txreq": dict(post.txreq),
            "txdat": dict(post.txdat),
            "mem_info": post.mem_info_dicts(),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    mem_unit_env.set_txdat_ready(1)
    txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.set_txdat_ready(0)
    assert txdat_resp.payload == expected_txdat
    released = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-STATE-ISSUEREQ-URGENT",
        {
            "mem_info": _mem_info({0: _slot(buffered, valid=0)}),
            "valid_slots": [],
            "outstanding": 0,
        },
        {
            "mem_info": released.mem_info_dicts(),
            "valid_slots": released.valid_slots(),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-ISSUEDAT-TX")
async def test_state_issuedat_txdat_handshake_sets_and_releases(mem_unit_env):
    """FC-STATE-ISSUEDAT: txdat handshake sets s_issueDat and completes."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    ready_task = _s4_task(
        set=0x541, tag=0x551, reqID=0x561, txnID=0x571, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(
        ready_task, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=1
    )
    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert txreq_resp.payload == _txreq_from_s4(ready_task)

    pre_txdat = txreq_resp.post_snapshot
    expected_txdat = _txdat(ready_task, data_0=0, data_1=0)
    mem_unit_env.check(
        "M-STATE-ISSUEDAT-HS",
        {"txdat": expected_txdat, "valid_slots": [0]},
        {"txdat": dict(pre_txdat.txdat), "valid_slots": pre_txdat.valid_slots()},
    )
    hold = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-STATE-ISSUEDAT-HS",
        {"txdat": expected_txdat, "valid_slots": [0]},
        {"txdat": dict(hold.txdat), "valid_slots": hold.valid_slots()},
    )

    mem_unit_env.set_txdat_ready(1)
    txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.set_txdat_ready(0)
    assert txdat_resp.payload == expected_txdat
    post_txdat = txdat_resp.post_snapshot
    mem_unit_env.check(
        "M-STATE-ISSUEDAT-HS",
        {"txdat": _zero_txdat(), "valid_slots": [0]},
        {"txdat": dict(post_txdat.txdat), "valid_slots": post_txdat.valid_slots()},
    )

    released = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-STATE-ISSUEDAT-FREE",
        {
            "mem_info": _mem_info({0: _slot(ready_task, valid=0)}),
            "valid_slots": [],
            "outstanding": 0,
            "txdat": _zero_txdat(),
        },
        {
            "mem_info": released.mem_info_dicts(),
            "valid_slots": released.valid_slots(),
            "outstanding": len(mem_unit_env.outstanding),
            "txdat": dict(released.txdat),
        },
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    dwell_task = _s4_task(
        set=0x542, tag=0x552, reqID=0x562, txnID=0x572, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(
        dwell_task, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=0
    )
    mem_unit_env.set_txreq_ready(1)
    await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(1)
    await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.set_txdat_ready(0)
    held = await mem_unit_env.tick(cycles=2)
    mem_unit_env.check(
        "M-STATE-ISSUEDAT-HS",
        {"txdat": _zero_txdat(), "valid_slots": [0], "outstanding": 1},
        {
            "txdat": dict(held.txdat),
            "valid_slots": held.valid_slots(),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-ISSUEDAT-ALLOC")
async def test_state_issuedat_alloc_source_sets_initial_eligibility(mem_unit_env):
    """FC-STATE-ISSUEDAT: s4 keeps input s_issueDat; s6 clears it to 0."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    blocked = _s4_task(
        set=0x581, tag=0x591, reqID=0x5A1, txnID=0x5B1, chiOpcode=0x1D
    )
    eligible = _s4_task(
        set=0x582, tag=0x592, reqID=0x5A2, txnID=0x5B2, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(blocked, s_issueDat=1, w_datRsp=1, w_dbid=1, w_comp=1)
    snap = await mem_unit_env.alloc_s4(
        eligible, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=1
    )
    assert snap.valid_slots() == [0, 1]

    mem_unit_env.set_txreq_ready(1)
    first = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert first.payload == _txreq_from_s4(blocked)
    mem_unit_env.check(
        "M-STATE-ISSUEDAT-S4",
        {"txdat": _zero_txdat(), "valid_slots": [0, 1], "handshaken": blocked.txnID},
        {
            "txdat": dict(first.post_snapshot.txdat),
            "valid_slots": first.post_snapshot.valid_slots(),
            "handshaken": first.payload["txnID"],
        },
    )
    second = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert second.payload == _txreq_from_s4(eligible)
    mem_unit_env.check(
        "M-STATE-ISSUEDAT-S4",
        {"txdat": _txdat(eligible, data_0=0, data_1=0), "valid_slots": [1]},
        {
            "txdat": dict(second.post_snapshot.txdat),
            "valid_slots": second.post_snapshot.valid_slots(),
        },
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    previous = _s4_task(
        set=0x583, tag=0x593, reqID=0x5A3, txnID=0x5B3, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(
        previous, s_issueDat=1, w_datRsp=0, w_dbid=1, w_comp=1
    )
    err = await mem_unit_env.send_rn_rxdat(
        txnID=previous.reqID, resp=0x0, dataID=0, data=DATA2
    )
    assert err.valid_slots() == []

    fresh = _s6_task(
        set=0x584,
        tag=0x594,
        reqID=0x5A4,
        txnID=0x5B4,
        chiOpcode=0x1D,
        dbID=0x5C4,
    )
    fresh_alloc = await mem_unit_env.alloc_s6(fresh, data_0=DATA0, data_1=DATA1)
    assert fresh_alloc.valid_slots() == [0]

    mem_unit_env.set_txreq_ready(1)
    fresh_txreq = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert fresh_txreq.payload == _txreq_from_s6(fresh)
    assert fresh_txreq.post_snapshot.txdat["valid"] == 0

    sn = await mem_unit_env.send_sn_rxrsp(txnID=fresh.reqID, dbID=fresh.dbID, opcode=0x06)
    mem_unit_env.check(
        "M-STATE-ISSUEDAT-S6",
        {
            "txdat": _txdat(fresh, txnID=fresh.dbID, data_0=DATA0, data_1=DATA1),
            "valid_slots": [0],
        },
        {"txdat": dict(sn.txdat), "valid_slots": sn.valid_slots()},
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-WDATRSP-ALLOC")
async def test_state_wdatrsp_alloc_source_sets_initial_value(mem_unit_env):
    """FC-STATE-WDATRSP: allocation source initializes w_datRsp."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    s6_task = _s6_task(
        set=0x4C1, tag=0x4D1, reqID=0x4E1, txnID=0x4F1, chiOpcode=0x1D
    )
    s6_snap = await mem_unit_env.alloc_s6(s6_task, data_0=DATA0, data_1=DATA1)
    mem_unit_env.check(
        "M-STATE-WDATRSP-S6",
        {
            "mem_info": _mem_info({0: _slot(s6_task, w_datRsp=1)}),
            "txreq": _txreq_from_s6(s6_task),
            "txdat": _zero_txdat(),
        },
        {
            "mem_info": s6_snap.mem_info_dicts(),
            "txreq": dict(s6_snap.txreq),
            "txdat": dict(s6_snap.txdat),
        },
    )

    for w_dat_rsp in (0, 1):
        await mem_unit_env.reset()
        mem_unit_env.set_txreq_ready(0)
        mem_unit_env.set_txdat_ready(0)
        s4_task = _s4_task(
            set=0x4C2 + w_dat_rsp,
            tag=0x4D2 + w_dat_rsp,
            reqID=0x4E2 + w_dat_rsp,
            txnID=0x4F2 + w_dat_rsp,
            chiOpcode=0x1D,
        )
        snap = await mem_unit_env.alloc_s4(
            s4_task, s_issueDat=0, w_datRsp=w_dat_rsp, w_dbid=0, w_comp=0
        )
        mem_unit_env.check(
            "M-STATE-WDATRSP-S4",
            {
                "mem_info": _mem_info({0: _slot(s4_task, w_datRsp=w_dat_rsp)}),
                "txreq": (
                    _txreq_from_s4(s4_task) if w_dat_rsp else _zero_txreq()
                ),
                "txdat": _zero_txdat(),
            },
            {
                "mem_info": snap.mem_info_dicts(),
                "txreq": dict(snap.txreq),
                "txdat": dict(snap.txdat),
            },
        )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-WDATRSP-RNXDAT")
async def test_state_wdatrsp_set_only_when_both_beats_arrive(mem_unit_env):
    """FC-STATE-WDATRSP: rnRxdat beat set gates w_datRsp."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    task = _s4_task(
        set=0x531, tag=0x541, reqID=0x551, txnID=0x561, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)

    beat0 = await mem_unit_env.send_rn_rxdat(
        txnID=task.reqID, resp=0x4, dataID=0, data=DATA0
    )
    mem_unit_env.check(
        "M-STATE-WDATRSP-WAIT",
        {
            "mem_info": _mem_info({0: _slot(task, w_datRsp=0)}),
            "txreq": _zero_txreq(),
            "txdat": _zero_txdat(),
        },
        {
            "mem_info": beat0.mem_info_dicts(),
            "txreq": dict(beat0.txreq),
            "txdat": dict(beat0.txdat),
        },
    )

    duplicate = await mem_unit_env.send_rn_rxdat(
        txnID=task.reqID, resp=0x4, dataID=0, data=DATA2
    )
    mem_unit_env.check(
        "M-STATE-WDATRSP-DUP",
        {
            "mem_info": _mem_info({0: _slot(task, w_datRsp=0)}),
            "txreq": _zero_txreq(),
            "txdat": _zero_txdat(),
        },
        {
            "mem_info": duplicate.mem_info_dicts(),
            "txreq": dict(duplicate.txreq),
            "txdat": dict(duplicate.txdat),
        },
    )

    beat1 = await mem_unit_env.send_rn_rxdat(
        txnID=task.reqID, resp=0x4, dataID=2, data=DATA1
    )
    mem_unit_env.check(
        "M-STATE-WDATRSP-DONE",
        {
            "mem_info": _mem_info({0: _slot(task, w_datRsp=1)}),
            "txreq": _txreq_from_s4(task),
            "txdat": _zero_txdat(),
        },
        {
            "mem_info": beat1.mem_info_dicts(),
            "txreq": dict(beat1.txreq),
            "txdat": dict(beat1.txdat),
        },
    )

    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert txreq_resp.payload == _txreq_from_s4(task)

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-WDBID-SN")
async def test_state_wdbid_snrsp_opcode_mapping(mem_unit_env):
    """FC-STATE-WDBID: snRxrsp opcode updates w_dbid for matching 0x1D slot."""
    dbid = 0x9E5
    cases = (
        (0x05, "M-STATE-WDBID-05", True),
        (0x06, "M-STATE-WDBID-06", True),
        (0x04, "M-STATE-WDBID-04", False),
        (0x00, "M-STATE-WDBID-OTHER", False),
        (0x7F, "M-STATE-WDBID-OTHER", False),
    )
    for index, (opcode, cell, expect_txdat) in enumerate(cases):
        await mem_unit_env.reset()
        mem_unit_env.set_txreq_ready(0)
        mem_unit_env.set_txdat_ready(0)
        task = _s4_task(
            set=0x5A0 + index,
            tag=0x5B0 + index,
            reqID=0x5C0 + index,
            txnID=0x5D0 + index,
            chiOpcode=0x1D,
        )
        await mem_unit_env.alloc_s4(task, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0)
        mem_unit_env.set_txreq_ready(1)
        txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
        mem_unit_env.set_txreq_ready(0)
        assert txreq_resp.payload == _txreq_from_s4(task)
        assert txreq_resp.post_snapshot.txdat["valid"] == 0

        sn = await mem_unit_env.send_sn_rxrsp(txnID=task.reqID, dbID=dbid, opcode=opcode)
        expected_txdat = (
            _txdat(task, txnID=dbid, data_0=0, data_1=0)
            if expect_txdat
            else _zero_txdat()
        )
        expected_mem = _mem_info({0: _slot(task)})
        mem_unit_env.check(
            cell,
            {"txdat": expected_txdat, "mem_info": expected_mem},
            {"txdat": dict(sn.txdat), "mem_info": sn.mem_info_dicts()},
        )
        held = await mem_unit_env.tick(cycles=2)
        mem_unit_env.check(
            cell,
            {"txdat": expected_txdat, "mem_info": expected_mem},
            {"txdat": dict(held.txdat), "mem_info": held.mem_info_dicts()},
        )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-WDBID-ALLOC")
async def test_state_wdbid_alloc_source_sets_initial_value(mem_unit_env):
    """FC-STATE-WDBID: allocation source initializes w_dbid."""
    for w_dbid in (1, 0):
        await mem_unit_env.reset()
        mem_unit_env.set_txreq_ready(0)
        mem_unit_env.set_txdat_ready(0)
        task = _s4_task(
            set=0x611 + w_dbid,
            tag=0x621 + w_dbid,
            reqID=0x631 + w_dbid,
            txnID=0x641 + w_dbid,
            chiOpcode=0x1D,
        )
        await mem_unit_env.alloc_s4(
            task, s_issueDat=0, w_datRsp=1, w_dbid=w_dbid, w_comp=0
        )
        mem_unit_env.set_txreq_ready(1)
        txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
        mem_unit_env.set_txreq_ready(0)
        assert txreq_resp.payload == _txreq_from_s4(task)
        expected_txdat = (
            _txdat(task, data_0=0, data_1=0) if w_dbid else _zero_txdat()
        )
        mem_unit_env.check(
            "M-STATE-WDBID-S4",
            {"txdat": expected_txdat, "mem_info": _mem_info({0: _slot(task)})},
            {
                "txdat": dict(txreq_resp.post_snapshot.txdat),
                "mem_info": txreq_resp.post_snapshot.mem_info_dicts(),
            },
        )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    s6 = _s6_task(
        set=0x651, tag=0x661, reqID=0x671, txnID=0x681, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s6(s6, data_0=DATA0, data_1=DATA1)
    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert txreq_resp.payload == _txreq_from_s6(s6)
    mem_unit_env.check(
        "M-STATE-WDBID-S6",
        {"txdat": _zero_txdat(), "mem_info": _mem_info({0: _slot(s6)})},
        {
            "txdat": dict(txreq_resp.post_snapshot.txdat),
            "mem_info": txreq_resp.post_snapshot.mem_info_dicts(),
        },
    )
    sn = await mem_unit_env.send_sn_rxrsp(txnID=s6.reqID, dbID=0x9F5, opcode=0x05)
    mem_unit_env.check(
        "M-STATE-WDBID-S6",
        {"txdat": _txdat(s6, txnID=0x9F5, data_0=DATA0, data_1=DATA1)},
        {"txdat": dict(sn.txdat)},
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-WCOMP-SN")
async def test_state_wcomp_snrsp_opcode_mapping(mem_unit_env):
    """FC-STATE-WCOMP: snRxrsp opcode updates w_comp for matching 0x1D slot."""
    cases = (
        (0x05, "M-STATE-WCOMP-05", True),
        (0x04, "M-STATE-WCOMP-04", True),
        (0x06, "M-STATE-WCOMP-06", False),
        (0x00, "M-STATE-WCOMP-OTHER", False),
        (0x7F, "M-STATE-WCOMP-OTHER", False),
    )
    for index, (opcode, cell, releases) in enumerate(cases):
        await mem_unit_env.reset()
        mem_unit_env.set_txreq_ready(0)
        mem_unit_env.set_txdat_ready(0)
        task = _s4_task(
            set=0x5E0 + index,
            tag=0x5F0 + index,
            reqID=0x600 + index,
            txnID=0x610 + index,
            chiOpcode=0x1D,
        )
        await mem_unit_env.alloc_s4(task, s_issueDat=1, w_datRsp=1, w_dbid=1, w_comp=0)
        mem_unit_env.set_txreq_ready(1)
        txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
        mem_unit_env.set_txreq_ready(0)
        assert txreq_resp.payload == _txreq_from_s4(task)
        pre_sn = txreq_resp.post_snapshot
        mem_unit_env.check(
            cell,
            {"pre_sn_valid": [0], "pre_sn_txdat": _zero_txdat()},
            {
                "pre_sn_valid": pre_sn.valid_slots(),
                "pre_sn_txdat": dict(pre_sn.txdat),
            },
        )

        sn = await mem_unit_env.send_sn_rxrsp(
            txnID=task.reqID, dbID=0x9A5, opcode=opcode
        )
        after = await mem_unit_env.tick()
        if releases:
            mem_unit_env.check(
                cell,
                {
                    "sn_valid": [0],
                    "released_valid": [],
                    "released_mem": _mem_info({0: _slot(task, valid=0)}),
                    "released_outstanding": 0,
                },
                {
                    "sn_valid": sn.valid_slots(),
                    "released_valid": after.valid_slots(),
                    "released_mem": after.mem_info_dicts(),
                    "released_outstanding": len(mem_unit_env.outstanding),
                },
            )
        else:
            mem_unit_env.check(
                cell,
                {
                    "sn_valid": [0],
                    "held_valid": [0],
                    "held_txdat": _zero_txdat(),
                    "held_outstanding": 1,
                },
                {
                    "sn_valid": sn.valid_slots(),
                    "held_valid": after.valid_slots(),
                    "held_txdat": dict(after.txdat),
                    "held_outstanding": len(mem_unit_env.outstanding),
                },
            )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-WCOMP-ALLOC")
async def test_state_wcomp_alloc_source_sets_initial_value(mem_unit_env):
    """FC-STATE-WCOMP: allocation source initializes w_comp."""
    dbid = 0x9B5
    for w_comp in (1, 0):
        await mem_unit_env.reset()
        mem_unit_env.set_txreq_ready(0)
        mem_unit_env.set_txdat_ready(0)
        task = _s4_task(
            set=0x641 + w_comp,
            tag=0x651 + w_comp,
            reqID=0x661 + w_comp,
            txnID=0x671 + w_comp,
            chiOpcode=0x1D,
        )
        await mem_unit_env.alloc_s4(
            task, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=w_comp
        )
        mem_unit_env.set_txreq_ready(1)
        txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
        mem_unit_env.set_txreq_ready(0)
        assert txreq_resp.payload == _txreq_from_s4(task)

        sn = await mem_unit_env.send_sn_rxrsp(txnID=task.reqID, dbID=dbid, opcode=0x06)
        expected_txdat = _txdat(task, txnID=dbid, data_0=0, data_1=0)
        mem_unit_env.check(
            "M-STATE-WCOMP-S4",
            {"txdat": expected_txdat, "valid_slots": [0]},
            {"txdat": dict(sn.txdat), "valid_slots": sn.valid_slots()},
        )
        mem_unit_env.set_txdat_ready(1)
        txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
        mem_unit_env.set_txdat_ready(0)
        assert txdat_resp.payload == expected_txdat
        post = txdat_resp.post_snapshot
        after = await mem_unit_env.tick()
        if w_comp:
            mem_unit_env.check(
                "M-STATE-WCOMP-S4",
                {
                    "post_valid": [0],
                    "released_valid": [],
                    "released_outstanding": 0,
                },
                {
                    "post_valid": post.valid_slots(),
                    "released_valid": after.valid_slots(),
                    "released_outstanding": len(mem_unit_env.outstanding),
                },
            )
        else:
            mem_unit_env.check(
                "M-STATE-WCOMP-S4",
                {
                    "post_valid": [0],
                    "held_valid": [0],
                    "held_outstanding": 1,
                },
                {
                    "post_valid": post.valid_slots(),
                    "held_valid": after.valid_slots(),
                    "held_outstanding": len(mem_unit_env.outstanding),
                },
            )
            complete = await mem_unit_env.send_sn_rxrsp(
                txnID=task.reqID, dbID=dbid, opcode=0x04
            )
            freed = await mem_unit_env.tick()
            mem_unit_env.check(
                "M-STATE-WCOMP-S4",
                {
                    "completion_valid": [0],
                    "freed_valid": [],
                    "freed_outstanding": 0,
                },
                {
                    "completion_valid": complete.valid_slots(),
                    "freed_valid": freed.valid_slots(),
                    "freed_outstanding": len(mem_unit_env.outstanding),
                },
            )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    s6 = _s6_task(
        set=0x681, tag=0x691, reqID=0x6A1, txnID=0x6B1, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s6(s6, data_0=DATA0, data_1=DATA1)
    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert txreq_resp.payload == _txreq_from_s6(s6)
    sn = await mem_unit_env.send_sn_rxrsp(txnID=s6.reqID, dbID=dbid, opcode=0x06)
    expected_txdat = _txdat(s6, txnID=dbid, data_0=DATA0, data_1=DATA1)
    mem_unit_env.check(
        "M-STATE-WCOMP-S6",
        {"txdat": expected_txdat, "valid_slots": [0]},
        {"txdat": dict(sn.txdat), "valid_slots": sn.valid_slots()},
    )
    mem_unit_env.set_txdat_ready(1)
    txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.set_txdat_ready(0)
    assert txdat_resp.payload == expected_txdat
    held = await mem_unit_env.tick(cycles=2)
    mem_unit_env.check(
        "M-STATE-WCOMP-S6",
        {
            "post_valid": [0],
            "held_valid": [0],
            "held_txdat": _zero_txdat(),
            "held_outstanding": 1,
        },
        {
            "post_valid": txdat_resp.post_snapshot.valid_slots(),
            "held_valid": held.valid_slots(),
            "held_txdat": dict(held.txdat),
            "held_outstanding": len(mem_unit_env.outstanding),
        },
    )
    completion = await mem_unit_env.send_sn_rxrsp(
        txnID=s6.reqID, dbID=dbid, opcode=0x05
    )
    freed = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-STATE-WCOMP-S6",
        {
            "completion_valid": [0],
            "freed_valid": [],
            "freed_outstanding": 0,
        },
        {
            "completion_valid": completion.valid_slots(),
            "freed_valid": freed.valid_slots(),
            "freed_outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-FREE-0X1D-RNXRSP")
async def test_state_free_0x1d_rnrxrsp_matching_predicate(mem_unit_env):
    """FC-STATE-FREE-0X1D: rnRxrsp releases only matching ~w_datRsp 0x1D slot."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    match_task = _s4_task(
        set=0x601, tag=0x611, reqID=0x621, txnID=0x631, chiOpcode=0x1D
    )
    other_id = _s4_task(
        set=0x602, tag=0x612, reqID=0x622, txnID=0x632, chiOpcode=0x1D
    )
    ready_task = _s6_task(
        set=0x603, tag=0x613, reqID=0x623, txnID=0x633, chiOpcode=0x1D
    )
    non1d = _s4_task(
        set=0x604, tag=0x614, reqID=0x624, txnID=0x634, chiOpcode=0x01
    )
    await mem_unit_env.alloc_s4(match_task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    await mem_unit_env.alloc_s4(other_id, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    await mem_unit_env.alloc_s6(ready_task, data_0=DATA0, data_1=DATA1)
    snap = await mem_unit_env.alloc_s4(non1d, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    assert snap.valid_slots() == [0, 1, 2, 3]

    expected_four = _mem_info(
        {
            0: _slot(match_task, w_datRsp=0),
            1: _slot(other_id, w_datRsp=0),
            2: _slot(ready_task),
            3: _slot(non1d, w_datRsp=0),
        }
    )
    for txn_id in (other_id.reqID ^ 0x1F, ready_task.reqID, non1d.reqID):
        probe = await mem_unit_env.send_rn_rxrsp(txnID=txn_id)
        mem_unit_env.check(
            "M-FREE-0X1D-RNXRSP-NOMATCH",
            {"mem_info": expected_four, "valid_slots": [0, 1, 2, 3]},
            {"mem_info": probe.mem_info_dicts(), "valid_slots": probe.valid_slots()},
        )

    released = await mem_unit_env.send_rn_rxrsp(txnID=match_task.reqID)
    expected_after = _mem_info(
        {
            0: _slot(match_task, valid=0, w_datRsp=0),
            1: _slot(other_id, w_datRsp=0),
            2: _slot(ready_task),
            3: _slot(non1d, w_datRsp=0),
        }
    )
    mem_unit_env.check(
        "M-FREE-0X1D-RNXRSP",
        {"mem_info": expected_after, "valid_slots": [1, 2, 3], "outstanding": 3},
        {
            "mem_info": released.mem_info_dicts(),
            "valid_slots": released.valid_slots(),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )
    stable = await mem_unit_env.tick(cycles=2)
    mem_unit_env.check(
        "M-FREE-0X1D-RNXRSP-NOMATCH",
        {"mem_info": expected_after, "valid_slots": [1, 2, 3]},
        {"mem_info": stable.mem_info_dicts(), "valid_slots": stable.valid_slots()},
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    target = _s4_task(
        set=0x6D0, tag=0x6D1, reqID=0x6D2, txnID=0x6D3, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(target, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    filled = {0: _slot(target, w_datRsp=0)}
    for index in range(1, 16):
        task = _s4_task(
            set=0x600 + index,
            tag=0x610 + index,
            reqID=0x620 + index,
            txnID=0x630 + index,
            chiOpcode=0x1D,
        )
        await mem_unit_env.alloc_s4(task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
        filled[index] = _slot(task, w_datRsp=0)

    new_task = _s6_task(
        set=0x6F1, tag=0x6F2, reqID=0x6F3, txnID=0x6F4, chiOpcode=0x1D
    )
    results = await mem_unit_env.offer_together(
        [
            build_rn_rxrsp_request(txnID=target.reqID),
            build_alloc_s6_request(new_task, data_0=DATA2, data_1=DATA3),
        ]
    )
    same_cycle = results[0].snapshot
    expected_same = _mem_info({**filled, 0: _slot(target, valid=0, w_datRsp=0)})
    mem_unit_env.check(
        "M-FREE-0X1D-NOREALLOC",
        {
            "mem_info": expected_same,
            "valid_slots": list(range(1, 16)),
            "outstanding": 15,
        },
        {
            "mem_info": same_cycle.mem_info_dicts(),
            "valid_slots": same_cycle.valid_slots(),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    next_snap = await mem_unit_env.alloc_s6(new_task, data_0=DATA2, data_1=DATA3)
    expected_next = _mem_info({**filled, 0: _slot(new_task)})
    mem_unit_env.check(
        "M-FREE-0X1D-NOREALLOC",
        {"mem_info": expected_next, "valid_slots": list(range(16))},
        {
            "mem_info": next_snap.mem_info_dicts(),
            "valid_slots": next_snap.valid_slots(),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-FREE-0X1D-RNXDATERR")
async def test_state_free_0x1d_rnrxdat_error_releases_without_output(mem_unit_env):
    """FC-STATE-FREE-0X1D: rnRxdat resp[2]=0 error releases without output."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    task = _s4_task(
        set=0x631, tag=0x641, reqID=0x651, txnID=0x661, chiOpcode=0x1D
    )
    allocated = await mem_unit_env.alloc_s4(
        task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0
    )
    assert allocated.valid_slots() == [0]

    err = await mem_unit_env.send_rn_rxdat(
        txnID=task.reqID, resp=0x0, dataID=0, data=DATA2
    )
    mem_unit_env.check(
        "M-FREE-0X1D-RNXDATERR",
        {
            "mem_info": _mem_info({0: _slot(task, valid=0, w_datRsp=0)}),
            "valid_slots": [],
            "txreq": _zero_txreq(),
            "txdat": _zero_txdat(),
            "outstanding": 0,
        },
        {
            "mem_info": err.mem_info_dicts(),
            "valid_slots": err.valid_slots(),
            "txreq": dict(err.txreq),
            "txdat": dict(err.txdat),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )
    quiet = await mem_unit_env.tick(cycles=3)
    mem_unit_env.check(
        "M-FREE-0X1D-RNXDATERR",
        {
            "mem_info": _mem_info({0: _slot(task, valid=0, w_datRsp=0)}),
            "valid_slots": [],
            "txreq": _zero_txreq(),
            "txdat": _zero_txdat(),
        },
        {
            "mem_info": quiet.mem_info_dicts(),
            "valid_slots": quiet.valid_slots(),
            "txreq": dict(quiet.txreq),
            "txdat": dict(quiet.txdat),
        },
    )
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-TXREQ-URGENT-BYPASS")
async def test_txreq_urgent_bypass_routing_and_ready(mem_unit_env):
    """FC-TXREQ-URGENT: urgentRead bypass routes away from txreq."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    buffered = _s6_task(
        set=0x6A1, tag=0x6B1, reqID=0x6C1, txnID=0x6D1, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s6(buffered, data_0=DATA0, data_1=DATA1)
    buffered_mem = _mem_info({0: _slot(buffered)})
    urgent = _urgent_args(
        set=buffered.set, tag=buffered.tag, bank=buffered.bank ^ 0x2, txnID=0x6E1
    )
    urgency = build_urgent_read_request(**urgent)
    expected_bypass = _bypass_expected(urgent["txnID"], DATA0, DATA1)

    blocked = (await mem_unit_env.offer(urgency)).snapshot
    mem_unit_env.check(
        "M-TXREQ-URGENT-BYPASS-NOTXREQ",
        {
            "txreq": _txreq_from_s6(buffered),
            "bypass": expected_bypass,
            "mem_info": buffered_mem,
        },
        {
            "txreq": dict(blocked.txreq),
            "bypass": _bypass_actual(blocked),
            "mem_info": blocked.mem_info_dicts(),
        },
    )
    assert blocked.txreq["txnID"] != urgent["txnID"]
    mem_unit_env.check(
        "M-TXREQ-URGENT-BYPASS-READY",
        {
            "urgent_read_ready": 1,
            "txreq_ready": 0,
            "txreq": _txreq_from_s6(buffered),
        },
        {
            "urgent_read_ready": blocked.urgent_read_ready,
            "txreq_ready": blocked.inputs["txreq_ready"]["ready"],
            "txreq": dict(blocked.txreq),
        },
    )
    follow = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-TXREQ-URGENT-BYPASS-NOTXREQ",
        {
            "bypass": _bypass_held(expected_bypass),
            "txreq": _txreq_from_s6(buffered),
            "mem_info": buffered_mem,
        },
        {
            "bypass": _bypass_actual(follow),
            "txreq": dict(follow.txreq),
            "mem_info": follow.mem_info_dicts(),
        },
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    await mem_unit_env.alloc_s6(buffered, data_0=DATA0, data_1=DATA1)
    mem_unit_env.set_txreq_ready(1)
    handed = (await mem_unit_env.offer(urgency)).snapshot
    mem_unit_env.check(
        "M-TXREQ-URGENT-BYPASS-READY",
        {
            "urgent_read_ready": 1,
            "txreq_ready": 1,
            "txreq": _zero_txreq(),
            "mem_info": buffered_mem,
        },
        {
            "urgent_read_ready": handed.urgent_read_ready,
            "txreq_ready": handed.inputs["txreq_ready"]["ready"],
            "txreq": dict(handed.txreq),
            "mem_info": handed.mem_info_dicts(),
        },
    )
    mem_unit_env.set_txreq_ready(0)
    quiet = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-TXREQ-URGENT-BYPASS-NOTXREQ",
        {
            "bypass": _bypass_held(expected_bypass),
            "txreq": _zero_txreq(),
            "mem_info": buffered_mem,
        },
        {
            "bypass": _bypass_actual(quiet),
            "txreq": dict(quiet.txreq),
            "mem_info": quiet.mem_info_dicts(),
        },
    )

    for txreq_ready in (0, 1):
        await mem_unit_env.reset()
        mem_unit_env.set_txreq_ready(0)
        mem_unit_env.set_txdat_ready(0)
        await mem_unit_env.alloc_s6(buffered, data_0=DATA0, data_1=DATA1)
        s4_task = _s4_task(
            set=buffered.set,
            tag=buffered.tag,
            reqID=0x6C2 + txreq_ready,
            txnID=0x6D2 + txreq_ready,
            chiOpcode=0x04,
        )
        mem_unit_env.set_txreq_ready(txreq_ready)
        r4, _ = await mem_unit_env.offer_together(
            [
                build_alloc_s4_request(
                    s4_task, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
                ),
                urgency,
            ]
        )
        snap = r4.snapshot
        expected_txreq = (
            _zero_txreq() if txreq_ready else _txreq_from_s6(buffered)
        )
        mem_unit_env.check(
            "M-TXREQ-URGENT-BYPASS-S4",
            {
                "urgent_read_ready": 0,
                "bypass": _bypass_expected(s4_task.txnID, DATA0, DATA1),
                "mem_info": buffered_mem,
                "txreq": expected_txreq,
            },
            {
                "urgent_read_ready": snap.urgent_read_ready,
                "bypass": _bypass_actual(snap),
                "mem_info": snap.mem_info_dicts(),
                "txreq": dict(snap.txreq),
            },
        )
        assert snap.txreq["txnID"] != urgent["txnID"]
        assert snap.txreq["txnID"] != s4_task.txnID
        assert mem_unit_env.obligations[-2].state == "unaccepted"
        assert mem_unit_env.obligations[-1].channel == "urgent_read_req"
        after = await mem_unit_env.tick()
        mem_unit_env.check(
            "M-TXREQ-URGENT-BYPASS-S4",
            {
                "bypass": _bypass_held(
                    _bypass_expected(s4_task.txnID, DATA0, DATA1)
                ),
                "mem_info": buffered_mem,
                "txreq": expected_txreq,
            },
            {
                "bypass": _bypass_actual(after),
                "mem_info": after.mem_info_dicts(),
                "txreq": dict(after.txreq),
            },
        )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESP-SN-05")
async def test_resp_sn_05_sets_dbid_and_wcomp(mem_unit_env):
    """FC-RESP-SN: snRxrsp 0x05 sets w_dbid+w_comp and replaces txnID with dbID."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    task = _s6_task(
        set=0x811,
        tag=0x821,
        reqID=0x831,
        txnID=0x841,
        chiOpcode=0x1D,
        dbID=0x9A5,
    )
    allocated = await mem_unit_env.alloc_s6(task, data_0=DATA0, data_1=DATA1)
    assert allocated.valid_slots() == [0]

    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert txreq_resp.payload == _txreq_from_s6(task)
    assert txreq_resp.post_snapshot.valid_slots() == [0]

    control = await mem_unit_env.send_sn_rxrsp(
        txnID=task.reqID ^ 0x3, dbID=task.dbID, opcode=0x05
    )
    mem_unit_env.check(
        "M-RESP-SN-05-NOMATCH",
        {
            "mem_info": _mem_info({0: _slot(task)}),
            "txdat": _zero_txdat(),
            "outstanding": 1,
        },
        {
            "mem_info": control.mem_info_dicts(),
            "txdat": dict(control.txdat),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    matching = await mem_unit_env.send_sn_rxrsp(
        txnID=task.reqID, dbID=task.dbID, opcode=0x05
    )
    expected_txdat = _txdat(task, txnID=task.dbID, data_0=DATA0, data_1=DATA1)
    mem_unit_env.check(
        "M-RESP-SN-05-DBID",
        {"txdat": expected_txdat, "valid_slots": [0]},
        {"txdat": dict(matching.txdat), "valid_slots": matching.valid_slots()},
    )

    mem_unit_env.set_txdat_ready(1)
    txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.set_txdat_ready(0)
    assert txdat_resp.payload == expected_txdat
    assert txdat_resp.post_snapshot.valid_slots() == [0]
    released = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-RESP-SN-05-COMP",
        {
            "post_txdat_valid_slots": [0],
            "released_mem_info": _mem_info({0: _slot(task, valid=0)}),
            "released_outstanding": 0,
        },
        {
            "post_txdat_valid_slots": txdat_resp.post_snapshot.valid_slots(),
            "released_mem_info": released.mem_info_dicts(),
            "released_outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESP-SN-06")
async def test_resp_sn_06_sets_dbid_only(mem_unit_env):
    """FC-RESP-SN: snRxrsp 0x06 sets w_dbid but not w_comp; slot dwells."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    task = _s6_task(
        set=0x851,
        tag=0x861,
        reqID=0x871,
        txnID=0x881,
        chiOpcode=0x1D,
        dbID=0x9C5,
    )
    allocated = await mem_unit_env.alloc_s6(task, data_0=DATA0, data_1=DATA1)
    assert allocated.valid_slots() == [0]

    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert txreq_resp.payload == _txreq_from_s6(task)
    assert txreq_resp.post_snapshot.valid_slots() == [0]

    sn = await mem_unit_env.send_sn_rxrsp(txnID=task.reqID, dbID=task.dbID, opcode=0x06)
    expected_txdat = _txdat(task, txnID=task.dbID, data_0=DATA0, data_1=DATA1)
    mem_unit_env.check(
        "M-RESP-SN-06-DBID",
        {"txdat": expected_txdat, "valid_slots": [0]},
        {"txdat": dict(sn.txdat), "valid_slots": sn.valid_slots()},
    )

    mem_unit_env.set_txdat_ready(1)
    txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.set_txdat_ready(0)
    assert txdat_resp.payload == expected_txdat
    assert txdat_resp.post_snapshot.valid_slots() == [0]
    held = await mem_unit_env.tick(cycles=2)
    mem_unit_env.check(
        "M-RESP-SN-06-NOCOMP",
        {
            "post_txdat_valid_slots": [0],
            "held_valid_slots": [0],
            "held_txdat": _zero_txdat(),
            "held_outstanding": 1,
        },
        {
            "post_txdat_valid_slots": txdat_resp.post_snapshot.valid_slots(),
            "held_valid_slots": held.valid_slots(),
            "held_txdat": dict(held.txdat),
            "held_outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESP-SN-04")
async def test_resp_sn_04_sets_wcomp_only(mem_unit_env):
    """FC-RESP-SN: snRxrsp 0x04 only sets w_comp, preserving w_dbid/txnID."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    task = _s4_task(
        set=0x911,
        tag=0x921,
        reqID=0x931,
        txnID=0x941,
        chiOpcode=0x1D,
        dbID=0x9B5,
    )
    allocated = await mem_unit_env.alloc_s4(
        task, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=0
    )
    assert allocated.valid_slots() == [0]

    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert txreq_resp.payload == _txreq_from_s4(task)
    assert txreq_resp.post_snapshot.valid_slots() == [0]

    matching = await mem_unit_env.send_sn_rxrsp(
        txnID=task.reqID, dbID=task.dbID, opcode=0x04
    )
    expected_txdat = _txdat(task, txnID=task.txnID, data_0=0, data_1=0)
    mem_unit_env.check(
        "M-RESP-SN-04-COMP",
        {
            "txdat": expected_txdat,
            "valid_slots": [0],
            "txdat_txnID_is_dbID": False,
        },
        {
            "txdat": dict(matching.txdat),
            "valid_slots": matching.valid_slots(),
            "txdat_txnID_is_dbID": matching.txdat["txnID"] == task.dbID,
        },
    )

    mem_unit_env.set_txdat_ready(1)
    txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.set_txdat_ready(0)
    assert txdat_resp.payload == expected_txdat
    assert txdat_resp.post_snapshot.valid_slots() == [0]
    released = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-RESP-SN-04-COMP",
        {
            "txdat_txnID": task.txnID,
            "post_txdat_valid_slots": [0],
            "released_mem_info": _mem_info({0: _slot(task, valid=0)}),
            "released_outstanding": 0,
        },
        {
            "txdat_txnID": txdat_resp.payload["txnID"],
            "post_txdat_valid_slots": txdat_resp.post_snapshot.valid_slots(),
            "released_mem_info": released.mem_info_dicts(),
            "released_outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    control_task = _s4_task(
        set=0x912,
        tag=0x922,
        reqID=0x932,
        txnID=0x942,
        chiOpcode=0x1D,
        dbID=0x9B6,
    )
    control_alloc = await mem_unit_env.alloc_s4(
        control_task, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
    )
    assert control_alloc.valid_slots() == [0]

    mem_unit_env.set_txreq_ready(1)
    control_txreq = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert control_txreq.payload == _txreq_from_s4(control_task)
    assert control_txreq.post_snapshot.valid_slots() == [0]

    control = await mem_unit_env.send_sn_rxrsp(
        txnID=control_task.reqID, dbID=control_task.dbID, opcode=0x04
    )
    held = await mem_unit_env.tick(cycles=2)
    mem_unit_env.check(
        "M-RESP-SN-04-NODBID",
        {
            "after_004_txdat": _zero_txdat(),
            "after_004_valid_slots": [0],
            "held_txdat": _zero_txdat(),
            "held_valid_slots": [0],
            "held_outstanding": 1,
        },
        {
            "after_004_txdat": dict(control.txdat),
            "after_004_valid_slots": control.valid_slots(),
            "held_txdat": dict(held.txdat),
            "held_valid_slots": held.valid_slots(),
            "held_outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESP-SN-OTHER")
async def test_resp_sn_other_opcode_and_issuereq_scope(mem_unit_env):
    """FC-RESP-SN: other snRxrsp opcodes and s_issueReq=0 slots do nothing."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    task = _s6_task(
        set=0x891, tag=0x8A1, reqID=0x8B1, txnID=0x8C1, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s6(task, data_0=DATA0, data_1=DATA1)
    mem_unit_env.set_txreq_ready(1)
    await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)

    expected_mem = _mem_info({0: _slot(task)})
    for opcode in (0x00, 0x01, 0x7F):
        probe = await mem_unit_env.send_sn_rxrsp(
            txnID=task.reqID, dbID=0x9D5, opcode=opcode
        )
        mem_unit_env.check(
            "M-RESP-SN-OTHER",
            {
                "mem_info": expected_mem,
                "valid_slots": [0],
                "txdat": _zero_txdat(),
                "txreq": _zero_txreq(),
            },
            {
                "mem_info": probe.mem_info_dicts(),
                "valid_slots": probe.valid_slots(),
                "txdat": dict(probe.txdat),
                "txreq": dict(probe.txreq),
            },
        )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    no_req = _s4_task(
        set=0x892, tag=0x8A2, reqID=0x8B2, txnID=0x8C2, chiOpcode=0x1D
    )
    alloc = await mem_unit_env.alloc_s4(
        no_req, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=1
    )
    assert alloc.valid_slots() == [0]
    assert alloc.txdat["valid"] == 0

    probe = await mem_unit_env.send_sn_rxrsp(
        txnID=no_req.reqID, dbID=0x9D6, opcode=0x06
    )
    mem_unit_env.check(
        "M-RESP-SN-NEED-SISSUEREQ",
        {
            "mem_info": _mem_info({0: _slot(no_req)}),
            "valid_slots": [0],
            "txdat": _zero_txdat(),
        },
        {
            "mem_info": probe.mem_info_dicts(),
            "valid_slots": probe.valid_slots(),
            "txdat": dict(probe.txdat),
        },
    )

    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert txreq_resp.payload == _txreq_from_s4(no_req)
    mem_unit_env.check(
        "M-RESP-SN-NEED-SISSUEREQ",
        {"txdat": _txdat(no_req, txnID=no_req.txnID, data_0=0, data_1=0)},
        {"txdat": dict(txreq_resp.post_snapshot.txdat)},
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESP-RNXDAT-BEATS")
async def test_resp_rnrxdat_beat_mapping_and_txdat_data(mem_unit_env):
    """FC-RESP-RNXDAT: dataID[1] maps beats to data_0/data_1."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    task = _s4_task(set=0x411, tag=0x421, reqID=0x431, txnID=0x441, chiOpcode=0x1D)
    snap = await mem_unit_env.alloc_s4(task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    assert snap.valid_slots() == [0]

    beat0 = await mem_unit_env.send_rn_rxdat(txnID=task.reqID, resp=0x4, dataID=0, data=DATA0)
    mem_unit_env.check(
        "M-RESP-RNXDAT-BEAT0",
        _mem_info({0: _slot(task, w_datRsp=0)}),
        beat0.mem_info_dicts(),
    )
    urgent = _urgent_args(set=task.set, tag=task.tag, bank=task.bank, txnID=0x451)
    probe = (await mem_unit_env.offer(build_urgent_read_request(**urgent))).snapshot
    mem_unit_env.check(
        "M-RESP-RNXDAT-BEAT0",
        _bypass_expected(urgent["txnID"], DATA0, 0),
        _bypass_actual(probe),
    )

    beat1 = await mem_unit_env.send_rn_rxdat(txnID=task.reqID, resp=0x4, dataID=2, data=DATA1)
    mem_unit_env.check(
        "M-RESP-RNXDAT-BEAT1",
        _mem_info({0: _slot(task, w_datRsp=1)}),
        beat1.mem_info_dicts(),
    )
    assert beat1.mem_info[0].w_datRsp == 1

    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert txreq_resp.payload == _txreq_from_s4(task)
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.send_sn_rxrsp(txnID=task.reqID, dbID=0x555, opcode=0x05)

    mem_unit_env.set_txdat_ready(1)
    txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.check(
        "M-RESP-RNXDAT-DATA",
        {"data_0": DATA0, "data_1": DATA1},
        {
            "data_0": txdat_resp.payload["data_0"],
            "data_1": txdat_resp.payload["data_1"],
        },
    )
    mem_unit_env.set_txdat_ready(0)
    released = await mem_unit_env.tick()
    assert released.valid_slots() == []

    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESP-RNXDAT-ORDER")
async def test_resp_rnrxdat_out_of_order_and_duplicate_beats(mem_unit_env):
    """FC-RESP-RNXDAT: beat completeness is order-independent, duplicates fail."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    task = _s4_task(set=0x412, tag=0x422, reqID=0x432, txnID=0x442, chiOpcode=0x1D)
    await mem_unit_env.alloc_s4(task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)

    beat1 = await mem_unit_env.send_rn_rxdat(txnID=task.reqID, resp=0x4, dataID=2, data=DATA1)
    assert beat1.mem_info[0].w_datRsp == 0
    urgent = _urgent_args(set=task.set, tag=task.tag, bank=task.bank, txnID=0x452)
    probe = (await mem_unit_env.offer(build_urgent_read_request(**urgent))).snapshot
    beat0 = await mem_unit_env.send_rn_rxdat(txnID=task.reqID, resp=0x4, dataID=0, data=DATA0)
    mem_unit_env.check(
        "M-RESP-RNXDAT-REV",
        {
            "w_datRsp_after_beat1": 0,
            "w_datRsp_after_both": 1,
            "bypass_after_beat1": _bypass_expected(urgent["txnID"], 0, DATA1),
        },
        {
            "w_datRsp_after_beat1": beat1.mem_info[0].w_datRsp,
            "w_datRsp_after_both": beat0.mem_info[0].w_datRsp,
            "bypass_after_beat1": _bypass_actual(probe),
        },
    )

    mem_unit_env.set_txreq_ready(1)
    await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.send_sn_rxrsp(txnID=task.reqID, dbID=0x556, opcode=0x05)
    mem_unit_env.set_txdat_ready(1)
    txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.check(
        "M-RESP-RNXDAT-REV",
        {"data_0": DATA0, "data_1": DATA1},
        {
            "data_0": txdat_resp.payload["data_0"],
            "data_1": txdat_resp.payload["data_1"],
        },
    )
    mem_unit_env.set_txdat_ready(0)
    assert (await mem_unit_env.tick()).valid_slots() == []

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    dup = _s4_task(set=0x413, tag=0x423, reqID=0x433, txnID=0x443, chiOpcode=0x1D)
    await mem_unit_env.alloc_s4(dup, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    await mem_unit_env.send_rn_rxdat(txnID=dup.reqID, resp=0x4, dataID=0, data=DATA2)
    repeated = await mem_unit_env.send_rn_rxdat(txnID=dup.reqID, resp=0x4, dataID=0, data=DATA3)
    mem_unit_env.check(
        "M-RESP-RNXDAT-DUP",
        {"w_datRsp": 0, "mem_info": _mem_info({0: _slot(dup, w_datRsp=0)})},
        {
            "w_datRsp": repeated.mem_info[0].w_datRsp,
            "mem_info": repeated.mem_info_dicts(),
        },
    )
    other_beat = await mem_unit_env.send_rn_rxdat(
        txnID=dup.reqID, resp=0x4, dataID=2, data=DATA1
    )
    assert other_beat.mem_info[0].w_datRsp == 1
    mem_unit_env.set_txreq_ready(1)
    await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.send_sn_rxrsp(txnID=dup.reqID, dbID=0x557, opcode=0x05)
    mem_unit_env.set_txdat_ready(1)
    dup_txdat = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.check(
        "M-RESP-RNXDAT-DUP",
        {"w_datRsp_after_other_beat": 1, "data_0": DATA3, "data_1": DATA1},
        {
            "w_datRsp_after_other_beat": other_beat.mem_info[0].w_datRsp,
            "data_0": dup_txdat.payload["data_0"],
            "data_1": dup_txdat.payload["data_1"],
        },
    )
    mem_unit_env.set_txdat_ready(0)
    assert (await mem_unit_env.tick()).valid_slots() == []

    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESP-RNXDAT-ERR")
async def test_resp_rnrxdat_error_releases_without_update_or_output(mem_unit_env):
    """FC-RESP-RNXDAT: resp[2]=0 rnRxdat error releases without writing data."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    seed = _s6_task(set=0x510, tag=0x520, reqID=0x530, txnID=0x540, chiOpcode=0x01)
    seed_snap = await mem_unit_env.alloc_s6(seed, data_0=DATA0, data_1=DATA1)
    assert seed_snap.valid_slots() == [0]
    mem_unit_env.set_txreq_ready(1)
    released_seed = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert released_seed.payload == _txreq_from_s6(seed)
    assert released_seed.post_snapshot.valid_slots() == []
    mem_unit_env.set_txreq_ready(0)

    err_task = _s4_task(
        set=0x511, tag=0x521, reqID=0x531, txnID=0x541, chiOpcode=0x1D
    )
    assert (
        await mem_unit_env.alloc_s4(err_task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    ).valid_slots() == [0]
    err = await mem_unit_env.send_rn_rxdat(
        txnID=err_task.reqID, resp=0x0, dataID=0, data=DATA2
    )
    mem_unit_env.check(
        "M-RESP-RNXDAT-ERR",
        {
            "mem_info": _mem_info({0: _slot(err_task, valid=0, w_datRsp=0)}),
            "txreq_valid": 0,
            "txdat_valid": 0,
            "bypass_valid": [0, 0],
        },
        {
            "mem_info": err.mem_info_dicts(),
            "txreq_valid": err.txreq["valid"],
            "txdat_valid": err.txdat["valid"],
            "bypass_valid": [err.bypass_data_0["valid"], err.bypass_data_1["valid"]],
        },
    )
    stable = await mem_unit_env.tick(cycles=2)
    assert stable.valid_slots() == []
    assert stable.txreq["valid"] == 0
    assert stable.txdat["valid"] == 0

    probe_task = _s4_task(
        set=err_task.set, tag=err_task.tag, reqID=0x532, txnID=0x542, chiOpcode=0x1D
    )
    probe = await mem_unit_env.alloc_s4(
        probe_task, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
    )
    assert probe.valid_slots() == [0]
    urgent = _urgent_args(
        set=probe_task.set, tag=probe_task.tag, bank=probe_task.bank, txnID=0x552
    )
    observed = (await mem_unit_env.offer(build_urgent_read_request(**urgent))).snapshot
    mem_unit_env.check(
        "M-RESP-RNXDAT-ERR",
        _bypass_expected(urgent["txnID"], DATA0, DATA1),
        _bypass_actual(observed),
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESP-RNXDAT-NOMATCH")
async def test_resp_rnrxdat_nonmatching_predicates_have_no_effect(mem_unit_env):
    """FC-RESP-RNXDAT: rnRxdat only acts on matching 0x1D ~w_datRsp slot."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    task = _s4_task(set=0x611, tag=0x621, reqID=0x631, txnID=0x641, chiOpcode=0x1D)
    await mem_unit_env.alloc_s4(task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    expected_mem = _mem_info({0: _slot(task, w_datRsp=0)})
    for resp in (0x4, 0x0):
        snap = await mem_unit_env.send_rn_rxdat(
            txnID=task.reqID ^ 0x1, resp=resp, dataID=0, data=DATA2
        )
        mem_unit_env.check(
            "M-RESP-RNXDAT-NOMATCH",
            {"mem_info": expected_mem, "txreq_valid": 0, "txdat_valid": 0},
            {
                "mem_info": snap.mem_info_dicts(),
                "txreq_valid": snap.txreq["valid"],
                "txdat_valid": snap.txdat["valid"],
            },
        )

    await mem_unit_env.send_rn_rxdat(txnID=task.reqID, resp=0x4, dataID=0, data=DATA0)
    both = await mem_unit_env.send_rn_rxdat(txnID=task.reqID, resp=0x4, dataID=2, data=DATA1)
    assert both.mem_info[0].w_datRsp == 1
    mem_unit_env.set_txreq_ready(1)
    await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.send_sn_rxrsp(txnID=task.reqID, dbID=0x561, opcode=0x05)
    mem_unit_env.set_txdat_ready(1)
    txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.check(
        "M-RESP-RNXDAT-NOMATCH",
        {"data_0": DATA0, "data_1": DATA1},
        {
            "data_0": txdat_resp.payload["data_0"],
            "data_1": txdat_resp.payload["data_1"],
        },
    )
    mem_unit_env.set_txdat_ready(0)
    assert (await mem_unit_env.tick()).valid_slots() == []

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    non1d = _s4_task(set=0x612, tag=0x622, reqID=0x632, txnID=0x642, chiOpcode=0x01)
    await mem_unit_env.alloc_s4(non1d, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    expected_non1d = _mem_info({0: _slot(non1d, w_datRsp=0)})
    for resp in (0x4, 0x0):
        snap = await mem_unit_env.send_rn_rxdat(
            txnID=non1d.reqID, resp=resp, dataID=0, data=DATA2
        )
        mem_unit_env.check(
            "M-RESP-RNXDAT-NOMATCH",
            {"mem_info": expected_non1d, "txreq_valid": 0, "txdat_valid": 0},
            {
                "mem_info": snap.mem_info_dicts(),
                "txreq_valid": snap.txreq["valid"],
                "txdat_valid": snap.txdat["valid"],
            },
        )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    ready_task = _s6_task(
        set=0x613, tag=0x623, reqID=0x633, txnID=0x643, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s6(ready_task, data_0=DATA0, data_1=DATA1)
    expected_ready = _mem_info({0: _slot(ready_task)})
    for resp in (0x4, 0x0):
        snap = await mem_unit_env.send_rn_rxdat(
            txnID=ready_task.reqID, resp=resp, dataID=0, data=DATA2
        )
        mem_unit_env.check(
            "M-RESP-RNXDAT-NOMATCH",
            {"mem_info": expected_ready, "txreq_valid": 1, "txdat_valid": 0},
            {
                "mem_info": snap.mem_info_dicts(),
                "txreq_valid": snap.txreq["valid"],
                "txdat_valid": snap.txdat["valid"],
            },
        )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESP-RNXRSP")
async def test_resp_rnrxrsp_matching_predicate_and_controls(mem_unit_env):
    """FC-RESP-RNXRSP: rnRxrsp releases only matching ~w_datRsp 0x1D slot."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    match_task = _s4_task(
        set=0x701, tag=0x711, reqID=0x721, txnID=0x731, chiOpcode=0x1D
    )
    other_id = _s4_task(
        set=0x702, tag=0x712, reqID=0x722, txnID=0x732, chiOpcode=0x1D
    )
    ready_task = _s6_task(
        set=0x703, tag=0x713, reqID=0x723, txnID=0x733, chiOpcode=0x1D
    )
    non1d = _s4_task(set=0x704, tag=0x714, reqID=0x724, txnID=0x734, chiOpcode=0x01)

    await mem_unit_env.alloc_s4(match_task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    await mem_unit_env.alloc_s4(other_id, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    await mem_unit_env.alloc_s6(ready_task, data_0=DATA0, data_1=DATA1)
    snap = await mem_unit_env.alloc_s4(non1d, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    assert snap.valid_slots() == [0, 1, 2, 3]

    rsp = await mem_unit_env.send_rn_rxrsp(txnID=match_task.reqID)
    mem_unit_env.check(
        "M-RESP-RNXRSP-MATCH",
        _slot(match_task, valid=0, w_datRsp=0),
        rsp.mem_info_dicts()[0],
    )
    mem_unit_env.check(
        "M-RESP-RNXRSP-NOMATCH",
        [
            _slot(other_id, w_datRsp=0),
            _slot(ready_task),
            _slot(non1d, w_datRsp=0),
        ],
        rsp.mem_info_dicts()[1:4],
    )
    mem_unit_env.check(
        "M-RESP-RNXRSP-NOMATCH",
        {
            "other_slots": [_zero_slot() for _ in range(12)],
            "txreq_valid": 1,
            "txdat_valid": 0,
        },
        {
            "other_slots": rsp.mem_info_dicts()[4:],
            "txreq_valid": rsp.txreq["valid"],
            "txdat_valid": rsp.txdat["valid"],
        },
    )
    stable = await mem_unit_env.tick(cycles=2)
    mem_unit_env.check(
        "M-RESP-RNXRSP-NOMATCH",
        [
            _slot(match_task, valid=0, w_datRsp=0),
            _slot(other_id, w_datRsp=0),
            _slot(ready_task),
            _slot(non1d, w_datRsp=0),
        ],
        stable.mem_info_dicts()[:4],
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-BYPASS-UR-BUFFERED")
async def test_bypass_ur_buffered_conflict_output_and_controls(mem_unit_env):
    """FC-BYPASS-UR: urgentRead conflicts with a buffered 0x1D slot."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    buffered = _s6_task(
        set=0x321, tag=0x654, reqID=0x700, txnID=0x710, chiOpcode=0x1D, bank=0x1
    )
    buffered_mem = _mem_info({0: _slot(buffered)})
    snap = await mem_unit_env.alloc_s6(buffered, data_0=DATA0, data_1=DATA1)
    assert snap.valid_slots() == [0]

    urgent = _urgent_args(
        set=buffered.set, tag=buffered.tag, bank=buffered.bank ^ 0x3, txnID=0x755
    )
    urgent_req = build_urgent_read_request(**urgent)

    conflict = (await mem_unit_env.offer(urgent_req)).snapshot
    assert conflict.mem_info_dicts() == buffered_mem
    assert conflict.urgent_read_ready == 1
    assert conflict.txreq["valid"] == 1
    assert conflict.txreq["txnID"] != urgent["txnID"]

    mem_unit_env.check(
        "M-BYPASS-UR-FIELDS",
        _bypass_expected(urgent["txnID"], DATA0, DATA1),
        _bypass_actual(conflict),
    )
    mem_unit_env.check(
        "M-BYPASS-UR-B1DATAID",
        {"bypass_data_1_dataID": 2, "bypass_data_0_has_dataID": False},
        {
            "bypass_data_1_dataID": conflict.bypass_data_1["dataID"],
            "bypass_data_0_has_dataID": "dataID" in conflict.bypass_data_0,
        },
    )
    mem_unit_env.check(
        "M-BYPASS-UR-NOTXREQ",
        {"txreq": _txreq_from_s6(buffered)},
        {"txreq": dict(conflict.txreq)},
    )

    next_snap = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-BYPASS-UR-VALID",
        [{"bypass_valid": [1, 1]}, {"bypass_valid": [0, 0]}],
        [
            {
                "bypass_valid": [
                    conflict.bypass_data_0["valid"],
                    conflict.bypass_data_1["valid"],
                ]
            },
            {
                "bypass_valid": [
                    next_snap.bypass_data_0["valid"],
                    next_snap.bypass_data_1["valid"],
                ]
            },
        ],
    )
    assert next_snap.mem_info_dicts() == buffered_mem

    # Control: single-bit-different {tag,set} does not bypass; urgentRead is
    # still routed directly on txreq.
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    other = _s6_task(
        set=buffered.set ^ 0x1,
        tag=buffered.tag,
        reqID=0x701,
        txnID=0x711,
        chiOpcode=0x1D,
    )
    await mem_unit_env.alloc_s6(other, data_0=DATA2, data_1=DATA3)
    ctrl_blocked = (await mem_unit_env.offer(urgent_req)).snapshot
    mem_unit_env.check(
        "M-BYPASS-UR-NONCONFLICT",
        {
            "bypass_valid": [0, 0],
            "txreq": _urgent_txreq(urgent),
            "urgent_read_ready": 0,
        },
        {
            "bypass_valid": [
                ctrl_blocked.bypass_data_0["valid"],
                ctrl_blocked.bypass_data_1["valid"],
            ],
            "txreq": dict(ctrl_blocked.txreq),
            "urgent_read_ready": ctrl_blocked.urgent_read_ready,
        },
    )
    mem_unit_env.set_txreq_ready(1)
    ctrl_ready = (await mem_unit_env.offer(urgent_req)).snapshot
    mem_unit_env.check(
        "M-BYPASS-UR-NONCONFLICT",
        {
            "bypass_valid": [0, 0],
            "txreq": _urgent_txreq(urgent),
            "urgent_read_ready": 1,
        },
        {
            "bypass_valid": [
                ctrl_ready.bypass_data_0["valid"],
                ctrl_ready.bypass_data_1["valid"],
            ],
            "txreq": dict(ctrl_ready.txreq),
            "urgent_read_ready": ctrl_ready.urgent_read_ready,
        },
    )
    assert ctrl_ready.mem_info_dicts() == _mem_info({0: _slot(other)})

    # Control: a non-0x1D buffered slot with the same {tag,set} is not a
    # conflict either; urgentRead is routed directly on txreq.
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    non1d = _s6_task(
        set=buffered.set, tag=buffered.tag, reqID=0x702, txnID=0x712, chiOpcode=0x01
    )
    await mem_unit_env.alloc_s6(non1d, data_0=DATA2, data_1=DATA3)
    ctrl_non1d = (await mem_unit_env.offer(urgent_req)).snapshot
    mem_unit_env.check(
        "M-BYPASS-UR-NONCONFLICT",
        {
            "bypass_valid": [0, 0],
            "txreq": _urgent_txreq(urgent),
            "urgent_read_ready": 0,
        },
        {
            "bypass_valid": [
                ctrl_non1d.bypass_data_0["valid"],
                ctrl_non1d.bypass_data_1["valid"],
            ],
            "txreq": dict(ctrl_non1d.txreq),
            "urgent_read_ready": ctrl_non1d.urgent_read_ready,
        },
    )
    mem_unit_env.set_txreq_ready(1)
    ctrl_non1d_ready = (await mem_unit_env.offer(urgent_req)).snapshot
    mem_unit_env.check(
        "M-BYPASS-UR-NONCONFLICT",
        {
            "bypass_valid": [0, 0],
            "txreq": _urgent_txreq(urgent),
            "urgent_read_ready": 1,
        },
        {
            "bypass_valid": [
                ctrl_non1d_ready.bypass_data_0["valid"],
                ctrl_non1d_ready.bypass_data_1["valid"],
            ],
            "txreq": dict(ctrl_non1d_ready.txreq),
            "urgent_read_ready": ctrl_non1d_ready.urgent_read_ready,
        },
    )

    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-BYPASS-UR-LOWEST")
async def test_bypass_ur_multiple_conflicts_pick_lowest_slot(mem_unit_env):
    """FC-BYPASS-UR: multiple conflicting slots use the lowest-numbered slot."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    key_set, key_tag = 0x321, 0x654

    low = _s6_task(
        set=key_set, tag=key_tag, reqID=0x800, txnID=0x810, chiOpcode=0x1D
    )
    high = _s6_task(
        set=key_set, tag=key_tag, reqID=0x801, txnID=0x811, chiOpcode=0x1D, bank=0x2
    )
    await mem_unit_env.alloc_s6(low, data_0=DATA0, data_1=DATA1)
    snap = await mem_unit_env.alloc_s6(high, data_0=DATA2, data_1=DATA3)
    buffered_mem = _mem_info({0: _slot(low), 1: _slot(high)})
    assert snap.mem_info_dicts() == buffered_mem

    urgent = _urgent_args(set=key_set, tag=key_tag, bank=0x3, txnID=0x820)
    urgency = build_urgent_read_request(**urgent)
    conflict = (await mem_unit_env.offer(urgency)).snapshot
    mem_unit_env.check(
        "M-BYPASS-UR-LOWEST",
        _bypass_expected(urgent["txnID"], DATA0, DATA1),
        _bypass_actual(conflict),
    )
    assert conflict.mem_info_dicts() == buffered_mem
    follow = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-BYPASS-UR-LOWEST",
        _bypass_held(_bypass_expected(urgent["txnID"], DATA0, DATA1)),
        _bypass_actual(follow),
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    filler = _s4_task(
        set=0x111, tag=0x222, reqID=0x830, txnID=0x840, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(filler, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    mid = _s6_task(
        set=key_set, tag=key_tag, reqID=0x831, txnID=0x841, chiOpcode=0x1D
    )
    top = _s6_task(
        set=key_set, tag=key_tag, reqID=0x832, txnID=0x842, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s6(mid, data_0=DATA0, data_1=DATA1)
    await mem_unit_env.alloc_s6(top, data_0=DATA2, data_1=DATA3)
    await mem_unit_env.send_rn_rxrsp(txnID=filler.reqID)
    last_data_0 = DATA1 ^ 0xFFFF
    last_data_1 = DATA0 ^ 0xFFFF
    low_last = _s6_task(
        set=key_set, tag=key_tag, reqID=0x833, txnID=0x843, chiOpcode=0x1D
    )
    built = await mem_unit_env.alloc_s6(low_last, data_0=last_data_0, data_1=last_data_1)
    assert built.valid_slots() == [0, 1, 2]
    conflict2 = (await mem_unit_env.offer(urgency)).snapshot
    mem_unit_env.check(
        "M-BYPASS-UR-LOWEST",
        _bypass_expected(urgent["txnID"], last_data_0, last_data_1),
        _bypass_actual(conflict2),
    )
    assert conflict2.mem_info_dicts() == _mem_info(
        {0: _slot(low_last), 1: _slot(mid), 2: _slot(top)}
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    non1d = _s6_task(
        set=key_set, tag=key_tag, reqID=0x850, txnID=0x860, chiOpcode=0x01
    )
    await mem_unit_env.alloc_s6(non1d, data_0=DATA0, data_1=DATA1)
    control = (await mem_unit_env.offer(urgency)).snapshot
    mem_unit_env.check(
        "M-BYPASS-UR-NON1D",
        {
            "bypass": _zero_bypass(),
            "txreq": _urgent_txreq(urgent),
            "mem_info": _mem_info({0: _slot(non1d)}),
        },
        {
            "bypass": _bypass_actual(control),
            "txreq": dict(control.txreq),
            "mem_info": control.mem_info_dicts(),
        },
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.alloc_s6(non1d, data_0=DATA0, data_1=DATA1)
    real = _s6_task(
        set=key_set, tag=key_tag, reqID=0x851, txnID=0x861, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s6(real, data_0=DATA2, data_1=DATA3)
    mixed = (await mem_unit_env.offer(urgency)).snapshot
    mem_unit_env.check(
        "M-BYPASS-UR-NON1D",
        _bypass_expected(urgent["txnID"], DATA2, DATA3),
        _bypass_actual(mixed),
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-BYPASS-UR-S6")
async def test_bypass_ur_same_cycle_s6_conflict_without_free_slot(mem_unit_env):
    """FC-BYPASS-UR: same-cycle s6 0x1D conflict bypasses even when full."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    key_set, key_tag = 0x331, 0x664
    s6_task = _s6_task(
        set=key_set, tag=key_tag, reqID=0x870, txnID=0x880, chiOpcode=0x1D
    )
    urgent = _urgent_args(set=key_set, tag=key_tag, bank=0x2, txnID=0x890)
    urgency = build_urgent_read_request(**urgent)

    r6, _ = await mem_unit_env.offer_together(
        [build_alloc_s6_request(s6_task, data_0=DATA0, data_1=DATA1), urgency]
    )
    snap = r6.snapshot
    mem_unit_env.check(
        "M-BYPASS-UR-S6",
        {
            "bypass": _bypass_expected(urgent["txnID"], DATA0, DATA1),
            "mem_info": _mem_info({0: _slot(s6_task)}),
            "urgent_read_ready": 1,
        },
        {
            "bypass": _bypass_actual(snap),
            "mem_info": snap.mem_info_dicts(),
            "urgent_read_ready": snap.urgent_read_ready,
        },
    )
    assert snap.valid_slots() == [0]
    follow = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-BYPASS-UR-S6",
        _bypass_held(_bypass_expected(urgent["txnID"], DATA0, DATA1)),
        _bypass_actual(follow),
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    filled = {}
    for index in range(16):
        task = _s6_task(
            set=0x300 + index,
            tag=0x4000 + index,
            reqID=0x500 + index,
            txnID=0x600 + index,
            chiOpcode=0x01,
        )
        snap = await mem_unit_env.alloc_s6(task, data_0=DATA0 ^ index, data_1=DATA1 ^ index)
        filled[index] = task
    assert snap.valid_slots() == list(range(16))
    full_mem = _mem_info({index: _slot(task) for index, task in filled.items()})

    s6_full = _s6_task(
        set=key_set, tag=key_tag, reqID=0x871, txnID=0x881, chiOpcode=0x1D
    )
    r6f, _ = await mem_unit_env.offer_together(
        [build_alloc_s6_request(s6_full, data_0=DATA2, data_1=DATA3), urgency]
    )
    full_snap = r6f.snapshot
    mem_unit_env.check(
        "M-BYPASS-UR-S6-FULL",
        {
            "bypass": _bypass_expected(urgent["txnID"], DATA2, DATA3),
            "mem_info": full_mem,
            "urgent_read_ready": 1,
        },
        {
            "bypass": _bypass_actual(full_snap),
            "mem_info": full_snap.mem_info_dicts(),
            "urgent_read_ready": full_snap.urgent_read_ready,
        },
    )
    assert mem_unit_env.obligations[-2].state == "unaccepted"
    assert mem_unit_env.obligations[-1].channel == "urgent_read_req"

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-BYPASS-UR-S4PRIO")
async def test_bypass_ur_s4_priority_over_urgent(mem_unit_env):
    """FC-BYPASS-UR: s4 bypass priority over urgentRead bypass."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    key_set, key_tag = 0x341, 0x674
    slot0 = _s6_task(
        set=key_set, tag=key_tag, reqID=0x8A0, txnID=0x8B0, chiOpcode=0x1D
    )
    slot1 = _s6_task(
        set=key_set, tag=key_tag, reqID=0x8A1, txnID=0x8B1, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s6(slot0, data_0=DATA0, data_1=DATA1)
    await mem_unit_env.alloc_s6(slot1, data_0=DATA2, data_1=DATA3)
    buffered_mem = _mem_info({0: _slot(slot0), 1: _slot(slot1)})

    urgent = _urgent_args(set=key_set, tag=key_tag, bank=0x1, txnID=0x8C0)
    s4_task = _s4_task(
        set=key_set, tag=key_tag, reqID=0x8C1, txnID=0x8C2, chiOpcode=0x04
    )
    r4, _ = await mem_unit_env.offer_together(
        [
            build_alloc_s4_request(
                s4_task, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
            ),
            build_urgent_read_request(**urgent),
        ]
    )
    snap = r4.snapshot
    mem_unit_env.check(
        "M-BYPASS-UR-S4PRIO",
        {
            "bypass": _bypass_expected(s4_task.txnID, DATA0, DATA1),
            "urgent_read_ready": 0,
            "mem_info": buffered_mem,
            "txreq": _txreq_from_s6(slot1),
        },
        {
            "bypass": _bypass_actual(snap),
            "urgent_read_ready": snap.urgent_read_ready,
            "mem_info": snap.mem_info_dicts(),
            "txreq": dict(snap.txreq),
        },
    )
    assert snap.txreq["txnID"] != urgent["txnID"]
    assert snap.txreq["txnID"] != s4_task.txnID
    assert not any(slot.reqID == s4_task.reqID for slot in snap.mem_info)

    follow = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-BYPASS-UR-S4PRIO",
        {
            "bypass": _bypass_held(_bypass_expected(s4_task.txnID, DATA0, DATA1)),
            "mem_info": buffered_mem,
            "txreq": _txreq_from_s6(slot0),
        },
        {
            "bypass": _bypass_actual(follow),
            "mem_info": follow.mem_info_dicts(),
            "txreq": dict(follow.txreq),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-BYPASS-S4-BUFFERED")
async def test_bypass_s4_buffered_conflict_and_no_conflict_control(mem_unit_env):
    """FC-BYPASS-S4: s4 0x04 conflicts with buffered 0x1D slots."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)

    slot0 = _s6_task(
        set=0x210, tag=0x320, reqID=0x430, txnID=0x540, chiOpcode=0x1D
    )
    slot1 = _s6_task(
        set=0x210, tag=0x320, reqID=0x431, txnID=0x541, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s6(slot0, data_0=DATA0, data_1=DATA1)
    before = await mem_unit_env.alloc_s6(slot1, data_0=DATA2, data_1=DATA3)
    assert before.valid_slots() == [0, 1]
    buffered_mem = _mem_info({0: _slot(slot0), 1: _slot(slot1)})

    s4_task = _s4_task(
        set=0x210, tag=0x320, reqID=0x432, txnID=0x542, chiOpcode=0x04
    )
    s4_req = build_alloc_s4_request(
        s4_task, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
    )
    conflict = (await mem_unit_env.offer(s4_req)).snapshot
    mem_unit_env.check_mem_info("M-BYPASS-S4-NOALLOC", buffered_mem, conflict)
    assert not any(slot.reqID == s4_task.reqID for slot in conflict.mem_info)
    assert mem_unit_env.obligations[-1].state == "unaccepted"

    next_snap = await mem_unit_env.tick()
    held = _bypass_expected(s4_task.txnID, DATA0, DATA1)
    for channel in ("bypass_data_0", "bypass_data_1"):
        held[channel]["valid"] = 0
    mem_unit_env.check(
        "M-BYPASS-S4-DATA",
        [_bypass_expected(s4_task.txnID, DATA0, DATA1), held],
        [_bypass_actual(conflict), _bypass_actual(next_snap)],
    )
    assert next_snap.mem_info_dicts() == buffered_mem

    # Control: a buffered slot with the same {tag,set} but non-0x1D opcode is
    # not a conflict; s4 allocates normally with no bypass.
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    non1d = _s4_task(
        set=s4_task.set, tag=s4_task.tag, reqID=0x511, txnID=0x611, chiOpcode=0x01
    )
    snap = await mem_unit_env.alloc_s4(
        non1d, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0
    )
    assert snap.valid_slots() == [0]
    control = (await mem_unit_env.offer(s4_req)).snapshot
    expected_control = _mem_info(
        {0: _slot(non1d, w_datRsp=0), 1: _slot(s4_task, w_datRsp=1)}
    )
    mem_unit_env.check(
        "M-BYPASS-S4-NOCONFLICT",
        {"bypass_valid": [0, 0], "mem_info": expected_control},
        {
            "bypass_valid": [
                control.bypass_data_0["valid"],
                control.bypass_data_1["valid"],
            ],
            "mem_info": control.mem_info_dicts(),
        },
    )
    assert control.valid_slots() == [0, 1]
    stable = await mem_unit_env.tick(cycles=2)
    mem_unit_env.check(
        "M-BYPASS-S4-NOCONFLICT",
        {"bypass_valid": [0, 0], "mem_info": expected_control},
        {
            "bypass_valid": [
                stable.bypass_data_0["valid"],
                stable.bypass_data_1["valid"],
            ],
            "mem_info": stable.mem_info_dicts(),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-BYPASS-S4-S6")
async def test_bypass_s4_same_cycle_s6_conflict_without_free_slot(mem_unit_env):
    """FC-BYPASS-S4: same-cycle s6 0x1D conflict bypasses s4 even when full."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    key_set, key_tag = 0x2B0, 0x3C0

    s6_task = _s6_task(
        set=key_set, tag=key_tag, reqID=0x610, txnID=0x620, chiOpcode=0x1D
    )
    s4_task = _s4_task(
        set=key_set, tag=key_tag, reqID=0x611, txnID=0x621, chiOpcode=0x04
    )
    r6, r4 = await mem_unit_env.offer_together(
        [
            build_alloc_s6_request(s6_task, data_0=DATA0, data_1=DATA1),
            build_alloc_s4_request(
                s4_task, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
            ),
        ]
    )
    empty_snap = r6.snapshot
    mem_unit_env.check(
        "M-BYPASS-S4-S6",
        {
            "bypass": _bypass_expected(s4_task.txnID, DATA0, DATA1),
            "mem_info": _mem_info({0: _slot(s6_task)}),
            "s4_allocated": False,
        },
        {
            "bypass": _bypass_actual(empty_snap),
            "mem_info": empty_snap.mem_info_dicts(),
            "s4_allocated": any(
                slot.reqID == s4_task.reqID for slot in empty_snap.mem_info
            ),
        },
    )
    assert empty_snap.valid_slots() == [0]

    # Full buffer: no buffered conflict with the new key, so the bypass may
    # only come from the same-cycle s6 input, independent of canAlloc_s6.
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    filled = {}
    for index in range(16):
        task = _s6_task(
            set=0x300 + index,
            tag=0x4000 + index,
            reqID=0x500 + index,
            txnID=0x600 + index,
            chiOpcode=0x01,
        )
        snap = await mem_unit_env.alloc_s6(task, data_0=DATA0 ^ index, data_1=DATA1 ^ index)
        filled[index] = task
    assert snap.valid_slots() == list(range(16))
    full_mem = _mem_info({index: _slot(task) for index, task in filled.items()})

    s6_full = _s6_task(
        set=0xEEE, tag=0xFFFFF, reqID=0x6F1, txnID=0x6F2, chiOpcode=0x1D
    )
    s4_full = _s4_task(
        set=0xEEE, tag=0xFFFFF, reqID=0x6F3, txnID=0x6F4, chiOpcode=0x04
    )
    f6, f4 = await mem_unit_env.offer_together(
        [
            build_alloc_s6_request(s6_full, data_0=DATA2, data_1=DATA3),
            build_alloc_s4_request(
                s4_full, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
            ),
        ]
    )
    full_snap = f6.snapshot
    mem_unit_env.check(
        "M-BYPASS-S4-S6-FULL",
        {
            "bypass": _bypass_expected(s4_full.txnID, DATA2, DATA3),
            "mem_info": full_mem,
            "new_slot": False,
        },
        {
            "bypass": _bypass_actual(full_snap),
            "mem_info": full_snap.mem_info_dicts(),
            "new_slot": any(
                slot.reqID in (s6_full.reqID, s4_full.reqID)
                for slot in full_snap.mem_info
            ),
        },
    )
    assert full_snap.valid_slots() == list(range(16))
    assert [record.state for record in mem_unit_env.obligations[-2:]] == [
        "unaccepted",
        "unaccepted",
    ]

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-BYPASS-ADDR")
async def test_bypass_conflict_key_is_tag_and_set_only(mem_unit_env):
    """FC-BYPASS-S4: inferred conflict key is {tag,set} only (R4 pending)."""
    buf_task = _s6_task(
        set=0x1234,
        tag=0x5ABCD,
        reqID=0x710,
        txnID=0x720,
        chiOpcode=0x1D,
        bank=0x1,
        off=0x11,
        size=0x3,
    )

    # urgentRead: same {tag,set}, different bank -> still a conflict.
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    snap = await mem_unit_env.alloc_s6(buf_task, data_0=DATA0, data_1=DATA1)
    assert snap.valid_slots() == [0]
    urgent = _urgent_args(
        set=buf_task.set, tag=buf_task.tag, bank=buf_task.bank ^ 0x3, txnID=0x730
    )
    urgent_snap = (await mem_unit_env.offer(build_urgent_read_request(**urgent))).snapshot
    assert urgent_snap.urgent_read_ready == 1
    mem_unit_env.check(
        "M-BYPASS-ADDR-SAME-SETDIFFBANK",
        _bypass_expected(urgent["txnID"], DATA0, DATA1),
        _bypass_actual(urgent_snap),
    )

    # s4 0x04: same {tag,set}, different bank and off -> still a conflict.
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.alloc_s6(buf_task, data_0=DATA0, data_1=DATA1)
    s4_same_key = _s4_task(
        set=buf_task.set,
        tag=buf_task.tag,
        reqID=0x711,
        txnID=0x721,
        chiOpcode=0x04,
        bank=buf_task.bank ^ 0x1,
        off=buf_task.off ^ 0x20,
    )
    s4_snap = (
        await mem_unit_env.offer(
            build_alloc_s4_request(
                s4_same_key, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
            )
        )
    ).snapshot
    mem_unit_env.check(
        "M-BYPASS-ADDR-SAME-SETDIFFBANK",
        {
            "bypass": _bypass_expected(s4_same_key.txnID, DATA0, DATA1),
            "mem_info": _mem_info({0: _slot(buf_task)}),
        },
        {
            "bypass": _bypass_actual(s4_snap),
            "mem_info": s4_snap.mem_info_dicts(),
        },
    )

    # Controls: a single-bit-different {tag,set} is not a conflict.
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.alloc_s6(buf_task, data_0=DATA0, data_1=DATA1)
    urgent_diff = _urgent_args(
        set=buf_task.set ^ 0x1, tag=buf_task.tag, bank=buf_task.bank, txnID=0x731
    )
    diff_urgent_snap = (
        await mem_unit_env.offer(build_urgent_read_request(**urgent_diff))
    ).snapshot
    mem_unit_env.check(
        "M-BYPASS-ADDR-SAME-SETDIFFBANK",
        {"bypass": _zero_bypass(), "txreq": _urgent_txreq(urgent_diff)},
        {
            "bypass": _bypass_actual(diff_urgent_snap),
            "txreq": dict(diff_urgent_snap.txreq),
        },
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.alloc_s6(buf_task, data_0=DATA0, data_1=DATA1)
    s4_diff = _s4_task(
        set=buf_task.set ^ 0x1,
        tag=buf_task.tag,
        reqID=0x712,
        txnID=0x722,
        chiOpcode=0x04,
    )
    diff_s4_snap = (
        await mem_unit_env.offer(
            build_alloc_s4_request(
                s4_diff, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
            )
        )
    ).snapshot
    mem_unit_env.check(
        "M-BYPASS-ADDR-SAME-SETDIFFBANK",
        {
            "bypass": _zero_bypass(),
            "mem_info": _mem_info(
                {0: _slot(buf_task), 1: _slot(s4_diff, w_datRsp=1)}
            ),
        },
        {
            "bypass": _bypass_actual(diff_s4_snap),
            "mem_info": diff_s4_snap.mem_info_dicts(),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-MEMINFO")
async def test_meminfo_reflects_state_and_leaves_untouched_slots_stable(mem_unit_env):
    """FC-MEMINFO: memInfo tracks alloc/state/free; untouched slots stay."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    first = _s6_task(set=0x111, tag=0x211, reqID=0x311, txnID=0x411, chiOpcode=0x01)
    second = _s4_task(set=0x112, tag=0x212, reqID=0x312, txnID=0x412, chiOpcode=0x04)
    await mem_unit_env.alloc_s6(first, data_0=DATA0, data_1=DATA1)
    snap = await mem_unit_env.alloc_s4(second, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    expected_two = _mem_info({0: _slot(first), 1: _slot(second, w_datRsp=0)})
    mem_unit_env.check_mem_info("M-MEMINFO-ALLOC", expected_two, snap)
    mem_unit_env.check(
        "M-MEMINFO-UNCHANGED",
        {"untouched": [_zero_slot() for _ in range(14)], "slot0": _slot(first)},
        {
            "untouched": [slot.as_dict() for slot in snap.mem_info[2:]],
            "slot0": snap.mem_info[0].as_dict(),
        },
    )

    third = _s4_task(set=0x113, tag=0x213, reqID=0x313, txnID=0x413, chiOpcode=0x1D)
    await mem_unit_env.alloc_s4(third, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    beat0 = await mem_unit_env.send_rn_rxdat(txnID=third.reqID, resp=0x4, dataID=0, data=DATA0)
    mem_unit_env.check_mem_info(
        "M-MEMINFO-STATE",
        _mem_info(
            {
                0: _slot(first),
                1: _slot(second, w_datRsp=0),
                2: _slot(third, w_datRsp=0),
            }
        ),
        beat0,
    )
    beat1 = await mem_unit_env.send_rn_rxdat(txnID=third.reqID, resp=0x4, dataID=2, data=DATA1)
    mem_unit_env.check_mem_info(
        "M-MEMINFO-STATE",
        _mem_info(
            {
                0: _slot(first),
                1: _slot(second, w_datRsp=0),
                2: _slot(third, w_datRsp=1),
            }
        ),
        beat1,
    )
    mem_unit_env.check(
        "M-MEMINFO-UNCHANGED",
        {"untouched": [_zero_slot() for _ in range(13)], "slot0": _slot(first)},
        {
            "untouched": [slot.as_dict() for slot in beat1.mem_info[3:]],
            "slot0": beat1.mem_info[0].as_dict(),
        },
    )

    mem_unit_env.set_txreq_ready(1)
    released = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert released.payload == _txreq_from_s6(first)
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.check_mem_info(
        "M-MEMINFO-FREE",
        _mem_info(
            {
                0: _slot(first, valid=0),
                1: _slot(second, w_datRsp=0),
                2: _slot(third, w_datRsp=1),
            }
        ),
        released.post_snapshot,
    )
    mem_unit_env.check(
        "M-MEMINFO-UNCHANGED",
        {
            "untouched": [_zero_slot() for _ in range(13)],
            "slot1": _slot(second, w_datRsp=0),
            "slot2": _slot(third, w_datRsp=1),
        },
        {
            "untouched": [
                slot.as_dict() for slot in released.post_snapshot.mem_info[3:]
            ],
            "slot1": released.post_snapshot.mem_info[1].as_dict(),
            "slot2": released.post_snapshot.mem_info[2].as_dict(),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESET")
async def test_reset_clears_state_and_restarts_both_arbiters(mem_unit_env):
    """FC-RESET: reset clears slots/bypass/arbiters and reallocation restarts."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    # Slot 0: build residual data and beat_valids=0b01 through s4 (data kept).
    seed = _s6_task(set=0x780, tag=0x790, reqID=0x7A0, txnID=0x7B0, chiOpcode=0x01)
    await mem_unit_env.alloc_s6(seed, data_0=DATA0, data_1=DATA1)
    mem_unit_env.set_txreq_ready(1)
    released_seed = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert released_seed.payload == _txreq_from_s6(seed)
    mem_unit_env.set_txreq_ready(0)
    probe0 = _s4_task(
        set=0x781, tag=0x791, reqID=0x7A1, txnID=0x7B1, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(probe0, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    await mem_unit_env.send_rn_rxdat(txnID=probe0.reqID, resp=0x4, dataID=0, data=DATA2)

    # Slot 1: txdat-active 0x1D slot (txreq handshake then snRxrsp 0x06);
    # slot 2: txreq-active 0x1D candidate.
    a_task = _s6_task(
        set=0x7A2, tag=0x7B2, reqID=0x7C2, txnID=0x7D2, chiOpcode=0x1D
    )
    b_task = _s6_task(
        set=0x7A3, tag=0x7B3, reqID=0x7C3, txnID=0x7D3, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s6(a_task, data_0=DATA3, data_1=DATA0)
    await mem_unit_env.alloc_s6(b_task, data_0=DATA1, data_1=DATA2)
    mem_unit_env.set_txreq_ready(1)
    first_req = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert first_req.payload == _txreq_from_s6(a_task)
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.send_sn_rxrsp(txnID=a_task.reqID, dbID=0x777, opcode=0x06)

    # Drive a bypass conflict so txreq, txdat and bypass are active on the
    # cycle immediately before reset asserts.
    urgent = _urgent_args(
        set=a_task.set, tag=a_task.tag, bank=a_task.bank, txnID=0x7E0
    )
    active = (await mem_unit_env.offer(build_urgent_read_request(**urgent))).snapshot
    assert active.txreq["valid"] == 1 and active.txreq["txnID"] == b_task.txnID
    assert active.txdat["valid"] == 1 and active.txdat["txnID"] == 0x777
    assert active.bypass_data_0["valid"] == 1
    assert active.bypass_data_1["valid"] == 1

    base = len(mem_unit_env.history)
    cleared = await mem_unit_env.reset()
    assert len(mem_unit_env.history) == base + 3
    during_first = mem_unit_env.history[base]
    during_second = mem_unit_env.history[base + 1]
    assert mem_unit_env.history[base + 2] == cleared
    zero_outputs = {
        "txreq": _zero_txreq(),
        "txdat": _zero_txdat(),
        "bypass_data_0": {name: 0 for name in BYPASS0_FIELDS},
        "bypass_data_1": {name: 0 for name in BYPASS1_FIELDS},
        "urgent_read_ready": 0,
    }
    for snap in (during_first, during_second, cleared):
        mem_unit_env.check(
            "M-RESET-CLEAR",
            {
                "mem_info": _mem_info({}),
                "bypass_data_0": zero_outputs["bypass_data_0"],
                "bypass_data_1": zero_outputs["bypass_data_1"],
            },
            {
                "mem_info": snap.mem_info_dicts(),
                "bypass_data_0": dict(snap.bypass_data_0),
                "bypass_data_1": dict(snap.bypass_data_1),
            },
        )
        mem_unit_env.check(
            "M-RESET-OUTPUTS",
            zero_outputs,
            {
                "txreq": dict(snap.txreq),
                "txdat": dict(snap.txdat),
                "bypass_data_0": dict(snap.bypass_data_0),
                "bypass_data_1": dict(snap.bypass_data_1),
                "urgent_read_ready": int(snap.urgent_read_ready),
            },
        )

    # Reallocation after reset: slot 0 previously held data_0=DATA2,
    # data_1=DATA1 and beat_valids=0b01; both must be cleared by reset.
    probe_after = _s4_task(
        set=0x7A4, tag=0x7B4, reqID=0x7C4, txnID=0x7D4, chiOpcode=0x1D
    )
    after_alloc = await mem_unit_env.alloc_s4(
        probe_after, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0
    )
    mem_unit_env.check_mem_info(
        "M-RESET-REALLOC",
        _mem_info({0: _slot(probe_after, w_datRsp=0)}),
        after_alloc,
    )
    one_beat = await mem_unit_env.send_rn_rxdat(
        txnID=probe_after.reqID, resp=0x4, dataID=2, data=DATA3
    )
    mem_unit_env.check(
        "M-RESET-CLEAR",
        {
            "w_datRsp_after_only_beat1": 0,
            "mem_info": _mem_info({0: _slot(probe_after, w_datRsp=0)}),
        },
        {
            "w_datRsp_after_only_beat1": one_beat.mem_info[0].w_datRsp,
            "mem_info": one_beat.mem_info_dicts(),
        },
    )
    urgent_probe = _urgent_args(
        set=probe_after.set,
        tag=probe_after.tag,
        bank=probe_after.bank,
        txnID=0x7E1,
    )
    bypass_probe = (
        await mem_unit_env.offer(build_urgent_read_request(**urgent_probe))
    ).snapshot
    mem_unit_env.check(
        "M-RESET-CLEAR",
        _bypass_expected(urgent_probe["txnID"], 0, DATA3),
        _bypass_actual(bypass_probe),
    )
    both = await mem_unit_env.send_rn_rxdat(
        txnID=probe_after.reqID, resp=0x4, dataID=0, data=DATA2
    )
    assert both.mem_info[0].w_datRsp == 1

    # txreq arbitration restarts from the lowest slot after reset and rotates.
    cand1 = _s6_task(
        set=0x7A5, tag=0x7B5, reqID=0x7C5, txnID=0x7D5, chiOpcode=0x1D
    )
    after_cand1 = await mem_unit_env.alloc_s6(cand1, data_0=DATA0, data_1=DATA1)
    mem_unit_env.check_txreq(
        "M-RESET-ARB", _txreq_from_s4(probe_after), after_cand1
    )
    tick1 = await mem_unit_env.tick()
    mem_unit_env.check_txreq("M-RESET-ARB", _txreq_from_s6(cand1), tick1)
    tick2 = await mem_unit_env.tick()
    mem_unit_env.check_txreq("M-RESET-ARB", _txreq_from_s4(probe_after), tick2)

    mem_unit_env.set_txreq_ready(1)
    req1 = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert req1.payload == _txreq_from_s4(probe_after)
    req2 = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert req2.payload == _txreq_from_s6(cand1)
    mem_unit_env.set_txreq_ready(0)

    # txdat arbitration also restarts from the lowest slot after reset.
    await mem_unit_env.send_sn_rxrsp(txnID=probe_after.reqID, dbID=0x110, opcode=0x06)
    second_ready = await mem_unit_env.send_sn_rxrsp(
        txnID=cand1.reqID, dbID=0x220, opcode=0x06
    )
    mem_unit_env.check(
        "M-RESET-ARB",
        {"txdat": {"valid": 1, "txnID": 0x110, "data_0": DATA2, "data_1": DATA3}},
        {
            "txdat": {
                "valid": second_ready.txdat["valid"],
                "txnID": second_ready.txdat["txnID"],
                "data_0": second_ready.txdat["data_0"],
                "data_1": second_ready.txdat["data_1"],
            }
        },
    )
    mem_unit_env.set_txdat_ready(1)
    tx0 = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.check(
        "M-RESET-ARB",
        {"txnID": 0x110, "data_0": DATA2, "data_1": DATA3},
        {
            "txnID": tx0.payload["txnID"],
            "data_0": tx0.payload["data_0"],
            "data_1": tx0.payload["data_1"],
        },
    )
    tx1 = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.check(
        "M-RESET-ARB",
        {"txnID": 0x220, "data_0": DATA0, "data_1": DATA1},
        {
            "txnID": tx1.payload["txnID"],
            "data_0": tx1.payload["data_0"],
            "data_1": tx1.payload["data_1"],
        },
    )
    mem_unit_env.set_txdat_ready(0)

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESET")
async def test_reset_async_clear_and_arbiter_history_reset(mem_unit_env):
    """FC-RESET: reset clears between edges and discards prior RR history."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    old0 = _s4_task(
        set=0x7F1, tag=0x801, reqID=0x811, txnID=0x821, chiOpcode=0x1D
    )
    old1 = _s4_task(
        set=0x7F2, tag=0x802, reqID=0x812, txnID=0x822, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(old0, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=1)
    await mem_unit_env.alloc_s4(old1, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)

    # Advance both arbiters to slot 0 so stale history is distinguishable from
    # the reset initial state once slots 0 and 1 are candidates again.
    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert txreq_resp.payload == _txreq_from_s4(old0)

    mem_unit_env.set_txdat_ready(1)
    txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.set_txdat_ready(0)
    assert txdat_resp.payload == _txdat(old0, data_0=0, data_1=0)

    # Assert reset between rising edges and sample before the next edge.  A
    # synchronous-reset implementation would still expose the old state here.
    mem_unit_env.reset_pin.Set(1)
    between_edges = await mem_unit_env.sample_drive_window()
    mem_unit_env.check(
        "M-RESET-CLEAR",
        {
            "mem_info": _mem_info({}),
            "bypass": _zero_bypass(),
        },
        {
            "mem_info": between_edges.mem_info_dicts(),
            "bypass": _bypass_actual(between_edges),
        },
    )
    mem_unit_env.check(
        "M-RESET-OUTPUTS",
        {
            "txreq": _zero_txreq(),
            "txdat": _zero_txdat(),
            "bypass": _zero_bypass(),
            "urgent_read_ready": 0,
        },
        {
            "txreq": dict(between_edges.txreq),
            "txdat": dict(between_edges.txdat),
            "bypass": _bypass_actual(between_edges),
            "urgent_read_ready": int(between_edges.urgent_read_ready),
        },
    )

    cleared = await mem_unit_env.reset(cycles=2)
    assert cleared.valid_slots() == []

    new0 = _s6_task(
        set=0x8A1, tag=0x8B1, reqID=0x8C1, txnID=0x8D1, chiOpcode=0x1D
    )
    new1 = _s4_task(
        set=0x8A2, tag=0x8B2, reqID=0x8C2, txnID=0x8D2, chiOpcode=0x1D
    )
    r6, _ = await mem_unit_env.offer_together(
        [
            build_alloc_s6_request(new0, data_0=DATA0, data_1=DATA1),
            build_alloc_s4_request(
                new1, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
            ),
        ]
    )
    mem_unit_env.check_txreq("M-RESET-ARB", _txreq_from_s6(new0), r6.snapshot)

    mem_unit_env.set_txreq_ready(1)
    first = await mem_unit_env.receive("txreq", timeout_cycles=4)
    second = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert first.payload == _txreq_from_s6(new0)
    assert second.payload == _txreq_from_s4(new1)

    dbid0 = 0x901
    dbid1 = 0x902
    await mem_unit_env.send_sn_rxrsp(txnID=new1.reqID, dbID=dbid1, opcode=0x06)
    ready = await mem_unit_env.send_sn_rxrsp(txnID=new0.reqID, dbID=dbid0, opcode=0x06)
    mem_unit_env.check_txdat(
        "M-RESET-ARB",
        _txdat(new0, txnID=dbid0, data_0=DATA0, data_1=DATA1),
        ready,
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-FREE-0X1D-5COND")
async def test_state_free_0x1d_arb_gone_and_partial_controls(mem_unit_env):
    """FC-STATE-FREE-0X1D: released slot leaves arbitration; partial stays valid."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    done = _s6_task(
        set=0x1B1, tag=0x1C1, reqID=0x1D1, txnID=0x1E1, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s6(done, data_0=DATA0, data_1=DATA1)
    mem_unit_env.set_txreq_ready(1)
    await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.send_sn_rxrsp(txnID=done.reqID, dbID=0x1F1, opcode=0x05)
    mem_unit_env.set_txdat_ready(1)
    tx = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.set_txdat_ready(0)
    assert tx.payload["txnID"] == 0x1F1
    released = await mem_unit_env.tick()
    quiet = await mem_unit_env.tick(cycles=3)
    mem_unit_env.check(
        "M-FREE-0X1D-ARB-GONE",
        {
            "released_valid_slots": [],
            "mem_info": _mem_info({0: _slot(done, valid=0)}),
            "txreq": _zero_txreq(),
            "txdat": _zero_txdat(),
            "outstanding": 0,
        },
        {
            "released_valid_slots": released.valid_slots(),
            "mem_info": quiet.mem_info_dicts(),
            "txreq": dict(quiet.txreq),
            "txdat": dict(quiet.txdat),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    no_issue_req = _s4_task(
        set=0x1B2, tag=0x1C2, reqID=0x1D2, txnID=0x1E2, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(no_issue_req, s_issueDat=1, w_datRsp=1, w_dbid=1, w_comp=1)
    before = await mem_unit_env.tick(cycles=2)
    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert txreq_resp.payload == _txreq_from_s4(no_issue_req)
    after_hs = txreq_resp.post_snapshot
    after_release = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-FREE-0X1D-PARTIAL",
        {
            "before_valid_slots": [0],
            "before_txreq": _txreq_from_s4(no_issue_req),
            "before_txdat": _zero_txdat(),
            "after_hs_valid_slots": [0],
            "after_hs_txdat": _zero_txdat(),
            "released_valid_slots": [],
            "released_outstanding": 0,
        },
        {
            "before_valid_slots": before.valid_slots(),
            "before_txreq": dict(before.txreq),
            "before_txdat": dict(before.txdat),
            "after_hs_valid_slots": after_hs.valid_slots(),
            "after_hs_txdat": dict(after_hs.txdat),
            "released_valid_slots": after_release.valid_slots(),
            "released_outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    no_datrsp = _s4_task(
        set=0x1B3, tag=0x1C3, reqID=0x1D3, txnID=0x1E3, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(no_datrsp, s_issueDat=1, w_datRsp=0, w_dbid=1, w_comp=1)
    held = await mem_unit_env.tick(cycles=3)
    mem_unit_env.check(
        "M-FREE-0X1D-PARTIAL",
        {
            "valid_slots": [0],
            "txreq": _zero_txreq(),
            "txdat": _zero_txdat(),
            "outstanding": 1,
        },
        {
            "valid_slots": held.valid_slots(),
            "txreq": dict(held.txreq),
            "txdat": dict(held.txdat),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    no_dbid = _s4_task(
        set=0x1B4, tag=0x1C4, reqID=0x1D4, txnID=0x1E4, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(no_dbid, s_issueDat=1, w_datRsp=1, w_dbid=0, w_comp=1)
    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert txreq_resp.payload == _txreq_from_s4(no_dbid)
    held = await mem_unit_env.tick(cycles=2)
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.check(
        "M-FREE-0X1D-PARTIAL",
        {
            "post_hs_valid_slots": [0],
            "valid_slots": [0],
            "txdat": _zero_txdat(),
            "outstanding": 1,
        },
        {
            "post_hs_valid_slots": txreq_resp.post_snapshot.valid_slots(),
            "valid_slots": held.valid_slots(),
            "txdat": dict(held.txdat),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    no_comp = _s4_task(
        set=0x1B5, tag=0x1C5, reqID=0x1D5, txnID=0x1E5, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(no_comp, s_issueDat=1, w_datRsp=1, w_dbid=1, w_comp=0)
    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert txreq_resp.payload == _txreq_from_s4(no_comp)
    held = await mem_unit_env.tick(cycles=2)
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.check(
        "M-FREE-0X1D-PARTIAL",
        {
            "post_hs_valid_slots": [0],
            "valid_slots": [0],
            "txdat": _zero_txdat(),
            "outstanding": 1,
        },
        {
            "post_hs_valid_slots": txreq_resp.post_snapshot.valid_slots(),
            "valid_slots": held.valid_slots(),
            "txdat": dict(held.txdat),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    no_issuedat = _s4_task(
        set=0x1B6, tag=0x1C6, reqID=0x1D6, txnID=0x1E6, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s4(no_issuedat, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=1)
    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert txreq_resp.payload == _txreq_from_s4(no_issuedat)
    held = await mem_unit_env.tick(cycles=2)
    mem_unit_env.check(
        "M-FREE-0X1D-PARTIAL",
        {
            "post_hs_valid_slots": [0],
            "valid_slots": [0],
            "txdat_valid": 1,
            "txdat_txnID": no_issuedat.txnID,
            "outstanding": 1,
        },
        {
            "post_hs_valid_slots": txreq_resp.post_snapshot.valid_slots(),
            "valid_slots": held.valid_slots(),
            "txdat_valid": held.txdat["valid"],
            "txdat_txnID": held.txdat["txnID"],
            "outstanding": len(mem_unit_env.outstanding),
        },
    )
    mem_unit_env.set_txdat_ready(1)
    txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.set_txdat_ready(0)
    assert txdat_resp.payload["txnID"] == no_issuedat.txnID
    released = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-FREE-0X1D-PARTIAL",
        {"released_valid_slots": [], "outstanding": 0},
        {
            "released_valid_slots": released.valid_slots(),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-FREE-OTHER")
async def test_state_free_other_survives_rn_responses(mem_unit_env):
    """FC-STATE-FREE-OTHER: non-0x1D slots are not released by rn responses."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    non1d_ready = _s6_task(
        set=0x1C1, tag=0x1D1, reqID=0x1E1, txnID=0x1F1, chiOpcode=0x01
    )
    non1d_wait = _s4_task(
        set=0x1C2, tag=0x1D2, reqID=0x1E2, txnID=0x1F2, chiOpcode=0x02
    )
    await mem_unit_env.alloc_s6(non1d_ready, data_0=DATA0, data_1=DATA1)
    snap = await mem_unit_env.alloc_s4(
        non1d_wait, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0
    )
    expected = _mem_info(
        {0: _slot(non1d_ready), 1: _slot(non1d_wait, w_datRsp=0)}
    )
    mem_unit_env.check_mem_info("M-FREE-OTHER-NORESP", expected, snap)
    assert snap.valid_slots() == [0, 1]

    rxdat_wait = await mem_unit_env.send_rn_rxdat(
        txnID=non1d_wait.reqID, resp=0x0, dataID=0, data=DATA2
    )
    mem_unit_env.check(
        "M-FREE-OTHER-NORESP",
        {"mem_info": expected, "valid_slots": [0, 1], "txdat": _zero_txdat()},
        {
            "mem_info": rxdat_wait.mem_info_dicts(),
            "valid_slots": rxdat_wait.valid_slots(),
            "txdat": dict(rxdat_wait.txdat),
        },
    )
    rxdat_ready = await mem_unit_env.send_rn_rxdat(
        txnID=non1d_ready.reqID, resp=0x4, dataID=0, data=DATA2
    )
    mem_unit_env.check(
        "M-FREE-OTHER-NORESP",
        {"mem_info": expected, "valid_slots": [0, 1], "txdat": _zero_txdat()},
        {
            "mem_info": rxdat_ready.mem_info_dicts(),
            "valid_slots": rxdat_ready.valid_slots(),
            "txdat": dict(rxdat_ready.txdat),
        },
    )
    rxrsp_wait = await mem_unit_env.send_rn_rxrsp(txnID=non1d_wait.reqID)
    mem_unit_env.check(
        "M-FREE-OTHER-NORESP",
        {"mem_info": expected, "valid_slots": [0, 1], "outstanding": 2},
        {
            "mem_info": rxrsp_wait.mem_info_dicts(),
            "valid_slots": rxrsp_wait.valid_slots(),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )
    rxrsp_ready = await mem_unit_env.send_rn_rxrsp(txnID=non1d_ready.reqID)
    mem_unit_env.check(
        "M-FREE-OTHER-NORESP",
        {"mem_info": expected, "valid_slots": [0, 1], "outstanding": 2},
        {
            "mem_info": rxrsp_ready.mem_info_dicts(),
            "valid_slots": rxrsp_ready.valid_slots(),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-ISSUEREQ-SET")
async def test_state_issuereq_cleared_on_reallocation(mem_unit_env):
    """FC-STATE-ISSUEREQ: reallocation clears s_issueReq; no old txdat credit."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    first = _s6_task(
        set=0x1E1, tag=0x1F1, reqID=0x201, txnID=0x211, chiOpcode=0x1D
    )
    await mem_unit_env.alloc_s6(first, data_0=DATA0, data_1=DATA1)
    mem_unit_env.set_txreq_ready(1)
    await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.send_sn_rxrsp(txnID=first.reqID, dbID=0x221, opcode=0x05)
    mem_unit_env.set_txdat_ready(1)
    await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.set_txdat_ready(0)
    released = await mem_unit_env.tick()
    assert released.valid_slots() == []

    second = _s4_task(
        set=0x1E2, tag=0x1F2, reqID=0x202, txnID=0x212, chiOpcode=0x1D
    )
    real = await mem_unit_env.alloc_s4(second, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=1)
    mem_unit_env.check(
        "M-STATE-ISSUEREQ-REALLOC",
        {
            "mem_info": _mem_info({0: _slot(second)}),
            "txdat": _zero_txdat(),
            "txreq": _txreq_from_s4(second),
            "valid_slots": [0],
        },
        {
            "mem_info": real.mem_info_dicts(),
            "txdat": dict(real.txdat),
            "txreq": dict(real.txreq),
            "valid_slots": real.valid_slots(),
        },
    )

    mem_unit_env.set_txreq_ready(1)
    txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert txreq_resp.payload == _txreq_from_s4(second)
    expected_txdat = _txdat(
        second, txnID=second.txnID, data_0=DATA0, data_1=DATA1
    )
    mem_unit_env.check(
        "M-STATE-ISSUEREQ-REALLOC",
        {"txdat": expected_txdat},
        {"txdat": dict(txreq_resp.post_snapshot.txdat)},
    )

    mem_unit_env.set_txdat_ready(1)
    txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
    mem_unit_env.set_txdat_ready(0)
    assert txdat_resp.payload == expected_txdat
    released = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-STATE-ISSUEREQ-REALLOC",
        {"released_valid_slots": [], "outstanding": 0},
        {
            "released_valid_slots": released.valid_slots(),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-S6")
async def test_alloc_s6_data_pattern_boundaries(mem_unit_env):
    """FC-ALLOC-S6: accepted s6 data patterns cover zero, all-ones and single-bit."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    all_ones = (1 << 256) - 1
    cases = [
        ("both_zero", 0, 0),
        ("both_ones", all_ones, all_ones),
        ("single_bit_walk", 1 << 137, DATA1),
    ]
    for index, (name, d0, d1) in enumerate(cases):
        task = _s6_task(
            set=0x2A1 + index,
            tag=0x2B1 + index,
            reqID=0x2C1 + index,
            txnID=0x2D1 + index,
            chiOpcode=0x1D,
        )
        db_id = 0x2E1 + index
        allocated = await mem_unit_env.alloc_s6(task, data_0=d0, data_1=d1)
        mem_unit_env.check(
            "M-ALLOC-S6-DATA",
            {
                "mem_info": _mem_info({0: _slot(task)}),
                "txreq": _txreq_from_s6(task),
                "txdat": _zero_txdat(),
            },
            {
                "mem_info": allocated.mem_info_dicts(),
                "txreq": dict(allocated.txreq),
                "txdat": dict(allocated.txdat),
            },
        )
        mem_unit_env.set_txreq_ready(1)
        txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
        mem_unit_env.set_txreq_ready(0)
        assert txreq_resp.payload == _txreq_from_s6(task)
        await mem_unit_env.send_sn_rxrsp(txnID=task.reqID, dbID=db_id, opcode=0x06)
        expected_txdat = _txdat(task, txnID=db_id, data_0=d0, data_1=d1)
        held = await mem_unit_env.tick()
        mem_unit_env.check_txdat("M-ALLOC-S6-DATA", expected_txdat, held)
        mem_unit_env.set_txdat_ready(1)
        txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
        mem_unit_env.set_txdat_ready(0)
        assert txdat_resp.payload == expected_txdat
        await mem_unit_env.reset()
        mem_unit_env.set_txreq_ready(0)
        mem_unit_env.set_txdat_ready(0)

    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESET")
@pytest.mark.scenario("S-TXREQ-ARB")
async def test_txreq_first_post_reset_multi_candidate_selects_lowest(mem_unit_env):
    """FC-RESET/FC-TXREQ-ARB: first post-reset multi-candidate grant picks lowest."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    s6_task = _s6_task(
        set=0x2F1, tag=0x301, reqID=0x311, txnID=0x321, chiOpcode=0x1D
    )
    s4_task = _s4_task(
        set=0x2F2, tag=0x302, reqID=0x312, txnID=0x322, chiOpcode=0x01
    )
    r6, _ = await mem_unit_env.offer_together(
        [
            build_alloc_s6_request(s6_task, data_0=DATA0, data_1=DATA1),
            build_alloc_s4_request(
                s4_task, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
            ),
        ]
    )
    allocated = r6.snapshot
    mem_unit_env.check(
        "M-RESET-ARB",
        {
            "valid_slots": [0, 1],
            "mem_info": _mem_info({0: _slot(s6_task), 1: _slot(s4_task)}),
            "txreq": _txreq_from_s6(s6_task),
        },
        {
            "valid_slots": allocated.valid_slots(),
            "mem_info": allocated.mem_info_dicts(),
            "txreq": dict(allocated.txreq),
        },
    )
    first = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-RESET-ARB",
        {"txreq": _txreq_from_s4(s4_task)},
        {"txreq": dict(first.txreq)},
    )
    second = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-RESET-ARB",
        {"txreq": _txreq_from_s6(s6_task)},
        {"txreq": dict(second.txreq)},
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-TXREQ-URGENT-DIRECT")
@pytest.mark.scenario("S-TXREQ-URGENT-READY")
async def test_txreq_urgent_direct_empty_buffer(mem_unit_env):
    """FC-TXREQ-URGENT: urgentRead drives txreq directly with no buffered candidate."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    urgent = _urgent_args(set=0x3A1, tag=0x3B1, bank=0x2, txnID=0x3C1)
    expected = _urgent_txreq(urgent)
    request = build_urgent_read_request(**urgent)

    held = (await mem_unit_env.offer(request)).snapshot
    mem_unit_env.check(
        "M-TXREQ-URGENT-DIRECT",
        {
            "txreq": expected,
            "mem_info": _mem_info({}),
            "txreq_ready": 0,
            "urgent_read_ready": 0,
        },
        {
            "txreq": dict(held.txreq),
            "mem_info": held.mem_info_dicts(),
            "txreq_ready": held.inputs["txreq_ready"]["ready"],
            "urgent_read_ready": int(held.urgent_read_ready),
        },
    )

    mem_unit_env.set_txreq_ready(1)
    accepted = await mem_unit_env.offer(request)
    snap = accepted.snapshot
    mem_unit_env.check(
        "M-TXREQ-URGENT-DIRECT",
        {
            "txreq": expected,
            "mem_info": _mem_info({}),
            "txreq_ready": 1,
            "urgent_read_ready": 1,
            "accepted": True,
        },
        {
            "txreq": dict(snap.txreq),
            "mem_info": snap.mem_info_dicts(),
            "txreq_ready": snap.inputs["txreq_ready"]["ready"],
            "urgent_read_ready": int(snap.urgent_read_ready),
            "accepted": accepted.accepted,
        },
    )

    mem_unit_env.set_txreq_ready(0)
    quiet = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-TXREQ-URGENT-DIRECT",
        {"txreq": _zero_txreq(), "mem_info": _mem_info({})},
        {"txreq": dict(quiet.txreq), "mem_info": quiet.mem_info_dicts()},
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-TXDAT-ARB")
@pytest.mark.scenario("S-STATE-WDATRSP-ALLOC")
@pytest.mark.scenario("S-STATE-FREE-OTHER")
async def test_txdat_candidate_filter_missing_wdatrsp_and_non1d(mem_unit_env):
    """FC-TXDAT-ARB: 0x1D without w_datRsp and non-0x1D slots never enter txdat."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    no_data = _s4_task(
        set=0x3D1, tag=0x3E1, reqID=0x3F1, txnID=0x401, chiOpcode=0x1D
    )
    first = await mem_unit_env.alloc_s4(
        no_data, s_issueDat=0, w_datRsp=0, w_dbid=1, w_comp=0
    )
    expected_wait = {
        "mem_info": _mem_info({0: _slot(no_data, w_datRsp=0)}),
        "txreq": _zero_txreq(),
        "txdat": _zero_txdat(),
    }
    mem_unit_env.check(
        "M-TXDAT-ARB-CAND",
        expected_wait,
        {
            "mem_info": first.mem_info_dicts(),
            "txreq": dict(first.txreq),
            "txdat": dict(first.txdat),
        },
    )
    held = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-TXDAT-ARB-CAND",
        expected_wait,
        {
            "mem_info": held.mem_info_dicts(),
            "txreq": dict(held.txreq),
            "txdat": dict(held.txdat),
        },
    )
    await mem_unit_env.send_rn_rxdat(txnID=no_data.reqID, resp=0x4, dataID=0, data=DATA0)
    both = await mem_unit_env.send_rn_rxdat(
        txnID=no_data.reqID, resp=0x4, dataID=2, data=DATA1
    )
    mem_unit_env.check(
        "M-TXDAT-ARB-CAND",
        {
            "mem_info": _mem_info({0: _slot(no_data, w_datRsp=1)}),
            "txreq": _txreq_from_s4(no_data),
            "txdat": _zero_txdat(),
        },
        {
            "mem_info": both.mem_info_dicts(),
            "txreq": dict(both.txreq),
            "txdat": dict(both.txdat),
        },
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    non1d = _s4_task(
        set=0x3D2, tag=0x3E2, reqID=0x3F2, txnID=0x402, chiOpcode=0x01
    )
    loaded = await mem_unit_env.alloc_s4(
        non1d, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=0
    )
    mem_unit_env.check(
        "M-FREE-OTHER-NORESP",
        {
            "mem_info": _mem_info({0: _slot(non1d, w_datRsp=1)}),
            "txreq": _txreq_from_s4(non1d),
            "txdat": _zero_txdat(),
        },
        {
            "mem_info": loaded.mem_info_dicts(),
            "txreq": dict(loaded.txreq),
            "txdat": dict(loaded.txdat),
        },
    )
    held_non1d = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-FREE-OTHER-NORESP",
        {"txdat": _zero_txdat(), "valid_slots": [0]},
        {
            "txdat": dict(held_non1d.txdat),
            "valid_slots": held_non1d.valid_slots(),
        },
    )
    mem_unit_env.set_txreq_ready(1)
    released = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert released.payload == _txreq_from_s4(non1d)
    mem_unit_env.check(
        "M-FREE-OTHER-NORESP",
        {
            "mem_info": _mem_info({0: _slot(non1d, valid=0)}),
            "valid_slots": [],
            "outstanding": 0,
        },
        {
            "mem_info": released.post_snapshot.mem_info_dicts(),
            "valid_slots": released.post_snapshot.valid_slots(),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.uncertain(
    reason="No confirmed txreq-ready hold contract is available in derive mode.",
    reference="docs/spec/verification/mem_unit.md",
)
@pytest.mark.scenario("S-TXREQ-STABLE")
async def test_txreq_ready_stall_characterization(mem_unit_env, mem_unit_model_checker):
    """Characterize txreq valid and payload while ready remains low.

    The independent model supplies the inferred round-robin trace, while the
    uncertain marker preserves the missing hold-contract basis.
    """
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    first_task = _s6_task(
        set=0x3E1, tag=0x5F1, reqID=0x601, txnID=0x602, chiOpcode=0x1D
    )
    second_task = _s6_task(
        set=0x3E2, tag=0x5F2, reqID=0x603, txnID=0x604, chiOpcode=0x1D
    )

    snapshots = []
    first = await mem_unit_env.alloc_s6(first_task, data_0=DATA0, data_1=DATA1)
    snapshots.append(first)
    mem_unit_model_checker.check_snapshot(
        first, "M-TXREQ-STABLE-TRACE", advance=True
    )

    second = await mem_unit_env.alloc_s6(second_task, data_0=DATA2, data_1=DATA3)
    snapshots.append(second)
    mem_unit_model_checker.check_snapshot(
        second, "M-TXREQ-STABLE-TRACE", advance=True
    )

    for _ in range(4):
        stalled = await mem_unit_env.tick()
        snapshots.append(stalled)
        mem_unit_model_checker.check_snapshot(
            stalled, "M-TXREQ-STABLE-TRACE", advance=True
        )

    for snapshot in snapshots:
        mem_unit_env.check(
            "M-TXREQ-STABLE-READY",
            {"ready": 0},
            {"ready": snapshot.inputs["txreq_ready"]["ready"]},
        )
    mem_unit_env.check(
        "M-TXREQ-STABLE-COMPLETION",
        {"valid_slots": [0, 1], "outstanding": 2},
        {
            "valid_slots": snapshots[-1].valid_slots(),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.uncertain(
    reason="No independent cancellation contract defines reset of an in-flight transaction.",
    reference="docs/spec/verification/mem_unit.md",
)
@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_reset_inflight_characterization(mem_unit_env, mem_unit_model_checker):
    """Characterize reset of one waiting transaction while txreq is active.

    The trace checks inferred reset cleanup and reuse, but does not turn that
    characterization into PASS for the open cancellation requirement.
    """
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    inflight = _s6_task(
        set=0x3F1, tag=0x611, reqID=0x621, txnID=0x622, chiOpcode=0x1D
    )
    active_candidate = _s6_task(
        set=0x3F2, tag=0x612, reqID=0x623, txnID=0x624, chiOpcode=0x1D
    )
    first = await mem_unit_env.alloc_s6(inflight, data_0=DATA0, data_1=DATA1)
    mem_unit_model_checker.check_snapshot(
        first, "M-RESET-INFLIGHT-PRE", advance=True
    )
    second = await mem_unit_env.alloc_s6(
        active_candidate, data_0=DATA2, data_1=DATA3
    )
    mem_unit_model_checker.check_snapshot(
        second, "M-RESET-INFLIGHT-PRE", advance=True
    )

    mem_unit_env.set_txreq_ready(1)
    handshake = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_env.set_txreq_ready(0)
    assert handshake.payload == _txreq_from_s6(inflight)
    before_reset = handshake.post_snapshot
    mem_unit_model_checker.check_snapshot(
        before_reset, "M-RESET-INFLIGHT-PRE", advance=True
    )
    mem_unit_env.check(
        "M-RESET-INFLIGHT-PRE",
        {
            "valid_slots": [0, 1],
            "txreq_valid": 1,
            "txreq_txnID": active_candidate.txnID,
            "outstanding": 2,
        },
        {
            "valid_slots": before_reset.valid_slots(),
            "txreq_valid": before_reset.txreq["valid"],
            "txreq_txnID": before_reset.txreq["txnID"],
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    base = len(mem_unit_env.history)
    cleared = await mem_unit_env.reset(cycles=2)
    assert len(mem_unit_env.history) == base + 3
    reset_snapshots = [*mem_unit_env.history[base : base + 2], cleared]
    zero_outputs = {
        "txreq": _zero_txreq(),
        "txdat": _zero_txdat(),
        "bypass_data_0": {name: 0 for name in BYPASS0_FIELDS},
        "bypass_data_1": {name: 0 for name in BYPASS1_FIELDS},
        "urgent_read_ready": 0,
    }
    for snapshot in reset_snapshots:
        mem_unit_env.check(
            "M-RESET-INFLIGHT-CLEAR",
            {"mem_info": _mem_info({}), **zero_outputs},
            {
                "mem_info": snapshot.mem_info_dicts(),
                "txreq": dict(snapshot.txreq),
                "txdat": dict(snapshot.txdat),
                "bypass_data_0": dict(snapshot.bypass_data_0),
                "bypass_data_1": dict(snapshot.bypass_data_1),
                "urgent_read_ready": int(snapshot.urgent_read_ready),
            },
        )

    mem_unit_model_checker.reset()
    fresh = _s6_task(
        set=0x3F3, tag=0x613, reqID=0x625, txnID=0x626, chiOpcode=0x1D
    )
    reused = await mem_unit_env.alloc_s6(fresh, data_0=DATA3, data_1=DATA0)
    mem_unit_model_checker.check_snapshot(
        reused, "M-RESET-INFLIGHT-REUSE", advance=True
    )
    mem_unit_env.check(
        "M-RESET-INFLIGHT-REUSE",
        {
            "valid_slots": [0],
            "slot0": _slot(fresh),
            "txreq": _txreq_from_s6(fresh),
        },
        {
            "valid_slots": reused.valid_slots(),
            "slot0": reused.mem_info[0].as_dict(),
            "txreq": dict(reused.txreq),
        },
    )

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.uncertain(
    reason="No independent alloc or CHI legal-domain document is available in derive mode.",
    reference="docs/spec/verification/mem_unit.md",
)
@pytest.mark.scenario("S-LEGAL-DOMAIN")
async def test_legal_domain_control_characterization(mem_unit_env, mem_unit_model_checker):
    """Run one inferred 0x1D allocation with every NoC input silent.

    The candidate control trace is compared to the independent inferred model
    and remains uncertain until an external legal-domain contract is supplied.
    """
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    candidate = _s6_task(
        set=0x401, tag=0x631, reqID=0x641, txnID=0x642, chiOpcode=0x1D
    )
    observed = await mem_unit_env.alloc_s6(candidate, data_0=DATA1, data_1=DATA2)
    mem_unit_model_checker.check_snapshot(
        observed, "M-LEGAL-DOMAIN-CONTROL", advance=True
    )
    mem_unit_env.check(
        "M-LEGAL-DOMAIN-CONTROL",
        {
            "valid_slots": [0],
            "mem_info": _mem_info({0: _slot(candidate)}),
            "txreq": _txreq_from_s6(candidate),
            "txdat": _zero_txdat(),
            "urgent_read_ready": 0,
        },
        {
            "valid_slots": observed.valid_slots(),
            "mem_info": observed.mem_info_dicts(),
            "txreq": dict(observed.txreq),
            "txdat": dict(observed.txdat),
            "urgent_read_ready": int(observed.urgent_read_ready),
        },
    )

    stable = await mem_unit_env.tick(cycles=2)
    mem_unit_model_checker.check_snapshot(
        stable, "M-LEGAL-DOMAIN-CONTROL", advance=True
    )

    base = len(mem_unit_env.history)
    cleared = await mem_unit_env.reset(cycles=2)
    assert len(mem_unit_env.history) == base + 3
    for snapshot in [*mem_unit_env.history[base : base + 2], cleared]:
        mem_unit_env.check(
            "M-LEGAL-DOMAIN-RESET",
            {"mem_info": _mem_info({}), "txreq": _zero_txreq()},
            {
                "mem_info": snapshot.mem_info_dicts(),
                "txreq": dict(snapshot.txreq),
            },
        )

    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )
