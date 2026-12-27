"""Source-readiness wakeup paths across all exported producers."""

from __future__ import annotations

import pytest

from suites.backend.int_region.testbenches.iq_alu_bku_vset.checker import (
    check_deq_payload,
    check_identity_sequence,
    check_no_activity,
    check_og1_payload,
)
from suites.backend.int_region.testbenches.iq_alu_bku_vset.coverage import sample_source_gate
from suites.backend.int_region.testbenches.iq_alu_bku_vset.transactions import FU_ALU, IssueUop


_SOURCE_CASES = [
    ("wb-delayed", 0),
    *[(f"iq-{index}", index) for index in range(9)],
    *[(f"iq-delayed-{index}", index) for index in range(9)],
]


def _identity(uop: IssueUop) -> tuple[int, int, int, int]:
    return (uop.rob_idx_flag, uop.rob_idx, uop.rob_idx_is_former, uop.pdest)


async def _exercise_dual_source_wakeup(env, ut_check, *, delayed: bool):
    psrc = 0xFF
    rc_dest = 0x3F
    uop = IssueUop(
        fu_type=FU_ALU,
        rob_idx=0x77 if delayed else 0x76,
        pdest=0xFE if delayed else 0xFD,
        src_type_0=1,
        src_type_1=1,
        psrc_0=psrc,
        psrc_1=psrc,
        src_state_0=0,
        src_state_1=0,
        src_state_vl=1,
        rf_wen=0,
        use_reg_cache_0=1,
        use_reg_cache_1=1,
        reg_cache_idx_0=rc_dest,
        reg_cache_idx_1=rc_dest,
        dep0_0=3,
        dep0_1=3,
        dep0_2=3,
        dep1_0=3,
        dep1_1=3,
        dep1_2=3,
    )

    await env.reset()
    start = len(env.history)
    accepted = await env.offer(uop)
    blocked = [accepted]
    if not delayed:
        blocked.extend(await env.idle_cycles(1))
    check_no_activity(ut_check, "M-SOURCE-BLOCK", blocked)
    wakeup = {
        "iq_wakeup_rf_wen": 1,
        "iq_wakeup_pdest": psrc,
        "iq_wakeup_is0lat": 1,
        "iq_wakeup_dep0": 3,
        "iq_wakeup_dep1": 3,
        "iq_wakeup_dep2": 3,
        "iq_wakeup_rc_dest": rc_dest,
    }
    mask_key = "iq_wakeup_delayed_mask" if delayed else "iq_wakeup_mask"
    wakeup[mask_key] = 1 << 5
    await env.cycle(**wakeup)
    responses = await env.wait_for_total_dequeues(
        start=start,
        total=1,
        timeout_cycles=16,
    )
    sample_source_gate("busy_blocked")
    sample_source_gate("wake_completed")
    check_identity_sequence(ut_check, "M-SOURCE-WAKE", [_identity(uop)], responses)
    check_deq_payload(ut_check, uop, responses[0])
    check_og1_payload(ut_check, uop, responses[0])
    await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-SOURCE", "S-WAKEUP", "S-PAYLOAD")
async def test_live_wakeup_updates_both_sources(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    await _exercise_dual_source_wakeup(env, ut_check, delayed=False)


@pytest.mark.scenario("S-SOURCE", "S-WAKEUP", "S-PAYLOAD")
async def test_delayed_wakeup_updates_both_sources(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    await _exercise_dual_source_wakeup(env, ut_check, delayed=True)


@pytest.mark.scenario("S-SOURCE", "S-WAKEUP", "S-PAYLOAD", "S-ISSUE")
async def test_wakeup_updates_simple_entry_after_complex_fill(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    filler = [
        IssueUop(
            fu_type=FU_ALU,
            rob_idx=index,
            pdest=0x80 + index,
            src_type_0=1,
            src_type_1=0,
            psrc_0=0x40 + index,
            src_state_0=1,
            src_state_1=1,
        )
        for index in range(12)
    ]
    target = IssueUop(
        fu_type=FU_ALU,
        rob_idx=0x20,
        pdest=0xFF,
        src_type_0=1,
        src_type_1=1,
        psrc_0=0xFF,
        psrc_1=0xFF,
        src_state_0=0,
        src_state_1=0,
        rf_wen=0,
        use_reg_cache_0=1,
        use_reg_cache_1=1,
        reg_cache_idx_0=0x3F,
        reg_cache_idx_1=0x3F,
    )

    await env.reset()
    start = len(env.history)
    for index in range(0, len(filler), 2):
        await env.offer_pair(
            filler[index],
            filler[index + 1],
            busy_table=0b111,
            timeout_cycles=8,
        )
    accepted = await env.offer(target, busy_table=0b111, timeout_cycles=8)
    settled = await env.cycle(busy_table=0b111)
    check_no_activity(ut_check, "M-SOURCE-BLOCK", [accepted, settled])
    await env.cycle(
        busy_table=0b111,
        iq_wakeup_mask=1 << 6,
        iq_wakeup_rf_wen=1,
        iq_wakeup_pdest=0xFF,
        iq_wakeup_rc_dest=0x3F,
    )
    await env.cycle(busy_table=0)
    responses = await env.wait_for_total_dequeues(
        start=start,
        total=len(filler) + 1,
        timeout_cycles=40,
    )
    expected = [*filler, target]
    check_identity_sequence(
        ut_check,
        "M-ISSUE-COMPLETE",
        [
            (uop.rob_idx_flag, uop.rob_idx, uop.rob_idx_is_former, uop.pdest)
            for uop in sorted(expected, key=lambda uop: uop.rob_idx)
        ],
        sorted(responses, key=lambda obs: obs.deq_rob_idx_value),
    )
    target_response = next(
        obs for obs in responses if obs.deq_rob_idx_value == target.rob_idx
    )
    check_deq_payload(ut_check, target, target_response)
    check_og1_payload(ut_check, target, target_response)
    await env.finish(observe_cycles=2)


@pytest.mark.parametrize(
    ("source_kind", "source_index"),
    _SOURCE_CASES,
    ids=[kind for kind, _ in _SOURCE_CASES],
)
@pytest.mark.scenario("S-SOURCE", "S-WAKEUP", "S-PAYLOAD")
async def test_wakeup_source_wakes_only_matching_dependency(
    iq_alu_bku_vset_env,
    iq_alu_bku_vset_check,
    source_kind,
    source_index,
):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    delayed = "delayed" in source_kind
    offset = 0x20 if delayed else 0
    psrc = 0xFF
    rc_dest = 0x3F
    uop = IssueUop(
        fu_type=FU_ALU,
        rob_idx=0x20 + offset + source_index,
        pdest=0xFF if delayed else 0xFE,
        src_type_0=1,
        src_type_1=0,
        psrc_0=psrc,
        src_state_0=0,
        src_state_1=1,
        rf_wen=0,
        use_reg_cache_0=1,
        reg_cache_idx_0=rc_dest if delayed else 0,
        dep0_0=3,
        dep0_1=3,
        dep0_2=3,
    )

    await env.reset()
    start = len(env.history)
    accepted = await env.offer(uop)
    blocked = [accepted]
    if not delayed:
        blocked.extend(await env.idle_cycles(1))
    check_no_activity(ut_check, "M-SOURCE-BLOCK", blocked)

    wakeup = {
        "iq_wakeup_rf_wen": 1,
        "iq_wakeup_pdest": psrc,
        "iq_wakeup_is0lat": 1,
        "iq_wakeup_dep0": 3,
        "iq_wakeup_dep1": 3,
        "iq_wakeup_dep2": 3,
        "iq_wakeup_rc_dest": rc_dest,
    }
    if source_kind.startswith("iq-delayed-"):
        wakeup["iq_wakeup_delayed_mask"] = 1 << source_index
    elif source_kind.startswith("iq-"):
        wakeup["iq_wakeup_mask"] = 1 << source_index
    elif source_kind == "wb-delayed":
        wakeup["wb_wakeup_delayed_valid"] = 1
        wakeup["wb_wakeup_rf_wen"] = 1
        wakeup["wb_wakeup_pdest"] = psrc
    else:
        raise AssertionError(f"unknown wakeup source {source_kind}")

    await env.cycle(**wakeup)
    responses = await env.wait_for_total_dequeues(
        start=start,
        total=1,
        timeout_cycles=16,
    )
    sample_source_gate("busy_blocked")
    sample_source_gate("wake_completed")
    check_identity_sequence(ut_check, "M-SOURCE-WAKE", [_identity(uop)], responses)
    check_deq_payload(ut_check, uop, responses[0])
    check_og1_payload(ut_check, uop, responses[0])
    await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-PAYLOAD", "S-WAKEUP", "S-ISSUE")
async def test_legal_src_type_domain(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    src_types = (0, 1, 2, 4, 8)
    uops = [
        IssueUop(
            fu_type=FU_ALU,
            rob_idx=0x30 + src_index * 2 + lane,
            pdest=0xC0 + src_index * 2 + lane,
            src_type_0=src_type,
            src_type_1=src_type,
            psrc_0=0x50 + src_index,
            psrc_1=0x60 + src_index,
            src_state_0=1,
            src_state_1=1,
            dep0_0=(src_index + lane) % 4,
            dep0_1=(src_index + lane + 1) % 4,
            dep0_2=(src_index + lane + 2) % 4,
            dep1_0=(src_index + lane + 3) % 4,
            dep1_1=(src_index + lane + 2) % 4,
            dep1_2=(src_index + lane + 1) % 4,
        )
        for src_index, src_type in enumerate(src_types)
        for lane in range(2)
    ]

    await env.reset()
    start = len(env.history)
    for index in range(0, len(uops), 2):
        await env.offer_pair(uops[index], uops[index + 1])
    responses = await env.wait_for_total_dequeues(
        start=start,
        total=len(uops),
        timeout_cycles=50,
    )
    expected = [
        (uop.rob_idx_flag, uop.rob_idx, uop.rob_idx_is_former, uop.pdest)
        for uop in sorted(uops, key=lambda uop: uop.rob_idx)
    ]
    check_identity_sequence(
        ut_check,
        "M-ISSUE-COMPLETE",
        expected,
        sorted(responses, key=lambda obs: obs.deq_rob_idx_value),
    )
    by_rob = {obs.deq_rob_idx_value: obs for obs in responses}
    for uop in uops:
        check_deq_payload(ut_check, uop, by_rob[uop.rob_idx])
        check_og1_payload(ut_check, uop, by_rob[uop.rob_idx])
    await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-CANCEL")
async def test_cancel_controls_with_idle_queue_do_not_create_activity(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    await env.reset()
    start = len(env.history)
    await env.cycle(og0_cancel_mask=0x1D5, ld_cancel_mask=0b111)
    observations = await env.idle_cycles(2)
    check_no_activity(ut_check, "M-CANCEL-CONTROL", observations)
    ut_check(
        "M-CANCEL-CONTROL",
        expected={"dequeues": 0, "wakeups": 0},
        actual={
            "dequeues": len(env.previous_dequeues(start)),
            "wakeups": len(env.previous_wakeups(start)),
        },
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-SOURCE", "S-WAKEUP")
async def test_f2i_wakeup_reaches_broadcast_output(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    pdest = 0xFF
    await env.reset()
    start = len(env.history)
    await env.cycle(
        f2i_wakeup_valid=1,
        f2i_wakeup_rf_wen=1,
        f2i_wakeup_pdest=pdest,
    )
    observations = await env.idle_cycles(8)
    wakeups = env.previous_wakeups(start)
    actual = [
        (obs.wakeup_rf_wen, obs.wakeup_pdest, obs.wakeup_is0lat)
        for obs in wakeups
    ]
    ut_check(
        "M-WAKEUP-LAT",
        expected={"unexpected_deq": []},
        actual={
            "unexpected_deq": [obs.cycle for obs in observations if obs.deq_valid]
        },
    )
    ut_check(
        "M-WAKEUP-RFWEN",
        expected={"f2i_routes": [(1, pdest, 0)]},
        actual={"f2i_routes": actual},
    )
    await env.finish(observe_cycles=2)
