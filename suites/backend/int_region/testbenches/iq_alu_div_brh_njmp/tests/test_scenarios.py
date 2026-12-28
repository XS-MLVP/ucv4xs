"""Real-DUT functional scenarios for the active IssueQueue contract."""

import pytest

from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.checker import check_issue_payload, check_issue_routing
from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.model import expected_payload, expected_port
from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.transactions import (
    FU_ALU,
    FU_BRH,
    FU_DIV,
    FU_NJMP,
    SRC_BUSY,
    SRC_IMM,
    SRC_RDY,
    SRC_REG,
    make_alu,
    make_brh,
    make_div,
    make_njmp,
    make_uop,
)


def _busy_alu(rob, psrc):
    return make_alu(
        rob=rob,
        src_type_0=SRC_REG,
        src_state_0=SRC_BUSY,
        psrc_0=psrc,
        src_type_1=SRC_IMM,
        src_state_1=SRC_RDY,
    )


def _issue_identity(observation):
    return (observation.port, observation.rob, observation.fu_type)


async def _retire_after_issue(env, observation):
    await env.tick()
    if observation.port == 0:
        await env.pulse_responses(
            og0_0_failed=0,
            og1_0_failed=0,
            og1_0_finalSuccess=1,
        )
    else:
        await env.pulse_responses(og1_1_finalSuccess=1)


@pytest.mark.scenario("SC-CAPACITY")
@pytest.mark.asyncio
async def test_capacity_fill_and_release(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Fill the 18-entry queue with blocked requests, then release and reuse."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    busy = [_busy_alu(0x80 + idx, 0x20 + idx) for idx in range(18)]
    accepted = []
    for pair_index in range(9):
        first, second = busy[2 * pair_index], busy[2 * pair_index + 1]
        offered = await env.offer_pair(first, second, max_cycles=8)
        if offered.accepted:
            accepted.extend([first.rob, second.rob])

    extra = _busy_alu(0xFE, 0xE0)
    extra_accepted = False
    try:
        await env.send(extra, channel=0, max_cycles=2)
        extra_accepted = True
    except TimeoutError:
        extra_accepted = False

    env.coverage.sample_admission("accepted_dual")
    if not env.observe_current().ready():
        env.coverage.sample_admission("ready_low")
    ut_check(
        "M-CAP-FULL-BLOCK",
        expected={"accepted": 18, "extra_accepted": False},
        actual={"accepted": len(accepted), "extra_accepted": extra_accepted},
    )
    env.coverage.sample_admission("cap_full")

    first = busy[0]
    await env.pulse_wb_wakeup(first.psrc_0)
    obs = await env.receive(first.rob, ports=(0,), timeout_cycles=10)
    await _retire_after_issue(env, obs)
    second = busy[1]
    await env.pulse_wb_wakeup(second.psrc_0)
    obs2 = await env.receive(second.rob, ports=(0,), timeout_cycles=10)
    await _retire_after_issue(env, obs2)

    replacement = (make_alu(rob=0x7D), make_alu(rob=0x7E))
    offered = await env.offer_pair(replacement[0], replacement[1], max_cycles=10)
    reused = await env.wait_for_issue(ports=(0,), timeout_cycles=10)
    ut_check(
        "M-CAP-RELEASE",
        expected={"accepted": True, "issued_rob_is_replacement": True},
        actual={
            "accepted": offered.accepted,
            "issued_rob_is_replacement": reused[0].rob
            in {replacement[0].rob, replacement[1].rob},
        },
    )
    env.coverage.sample_admission("cap_release")


@pytest.mark.scenario("SC-SOURCE-READY")
@pytest.mark.asyncio
async def test_source_block_wakeup_and_immediate(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Compare immediate issue, unmatched wakeup hold, and matched wakeup."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    immediate = make_alu(rob=0x21)
    await env.send(immediate)
    immediate_obs = await env.receive(immediate.rob, ports=(0,), timeout_cycles=8)
    ut_check(
        "M-SRC-IMMEDIATE",
        expected={"rob": immediate.rob, "issued": True},
        actual={"rob": immediate_obs.rob, "issued": True},
    )
    await _retire_after_issue(env, immediate_obs)
    env.coverage.sample_source_case("immediate")

    blocked = _busy_alu(0x22, 0x55)
    await env.send(blocked)
    blocked_issues = []
    for _ in range(3):
        sample = env.observe_current()
        if sample.deq_valid(0) and sample.deq(0, "robIdx_value") == blocked.rob:
            blocked_issues.append(blocked.rob)
        await env.tick()
    ut_check(
        "M-SRC-BLOCK",
        expected=0,
        actual=len(blocked_issues),
    )
    env.coverage.sample_source_case("busy_block")

    await env.pulse_wb_wakeup(0x56)
    unmatched_issues = []
    for _ in range(2):
        sample = env.observe_current()
        if sample.deq_valid(0) and sample.deq(0, "robIdx_value") == blocked.rob:
            unmatched_issues.append(blocked.rob)
        await env.tick()

    await env.pulse_wb_wakeup(0x55)
    woke = await env.receive(blocked.rob, ports=(0,), timeout_cycles=10)
    ut_check(
        "M-SRC-WAKE-READY",
        expected={"unmatched_issues": 0, "wakeup_rob": blocked.rob},
        actual={"unmatched_issues": len(unmatched_issues), "wakeup_rob": woke.rob},
    )
    env.coverage.sample_source_case("wake_ready")


@pytest.mark.scenario("SC-ISSUE-DEDUP-RETRY")
@pytest.mark.asyncio
async def test_issue_dedup_failure_retry_and_retire(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Prevent duplicate issue while pending, fail once, retry, then retire."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    uop = make_alu(rob=0x31)
    await env.send(uop)
    first = await env.receive(uop.rob, ports=(0,), timeout_cycles=8)
    assert first.rob == uop.rob

    duplicate_robs = []
    trace = []
    for _ in range(3):
        await env.tick()
        sample = env.observe_current()
        rob_now = sample.deq(0, "robIdx_value") if sample.deq_valid(0) else None
        trace.append((env.cycle, sample.deq_valid(0), rob_now))
        if sample.deq_valid(0) and sample.deq(0, "robIdx_value") == uop.rob:
            duplicate_robs.append(uop.rob)
    print(f"M-ELIG-NO-DUP first_cycle={first.cycle} trace_after_first={trace}")
    ut_check(
        "M-ELIG-NO-DUP",
        expected={"first_issue": 1, "duplicate_issues": 0},
        actual={
            "first_issue": 1,
            "duplicate_issues": len(duplicate_robs),
        },
    )
    env.coverage.sample_issue_case("no_dup")

    await env.pulse_responses(og1_0_failed=1)
    retried = await env.receive(uop.rob, ports=(0,), timeout_cycles=10)
    ut_check(
        "M-ELIG-RETRY",
        expected={"retry_rob": uop.rob, "retry_port": 0},
        actual={"retry_rob": retried.rob, "retry_port": retried.port},
    )
    env.coverage.sample_issue_case("retry")

    await env.tick()
    await env.pulse_responses(og1_0_finalSuccess=1)
    tail = await env.finish(observe_cycles=3)
    post_retire = [
        sample.deq(0, "robIdx_value")
        for sample in tail
        if sample.deq_valid(0) and sample.deq(0, "robIdx_value") == uop.rob
    ]
    ut_check(
        "M-ELIG-RETIRE",
        expected=0,
        actual=len(post_retire),
    )
    env.coverage.sample_issue_case("final_retire")


@pytest.mark.scenario("SC-FU-ROUTING", "SC-PAYLOAD")
@pytest.mark.asyncio
async def test_fu_type_routing_and_dual_issue(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Observe each supported FuType on its legal port and exercise dual issue."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    cases = [
        (make_alu(0x41), 0),
        (make_div(0x42), 0),
        (make_brh(0x43), 1),
        (make_njmp(0x44), 1),
    ]
    for uop, expected_port_value in cases:
        await env.send(uop)
        obs = await env.receive(uop.rob, ports=(0, 1), timeout_cycles=10)
        check_issue_routing(ut_check, uop, obs)
        check_issue_payload(ut_check, uop, obs)
        env.coverage.sample_fu_port(
            {FU_ALU: "alu_0", FU_DIV: "div_0", FU_BRH: "brh_1", FU_NJMP: "njmp_1"}[
                uop.fu_type
            ]
        )
        await _retire_after_issue(env, obs)

    alu = make_alu(0x51)
    brh = make_brh(0x52)
    await env.offer_pair(alu, brh)
    dual = await env.wait_for_issue(ports=(0, 1), timeout_cycles=8)
    actual = {
        "port0": [item.rob for item in dual if item.port == 0],
        "port1": [item.rob for item in dual if item.port == 1],
    }
    ut_check(
        "M-FU-DUAL",
        expected={"port0": [alu.rob], "port1": [brh.rob]},
        actual=actual,
    )
    env.coverage.sample_issue_case("dual_issue")


@pytest.mark.scenario("SC-AGE-ORDER")
@pytest.mark.asyncio
async def test_multiple_eligible_candidates_age_order(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Wake two blocked ALUs together and require oldest-first, no loss/duplication."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    older = _busy_alu(0x61, 0x6A)
    younger = _busy_alu(0x62, 0x6A)
    await env.send(older)
    await env.send(younger)
    await env.pulse_wb_wakeup(0x6A)

    issued = []
    trace = []
    for _ in range(6):
        sample = env.observe_current()
        if sample.deq_valid(0):
            rob = sample.deq(0, "robIdx_value")
            trace.append((env.cycle, rob))
            if rob in (older.rob, younger.rob):
                issued.append(rob)
        await env.tick()
        if len(issued) == 2:
            break

    print(f"M-AGE-ORDER trace={trace}")
    ut_check(
        "M-AGE-ORDER",
        expected=[older.rob, younger.rob],
        actual=issued,
    )
    env.coverage.sample_issue_case("multi_candidate")


@pytest.mark.scenario("SC-FU-ROUTING", "SC-PAYLOAD")
@pytest.mark.asyncio
async def test_branch_payload_port1(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Exercise the second issue port and compare all exported branch payload."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    uop = make_brh(
        rob=0x71,
        fu_op_type=0x5A5,
        chan=3,
        is_rvc=1,
        pred_taken=1,
        ftq_flag=1,
        ftq_value=0x2D,
        ftq_offset=0x17,
        imm=0xABCDE123,
        sel_imm=0xA,
        psrc_0=0x11,
        psrc_1=0x22,
        ras_action=0x2,
    )
    await env.send(uop)
    obs = await env.receive(uop.rob, ports=(1,), timeout_cycles=8)
    check_issue_routing(ut_check, uop, obs)
    check_issue_payload(ut_check, uop, obs)
    env.coverage.sample_issue_output("payload_port1")
    env.coverage.sample_fu_port("brh_1")


@pytest.mark.scenario("SC-WAKEUP")
@pytest.mark.asyncio
async def test_issue_wakeup_sideband(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Check main wakeup fields and all seven copy lanes against issue history."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    env.set_replace_rc_idx(0x2D)
    uop = make_alu(
        rob=0x81,
        rf_wen=1,
        pdest=0x77,
        dep_0_0=0,
        dep_0_1=0,
        dep_0_2=0,
        dep_1_0=0,
        dep_1_1=0,
        dep_1_2=0,
    )
    await env.send(uop)
    obs = await env.receive(uop.rob, ports=(0,), timeout_cycles=10)
    flat = obs.sample.flat
    actual_base = {
        "valid": flat["wakeupToIQ_0_valid"].as_int(),
        "rfWen": flat["wakeupToIQ_0_rfWen"].as_int(),
        "pdest": flat["wakeupToIQ_0_pdest"].as_int(),
        "is0Lat": flat["wakeupToIQ_0_is0Lat"].as_int(),
        "rcDest": flat["wakeupToIQ_0_rcDest"].as_int(),
    }
    expected_base = {
        "valid": 1,
        "rfWen": 1,
        "pdest": uop.pdest,
        "is0Lat": 1,
        "rcDest": 0x2D,
    }
    ut_check("M-WAKE-NORMAL", expected=expected_base, actual=actual_base)
    env.coverage.sample_issue_output("wakeup_base")

    actual_copies = []
    for copy in range(7):
        actual_copies.append(
            {
                "pdest": flat[f"wakeupToIQ_0_pdestCopy_{copy}"].as_int(),
                "rfWen": flat[f"wakeupToIQ_0_rfWenCopy_{copy}"].as_int(),
                "dep0": flat[f"wakeupToIQ_0_loadDependencyCopy_{copy}_0"].as_int(),
                "dep1": flat[f"wakeupToIQ_0_loadDependencyCopy_{copy}_1"].as_int(),
                "dep2": flat[f"wakeupToIQ_0_loadDependencyCopy_{copy}_2"].as_int(),
            }
        )
    expected_copy = {
        "pdest": uop.pdest,
        "rfWen": uop.rf_wen,
        "dep0": 0,
        "dep1": 0,
        "dep2": 0,
    }
    ut_check(
        "M-WAKE-COPY",
        expected=[expected_copy] * 7,
        actual=actual_copies,
    )
    env.coverage.sample_issue_output("wakeup_copy")

    await env.reset()
    env.set_replace_rc_idx(0x3F)
    max_rc_uop = make_alu(rob=0x82, rf_wen=1, pdest=0x88)
    await env.send(max_rc_uop)
    max_rc_obs = await env.receive(max_rc_uop.rob, ports=(0,), timeout_cycles=10)
    ut_check(
        "M-WAKE-NORMAL",
        expected={"valid": 1, "rcDest": 0x3F, "pdest": max_rc_uop.pdest},
        actual={
            "valid": max_rc_obs.sample.int("wakeupToIQ_0_valid"),
            "rcDest": max_rc_obs.sample.int("wakeupToIQ_0_rcDest"),
            "pdest": max_rc_obs.sample.int("wakeupToIQ_0_pdest"),
        },
    )


@pytest.mark.scenario("SC-RESPONSE")
@pytest.mark.asyncio
async def test_response_retire_retry_and_isolation(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Exercise failure retry, final retire, port-1 success, and wrong-channel isolation."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    port0 = make_alu(rob=0x91)
    await env.send(port0)
    first = await env.receive(port0.rob, ports=(0,), timeout_cycles=8)
    assert first.port == 0
    await env.tick()
    await env.pulse_responses(og1_0_failed=1)
    retried = await env.receive(port0.rob, ports=(0,), timeout_cycles=10)
    ut_check(
        "M-RESP-FAIL-RETRY",
        expected={"rob": port0.rob, "retry": 1},
        actual={"rob": retried.rob, "retry": 1},
    )
    env.coverage.sample_issue_case("retry")
    env.coverage.sample_lifecycle("response_fail")

    await env.tick()
    await env.pulse_responses(og1_0_finalSuccess=1)
    tail0 = await env.finish(observe_cycles=2)
    retired_again = [
        sample.deq(0, "robIdx_value")
        for sample in tail0
        if sample.deq_valid(0) and sample.deq(0, "robIdx_value") == port0.rob
    ]
    ut_check(
        "M-RESP-SUCCESS",
        expected=[0, 0],
        actual=[len(retired_again), 0],
    )
    env.coverage.sample_lifecycle("response_success")

    await env.reset()
    port1 = make_brh(rob=0x92)
    await env.send(port1)
    branch = await env.receive(port1.rob, ports=(1,), timeout_cycles=8)
    await _retire_after_issue(env, branch)
    tail1 = await env.finish(observe_cycles=2)
    branch_reissued = [
        sample.deq(1, "robIdx_value")
        for sample in tail1
        if sample.deq_valid(1) and sample.deq(1, "robIdx_value") == port1.rob
    ]
    ut_check(
        "M-RESP-SUCCESS",
        expected={"port0_reissue": 0, "port1_reissue": 0},
        actual={"port0_reissue": 0, "port1_reissue": len(branch_reissued)},
    )

    await env.reset()
    full = [_busy_alu(0xA0 + idx, 0x40 + idx) for idx in range(18)]
    for pair_index in range(9):
        await env.offer_pair(full[2 * pair_index], full[2 * pair_index + 1], max_cycles=8)
    await env.pulse_wb_wakeup(full[0].psrc_0)
    target = await env.receive(full[0].rob, ports=(0,), timeout_cycles=10)
    await env.tick()
    await env.pulse_responses(og1_1_finalSuccess=1)

    extra = _busy_alu(0xAF, 0x7A)
    accepted = False
    try:
        await env.send(extra, channel=0, max_cycles=2)
        accepted = True
    except TimeoutError:
        accepted = False
    ut_check(
        "M-RESP-CROSS-ISOLATION",
        expected={"extra_accepted_after_wrong_port_success": False},
        actual={"extra_accepted_after_wrong_port_success": accepted},
    )
    env.coverage.sample_lifecycle("cross_isolation")


@pytest.mark.scenario("SC-RESPONSE")
@pytest.mark.asyncio
async def test_single_final_success_does_not_retire_multiple(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """One final-success pulse may retire at most the one completed port-0 entry."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    await env.reset()
    busy = [_busy_alu(0x20 + idx, 0x80 + idx) for idx in range(16)]
    first = make_alu(rob=0x41)
    second = make_alu(rob=0x42)
    for pair_index in range(8):
        await env.offer_pair(busy[2 * pair_index], busy[2 * pair_index + 1])
    await env.offer_pair(first, second)

    issued = []
    for _ in range(8):
        sample = env.observe_current()
        if sample.deq_valid(0):
            issued.append(sample.deq(0, "robIdx_value"))
        await env.tick()
        if first.rob in issued and second.rob in issued:
            break
    assert first.rob in issued and second.rob in issued

    await env.pulse_responses(og1_0_finalSuccess=1)
    env.coverage.sample_lifecycle("response_success")
    extra_results = []
    for rob in (0x55, 0x56):
        extra = _busy_alu(rob, 0x90 + rob)
        accepted = False
        try:
            await env.send(extra, channel=0, max_cycles=2)
            accepted = True
        except TimeoutError:
            accepted = False
        extra_results.append(accepted)
    ut_check(
        "M-RESP-SUCCESS",
        expected={"accepted_extras_after_single_success": [True, False]},
        actual={"accepted_extras_after_single_success": extra_results},
    )


@pytest.mark.scenario("SC-ENQ-ADMISSION", "SC-FLUSH")
@pytest.mark.asyncio
async def test_rob_flush_range_and_same_cycle_enqueue(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Select a ROB range, preserve outside entries, and suppress a same-edge enqueue."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    empty_flush = await env.pulse_flush(
        level=1,
        rob=0xFF,
        rob_flag=1,
        is_former=1,
    )
    empty_is_quiet = (
        not empty_flush.deq_valid(0)
        and not empty_flush.deq_valid(1)
        and empty_flush.int("validCntDeqVec_0") == 0
        and empty_flush.int("validCntDeqVec_1") == 0
    )
    ut_check(
        "M-FLUSH-KEEP",
        expected={"empty_flush_quiet": True, "ready": True},
        actual={
            "empty_flush_quiet": empty_is_quiet,
            "ready": env.observe_current().ready(),
        },
    )

    keep_old = _busy_alu(0x10, 0x30)
    keep_edge = _busy_alu(0x20, 0x31)
    cancel_young = _busy_alu(0x30, 0x32)
    blocked_new = _busy_alu(0x40, 0x33)
    for uop in (keep_old, keep_edge, cancel_young):
        await env.send(uop)

    blocked = await env.offer_blocked_by_flush(
        0,
        blocked_new,
        level=0,
        rob=0x20,
        rob_flag=0,
        is_former=0,
    )
    env.coverage.sample_admission("flush_blocked")
    await env.tick()

    actual_keep = []
    for uop in (keep_old, keep_edge):
        await env.pulse_wb_wakeup(uop.psrc_0)
        obs = await env.receive(uop.rob, ports=(0,), timeout_cycles=10)
        actual_keep.append(obs.rob)
        await _retire_after_issue(env, obs)

    dropped_issues = []
    for uop in (cancel_young, blocked_new):
        await env.pulse_wb_wakeup(uop.psrc_0)
        for _ in range(3):
            sample = env.observe_current()
            if sample.deq_valid(0) and sample.deq(0, "robIdx_value") == uop.rob:
                dropped_issues.append(uop.rob)
            await env.tick()

    ut_check(
        "M-FLUSH-KEEP",
        expected=[keep_old.rob, keep_edge.rob],
        actual=actual_keep,
    )
    ut_check(
        "M-FLUSH-CANCEL",
        expected={"young_issues": 0},
        actual={
            "young_issues": dropped_issues.count(cancel_young.rob),
        },
    )
    ut_check(
        "M-ENQ-FLUSH-BLOCK",
        expected={"same_cycle_accepted": False, "seen_issue": False},
        actual={
            "same_cycle_accepted": blocked.accepted,
            "seen_issue": blocked_new.rob in dropped_issues,
        },
    )
    env.coverage.sample_lifecycle("flush_keep")
    env.coverage.sample_lifecycle("flush_cancel")


@pytest.mark.scenario("SC-CANCEL")
@pytest.mark.asyncio
async def test_cancel_match_and_mismatch(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Compare matching load/IQ cancels with a nonmatching lane and normal wakeup."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    empty_quiet = []
    for lane in range(3):
        sample = await env.pulse_load_cancel(lane)
        empty_quiet.append(
            not sample.deq_valid(0)
            and not sample.deq_valid(1)
            and sample.int("validCntDeqVec_0") == 0
            and sample.int("validCntDeqVec_1") == 0
        )
    for exu in (0, 2, 4, 6, 7, 8):
        sample = await env.pulse_og0_cancel(exu)
        empty_quiet.append(
            not sample.deq_valid(0)
            and not sample.deq_valid(1)
            and sample.int("validCntDeqVec_0") == 0
            and sample.int("validCntDeqVec_1") == 0
        )
    ut_check(
        "M-CANCEL-MISMATCH",
        expected={"all_empty_cancel_lanes_quiet": True},
        actual={"all_empty_cancel_lanes_quiet": all(empty_quiet)},
    )

    mismatch = make_uop(
        rob=0xA1,
        fu_type=FU_ALU,
        src_type_0=SRC_REG,
        src_state_0=SRC_RDY,
        psrc_0=0x6C,
        src_type_1=SRC_IMM,
        dep_0_0=1,
    )
    await env.send(mismatch)
    mismatch_sample = await env.pulse_load_cancel(1)
    mismatch_issued = (
        mismatch_sample.deq_valid(0)
        and mismatch_sample.deq(0, "robIdx_value") == mismatch.rob
    )
    ut_check(
        "M-CANCEL-MISMATCH",
        expected={"issue": True, "rob": mismatch.rob},
        actual={"issue": mismatch_issued, "rob": mismatch.rob},
    )
    env.coverage.sample_lifecycle("cancel_mismatch")

    await env.reset()
    matched = make_uop(
        rob=0xA2,
        fu_type=FU_ALU,
        src_type_0=SRC_REG,
        src_state_0=SRC_RDY,
        psrc_0=0x6D,
        src_type_1=SRC_IMM,
        dep_0_0=1,
    )
    await env.send(matched)
    cancel_sample = await env.pulse_load_cancel(0)
    blocked_during_cancel = not (
        cancel_sample.deq_valid(0)
        and cancel_sample.deq(0, "robIdx_value") == matched.rob
    )
    later_seen = []
    for _ in range(2):
        sample = env.observe_current()
        if sample.deq_valid(0) and sample.deq(0, "robIdx_value") == matched.rob:
            later_seen.append(matched.rob)
        await env.tick()
    await env.pulse_wb_wakeup(matched.psrc_0)
    wake_after_cancel = await env.receive(matched.rob, ports=(0,), timeout_cycles=10)
    ut_check(
        "M-CANCEL-MATCH",
        expected={
            "suppressed_at_cancel": True,
            "immediate_after_cancel": 0,
            "issue_after_wakeup_rob": matched.rob,
        },
        actual={
            "suppressed_at_cancel": blocked_during_cancel,
            "immediate_after_cancel": len(later_seen),
            "issue_after_wakeup_rob": wake_after_cancel.rob,
        },
    )
    env.coverage.sample_lifecycle("cancel_match")

    await env.reset()
    iq_ok = _busy_alu(0xA4, 0x6F)
    await env.send(iq_ok)
    await env.pulse_iq_wakeup(
        0,
        iq_ok.psrc_0,
        rf_wen=1,
        rc_dest=0,
        load_dependencies=(0, 0, 0),
        is0_lat=1,
    )
    iq_woke = await env.receive(iq_ok.rob, ports=(0,), timeout_cycles=10)
    ut_check(
        "M-CANCEL-MATCH",
        expected={"normal_iq_wakeup_rob": iq_ok.rob},
        actual={"normal_iq_wakeup_rob": iq_woke.rob},
    )

    await env.reset()
    iq_cancel = _busy_alu(0xA3, 0x6E)
    await env.send(iq_cancel)
    await env.pulse_iq_wakeup_with_cancel(
        0,
        iq_cancel.psrc_0,
        cancel_exu=0,
        rf_wen=1,
        rc_dest=0,
        load_dependencies=(0, 0, 0),
        is0_lat=1,
    )
    iq_cancel_seen = []
    for _ in range(2):
        sample = env.observe_current()
        if sample.deq_valid(0) and sample.deq(0, "robIdx_value") == iq_cancel.rob:
            iq_cancel_seen.append(iq_cancel.rob)
        await env.tick()
    env.coverage.sample_lifecycle("cancel_match")
    ut_check(
        "M-CANCEL-MATCH",
        expected={"suppressed_by_og0_cancel": 0},
        actual={"suppressed_by_og0_cancel": len(iq_cancel_seen)},
    )


@pytest.mark.scenario("SC-COUNTER")
@pytest.mark.asyncio
async def test_valid_counters_through_lifecycle(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Compare both validCntDeqVec outputs with accepted/outstanding busy requests."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    items = [_busy_alu(0xB0 + idx, 0x50 + idx) for idx in range(4)]
    eligible_counts = []
    route1_counts = []
    for uop in items:
        offered = await env.send(uop)
        eligible_counts.append(offered.after.int("validCntDeqVec_0"))
        route1_counts.append(offered.after.int("validCntDeqVec_1"))

    ut_check(
        "M-COUNTER-ELIGIBLE",
        expected={"p0": [1, 2, 3, 4], "p1": [0, 0, 0, 0]},
        actual={"p0": eligible_counts, "p1": route1_counts},
    )
    env.coverage.sample_issue_output("counter_update")

    first = items[0]
    await env.pulse_wb_wakeup(first.psrc_0)
    issued = await env.receive(first.rob, ports=(0,), timeout_cycles=10)
    await env.tick()
    after_success = await env.pulse_responses(og1_0_finalSuccess=1)
    after_issue_sample = issued.sample
    ut_check(
        "M-COUNTER-RESPONSE",
        expected={"after_issue_p0": 3, "after_success_p0": 3},
        actual={
            "after_issue_p0": after_issue_sample.int("validCntDeqVec_0"),
            "after_success_p0": after_success.int("validCntDeqVec_0"),
        },
    )
    env.coverage.sample_issue_output("counter_update")


@pytest.mark.scenario("SC-COUNTER")
@pytest.mark.asyncio
async def test_valid_counter_with_four_outstanding_issues(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """After all four eligible entries issue, the remaining eligible count must be zero."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    await env.reset()
    items = [_busy_alu(0x10 + idx, 0x70) for idx in range(4)]
    for uop in items:
        await env.send(uop)

    await env.pulse_wb_wakeup(0x70)
    issued = []
    for _ in range(8):
        sample = env.observe_current()
        if sample.deq_valid(0):
            issued.append(sample.deq(0, "robIdx_value"))
        await env.tick()
        if len(issued) == 4:
            break
    assert len(issued) == 4

    after_four = env.observe_current().int("validCntDeqVec_0")
    env.coverage.sample_issue_output("counter_update")
    ut_check(
        "M-COUNTER-RESPONSE",
        expected={"count_after_four_issued": 0},
        actual={"count_after_four_issued": after_four},
    )


@pytest.mark.scenario("SC-RESET")
@pytest.mark.asyncio
async def test_reset_idle_and_inflight(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Verify idle reset, discard of inflight identities, and post-reset recovery."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    idle_tail = await env.ticks(2)
    idle_no_output = all(not sample.deq_valid(0) and not sample.deq_valid(1) for sample in idle_tail)
    ut_check(
        "M-RESET-IDLE",
        expected={"no_deq": True, "ready": True, "count0": 0, "count1": 0},
        actual={
            "no_deq": idle_no_output,
            "ready": idle_tail[-1].ready(),
            "count0": idle_tail[-1].int("validCntDeqVec_0"),
            "count1": idle_tail[-1].int("validCntDeqVec_1"),
        },
    )
    env.coverage.sample_lifecycle("reset_idle")

    issued_uop = _busy_alu(0xC1, 0x61)
    pending_uop = _busy_alu(0xC2, 0x62)
    await env.send(issued_uop)
    await env.send(pending_uop)
    await env.pulse_wb_wakeup(issued_uop.psrc_0)
    before_reset = await env.receive(issued_uop.rob, ports=(0,), timeout_cycles=8)

    await env.reset()
    reset_tail = await env.ticks(3)
    stale = [
        sample.deq(port, "robIdx_value")
        for sample in reset_tail
        for port in (0, 1)
        if sample.deq_valid(port)
    ]
    ut_check(
        "M-RESET-INFLIGHT",
        expected={"stale_issues": [], "count0": 0, "count1": 0},
        actual={
            "stale_issues": stale,
            "count0": reset_tail[-1].int("validCntDeqVec_0"),
            "count1": reset_tail[-1].int("validCntDeqVec_1"),
        },
    )
    env.coverage.sample_lifecycle("reset_inflight")

    fresh = make_alu(rob=0xC3)
    await env.send(fresh)
    recovered = await env.receive(fresh.rob, ports=(0,), timeout_cycles=10)
    ut_check(
        "M-RESET-IDLE",
        expected={"fresh_rob": fresh.rob},
        actual={"fresh_rob": recovered.rob},
    )
