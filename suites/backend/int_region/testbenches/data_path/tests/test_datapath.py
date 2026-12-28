"""Real-DUT DataPath functional scenarios.

Each test drives the public DataPathEnv transaction API, compares against an
independently derived expectation, records the formal coverage bin, and leaves
the DUT idle for the bounded tail check. The matrix IDs match
docs/spec/verification/DataPath.md.
"""

from __future__ import annotations

import pytest

from suites.backend.int_region.testbenches.data_path.coverage import COVERAGE
from suites.backend.int_region.testbenches.data_path.env import (
    BYPASS_RC_DATA_0,
    FLUSH_LEVEL,
    FLUSH_ROB_FLAG,
    FLUSH_ROB_FORMER,
    FLUSH_ROB_VALUE,
    FLUSH_VALID,
    FP_RF_RDATA_13,
    LD_CANCEL_0,
    NO_STORE_ISSUED,
    PC_DATA_1,
    PC_REQ_FTQ_1,
    PC_REQ_VALID_1,
    PC_TARGET_0,
    UOP_ISSUED,
    UOP_ISSUED_CNT,
    WAKEUP_RC_IDX_0,
    IssueRequest,
    exu_ready,
)
from suites.backend.int_region.testbenches.data_path.model import RegisterFileModel, shift_load_dependency


def _pc_value(value: int) -> int:
    return value & ((1 << 50) - 1)


async def _offer_simple(env, iq: int, slot: int, **fields):
    channel = env.channel(iq, slot)
    request = IssueRequest(
        channel=channel,
        fu_type=fields.pop("fuType", 0x1),
        rob_idx_value=fields.pop("robIdx_value", 0x11),
        rob_idx_flag=fields.pop("robIdx_flag", 0),
        rob_idx_is_former=fields.pop("robIdx_isFormer", 0),
        data_sources=fields.pop("data_sources", (0,)),
        rc_idx=fields.pop("rc_idx", (0,)),
        rf_bank_ren=fields.pop("rf_bank_ren", ()),
        fp_ren=fields.pop("fp_ren", ()),
        vl_ren=fields.pop("vl_ren", 0),
        v0_ren=fields.pop("v0_ren", 0),
        exu_sources=fields.pop("exu_sources", (0,)),
        load_dependencies=fields.pop("load_dependencies", (0, 0, 0)),
        payload=fields.pop("payload", {}),
        globals=fields.pop("globals", {}),
        downstream_ready=fields.pop("downstream_ready", {}),
    )
    if fields:
        raise TypeError(f"unexpected helper fields: {sorted(fields)}")
    return await env.issue(request)


@pytest.mark.scenario("SC-ISSUE-ACCEPT")
@pytest.mark.api
async def test_issue_accept_clean(data_path_env, data_path_check):
    """M-ISSUE-CLEAN: an uncontended legal OG0 request is accepted and reaches stage 1."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    result = await _offer_simple(
        env,
        9,
        0,
        fuType=0x0000_1234,
        robIdx_value=0x2A,
        data_sources=(0,),
    )
    actual = {
        "accepted": result.accepted,
        "ready": result.sample.ready,
        "og0_failed": result.sample.og0_failed,
        "exu_valid": result.exu_valid,
        "fuType": result.exu["fuType"],
        "robIdx_value": result.exu["robIdx_value"],
        "tail_valid": (await env.finish(observe_cycles=1)).channel(9, 0).exu_valid,
    }
    expected = {
        "accepted": True,
        "ready": 1,
        "og0_failed": 0,
        "exu_valid": 1,
        "fuType": 0x0000_1234,
        "robIdx_value": 0x2A,
        "tail_valid": 0,
    }
    COVERAGE.sample_issue_accept("accepted", matrix="M-ISSUE-CLEAN")
    ut_check("M-ISSUE-CLEAN", expected=expected, actual=actual)


@pytest.mark.scenario("SC-ISSUE-ACCEPT")
async def test_issue_accept_contention(data_path_env, data_path_check):
    """M-ISSUE-CONTENTION: two requests for the same integer read bank allow one winner."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    ch0 = env.channel(0, 0)
    ch11 = env.channel(11, 0)
    fields0 = {
        "fuType": 0x0000_1111,
        "robIdx_value": 0x11,
        "dataSources_0_value": 8,
        "rfBankRen_0_1": 1,
    }
    fields11 = {
        "fuType": 0x0000_2222,
        "robIdx_value": 0x22,
        "dataSources_0_value": 8,
        "rfBankRen_0_1": 1,
    }
    snap = await env.drive_cycle(
        {ch0: fields0, ch11: fields11},
        payloads={ch0: {"psrc_0": 5}, ch11: {"psrc_0": 5}},
        downstream_ready={exu_ready(0): 1},
        sample_channels=[ch0, ch11],
    )
    samples = [snap.channel(0, 0), snap.channel(11, 0)]
    accepted = [sample for sample in samples if sample.accepted]
    blocked = [sample for sample in samples if not sample.accepted]
    winner = accepted[0] if accepted else None
    loser = blocked[0] if blocked else None
    winner_input = {ch0.tag: fields0, ch11.tag: fields11}.get(winner.tag) if winner else {}
    actual = {
        "accepted_count": len(accepted),
        "blocked_count": len(blocked),
        "exu_valid_count": sum(sample.exu_valid for sample in samples),
        "blocked_og0_failed": loser.og0_failed if loser else None,
        "blocked_exu_valid": loser.exu_valid if loser else None,
        "winner_payload_matches": (
            winner.exu.get("fuType") == winner_input.get("fuType")
            and winner.exu.get("robIdx_value") == winner_input.get("robIdx_value")
        )
        if winner
        else False,
    }
    expected = {
        "accepted_count": 1,
        "blocked_count": 1,
        "exu_valid_count": 1,
        "blocked_og0_failed": 1,
        "blocked_exu_valid": 0,
        "winner_payload_matches": True,
    }
    COVERAGE.sample_issue_accept("blocked", matrix="M-ISSUE-CONTENTION")
    ut_check("M-ISSUE-CONTENTION", expected=expected, actual=actual)


@pytest.mark.scenario("SC-S1-TRANSFER")
async def test_s1_transfer_payload(data_path_env, data_path_check):
    """M-S1-PAYLOAD: stage-1 keeps identity/control/payload and shifts loadDependency."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    deps = (1, 2, 3)
    payload = {
        "fuOpType": 0xABC,
        "imm": 0x456,
        "isRVC": 1,
        "storeSetHit": 1,
        "ssid": 0x2A,
        "sqIdx_first_flag": 1,
        "sqIdx_second_flag": 0,
        "sqIdx_value": 0x15,
    }
    result = await _offer_simple(
        env,
        9,
        0,
        fuType=0x0000_2468,
        robIdx_flag=1,
        robIdx_value=0xA5,
        robIdx_isFormer=1,
        data_sources=(0,),
        exu_sources=(0,),
        load_dependencies=deps,
        payload=payload,
    )
    shifted = shift_load_dependency(deps)
    actual = {
        "exu_valid": result.exu_valid,
        "fuType": result.exu["fuType"],
        "robIdx_flag": result.exu["robIdx_flag"],
        "robIdx_value": result.exu["robIdx_value"],
        "robIdx_isFormer": result.exu["robIdx_isFormer"],
        "loadDependency_0": result.exu["loadDependency_0"],
        "loadDependency_1": result.exu["loadDependency_1"],
        "loadDependency_2": result.exu["loadDependency_2"],
        "fuOpType": result.exu["fuOpType"],
        "imm": result.exu["imm"],
        "isRVC": result.exu["isRVC"],
        "storeSetHit": result.exu["storeSetHit"],
        "ssid": result.exu["ssid"],
        "sqIdx_first_flag": result.exu["sqIdx_first_flag"],
        "sqIdx_second_flag": result.exu["sqIdx_second_flag"],
        "sqIdx_value": result.exu["sqIdx_value"],
        "tail_valid": (await env.finish(observe_cycles=1)).channel(9, 0).exu_valid,
    }
    expected = {
        "exu_valid": 1,
        "fuType": 0x0000_2468,
        "robIdx_flag": 1,
        "robIdx_value": 0xA5,
        "robIdx_isFormer": 1,
        "loadDependency_0": shifted[0],
        "loadDependency_1": shifted[1],
        "loadDependency_2": shifted[2],
        "fuOpType": payload["fuOpType"],
        "imm": payload["imm"],
        "isRVC": payload["isRVC"],
        "storeSetHit": payload["storeSetHit"],
        "ssid": payload["ssid"],
        "sqIdx_first_flag": payload["sqIdx_first_flag"],
        "sqIdx_second_flag": payload["sqIdx_second_flag"],
        "sqIdx_value": payload["sqIdx_value"],
        "tail_valid": 0,
    }
    COVERAGE.sample_s1_transfer("transferred", matrix="M-S1-PAYLOAD")
    ut_check("M-S1-PAYLOAD", expected=expected, actual=actual)


@pytest.mark.scenario("SC-IQ-RESP")
async def test_iq_response_og0_blocked(data_path_env, data_path_check):
    """M-RESP-OG0-BLOCK: a blocked OG0 request reports failed and preserves its fuType."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    ch4 = env.channel(4, 0)
    ch7 = env.channel(7, 0)
    fields4 = {
        "fuType": 0x0000_4444,
        "robIdx_value": 0x14,
        "dataSources_1_value": 8,
        "rfBankRen_1_1": 1,
    }
    fields7 = {
        "fuType": 0x0000_7777,
        "robIdx_value": 0x17,
        "dataSources_0_value": 8,
        "rfBankRen_0_1": 1,
    }
    snap = await env.drive_cycle(
        {ch4: fields4, ch7: fields7},
        payloads={ch4: {"psrc_1": 5}, ch7: {"psrc_0": 5}},
        downstream_ready={exu_ready(7): 1},
        sample_channels=[ch4, ch7],
    )
    samples = [snap.channel(4, 0), snap.channel(7, 0)]
    blocked = [sample for sample in samples if sample.og0_failed == 1]
    winner = [sample for sample in samples if sample.og0_failed == 0]
    loser = blocked[0] if blocked else None
    loser_fields = {ch4.tag: fields4, ch7.tag: fields7}.get(loser.tag) if loser else {}
    actual = {
        "blocked_count": len(blocked),
        "blocked_og0_failed": loser.og0_failed if loser else None,
        "blocked_fuType": loser.iq.get("og0_fuType") if loser else None,
        "blocked_exu_valid": loser.exu_valid if loser else None,
        "winner_exu_valid": winner[0].exu_valid if winner else None,
    }
    expected = {
        "blocked_count": 1,
        "blocked_og0_failed": 1,
        "blocked_fuType": loser_fields.get("fuType"),
        "blocked_exu_valid": 0,
        "winner_exu_valid": 1,
    }
    COVERAGE.sample_iq_response("og0_blocked", matrix="M-RESP-OG0-BLOCK")
    ut_check("M-RESP-OG0-BLOCK", expected=expected, actual=actual)


@pytest.mark.scenario("SC-IQ-RESP")
async def test_iq_response_og1_success(data_path_env, data_path_check):
    """M-RESP-OG1-SUCCESS: an OG1 issue with downstream ready reports success."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    result = await _offer_simple(
        env,
        1,
        0,
        fuType=0x1,
        robIdx_value=0x31,
        data_sources=(0,),
        downstream_ready={exu_ready(1): 1},
    )
    actual = {
        "accepted": result.accepted,
        "og1_failed": result.sample.iq.get("og1_failed"),
        "finalSuccess": result.sample.iq.get("og1_finalSuccess"),
        "exu_valid": result.exu_valid,
        "fuType": result.exu["fuType"],
    }
    expected = {
        "accepted": True,
        "og1_failed": 0,
        "finalSuccess": 1,
        "exu_valid": 1,
        "fuType": 0x1,
    }
    COVERAGE.sample_iq_response("og1_success", matrix="M-RESP-OG1-SUCCESS")
    ut_check("M-RESP-OG1-SUCCESS", expected=expected, actual=actual)

    # Additional legal negative control for the OG1-blocked coverage bin.
    await env.reset()
    blocked = await _offer_simple(
        env,
        6,
        0,
        fuType=0x1,
        robIdx_value=0x32,
        data_sources=(0,),
        downstream_ready={exu_ready(6): 0},
    )
    assert blocked.sample.iq.get("og0_failed") == 0
    assert blocked.sample.iq.get("og1_failed") == 1
    assert blocked.exu_valid == 0
    COVERAGE.sample_iq_response("og1_blocked", matrix="M-RESP-OG1-SUCCESS")


@pytest.mark.scenario("SC-RF-READ")
async def test_rf_read_int(data_path_env, data_path_check):
    """M-RF-READ-INT: two integer read sources return independently written values."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    model = RegisterFileModel()
    values = {5: 0x1122_3344_5566_7788, 6: 0x8877_6655_4433_2211}
    for pdest, value in values.items():
        await env.write_int(pdest, value)
        model.write(pdest, value)
    result = await _offer_simple(
        env,
        4,
        0,
        fuType=0x1,
        robIdx_value=0x41,
        data_sources=(8, 8),
        rf_bank_ren=((0, 1, 0, 0), (0, 0, 1, 0)),
        payload={"psrc_0": 5, "psrc_1": 6},
    )
    actual = {"src_0": result.exu["src_0"], "src_1": result.exu["src_1"]}
    expected = {"src_0": model.read(5), "src_1": model.read(6)}
    COVERAGE.sample_rf_read("int", matrix="M-RF-READ-INT")
    ut_check("M-RF-READ-INT", expected=expected, actual=actual)


@pytest.mark.scenario("SC-RF-READ")
async def test_rf_read_fp(data_path_env, data_path_check):
    """M-RF-READ-FP: the external FP read value is forwarded to the matching source."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    fp_value = 0xA5A5_A5A5_5A5A_5A5A
    result = await _offer_simple(
        env,
        12,
        0,
        fuType=0x1,
        robIdx_value=0x42,
        data_sources=(0,),
        fp_ren=(1,),
        globals={FP_RF_RDATA_13: fp_value},
    )
    actual = {"src_0": result.exu["src_0"]}
    expected = {"src_0": fp_value}
    COVERAGE.sample_rf_read("fp", matrix="M-RF-READ-FP")
    ut_check("M-RF-READ-FP", expected=expected, actual=actual)


@pytest.mark.scenario("SC-RF-READ")
async def test_rf_read_unselected(data_path_env, data_path_check):
    """M-RF-UNSELECTED: an unselected source produces zero rather than stale data."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    result = await _offer_simple(
        env,
        4,
        0,
        fuType=0x1,
        robIdx_value=0x43,
        data_sources=(0, 0),
        rf_bank_ren=((0, 0, 0, 0), (0, 0, 0, 0)),
        payload={"psrc_0": 5, "psrc_1": 6},
    )
    actual = {"src_0": result.exu["src_0"], "src_1": result.exu["src_1"]}
    expected = {"src_0": 0, "src_1": 0}
    COVERAGE.sample_rf_read("unselected", matrix="M-RF-UNSELECTED")
    ut_check("M-RF-UNSELECTED", expected=expected, actual=actual)


@pytest.mark.scenario("SC-RF-WRITE")
async def test_rf_write_update(data_path_env, data_path_check):
    """M-RF-WRITE-UPDATE: a write updates the target and leaves a neighboring address intact."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    model = RegisterFileModel()
    for pdest, value in ((7, 0x1111_2222_3333_4444), (8, 0x5555_6666_7777_8888)):
        await env.write_int(pdest, value)
        model.write(pdest, value)
    await env.write_int(7, 0x9999_AAAA_BBBB_CCCC)
    model.write(7, 0x9999_AAAA_BBBB_CCCC)
    result = await _offer_simple(
        env,
        4,
        0,
        fuType=0x1,
        robIdx_value=0x51,
        data_sources=(8, 8),
        rf_bank_ren=((0, 0, 0, 1), (1, 0, 0, 0)),
        payload={"psrc_0": 7, "psrc_1": 8},
    )
    actual = {"src_0": result.exu["src_0"], "src_1": result.exu["src_1"]}
    expected = {"src_0": model.read(7), "src_1": model.read(8)}
    COVERAGE.sample_rf_write("int_update", matrix="M-RF-WRITE-UPDATE")
    ut_check("M-RF-WRITE-UPDATE", expected=expected, actual=actual)


@pytest.mark.scenario("SC-RF-WRITE")
async def test_rf_write_disabled_holds(data_path_env, data_path_check):
    """M-RF-WRITE-NOWEN: a write-back with wen=0 does not change the register."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    model = RegisterFileModel()
    await env.write_int(9, 0xAAAA_BBBB_CCCC_DDDD)
    model.write(9, 0xAAAA_BBBB_CCCC_DDDD)
    await env.write_int(9, 0x0000_0000_0000_0000, wen=False)
    model.write(9, 0x0000_0000_0000_0000, wen=False)
    result = await _offer_simple(
        env,
        4,
        0,
        fuType=0x1,
        robIdx_value=0x52,
        data_sources=(8,),
        rf_bank_ren=((0, 1, 0, 0),),
        payload={"psrc_0": 9},
    )
    actual = {"src_0": result.exu["src_0"]}
    expected = {"src_0": model.read(9)}
    COVERAGE.sample_rf_write("int_disabled", matrix="M-RF-WRITE-NOWEN")
    ut_check("M-RF-WRITE-NOWEN", expected=expected, actual=actual)


@pytest.mark.scenario("SC-RF-WRITE")
async def test_vl_write_read(data_path_env, data_path_check):
    """M-VL-WRITE-READ: a VL write is observed by a later VL read on channel 3_0."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    value = 0x5A
    await env.write_vl(4, value)
    result = await _offer_simple(
        env,
        3,
        0,
        fuType=0x1,
        robIdx_value=0x53,
        data_sources=(0,),
        vl_ren=1,
        payload={"psrcVl": 4},
    )
    actual = {"vl": result.exu["vl"]}
    expected = {"vl": value}
    COVERAGE.sample_rf_write("vl_update", matrix="M-VL-WRITE-READ")
    ut_check("M-VL-WRITE-READ", expected=expected, actual=actual)


async def _capture_rc_write(env, data: int):
    """Capture the wakeup index, align the bypass pipeline, then write the data."""
    await env.idle(2)
    wakeup_index = env.read(WAKEUP_RC_IDX_0)
    await env.idle(3)
    wake_at_write, _ = await env.write_bypass(data, settle_cycles=1)
    return wakeup_index, wake_at_write


@pytest.mark.scenario("SC-RC-BYPASS")
async def test_rc_bypass_data(data_path_env, data_path_check):
    """M-RC-BYPASS-DATA: bypass write then cache read returns the written 64-bit value."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    data = 0xCAFE_BABE_1234_5678
    index, _ = await _capture_rc_write(env, data)
    snap = await env.drive_cycle(
        {
            env.channel(0, 0): {
                "fuType": 0x1,
                "robIdx_value": 0x61,
                "dataSources_0_value": 6,
                "rcIdx_0": index,
            }
        },
        sample_channels=[env.channel(0, 0)],
        sample_globals=[BYPASS_RC_DATA_0],
    )
    actual = {"data": snap.globals[BYPASS_RC_DATA_0]}
    expected = {"data": data}
    COVERAGE.sample_rc_bypass("data", matrix="M-RC-BYPASS-DATA")
    ut_check("M-RC-BYPASS-DATA", expected=expected, actual=actual)


@pytest.mark.scenario("SC-RC-BYPASS")
async def test_rc_bypass_wakeup(data_path_env, data_path_check):
    """M-RC-WAKEUP: the advertised wakeup index identifies the written cache slot."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    data = 0x0123_4567_89AB_CDEF
    index, wake_at_write = await _capture_rc_write(env, data)
    found = []
    for candidate in range(24):
        snap = await env.drive_cycle(
            {
                env.channel(0, 0): {
                    "fuType": 0x1,
                    "robIdx_value": 0x62,
                    "dataSources_0_value": 6,
                    "rcIdx_0": candidate,
                }
            },
            sample_channels=[env.channel(0, 0)],
            sample_globals=[BYPASS_RC_DATA_0],
        )
        if snap.globals[BYPASS_RC_DATA_0] == data:
            found.append(candidate)
    actual = {
        "wakeup_before": index,
        "found_index": found[0] if len(found) == 1 else None,
        "found_count": len(found),
        "wakeup_after_valid": 0 <= wake_at_write[WAKEUP_RC_IDX_0] < 24,
    }
    expected = {
        "wakeup_before": index,
        "found_index": index,
        "found_count": 1,
        "wakeup_after_valid": True,
    }
    COVERAGE.sample_rc_bypass("wakeup", matrix="M-RC-WAKEUP")
    ut_check("M-RC-WAKEUP", expected=expected, actual=actual)


@pytest.mark.scenario("SC-FLUSH-CANCEL")
async def test_flush_match_drops_transfer(data_path_env, data_path_check):
    """M-FLUSH-MATCH-DROP: matching current and previous flush suppress stage-1 valid."""
    env = data_path_env
    ut_check = data_path_check
    ch = env.channel(9, 0)
    base = {
        "fuType": 0x10,
        "robIdx_value": 0x20,
        "robIdx_flag": 0,
        "robIdx_isFormer": 0,
        "dataSources_0_value": 0,
    }
    flush = {
        FLUSH_VALID: 1,
        FLUSH_LEVEL: 1,
        FLUSH_ROB_FLAG: 0,
        FLUSH_ROB_VALUE: 0x20,
        FLUSH_ROB_FORMER: 0,
    }
    await env.reset()
    current = await env.offer(ch, base, globals=flush, sample_channels=[ch])
    await env.reset()
    await env.pulse_flush(level=1, rob_flag=0, rob_value=0x20, is_former=0)
    previous = await env.offer(ch, base, sample_channels=[ch])
    actual = {
        "current_accepted": current.channel(9, 0).accepted,
        "current_exu_valid": current.channel(9, 0).exu_valid,
        "previous_accepted": previous.channel(9, 0).accepted,
        "previous_exu_valid": previous.channel(9, 0).exu_valid,
    }
    expected = {
        "current_accepted": True,
        "current_exu_valid": 0,
        "previous_accepted": True,
        "previous_exu_valid": 0,
    }
    COVERAGE.sample_s1_transfer("suppressed", matrix="M-FLUSH-MATCH-DROP")
    COVERAGE.sample_flush_cancel("flush_match", matrix="M-FLUSH-MATCH-DROP")
    ut_check("M-FLUSH-MATCH-DROP", expected=expected, actual=actual)


@pytest.mark.scenario("SC-FLUSH-CANCEL")
async def test_flush_nomatch_keeps_transfer(data_path_env, data_path_check):
    """M-FLUSH-NOMATCH-KEEP: a non-matching flush does not suppress the request."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    ch = env.channel(9, 0)
    result = await env.offer(
        ch,
        {
            "fuType": 0x10,
            "robIdx_value": 0x01,
            "robIdx_flag": 0,
            "robIdx_isFormer": 0,
            "dataSources_0_value": 0,
        },
        globals={
            FLUSH_VALID: 1,
            FLUSH_LEVEL: 0,
            FLUSH_ROB_FLAG: 0,
            FLUSH_ROB_VALUE: 0x20,
            FLUSH_ROB_FORMER: 0,
        },
        sample_channels=[ch],
    )
    actual = {
        "accepted": result.channel(9, 0).accepted,
        "exu_valid": result.channel(9, 0).exu_valid,
        "fuType": result.channel(9, 0).exu["fuType"],
    }
    expected = {"accepted": True, "exu_valid": 1, "fuType": 0x10}
    COVERAGE.sample_flush_cancel("flush_nomatch", matrix="M-FLUSH-NOMATCH-KEEP")
    ut_check("M-FLUSH-NOMATCH-KEEP", expected=expected, actual=actual)


@pytest.mark.scenario("SC-FLUSH-CANCEL")
async def test_loadcancel_match_drops_transfer(data_path_env, data_path_check):
    """M-LOADCANCEL-MATCH-DROP: a matching load-dependency cancel suppresses stage 1."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    ch = env.channel(9, 0)
    result = await env.offer(
        ch,
        {
            "fuType": 0x10,
            "robIdx_value": 0x20,
            "dataSources_0_value": 0,
            "loadDependency_0": 2,
        },
        globals={LD_CANCEL_0: 1},
        sample_channels=[ch],
    )
    actual = {
        "accepted": result.channel(9, 0).accepted,
        "exu_valid": result.channel(9, 0).exu_valid,
    }
    expected = {"accepted": True, "exu_valid": 0}
    COVERAGE.sample_flush_cancel("loadcancel_match", matrix="M-LOADCANCEL-MATCH-DROP")
    ut_check("M-LOADCANCEL-MATCH-DROP", expected=expected, actual=actual)


@pytest.mark.scenario("SC-FLUSH-CANCEL")
async def test_loadcancel_nomatch_keeps_transfer(data_path_env, data_path_check):
    """M-LOADCANCEL-NOMATCH-KEEP: a non-matching load cancel keeps the request and shifts dependency."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    ch = env.channel(9, 0)
    result = await env.offer(
        ch,
        {
            "fuType": 0x10,
            "robIdx_value": 0x21,
            "dataSources_0_value": 0,
            "loadDependency_0": 1,
        },
        globals={LD_CANCEL_0: 1},
        sample_channels=[ch],
    )
    actual = {
        "accepted": result.channel(9, 0).accepted,
        "exu_valid": result.channel(9, 0).exu_valid,
        "loadDependency_0": result.channel(9, 0).exu["loadDependency_0"],
    }
    expected = {"accepted": True, "exu_valid": 1, "loadDependency_0": 2}
    COVERAGE.sample_flush_cancel("loadcancel_nomatch", matrix="M-LOADCANCEL-NOMATCH-KEEP")
    ut_check("M-LOADCANCEL-NOMATCH-KEEP", expected=expected, actual=actual)


@pytest.mark.scenario("SC-PC-FORWARD")
async def test_pc_request_mapping(data_path_env, data_path_check):
    """M-PC-REQUEST: the PC request valid and FTQ pointer map to channel 0_1."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    snap = await env.offer(
        env.channel(0, 1),
        {
            "fuType": 0x1,
            "robIdx_value": 0x71,
            "ftqIdx_flag": 1,
            "ftqIdx_value": 0x2A,
            "dataSources_0_value": 0,
        },
        globals={
            PC_DATA_1: _pc_value(0x1234_5678_9ABC),
            PC_TARGET_0: _pc_value(0x0FED_CBA9_8765),
        },
        sample_channels=[env.channel(0, 1)],
        sample_globals=[
            PC_REQ_VALID_1,
            PC_REQ_FTQ_1,
        ],
    )
    actual = {
        "request_valid": snap.globals[PC_REQ_VALID_1],
        "ftq_ptr": snap.globals[PC_REQ_FTQ_1],
        "exu_valid": snap.channel(0, 1).exu_valid,
    }
    expected = {"request_valid": 1, "ftq_ptr": 0x2A, "exu_valid": 1}
    COVERAGE.sample_pc_forward("request", matrix="M-PC-REQUEST")
    ut_check("M-PC-REQUEST", expected=expected, actual=actual)


@pytest.mark.scenario("SC-PC-FORWARD")
async def test_pc_data_forwarding(data_path_env, data_path_check):
    """M-PC-DATA: returned PC data reaches the matching EXU without cross-channel leakage."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    pc_value = _pc_value(0x1234_5678_9ABC)
    target_value = _pc_value(0x0FED_CBA9_8765)
    snap = await env.offer(
        env.channel(0, 1),
        {
            "fuType": 0x1,
            "robIdx_value": 0x72,
            "ftqIdx_flag": 1,
            "ftqIdx_value": 0x2B,
            "dataSources_0_value": 0,
        },
        globals={
            PC_DATA_1: pc_value,
            PC_TARGET_0: target_value,
        },
        sample_channels=[env.channel(0, 1), env.channel(2, 1)],
    )
    actual = {
        "pc": snap.channel(0, 1).exu["pc"],
        "cross_channel_valid": snap.channel(2, 1).exu_valid,
        "cross_channel_pc": snap.channel(2, 1).exu["pc"],
    }
    expected = {"pc": pc_value, "cross_channel_valid": 0, "cross_channel_pc": 0}
    COVERAGE.sample_pc_forward("pc", matrix="M-PC-DATA")
    ut_check("M-PC-DATA", expected=expected, actual=actual)


@pytest.mark.scenario("SC-PC-FORWARD")
async def test_predtarget_data_forwarding(data_path_env, data_path_check):
    """M-PREDTARGET-DATA: returned predicted target reaches the matching EXU output."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    pc_value = _pc_value(0x1234_5678_9ABC)
    target_value = _pc_value(0x0FED_CBA9_8765)
    snap = await env.offer(
        env.channel(0, 1),
        {
            "fuType": 0x1,
            "robIdx_value": 0x73,
            "ftqIdx_flag": 1,
            "ftqIdx_value": 0x2C,
            "dataSources_0_value": 0,
        },
        globals={
            PC_DATA_1: pc_value,
            PC_TARGET_0: target_value,
        },
        sample_channels=[env.channel(0, 1)],
    )
    actual = {"predTarget": snap.channel(0, 1).exu["predTarget"]}
    expected = {"predTarget": target_value}
    COVERAGE.sample_pc_forward("predtarget", matrix="M-PREDTARGET-DATA")
    ut_check("M-PREDTARGET-DATA", expected=expected, actual=actual)


@pytest.mark.scenario("SC-TOPDOWN")
async def test_topdown_single_issue(data_path_env, data_path_check):
    """M-TOPDOWN-SINGLE: one store-channel fire is counted on the next cycle."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    result = await _offer_simple(env, 9, 0, fuType=0x1, robIdx_value=0x81, data_sources=(0,))
    actual = {
        "issued": result.globals[UOP_ISSUED],
        "issued_cnt": result.globals[UOP_ISSUED_CNT],
        "no_store_issued": result.globals[NO_STORE_ISSUED],
    }
    expected = {"issued": 1, "issued_cnt": 1, "no_store_issued": 0}
    COVERAGE.sample_topdown("single", matrix="M-TOPDOWN-SINGLE")
    ut_check("M-TOPDOWN-SINGLE", expected=expected, actual=actual)


@pytest.mark.scenario("SC-TOPDOWN")
async def test_topdown_dual_issue(data_path_env, data_path_check):
    """M-TOPDOWN-DUAL: two same-cycle fires produce count 2 on the next cycle."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    ch9 = env.channel(9, 0)
    ch10 = env.channel(10, 0)
    snap = await env.drive_cycle(
        {
            ch9: {"fuType": 0x1, "robIdx_value": 0x82, "dataSources_0_value": 0},
            ch10: {"fuType": 0x2, "robIdx_value": 0x83, "dataSources_0_value": 0},
        },
        sample_channels=[ch9, ch10],
    )
    actual = {
        "issued": snap.globals[UOP_ISSUED],
        "issued_cnt": snap.globals[UOP_ISSUED_CNT],
        "no_store_issued": snap.globals[NO_STORE_ISSUED],
        "accepted_count": int(snap.channel(9, 0).accepted) + int(snap.channel(10, 0).accepted),
    }
    expected = {"issued": 1, "issued_cnt": 2, "no_store_issued": 0, "accepted_count": 2}
    COVERAGE.sample_topdown("dual", matrix="M-TOPDOWN-DUAL")
    ut_check("M-TOPDOWN-DUAL", expected=expected, actual=actual)


@pytest.mark.scenario("SC-TOPDOWN")
async def test_topdown_nostore_combinations(data_path_env, data_path_check):
    """M-TOPDOWN-NOSTORE: noStoreIssued reflects the store-channel fire set."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    nonstore = await _offer_simple(env, 5, 0, fuType=0x1, robIdx_value=0x84, data_sources=(0,))
    idle = await env.idle(1)
    store = await _offer_simple(env, 9, 0, fuType=0x1, robIdx_value=0x85, data_sources=(0,))
    actual = {
        "nonstore_no_store": nonstore.globals[NO_STORE_ISSUED],
        "nonstore_cnt": nonstore.globals[UOP_ISSUED_CNT],
        "idle_no_store": idle.globals[NO_STORE_ISSUED],
        "store_no_store": store.globals[NO_STORE_ISSUED],
        "store_cnt": store.globals[UOP_ISSUED_CNT],
    }
    expected = {
        "nonstore_no_store": 1,
        "nonstore_cnt": 1,
        "idle_no_store": 1,
        "store_no_store": 0,
        "store_cnt": 1,
    }
    COVERAGE.sample_topdown("nostore", matrix="M-TOPDOWN-NOSTORE")
    ut_check("M-TOPDOWN-NOSTORE", expected=expected, actual=actual)
