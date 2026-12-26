"""Functional scenario tests for L2TLBWrapper.

Each entry is collected by pytest and associated with one active scenario ID from
``ut_project/docs/spec/verification/L2TLBWrapper.md``.  The tests drive legal
stimulus on the real DUT, compare observed outputs with independent expectations
derived from the specification, and finish with bounded completion obligations.
"""

import pytest

from suites.memblock.mmu.testbenches.l2tlbwrapper.tests.dut_helpers import (
    aligned_line,
    configure_sv39,
    make_pte,
    pte_slot,
    pulse_flush,
    single_high_half_actual_outcome,
    single_high_half_outcome_ok,
    vpn_slice,
    wait_a_valid,
    wait_first_a_handshake,
)


async def _service_first_a_with_zero(env, channel, *, timeout_cycles=200):
    """Respond to the next A handshake with a single-beat zero PTE and wait for R."""
    seen = len(env.a_accepted_events)
    env.set_a_ready(1)
    for _ in range(timeout_cycles):
        snap = await env.run_cycles(1)
        while seen < len(env.a_accepted_events):
            event = env.a_accepted_events[seen]
            seen += 1
            env.set_a_ready(0)
            snap_d = await env.send_d(
                source=event["source"], data=0, opcode=0, size=0
            )
            if channel == 0 and snap_d.ch("r0_out")["resp_valid"]:
                return env.response_from_snapshot(snap_d, 0), snap_d
            if channel == 1 and snap_d.ch("r1_out")["resp_valid"]:
                return env.response_from_snapshot(snap_d, 1), snap_d
        if channel == 0 and snap.ch("r0_out")["resp_valid"]:
            return env.response_from_snapshot(snap, 0), snap
        if channel == 1 and snap.ch("r1_out")["resp_valid"]:
            return env.response_from_snapshot(snap, 1), snap
    raise TimeoutError("response not observed within bounded window")


async def _service_walk_single(env, vpn, ptes, *, timeout_cycles=400):
    """Service a 3-level Sv39 walk with single-beat D returns; return R0 response."""
    processed = 0
    a_events = []
    r0_resp = None
    env.set_a_ready(1)
    for _ in range(timeout_cycles):
        snap = await env.run_cycles(1)
        while processed < len(env.a_accepted_events):
            event = env.a_accepted_events[processed]
            processed += 1
            a_events.append(event)
            level = max(2 - (len(a_events) - 1), 0)
            slot = pte_slot(vpn, level)
            pte = ptes[min(len(a_events) - 1, len(ptes) - 1)]
            data = (pte << (64 * slot)) if slot < 4 else 0
            snap_d = await env.send_d(
                source=event["source"], data=data, opcode=0, size=0
            )
            if r0_resp is None and snap_d.ch("r0_out")["resp_valid"]:
                r0_resp = env.response_from_snapshot(snap_d, 0)
        if r0_resp is None and snap.ch("r0_out")["resp_valid"]:
            r0_resp = env.response_from_snapshot(snap, 0)
        if r0_resp is not None:
            break
    return a_events, r0_resp


@pytest.mark.scenario("S-ENV-R1")
async def test_env_r1_valid_consumed_without_ready(uca_l2tlbwrapper_env, ut_check):
    """S-ENV-R1: R1 valid beats are consumed without any ready signal."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    assert not env.response_supports_backpressure(1)
    env.set_a_ready(0)
    env.set_r0_ready(0)
    issued = env.issue_q(1, vpn=0x100, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    ut_check("M-ENV-R1", expected=1, actual=env.read_tlb_counter())
    ut_check("M-ENV-R1", expected=1, actual=env.ledger.accepted_q)

    r1_resp, r1_snap = await _service_first_a_with_zero(env, 1)
    ut_check("M-ENV-R1", expected=1, actual=r1_resp.channel)
    ut_check("M-ENV-R1", expected=1, actual=r1_snap.ch("r1_out")["resp_valid"])
    ut_check("M-ENV-R1", expected=0, actual=env.read_tlb_counter())
    ut_check("M-ENV-R1", expected=1, actual=len(env.ledger.r1_events))
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-ENV-R1", expected=True, actual=status.finished)
    ut_check("M-ENV-R1", expected=0, actual=status.count)


@pytest.mark.scenario("S-FLOW-COUNT")
async def test_flow_count_modulo_update_and_r0_backpressure(uca_l2tlbwrapper_env, ut_check):
    """S-FLOW-COUNT: count updates on real accepts/consumes and R0 backpressure."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_a_ready(0)
    env.set_r0_ready(0)

    # Query 1: accept increments to 1; D final does not decrement; R0 backpressure.
    issued = env.issue_q(0, vpn=0x100, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    ut_check("M-FLOW-COUNT", expected=1, actual=env.read_tlb_counter())
    resp1, _ = await _service_first_a_with_zero(env, 0)
    ut_check("M-FLOW-COUNT", expected=1, actual=env.read_tlb_counter())
    for _ in range(2):
        await env.run_cycles(1)
    ut_check(
        "M-FLOW-R0BP",
        expected=(1, False),
        actual=(env.read_tlb_counter(), env.ledger.r0_events[-1]["consumed"]),
    )
    env.set_r0_ready(1)
    await env.run_cycles(1)
    ut_check("M-FLOW-R0BP", expected=0, actual=env.read_tlb_counter())
    ut_check("M-FLOW-COUNT", expected=0, actual=env.ledger.count)
    ut_check("M-FLOW-COUNT", expected=1, actual=resp1.payload["s1_pf"])

    # Query 2: accept to 1; hold its R0 response valid.
    env.set_a_ready(0)
    env.set_r0_ready(0)
    issued2 = env.issue_q(0, vpn=0x104, s2xlate=0)
    await env.wait_q_accepted(issued2, timeout_cycles=30)
    ut_check("M-FLOW-COUNT", expected=1, actual=env.read_tlb_counter())
    await _service_first_a_with_zero(env, 0)

    # Query 3 accepted on the same edge query 2's R0 response is consumed.
    env.issue_q(0, vpn=0x108, s2xlate=0)
    env.set_r0_ready(1)
    snap = await env.run_cycles(1)
    ut_check(
        "M-FLOW-COUNT",
        expected=(1, 1, 1),
        actual=(
            env.ledger.q_accepts_this_cycle,
            env.ledger.r_consumes_this_cycle,
            env.read_tlb_counter(),
        ),
    )
    ut_check("M-FLOW-COUNT", expected=1, actual=snap.ch("r0_in")["resp_ready"])
    env.deassert_q(0)
    env.set_a_ready(0)
    env.set_r0_ready(0)

    # Query 3: finish its response and consume it.
    await _service_first_a_with_zero(env, 0)
    env.set_r0_ready(1)
    await env.run_cycles(1)
    ut_check("M-FLOW-COUNT", expected=0, actual=env.read_tlb_counter())

    # Query 4 on channel 1: fault response is still counted as consumed by R1.
    env.set_a_ready(0)
    env.set_r0_ready(0)
    issued4 = env.issue_q(1, vpn=0x200, s2xlate=0)
    await env.wait_q_accepted(issued4, timeout_cycles=30)
    ut_check("M-FLOW-COUNT", expected=1, actual=env.read_tlb_counter())
    r1_resp, _ = await _service_first_a_with_zero(env, 1)
    ut_check("M-FLOW-R1C", expected=1, actual=r1_resp.payload["s1_pf"])
    ut_check("M-FLOW-R1C", expected=0, actual=env.read_tlb_counter())
    ut_check("M-FLOW-R1C", expected=1, actual=len(env.ledger.r1_events))
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-FLOW-COUNT", expected=True, actual=status.finished)


@pytest.mark.scenario("S-FLOW-DSINGLE")
async def test_flow_dsingle_low_half_refill_and_wait_release(uca_l2tlbwrapper_env, ut_check):
    """S-FLOW-DSINGLE: single-beat D uses current data as low half."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)

    # Part 1: legal single-beat leaf PTE in the low half (slot 0).
    issued = env.issue_q(0, vpn=0x100, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    ptes = [
        make_pte(0x3000),
        make_pte(0x4000),
        make_pte(0x5000, r=1, w=1, x=1, u=1, a=1, d=1),
    ]
    processed = 0
    r0_resp = None
    env.set_a_ready(1)
    for _ in range(400):
        snap = await env.run_cycles(1)
        while processed < len(env.a_accepted_events):
            event = env.a_accepted_events[processed]
            processed += 1
            idx = processed - 1
            level = max(2 - idx, 0)
            slot = pte_slot(0x100, level)
            pte = ptes[min(idx, len(ptes) - 1)]
            if idx == 0:
                ut_check(
                    "M-FLOW-DSINGLE",
                    expected=1,
                    actual=env.read_waiting_resp(event["source"]),
                )
            if idx == 1:
                snap_d = await env.send_d(
                    source=event["source"],
                    data=pte << (64 * slot),
                    opcode=1,
                    size=5,
                )
                ut_check(
                    "M-FLOW-DSINGLE",
                    expected="single",
                    actual=env.ledger.d_beats[-1]["kind"],
                )
            else:
                snap_d = await env.send_d(
                    source=event["source"], data=pte << (64 * slot), opcode=0, size=0
                )
            ut_check(
                "M-FLOW-DSINGLE",
                expected=0,
                actual=env.read_waiting_resp(event["source"]),
            )
            ut_check("M-FLOW-DSINGLE", expected=1, actual=env.read_tlb_counter())
            if r0_resp is None and snap_d.ch("r0_out")["resp_valid"]:
                r0_resp = env.response_from_snapshot(snap_d, 0)
        if r0_resp is None and snap.ch("r0_out")["resp_valid"]:
            r0_resp = env.response_from_snapshot(snap, 0)
        if r0_resp is not None:
            break
    assert r0_resp is not None
    ut_check("M-FLOW-DSINGLE", expected=0x5000 >> 3, actual=r0_resp.payload["s1_entry_ppn"])
    ut_check("M-FLOW-DSINGLE", expected=0, actual=r0_resp.payload["s1_entry_level"])
    ut_check("M-FLOW-DSINGLE", expected=0, actual=r0_resp.payload["s1_pf"])
    ut_check(
        "M-FLOW-DSINGLE",
        expected=(1, 1, 1),
        actual=(
            r0_resp.payload["s1_entry_perm_r"],
            r0_resp.payload["s1_entry_perm_w"],
            r0_resp.payload["s1_entry_perm_x"],
        ),
    )
    ut_check("M-FLOW-DSINGLE", expected="single", actual=env.ledger.d_beats[-1]["kind"])
    env.set_r0_ready(1)
    await env.run_cycles(1)
    ut_check("M-FLOW-DSINGLE", expected=0, actual=env.read_tlb_counter())

    # Part 2: after a double-beat loaded a stale high half, a single-beat for a
    # high-half PTE (slot 4) must not reuse the stale high half as new data.
    await env.reset()
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)
    vpn = 0x104
    stale_pte = make_pte(0x6000, r=1, w=1, x=1, u=1, a=1, d=1)
    current_pte = make_pte(0x7000, r=1, w=1, x=1, u=1, a=1, d=1)
    issued = env.issue_q(0, vpn=vpn, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    processed = 0
    r0_resp = None
    env.set_a_ready(1)
    for _ in range(400):
        snap = await env.run_cycles(1)
        while processed < len(env.a_accepted_events):
            event = env.a_accepted_events[processed]
            processed += 1
            idx = processed - 1
            level = max(2 - idx, 0)
            slot = pte_slot(vpn, level)
            if idx == 0:
                # level-2 pointer in low half; stale leaf PTE at slot 4 in high half.
                low_data = make_pte(0x3000) << (64 * slot)
                high_data = stale_pte
                await env.send_d(
                    source=event["source"], data=low_data, opcode=1, size=6
                )
                await env.send_d(
                    source=event["source"], data=high_data, opcode=1, size=6
                )
            elif idx == 1:
                # level-1 pointer via single-beat; does not update refill high half.
                await env.send_d(
                    source=event["source"],
                    data=make_pte(0x4000) << (64 * slot),
                    opcode=0,
                    size=0,
                )
            else:
                # level-0 slot 4 requested with a single-beat return.
                snap_d = await env.send_d(
                    source=event["source"],
                    data=current_pte,
                    opcode=0,
                    size=0,
                )
                if r0_resp is None and snap_d.ch("r0_out")["resp_valid"]:
                    r0_resp = env.response_from_snapshot(snap_d, 0)
        if r0_resp is None and snap.ch("r0_out")["resp_valid"]:
            r0_resp = env.response_from_snapshot(snap, 0)
        if r0_resp is not None:
            break
    assert r0_resp is not None
    stale_ppn = stale_pte >> 10 & ((1 << 44) - 1)
    current_ppn = (current_pte >> 10) & ((1 << 44) - 1)
    payload = r0_resp.payload
    if payload["s1_pf"] == 0:
        ut_check(
            "M-FLOW-DSINGLE",
            expected=("leaf", current_ppn >> 3, 0, 1, 1, 1),
            actual=single_high_half_actual_outcome(payload),
        )
    else:
        ut_check(
            "M-FLOW-DSINGLE",
            expected=("fault",),
            actual=single_high_half_actual_outcome(payload),
        )
    ut_check(
        "M-FLOW-DSINGLE",
        expected=True,
        actual=single_high_half_outcome_ok(payload, current_pte),
    )
    env.set_r0_ready(1)
    await env.run_cycles(1)
    ut_check("M-FLOW-DSINGLE", expected=0, actual=env.read_tlb_counter())
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-FLOW-DSINGLE", expected=True, actual=status.finished)


@pytest.mark.scenario("S-FLOW-DDOUBLE")
async def test_flow_ddouble_concat_gap_and_final_release(uca_l2tlbwrapper_env, ut_check):
    """S-FLOW-DDOUBLE: double-beat assembly, gap, and final-beat release."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)
    vpn = 0x104  # level-0 PTE index 4 -> high half of the second beat
    issued = env.issue_q(0, vpn=vpn, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    ptes = [
        make_pte(0x3000),
        make_pte(0x4000),
        make_pte(0x5000, r=1, w=1, x=1, u=1, a=1, d=1),
    ]
    expected_lines = [
        aligned_line(0x2000, vpn_slice(vpn, 2)),
        aligned_line(0x3000, vpn_slice(vpn, 1)),
        aligned_line(0x4000, vpn_slice(vpn, 0)),
    ]
    processed = 0
    a_events = []
    r0_resp = None
    env.set_a_ready(1)
    for _ in range(500):
        snap = await env.run_cycles(1)
        while processed < len(env.a_accepted_events):
            event = env.a_accepted_events[processed]
            processed += 1
            idx = len(a_events)
            a_events.append(event)
            level = max(2 - idx, 0)
            slot = pte_slot(vpn, level)
            pte = ptes[min(idx, len(ptes) - 1)]
            ut_check("M-FLOW-DDOUBLE", expected=expected_lines[idx], actual=event["address"])
            if slot < 4:
                low_data = pte << (64 * slot)
                high_data = 0x123456789ABCDEF0
            else:
                low_data = 0x0FEDCBA987654321
                high_data = pte << (64 * (slot - 4))
            snap_first = await env.send_d(
                source=event["source"], data=low_data, opcode=1, size=6
            )
            ut_check(
                "M-FLOW-DDOUBLE",
                expected=1,
                actual=env.read_waiting_resp(event["source"]),
            )
            ut_check("M-FLOW-DDOUBLE", expected=1, actual=env.read_tlb_counter())
            await env.run_cycles(1)
            ut_check(
                "M-FLOW-DGAP",
                expected=1,
                actual=env.read_waiting_resp(event["source"]),
            )
            ut_check(
                "M-FLOW-DGAP",
                expected="double_gap",
                actual=env.ledger.d_beats[-1]["kind"],
            )
            ut_check("M-FLOW-DGAP", expected=1, actual=env.read_tlb_counter())
            snap_second = await env.send_d(
                source=event["source"], data=high_data, opcode=1, size=6
            )
            ut_check(
                "M-FLOW-DDOUBLE",
                expected=0,
                actual=env.read_waiting_resp(event["source"]),
            )
            ut_check(
                "M-FLOW-DDOUBLE",
                expected="double_second",
                actual=env.ledger.d_beats[-1]["kind"],
            )
            ut_check(
                "M-FLOW-DDOUBLE",
                expected=(high_data << 256) | low_data,
                actual=env.ledger.d_beats[-1]["refill"],
            )
            ut_check("M-FLOW-DDOUBLE", expected=1, actual=env.read_tlb_counter())
            if r0_resp is None and snap_second.ch("r0_out")["resp_valid"]:
                r0_resp = env.response_from_snapshot(snap_second, 0)
        if r0_resp is None and snap.ch("r0_out")["resp_valid"]:
            r0_resp = env.response_from_snapshot(snap, 0)
        if r0_resp is not None:
            break
    assert r0_resp is not None
    ut_check("M-FLOW-DDOUBLE", expected=0x5000 >> 3, actual=r0_resp.payload["s1_entry_ppn"])
    ut_check("M-FLOW-DDOUBLE", expected=0, actual=r0_resp.payload["s1_entry_level"])
    ut_check("M-FLOW-DDOUBLE", expected=0, actual=r0_resp.payload["s1_pf"])
    ut_check(
        "M-FLOW-DDOUBLE",
        expected=(1, 1, 1),
        actual=(
            r0_resp.payload["s1_entry_perm_r"],
            r0_resp.payload["s1_entry_perm_w"],
            r0_resp.payload["s1_entry_perm_x"],
        ),
    )
    env.set_r0_ready(1)
    await env.run_cycles(1)
    ut_check("M-FLOW-DDOUBLE", expected=0, actual=env.read_tlb_counter())
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-FLOW-DDOUBLE", expected=True, actual=status.finished)


@pytest.mark.scenario("S-FLOW-WAIT")
async def test_flow_wait_bits_set_clear_and_d_not_r_consume(uca_l2tlbwrapper_env, ut_check):
    """S-FLOW-WAIT: wait bit set/clear and D final is not an R consumption."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)

    # Part 1: A handshake sets wait bit; D final clears it; D is not R consumption.
    issued = env.issue_q(0, vpn=0x100, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    ptes = [
        make_pte(0x3000),
        make_pte(0x4000),
        make_pte(0x5000, r=1, w=1, x=1, u=1, a=1, d=1),
    ]
    processed = 0
    r0_resp = None
    env.set_a_ready(1)
    for _ in range(400):
        snap = await env.run_cycles(1)
        while processed < len(env.a_accepted_events):
            event = env.a_accepted_events[processed]
            processed += 1
            idx = processed - 1
            level = max(2 - idx, 0)
            slot = pte_slot(0x100, level)
            pte = ptes[min(idx, len(ptes) - 1)]
            ut_check(
                "M-FLOW-WAITSET",
                expected=1,
                actual=env.read_waiting_resp(event["source"]),
            )
            if idx == 2:
                env.set_a_ready(0)
                env.set_wfi(1)
                for _ in range(2):
                    snap_wfi = await env.run_cycles(1)
                ut_check(
                    "M-FLOW-WAITSET",
                    expected=0,
                    actual=snap_wfi.ch("w_out")["wfiSafe"],
                )
            snap_d = await env.send_d(
                source=event["source"], data=pte << (64 * slot), opcode=0, size=0
            )
            ut_check(
                "M-FLOW-WAITSET",
                expected=0,
                actual=env.read_waiting_resp(event["source"]),
            )
            ut_check("M-FLOW-DNOTR", expected=1, actual=env.read_tlb_counter())
            if idx == 2:
                ut_check(
                    "M-FLOW-DNOTR",
                    expected=0,
                    actual=env.ledger.r_consumes_this_cycle,
                )
                safe_seen = False
                for _ in range(8):
                    snap_safe = await env.run_cycles(1)
                    if snap_safe.ch("w_out")["wfiSafe"]:
                        safe_seen = True
                        break
                ut_check("M-FLOW-WAITSET", expected=True, actual=safe_seen)
                env.set_wfi(0)
                await env.run_cycles(2)
            if r0_resp is None and snap_d.ch("r0_out")["resp_valid"]:
                r0_resp = env.response_from_snapshot(snap_d, 0)
        if r0_resp is None and snap.ch("r0_out")["resp_valid"]:
            r0_resp = env.response_from_snapshot(snap, 0)
        if r0_resp is not None:
            break
    assert r0_resp is not None
    ut_check("M-FLOW-WAITSET", expected=[], actual=env.ledger.violations_of("WFI_SAFE"))
    env.set_r0_ready(1)
    await env.run_cycles(1)
    ut_check("M-FLOW-DNOTR", expected=0, actual=env.read_tlb_counter())


@pytest.mark.scenario("S-FLOW-WAIT")
async def test_flow_wait_same_source_priority_reachability(uca_l2tlbwrapper_env, ut_check):
    """S-FLOW-WAIT: wait bit survives flush, blocks same-source reuse, clears on D final."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)
    issued = env.issue_q(0, vpn=0x100, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    first = await wait_first_a_handshake(env)
    env.set_a_ready(0)
    source = first["source"]
    ut_check("M-FLOW-WAITPRI", expected=1, actual=env.read_waiting_resp(source))
    await pulse_flush(env, "satp_changed")
    await env.run_cycles(2)
    ut_check("M-FLOW-WAITPRI", expected=1, actual=env.read_waiting_resp(source))
    ut_check("M-FLOW-WAITPRI", expected=0, actual=env.read_tlb_counter())
    issued2 = env.issue_q(0, vpn=0x200, s2xlate=0)
    await env.wait_q_accepted(issued2, timeout_cycles=30)
    blocked_accepts = len(env.a_accepted_events)
    for _ in range(5):
        snap_blocked = await env.run_cycles(1)
        assert snap_blocked.ch("a_out")["valid"] == 0
    ut_check(
        "M-FLOW-WAITPRI",
        expected=blocked_accepts,
        actual=len(env.a_accepted_events),
    )
    await env.send_d(source=source, data=0, opcode=0, size=0)
    ut_check("M-FLOW-WAITPRI", expected=0, actual=env.read_waiting_resp(source))
    snap_a = await wait_a_valid(env)
    ut_check("M-FLOW-WAITPRI", expected=source, actual=snap_a.ch("a_out")["source"])
    env.set_a_ready(1)
    await wait_first_a_handshake(env)
    env.set_a_ready(0)
    await env.send_d(source=source, data=0, opcode=0, size=0)
    env.set_r0_ready(1)
    await env.run_cycles(2)
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-FLOW-WAITPRI", expected=True, actual=status.finished)


@pytest.mark.scenario("S-LIMIT-PERMIT")
async def test_limit_permit_single_accept_and_idle_no_accept(uca_l2tlbwrapper_env, ut_check):
    """S-LIMIT-PERMIT: single permitted accept and idle non-accounting."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_a_ready(0)
    snap = None
    for _ in range(20):
        snap = await env.run_cycles(1)
        if snap.ch("q0_out")["ready"]:
            break
    ut_check("M-LIMIT-PERMIT", expected=1, actual=snap.ch("q0_out")["ready"])
    ut_check("M-LIMIT-PERMIT", expected=0, actual=env.ledger.accepted_q)
    ut_check("M-LIMIT-PERMIT", expected=0, actual=env.read_tlb_counter())

    issued = env.issue_q(0, vpn=0x100, s2xlate=0)
    accepted = None
    for _ in range(30):
        snap = await env.run_cycles(1)
        if snap.ch("q0_in")["valid"] and snap.ch("q0_out")["ready"]:
            accepted = snap
            break
    assert accepted is not None
    ut_check("M-LIMIT-PERMIT", expected=1, actual=accepted.ch("q0_in")["valid"])
    ut_check("M-LIMIT-PERMIT", expected=1, actual=accepted.ch("q0_out")["ready"])
    ut_check("M-LIMIT-PERMIT", expected=1, actual=env.ledger.accepted_q)
    ut_check("M-LIMIT-PERMIT", expected=1, actual=env.read_tlb_counter())
    env.deassert_q(0)
    before = env.ledger.accepted_q
    await env.run_cycles(5)
    ut_check("M-LIMIT-PERMIT", expected=before, actual=env.ledger.accepted_q)
    await pulse_flush(env, "satp_changed")
    await env.run_cycles(2)
    ut_check("M-LIMIT-PERMIT", expected=0, actual=env.read_tlb_counter())


@pytest.mark.scenario("S-LIMIT-DUAL")
async def test_limit_dual_valid_only_channel_zero_accepted(uca_l2tlbwrapper_env, ut_check):
    """S-LIMIT-DUAL: simultaneous Q0/Q1 valid accepts only channel 0."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_a_ready(0)
    snap = None
    for _ in range(20):
        snap = await env.run_cycles(1)
        if snap.ch("q0_out")["ready"]:
            break
    assert snap.ch("q0_out")["ready"] == 1
    env.issue_q(0, vpn=0x101, s2xlate=0)
    issued1 = env.issue_q(1, vpn=0x202, s2xlate=0)
    snap_dual = await env.run_cycles(1)
    ut_check("M-LIMIT-DUAL", expected=1, actual=snap_dual.ch("q0_out")["ready"])
    ut_check("M-LIMIT-DUAL", expected=0, actual=snap_dual.ch("q1_out")["ready"])
    ut_check(
        "M-LIMIT-DUAL",
        expected=(1, 0),
        actual=(
            int(snap_dual.ch("q0_in")["valid"] and snap_dual.ch("q0_out")["ready"]),
            int(snap_dual.ch("q1_in")["valid"] and snap_dual.ch("q1_out")["ready"]),
        ),
    )
    ut_check("M-LIMIT-DUAL", expected=1, actual=env.ledger.q_accepts_this_cycle)
    ut_check("M-LIMIT-DUAL", expected=0, actual=env.ledger.q_accepted[-1]["channel"])
    ut_check("M-LIMIT-DUAL", expected=1, actual=env.read_tlb_counter())
    env.deassert_q(0)
    accepted1 = await env.wait_q_accepted(issued1, timeout_cycles=10)
    ut_check("M-LIMIT-DUAL", expected=1, actual=accepted1.channel)
    ut_check("M-LIMIT-DUAL", expected=2, actual=env.ledger.accepted_q)
    ut_check("M-LIMIT-DUAL", expected=2, actual=env.read_tlb_counter())
    await pulse_flush(env, "satp_changed")
    await env.run_cycles(2)
    ut_check("M-LIMIT-DUAL", expected=0, actual=env.read_tlb_counter())


@pytest.mark.scenario("S-LIMIT-FULL")
async def test_limit_full_count_40_blocks_without_borrowing_consume(uca_l2tlbwrapper_env, ut_check):
    """S-LIMIT-FULL: old count 40 blocks Q without borrowing same-cycle R consume."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_a_ready(0)
    env.set_r0_ready(0)

    # Accept 39 queries, then service one A to obtain a pending R0 response.
    for i in range(39):
        issued = env.issue_q(0, vpn=0x100 + i * 0x1000, s2xlate=0)
        await env.wait_q_accepted(issued, timeout_cycles=30)
        env.deassert_q(0)
    ut_check("M-LIMIT-FULL", expected=39, actual=env.read_tlb_counter())
    _, snap_r0 = await _service_first_a_with_zero(env, 0)
    ut_check("M-LIMIT-FULL", expected=39, actual=env.read_tlb_counter())
    assert snap_r0.ch("r0_out")["resp_valid"]

    # Accept the 40th query to reach old count 40.
    issued40 = env.issue_q(0, vpn=0x100 + 39 * 0x1000, s2xlate=0)
    await env.wait_q_accepted(issued40, timeout_cycles=30)
    env.deassert_q(0)
    ut_check("M-LIMIT-FULL", expected=40, actual=env.read_tlb_counter())

    # At old count 40: present a valid Q and consume one R on the same edge.
    env.issue_q(0, vpn=0x100 + 40 * 0x1000, s2xlate=0)
    env.set_r0_ready(1)
    snap = await env.run_cycles(1)
    ut_check(
        "M-LIMIT-FULL",
        expected=(40, 0, 0, 1),
        actual=(
            env.ledger.count_pre,
            snap.ch("q0_out")["ready"],
            snap.ch("q1_out")["ready"],
            int(snap.ch("r0_out")["resp_valid"] and snap.ch("r0_in")["resp_ready"]),
        ),
    )
    ut_check("M-LIMIT-FULL", expected=0, actual=env.ledger.q_accepts_this_cycle)
    ut_check("M-LIMIT-FULL", expected=39, actual=env.read_tlb_counter())

    # The held request is accepted once count is 39 and common permission holds.
    env.set_r0_ready(0)
    reopened = False
    for _ in range(20):
        snap_next = await env.run_cycles(1)
        if snap_next.ch("q0_out")["ready"]:
            reopened = True
            break
    ut_check("M-LIMIT-FULL", expected=True, actual=reopened)
    ut_check("M-LIMIT-FULL", expected=1, actual=env.ledger.q_accepts_this_cycle)
    ut_check("M-LIMIT-FULL", expected=40, actual=env.read_tlb_counter())
    env.deassert_q(0)
    await pulse_flush(env, "satp_changed")
    await env.run_cycles(2)
    ut_check("M-LIMIT-FULL", expected=0, actual=env.read_tlb_counter())


@pytest.mark.scenario("S-SAFE-CONCUR")
async def test_safe_concur_flush_and_delayed_sleep_both_block_a(uca_l2tlbwrapper_env, ut_check):
    """S-SAFE-CONCUR: flush and delayed sleep both block A with independent semantics."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)
    issued = env.issue_q(0, vpn=0x100, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    snap_valid = await wait_a_valid(env)
    ut_check("M-SAFE-CONCUR", expected=1, actual=snap_valid.ch("a_out")["valid"])
    ut_check("M-SAFE-CONCUR", expected=1, actual=env.read_tlb_counter())

    # Sleep alone blocks A but does not clear the translation account.
    env.set_wfi(1)
    await env.run_cycles(1)
    snap_sleep = await env.run_cycles(1)
    ut_check("M-SAFE-CONCUR", expected=0, actual=snap_sleep.ch("a_out")["valid"])
    ut_check("M-SAFE-CONCUR", expected=1, actual=env.read_tlb_counter())

    # Concurrent flush and held sleep both block A; flush clears accounting.
    await pulse_flush(env, "satp_changed")
    snap_concur = None
    for _ in range(2):
        snap_concur = await env.run_cycles(1)
    ut_check("M-SAFE-CONCUR", expected=0, actual=snap_concur.ch("a_out")["valid"])
    ut_check("M-SAFE-CONCUR", expected=1, actual=snap_concur.ch("w_in")["wfiReq"])
    ut_check("M-SAFE-CONCUR", expected=0, actual=env.read_tlb_counter())
    env.set_wfi(0)
    await env.run_cycles(2)
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-SAFE-CONCUR", expected=True, actual=status.finished)


@pytest.mark.scenario("S-SAFE-FLUSH")
async def test_safe_flush_clears_translation_and_preserves_wait_drain(uca_l2tlbwrapper_env, ut_check):
    """S-SAFE-FLUSH: flush suppresses A and clears accounting while preserving waits."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)

    # Part 1: every legal flush source clears accounting and suppresses A valid.
    for i, source in enumerate(
        ("f_valid", "satp_changed", "vsatp_changed", "hgatp_changed", "virt_changed")
    ):
        issued = env.issue_q(0, vpn=0x100 + i * 0x1000, s2xlate=0)
        await env.wait_q_accepted(issued, timeout_cycles=30)
        snap_pending = await wait_a_valid(env)
        ut_check(
            "M-SAFE-FLUSH-CLEAR",
            expected=1,
            actual=snap_pending.ch("a_out")["valid"],
        )
        ut_check("M-SAFE-FLUSH-CLEAR", expected=1, actual=env.read_tlb_counter())
        await pulse_flush(env, source)
        snap_flush = None
        for _ in range(2):
            snap_flush = await env.run_cycles(1)
        ut_check(
            "M-SAFE-FLUSH-CLEAR",
            expected=0,
            actual=snap_flush.ch("a_out")["valid"],
        )
        ut_check("M-SAFE-FLUSH-CLEAR", expected=0, actual=env.read_tlb_counter())

    # Part 2: flush preserves wait bits and an issued A can still drain on D final.
    await env.reset()
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)
    issued = env.issue_q(0, vpn=0x100, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    first = await wait_first_a_handshake(env)
    env.set_a_ready(0)
    ut_check(
        "M-SAFE-FLUSH-WAIT", expected=1, actual=env.read_waiting_resp(first["source"])
    )
    await pulse_flush(env, "f_valid")
    for _ in range(2):
        snap_flush = await env.run_cycles(1)
    ut_check("M-SAFE-FLUSH-WAIT", expected=0, actual=snap_flush.ch("a_out")["valid"])
    ut_check("M-SAFE-FLUSH-WAIT", expected=0, actual=env.read_tlb_counter())
    ut_check(
        "M-SAFE-FLUSH-WAIT", expected=1, actual=env.read_waiting_resp(first["source"])
    )
    ut_check(
        "M-SAFE-FLUSH-WAIT",
        expected=1,
        actual=int(env.ledger.wait_preserved_this_cycle),
    )

    env.set_wfi(1)
    for _ in range(2):
        snap_wait = await env.run_cycles(1)
        ut_check(
            "M-SAFE-FLUSH-WAIT", expected=0, actual=snap_wait.ch("w_out")["wfiSafe"]
        )
    await env.send_d(source=first["source"], data=0, opcode=0, size=0)
    ut_check(
        "M-SAFE-FLUSH-WAIT", expected=0, actual=env.read_waiting_resp(first["source"])
    )
    safe_seen = False
    for _ in range(10):
        snap_safe = await env.run_cycles(1)
        if snap_safe.ch("w_out")["wfiSafe"]:
            safe_seen = True
            break
    ut_check("M-SAFE-FLUSH-WAIT", expected=True, actual=safe_seen)
    ut_check("M-SAFE-FLUSH-WAIT", expected=[], actual=env.ledger.violations_of("WFI_SAFE"))
    ut_check("M-SAFE-FLUSH-WAIT", expected=0, actual=env.ledger.wait_bits)
    env.set_wfi(0)
    await env.run_cycles(2)
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-SAFE-FLUSH-WAIT", expected=True, actual=status.finished)


@pytest.mark.scenario("S-ENV-DSRC")
async def test_env_dsrc_source_ledger_and_single_double_consistency(uca_l2tlbwrapper_env, ut_check):
    """S-ENV-DSRC: D beats follow accepted A sources without interleaving."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_a_ready(0)
    env.set_r0_ready(0)
    vpn = 0x100
    issued = env.issue_q(0, vpn=vpn, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    ptes = [
        make_pte(0x3000),
        make_pte(0x4000),
        make_pte(0x5000, r=1, w=1, x=1, u=1, a=1, d=1),
    ]
    processed = 0
    a_events = []
    r0_resp = None
    env.set_a_ready(1)
    for _ in range(400):
        snap = await env.run_cycles(1)
        while processed < len(env.a_accepted_events):
            event = env.a_accepted_events[processed]
            processed += 1
            idx = len(a_events)
            a_events.append(event)
            level = max(2 - idx, 0)
            slot = pte_slot(vpn, level)
            pte = ptes[min(idx, len(ptes) - 1)]
            if idx == 0:
                low_data = pte << (64 * slot)
                await env.send_d(
                    source=event["source"], data=low_data, opcode=1, size=6
                )
                await env.run_cycles(1)
                snap_d = await env.send_d(
                    source=event["source"], data=0, opcode=1, size=6
                )
            else:
                snap_d = await env.send_d(
                    source=event["source"],
                    data=pte << (64 * slot),
                    opcode=0,
                    size=0,
                )
            if r0_resp is None and snap_d.ch("r0_out")["resp_valid"]:
                r0_resp = env.response_from_snapshot(snap_d, 0)
        if r0_resp is None and snap.ch("r0_out")["resp_valid"]:
            r0_resp = env.response_from_snapshot(snap, 0)
        if r0_resp is not None:
            break
    assert r0_resp is not None
    ut_check("M-ENV-DSRC", expected=[], actual=env.ledger.violations_of("D_INTERLEAVE"))
    assert a_events
    a_sources = [event["source"] for event in a_events]
    ut_check(
        "M-ENV-DSRC",
        expected=True,
        actual=all(0 <= source <= 7 for source in a_sources),
    )
    expected_d_sources = [a_sources[0]] * 3 + a_sources[1:]
    ut_check(
        "M-ENV-DSRC",
        expected=expected_d_sources,
        actual=[beat["source"] for beat in env.ledger.d_beats],
    )
    ut_check(
        "M-ENV-DSRC",
        expected=["double_first", "double_gap", "double_second"]
        + ["single"] * (len(a_sources) - 1),
        actual=[beat["kind"] for beat in env.ledger.d_beats],
    )
    ut_check("M-ENV-DSRC", expected=0x5000 >> 3, actual=r0_resp.payload["s1_entry_ppn"])
    env.set_r0_ready(1)
    await env.run_cycles(1)
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-ENV-DSRC", expected=True, actual=status.finished)


@pytest.mark.scenario("S-ENV-QHOLD")
async def test_env_qhold_holds_valid_and_payload_while_blocked(uca_l2tlbwrapper_env, ut_check):
    """S-ENV-QHOLD: blocked Q valid and payload stay stable until handshake."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_a_ready(0)
    env.set_r0_ready(0)
    for i in range(40):
        issued = env.issue_q(0, vpn=0x100 + i * 0x1000, s2xlate=0)
        await env.wait_q_accepted(issued, timeout_cycles=30)
        env.deassert_q(0)
    ut_check("M-ENV-QHOLD", expected=40, actual=env.read_tlb_counter())
    held_vpn = 0xABC
    env.issue_q(0, vpn=held_vpn, s2xlate=0)
    before = env.ledger.accepted_q
    for _ in range(6):
        snap = await env.run_cycles(1)
        ut_check(
            "M-ENV-QHOLD",
            expected=(1, held_vpn, 0, 0),
            actual=(
                snap.ch("q0_in")["valid"],
                snap.ch("q0_in")["vpn"],
                snap.ch("q0_in")["s2xlate"],
                snap.ch("q0_out")["ready"],
            ),
        )
    ut_check("M-ENV-QHOLD", expected=before, actual=env.ledger.accepted_q)
    ut_check("M-ENV-QHOLD", expected=[], actual=env.ledger.violations_of("Q_HOLD"))
    env.deassert_q(0)
    await pulse_flush(env, "satp_changed")
    await env.run_cycles(2)
    ut_check("M-ENV-QHOLD", expected=0, actual=env.read_tlb_counter())
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-ENV-QHOLD", expected=True, actual=status.finished)


@pytest.mark.scenario("S-SRC-BASE")
async def test_src_base_sources_zero_to_seven_and_wait_indexing(uca_l2tlbwrapper_env, ut_check):
    """S-SRC-BASE: A/D sources 0..7 and per-source wait-bit indexing."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_a_ready(0)
    env.set_r0_ready(0)
    vpns = [0x100 + i * 0x200000 for i in range(8)]
    for vpn in vpns:
        issued = env.issue_q(0, vpn=vpn, s2xlate=0)
        await env.wait_q_accepted(issued, timeout_cycles=30)
        env.deassert_q(0)
    env.set_a_ready(1)
    processed = 0
    a_events = []
    level0_events = []
    for _ in range(400):
        snap = await env.run_cycles(1)
        while processed < len(env.a_accepted_events):
            event = env.a_accepted_events[processed]
            processed += 1
            a_events.append(event)
            ut_check("M-SRC-BASE", expected=0, actual=event["address"] & 0x3F)
            ut_check(
                "M-SRC-BASE",
                expected=1,
                actual=env.read_waiting_resp(event["source"]),
            )
            if event["address"] < 0x3000000:
                await env.send_d(
                    source=event["source"], data=make_pte(0x3000), opcode=0, size=0
                )
                ut_check(
                    "M-SRC-BASE",
                    expected=0,
                    actual=env.read_waiting_resp(event["source"]),
                )
            elif event["address"] < 0x4000000:
                await env.send_d(
                    source=event["source"], data=make_pte(0x4000), opcode=0, size=0
                )
                ut_check(
                    "M-SRC-BASE",
                    expected=0,
                    actual=env.read_waiting_resp(event["source"]),
                )
            else:
                level0_events.append(event)
        if len({event["source"] for event in level0_events}) >= 6:
            break
    env.set_a_ready(0)
    while processed < len(env.a_accepted_events):
        event = env.a_accepted_events[processed]
        processed += 1
        a_events.append(event)
        if event["address"] < 0x3000000:
            await env.send_d(
                source=event["source"], data=make_pte(0x3000), opcode=0, size=0
            )
        elif event["address"] < 0x4000000:
            await env.send_d(
                source=event["source"], data=make_pte(0x4000), opcode=0, size=0
            )
        else:
            level0_events.append(event)
    for event in level0_events:
        await env.send_d(
            source=event["source"],
            data=make_pte(0x5000, r=1, w=1, x=1, u=1, a=1, d=1),
            opcode=0,
            size=0,
        )
        ut_check(
            "M-SRC-BASE", expected=0, actual=env.read_waiting_resp(event["source"])
        )
    sources = {event["source"] for event in a_events}
    ut_check(
        "M-SRC-BASE",
        expected=[0, 1, 2, 3, 4, 5, 6],
        actual=sorted(sources),
    )
    ut_check(
        "M-SRC-BASE",
        expected=sorted(sources),
        actual=sorted({beat["source"] for beat in env.ledger.d_beats}),
    )
    ut_check("M-SRC-BASE", expected=[], actual=env.ledger.violations_of("D_INTERLEAVE"))
    await pulse_flush(env, "satp_changed")
    await env.run_cycles(2)
    ut_check("M-SRC-BASE", expected=0, actual=env.read_tlb_counter())

    # Phase 2: source 7 (guest physical address walk).
    await env.reset()
    await configure_sv39(env)
    env.set_csr(
        satp_mode=8,
        satp_ppn=0x2000,
        satp_asid=0,
        vsatp_mode=8,
        vsatp_ppn=0x7000,
        vsatp_asid=0,
        hgatp_mode=8,
        hgatp_ppn=0x6000,
        hgatp_vmid=0,
    )
    env.set_csr(vsatp_changed=1, hgatp_changed=1)
    await env.run_cycles(1)
    env.set_csr(vsatp_changed=0, hgatp_changed=0)
    await env.run_cycles(3)
    env.set_a_ready(0)
    env.set_r0_ready(0)
    issued = env.issue_q(0, vpn=0x100, s2xlate=2)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    env.set_a_ready(1)
    processed = len(env.a_accepted_events)
    saw7 = False
    for _ in range(120):
        snap = await env.run_cycles(1)
        while processed < len(env.a_accepted_events):
            event = env.a_accepted_events[processed]
            processed += 1
            ut_check("M-SRC-BASE", expected=0, actual=event["address"] & 0x3F)
            ut_check(
                "M-SRC-BASE",
                expected=1,
                actual=env.read_waiting_resp(event["source"]),
            )
            if event["source"] == 7:
                saw7 = True
            await env.send_d(
                source=event["source"],
                data=make_pte(0x100000, r=1, w=1, x=1, u=1, a=1, d=1),
                opcode=0,
                size=0,
            )
            ut_check(
                "M-SRC-BASE",
                expected=0,
                actual=env.read_waiting_resp(event["source"]),
            )
        if snap.ch("r0_out")["resp_valid"]:
            break
    ut_check("M-SRC-BASE", expected=True, actual=saw7)
    await pulse_flush(env, "satp_changed")
    await env.run_cycles(2)


@pytest.mark.scenario("S-SAFE-WFI-IDLE")
async def test_safe_wfi_idle_two_cycle_delay_and_no_clear(uca_l2tlbwrapper_env, ut_check):
    """S-SAFE-WFI-IDLE: idle wfi blocks A at n+1, safe at n+2, no account clear."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)
    issued = env.issue_q(0, vpn=0x100, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    snap_valid = await wait_a_valid(env)
    ut_check("M-SAFE-WFI-IDLE", expected=1, actual=snap_valid.ch("a_out")["valid"])
    ut_check("M-SAFE-WFI-IDLE", expected=1, actual=env.read_tlb_counter())
    ut_check("M-SAFE-WFI-IDLE", expected=0, actual=env.ledger.wait_bits)
    env.set_wfi(1)
    snap_n = await env.run_cycles(1)
    ut_check(
        "M-SAFE-WFI-IDLE",
        expected=(1, 1),
        actual=(snap_n.ch("w_in")["wfiReq"], snap_n.ch("a_out")["valid"]),
    )
    snap_n1 = await env.run_cycles(1)
    ut_check("M-SAFE-WFI-IDLE", expected=0, actual=snap_n1.ch("a_out")["valid"])
    ut_check("M-SAFE-WFI-IDLE", expected=0, actual=snap_n1.ch("w_out")["wfiSafe"])
    ut_check("M-SAFE-WFI-IDLE", expected=1, actual=env.read_tlb_counter())
    snap_n2 = await env.run_cycles(1)
    ut_check("M-SAFE-WFI-IDLE", expected=1, actual=snap_n2.ch("w_out")["wfiSafe"])
    ut_check("M-SAFE-WFI-IDLE", expected=1, actual=env.read_tlb_counter())
    ut_check("M-SAFE-WFI-NOCLEAR", expected=1, actual=env.read_tlb_counter())
    ut_check("M-SAFE-WFI-NOCLEAR", expected=0, actual=env.ledger.wait_bits)
    ut_check(
        "M-SAFE-WFI-NOCLEAR", expected=[], actual=env.ledger.violations_of("WFI_SAFE")
    )
    env.set_wfi(0)
    await env.run_cycles(3)
    await pulse_flush(env, "satp_changed")
    await env.run_cycles(2)
    ut_check("M-SAFE-WFI-NOCLEAR", expected=0, actual=env.read_tlb_counter())


@pytest.mark.scenario("S-SAFE-WFI-WAIT")
async def test_safe_wfi_wait_blocks_until_drain_then_two_cycle_safe(uca_l2tlbwrapper_env, ut_check):
    """S-SAFE-WFI-WAIT: safe stays low until the last wait clears, then at m+2."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)
    issued = env.issue_q(0, vpn=0x100, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    first = await wait_first_a_handshake(env)
    env.set_a_ready(0)
    source = first["source"]
    ut_check("M-SAFE-WFI-WAIT", expected=1, actual=env.read_waiting_resp(source))
    env.set_wfi(1)
    for _ in range(4):
        snap_wait = await env.run_cycles(1)
        ut_check("M-SAFE-WFI-WAIT", expected=0, actual=snap_wait.ch("w_out")["wfiSafe"])
    ut_check("M-SAFE-WFI-WAIT", expected=1, actual=env.read_waiting_resp(source))
    await env.send_d(source=source, data=0, opcode=0, size=0)
    ut_check("M-SAFE-WFI-WAIT", expected=0, actual=env.read_waiting_resp(source))
    snap_m1 = await env.run_cycles(1)
    ut_check("M-SAFE-WFI-WAIT", expected=0, actual=snap_m1.ch("w_out")["wfiSafe"])
    snap_m2 = await env.run_cycles(1)
    ut_check("M-SAFE-WFI-WAIT", expected=1, actual=snap_m2.ch("w_out")["wfiSafe"])
    ut_check("M-SAFE-WFI-WAIT", expected=[], actual=env.ledger.violations_of("WFI_SAFE"))
    ut_check("M-SAFE-WFI-WAIT", expected=0, actual=env.ledger.wait_bits)
    env.set_r0_ready(1)
    for _ in range(20):
        await env.run_cycles(1)
        if env.read_tlb_counter() == 0:
            break
    ut_check("M-SAFE-WFI-WAIT", expected=0, actual=env.read_tlb_counter())
    env.set_wfi(0)
    await env.run_cycles(2)
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-SAFE-WFI-WAIT", expected=True, actual=status.finished)


@pytest.mark.scenario("S-SAFE-WFI-WITHDRAW")
async def test_safe_wfi_withdraw_propagates_after_two_cycles(uca_l2tlbwrapper_env, ut_check):
    """S-SAFE-WFI-WITHDRAW: withdrawal lowers safe after two samples and reopens A."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)
    issued = env.issue_q(0, vpn=0x100, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    await wait_a_valid(env)
    env.set_wfi(1)
    for _ in range(3):
        snap = await env.run_cycles(1)
    ut_check("M-SAFE-WFI-WITHDRAW", expected=1, actual=snap.ch("w_out")["wfiSafe"])
    ut_check("M-SAFE-WFI-WITHDRAW", expected=0, actual=snap.ch("a_out")["valid"])
    env.set_wfi(0)
    snap_k = await env.run_cycles(1)
    ut_check("M-SAFE-WFI-WITHDRAW", expected=1, actual=snap_k.ch("w_out")["wfiSafe"])
    ut_check("M-SAFE-WFI-WITHDRAW", expected=0, actual=snap_k.ch("a_out")["valid"])
    snap_k1 = await env.run_cycles(1)
    ut_check("M-SAFE-WFI-WITHDRAW", expected=1, actual=snap_k1.ch("w_out")["wfiSafe"])
    ut_check("M-SAFE-WFI-WITHDRAW", expected=1, actual=snap_k1.ch("a_out")["valid"])
    snap_k2 = await env.run_cycles(1)
    ut_check("M-SAFE-WFI-WITHDRAW", expected=0, actual=snap_k2.ch("w_out")["wfiSafe"])
    ut_check("M-SAFE-WFI-WITHDRAW", expected=1, actual=snap_k2.ch("a_out")["valid"])
    ut_check(
        "M-SAFE-WFI-WITHDRAW",
        expected=[],
        actual=env.ledger.violations_of("WFI_SAFE"),
    )
    await pulse_flush(env, "satp_changed")
    await env.run_cycles(2)
    ut_check("M-SAFE-WFI-WITHDRAW", expected=0, actual=env.read_tlb_counter())


@pytest.mark.scenario("S-TAP-PERF")
async def test_tap_perf_19_lanes_two_cycle_delay_no_misalignment(uca_l2tlbwrapper_env, ut_check):
    """S-TAP-PERF: top perf equals two-cycle-old sub-instance perf per lane."""
    env = uca_l2tlbwrapper_env
    await configure_sv39(env)
    sub_hist = []
    prev_sub = None
    prev_top = None
    changed_top = set()
    changed_sub = set()
    lane10_sub_values = set()
    mismatch = [0] * 19

    async def cycle():
        nonlocal prev_sub, prev_top
        sub = env.read_child_perf()
        lane10_sub_values.add(sub[10])
        snap = await env.run_cycles(1)
        top = [snap.ch("p_out")[f"perf_{i}"] for i in range(19)]
        sub_hist.append(sub)
        if prev_sub is not None:
            for i in range(19):
                if sub[i] != prev_sub[i]:
                    changed_sub.add(i)
                if top[i] != prev_top[i]:
                    changed_top.add(i)
        prev_sub = list(sub)
        prev_top = list(top)
        if len(sub_hist) >= 3:
            expected = sub_hist[-3]
            for i in range(19):
                if top[i] != expected[i]:
                    mismatch[i] += 1
        return snap

    async def accept_q(vpn, *, s2xlate=0):
        env.issue_q(0, vpn=vpn, s2xlate=s2xlate)
        for _ in range(30):
            snap = await cycle()
            if snap.ch("q0_in")["valid"] and snap.ch("q0_out")["ready"]:
                env.deassert_q(0)
                return
        raise TimeoutError("Q not accepted")

    async def step(n):
        snap = None
        for _ in range(n):
            snap = await cycle()
        return snap

    async def send_d_cycle(source, data, opcode=0, size=0):
        env.drive_d(source=source, data=data, opcode=opcode, size=size)
        try:
            return await cycle()
        finally:
            env.clear_d()

    async def service_walk(leaf_ppn=0x5000, *, stop_on_r0=True, defer_level0=False):
        processed = len(env.a_accepted_events)
        deferred = []
        for _ in range(300):
            snap = await cycle()
            while processed < len(env.a_accepted_events):
                event = env.a_accepted_events[processed]
                processed += 1
                if event["address"] < 0x3000000:
                    pte = make_pte(0x3000)
                elif event["address"] < 0x4000000:
                    pte = make_pte(0x4000)
                else:
                    if defer_level0:
                        deferred.append(event)
                        continue
                    pte = make_pte(leaf_ppn, r=1, w=1, x=1, u=1, a=1, d=1)
                await send_d_cycle(event["source"], pte)
            if stop_on_r0 and snap.ch("r0_out")["resp_valid"]:
                break
        return deferred

    # Phase 1: cold 3-level walk with A stall and R0 backpressure.
    env.set_a_ready(0)
    env.set_r0_ready(0)
    await accept_q(0x100)
    await step(5)
    env.set_a_ready(1)
    await service_walk(0x5000)
    await step(5)
    env.set_r0_ready(1)
    await step(5)
    env.set_r0_ready(0)

    # Phase 2: repeat hit with backpressure then accepted response.
    await accept_q(0x100)
    await step(10)
    env.set_r0_ready(1)
    await step(10)
    env.set_r0_ready(0)

    # Phase 3: same VPN[2], different VPN[1] -> L2 partial hit.
    env.set_a_ready(0)
    env.set_r0_ready(1)
    await accept_q(0x200)
    env.set_a_ready(1)
    await service_walk(0x5000)
    await step(10)

    # Phase 4: superpage miss + hit.
    env.set_a_ready(0)
    env.set_r0_ready(0)
    vpn_super = 0x40000
    await accept_q(vpn_super)
    env.set_a_ready(1)
    processed = len(env.a_accepted_events)
    for _ in range(80):
        snap = await cycle()
        while processed < len(env.a_accepted_events):
            event = env.a_accepted_events[processed]
            processed += 1
            slot = pte_slot(vpn_super, 2)
            pte = make_pte(0x100000, r=1, w=1, x=1, u=1, a=1, d=1) << (64 * slot)
            await send_d_cycle(event["source"], pte)
        if snap.ch("r0_out")["resp_valid"]:
            break
    await step(5)
    env.set_r0_ready(1)
    await step(10)
    env.set_a_ready(0)
    await accept_q(0x40001)
    await step(20)
    env.set_r0_ready(0)

    # Phase 5: many concurrent queries with deferred level-0 returns to fill LLPTW.
    env.set_a_ready(0)
    env.set_r0_ready(0)
    for i in range(1, 13):
        await accept_q(0x100 + i * 0x200000)
    await step(5)
    env.set_a_ready(1)
    processed = len(env.a_accepted_events)
    deferred = []
    for _ in range(150):
        snap = await cycle()
        while processed < len(env.a_accepted_events):
            event = env.a_accepted_events[processed]
            processed += 1
            if event["address"] < 0x3000000:
                pte = make_pte(0x3000)
            elif event["address"] < 0x4000000:
                pte = make_pte(0x4000)
            else:
                deferred.append(event)
                continue
            await send_d_cycle(event["source"], pte)
    env.set_a_ready(0)
    while processed < len(env.a_accepted_events):
        event = env.a_accepted_events[processed]
        processed += 1
        if event["address"] < 0x3000000:
            await send_d_cycle(event["source"], make_pte(0x3000))
        elif event["address"] < 0x4000000:
            await send_d_cycle(event["source"], make_pte(0x4000))
        else:
            deferred.append(event)
    for event in deferred:
        await send_d_cycle(
            event["source"],
            make_pte(0x5000, r=1, w=1, x=1, u=1, a=1, d=1),
        )
    env.set_r0_ready(1)
    await step(20)
    env.set_r0_ready(0)

    ut_check(
        "M-TAP-PERF",
        expected=[0] * 19,
        actual=mismatch,
    )
    ut_check("M-TAP-SRC", expected=True, actual=all(value == 0 for value in mismatch))
    # Lane 10 source event is structurally tied low in this integration:
    # L2TLB.sv:12446 gates PtwCache.io_req_valid with io_req_ready, while
    # PtwCache.sv:35737 measures io_req_valid & ~stageReq_ready and
    # PtwCache.sv:44231 assigns io_req_ready = stageReq_ready. The two-cycle
    # delay relation is still compared for lane 10 (above); the remaining 18
    # lanes must change so the delay alignment is exercised with non-constant data.
    expected_changed = [lane for lane in range(19) if lane != 10]
    ut_check("M-TAP-PERF", expected=expected_changed, actual=sorted(changed_top))
    ut_check("M-TAP-PERF", expected=expected_changed, actual=sorted(changed_sub))
    ut_check("M-TAP-PERF", expected={0}, actual=lane10_sub_values)
    await pulse_flush(env, "satp_changed")
    await env.run_cycles(2)
