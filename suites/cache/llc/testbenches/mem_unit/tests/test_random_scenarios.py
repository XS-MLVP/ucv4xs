"""Replayable randomized real-DUT cases for active ``mem_unit`` scenarios.

Every node derives its stimulus from the task seed (``toffee_ut_seed``), drives
the real Picker DUT through the shared environment, and compares sampled edges
against the independent model and specification-derived expected tables.  The
cases cover the scenarios whose legal input, history or combination space is
meaningfully expanded by sampling; scenarios with small enumerable domains keep
their directed comparisons in the other test modules.
"""

import os

from random import Random

import pytest

from suites.cache.llc.testbenches.mem_unit.env import (
    S4_TASK_FIELDS,
    S6_TASK_FIELDS,
    Task,
    build_alloc_s4_request,
    build_alloc_s6_request,
    build_urgent_read_request,
)

FIELD_WIDTHS = {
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
S4_WIDTHS = {name: FIELD_WIDTHS[name] for name in S4_TASK_FIELDS}
S6_WIDTHS = {name: FIELD_WIDTHS[name] for name in S6_TASK_FIELDS}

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
TXDAT_TASK_FIELDS = (
    "tgtID",
    "srcID",
    "txnID",
    "homeNID",
    "dbID",
    "resp",
    "fwdState",
)
BYPASS0_FIELDS = ("valid", "txnID", "opcode", "data")
BYPASS1_FIELDS = ("valid", "txnID", "opcode", "dataID", "data")


def _seed(request):
    return int(request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1"))))


def _unique(rng, width, used):
    while True:
        value = rng.getrandbits(width)
        if value not in used:
            used.add(value)
            return value


def _rand_data(rng):
    return rng.getrandbits(256)


def _rand_s6_task(rng, *, chi_opcode, reqID=None, txnID=None, **overrides):
    fields = {name: rng.getrandbits(width) for name, width in S6_WIDTHS.items()}
    fields["chiOpcode"] = chi_opcode
    if reqID is not None:
        fields["reqID"] = reqID
    if txnID is not None:
        fields["txnID"] = txnID
    fields.update(overrides)
    return Task(**fields)


def _rand_s4_task(rng, *, chi_opcode, reqID=None, txnID=None, **overrides):
    fields = {name: rng.getrandbits(width) for name, width in S4_WIDTHS.items()}
    fields["chiOpcode"] = chi_opcode
    if reqID is not None:
        fields["reqID"] = reqID
    if txnID is not None:
        fields["txnID"] = txnID
    fields.update(overrides)
    return Task(**fields)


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


def _zero_txdat():
    return {"valid": 0, **{name: 0 for name in TXDAT_TASK_FIELDS}, "data_0": 0, "data_1": 0}


def _zero_bypass():
    return {
        "bypass_data_0": {name: 0 for name in BYPASS0_FIELDS},
        "bypass_data_1": {name: 0 for name in BYPASS1_FIELDS},
    }


def _txreq_from_s6(task):
    return {"valid": 1, **{name: getattr(task, name) for name in S6_TXREQ_FIELDS}}


def _txreq_from_s4(task):
    out = {"valid": 1, **{name: getattr(task, name) for name in S4_TXREQ_PASSTHROUGH}}
    out.update(S4_TXREQ_FORCED)
    return out


def _txreq_from_urgent(urgent):
    out = {"valid": 1, **{name: urgent[name] for name in URGENT_PASSTHROUGH}}
    out.update(URGENT_FIXED)
    return out


def _txdat_from_task(task, *, txnID=None, data_0=0, data_1=0):
    return {
        "valid": 1,
        **{name: getattr(task, name) for name in TXDAT_TASK_FIELDS},
        "txnID": task.txnID if txnID is None else txnID,
        "data_0": data_0,
        "data_1": data_1,
    }


def _bypass_expected(txn_id, data_0, data_1):
    return {
        "bypass_data_0": {
            "valid": 1,
            "txnID": txn_id,
            "opcode": 0x04,
            "data": data_0,
        },
        "bypass_data_1": {
            "valid": 1,
            "txnID": txn_id,
            "opcode": 0x04,
            "dataID": 2,
            "data": data_1,
        },
    }


def _bypass_actual(snapshot):
    return {
        "bypass_data_0": dict(snapshot.bypass_data_0),
        "bypass_data_1": dict(snapshot.bypass_data_1),
    }


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-S6")
async def test_random_alloc_s6_fields_data_and_release(mem_unit_env, mem_unit_model_checker, request):
    """Random s6 task fields and 256-bit data across memInfo, txreq and txdat."""
    rng = Random(_seed(request))
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    used_req = set()
    used_txn = set()

    for index in range(3):
        opcode = 0x1D if index % 2 else 0x01
        task = _rand_s6_task(
            rng,
            chi_opcode=opcode,
            reqID=_unique(rng, 12, used_req),
            txnID=_unique(rng, 12, used_txn),
        )
        data_0 = _rand_data(rng)
        data_1 = _rand_data(rng)
        snap = await mem_unit_env.alloc_s6(task, data_0=data_0, data_1=data_1)
        mem_unit_model_checker.check_snapshot(snap, "M-ALLOC-S6-FIELDS", advance=True)
        mem_unit_env.check(
            "M-ALLOC-S6-SLOT",
            {"slot0": _slot(task)},
            {"slot0": snap.mem_info[0].as_dict()},
        )
        assert snap.valid_slots() == [0]

        mem_unit_env.set_txreq_ready(1)
        txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
        mem_unit_model_checker.check_snapshot(
            txreq_resp.snapshot, "M-ALLOC-S6-PAYLOAD", advance=False
        )
        mem_unit_env.check("M-ALLOC-S6-PAYLOAD", _txreq_from_s6(task), txreq_resp.payload)
        mem_unit_model_checker.check_snapshot(
            txreq_resp.post_snapshot, "M-ALLOC-S6-PAYLOAD", advance=True
        )
        mem_unit_env.set_txreq_ready(0)

        if opcode == 0x1D:
            dbid = _unique(rng, 12, used_txn)
            sn_snap = await mem_unit_env.send_sn_rxrsp(
                txnID=task.reqID, dbID=dbid, opcode=0x05
            )
            mem_unit_model_checker.check_snapshot(sn_snap, "M-ALLOC-S6-PAYLOAD", advance=True)

            mem_unit_env.set_txdat_ready(1)
            txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
            mem_unit_model_checker.check_snapshot(
                txdat_resp.snapshot, "M-ALLOC-S6-DATA", advance=False
            )
            mem_unit_env.check(
                "M-ALLOC-S6-DATA",
                {"data_0": data_0, "data_1": data_1, "txnID": dbid},
                {
                    "data_0": txdat_resp.payload["data_0"],
                    "data_1": txdat_resp.payload["data_1"],
                    "txnID": txdat_resp.payload["txnID"],
                },
            )
            mem_unit_model_checker.check_snapshot(
                txdat_resp.post_snapshot, "M-ALLOC-S6-DATA", advance=True
            )
            mem_unit_env.set_txdat_ready(0)

        released = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(released, "M-ALLOC-S6-COUNT", advance=True)
        assert released.valid_slots() == []

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-S4")
async def test_random_alloc_s4_state_combination_matrix(mem_unit_env, mem_unit_model_checker, request):
    """Random order over all 16 s4 state combinations with random task fields."""
    rng = Random(_seed(request))
    used_req = set()
    used_txn = set()
    combinations = list(range(16))
    rng.shuffle(combinations)

    for combo in combinations:
        await mem_unit_env.reset()
        mem_unit_model_checker.reset()
        mem_unit_env.set_txreq_ready(0)
        mem_unit_env.set_txdat_ready(0)

        s_issueDat = (combo >> 0) & 1
        w_datRsp = (combo >> 1) & 1
        w_dbid = (combo >> 2) & 1
        w_comp = (combo >> 3) & 1
        opcode = (0x1D, 0x01, 0x02, 0x11)[rng.randrange(4)]
        task = _rand_s4_task(
            rng,
            chi_opcode=opcode,
            reqID=_unique(rng, 12, used_req),
            txnID=_unique(rng, 12, used_txn),
        )
        snap = await mem_unit_env.alloc_s4(
            task,
            s_issueDat=s_issueDat,
            w_datRsp=w_datRsp,
            w_dbid=w_dbid,
            w_comp=w_comp,
        )
        mem_unit_model_checker.check_snapshot(snap, "M-ALLOC-S4-STATE", advance=True)
        mem_unit_env.check(
            "M-ALLOC-S4-SLOT",
            {"slot0": _slot(task, w_datRsp=w_datRsp)},
            {"slot0": snap.mem_info[0].as_dict()},
        )
        if w_datRsp:
            mem_unit_env.check("M-ALLOC-S4-FORCED", _txreq_from_s4(task), snap.txreq)
        follow = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(follow, "M-ALLOC-S4-FORCED", advance=True)

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-SIMUL")
async def test_random_alloc_simul_hole_positions(mem_unit_env, mem_unit_model_checker, request):
    """Simultaneous s6+s4 allocations over a random interior hole position."""
    rng = Random(_seed(request))
    used_req = set()
    used_txn = set()
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    hole_slot = rng.randrange(0, 13)
    for _ in range(hole_slot):
        filler = _rand_s4_task(
            rng,
            chi_opcode=0x01,
            reqID=_unique(rng, 12, used_req),
            txnID=_unique(rng, 12, used_txn),
        )
        snap = await mem_unit_env.alloc_s4(
            filler, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0
        )
        mem_unit_model_checker.check_snapshot(snap, "M-ALLOC-SIMUL-HOLE", advance=True)

    middle = _rand_s6_task(
        rng,
        chi_opcode=0x01,
        reqID=_unique(rng, 12, used_req),
        txnID=_unique(rng, 12, used_txn),
    )
    snap = await mem_unit_env.alloc_s6(middle, data_0=_rand_data(rng), data_1=_rand_data(rng))
    mem_unit_model_checker.check_snapshot(snap, "M-ALLOC-SIMUL-HOLE", advance=True)

    tail = _rand_s4_task(
        rng,
        chi_opcode=0x01,
        reqID=_unique(rng, 12, used_req),
        txnID=_unique(rng, 12, used_txn),
    )
    snap = await mem_unit_env.alloc_s4(tail, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
    mem_unit_model_checker.check_snapshot(snap, "M-ALLOC-SIMUL-HOLE", advance=True)
    assert snap.valid_slots() == list(range(hole_slot + 2))

    mem_unit_env.set_txreq_ready(1)
    released = await mem_unit_env.receive("txreq", timeout_cycles=4)
    assert released.payload == _txreq_from_s6(middle)
    mem_unit_model_checker.check_snapshot(
        released.snapshot, "M-ALLOC-SIMUL-HOLE", advance=False
    )
    mem_unit_model_checker.check_snapshot(
        released.post_snapshot, "M-ALLOC-SIMUL-HOLE", advance=True
    )
    mem_unit_env.set_txreq_ready(0)
    occupied = [index for index in range(hole_slot + 2) if index != hole_slot]
    assert released.post_snapshot.valid_slots() == occupied

    s6_task = _rand_s6_task(
        rng,
        chi_opcode=rng.choice((0x01, 0x1D)),
        reqID=_unique(rng, 12, used_req),
        txnID=_unique(rng, 12, used_txn),
    )
    s4_task = _rand_s4_task(
        rng,
        chi_opcode=rng.choice((0x01, 0x02, 0x11)),
        reqID=_unique(rng, 12, used_req),
        txnID=_unique(rng, 12, used_txn),
    )
    r6, _ = await mem_unit_env.offer_together(
        [
            build_alloc_s6_request(
                s6_task, data_0=_rand_data(rng), data_1=_rand_data(rng)
            ),
            build_alloc_s4_request(
                s4_task,
                s_issueDat=rng.getrandbits(1),
                w_datRsp=rng.getrandbits(1),
                w_dbid=rng.getrandbits(1),
                w_comp=rng.getrandbits(1),
            ),
        ]
    )
    snap = r6.snapshot
    expected_slots = sorted(occupied + [hole_slot, hole_slot + 2])
    mem_unit_env.check(
        "M-ALLOC-SIMUL-PAIR",
        {"valid_slots": expected_slots},
        {"valid_slots": snap.valid_slots()},
    )
    mem_unit_env.check(
        "M-ALLOC-SIMUL-FIELDS",
        {
            "s6_slot": {
                "set": s6_task.set,
                "tag": s6_task.tag,
                "reqID": s6_task.reqID,
                "opcode": s6_task.chiOpcode,
            },
            "s4_slot": {
                "set": s4_task.set,
                "tag": s4_task.tag,
                "reqID": s4_task.reqID,
                "opcode": s4_task.chiOpcode,
            },
        },
        {
            "s6_slot": {
                "set": snap.mem_info[hole_slot].set,
                "tag": snap.mem_info[hole_slot].tag,
                "reqID": snap.mem_info[hole_slot].reqID,
                "opcode": snap.mem_info[hole_slot].opcode,
            },
            "s4_slot": {
                "set": snap.mem_info[hole_slot + 2].set,
                "tag": snap.mem_info[hole_slot + 2].tag,
                "reqID": snap.mem_info[hole_slot + 2].reqID,
                "opcode": snap.mem_info[hole_slot + 2].opcode,
            },
        },
    )
    mem_unit_model_checker.check_snapshot(snap, "M-ALLOC-SIMUL-HOLE", advance=True)

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.random
@pytest.mark.scenario("S-STATE-FREE-0X1D-5COND")
async def test_random_state_free_0x1d_condition_subsets(
    mem_unit_env, mem_unit_model_checker, request
):
    """Random 5-condition subsets release only when all completion bits hold."""
    rng = Random(_seed(request))
    used_req = set()
    used_txn = set()
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    count = rng.randint(4, 8)
    states = {}
    for index in range(count):
        state = rng.getrandbits(4)
        s_issueDat = (state >> 0) & 1
        w_datRsp = (state >> 1) & 1
        w_dbid = (state >> 2) & 1
        w_comp = (state >> 3) & 1
        task = _rand_s4_task(
            rng,
            chi_opcode=0x1D,
            reqID=_unique(rng, 12, used_req),
            txnID=_unique(rng, 12, used_txn),
        )
        snap = await mem_unit_env.alloc_s4(
            task,
            s_issueDat=s_issueDat,
            w_datRsp=w_datRsp,
            w_dbid=w_dbid,
            w_comp=w_comp,
        )
        mem_unit_model_checker.check_snapshot(snap, "M-FREE-0X1D-PARTIAL", advance=True)
        states[index] = {
            "s_issueDat": s_issueDat,
            "w_datRsp": w_datRsp,
            "w_dbid": w_dbid,
            "w_comp": w_comp,
        }
    assert snap.valid_slots() == list(range(count))

    mem_unit_env.set_txreq_ready(1)
    mem_unit_env.set_txdat_ready(1)
    for _ in range(2 * count + 4):
        snap = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(snap, "M-FREE-0X1D-COMPLETE", advance=True)
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    expected_released = [
        index
        for index, state in states.items()
        if state["w_datRsp"] == 1
        and state["w_dbid"] == 1
        and state["w_comp"] == 1
    ]
    expected_valid = [index for index in states if index not in expected_released]
    stable = await mem_unit_env.tick(cycles=2)
    mem_unit_env.check(
        "M-FREE-0X1D-COMPLETE",
        {"valid_slots": expected_valid},
        {"valid_slots": stable.valid_slots()},
    )
    mem_unit_env.check(
        "M-FREE-0X1D-ARB-GONE",
        {"released_slots": expected_released},
        {
            "released_slots": [
                index for index in expected_released if index not in stable.valid_slots()
            ]
        },
    )
    mem_unit_model_checker.check_snapshot(stable, "M-FREE-0X1D-PARTIAL", advance=True)

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.random
@pytest.mark.scenario("S-TXREQ-ARB")
async def test_random_txreq_arbiter_candidate_subsets(
    mem_unit_env, mem_unit_model_checker, request
):
    """Random txreq candidate subsets, task fields and ready patterns."""
    rng = Random(_seed(request))
    used_req = set()
    used_txn = set()
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    total = rng.randint(3, 9)
    eligible = {}
    for index in range(total):
        if index < 2 or rng.random() < 0.6:
            task = _rand_s6_task(
                rng,
                chi_opcode=rng.choice((0x01, 0x02, 0x11)),
                reqID=_unique(rng, 12, used_req),
                txnID=_unique(rng, 12, used_txn),
            )
            snap = await mem_unit_env.alloc_s6(
                task, data_0=_rand_data(rng), data_1=_rand_data(rng)
            )
            eligible[index] = task
        else:
            filler = _rand_s4_task(
                rng,
                chi_opcode=0x01,
                reqID=_unique(rng, 12, used_req),
                txnID=_unique(rng, 12, used_txn),
            )
            snap = await mem_unit_env.alloc_s4(
                filler, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0
            )
        mem_unit_model_checker.check_snapshot(snap, "M-TXREQ-ARB-CAND", advance=True)
    assert snap.valid_slots() == list(range(total))
    assert len(eligible) >= 2

    for _ in range(4):
        mem_unit_env.set_txreq_ready(rng.randint(0, 1))
        snap = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(snap, "M-TXREQ-ARB-ROTATE", advance=True)

    by_txn = {task.txnID: task for task in eligible.values()}
    remaining = {
        task.txnID
        for index, task in eligible.items()
        if snap.mem_info[index].valid
    }
    mem_unit_env.set_txreq_ready(1)
    while remaining:
        resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
        assert resp.payload["txnID"] in remaining
        mem_unit_model_checker.check_snapshot(
            resp.snapshot, "M-TXREQ-ARB-FIELDS", advance=False
        )
        mem_unit_env.check(
            "M-TXREQ-ARB-FIELDS",
            _txreq_from_s6(by_txn[resp.payload["txnID"]]),
            resp.payload,
        )
        mem_unit_model_checker.check_snapshot(
            resp.post_snapshot, "M-TXREQ-ARB-ROTATE", advance=True
        )
        remaining = {
            task.txnID
            for index, task in eligible.items()
            if resp.post_snapshot.mem_info[index].valid
        }
    mem_unit_env.set_txreq_ready(0)
    quiet = await mem_unit_env.tick()
    mem_unit_model_checker.check_snapshot(quiet, "M-TXREQ-ARB-NOCAND", advance=True)
    assert quiet.txreq["valid"] == 0

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.random
@pytest.mark.scenario("S-TXREQ-URGENT-DIRECT")
async def test_random_urgent_read_fields_and_override(mem_unit_env, mem_unit_model_checker, request):
    """Random urgentRead fields pass through with fixed encoding and override."""
    rng = Random(_seed(request))
    used_req = set()
    used_txn = set()
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    buffered = None
    if rng.randint(0, 1):
        buffered = _rand_s6_task(
            rng,
            chi_opcode=rng.choice((0x01, 0x1D)),
            reqID=_unique(rng, 12, used_req),
            txnID=_unique(rng, 12, used_txn),
        )
        snap = await mem_unit_env.alloc_s6(
            buffered, data_0=_rand_data(rng), data_1=_rand_data(rng)
        )
        mem_unit_model_checker.check_snapshot(snap, "M-TXREQ-URGENT-NOSIDE", advance=True)

    for _ in range(3):
        urgent = {
            "set": rng.getrandbits(13),
            "bank": rng.getrandbits(2),
            "tag": rng.getrandbits(27),
            "tgtID": rng.getrandbits(11),
            "srcID": rng.getrandbits(11),
            "txnID": _unique(rng, 12, used_txn),
            "pCrdType": rng.getrandbits(4),
        }
        if buffered is not None and (
            urgent["set"],
            urgent["tag"],
        ) == (buffered.set, buffered.tag):
            urgent["tag"] ^= 1
        req = build_urgent_read_request(**urgent)
        expected = _txreq_from_urgent(urgent)

        mem_unit_env.set_txreq_ready(0)
        held = await mem_unit_env.offer(req)
        mem_unit_model_checker.check_snapshot(
            held.snapshot, "M-TXREQ-URGENT-FIELDS", advance=True
        )
        mem_unit_env.check("M-TXREQ-URGENT-OVERRIDE", expected, held.snapshot.txreq)
        mem_unit_env.check(
            "M-TXREQ-URGENT-ENCODING",
            {name: expected[name] for name in URGENT_FIXED},
            {name: held.snapshot.txreq[name] for name in URGENT_FIXED},
        )
        assert held.accepted is False

        mem_unit_env.set_txreq_ready(1)
        accepted = await mem_unit_env.offer(req)
        mem_unit_model_checker.check_snapshot(
            accepted.snapshot, "M-TXREQ-URGENT-DIRECT", advance=True
        )
        assert accepted.accepted is True
        assert accepted.snapshot.txreq == expected
        if buffered is not None:
            mem_unit_env.check(
                "M-TXREQ-URGENT-NOSIDE",
                {"valid": 1, "reqID": buffered.reqID},
                {
                    "valid": accepted.snapshot.mem_info[0].valid,
                    "reqID": accepted.snapshot.mem_info[0].reqID,
                },
            )

        mem_unit_env.set_txreq_ready(0)
        after = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(
            after, "M-TXREQ-URGENT-DIRECT", advance=True
        )

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.random
@pytest.mark.scenario("S-TXREQ-BLOCK")
async def test_random_txreq_respinfo_block(mem_unit_env, mem_unit_model_checker, request):
    """Random respInfo index/target/opcode and mismatch controls against RR."""
    rng = Random(_seed(request))
    used_req = set()
    used_txn = set()
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    count = rng.randint(2, 4)
    candidates = {}
    for index in range(count):
        task = _rand_s6_task(
            rng,
            chi_opcode=0x1D,
            reqID=_unique(rng, 12, used_req),
            txnID=_unique(rng, 12, used_txn),
        )
        snap = await mem_unit_env.alloc_s6(
            task, data_0=_rand_data(rng), data_1=_rand_data(rng)
        )
        mem_unit_model_checker.check_snapshot(
            snap, "M-TXREQ-BLOCK-ADVANCE", advance=True
        )
        candidates[index] = task

    target = candidates[rng.randrange(count)]
    info_index = rng.randrange(16)
    opcode = rng.choice((0x07, 0x26))
    mem_unit_env.set_resp_info(
        info_index,
        valid=1,
        opcode=opcode,
        reqID=target.reqID,
        w_snpRsp=1,
        w_compdata=0,
    )
    for _ in range(3):
        snap = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(
            snap, "M-TXREQ-BLOCK-ADVANCE", advance=True
        )

    variants = [
        dict(valid=0, opcode=opcode, reqID=target.reqID, w_snpRsp=1, w_compdata=0),
        dict(valid=1, opcode=opcode, reqID=target.reqID, w_snpRsp=1, w_compdata=1),
        dict(valid=1, opcode=opcode, reqID=target.reqID, w_snpRsp=0, w_compdata=0),
        dict(valid=1, opcode=0x01, reqID=target.reqID, w_snpRsp=1, w_compdata=0),
        dict(valid=1, opcode=opcode, reqID=target.reqID ^ 1, w_snpRsp=1, w_compdata=0),
    ]
    for variant in rng.sample(variants, 2):
        mem_unit_env.set_resp_info(info_index, **variant)
        snap = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(
            snap, "M-TXREQ-BLOCK-MISMATCH", advance=True
        )

    mem_unit_env.set_resp_info(info_index, valid=0, opcode=0, reqID=0, w_snpRsp=0, w_compdata=0)
    mem_unit_env.set_txreq_ready(1)
    released = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_model_checker.check_snapshot(
        released.snapshot, "M-TXREQ-BLOCK-RELEASE", advance=False
    )
    mem_unit_model_checker.check_snapshot(
        released.post_snapshot, "M-TXREQ-BLOCK-RELEASE", advance=True
    )

    sent = {released.payload["txnID"]}
    assert sent <= {task.txnID for task in candidates.values()}
    for _ in range(count - 1):
        resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
        assert resp.payload["txnID"] not in sent
        sent.add(resp.payload["txnID"])
        mem_unit_model_checker.check_snapshot(
            resp.post_snapshot, "M-TXREQ-BLOCK-ADVANCE", advance=True
        )
    assert sent == {task.txnID for task in candidates.values()}
    mem_unit_env.set_txreq_ready(0)

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.random
@pytest.mark.scenario("S-TXDAT-ARB")
async def test_random_txdat_arbiter_candidate_subsets(
    mem_unit_env, mem_unit_model_checker, request
):
    """Random txdat candidate subsets, hold cycles and ready patterns."""
    rng = Random(_seed(request))
    used_req = set()
    used_txn = set()
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    total = rng.randint(4, 10)
    candidates = {}
    for index in range(total):
        if index < 2 or rng.random() < 0.5:
            task = _rand_s4_task(
                rng,
                chi_opcode=0x1D,
                reqID=_unique(rng, 12, used_req),
                txnID=_unique(rng, 12, used_txn),
            )
            snap = await mem_unit_env.alloc_s4(
                task, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=0
            )
            candidates[index] = task
        else:
            filler = _rand_s4_task(
                rng,
                chi_opcode=0x01,
                reqID=_unique(rng, 12, used_req),
                txnID=_unique(rng, 12, used_txn),
            )
            snap = await mem_unit_env.alloc_s4(
                filler, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0
            )
        mem_unit_model_checker.check_snapshot(snap, "M-TXDAT-ARB-CAND", advance=True)
    assert snap.valid_slots() == list(range(total))
    assert len(candidates) >= 2

    mem_unit_env.set_txreq_ready(1)
    for _ in range(len(candidates) + 1):
        snap = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(snap, "M-TXDAT-ARB-CAND", advance=True)
    mem_unit_env.set_txreq_ready(0)
    for index in candidates:
        assert snap.mem_info[index].valid == 1

    by_txnid = {task.txnID: task for task in candidates.values()}
    remaining = len(candidates)
    mem_unit_env.set_txdat_ready(0)
    for _ in range(2):
        snap = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(snap, "M-TXDAT-ARB-HOLD", advance=True)

    for _ in range(4):
        ready = rng.randint(0, 1)
        mem_unit_env.set_txdat_ready(ready)
        if ready == 1 and snap.txdat["valid"] == 1:
            resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
            task = by_txnid[resp.payload["txnID"]]
            mem_unit_model_checker.check_snapshot(
                resp.snapshot, "M-TXDAT-ARB-FIELDS", advance=False
            )
            mem_unit_env.check(
                "M-TXDAT-ARB-FIELDS",
                _txdat_from_task(task, data_0=0, data_1=0),
                resp.payload,
            )
            remaining -= 1
            snap = resp.post_snapshot
            mem_unit_model_checker.check_snapshot(
                snap, "M-TXDAT-ARB-ROTATE", advance=True
            )
        else:
            snap = await mem_unit_env.tick()
            mem_unit_model_checker.check_snapshot(
                snap, "M-TXDAT-ARB-ROTATE", advance=True
            )

    mem_unit_env.set_txdat_ready(1)
    while remaining > 0:
        resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
        task = by_txnid[resp.payload["txnID"]]
        mem_unit_model_checker.check_snapshot(
            resp.snapshot, "M-TXDAT-ARB-FIELDS", advance=False
        )
        mem_unit_env.check(
            "M-TXDAT-ARB-FIELDS",
            _txdat_from_task(task, data_0=0, data_1=0),
            resp.payload,
        )
        remaining -= 1
        snap = resp.post_snapshot
        mem_unit_model_checker.check_snapshot(snap, "M-TXDAT-ARB-ROTATE", advance=True)
    mem_unit_env.set_txdat_ready(0)
    quiet = await mem_unit_env.tick()
    mem_unit_model_checker.check_snapshot(quiet, "M-TXDAT-ARB-NOCAND", advance=True)
    assert quiet.txdat["valid"] == 0

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.random
@pytest.mark.scenario("S-RESP-SN-OTHER")
async def test_random_resp_sn_other_opcodes(mem_unit_env, mem_unit_model_checker, request):
    """Random non-0x04/05/06 snRxrsp opcodes and mismatches have no effect."""
    rng = Random(_seed(request))
    used_req = set()
    used_txn = set()
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    issued = _rand_s6_task(
        rng,
        chi_opcode=0x1D,
        reqID=_unique(rng, 12, used_req),
        txnID=_unique(rng, 12, used_txn),
    )
    alloc_snap = await mem_unit_env.alloc_s6(
        issued, data_0=_rand_data(rng), data_1=_rand_data(rng)
    )
    mem_unit_model_checker.check_snapshot(alloc_snap, "M-RESP-SN-OTHER", advance=True)
    assert alloc_snap.valid_slots() == [0]
    mem_unit_env.set_txreq_ready(1)
    resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
    mem_unit_model_checker.check_snapshot(resp.post_snapshot, "M-RESP-SN-OTHER", advance=True)
    mem_unit_env.set_txreq_ready(0)

    for _ in range(4):
        opcode = rng.randrange(128)
        while opcode in (0x04, 0x05, 0x06):
            opcode = rng.randrange(128)
        txn_id = (
            issued.reqID
            if rng.randint(0, 1)
            else issued.reqID ^ (1 << rng.randrange(12))
        )
        snap = await mem_unit_env.send_sn_rxrsp(
            txnID=txn_id, dbID=rng.getrandbits(12), opcode=opcode
        )
        mem_unit_model_checker.check_snapshot(snap, "M-RESP-SN-OTHER", advance=True)
        assert snap.mem_info[0].valid == 1

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    no_issue = _rand_s4_task(
        rng,
        chi_opcode=0x1D,
        reqID=_unique(rng, 12, used_req),
        txnID=_unique(rng, 12, used_txn),
    )
    snap = await mem_unit_env.alloc_s4(no_issue, s_issueDat=0, w_datRsp=1, w_dbid=1, w_comp=1)
    mem_unit_model_checker.check_snapshot(
        snap, "M-RESP-SN-NEED-SISSUEREQ", advance=True
    )
    probe = await mem_unit_env.send_sn_rxrsp(
        txnID=no_issue.reqID,
        dbID=rng.getrandbits(12),
        opcode=rng.choice((0x05, 0x06)),
    )
    mem_unit_model_checker.check_snapshot(
        probe, "M-RESP-SN-NEED-SISSUEREQ", advance=True
    )
    assert probe.valid_slots() == [0]
    assert probe.txdat["valid"] == 0

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.random
@pytest.mark.scenario("S-RESP-RNXDAT-BEATS")
@pytest.mark.scenario("S-RESP-RNXDAT-ORDER")
@pytest.mark.scenario("S-STATE-WDATRSP-RNXDAT")
async def test_random_rnrxdat_beats_order_and_data(mem_unit_env, mem_unit_model_checker, request):
    """Random beat order, duplicates and 256-bit data across rnRxdat and txdat."""
    rng = Random(_seed(request))
    used_req = set()
    used_txn = set()
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    for iteration in range(3):
        task = _rand_s4_task(
            rng,
            chi_opcode=0x1D,
            reqID=_unique(rng, 12, used_req),
            txnID=_unique(rng, 12, used_txn),
        )
        snap = await mem_unit_env.alloc_s4(task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0)
        mem_unit_model_checker.check_snapshot(snap, "M-RESP-RNXDAT-BEAT0", advance=True)
        assert snap.valid_slots() == [0]

        order = [0, 1] if rng.randint(0, 1) else [1, 0]
        if iteration == 1:
            order = [order[0], order[0], order[1]]
        expected_data = {0: 0, 1: 0}
        seen = set()
        previous_w = 0
        for beat in order:
            data = _rand_data(rng)
            expected_data[beat] = data
            data_id = 0 if beat == 0 else 2
            resp = await mem_unit_env.send_rn_rxdat(
                txnID=task.reqID, resp=0x4, dataID=data_id, data=data
            )
            if beat in seen:
                mem_unit_env.check(
                    "M-RESP-RNXDAT-DUP",
                    {"w_datRsp": previous_w},
                    {"w_datRsp": resp.mem_info[0].w_datRsp},
                )
            elif seen:
                mem_unit_env.check(
                    "M-RESP-RNXDAT-REV",
                    {"w_datRsp_after_first": previous_w, "w_datRsp_after_second": 1},
                    {
                        "w_datRsp_after_first": previous_w,
                        "w_datRsp_after_second": resp.mem_info[0].w_datRsp,
                    },
                )
            seen.add(beat)
            previous_w = resp.mem_info[0].w_datRsp
            mem_unit_model_checker.check_snapshot(
                resp,
                "M-RESP-RNXDAT-BEAT0" if beat == 0 else "M-RESP-RNXDAT-BEAT1",
                advance=True,
            )
        assert seen == {0, 1}
        assert resp.mem_info[0].w_datRsp == 1

        mem_unit_env.set_txreq_ready(1)
        txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
        mem_unit_model_checker.check_snapshot(
            txreq_resp.post_snapshot, "M-RESP-RNXDAT-BEAT1", advance=True
        )
        mem_unit_env.set_txreq_ready(0)

        dbid = _unique(rng, 12, used_txn)
        sn_snap = await mem_unit_env.send_sn_rxrsp(txnID=task.reqID, dbID=dbid, opcode=0x05)
        mem_unit_model_checker.check_snapshot(sn_snap, "M-RESP-RNXDAT-DATA", advance=True)

        mem_unit_env.set_txdat_ready(1)
        txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
        mem_unit_env.check(
            "M-RESP-RNXDAT-DATA",
            {"data_0": expected_data[0], "data_1": expected_data[1]},
            {
                "data_0": txdat_resp.payload["data_0"],
                "data_1": txdat_resp.payload["data_1"],
            },
        )
        mem_unit_model_checker.check_snapshot(
            txdat_resp.post_snapshot, "M-RESP-RNXDAT-DATA", advance=True
        )
        mem_unit_env.set_txdat_ready(0)
        released = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(released, "M-RESP-RNXDAT-DATA", advance=True)
        assert released.valid_slots() == []

    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.random
@pytest.mark.scenario("S-BYPASS-UR-LOWEST")
async def test_random_bypass_ur_lowest_conflict_subset(
    mem_unit_env, mem_unit_model_checker, request
):
    """Random conflicting slot subsets always pick the lowest 0x1D slot."""
    rng = Random(_seed(request))
    used_req = set()
    used_txn = set()
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    key_set = rng.getrandbits(13)
    key_tag = rng.getrandbits(27)
    total = rng.randint(4, 8)
    kinds = [
        rng.choice(("conflict", "conflict", "same_key_non1d", "other_key_1d"))
        for _ in range(total)
    ]
    if "same_key_non1d" not in kinds:
        kinds[rng.randrange(total)] = "same_key_non1d"
    while kinds.count("conflict") < 2:
        fillers = [index for index, kind in enumerate(kinds) if kind != "conflict"]
        kinds[rng.choice(fillers)] = "conflict"
    if all(kind == "conflict" for kind in kinds):
        kinds[rng.randrange(total)] = "same_key_non1d"
    if kinds[0] == "conflict" and kinds.count("conflict") >= 3 and rng.randint(0, 1):
        kinds[0] = rng.choice(("same_key_non1d", "other_key_1d"))
    conflict_indices = []
    conflict_data = {}
    for index, kind in enumerate(kinds):
        if kind == "conflict":
            task = _rand_s6_task(
                rng,
                chi_opcode=0x1D,
                reqID=_unique(rng, 12, used_req),
                txnID=_unique(rng, 12, used_txn),
                set=key_set,
                tag=key_tag,
            )
            data_0 = _rand_data(rng)
            data_1 = _rand_data(rng)
            snap = await mem_unit_env.alloc_s6(task, data_0=data_0, data_1=data_1)
            conflict_indices.append(index)
            conflict_data[index] = (data_0, data_1)
        elif kind == "same_key_non1d":
            filler = _rand_s6_task(
                rng,
                chi_opcode=rng.choice((0x01, 0x02, 0x11)),
                reqID=_unique(rng, 12, used_req),
                txnID=_unique(rng, 12, used_txn),
                set=key_set,
                tag=key_tag,
            )
            snap = await mem_unit_env.alloc_s6(
                filler, data_0=_rand_data(rng), data_1=_rand_data(rng)
            )
        else:
            filler = _rand_s6_task(
                rng,
                chi_opcode=0x1D,
                reqID=_unique(rng, 12, used_req),
                txnID=_unique(rng, 12, used_txn),
                set=key_set ^ (1 << rng.randrange(13)),
                tag=key_tag,
            )
            snap = await mem_unit_env.alloc_s6(
                filler, data_0=_rand_data(rng), data_1=_rand_data(rng)
            )
        mem_unit_model_checker.check_snapshot(snap, "M-BYPASS-UR-LOWEST", advance=True)
    assert snap.valid_slots() == list(range(total))
    assert len(conflict_indices) >= 2

    lowest = min(conflict_indices)
    low_data_0, low_data_1 = conflict_data[lowest]
    urgent = {
        "set": key_set,
        "bank": rng.getrandbits(2),
        "tag": key_tag,
        "tgtID": rng.getrandbits(11),
        "srcID": rng.getrandbits(11),
        "txnID": _unique(rng, 12, used_txn),
        "pCrdType": rng.getrandbits(4),
    }
    conflict = (await mem_unit_env.offer(build_urgent_read_request(**urgent))).snapshot
    mem_unit_model_checker.check_snapshot(conflict, "M-BYPASS-UR-LOWEST", advance=True)
    mem_unit_env.check(
        "M-BYPASS-UR-LOWEST",
        _bypass_expected(urgent["txnID"], low_data_0, low_data_1),
        _bypass_actual(conflict),
    )
    follow = await mem_unit_env.tick()
    mem_unit_model_checker.check_snapshot(follow, "M-BYPASS-UR-LOWEST", advance=True)
    assert follow.bypass_data_0["valid"] == 0 and follow.bypass_data_1["valid"] == 0

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.random
@pytest.mark.scenario("S-BYPASS-ADDR")
async def test_random_bypass_conflict_key_bits(mem_unit_env, mem_unit_model_checker, request):
    """Random {tag,set} keys: same-key/different-bank conflicts, one-bit differs."""
    rng = Random(_seed(request))
    used_req = set()
    used_txn = set()

    for _ in range(2):
        await mem_unit_env.reset()
        mem_unit_model_checker.reset()
        mem_unit_env.set_txreq_ready(0)
        mem_unit_env.set_txdat_ready(0)

        key_set = rng.getrandbits(13)
        key_tag = rng.getrandbits(27)
        buffered = _rand_s6_task(
            rng,
            chi_opcode=0x1D,
            reqID=_unique(rng, 12, used_req),
            txnID=_unique(rng, 12, used_txn),
            set=key_set,
            tag=key_tag,
        )
        data_0 = _rand_data(rng)
        data_1 = _rand_data(rng)
        snap = await mem_unit_env.alloc_s6(buffered, data_0=data_0, data_1=data_1)
        mem_unit_model_checker.check_snapshot(
            snap, "M-BYPASS-ADDR-SAME-SETDIFFBANK", advance=True
        )

        # urgentRead with same {tag,set} and different bank must conflict.
        urgent_same = {
            "set": key_set,
            "bank": buffered.bank ^ rng.choice((1, 2, 3)),
            "tag": key_tag,
            "tgtID": rng.getrandbits(11),
            "srcID": rng.getrandbits(11),
            "txnID": _unique(rng, 12, used_txn),
            "pCrdType": rng.getrandbits(4),
        }
        same_snap = (
            await mem_unit_env.offer(build_urgent_read_request(**urgent_same))
        ).snapshot
        mem_unit_model_checker.check_snapshot(
            same_snap, "M-BYPASS-ADDR-SAME-SETDIFFBANK", advance=True
        )
        mem_unit_env.check(
            "M-BYPASS-ADDR-SAME-SETDIFFBANK",
            _bypass_expected(urgent_same["txnID"], data_0, data_1),
            _bypass_actual(same_snap),
        )
        follow = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(
            follow, "M-BYPASS-ADDR-SAME-SETDIFFBANK", advance=True
        )

        # s4 0x04 with same {tag,set} and different bank/off must conflict.
        s4_same = _rand_s4_task(
            rng,
            chi_opcode=0x04,
            reqID=_unique(rng, 12, used_req),
            txnID=_unique(rng, 12, used_txn),
            set=key_set,
            tag=key_tag,
            bank=buffered.bank ^ rng.choice((1, 2, 3)),
            off=buffered.off ^ rng.choice((1, 2, 3)),
        )
        s4_snap = (
            await mem_unit_env.offer(
                build_alloc_s4_request(
                    s4_same, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
                )
            )
        ).snapshot
        mem_unit_model_checker.check_snapshot(
            s4_snap, "M-BYPASS-ADDR-SAME-SETDIFFBANK", advance=True
        )
        mem_unit_env.check(
            "M-BYPASS-ADDR-SAME-SETDIFFBANK",
            {
                "bypass": _bypass_expected(s4_same.txnID, data_0, data_1),
                "mem_info": _mem_info({0: _slot(buffered)}),
            },
            {
                "bypass": _bypass_actual(s4_snap),
                "mem_info": s4_snap.mem_info_dicts(),
            },
        )

        # A single-bit {tag,set} difference must not conflict for urgentRead.
        bit = rng.randrange(13 + 27)
        if bit < 13:
            diff_set = key_set ^ (1 << bit)
            diff_tag = key_tag
        else:
            diff_set = key_set
            diff_tag = key_tag ^ (1 << (bit - 13))
        urgent_diff = {
            "set": diff_set,
            "bank": rng.getrandbits(2),
            "tag": diff_tag,
            "tgtID": rng.getrandbits(11),
            "srcID": rng.getrandbits(11),
            "txnID": _unique(rng, 12, used_txn),
            "pCrdType": rng.getrandbits(4),
        }
        diff_snap = (
            await mem_unit_env.offer(build_urgent_read_request(**urgent_diff))
        ).snapshot
        mem_unit_model_checker.check_snapshot(
            diff_snap, "M-BYPASS-ADDR-SAME-SETDIFFBANK", advance=True
        )
        mem_unit_env.check(
            "M-BYPASS-ADDR-SAME-SETDIFFBANK",
            {"bypass_valid": [0, 0], "txreq": _txreq_from_urgent(urgent_diff)},
            {
                "bypass_valid": [
                    diff_snap.bypass_data_0["valid"],
                    diff_snap.bypass_data_1["valid"],
                ],
                "txreq": dict(diff_snap.txreq),
            },
        )

        # A single-bit {tag,set} difference must not conflict for s4 0x04.
        s4_diff = _rand_s4_task(
            rng,
            chi_opcode=0x04,
            reqID=_unique(rng, 12, used_req),
            txnID=_unique(rng, 12, used_txn),
            set=diff_set,
            tag=diff_tag,
        )
        s4_diff_snap = (
            await mem_unit_env.offer(
                build_alloc_s4_request(
                    s4_diff, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
                )
            )
        ).snapshot
        mem_unit_model_checker.check_snapshot(
            s4_diff_snap, "M-BYPASS-ADDR-SAME-SETDIFFBANK", advance=True
        )
        mem_unit_env.check(
            "M-BYPASS-ADDR-SAME-SETDIFFBANK",
            {
                "bypass_valid": [0, 0],
                "slot1": _slot(s4_diff),
            },
            {
                "bypass_valid": [
                    s4_diff_snap.bypass_data_0["valid"],
                    s4_diff_snap.bypass_data_1["valid"],
                ],
                "slot1": s4_diff_snap.mem_info[1].as_dict(),
            },
        )

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.random
@pytest.mark.scenario("S-MEMINFO")
async def test_random_meminfo_mixed_sequence(mem_unit_env, mem_unit_model_checker, request):
    """Random mixed alloc/state/response/release sequence checked every cycle."""
    rng = Random(_seed(request))
    used_req = set()
    used_txn = set()
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    count = rng.randint(4, 7)
    live = {}
    for index in range(count):
        kind = rng.choice(("s6_1d", "s6_other", "s4_1d", "s4_other"))
        reqID = _unique(rng, 12, used_req)
        txnID = _unique(rng, 12, used_txn)
        if kind == "s6_1d":
            task = _rand_s6_task(rng, chi_opcode=0x1D, reqID=reqID, txnID=txnID)
            snap = await mem_unit_env.alloc_s6(
                task, data_0=_rand_data(rng), data_1=_rand_data(rng)
            )
        elif kind == "s6_other":
            task = _rand_s6_task(
                rng,
                chi_opcode=rng.choice((0x01, 0x02, 0x11)),
                reqID=reqID,
                txnID=txnID,
            )
            snap = await mem_unit_env.alloc_s6(
                task, data_0=_rand_data(rng), data_1=_rand_data(rng)
            )
        else:
            task = _rand_s4_task(
                rng,
                chi_opcode=0x1D if kind == "s4_1d" else 0x01,
                reqID=reqID,
                txnID=txnID,
            )
            state = rng.getrandbits(4)
            snap = await mem_unit_env.alloc_s4(
                task,
                s_issueDat=(state >> 0) & 1,
                w_datRsp=(state >> 1) & 1,
                w_dbid=(state >> 2) & 1,
                w_comp=(state >> 3) & 1,
            )
        mem_unit_model_checker.check_snapshot(snap, "M-MEMINFO-ALLOC", advance=True)
        mem_unit_env.check(
            "M-MEMINFO-UNCHANGED",
            {"untouched_zero": [_zero_slot() for _ in range(15 - index)]},
            {
                "untouched_zero": [
                    slot.as_dict() for slot in snap.mem_info[index + 1 :]
                ]
            },
        )
        live[index] = task

    for _ in range(5):
        task = live[rng.choice(list(live.keys()))]
        op = rng.choice(
            ("sn05", "sn06", "sn04", "sn_other", "rnbeat", "rnrsp", "urgent", "idle")
        )
        if op == "sn05":
            snap = await mem_unit_env.send_sn_rxrsp(
                txnID=task.reqID, dbID=_unique(rng, 12, used_txn), opcode=0x05
            )
        elif op == "sn06":
            snap = await mem_unit_env.send_sn_rxrsp(
                txnID=task.reqID, dbID=_unique(rng, 12, used_txn), opcode=0x06
            )
        elif op == "sn04":
            snap = await mem_unit_env.send_sn_rxrsp(
                txnID=task.reqID, dbID=0, opcode=0x04
            )
        elif op == "sn_other":
            snap = await mem_unit_env.send_sn_rxrsp(
                txnID=task.reqID ^ 1, dbID=0, opcode=0x11
            )
        elif op == "rnbeat":
            snap = await mem_unit_env.send_rn_rxdat(
                txnID=task.reqID,
                resp=0x4,
                dataID=rng.choice((0, 2)),
                data=_rand_data(rng),
            )
        elif op == "rnrsp":
            snap = await mem_unit_env.send_rn_rxrsp(txnID=task.reqID)
        elif op == "urgent":
            urgent = {
                "set": task.set,
                "bank": rng.getrandbits(2),
                "tag": task.tag,
                "tgtID": rng.getrandbits(11),
                "srcID": rng.getrandbits(11),
                "txnID": _unique(rng, 12, used_txn),
                "pCrdType": rng.getrandbits(4),
            }
            snap = (
                await mem_unit_env.offer(build_urgent_read_request(**urgent))
            ).snapshot
        else:
            mem_unit_env.set_txreq_ready(rng.randint(0, 1))
            mem_unit_env.set_txdat_ready(rng.randint(0, 1))
            snap = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(snap, "M-MEMINFO-STATE", advance=True)

    mem_unit_env.set_txreq_ready(1)
    mem_unit_env.set_txdat_ready(1)
    for _ in range(12):
        snap = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(snap, "M-MEMINFO-FREE", advance=True)
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    stable = await mem_unit_env.tick(cycles=2)
    mem_unit_model_checker.check_snapshot(stable, "M-MEMINFO-FREE", advance=True)

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.random
@pytest.mark.scenario("S-RESET")
async def test_random_reset_from_active_state(mem_unit_env, mem_unit_model_checker, request):
    """Random active state and reset duration clear state and restart arbiters."""
    rng = Random(_seed(request))
    used_req = set()
    used_txn = set()
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    count = rng.randint(3, 6)
    tasks = {}
    for index in range(count):
        kind = rng.choice(("s6_1d", "s6_other", "s4_1d"))
        reqID = _unique(rng, 12, used_req)
        txnID = _unique(rng, 12, used_txn)
        if kind == "s6_1d":
            task = _rand_s6_task(rng, chi_opcode=0x1D, reqID=reqID, txnID=txnID)
            snap = await mem_unit_env.alloc_s6(
                task, data_0=_rand_data(rng), data_1=_rand_data(rng)
            )
        elif kind == "s6_other":
            task = _rand_s6_task(rng, chi_opcode=0x01, reqID=reqID, txnID=txnID)
            snap = await mem_unit_env.alloc_s6(
                task, data_0=_rand_data(rng), data_1=_rand_data(rng)
            )
        else:
            task = _rand_s4_task(rng, chi_opcode=0x1D, reqID=reqID, txnID=txnID)
            snap = await mem_unit_env.alloc_s4(
                task,
                s_issueDat=rng.getrandbits(1),
                w_datRsp=1,
                w_dbid=rng.getrandbits(1),
                w_comp=rng.getrandbits(1),
            )
        mem_unit_model_checker.check_snapshot(snap, "M-RESET-REALLOC", advance=True)
        tasks[index] = task

    for _ in range(3):
        mem_unit_env.set_txreq_ready(rng.randint(0, 1))
        mem_unit_env.set_txdat_ready(rng.randint(0, 1))
        snap = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(snap, "M-RESET-REALLOC", advance=True)

    live_1d = [task for task in tasks.values() if task.chiOpcode == 0x1D]
    if live_1d:
        target = rng.choice(live_1d)
        urgent = {
            "set": target.set,
            "bank": rng.getrandbits(2),
            "tag": target.tag,
            "tgtID": rng.getrandbits(11),
            "srcID": rng.getrandbits(11),
            "txnID": _unique(rng, 12, used_txn),
            "pCrdType": rng.getrandbits(4),
        }
        snap = (await mem_unit_env.offer(build_urgent_read_request(**urgent))).snapshot
        mem_unit_model_checker.check_snapshot(snap, "M-RESET-REALLOC", advance=True)

    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)
    base = len(mem_unit_env.history)
    cycles = rng.randint(1, 3)
    cleared = await mem_unit_env.reset(cycles=cycles)
    mem_unit_model_checker.reset()
    assert len(mem_unit_env.history) == base + cycles + 1
    zero_bypass = _zero_bypass()
    zero_outputs = {
        "txreq": _zero_txreq(),
        "txdat": _zero_txdat(),
        "urgent_read_ready": 0,
    }
    for snap in mem_unit_env.history[base : base + cycles + 1]:
        mem_unit_env.check(
            "M-RESET-CLEAR",
            {
                "mem_info": _mem_info({}),
                "bypass_data_0": zero_bypass["bypass_data_0"],
                "bypass_data_1": zero_bypass["bypass_data_1"],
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
                "urgent_read_ready": int(snap.urgent_read_ready),
            },
        )
    mem_unit_model_checker.check_snapshot(cleared, "M-RESET-CLEAR", advance=False)

    new_a = _rand_s6_task(
        rng,
        chi_opcode=0x1D,
        reqID=_unique(rng, 12, used_req),
        txnID=_unique(rng, 12, used_txn),
    )
    snap_a = await mem_unit_env.alloc_s6(new_a, data_0=_rand_data(rng), data_1=_rand_data(rng))
    mem_unit_model_checker.check_snapshot(snap_a, "M-RESET-REALLOC", advance=True)
    mem_unit_env.check(
        "M-RESET-REALLOC",
        {"slot0": _slot(new_a)},
        {"slot0": snap_a.mem_info[0].as_dict()},
    )

    new_b = _rand_s4_task(
        rng,
        chi_opcode=0x1D,
        reqID=_unique(rng, 12, used_req),
        txnID=_unique(rng, 12, used_txn),
    )
    snap_b = await mem_unit_env.alloc_s4(
        new_b, s_issueDat=0, w_datRsp=1, w_dbid=0, w_comp=0
    )
    mem_unit_model_checker.check_snapshot(snap_b, "M-RESET-ARB", advance=True)
    mem_unit_env.check_txreq("M-RESET-ARB", _txreq_from_s6(new_a), snap_b)

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )
