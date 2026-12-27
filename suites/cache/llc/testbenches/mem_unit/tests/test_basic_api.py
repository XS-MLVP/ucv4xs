"""Real-DUT basic transaction API cases for mem_unit.

Each case drives a transaction through the environment API on the real Picker
DUT, checks the contract observation at the first response edge and finishes
within a bounded window.  Expected values are derived from the inferred
design/verification specification (FC-*), never from the DUT observation.
"""

from dataclasses import replace

import pytest

from suites.cache.llc.testbenches.mem_unit.env import Task, build_urgent_read_request

DATA0 = 0xA5A55A5A123456789ABCDEF0F0E1D2C3
DATA1 = 0x0123456789ABCDEF0123456789ABCDEF
SN_DBID = 0x5A5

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
URGENT_PASSTHROUGH = (
    "set",
    "bank",
    "tag",
    "tgtID",
    "srcID",
    "txnID",
    "pCrdType",
)
URGENT_FIXED = (
    "size",
    "chiOpcode",
    "expCompAck",
    "allowRetry",
    "order",
    "memAttr_allocate",
    "memAttr_cacheable",
    "memAttr_device",
    "memAttr_ewa",
    "snpAttr",
)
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
BYPASS0_FIELDS = ("valid", "txnID", "opcode", "data")
BYPASS1_FIELDS = ("valid", "txnID", "opcode", "dataID", "data")

TASK_S6 = Task(
    set=0x1234,
    bank=0x2,
    tag=0x5A5A5A5,
    off=0x15,
    size=0x5,
    refillTask=1,
    bufID=0xA,
    reqID=0x321,
    replSnp=1,
    snpVec_0=1,
    tgtID=0x123,
    srcID=0x456,
    txnID=0x789,
    homeNID=0x321,
    dbID=0xABC,
    fwdNID=0x111,
    fwdTxnID=0x222,
    chiOpcode=0x01,
    resp=0x4,
    fwdState=0x2,
    pCrdType=0x9,
    retToSrc=1,
    doNotGoToSD=1,
    expCompAck=1,
    allowRetry=0,
    order=0x2,
    memAttr_allocate=1,
    memAttr_cacheable=1,
    memAttr_device=0,
    memAttr_ewa=1,
    snpAttr=1,
)
TASK_S6_1D = Task(
    set=0x1234,
    bank=0x2,
    tag=0x5A5A5A5,
    off=0x15,
    size=0x5,
    refillTask=1,
    bufID=0xA,
    reqID=0x322,
    replSnp=1,
    snpVec_0=1,
    tgtID=0x123,
    srcID=0x456,
    txnID=0x78A,
    homeNID=0x321,
    dbID=0xABC,
    fwdNID=0x111,
    fwdTxnID=0x222,
    chiOpcode=0x1D,
    resp=0x4,
    fwdState=0x2,
    pCrdType=0x9,
    retToSrc=1,
    doNotGoToSD=1,
    expCompAck=1,
    allowRetry=0,
    order=0x2,
    memAttr_allocate=1,
    memAttr_cacheable=1,
    memAttr_device=0,
    memAttr_ewa=1,
    snpAttr=1,
)
TASK_S4 = Task(
    set=0x0AAA,
    bank=0x1,
    tag=0x1234567,
    off=0x2A,
    reqID=0xABC,
    txnID=0x0F0,
    chiOpcode=0x01,
    tgtID=0x055,
    srcID=0x0AA,
    homeNID=0x033,
    dbID=0x123,
    resp=0x5,
    fwdState=0x3,
    pCrdType=0x3,
    refillTask=1,
    bufID=0x7,
    replSnp=1,
    snpVec_0=1,
    fwdNID=0x11,
    fwdTxnID=0x123,
    retToSrc=1,
    doNotGoToSD=1,
)
TASK_S4_1D = Task(
    set=0x0AAA,
    bank=0x1,
    tag=0x1234567,
    off=0x2A,
    reqID=0xABD,
    txnID=0x0F1,
    chiOpcode=0x1D,
    tgtID=0x055,
    srcID=0x0AA,
    homeNID=0x033,
    dbID=0x123,
    resp=0x5,
    fwdState=0x3,
    pCrdType=0x3,
    refillTask=1,
    bufID=0x7,
    replSnp=1,
    snpVec_0=1,
    fwdNID=0x11,
    fwdTxnID=0x123,
    retToSrc=1,
    doNotGoToSD=1,
)
TASK_SCOPE = Task(
    set=0x0B00,
    bank=0x1,
    tag=0x0D0D0D0,
    off=0x1,
    size=0x4,
    refillTask=1,
    bufID=0xB,
    reqID=0x456,
    replSnp=1,
    snpVec_0=1,
    tgtID=0x011,
    srcID=0x022,
    txnID=0x457,
    homeNID=0x033,
    dbID=0x044,
    fwdNID=0x12,
    fwdTxnID=0x124,
    chiOpcode=0x02,
    resp=0x6,
    fwdState=0x1,
    pCrdType=0x5,
    retToSrc=1,
    doNotGoToSD=1,
    expCompAck=0,
    allowRetry=1,
    order=0x1,
    memAttr_allocate=1,
    memAttr_cacheable=0,
    memAttr_device=1,
    memAttr_ewa=0,
    snpAttr=1,
)
TASK_BLOCK_1D = Task(
    set=0x0B00,
    bank=0x2,
    tag=0x0C0C0C0,
    off=0x3,
    size=0x5,
    refillTask=1,
    bufID=0xC,
    reqID=0x456,
    replSnp=1,
    snpVec_0=1,
    tgtID=0x012,
    srcID=0x023,
    txnID=0x458,
    homeNID=0x034,
    dbID=0x045,
    fwdNID=0x13,
    fwdTxnID=0x125,
    chiOpcode=0x1D,
    resp=0x3,
    fwdState=0x1,
    pCrdType=0x7,
    retToSrc=1,
    doNotGoToSD=1,
    expCompAck=1,
    allowRetry=1,
    order=0x2,
    memAttr_allocate=1,
    memAttr_cacheable=1,
    memAttr_device=0,
    memAttr_ewa=0,
    snpAttr=1,
)
TASK_B = Task(
    set=0x0BBB,
    bank=0x3,
    tag=0x0E0E0E0,
    off=0x5,
    size=0x3,
    refillTask=1,
    bufID=0x9,
    reqID=0x777,
    replSnp=1,
    snpVec_0=1,
    tgtID=0x021,
    srcID=0x032,
    txnID=0x778,
    homeNID=0x043,
    dbID=0x054,
    fwdNID=0x14,
    fwdTxnID=0x126,
    chiOpcode=0x03,
    resp=0x2,
    fwdState=0x3,
    pCrdType=0x8,
    retToSrc=1,
    doNotGoToSD=1,
    expCompAck=0,
    allowRetry=0,
    order=0x3,
    memAttr_allocate=0,
    memAttr_cacheable=1,
    memAttr_device=1,
    memAttr_ewa=0,
    snpAttr=1,
)

URGENT_ARGS = dict(
    set=0x0111,
    bank=0x1,
    tag=0x0222,
    tgtID=0x033,
    srcID=0x044,
    txnID=0x055,
    pCrdType=0x6,
)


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


def _zero_txreq():
    return {"valid": 0, **{name: 0 for name in S6_TXREQ_FIELDS}}


def _txreq_from_s6(task, *, valid=1):
    return {"valid": valid, **{name: getattr(task, name) for name in S6_TXREQ_FIELDS}}


def _txreq_from_s4(task, *, valid=1):
    out = {
        "valid": valid,
        **{name: getattr(task, name) for name in S4_TXREQ_PASSTHROUGH},
    }
    out.update(S4_TXREQ_FORCED)
    return out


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


def _urgent_txreq(*, valid=1):
    return {
        "valid": valid,
        "set": URGENT_ARGS["set"],
        "bank": URGENT_ARGS["bank"],
        "tag": URGENT_ARGS["tag"],
        "size": 0x6,
        "tgtID": URGENT_ARGS["tgtID"],
        "srcID": URGENT_ARGS["srcID"],
        "txnID": URGENT_ARGS["txnID"],
        "chiOpcode": 0x04,
        "pCrdType": URGENT_ARGS["pCrdType"],
        "expCompAck": 0,
        "allowRetry": 1,
        "order": 0,
        "memAttr_allocate": 0,
        "memAttr_cacheable": 0,
        "memAttr_device": 0,
        "memAttr_ewa": 0,
        "snpAttr": 0,
    }


def _urgent_request():
    return build_urgent_read_request(**URGENT_ARGS)


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-S6")
@pytest.mark.scenario("S-TXREQ-ARB")
@pytest.mark.scenario("S-STATE-FREE-OTHER")
async def test_alloc_s6_basic_txreq_release(mem_unit_env):
    """s6 allocation is accepted once, presented on txreq and released by handshake."""
    reset_snapshot = await mem_unit_env.reset()
    assert mem_unit_env.check_output_widths(reset_snapshot) == []
    assert reset_snapshot.valid_slots() == []
    assert mem_unit_env.outstanding == []

    snapshot = await mem_unit_env.alloc_s6(TASK_S6, data_0=DATA0, data_1=DATA1)
    assert snapshot.cycle == reset_snapshot.cycle + 1
    assert snapshot.valid_slots() == [0]
    assert len(mem_unit_env.outstanding) == 1
    record = mem_unit_env.outstanding[0]
    assert record.channel == "alloc_s6"
    assert record.state == "accepted"
    assert record.accepted_cycle == snapshot.cycle
    assert record.identity == {
        "set": TASK_S6.set,
        "tag": TASK_S6.tag,
        "opcode": TASK_S6.chiOpcode,
        "reqID": TASK_S6.reqID,
    }
    accepted_mem = _mem_info({0: _slot(TASK_S6)})
    mem_unit_env.check_mem_info("M-ALLOC-S6-SLOT", accepted_mem, snapshot)
    mem_unit_env.check_mem_info("M-ALLOC-S6-FIELDS", accepted_mem, snapshot)

    expected_txreq = _txreq_from_s6(TASK_S6)
    once = await mem_unit_env.tick()
    assert once.cycle == snapshot.cycle + 1
    mem_unit_env.check_mem_info("M-ALLOC-S6-COUNT", accepted_mem, once)
    mem_unit_env.check_txreq("M-TXREQ-ARB-CAND", expected_txreq, once)

    mem_unit_env.set_txreq_ready(1)
    response = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert response.handshake is True
    assert response.payload == expected_txreq
    mem_unit_env.check_txreq("M-TXREQ-ARB-FIELDS", expected_txreq, response.snapshot)
    assert mem_unit_env.outstanding == []

    released_mem = _mem_info({0: _slot(TASK_S6, valid=0)})
    mem_unit_env.check_mem_info("M-FREE-OTHER-TXREQ", released_mem, response.post_snapshot)
    mem_unit_env.check_txdat("M-FREE-OTHER-NOISSUE", _zero_txdat(), response.post_snapshot)
    mem_unit_env.check_txreq("M-TXREQ-ARB-NOCAND", _zero_txreq(), response.post_snapshot)

    mem_unit_env.set_txreq_ready(0)
    final_snapshot = await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )
    assert final_snapshot.valid_slots() == []
    assert mem_unit_env.check_output_widths(final_snapshot) == []


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-S4")
@pytest.mark.scenario("S-STATE-FREE-OTHER")
async def test_alloc_s4_state_and_forced_txreq_fields(mem_unit_env):
    """s4 input state drives initial state and txreq carries the fixed encoding."""
    await mem_unit_env.reset()

    state0 = await mem_unit_env.alloc_s4(
        TASK_S4, s_issueDat=1, w_datRsp=0, w_dbid=1, w_comp=1
    )
    assert state0.valid_slots() == [0]
    assert mem_unit_env.outstanding[0].state == "accepted"
    mem_unit_env.check_mem_info(
        "M-ALLOC-S4-STATE", _mem_info({0: _slot(TASK_S4, w_datRsp=0)}), state0
    )
    assert state0.txreq["valid"] == 0
    assert state0.txdat["valid"] == 0

    await mem_unit_env.reset()
    assert mem_unit_env.outstanding == []

    state1 = await mem_unit_env.alloc_s4(
        TASK_S4, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=1
    )
    assert state1.valid_slots() == [0]
    expected_mem = _mem_info({0: _slot(TASK_S4, w_datRsp=1)})
    mem_unit_env.check_mem_info("M-ALLOC-S4-SLOT", expected_mem, state1)

    mem_unit_env.set_txreq_ready(1)
    response = await mem_unit_env.receive("txreq", timeout_cycles=4)
    expected_txreq = _txreq_from_s4(TASK_S4)
    assert response.payload == expected_txreq
    mem_unit_env.check_txreq("M-ALLOC-S4-FORCED", expected_txreq, response.snapshot)
    assert mem_unit_env.outstanding == []

    mem_unit_env.check_mem_info(
        "M-FREE-OTHER-TXREQ",
        _mem_info({0: _slot(TASK_S4, valid=0, w_datRsp=1)}),
        response.post_snapshot,
    )
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-TXREQ-ARB")
@pytest.mark.scenario("S-TXREQ-URGENT-DIRECT")
@pytest.mark.scenario("S-TXREQ-URGENT-READY")
@pytest.mark.scenario("S-STATE-FREE-OTHER")
async def test_urgent_read_direct_override_and_ready(mem_unit_env):
    """urgentRead overrides txreq, reports ready and leaves the buffer untouched."""
    reset_snapshot = await mem_unit_env.reset()
    assert mem_unit_env.outstanding == []

    mem_unit_env.set_txreq_ready(1)
    ready_snapshot = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-TXREQ-URGENT-READY-IDLE",
        [
            {"urgent_read_ready": 0, "txreq_ready": 0},
            {"urgent_read_ready": 1, "txreq_ready": 1},
        ],
        [
            {
                "urgent_read_ready": reset_snapshot.urgent_read_ready,
                "txreq_ready": reset_snapshot.inputs["txreq_ready"]["ready"],
            },
            {
                "urgent_read_ready": ready_snapshot.urgent_read_ready,
                "txreq_ready": ready_snapshot.inputs["txreq_ready"]["ready"],
            },
        ],
    )

    mem_unit_env.set_txreq_ready(0)
    buffered = await mem_unit_env.alloc_s6(TASK_S6, data_0=DATA0, data_1=DATA1)
    assert buffered.valid_slots() == [0]
    assert buffered.txreq["valid"] == 1
    buffered_mem = _mem_info({0: _slot(TASK_S6)})

    urgent = _urgent_request()
    expected_urgent = _urgent_txreq()
    blocked = await mem_unit_env.offer(urgent)
    assert blocked.accepted is False
    assert blocked.acceptance_basis == "urgent-read-ready"
    assert blocked.snapshot.urgent_read_ready == 0
    mem_unit_env.check_txreq("M-TXREQ-URGENT-OVERRIDE", expected_urgent, blocked.snapshot)
    mem_unit_env.check(
        "M-TXREQ-URGENT-FIELDS",
        {name: expected_urgent[name] for name in URGENT_PASSTHROUGH},
        {name: blocked.snapshot.txreq[name] for name in URGENT_PASSTHROUGH},
    )
    mem_unit_env.check(
        "M-TXREQ-URGENT-ENCODING",
        {name: expected_urgent[name] for name in URGENT_FIXED},
        {name: blocked.snapshot.txreq[name] for name in URGENT_FIXED},
    )
    mem_unit_env.check_mem_info("M-TXREQ-URGENT-NOSIDE", buffered_mem, blocked.snapshot)

    mem_unit_env.set_txreq_ready(1)
    accepted = await mem_unit_env.offer(urgent)
    assert accepted.accepted is True
    assert accepted.snapshot.urgent_read_ready == 1
    assert accepted.snapshot.txreq == expected_urgent
    assert len(mem_unit_env.outstanding) == 1
    mem_unit_env.check(
        "M-TXREQ-URGENT-READY-DIRECT",
        [
            {"urgent_read_ready": 0, "txreq_ready": 0},
            {"urgent_read_ready": 1, "txreq_ready": 1},
        ],
        [
            {
                "urgent_read_ready": blocked.snapshot.urgent_read_ready,
                "txreq_ready": blocked.snapshot.inputs["txreq_ready"]["ready"],
            },
            {
                "urgent_read_ready": accepted.snapshot.urgent_read_ready,
                "txreq_ready": accepted.snapshot.inputs["txreq_ready"]["ready"],
            },
        ],
    )
    mem_unit_env.check_mem_info("M-FREE-OTHER-URGENT", buffered_mem, accepted.snapshot)

    response = await mem_unit_env.receive("txreq", timeout_cycles=4)
    expected_buffered = _txreq_from_s6(TASK_S6)
    assert response.payload == expected_buffered
    mem_unit_env.check_txreq("M-TXREQ-ARB-FIELDS", expected_buffered, response.snapshot)
    assert mem_unit_env.outstanding == []
    mem_unit_env.check_mem_info(
        "M-FREE-OTHER-TXREQ",
        _mem_info({0: _slot(TASK_S6, valid=0)}),
        response.post_snapshot,
    )

    mem_unit_env.set_txreq_ready(0)
    final_snapshot = await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )
    assert final_snapshot.valid_slots() == []


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-S6")
@pytest.mark.scenario("S-STATE-ISSUEREQ-SET")
@pytest.mark.scenario("S-TXREQ-ARB")
@pytest.mark.scenario("S-TXDAT-ARB")
@pytest.mark.scenario("S-TXDAT-HS")
@pytest.mark.scenario("S-STATE-FREE-0X1D-5COND")
@pytest.mark.scenario("S-STATE-WCOMP-SN")
async def test_s6_0x1d_txdat_payload_and_release(mem_unit_env):
    """A 0x1D s6 transaction crosses txreq/txdat and releases on completion."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(1)
    mem_unit_env.set_txdat_ready(0)
    assert mem_unit_env.outstanding == []

    allocated = await mem_unit_env.alloc_s6(TASK_S6_1D, data_0=DATA0, data_1=DATA1)
    assert allocated.valid_slots() == [0]
    accepted_mem = _mem_info({0: _slot(TASK_S6_1D)})
    mem_unit_env.check_mem_info("M-ALLOC-S6-SLOT", accepted_mem, allocated)

    expected_txreq = _txreq_from_s6(TASK_S6_1D)
    txreq_response = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert txreq_response.payload == expected_txreq
    mem_unit_env.check_txreq("M-TXREQ-ARB-FIELDS", expected_txreq, txreq_response.snapshot)

    post_handshake = txreq_response.post_snapshot
    assert post_handshake.valid_slots() == [0]
    assert len(mem_unit_env.outstanding) == 1
    mem_unit_env.check(
        "M-STATE-ISSUEREQ-SET",
        {"txreq": _zero_txreq(), "mem_info": accepted_mem},
        {
            "txreq": dict(post_handshake.txreq),
            "mem_info": post_handshake.mem_info_dicts(),
        },
    )
    mem_unit_env.check(
        "M-TXDAT-ARB-NOCAND",
        {"txdat": _zero_txdat(), "mem_info": accepted_mem},
        {
            "txdat": dict(post_handshake.txdat),
            "mem_info": post_handshake.mem_info_dicts(),
        },
    )

    mem_unit_env.set_txreq_ready(0)
    sn_snap = await mem_unit_env.send_sn_rxrsp(
        txnID=TASK_S6_1D.reqID, dbID=SN_DBID, opcode=0x06
    )
    expected_txdat = _txdat(
        TASK_S6_1D, txnID=SN_DBID, data_0=DATA0, data_1=DATA1
    )
    mem_unit_env.check_txdat("M-TXDAT-ARB-CAND", expected_txdat, sn_snap)

    hold_snap = await mem_unit_env.tick()
    mem_unit_env.check_txdat("M-TXDAT-ARB-HOLD", expected_txdat, hold_snap)
    mem_unit_env.check(
        "M-TXDAT-HS-READY0",
        {
            "txdat": expected_txdat,
            "mem_info": accepted_mem,
            "txdat_ready": 0,
        },
        {
            "txdat": dict(hold_snap.txdat),
            "mem_info": hold_snap.mem_info_dicts(),
            "txdat_ready": hold_snap.inputs["txdat_ready"]["ready"],
        },
    )

    mem_unit_env.set_txdat_ready(1)
    txdat_response = await mem_unit_env.receive("txdat", timeout_cycles=4)
    assert txdat_response.handshake is True
    assert txdat_response.payload == expected_txdat
    mem_unit_env.check_txdat("M-TXDAT-ARB-FIELDS", expected_txdat, txdat_response.snapshot)
    mem_unit_env.check(
        "M-ALLOC-S6-PAYLOAD",
        {
            "txreq": expected_txreq,
            "txdat_data": {"data_0": DATA0, "data_1": DATA1},
        },
        {
            "txreq": dict(txreq_response.snapshot.txreq),
            "txdat_data": {
                "data_0": txdat_response.snapshot.txdat["data_0"],
                "data_1": txdat_response.snapshot.txdat["data_1"],
            },
        },
    )

    post_txdat = txdat_response.post_snapshot
    assert post_txdat.valid_slots() == [0]
    mem_unit_env.check(
        "M-TXDAT-HS-ADVANCE",
        {"txdat": _zero_txdat(), "mem_info": accepted_mem},
        {
            "txdat": dict(post_txdat.txdat),
            "mem_info": post_txdat.mem_info_dicts(),
        },
    )

    rearm_snap = await mem_unit_env.tick()
    mem_unit_env.check(
        "M-TXDAT-HS-ONCE",
        {
            "txdat": _zero_txdat(),
            "mem_info": accepted_mem,
            "outstanding": 1,
        },
        {
            "txdat": dict(rearm_snap.txdat),
            "mem_info": rearm_snap.mem_info_dicts(),
            "outstanding": len(mem_unit_env.outstanding),
        },
    )

    mem_unit_env.set_txdat_ready(0)
    comp_snap = await mem_unit_env.send_sn_rxrsp(
        txnID=TASK_S6_1D.reqID, dbID=0, opcode=0x04
    )
    mem_unit_env.check(
        "M-STATE-WCOMP-04",
        {"valid_slots": [0]},
        {"valid_slots": comp_snap.valid_slots()},
    )

    released = await mem_unit_env.tick()
    assert mem_unit_env.outstanding == []
    mem_unit_env.check(
        "M-FREE-0X1D-COMPLETE",
        {
            "mem_info": _mem_info({0: _slot(TASK_S6_1D, valid=0)}),
            "txdat": _zero_txdat(),
        },
        {
            "mem_info": released.mem_info_dicts(),
            "txdat": dict(released.txdat),
        },
    )

    final_snapshot = await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )
    assert final_snapshot.valid_slots() == []


@pytest.mark.api
@pytest.mark.scenario("S-TXDAT-ARB")
async def test_txdat_arbiter_rotation_three_candidates(mem_unit_env, mem_unit_model_checker):
    """Three txdat candidates rotate in the independent RR model order."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    slot_a = replace(
        TASK_S4_1D, set=0x0C01, tag=0x0C11, reqID=0x0C21, txnID=0x0C31
    )
    slot_b = replace(
        TASK_S4_1D, set=0x0C02, tag=0x0C12, reqID=0x0C22, txnID=0x0C32
    )
    slot_c = replace(
        TASK_S4_1D, set=0x0C03, tag=0x0C13, reqID=0x0C23, txnID=0x0C33
    )

    snap_a = await mem_unit_env.alloc_s4(
        slot_a, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=0
    )
    mem_unit_model_checker.check_snapshot(snap_a, "M-TXDAT-ARB-ROTATE", advance=True)
    snap_b = await mem_unit_env.alloc_s4(
        slot_b, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=0
    )
    mem_unit_model_checker.check_snapshot(snap_b, "M-TXDAT-ARB-ROTATE", advance=True)
    snap_c = await mem_unit_env.alloc_s4(
        slot_c, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=0
    )
    mem_unit_model_checker.check_snapshot(snap_c, "M-TXDAT-ARB-ROTATE", advance=True)
    assert snap_c.valid_slots() == [0, 1, 2]

    mem_unit_env.set_txreq_ready(1)
    for expected in (slot_b, slot_c, slot_a):
        response = await mem_unit_env.receive("txreq", timeout_cycles=4)
        assert response.payload == _txreq_from_s4(expected)
        mem_unit_model_checker.check_snapshot(
            response.post_snapshot, "M-TXDAT-ARB-ROTATE", advance=True
        )
    mem_unit_env.set_txreq_ready(0)

    expected_txdat = {
        0: _txdat(slot_a, data_0=0, data_1=0),
        1: _txdat(slot_b, data_0=0, data_1=0),
        2: _txdat(slot_c, data_0=0, data_1=0),
    }
    mem_unit_env.set_txdat_ready(1)
    for index in (0, 1, 2):
        response = await mem_unit_env.receive("txdat", timeout_cycles=4)
        assert response.payload == expected_txdat[index]
        mem_unit_model_checker.check_snapshot(
            response.post_snapshot, "M-TXDAT-ARB-ROTATE", advance=True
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
@pytest.mark.scenario("S-ALLOC-S4")
@pytest.mark.scenario("S-TXDAT-ARB")
@pytest.mark.scenario("S-STATE-FREE-0X1D-5COND")
async def test_s4_alloc_keeps_residual_data_for_0x1d(mem_unit_env):
    """s4 allocation does not clear data beats left in the reused slot."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)

    first = await mem_unit_env.alloc_s6(TASK_S6, data_0=DATA0, data_1=DATA1)
    assert first.valid_slots() == [0]
    mem_unit_env.set_txreq_ready(1)
    release = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert mem_unit_env.outstanding == []
    assert release.post_snapshot.valid_slots() == []
    mem_unit_env.set_txreq_ready(0)

    s4_snap = await mem_unit_env.alloc_s4(
        TASK_S4_1D, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
    )
    assert s4_snap.valid_slots() == [0]
    mem_unit_env.check_mem_info("M-ALLOC-S4-SLOT", _mem_info({0: _slot(TASK_S4_1D)}), s4_snap)

    mem_unit_env.set_txreq_ready(1)
    txreq_response = await mem_unit_env.receive("txreq", timeout_cycles=4)
    expected_txreq = _txreq_from_s4(TASK_S4_1D)
    assert txreq_response.payload == expected_txreq
    mem_unit_env.check_txreq("M-ALLOC-S4-FORCED", expected_txreq, txreq_response.snapshot)
    assert len(mem_unit_env.outstanding) == 1
    mem_unit_env.set_txreq_ready(0)

    sn_snap = await mem_unit_env.send_sn_rxrsp(
        txnID=TASK_S4_1D.reqID, dbID=SN_DBID, opcode=0x06
    )
    expected_txdat = _txdat(
        TASK_S4_1D, txnID=SN_DBID, data_0=DATA0, data_1=DATA1
    )
    mem_unit_env.check_txdat("M-ALLOC-S4-DATA", expected_txdat, sn_snap)

    mem_unit_env.set_txdat_ready(1)
    txdat_response = await mem_unit_env.receive("txdat", timeout_cycles=4)
    assert txdat_response.payload == expected_txdat
    mem_unit_env.check_txdat("M-TXDAT-ARB-FIELDS", expected_txdat, txdat_response.snapshot)
    mem_unit_env.set_txdat_ready(0)

    await mem_unit_env.send_sn_rxrsp(txnID=TASK_S4_1D.reqID, dbID=0, opcode=0x04)
    released = await mem_unit_env.tick()
    assert released.valid_slots() == []
    assert mem_unit_env.outstanding == []
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-TXREQ-BLOCK")
async def test_txreq_respinfo_block_scope_and_release(mem_unit_env):
    """respInfo blocks only a matched 0x1D arbitration result."""
    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    scope_snap = await mem_unit_env.alloc_s6(TASK_SCOPE, data_0=DATA0, data_1=DATA1)
    assert scope_snap.valid_slots() == [0]
    expected_scope_txreq = _txreq_from_s6(TASK_SCOPE)

    mem_unit_env.set_resp_info(
        0,
        valid=1,
        opcode=0x07,
        reqID=TASK_SCOPE.reqID,
        w_snpRsp=1,
        w_compdata=0,
    )
    scope_tick = await mem_unit_env.tick()
    mem_unit_env.check_txreq("M-TXREQ-BLOCK-SCOPE", expected_scope_txreq, scope_tick)

    mem_unit_env.set_resp_info(0, valid=0, opcode=0, reqID=0, w_snpRsp=0, w_compdata=0)
    mem_unit_env.set_txreq_ready(1)
    scope_response = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert scope_response.payload == expected_scope_txreq
    assert mem_unit_env.outstanding == []
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    block_snap = await mem_unit_env.alloc_s6(TASK_BLOCK_1D, data_0=DATA0, data_1=DATA1)
    assert block_snap.valid_slots() == [0]
    expected_block_txreq = _txreq_from_s6(TASK_BLOCK_1D)
    blocked_expected = {**expected_block_txreq, "valid": 0}

    match_expected = []
    match_observed = []
    for opcode in (0x07, 0x26):
        mem_unit_env.set_resp_info(
            0,
            valid=1,
            opcode=opcode,
            reqID=TASK_BLOCK_1D.reqID,
            w_snpRsp=1,
            w_compdata=0,
        )
        snap = await mem_unit_env.tick()
        assert snap.valid_slots() == [0]
        match_expected.append(blocked_expected)
        match_observed.append(dict(snap.txreq))
    mem_unit_env.check("M-TXREQ-BLOCK-MATCH", match_expected, match_observed)

    mismatches = [
        dict(valid=0, opcode=0x07, reqID=TASK_BLOCK_1D.reqID, w_snpRsp=1, w_compdata=0),
        dict(valid=1, opcode=0x07, reqID=TASK_BLOCK_1D.reqID, w_snpRsp=1, w_compdata=1),
        dict(valid=1, opcode=0x07, reqID=TASK_BLOCK_1D.reqID, w_snpRsp=0, w_compdata=0),
        dict(valid=1, opcode=0x01, reqID=TASK_BLOCK_1D.reqID, w_snpRsp=1, w_compdata=0),
        dict(
            valid=1,
            opcode=0x07,
            reqID=TASK_BLOCK_1D.reqID ^ 1,
            w_snpRsp=1,
            w_compdata=0,
        ),
    ]
    mismatch_observed = []
    for variant in mismatches:
        mem_unit_env.set_resp_info(0, **variant)
        snap = await mem_unit_env.tick()
        assert snap.valid_slots() == [0]
        mismatch_observed.append(dict(snap.txreq))
    mem_unit_env.check(
        "M-TXREQ-BLOCK-MISMATCH",
        [expected_block_txreq] * len(mismatch_observed),
        mismatch_observed,
    )

    mem_unit_env.set_resp_info(
        0,
        valid=1,
        opcode=0x07,
        reqID=TASK_BLOCK_1D.reqID,
        w_snpRsp=1,
        w_compdata=0,
    )
    blocked_tick = await mem_unit_env.tick()
    assert blocked_tick.txreq["valid"] == 0

    urgent = _urgent_request()
    urgent_snap = await mem_unit_env.offer(urgent)
    assert urgent_snap.accepted is False
    mem_unit_env.check_txreq("M-TXREQ-BLOCK-URGENT", _urgent_txreq(), urgent_snap.snapshot)

    mem_unit_env.set_resp_info(0, valid=0, opcode=0, reqID=0, w_snpRsp=0, w_compdata=0)
    mem_unit_env.set_txreq_ready(1)
    recovered = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert recovered.payload == expected_block_txreq
    mem_unit_env.check_txreq("M-TXREQ-BLOCK-RELEASE", expected_block_txreq, recovered.snapshot)
    assert recovered.post_snapshot.valid_slots() == [0]
    assert len(mem_unit_env.outstanding) == 1

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    block_a = replace(
        TASK_BLOCK_1D, set=0x0B10, tag=0x0B20, reqID=0x0B31, txnID=0x0B41
    )
    block_b = replace(
        TASK_BLOCK_1D, set=0x0B11, tag=0x0B21, reqID=0x0B32, txnID=0x0B42
    )
    await mem_unit_env.alloc_s6(block_a, data_0=DATA0, data_1=DATA1)
    pair_snap = await mem_unit_env.alloc_s6(block_b, data_0=DATA1, data_1=DATA0)
    assert pair_snap.txreq == _txreq_from_s6(block_a)

    mem_unit_env.set_resp_info(
        0,
        valid=1,
        opcode=0x07,
        reqID=block_b.reqID,
        w_snpRsp=1,
        w_compdata=0,
    )
    expected_b_txreq = {**_txreq_from_s6(block_b), "valid": 0}
    expected_a_txreq = _txreq_from_s6(block_a)
    expected_advance = [
        expected_b_txreq,
        expected_a_txreq,
        expected_b_txreq,
        expected_a_txreq,
    ]
    observed_advance = []
    for _ in range(4):
        snap = await mem_unit_env.tick()
        observed_advance.append(dict(snap.txreq))
    mem_unit_env.check("M-TXREQ-BLOCK-ADVANCE", expected_advance, observed_advance)

    await mem_unit_env.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-MEMINFO")
@pytest.mark.scenario("S-RESET")
async def test_meminfo_reflection_and_reset_clears_state(mem_unit_env):
    """memInfo mirrors allocation/state/release and reset clears all state."""
    reset_snapshot = await mem_unit_env.reset()
    assert reset_snapshot.valid_slots() == []

    alloc_s6 = await mem_unit_env.alloc_s6(TASK_S6, data_0=DATA0, data_1=DATA1)
    assert alloc_s6.valid_slots() == [0]
    alloc_s4 = await mem_unit_env.alloc_s4(
        TASK_S4, s_issueDat=1, w_datRsp=0, w_dbid=1, w_comp=1
    )
    assert alloc_s4.valid_slots() == [0, 1]
    expected_two = _mem_info(
        {0: _slot(TASK_S6), 1: _slot(TASK_S4, w_datRsp=0)}
    )
    mem_unit_env.check_mem_info("M-MEMINFO-ALLOC", expected_two, alloc_s4)
    mem_unit_env.check_mem_info("M-MEMINFO-STATE", expected_two, alloc_s4)
    assert len(mem_unit_env.outstanding) == 2

    mem_unit_env.set_txreq_ready(1)
    txreq_response = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert txreq_response.payload == _txreq_from_s6(TASK_S6)
    mem_unit_env.check_mem_info(
        "M-MEMINFO-FREE",
        _mem_info({0: _slot(TASK_S6, valid=0), 1: _slot(TASK_S4, w_datRsp=0)}),
        txreq_response.post_snapshot,
    )
    assert len(mem_unit_env.outstanding) == 1
    assert mem_unit_env.outstanding[0].identity["reqID"] == TASK_S4.reqID

    mem_unit_env.set_txreq_ready(0)
    cleared = await mem_unit_env.reset()
    mem_unit_env.check_mem_info("M-RESET-CLEAR", _mem_info({}), cleared)
    mem_unit_env.check(
        "M-RESET-OUTPUTS",
        {
            "txreq": _zero_txreq(),
            "txdat": _zero_txdat(),
            "bypass_data_0": {name: 0 for name in BYPASS0_FIELDS},
            "bypass_data_1": {name: 0 for name in BYPASS1_FIELDS},
            "urgent_read_ready": 0,
        },
        {
            "txreq": dict(cleared.txreq),
            "txdat": dict(cleared.txdat),
            "bypass_data_0": dict(cleared.bypass_data_0),
            "bypass_data_1": dict(cleared.bypass_data_1),
            "urgent_read_ready": int(cleared.urgent_read_ready),
        },
    )
    assert mem_unit_env.outstanding == []
    assert all(
        record.state in ("completed", "cancelled") for record in mem_unit_env.obligations
    )

    realloc_a = await mem_unit_env.alloc_s6(TASK_S6, data_0=DATA0, data_1=DATA1)
    mem_unit_env.check_mem_info(
        "M-RESET-REALLOC", _mem_info({0: _slot(TASK_S6)}), realloc_a
    )
    realloc_b = await mem_unit_env.alloc_s6(TASK_B, data_0=DATA0 ^ 1, data_1=DATA1 ^ 1)
    assert realloc_b.valid_slots() == [0, 1]
    mem_unit_env.check_txreq("M-RESET-ARB", _txreq_from_s6(TASK_S6), realloc_b)

    await mem_unit_env.reset()
    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-TXREQ-ARB")
@pytest.mark.scenario("S-ALLOC-S6")
@pytest.mark.scenario("S-STATE-FREE-OTHER")
async def test_txreq_arbiter_rotation_two_slots(mem_unit_env, mem_unit_model_checker):
    """Two candidates rotate through the txreq arbiter and resolve in order."""
    reset_snapshot = await mem_unit_env.reset()
    assert reset_snapshot.txreq["valid"] == 0

    snap_a = await mem_unit_env.alloc_s6(TASK_S6, data_0=DATA0, data_1=DATA1)
    mem_unit_model_checker.check_snapshot(snap_a, "M-ALLOC-S6-SLOT", advance=True)

    snap_b = await mem_unit_env.alloc_s6(TASK_B, data_0=DATA1, data_1=DATA0)
    mem_unit_model_checker.check_snapshot(snap_b, "M-TXREQ-ARB-CAND", advance=True)
    assert snap_b.txreq == _txreq_from_s6(TASK_S6)

    mem_unit_env.set_txreq_ready(0)
    tick1 = await mem_unit_env.tick()
    mem_unit_model_checker.check_snapshot(tick1, "M-TXREQ-ARB-ROTATE", advance=True)
    mem_unit_env.check_txreq("M-TXREQ-ARB-INTERNAL-ADV", _txreq_from_s6(TASK_B), tick1)
    tick2 = await mem_unit_env.tick()
    mem_unit_model_checker.check_snapshot(tick2, "M-TXREQ-ARB-ROTATE", advance=True)
    tick3 = await mem_unit_env.tick()
    mem_unit_model_checker.check_snapshot(tick3, "M-TXREQ-ARB-ROTATE", advance=True)
    assert len(mem_unit_env.outstanding) == 2

    mem_unit_env.set_txreq_ready(1)
    first = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert first.payload == _txreq_from_s6(TASK_B)
    mem_unit_env.check_txreq("M-TXREQ-ARB-FIELDS", _txreq_from_s6(TASK_B), first.snapshot)
    mem_unit_model_checker.check_snapshot(
        first.post_snapshot, "M-FREE-OTHER-TXREQ", advance=True
    )
    assert len(mem_unit_env.outstanding) == 1

    second = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert second.payload == _txreq_from_s6(TASK_S6)
    mem_unit_model_checker.check_snapshot(
        second.post_snapshot, "M-TXREQ-ARB-NOCAND", advance=True
    )
    assert mem_unit_env.outstanding == []

    mem_unit_env.set_txreq_ready(0)
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )
