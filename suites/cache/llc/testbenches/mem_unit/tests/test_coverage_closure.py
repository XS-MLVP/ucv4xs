"""Directed real-DUT closure cases for native line, branch and toggle gaps.

These cases exercise every physical slot through the same shared environment and
independent reference model used by the scenario suite.  They add no new
requirements or coverage goals; they only drive legal histories that reach
high-numbered slots, response-state transitions, bypass priority chains and
full-width input values which the baseline directed/random suites left at zero.
"""

import pytest

from suites.cache.llc.testbenches.mem_unit.env import (
    S4_TASK_FIELDS,
    S6_TASK_FIELDS,
    Task,
    build_alloc_s4_request,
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
TXDAT_TASK_FIELDS = (
    "tgtID",
    "srcID",
    "txnID",
    "homeNID",
    "dbID",
    "resp",
    "fwdState",
)

DATA_ALL_ONES = (1 << 256) - 1


def _task(channel, *, index=0, opcode=0x1D):
    """Build a unique legal task with all auxiliary fields populated."""
    if channel == "s4":
        fields = {name: 0 for name in S4_TASK_FIELDS}
        fields.update(
            {
                "set": 0x100 + index,
                "bank": index & 0x3,
                "tag": 0x200 + index,
                "off": index & 0x3F,
                "size": index & 0x7,
                "refillTask": index & 0x1,
                "bufID": index & 0xF,
                "reqID": 0x300 + index,
                "replSnp": (index >> 1) & 0x1,
                "snpVec_0": (index >> 2) & 0x1,
                "tgtID": 0x400 + index,
                "srcID": 0x500 + index,
                "txnID": 0x600 + index,
                "homeNID": 0x700 + index,
                "dbID": 0x800 + index,
                "fwdNID": 0x100 + index,
                "fwdTxnID": 0xA00 + index,
                "chiOpcode": opcode,
                "resp": index & 0x7,
                "fwdState": index & 0x7,
                "pCrdType": index & 0xF,
                "retToSrc": (index >> 3) & 0x1,
                "doNotGoToSD": (index >> 2) & 0x1,
            }
        )
        return Task(**fields)

    fields = {
        name: ((1 << FIELD_WIDTHS[name]) - 1) if name not in {"reqID", "txnID"} else 0
        for name in S6_TASK_FIELDS
    }
    fields.update(
        {
            "set": 0x100 + index,
            "bank": index & 0x3,
            "tag": 0x200 + index,
            "reqID": 0x300 + index,
            "txnID": 0x600 + index,
            "chiOpcode": opcode,
        }
    )
    return Task(**fields)


def _max_task(channel):
    fields = {
        name: (1 << FIELD_WIDTHS[name]) - 1
        for name in (S4_TASK_FIELDS if channel == "s4" else S6_TASK_FIELDS)
    }
    return Task(**fields)


def _slot(task, *, w_datRsp):
    return {
        "valid": 1,
        "set": task.set,
        "tag": task.tag,
        "opcode": task.chiOpcode,
        "reqID": task.reqID,
        "w_datRsp": w_datRsp,
    }


def _txreq_from_s6(task):
    return {"valid": 1, **{name: getattr(task, name) for name in S6_TXREQ_FIELDS}}


def _txreq_from_s4(task):
    out = {"valid": 1, **{name: getattr(task, name) for name in S4_TXREQ_PASSTHROUGH}}
    out.update(S4_TXREQ_FORCED)
    return out


def _txdat(task, *, txn_id, data_0, data_1):
    return {
        "valid": 1,
        **{name: getattr(task, name) for name in TXDAT_TASK_FIELDS},
        "txnID": txn_id,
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


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-S6")
@pytest.mark.scenario("S-STATE-WCOMP-SN")
@pytest.mark.scenario("S-STATE-ISSUEDAT-TX")
@pytest.mark.scenario("S-MEMINFO")
@pytest.mark.scenario("S-RESET")
async def test_coverage_all_slots_s6_data_and_reset(mem_unit_env, mem_unit_model_checker):
    """Fill all 16 s6 slots with all-ones data, then check txdat and reset."""
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    tasks = [_task("s6", index=index, opcode=0x1D) for index in range(16)]
    last = None
    for index, task in enumerate(tasks):
        last = await mem_unit_env.alloc_s6(task, DATA_ALL_ONES, DATA_ALL_ONES)
        mem_unit_model_checker.check_snapshot(last, "M-ALLOC-S6-DATA", advance=True)
        mem_unit_env.check(
            "M-ALLOC-S6-COUNT",
            {"valid_slots": list(range(index + 1))},
            {"valid_slots": last.valid_slots()},
        )

    mem_unit_env.check(
        "M-MEMINFO-ALLOC",
        [_slot(task, w_datRsp=1) for task in tasks],
        last.mem_info_dicts(),
    )

    # Complete every candidate through txreq, snRxrsp and txdat so every
    # FastArbiter input bus and all-ones 256-bit data path is observed.
    by_txn_id = {task.txnID: (slot, task) for slot, task in enumerate(tasks)}
    for _ in tasks:
        mem_unit_env.set_txreq_ready(1)
        txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
        selected = by_txn_id.get(txreq_resp.snapshot.txreq["txnID"])
        assert selected is not None, (
            f"unexpected txreq txnID {txreq_resp.snapshot.txreq['txnID']:#x}"
        )
        slot, selected_task = selected
        mem_unit_model_checker.check_snapshot(
            txreq_resp.snapshot, "M-ALLOC-S6-PAYLOAD", advance=False
        )
        mem_unit_env.check_txreq(
            "M-ALLOC-S6-PAYLOAD", _txreq_from_s6(selected_task), txreq_resp.snapshot
        )
        mem_unit_model_checker.check_snapshot(
            txreq_resp.post_snapshot, "M-ALLOC-S6-PAYLOAD", advance=True
        )
        mem_unit_env.set_txreq_ready(0)

        dbid = (1 << FIELD_WIDTHS["dbID"]) - 1
        sn_snap = await mem_unit_env.send_sn_rxrsp(
            txnID=selected_task.reqID, dbID=dbid, opcode=0x05
        )
        mem_unit_model_checker.check_snapshot(sn_snap, "M-STATE-WCOMP-05", advance=True)

        mem_unit_env.set_txdat_ready(1)
        txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
        expected_txdat = _txdat(
            selected_task, txn_id=dbid, data_0=DATA_ALL_ONES, data_1=DATA_ALL_ONES
        )
        mem_unit_env.check_txdat("M-ALLOC-S6-DATA", expected_txdat, txdat_resp.snapshot)
        mem_unit_model_checker.check_snapshot(
            txdat_resp.snapshot, "M-ALLOC-S6-DATA", advance=False
        )
        mem_unit_model_checker.check_snapshot(
            txdat_resp.post_snapshot, "M-ALLOC-S6-DATA", advance=True
        )
        mem_unit_env.set_txdat_ready(0)
        released = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(
            released, "M-STATE-ISSUEDAT-FREE", advance=True
        )
        assert slot not in released.valid_slots()

    reset_snapshot = await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.check(
        "M-RESET-CLEAR",
        {"valid_slots": [], "txreq_valid": 0, "txdat_valid": 0},
        {
            "valid_slots": reset_snapshot.valid_slots(),
            "txreq_valid": reset_snapshot.txreq["valid"],
            "txdat_valid": reset_snapshot.txdat["valid"],
        },
    )

    # A second all-ones pass drives every bit of every per-slot task field,
    # including opcode bits which the 0x1D txdat pass deliberately leaves zero.
    max_s6 = _max_task("s6")
    for _ in range(16):
        snap = await mem_unit_env.alloc_s6(max_s6, DATA_ALL_ONES, DATA_ALL_ONES)
        mem_unit_model_checker.check_snapshot(snap, "M-ALLOC-S6-FIELDS", advance=True)
    final_reset = await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    assert final_reset.valid_slots() == []

    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-S4")
@pytest.mark.scenario("S-STATE-WDATRSP-RNXDAT")
@pytest.mark.scenario("S-STATE-WCOMP-SN")
@pytest.mark.scenario("S-STATE-ISSUEDAT-TX")
@pytest.mark.scenario("S-RESP-RNXDAT-BEATS")
@pytest.mark.scenario("S-TXREQ-ARB")
@pytest.mark.scenario("S-TXDAT-ARB")
async def test_coverage_all_slots_response_state_chains(mem_unit_env, mem_unit_model_checker):
    """Complete every physical slot through rnRxdat, txreq, snRxrsp and txdat."""
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    tasks = [_task("s4", index=index, opcode=0x1D) for index in range(16)]
    for task in tasks:
        snap = await mem_unit_env.alloc_s4(
            task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0
        )
        mem_unit_model_checker.check_snapshot(snap, "M-ALLOC-S4-STATE", advance=True)

    for index, task in enumerate(tasks):
        data_0 = DATA_ALL_ONES ^ (1 << index)
        data_1 = (1 << (255 - index)) | 0x1

        beat0 = await mem_unit_env.send_rn_rxdat(
            txnID=task.reqID, resp=0x4, dataID=0, data=data_0
        )
        mem_unit_model_checker.check_snapshot(beat0, "M-RESP-RNXDAT-BEAT0", advance=True)

        beat1 = await mem_unit_env.send_rn_rxdat(
            txnID=task.reqID, resp=0x4, dataID=2, data=data_1
        )
        mem_unit_model_checker.check_snapshot(beat1, "M-RESP-RNXDAT-BEAT1", advance=True)
        mem_unit_env.check(
            "M-STATE-WDATRSP-DONE",
            {"w_datRsp": 1},
            {"w_datRsp": beat1.mem_info[index].w_datRsp},
        )

        mem_unit_env.set_txreq_ready(1)
        txreq_resp = await mem_unit_env.receive("txreq", timeout_cycles=4)
        mem_unit_env.check_txreq(
            "M-TXREQ-ARB-FIELDS", _txreq_from_s4(task), txreq_resp.snapshot
        )
        mem_unit_model_checker.check_snapshot(
            txreq_resp.snapshot, "M-TXREQ-ARB-FIELDS", advance=False
        )
        mem_unit_model_checker.check_snapshot(
            txreq_resp.post_snapshot, "M-TXREQ-ARB-FIELDS", advance=True
        )
        mem_unit_env.set_txreq_ready(0)

        dbid = 0x800 + index
        sn_snap = await mem_unit_env.send_sn_rxrsp(
            txnID=task.reqID, dbID=dbid, opcode=0x05
        )
        mem_unit_model_checker.check_snapshot(sn_snap, "M-STATE-WCOMP-05", advance=True)

        mem_unit_env.set_txdat_ready(1)
        txdat_resp = await mem_unit_env.receive("txdat", timeout_cycles=4)
        mem_unit_env.check_txdat(
            "M-TXDAT-ARB-FIELDS",
            _txdat(task, txn_id=dbid, data_0=data_0, data_1=data_1),
            txdat_resp.snapshot,
        )
        mem_unit_model_checker.check_snapshot(
            txdat_resp.snapshot, "M-TXDAT-ARB-FIELDS", advance=False
        )
        mem_unit_model_checker.check_snapshot(
            txdat_resp.post_snapshot, "M-STATE-ISSUEDAT-FREE", advance=True
        )
        mem_unit_env.set_txdat_ready(0)
        released = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(
            released, "M-STATE-ISSUEDAT-FREE", advance=True
        )
        assert index not in released.valid_slots()

    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-BYPASS-UR-LOWEST")
@pytest.mark.scenario("S-BYPASS-S4-BUFFERED")
@pytest.mark.scenario("S-BYPASS-ADDR")
async def test_coverage_all_slots_bypass_priority_chains(mem_unit_env, mem_unit_model_checker):
    """Place the only conflicting slot at every index for urgent and s4 bypass."""
    for target in range(16):
        await mem_unit_env.reset()
        mem_unit_model_checker.reset()
        mem_unit_env.set_txreq_ready(0)
        mem_unit_env.set_txdat_ready(0)

        key_set = 0x500 + target
        key_tag = 0x1000 + target
        target_data_0 = DATA_ALL_ONES ^ (1 << target)
        target_data_1 = DATA_ALL_ONES ^ (1 << (255 - target))
        target_task = _task("s6", index=target, opcode=0x1D)
        target_task = Task(
            **{
                **target_task.s6_dict(),
                "set": key_set,
                "tag": key_tag,
            }
        )

        for slot in range(16):
            if slot == target:
                snap = await mem_unit_env.alloc_s6(
                    target_task, target_data_0, target_data_1
                )
                mem_unit_model_checker.check_snapshot(snap, "M-BYPASS-UR-LOWEST", advance=True)
            else:
                filler = Task(
                    **{
                        **_task("s4", index=slot, opcode=0x01).s4_dict(),
                        "set": key_set ^ 0x1,
                        "tag": key_tag ^ 0x2,
                    }
                )
                snap = await mem_unit_env.alloc_s4(
                    filler, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0
                )
                mem_unit_model_checker.check_snapshot(snap, "M-BYPASS-UR-LOWEST", advance=True)

        urgent = {
            "set": key_set,
            "bank": target & 0x3,
            "tag": key_tag,
            "tgtID": 0x200 + target,
            "srcID": 0x300 + target,
            "txnID": (1 << FIELD_WIDTHS["txnID"]) - 1,
            "pCrdType": target & 0xF,
        }
        urgent_snap = (await mem_unit_env.offer(build_urgent_read_request(**urgent))).snapshot
        mem_unit_model_checker.check_snapshot(
            urgent_snap, "M-BYPASS-UR-LOWEST", advance=True
        )
        mem_unit_env.check(
            "M-BYPASS-UR-LOWEST",
            _bypass_expected(urgent["txnID"], target_data_0, target_data_1),
            _bypass_actual(urgent_snap),
        )
        follow = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(follow, "M-BYPASS-UR-LOWEST", advance=True)
        assert follow.bypass_data_0["valid"] == 0
        assert follow.bypass_data_1["valid"] == 0

        s4_bypass = _task("s4", index=target + 0x20, opcode=0x04)
        s4_bypass = Task(
            **{
                **s4_bypass.s4_dict(),
                "set": key_set,
                "tag": key_tag,
                "bank": (target + 1) & 0x3,
                "txnID": (1 << FIELD_WIDTHS["txnID"]) - 1,
            }
        )
        s4_snap = (
            await mem_unit_env.offer(
                build_alloc_s4_request(
                    s4_bypass,
                    s_issueDat=0,
                    w_datRsp=1,
                    w_dbid=0,
                    w_comp=0,
                )
            )
        ).snapshot
        mem_unit_model_checker.check_snapshot(s4_snap, "M-BYPASS-S4-DATA", advance=True)
        mem_unit_env.check(
            "M-BYPASS-S4-NOALLOC",
            {"valid_slots": list(range(16))},
            {"valid_slots": s4_snap.valid_slots()},
        )
        mem_unit_env.check(
            "M-BYPASS-S4-DATA",
            _bypass_expected(s4_bypass.txnID, target_data_0, target_data_1),
            _bypass_actual(s4_snap),
        )
        follow = await mem_unit_env.tick()
        mem_unit_model_checker.check_snapshot(follow, "M-BYPASS-S4-DATA", advance=True)

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-S6")
@pytest.mark.scenario("S-ALLOC-S4")
@pytest.mark.scenario("S-TXREQ-URGENT-DIRECT")
@pytest.mark.scenario("S-RESP-SN-OTHER")
@pytest.mark.scenario("S-RESP-RNXDAT-NOMATCH")
@pytest.mark.scenario("S-RESP-RNXRSP")
@pytest.mark.scenario("S-TXREQ-BLOCK")
async def test_coverage_full_width_inputs_and_respinfo_scan(mem_unit_env, mem_unit_model_checker):
    """Toggle every input-field width and scan all 16 respInfo entries."""
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    max_s6 = _max_task("s6")
    s6_snap = await mem_unit_env.alloc_s6(max_s6, DATA_ALL_ONES, DATA_ALL_ONES)
    mem_unit_model_checker.check_snapshot(s6_snap, "M-ALLOC-S6-FIELDS", advance=True)
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()

    max_s4 = _max_task("s4")
    s4_snap = await mem_unit_env.alloc_s4(
        max_s4, s_issueDat=1, w_datRsp=1, w_dbid=1, w_comp=1
    )
    mem_unit_model_checker.check_snapshot(s4_snap, "M-ALLOC-S4-STATE", advance=True)
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()

    urgent = {
        "set": (1 << FIELD_WIDTHS["set"]) - 1,
        "bank": (1 << FIELD_WIDTHS["bank"]) - 1,
        "tag": (1 << FIELD_WIDTHS["tag"]) - 1,
        "tgtID": (1 << FIELD_WIDTHS["tgtID"]) - 1,
        "srcID": (1 << FIELD_WIDTHS["srcID"]) - 1,
        "txnID": (1 << FIELD_WIDTHS["txnID"]) - 1,
        "pCrdType": (1 << FIELD_WIDTHS["pCrdType"]) - 1,
    }
    urgent_snap = (await mem_unit_env.offer(build_urgent_read_request(**urgent))).snapshot
    mem_unit_model_checker.check_snapshot(
        urgent_snap, "M-TXREQ-URGENT-FIELDS", advance=True
    )
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()

    no_match_sn = await mem_unit_env.send_sn_rxrsp(
        txnID=(1 << FIELD_WIDTHS["reqID"]) - 1,
        dbID=(1 << FIELD_WIDTHS["dbID"]) - 1,
        opcode=(1 << FIELD_WIDTHS["chiOpcode"]) - 1,
    )
    mem_unit_model_checker.check_snapshot(no_match_sn, "M-RESP-SN-OTHER", advance=True)

    no_match_dat = await mem_unit_env.send_rn_rxdat(
        txnID=(1 << FIELD_WIDTHS["reqID"]) - 1,
        resp=(1 << FIELD_WIDTHS["resp"]) - 1,
        dataID=0x3,
        data=DATA_ALL_ONES,
    )
    mem_unit_model_checker.check_snapshot(
        no_match_dat, "M-RESP-RNXDAT-NOMATCH", advance=True
    )

    no_match_rsp = await mem_unit_env.send_rn_rxrsp(
        txnID=(1 << FIELD_WIDTHS["reqID"]) - 1
    )
    mem_unit_model_checker.check_snapshot(
        no_match_rsp, "M-RESP-RNXRSP-NOMATCH", advance=True
    )

    for index in range(16):
        mem_unit_env.set_resp_info(
            index,
            valid=1,
            opcode=(1 << FIELD_WIDTHS["chiOpcode"]) - 1,
            reqID=(1 << FIELD_WIDTHS["reqID"]) - 1,
            w_snpRsp=1,
            w_compdata=1,
        )
    all_ones = await mem_unit_env.tick()
    mem_unit_model_checker.check_snapshot(all_ones, "M-TXREQ-BLOCK-SCOPE", advance=True)

    for index in range(16):
        mem_unit_env.set_resp_info(
            index,
            valid=0,
            opcode=0,
            reqID=0,
            w_snpRsp=0,
            w_compdata=0,
        )
    all_zero = await mem_unit_env.tick()
    mem_unit_model_checker.check_snapshot(all_zero, "M-TXREQ-BLOCK-SCOPE", advance=True)

    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )


@pytest.mark.api
@pytest.mark.scenario("S-STATE-FREE-0X1D-RNXRSP")
async def test_coverage_all_slots_rnrxrsp_priority_chain(mem_unit_env, mem_unit_model_checker):
    """Release each physical slot through the full rnRxrsp match priority chain."""
    await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    mem_unit_env.set_txreq_ready(0)
    mem_unit_env.set_txdat_ready(0)

    tasks = [_task("s4", index=index, opcode=0x1D) for index in range(16)]
    for index, task in enumerate(tasks):
        snap = await mem_unit_env.alloc_s4(
            task, s_issueDat=0, w_datRsp=0, w_dbid=0, w_comp=0
        )
        mem_unit_model_checker.check_snapshot(snap, "M-FREE-0X1D-RNXRSP", advance=True)
        mem_unit_env.check(
            "M-FREE-0X1D-RNXRSP",
            {"valid_slots": list(range(index + 1))},
            {"valid_slots": snap.valid_slots()},
        )

    for index, task in enumerate(tasks):
        released = await mem_unit_env.send_rn_rxrsp(txnID=task.reqID)
        mem_unit_model_checker.check_snapshot(
            released, "M-FREE-0X1D-RNXRSP", advance=True
        )
        mem_unit_env.check(
            "M-FREE-0X1D-RNXRSP",
            {
                "valid_slots": list(range(index + 1, 16)),
                "outstanding": 15 - index,
            },
            {
                "valid_slots": released.valid_slots(),
                "outstanding": len(mem_unit_env.outstanding),
            },
        )

    final_reset = await mem_unit_env.reset()
    mem_unit_model_checker.reset()
    assert final_reset.valid_slots() == []
    await mem_unit_env.finish(
        timeout_cycles=2,
        observe_cycles=2,
        expected_outstanding=0,
        expect_quiet=True,
    )
