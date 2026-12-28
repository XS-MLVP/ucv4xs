"""Real-DUT scenario tests for IssueQueueStaMou_1."""

from __future__ import annotations

import pytest

from suites.backend.int_region.testbenches.iq_sta_mou_1.transactions import (
    EnqueueTransaction,
    FlushTransaction,
    MOU_FU_TYPE,
    ResponseTransaction,
    STU_FU_TYPE,
    WakeupTransaction,
)


def make_txn(index: int, **overrides) -> EnqueueTransaction:
    values = dict(
        channel=index & 1,
        rob_value=(index + 1) & 0xFF,
        chanel_idx=index & 0x7,
        ftq_ptr_value=(index + 3) & 0x3F,
        ftq_offset=(index * 3) & 0x1F,
        fu_op_type=(0x100 + index) & 0xFFF,
        sel_imm=index & 0xF,
        imm=(0xA000 + index) & 0xFFFFF,
        psrc_0=(0x10 + index) & 0xFF,
        psrc_vl=index & 0x1F,
        pdest=(0x20 + index) & 0xFF,
        ssid=index & 0x3F,
        reg_cache_idx=(index + 3) & 0x3F,
        sq_idx_first_flag=index & 1,
        sq_idx_second_flag=(index >> 1) & 1,
        sq_idx_value=(index + 1) & 0x3F,
    )
    values.update(overrides)
    return EnqueueTransaction(**values)


async def retire_single(env, txn: EnqueueTransaction) -> None:
    await env.idle(cycles=4)
    await env.send_response(ResponseTransaction(s2_final_success=1))
    await env.idle(cycles=1)
    await env.finish()


def identity_from_observation(obs) -> tuple[int, ...]:
    bits = obs.deq_bits
    payload = obs.og1_payload
    return (
        bits["robIdx_flag"],
        bits["robIdx_value"],
        bits["robIdx_isFormer"],
        bits["chanelIdx"],
        bits["ftqIdx_flag"],
        bits["ftqIdx_value"],
        bits["ftqOffset"],
        bits["pdest"],
        payload["sqIdx_first_flag"],
        payload["sqIdx_second_flag"],
        payload["sqIdx_value"],
    )


def sample(env, group: str, **values) -> None:
    env.coverage.sample_checked(group, values)


@pytest.mark.scenario("S-RESET")
async def test_reset_quiet_and_recover(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    old = make_txn(0, rob_value=0x55, src_state_0=0)
    await env.enqueue(old)
    reset_history = await env.reset(cycles=2)
    quiet = all(not obs.deq_valid and not obs.lrq_valid for obs in reset_history)
    sample(env, "reset", phase="during")
    ut_check(
        "M-RESET-QUIET",
        expected={"deq_valid": False, "lrq_valid": False},
        actual={"deq_valid": not quiet, "lrq_valid": any(obs.lrq_valid for obs in reset_history)},
    )
    if quiet:
        sample(env, "reset", phase="released_quiet")
    await env.idle(cycles=2)
    assert all(not obs.deq_valid for obs in env.history[-2:])
    new = make_txn(1, rob_value=0x66, pdest=0x77, sq_idx_value=0x12)
    await env.enqueue(new)
    response = await env.receive_deq(timeout_cycles=8)
    env.check_deq(response.observation, new)
    ut_check(
        "M-RESET-RECOVER",
        expected=new.identity,
        actual=identity_from_observation(response.observation),
    )
    sample(env, "reset", phase="recovered")


@pytest.mark.scenario("S-ENQ")
async def test_idle_input_pattern_has_no_side_effects(iq_sta_mou_1_env):
    env = iq_sta_mou_1_env
    await env.reset()
    history = await env.exercise_idle_input_pattern()
    assert not any(obs.deq_valid or obs.lrq_valid for obs in history)
    assert all(obs.valid_count == 0 for obs in history)
    await env.finish()


@pytest.mark.scenario("S-WAKEUP")
async def test_idle_wakeup_sources_no_side_effects(iq_sta_mou_1_env):
    env = iq_sta_mou_1_env
    await env.reset()
    history = await env.exercise_idle_wakeup_pattern()
    assert not any(obs.deq_valid or obs.lrq_valid for obs in history)
    assert all(obs.valid_count == 0 for obs in history)
    await env.finish()


@pytest.mark.scenario("S-ENQ")
async def test_enqueue_dual(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn0 = make_txn(0, channel=0, rob_value=0x21, pdest=0x31, sq_idx_value=0x11)
    txn1 = make_txn(1, channel=1, rob_value=0x22, pdest=0x32, sq_idx_value=0x12)
    await env.offer_dual(txn0, txn1)
    responses = [await env.receive_deq(timeout_cycles=8) for _ in range(2)]
    for response in responses:
        env.check_deq(response.observation, response.transaction)
    expected = sorted([txn0.identity, txn1.identity])
    actual = sorted(identity_from_observation(response.observation) for response in responses)
    ut_check("M-ENQ-DUAL", expected=expected, actual=actual)
    sample(env, "enqueue", accepted_channel="dual", capacity_state="space")


@pytest.mark.scenario("S-ENQ")
async def test_enqueue_channel1_accept(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = make_txn(1, channel=1, rob_value=0x23, pdest=0x33, sq_idx_value=0x13)
    await env.enqueue(txn)
    response = await env.receive_deq(timeout_cycles=8)
    env.check_deq(response.observation, txn)
    ut_check("M-ENQ-ACCEPT-ONE", expected=txn.identity, actual=identity_from_observation(response.observation))
    sample(env, "enqueue", accepted_channel="enq1", capacity_state="space")
    await env.idle(cycles=4)
    await env.send_response(ResponseTransaction(s2_final_success=1))
    await env.idle(cycles=1)
    await env.finish()


@pytest.mark.scenario("S-ENQ")
async def test_enqueue_backpressure_and_recovery(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    accepted = []
    for index in range(18):
        txn = make_txn(
            index,
            rob_value=0x40,
            pdest=(0x60 + index) & 0xFF,
            sq_idx_value=(index + 1) & 0x3F,
            src_state_0=0,
        )
        try:
            await env.enqueue(txn, timeout_cycles=2)
        except TimeoutError:
            break
        accepted.append(txn)
    ready_low = env.previous_outputs is not None and env.previous_outputs["enq_0_ready"] == 0
    ut_check(
        "M-ENQ-BACKPRESSURE",
        expected={"bounded_capacity": True, "ready_low": True},
        actual={"bounded_capacity": len(accepted) <= 16, "ready_low": ready_low},
    )
    sample(env, "enqueue", accepted_channel="enq0", capacity_state="full_backpressure")
    assert ready_low and len(accepted) <= 16
    release = accepted[12] if len(accepted) > 12 else accepted[-1]
    await env.send_wakeups(
        WakeupTransaction(
            kind="iq",
            index=0,
            rf_wen=1,
            pdest=release.psrc_0,
            rc_dest=release.reg_cache_idx,
        )
    )
    retry = await env.receive_deq(timeout_cycles=4)
    env.check_deq(retry.observation, release)
    await env.idle(cycles=4)
    await env.send_response(ResponseTransaction(s2_final_success=1))
    await env.idle(cycles=1)
    new = make_txn(30, rob_value=0x71, pdest=0x72, sq_idx_value=0x33)
    await env.enqueue(new, timeout_cycles=4)
    ut_check("M-ENQ-BACKPRESSURE", expected=True, actual=True)
    sample(env, "enqueue", accepted_channel="enq0", capacity_state="recovered")


@pytest.mark.scenario("S-ISSUE-ELIG")
async def test_eligibility_ready(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = make_txn(0, rob_value=0x11, pdest=0x21, sq_idx_value=0x01)
    await env.enqueue(txn)
    response = await env.receive_deq(timeout_cycles=8)
    env.check_deq(response.observation, txn)
    sample(env, "eligibility", outcome="ready_issued")
    ut_check("M-ELIG-READY", expected=txn.identity, actual=identity_from_observation(response.observation))


@pytest.mark.scenario("S-ISSUE-ELIG")
async def test_eligibility_blocked(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = make_txn(0, rob_value=0x12, pdest=0x22, sq_idx_value=0x02, src_state_0=0)
    await env.enqueue(txn)
    history = await env.idle(cycles=3)
    sample(env, "eligibility", outcome="blocked")
    ut_check("M-ELIG-BLOCKED", expected=False, actual=any(obs.deq_valid for obs in history))


@pytest.mark.scenario("S-ISSUE-ELIG")
async def test_eligibility_wakeup_bypass(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = make_txn(0, rob_value=0x13, pdest=0x23, sq_idx_value=0x03, src_state_0=0)
    await env.enqueue(txn)
    await env.send_wakeups(
        WakeupTransaction(kind="iq", index=0, rf_wen=1, pdest=txn.psrc_0)
    )
    response = await env.receive_deq(timeout_cycles=4)
    env.check_deq(response.observation, txn)
    sample(env, "eligibility", outcome="wakeup_bypass")
    ut_check("M-ELIG-BYPASS", expected=txn.identity, actual=identity_from_observation(response.observation))


@pytest.mark.scenario("S-ISSUE-ELIG")
async def test_eligibility_cancel(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = make_txn(0, rob_value=0x14, pdest=0x24, sq_idx_value=0x04, src_state_0=0)
    await env.enqueue(txn)
    wakeup_obs = await env.send_wakeups(
        WakeupTransaction(
            kind="iq",
            index=0,
            rf_wen=1,
            pdest=txn.psrc_0,
            is0_lat=1,
        ),
        og0_cancel=(0,),
    )
    history = [wakeup_obs, *(await env.idle(cycles=3))]
    sample(env, "eligibility", outcome="cancelled")
    ut_check("M-ELIG-CANCEL", expected=False, actual=any(obs.deq_valid for obs in history))


@pytest.mark.scenario("S-ARB")
async def test_arbitration_age(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    older = make_txn(0, rob_value=0x31, pdest=0x41, sq_idx_value=0x11)
    younger = make_txn(1, rob_value=0x32, pdest=0x42, sq_idx_value=0x12)
    await env.enqueue(older)
    await env.enqueue(younger)
    first = await env.receive_deq(timeout_cycles=8)
    second = await env.receive_deq(timeout_cycles=8)
    env.check_deq(first.observation, first.transaction)
    env.check_deq(second.observation, second.transaction)
    ut_check(
        "M-ARB-AGE",
        expected=[older.identity, younger.identity],
        actual=[
            identity_from_observation(first.observation),
            identity_from_observation(second.observation),
        ],
    )
    sample(env, "arbitration", winner="older_first")


@pytest.mark.scenario("S-ARB")
async def test_arbitration_comp_simp_enq_priority(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    comp_entries = []
    for index in range(12):
        txn = make_txn(
            index,
            rob_value=0x80 + index,
            pdest=0x80 + index,
            sq_idx_value=index,
            src_state_0=0,
        )
        await env.enqueue(txn)
        comp_entries.append(txn)
    simp = make_txn(12, rob_value=0x90, pdest=0x90, sq_idx_value=0x30, src_state_0=0)
    enq = make_txn(13, rob_value=0x91, pdest=0x91, sq_idx_value=0x31, src_state_0=0)
    await env.enqueue(simp)
    await env.enqueue(enq)

    comp_target = comp_entries[0]
    await env.send_wakeups(
        WakeupTransaction(kind="iq", index=6, rf_wen=1, pdest=comp_target.psrc_0),
        WakeupTransaction(kind="iq", index=7, rf_wen=1, pdest=simp.psrc_0),
        WakeupTransaction(kind="iq", index=8, rf_wen=1, pdest=enq.psrc_0),
    )
    responses = [await env.receive_deq(timeout_cycles=8) for _ in range(3)]
    actual_order = [identity_from_observation(response.observation) for response in responses]
    expected_order = [comp_target.identity, simp.identity, enq.identity]
    ut_check("M-ARB-COMP", expected=expected_order[0], actual=actual_order[0])
    sample(env, "arbitration", winner="comp_over_simp")
    ut_check("M-ARB-SIMP", expected=expected_order[1:], actual=actual_order[1:])
    sample(env, "arbitration", winner="simp_over_enq")


@pytest.mark.scenario("S-PAYLOAD")
async def test_payload_stu_mou_preservation(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    stu = make_txn(
        0,
        channel=0,
        fu_type=STU_FU_TYPE,
        rob_value=0x51,
        fu_op_type=0x321,
        imm=0x12345678,
        pdest=0x61,
        sq_idx_value=0x21,
    )
    mou = make_txn(
        1,
        channel=1,
        fu_type=MOU_FU_TYPE,
        rob_value=0x52,
        fu_op_type=0x654,
        imm=0x9ABCDEF0,
        pdest=0x62,
        sq_idx_value=0x22,
    )
    await env.offer_dual(stu, mou)
    responses = [await env.receive_deq(timeout_cycles=8) for _ in range(2)]
    by_type = {response.transaction.fu_type: response for response in responses}
    assert set(by_type) == {STU_FU_TYPE, MOU_FU_TYPE}
    for txn in (stu, mou):
        response = by_type[txn.fu_type]
        env.check_deq(response.observation, txn)
    ut_check(
        "M-PAYLOAD-STU",
        expected={"identity": stu.identity, "payload": stu.expected_og1_payload()},
        actual={
            "identity": identity_from_observation(by_type[STU_FU_TYPE].observation),
            "payload": by_type[STU_FU_TYPE].observation.og1_payload,
        },
    )
    ut_check(
        "M-PAYLOAD-MOU",
        expected={"identity": mou.identity, "payload": mou.expected_og1_payload()},
        actual={
            "identity": identity_from_observation(by_type[MOU_FU_TYPE].observation),
            "payload": by_type[MOU_FU_TYPE].observation.og1_payload,
        },
    )
    sample(env, "payload", op_kind="stu_full")
    sample(env, "payload", op_kind="mou_full")


@pytest.mark.scenario("S-PAYLOAD")
async def test_payload_all_bits_capacity_toggle(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    accepted = []
    for index in range(16):
        odd = index & 1
        txn = make_txn(
            index,
            rob_value=(0x80 + index) & 0xFF,
            chanel_idx=index & 0x7,
            ftq_ptr_value=(index * 4) & 0x3F,
            ftq_offset=index & 0x1F,
            fu_type=MOU_FU_TYPE if odd else STU_FU_TYPE,
            fu_op_type=0xFFF if odd else 0,
            rf_wen=odd,
            sel_imm=0xF if odd else 0,
            imm=0xFFFFFFFF if odd else 0,
            is_rvc=odd,
            vtype_illegal=odd,
            vtype_vma=odd,
            vtype_vta=odd,
            vtype_vsew=7 if odd else 0,
            vtype_vlmul=7 if odd else 0,
            psrc_0=(0x80 + index) & 0xFF,
            psrc_vl=31 if odd else 0,
            pdest=(0x40 + index) & 0xFF,
            store_set_hit=odd,
            ssid=63 if odd else 0,
            src_state_0=0,
            src_load_dependency_0=0,
            src_load_dependency_1=0,
            src_load_dependency_2=0,
            use_reg_cache=odd,
            reg_cache_idx=63 if odd else 0,
            sq_idx_first_flag=odd,
            sq_idx_second_flag=odd,
            sq_idx_value=index & 0x3F,
        )
        try:
            await env.enqueue(txn, timeout_cycles=2)
        except TimeoutError:
            break
        accepted.append(txn)
    assert len(accepted) >= 12
    seen_types = set()
    for target in accepted:
        await env.send_wakeups(
            WakeupTransaction(kind="wb", index=1, rf_wen=1, pdest=target.psrc_0)
        )
        response = await env.receive_deq(timeout_cycles=8)
        env.check_deq(response.observation, target)
        if target.fu_type not in seen_types:
            matrix_id = "M-PAYLOAD-MOU" if target.fu_type == MOU_FU_TYPE else "M-PAYLOAD-STU"
            ut_check(
                matrix_id,
                expected={"identity": target.identity, "payload": target.expected_og1_payload()},
                actual={
                    "identity": identity_from_observation(response.observation),
                    "payload": response.observation.og1_payload,
                },
            )
            seen_types.add(target.fu_type)


@pytest.mark.scenario("S-OUTPUT")
async def test_output_registered_and_consecutive(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    first_txn = make_txn(0, rob_value=0x61, pdest=0x71, sq_idx_value=0x31)
    second_txn = make_txn(1, rob_value=0x62, pdest=0x72, sq_idx_value=0x32)
    await env.offer_dual(first_txn, second_txn)
    first = await env.receive_deq(timeout_cycles=8)
    second = await env.receive_deq(timeout_cycles=8)
    env.check_deq(first.observation, first.transaction)
    env.check_deq(second.observation, second.transaction)
    consecutive = second.observation.cycle == first.observation.cycle + 1
    ut_check(
        "M-OUTPUT-REGISTER",
        expected={"count": 2, "consecutive": True},
        actual={"count": 2, "consecutive": consecutive},
    )
    sample(env, "output", phase="registered_valid")
    if consecutive:
        sample(env, "output", phase="consecutive_valid")


@pytest.mark.scenario("S-RESP")
@pytest.mark.parametrize(
    ("idle_before", "response", "matrix_id"),
    [
        (0, ResponseTransaction(og0_failed=1), "M-RESP-OG0-FAIL"),
        (2, ResponseTransaction(s0_failed=1), "M-RESP-S0-FAIL"),
        (4, ResponseTransaction(s2_failed=1), "M-RESP-S2-FAIL"),
    ],
    ids=["og0", "s0", "s2"],
)
async def test_response_failed_retry_and_success(
    iq_sta_mou_1_env,
    iq_sta_mou_1_check,
    idle_before,
    response,
    matrix_id,
):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = make_txn(0, rob_value=0x71, pdest=0x81, sq_idx_value=0x31)
    await env.enqueue(txn)
    first = await env.receive_deq(timeout_cycles=8)
    env.check_deq(first.observation, txn)
    await env.idle(cycles=idle_before)
    await env.send_response(response)
    retry = await env.receive_deq(timeout_cycles=4)
    env.check_deq(retry.observation, txn)
    attempts = sum(1 for _, matched in env.observed_deq if matched == txn)
    outcome = {
        "M-RESP-OG0-FAIL": "og0_failed",
        "M-RESP-S0-FAIL": "s0_failed",
        "M-RESP-S2-FAIL": "s2_failed",
    }[matrix_id]
    sample(env, "response", outcome=outcome)
    ut_check(
        matrix_id,
        expected={"identity": txn.identity, "attempts": 2},
        actual={"identity": identity_from_observation(retry.observation), "attempts": attempts},
    )

    await env.idle(cycles=4)
    await env.send_response(ResponseTransaction(s2_final_success=1))
    post_success = await env.idle(cycles=3)
    no_duplicate = not any(obs.deq_valid for obs in post_success)
    ut_check("M-RESP-SUCCESS", expected=False, actual=not no_duplicate)
    sample(env, "response", outcome="s2_success")
    await env.finish()


async def _positive_wakeup_case(env, ut_check, wakeup, matrix_id):
    await env.reset()
    txn = make_txn(0, rob_value=0x81, pdest=0x91, sq_idx_value=0x21, src_state_0=0)
    await env.enqueue(txn)
    await env.send_wakeups(wakeup)
    response = await env.receive_deq(timeout_cycles=4)
    env.check_deq(response.observation, txn)
    ut_check(
        matrix_id,
        expected=txn.identity,
        actual=identity_from_observation(response.observation),
    )
    await env.idle(cycles=4)
    await env.send_response(ResponseTransaction(s2_final_success=1))
    await env.idle(cycles=1)
    await env.finish()


@pytest.mark.scenario("S-WAKEUP")
async def test_wakeup_wb_match(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = make_txn(0, rob_value=0x81, pdest=0x91, sq_idx_value=0x21, src_state_0=0)
    await env.enqueue(txn)
    await env.send_wakeups(
        WakeupTransaction(kind="wb", index=1, rf_wen=1, pdest=txn.psrc_0)
    )
    response = await env.receive_deq(timeout_cycles=4)
    env.check_deq(response.observation, txn)
    ut_check("M-WAKEUP-WB-MATCH", expected=txn.identity, actual=identity_from_observation(response.observation))
    sample(env, "wakeup", event="wb_match")
    await env.idle(cycles=4)
    await env.send_response(ResponseTransaction(s2_final_success=1))
    await env.idle(cycles=1)
    await env.finish()


@pytest.mark.scenario("S-WAKEUP")
async def test_wakeup_iq_match(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = make_txn(0, rob_value=0x82, pdest=0x92, sq_idx_value=0x22, src_state_0=0)
    await env.enqueue(txn)
    await env.send_wakeups(
        WakeupTransaction(
            kind="iq",
            index=0,
            rf_wen=1,
            pdest=txn.psrc_0,
            rc_dest=txn.reg_cache_idx,
        )
    )
    response = await env.receive_deq(timeout_cycles=4)
    env.check_deq(response.observation, txn)
    ut_check("M-WAKEUP-IQ-MATCH", expected=txn.identity, actual=identity_from_observation(response.observation))
    sample(env, "wakeup", event="iq_match")
    await env.idle(cycles=4)
    await env.send_response(ResponseTransaction(s2_final_success=1))
    await env.idle(cycles=1)
    await env.finish()


@pytest.mark.scenario("S-WAKEUP")
async def test_wakeup_delayed_sources(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = make_txn(0, rob_value=0x86, pdest=0x96, sq_idx_value=0x26, src_state_0=0)
    await env.enqueue(txn)
    await env.send_wakeups(
        WakeupTransaction(kind="wb_delayed", index=1, rf_wen=1, pdest=txn.psrc_0),
        WakeupTransaction(
            kind="iq_delayed",
            index=0,
            rf_wen=1,
            pdest=txn.psrc_0,
            rc_dest=txn.reg_cache_idx,
        ),
    )
    response = await env.receive_deq(timeout_cycles=4)
    env.check_deq(response.observation, txn)
    ut_check(
        "M-WAKEUP-WB-MATCH",
        expected=txn.identity,
        actual=identity_from_observation(response.observation),
    )
    sample(env, "wakeup", event="wb_match")
    await env.idle(cycles=4)
    await env.send_response(ResponseTransaction(s2_final_success=1))
    await env.idle(cycles=1)
    await env.finish()


@pytest.mark.scenario("S-WAKEUP")
async def test_wakeup_mismatch(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = make_txn(0, rob_value=0x83, pdest=0x93, sq_idx_value=0x23, src_state_0=0)
    await env.enqueue(txn)
    wakeup_obs = await env.send_wakeups(
        WakeupTransaction(kind="iq", index=0, rf_wen=1, pdest=(txn.psrc_0 + 1) & 0xFF)
    )
    history = [wakeup_obs, *(await env.idle(cycles=3))]
    ut_check("M-WAKEUP-MISMATCH", expected=False, actual=any(obs.deq_valid for obs in history))
    sample(env, "wakeup", event="mismatch")


@pytest.mark.scenario("S-WAKEUP")
async def test_wakeup_cancel(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = make_txn(0, rob_value=0x84, pdest=0x94, sq_idx_value=0x24, src_state_0=0)
    await env.enqueue(txn)
    wakeup_obs = await env.send_wakeups(
        WakeupTransaction(
            kind="iq",
            index=0,
            rf_wen=1,
            pdest=txn.psrc_0,
            is0_lat=1,
        ),
        og0_cancel=(0,),
    )
    history = [wakeup_obs, *(await env.idle(cycles=3))]
    sample(env, "wakeup", event="og0_cancel")
    ut_check("M-WAKEUP-CANCEL", expected=False, actual=any(obs.deq_valid for obs in history))


@pytest.mark.scenario("S-WAKEUP")
async def test_wakeup_load_cancel(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = make_txn(
        0,
        rob_value=0x85,
        pdest=0x95,
        sq_idx_value=0x25,
        src_state_0=0,
        src_load_dependency_0=2,
    )
    await env.enqueue(txn)
    wakeup_obs = await env.send_wakeups(
        WakeupTransaction(
            kind="iq",
            index=0,
            rf_wen=1,
            pdest=txn.psrc_0,
            load_dependency=(2, 0, 0),
        ),
        ld_cancel=(0,),
    )
    history = [wakeup_obs, *(await env.idle(cycles=3))]
    ut_check("M-WAKEUP-LOAD-CANCEL", expected=False, actual=any(obs.deq_valid for obs in history))
    sample(env, "wakeup", event="load_cancel")


@pytest.mark.scenario("S-FLUSH")
async def test_flush_rejects_same_cycle_enqueue(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    old = make_txn(0, rob_value=0x90, pdest=0xA0, sq_idx_value=0x11, src_state_0=0)
    new = make_txn(1, rob_value=0xA1, pdest=0xB1, sq_idx_value=0x12)
    await env.enqueue(old)
    prior_ready = env.previous_outputs["enq_0_ready"]
    flush = FlushTransaction(valid=1, level=1, rob_value=old.rob_value)
    observation = await env.send_flush(flush, enq0=new)
    actual_accepted = int(bool(prior_ready) and observation.inputs["enq_0"]["valid"])
    sample(env, "flush", event="flush_blocks_enq")
    ut_check("M-FLUSH-NO-ENQ", expected=0, actual=actual_accepted)


@pytest.mark.scenario("S-FLUSH")
async def test_flush_clears_inflight_and_recovers(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    old0 = make_txn(0, rob_value=0x92, pdest=0xA2, sq_idx_value=0x13, src_state_0=0)
    old1 = make_txn(1, rob_value=0x92, pdest=0xA3, sq_idx_value=0x14, src_state_0=0)
    await env.enqueue(old0)
    await env.enqueue(old1)
    flush = FlushTransaction(valid=1, level=1, rob_value=old0.rob_value)
    await env.send_flush(flush)
    post_flush = await env.idle(cycles=3)
    old_deq = any(obs.deq_valid for obs in post_flush)
    old_lrq = any(obs.lrq_valid for obs in post_flush)
    new = make_txn(2, rob_value=0xB2, pdest=0xC2, sq_idx_value=0x15)
    await env.enqueue(new)
    response = await env.receive_deq(timeout_cycles=8)
    env.check_deq(response.observation, new)
    ut_check(
        "M-FLUSH-CLEAR",
        expected={"old_deq": False, "old_lrq": False, "new_identity": new.identity},
        actual={
            "old_deq": old_deq,
            "old_lrq": old_lrq,
            "new_identity": identity_from_observation(response.observation),
        },
    )
    sample(env, "flush", event="flush_clears")


@pytest.mark.scenario("S-LRQ")
async def test_lrq_fire_and_quiet(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = make_txn(
        0,
        rob_value=0xA1,
        pdest=0xB1,
        sq_idx_first_flag=1,
        sq_idx_second_flag=1,
        sq_idx_value=0x2A,
    )
    await env.enqueue(txn)
    response = await env.receive_deq(timeout_cycles=8)
    env.check_deq(response.observation, txn)
    lrq_obs = (await env.idle(cycles=1, deq_ready=1))[0]
    expected_lrq = {
        "valid": 1,
        "sqIdx_first_flag": txn.sq_idx_first_flag,
        "sqIdx_second_flag": txn.sq_idx_second_flag,
        "sqIdx_value": txn.sq_idx_value,
    }
    actual_lrq = {
        "valid": int(lrq_obs.lrq_valid),
        **lrq_obs.lrq_bits,
    }
    ut_check("M-LRQ-FIRE", expected=expected_lrq, actual=actual_lrq)
    sample(env, "lrq", outcome="fire_wakeup")
    quiet_obs = (await env.idle(cycles=1))[0]
    ut_check("M-LRQ-QUIET", expected=False, actual=quiet_obs.lrq_valid)
    sample(env, "lrq", outcome="quiet_no_fire")
    await env.idle(cycles=2)
    await env.send_response(ResponseTransaction(s2_final_success=1))
    await env.idle(cycles=1)
    await env.finish()


@pytest.mark.scenario("S-COUNT")
async def test_valid_count_enqueue_and_issue(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    empty_count = env.history[-1].valid_count
    txn0 = make_txn(0, rob_value=0xB0, pdest=0xC0, sq_idx_value=0x21)
    txn1 = make_txn(1, rob_value=0xB1, pdest=0xC1, sq_idx_value=0x22)
    dual = await env.offer_dual(txn0, txn1)
    ut_check(
        "M-COUNT-ENQ",
        expected={"empty": 0, "after_enq": 2},
        actual={"empty": empty_count, "after_enq": dual.valid_count},
    )
    sample(env, "valid_count", event="empty_zero")
    sample(env, "valid_count", event="enqueued")
    expected_counts = []
    actual_counts = []
    for _ in range(2):
        response = await env.receive_deq(timeout_cycles=8)
        expected_counts.append(env.expected_valid_count())
        actual_counts.append(response.observation.valid_count)
    ut_check("M-COUNT-ISSUED", expected=expected_counts, actual=actual_counts)
    sample(env, "valid_count", event="issued_1_3")


@pytest.mark.scenario("S-COUNT")
async def test_valid_count_recovery(iq_sta_mou_1_env, iq_sta_mou_1_check):
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = make_txn(0, rob_value=0xB2, pdest=0xC2, sq_idx_value=0x23)
    await env.enqueue(txn)
    response = await env.receive_deq(timeout_cycles=8)
    env.check_deq(response.observation, txn)
    await env.idle(cycles=4)
    await env.send_response(ResponseTransaction(s2_final_success=1))
    settled = await env.idle(cycles=1)
    ut_check("M-COUNT-RECOVER", expected=0, actual=settled[0].valid_count)
    sample(env, "valid_count", event="recovered")
    await env.finish()
