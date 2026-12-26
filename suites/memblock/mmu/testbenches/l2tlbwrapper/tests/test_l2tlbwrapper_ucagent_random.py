"""Replayable constrained-random scenario tests for L2TLBWrapper.

Each node draws legal input/history combinations from the task seed, drives the
real DUT through the transaction environment, and compares observed outputs
with the same independent ledger and specification-derived expectations used by
the directed scenario tests.
"""

from random import Random

import pytest

from suites.memblock.mmu.testbenches.l2tlbwrapper.tests.dut_helpers import (
    aligned_line,
    configure_sv39,
    make_pte,
    pte_slot,
    pulse_flush,
    vpn_slice,
    wait_a_valid,
    wait_first_a_handshake,
)


def _seed_and_rng(request):
    seed = request.config.getoption("toffee_ut_seed")
    print(f"seed={seed}")
    return seed, Random(seed)


async def _service_first_a_with_zero(env, channel, *, timeout_cycles=200):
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


@pytest.mark.random
@pytest.mark.scenario("S-FLOW-COUNT")
async def test_random_flow_count_accept_consume_backpressure(uca_l2tlbwrapper_env, ut_check, request):
    env = uca_l2tlbwrapper_env
    _, rng = _seed_and_rng(request)
    await configure_sv39(env)
    env.set_a_ready(0)
    env.set_r0_ready(0)

    used_vpns = set()

    def fresh_vpn():
        while True:
            vpn = rng.randrange(0, 1 << 27)
            if vpn in used_vpns:
                continue
            if (vpn & 7) >= 4 or ((vpn >> 9) & 7) >= 4 or ((vpn >> 18) & 7) >= 4:
                continue
            used_vpns.add(vpn)
            return vpn

    async def service_query(channel, vpn):
        leaf_pte = make_pte(
            rng.randrange(0x10000, 0x100000),
            r=1,
            w=rng.randrange(2),
            x=rng.randrange(2),
            u=rng.randrange(2),
            a=1,
            d=1,
        )
        processed = len(env.a_accepted_events)
        response_seen = False
        a_index = 0
        env.set_a_ready(1)
        for _ in range(300):
            snap = await env.run_cycles(1)
            while processed < len(env.a_accepted_events):
                event = env.a_accepted_events[processed]
                processed += 1
                level = max(2 - a_index, 0)
                a_index += 1
                slot = pte_slot(vpn, level)
                if level == 2:
                    pte = make_pte(0x3000)
                elif level == 1:
                    pte = make_pte(0x4000)
                else:
                    pte = leaf_pte
                opcode = rng.choice([0, 2, 4, 6, 1, 3])
                size = rng.choice([0, 2, 5])
                snap_d = await env.send_d(
                    source=event["source"],
                    data=pte << (64 * slot),
                    opcode=opcode,
                    size=size,
                )
                ut_check(
                    "M-FLOW-COUNT",
                    expected=True,
                    actual=env.ledger.d_beats[-1]["kind"] == "single",
                )
                ut_check(
                    "M-FLOW-COUNT",
                    expected=env.ledger.count,
                    actual=env.read_tlb_counter(),
                )
                if channel == 0 and snap_d.ch("r0_out")["resp_valid"]:
                    response_seen = True
                if channel == 1 and snap_d.ch("r1_out")["resp_valid"]:
                    response_seen = True
            if channel == 0 and snap.ch("r0_out")["resp_valid"]:
                response_seen = True
            if channel == 1 and snap.ch("r1_out")["resp_valid"]:
                response_seen = True
            if response_seen:
                break
        ut_check("M-FLOW-COUNT", expected=True, actual=response_seen)
        env.set_a_ready(0)
        if channel == 1:
            ut_check("M-FLOW-COUNT", expected=0, actual=env.read_tlb_counter())
            return False
        return True

    pending_r0 = False
    for _ in range(3):
        channel = rng.randrange(2)
        vpn = fresh_vpn()
        if pending_r0 and rng.randrange(2) == 0:
            pre_count = env.ledger.count
            issued = env.issue_q(channel, vpn=vpn, s2xlate=0)
            env.set_r0_ready(1)
            await env.wait_q_accepted(issued, timeout_cycles=30)
            env.set_r0_ready(0)
            ut_check(
                "M-FLOW-COUNT",
                expected=(1, 1),
                actual=(
                    env.ledger.q_accepts_this_cycle,
                    env.ledger.r_consumes_this_cycle,
                ),
            )
            ut_check("M-FLOW-COUNT", expected=pre_count, actual=env.ledger.count)
            ut_check(
                "M-FLOW-COUNT",
                expected=env.ledger.count,
                actual=env.read_tlb_counter(),
            )
            pending_r0 = False
        else:
            if pending_r0:
                for _ in range(rng.randrange(3)):
                    await env.run_cycles(1)
                    ut_check(
                        "M-FLOW-COUNT",
                        expected=1,
                        actual=env.read_tlb_counter(),
                    )
                env.set_r0_ready(1)
                await env.run_cycles(1)
                env.set_r0_ready(0)
                ut_check(
                    "M-FLOW-COUNT",
                    expected=1,
                    actual=env.ledger.r_consumes_this_cycle,
                )
                ut_check("M-FLOW-COUNT", expected=0, actual=env.read_tlb_counter())
                pending_r0 = False
            issued = env.issue_q(channel, vpn=vpn, s2xlate=0)
            await env.wait_q_accepted(issued, timeout_cycles=30)
            ut_check("M-FLOW-COUNT", expected=1, actual=env.read_tlb_counter())
        pending_r0 = await service_query(channel, vpn)
    if pending_r0:
        env.set_r0_ready(1)
        await env.run_cycles(1)
        env.set_r0_ready(0)
    ut_check("M-FLOW-COUNT", expected=0, actual=env.read_tlb_counter())
    ut_check("M-FLOW-COUNT", expected=0, actual=env.ledger.count)
    ut_check("M-FLOW-COUNT", expected=[], actual=env.ledger.violations)
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-FLOW-COUNT", expected=True, actual=status.finished)
    ut_check("M-FLOW-COUNT", expected=0, actual=status.wait_bits)


@pytest.mark.random
@pytest.mark.scenario("S-FLOW-DDOUBLE")
async def test_random_flow_ddouble_slots_gaps_and_refill(uca_l2tlbwrapper_env, ut_check, request):
    env = uca_l2tlbwrapper_env
    _, rng = _seed_and_rng(request)
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)
    vpn = rng.randrange(0, 1 << 27)
    gap_cycles = rng.randrange(1, 4)
    opcode = rng.choice([1, 3, 5, 7, 9, 11, 13, 15])
    size = rng.choice([6, 7])
    ptr1_ppn = rng.randrange(0x3000, 0x10000)
    ptr2_ppn = rng.randrange(0x3000, 0x10000)
    leaf_ppn = rng.randrange(0x10000, 0x100000)
    perm_w = rng.randrange(2)
    perm_x = rng.randrange(2)
    perm_u = rng.randrange(2)
    ptes = [
        make_pte(ptr1_ppn),
        make_pte(ptr2_ppn),
        make_pte(leaf_ppn, r=1, w=perm_w, x=perm_x, u=perm_u, a=1, d=1),
    ]
    expected_lines = [
        aligned_line(0x2000, vpn_slice(vpn, 2)),
        aligned_line(ptr1_ppn, vpn_slice(vpn, 1)),
        aligned_line(ptr2_ppn, vpn_slice(vpn, 0)),
    ]
    issued = env.issue_q(0, vpn=vpn, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    processed = 0
    a_events = []
    r0_resp = None
    env.set_a_ready(1)
    for _ in range(600):
        snap = await env.run_cycles(1)
        while processed < len(env.a_accepted_events):
            event = env.a_accepted_events[processed]
            processed += 1
            idx = len(a_events)
            a_events.append(event)
            ut_check("M-FLOW-DDOUBLE", expected=expected_lines[idx], actual=event["address"])
            slot = pte_slot(vpn, max(2 - idx, 0))
            pte = ptes[idx]
            junk_low = rng.getrandbits(256)
            junk_high = rng.getrandbits(256)
            if slot < 4:
                low_data = (junk_low & ~(((1 << 64) - 1) << (64 * slot))) | (
                    pte << (64 * slot)
                )
                high_data = junk_high
            else:
                low_data = junk_low
                high_data = (junk_high & ~(((1 << 64) - 1) << (64 * (slot - 4)))) | (
                    pte << (64 * (slot - 4))
                )
            snap_first = await env.send_d(
                source=event["source"], data=low_data, opcode=opcode, size=size
            )
            ut_check(
                "M-FLOW-DDOUBLE",
                expected=1,
                actual=env.read_waiting_resp(event["source"]),
            )
            ut_check("M-FLOW-DDOUBLE", expected=1, actual=env.read_tlb_counter())
            ut_check(
                "M-FLOW-DDOUBLE",
                expected="double_first",
                actual=env.ledger.d_beats[-1]["kind"],
            )
            for _ in range(gap_cycles):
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
                source=event["source"], data=high_data, opcode=opcode, size=size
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
            if r0_resp is None and snap_first.ch("r0_out")["resp_valid"]:
                r0_resp = env.response_from_snapshot(snap_first, 0)
            if r0_resp is None and snap_second.ch("r0_out")["resp_valid"]:
                r0_resp = env.response_from_snapshot(snap_second, 0)
        if r0_resp is None and snap.ch("r0_out")["resp_valid"]:
            r0_resp = env.response_from_snapshot(snap, 0)
        if r0_resp is not None:
            break
    assert len(a_events) == 3
    assert r0_resp is not None
    ut_check(
        "M-FLOW-DDOUBLE", expected=leaf_ppn >> 3, actual=r0_resp.payload["s1_entry_ppn"]
    )
    ut_check("M-FLOW-DDOUBLE", expected=0, actual=r0_resp.payload["s1_entry_level"])
    ut_check("M-FLOW-DDOUBLE", expected=0, actual=r0_resp.payload["s1_pf"])
    ut_check(
        "M-FLOW-DDOUBLE",
        expected=(1, perm_w, perm_x),
        actual=(
            r0_resp.payload["s1_entry_perm_r"],
            r0_resp.payload["s1_entry_perm_w"],
            r0_resp.payload["s1_entry_perm_x"],
        ),
    )
    env.set_r0_ready(1)
    await env.run_cycles(1)
    ut_check("M-FLOW-DDOUBLE", expected=0, actual=env.read_tlb_counter())
    ut_check("M-FLOW-DDOUBLE", expected=[], actual=env.ledger.violations)
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-FLOW-DDOUBLE", expected=True, actual=status.finished)


@pytest.mark.random
@pytest.mark.scenario("S-FLOW-DSINGLE")
async def test_random_flow_dsingle_low_half_boundaries(uca_l2tlbwrapper_env, ut_check, request):
    env = uca_l2tlbwrapper_env
    _, rng = _seed_and_rng(request)
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)

    def low_slot_slice():
        return (rng.randrange(0, 1 << 6) << 3) | rng.randrange(4)

    l2 = low_slot_slice()
    l1 = low_slot_slice()
    l0 = low_slot_slice()
    vpn = (l2 << 18) | (l1 << 9) | l0
    ptr1_ppn = rng.randrange(0x3000, 0x10000)
    ptr2_ppn = rng.randrange(0x3000, 0x10000)
    leaf_ppn = rng.randrange(0x10000, 0x100000)
    perm_w = rng.randrange(2)
    perm_x = rng.randrange(2)
    perm_u = rng.randrange(2)
    ptes = [
        make_pte(ptr1_ppn),
        make_pte(ptr2_ppn),
        make_pte(leaf_ppn, r=1, w=perm_w, x=perm_x, u=perm_u, a=1, d=1),
    ]
    expected_lines = [
        aligned_line(0x2000, vpn_slice(vpn, 2)),
        aligned_line(ptr1_ppn, vpn_slice(vpn, 1)),
        aligned_line(ptr2_ppn, vpn_slice(vpn, 0)),
    ]
    issued = env.issue_q(0, vpn=vpn, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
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
            ut_check("M-FLOW-DSINGLE", expected=expected_lines[idx], actual=event["address"])
            slot = pte_slot(vpn, max(2 - idx, 0))
            mode = rng.randrange(4)
            if mode == 0:
                opcode, size = rng.randrange(1, 16, 2), 5
            elif mode == 1:
                opcode, size = rng.randrange(0, 16, 2), rng.randrange(6, 8)
            elif mode == 2:
                opcode, size = rng.randrange(0, 16, 2), rng.randrange(0, 6)
            else:
                opcode, size = rng.randrange(1, 16, 2), rng.randrange(0, 6)
            snap_d = await env.send_d(
                source=event["source"],
                data=ptes[idx] << (64 * slot),
                opcode=opcode,
                size=size,
            )
            ut_check(
                "M-FLOW-DSINGLE",
                expected="single",
                actual=env.ledger.d_beats[-1]["kind"],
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
    assert len(a_events) == 3
    assert r0_resp is not None
    ut_check(
        "M-FLOW-DSINGLE", expected=leaf_ppn >> 3, actual=r0_resp.payload["s1_entry_ppn"]
    )
    ut_check("M-FLOW-DSINGLE", expected=0, actual=r0_resp.payload["s1_entry_level"])
    ut_check("M-FLOW-DSINGLE", expected=0, actual=r0_resp.payload["s1_pf"])
    ut_check(
        "M-FLOW-DSINGLE",
        expected=(1, perm_w, perm_x),
        actual=(
            r0_resp.payload["s1_entry_perm_r"],
            r0_resp.payload["s1_entry_perm_w"],
            r0_resp.payload["s1_entry_perm_x"],
        ),
    )
    env.set_r0_ready(1)
    await env.run_cycles(1)
    ut_check("M-FLOW-DSINGLE", expected=0, actual=env.read_tlb_counter())
    ut_check("M-FLOW-DSINGLE", expected=[], actual=env.ledger.violations)
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-FLOW-DSINGLE", expected=True, actual=status.finished)


@pytest.mark.random
@pytest.mark.scenario("S-ENV-DSRC")
async def test_random_env_dsrc_mixed_single_double_gaps(uca_l2tlbwrapper_env, ut_check, request):
    env = uca_l2tlbwrapper_env
    _, rng = _seed_and_rng(request)
    await configure_sv39(env)
    env.set_a_ready(0)
    env.set_r0_ready(0)
    vpns = []
    while len(vpns) < 2:
        vpn = rng.randrange(0, 1 << 27)
        if vpn in vpns:
            continue
        if (vpn & 7) >= 4 or ((vpn >> 9) & 7) >= 4 or ((vpn >> 18) & 7) >= 4:
            continue
        vpns.append(vpn)
    for vpn in vpns:
        issued = env.issue_q(0, vpn=vpn, s2xlate=0)
        await env.wait_q_accepted(issued, timeout_cycles=30)
        env.deassert_q(0)
    env.set_a_ready(1)
    processed = len(env.a_accepted_events)
    expected_beats = []
    a_sources = []
    target_events = rng.randrange(4, 8)
    handled = 0
    for _ in range(400):
        await env.run_cycles(1)
        while processed < len(env.a_accepted_events):
            event = env.a_accepted_events[processed]
            processed += 1
            source = event["source"]
            a_sources.append(source)
            handled += 1
            if rng.randrange(2) == 0:
                opcode = rng.randrange(0, 16)
                size = rng.randrange(0, 8)
                if (opcode & 1) and size >= 6:
                    size = 5
                await env.send_d(
                    source=source,
                    data=rng.getrandbits(256),
                    opcode=opcode,
                    size=size,
                )
                expected_beats.append({"kind": "single", "source": source})
                ut_check(
                    "M-ENV-DSRC", expected=0, actual=env.read_waiting_resp(source)
                )
            else:
                opcode = rng.randrange(1, 16, 2)
                size = rng.choice([6, 7])
                gap = rng.randrange(0, 3)
                low_data = rng.getrandbits(256)
                high_data = rng.getrandbits(256)
                await env.send_d(
                    source=source, data=low_data, opcode=opcode, size=size
                )
                expected_beats.append({"kind": "double_first", "source": source})
                ut_check(
                    "M-ENV-DSRC", expected=1, actual=env.read_waiting_resp(source)
                )
                for _ in range(gap):
                    await env.run_cycles(1)
                    expected_beats.append({"kind": "double_gap", "source": source})
                    ut_check(
                        "M-ENV-DSRC", expected=1, actual=env.read_waiting_resp(source)
                    )
                await env.send_d(
                    source=source, data=high_data, opcode=opcode, size=size
                )
                expected_beats.append({"kind": "double_second", "source": source})
                ut_check(
                    "M-ENV-DSRC", expected=0, actual=env.read_waiting_resp(source)
                )
            if handled >= target_events:
                env.set_a_ready(0)
        if handled >= target_events and processed >= len(env.a_accepted_events):
            break
    env.set_a_ready(0)
    ut_check("M-ENV-DSRC", expected=[], actual=env.ledger.violations_of("D_INTERLEAVE"))
    ut_check(
        "M-ENV-DSRC",
        expected=[beat["kind"] for beat in expected_beats],
        actual=[beat["kind"] for beat in env.ledger.d_beats],
    )
    ut_check(
        "M-ENV-DSRC",
        expected=[beat["source"] for beat in expected_beats],
        actual=[beat["source"] for beat in env.ledger.d_beats],
    )
    ut_check("M-ENV-DSRC", expected=True, actual=all(0 <= s <= 7 for s in a_sources))
    ut_check(
        "M-ENV-DSRC",
        expected=True,
        actual=all(((env.ledger.wait_bits >> s) & 1) == 0 for s in a_sources),
    )
    await pulse_flush(env, "satp_changed")
    await env.run_cycles(2)
    ut_check("M-ENV-DSRC", expected=0, actual=env.read_tlb_counter())
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-ENV-DSRC", expected=True, actual=status.finished)
    ut_check("M-ENV-DSRC", expected=0, actual=status.wait_bits)


@pytest.mark.random
@pytest.mark.scenario("S-ENV-QHOLD")
async def test_random_env_qhold_blocked_payload_and_channel(uca_l2tlbwrapper_env, ut_check, request):
    env = uca_l2tlbwrapper_env
    _, rng = _seed_and_rng(request)
    await configure_sv39(env)
    env.set_a_ready(0)
    env.set_r0_ready(0)
    used_vpns = set()

    def fresh_vpn():
        while True:
            vpn = rng.randrange(0, 1 << 27)
            if vpn not in used_vpns:
                used_vpns.add(vpn)
                return vpn

    for _ in range(39):
        vpn = fresh_vpn()
        issued = env.issue_q(0, vpn=vpn, s2xlate=0)
        await env.wait_q_accepted(issued, timeout_cycles=30)
        env.deassert_q(0)
    ut_check("M-ENV-QHOLD", expected=39, actual=env.read_tlb_counter())
    _, snap_r0 = await _service_first_a_with_zero(env, 0)
    ut_check("M-ENV-QHOLD", expected=True, actual=bool(snap_r0.ch("r0_out")["resp_valid"]))
    issued40 = env.issue_q(0, vpn=fresh_vpn(), s2xlate=0)
    await env.wait_q_accepted(issued40, timeout_cycles=30)
    env.deassert_q(0)
    ut_check("M-ENV-QHOLD", expected=40, actual=env.read_tlb_counter())
    held_channel = rng.randrange(2)
    held_vpn = fresh_vpn()
    held_s2xlate = 0
    hold_cycles = rng.randrange(3, 9)
    held_issued = env.issue_q(held_channel, vpn=held_vpn, s2xlate=held_s2xlate)
    for _ in range(hold_cycles):
        snap = await env.run_cycles(1)
        ut_check(
            "M-ENV-QHOLD",
            expected=(1, held_vpn, held_s2xlate, 0),
            actual=(
                snap.ch(f"q{held_channel}_in")["valid"],
                snap.ch(f"q{held_channel}_in")["vpn"],
                snap.ch(f"q{held_channel}_in")["s2xlate"],
                snap.ch(f"q{held_channel}_out")["ready"],
            ),
        )
    ut_check("M-ENV-QHOLD", expected=[], actual=env.ledger.violations_of("Q_HOLD"))
    env.set_r0_ready(1)
    await env.run_cycles(1)
    env.set_r0_ready(0)
    ut_check("M-ENV-QHOLD", expected=39, actual=env.read_tlb_counter())
    await env.wait_q_accepted(held_issued, timeout_cycles=30)
    ut_check("M-ENV-QHOLD", expected=40, actual=env.read_tlb_counter())
    await pulse_flush(env, "satp_changed")
    await env.run_cycles(2)
    ut_check("M-ENV-QHOLD", expected=0, actual=env.read_tlb_counter())
    ut_check("M-ENV-QHOLD", expected=[], actual=env.ledger.violations_of("Q_HOLD"))
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-ENV-QHOLD", expected=True, actual=status.finished)
    ut_check("M-ENV-QHOLD", expected=0, actual=status.wait_bits)


@pytest.mark.random
@pytest.mark.scenario("S-FLOW-QACC", "S-ENV-QHOLD")
async def test_random_flow_qacc_accept_and_a_alignment(uca_l2tlbwrapper_env, ut_check, request):
    env = uca_l2tlbwrapper_env
    _, rng = _seed_and_rng(request)
    await configure_sv39(env)
    env.set_a_ready(0)
    env.set_r0_ready(0)
    channel = rng.randrange(2)
    vpn = rng.randrange(0, 1 << 27)
    issued = env.issue_q(channel, vpn=vpn, s2xlate=0)
    ut_check("M-FLOW-QACC", expected="issued", actual=issued.state)
    ut_check("M-ENV-QHOLD", expected=0, actual=env.ledger.accepted_q)
    accepted = await env.wait_q_accepted(issued, timeout_cycles=30)
    ut_check("M-FLOW-QACC", expected="accepted", actual=accepted.state)
    ut_check("M-FLOW-QACC", expected=1, actual=env.ledger.accepted_q)
    ut_check("M-FLOW-QACC", expected=1, actual=env.read_tlb_counter())
    snap_a = await wait_a_valid(env)
    ut_check(
        "M-FLOW-AALIGN", expected=0, actual=snap_a.ch("a_out")["address"] & 0x3F
    )
    ut_check(
        "M-FLOW-AALIGN", expected=True, actual=0 <= snap_a.ch("a_out")["source"] <= 7
    )
    await pulse_flush(env, "satp_changed")
    snap_flush = None
    for _ in range(2):
        snap_flush = await env.run_cycles(1)
    ut_check("M-FLOW-QACC", expected=0, actual=snap_flush.ch("a_out")["valid"])
    ut_check("M-FLOW-QACC", expected=0, actual=env.read_tlb_counter())
    ut_check("M-ENV-QHOLD", expected=[], actual=env.ledger.violations_of("Q_HOLD"))
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-FLOW-QACC", expected=True, actual=status.finished)


@pytest.mark.random
@pytest.mark.scenario("S-FLOW-WAIT")
async def test_random_flow_wait_flush_preserve_and_same_source_block(
    uca_l2tlbwrapper_env, ut_check, request
):
    env = uca_l2tlbwrapper_env
    _, rng = _seed_and_rng(request)
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)
    vpn = rng.randrange(0, 1 << 27)
    issued = env.issue_q(0, vpn=vpn, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    first = await wait_first_a_handshake(env)
    env.set_a_ready(0)
    source = first["source"]
    ut_check("M-FLOW-WAITSET", expected=1, actual=env.read_waiting_resp(source))
    flush_source = rng.choice(
        ("f_valid", "satp_changed", "vsatp_changed", "hgatp_changed", "virt_changed")
    )
    await pulse_flush(env, flush_source)
    await env.run_cycles(2)
    ut_check("M-FLOW-WAITPRI", expected=1, actual=env.read_waiting_resp(source))
    ut_check("M-FLOW-WAITPRI", expected=0, actual=env.read_tlb_counter())
    vpn2 = rng.randrange(0, 1 << 27)
    issued2 = env.issue_q(0, vpn=vpn2, s2xlate=0)
    await env.wait_q_accepted(issued2, timeout_cycles=30)
    blocked_accepts = len(env.a_accepted_events)
    for _ in range(5):
        snap_blocked = await env.run_cycles(1)
        ut_check(
            "M-FLOW-WAITPRI", expected=0, actual=snap_blocked.ch("a_out")["valid"]
        )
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
    ut_check("M-FLOW-WAITPRI", expected=0, actual=status.wait_bits)


@pytest.mark.random
@pytest.mark.scenario("S-FLOW-DRAIN", "S-FLOW-COUNT")
async def test_random_flow_drain_batch_single_double_backpressure(
    uca_l2tlbwrapper_env, ut_check, request
):
    env = uca_l2tlbwrapper_env
    _, rng = _seed_and_rng(request)
    await configure_sv39(env)
    env.set_a_ready(0)
    env.set_r0_ready(0)
    k = rng.randrange(2, 5)
    vpns = []
    used_l2 = set()
    used_l1 = set()
    used_l0 = set()
    while len(vpns) < k:
        l2 = rng.randrange(0, 1 << 9)
        l1 = rng.randrange(0, 1 << 9)
        l0 = rng.randrange(0, 1 << 9)
        if l2 in used_l2 or l1 in used_l1 or l0 in used_l0:
            continue
        used_l2.add(l2)
        used_l1.add(l1)
        used_l0.add(l0)
        vpns.append((l2 << 18) | (l1 << 9) | l0)
    for vpn in vpns:
        issued = env.issue_q(0, vpn=vpn, s2xlate=0)
        await env.wait_q_accepted(issued, timeout_cycles=30)
    ut_check("M-FLOW-DRAIN", expected=k, actual=env.read_tlb_counter())
    processed = len(env.a_accepted_events)
    leaf_ppn = rng.randrange(0x10000, 0x100000)
    leaf_pte = make_pte(leaf_ppn, r=1, w=1, x=1, u=1, a=1, d=1)
    line_map = {}
    for vpn in vpns:
        for level, table_ppn in ((2, 0x2000), (1, 0x3000), (0, 0x4000)):
            line = aligned_line(table_ppn, vpn_slice(vpn, level))
            line_map[line] = (vpn, level)
    settled_cycle = None
    env.set_a_ready(1)
    for cycle in range(600):
        env.set_r0_ready(rng.randrange(2))
        await env.run_cycles(1)
        while processed < len(env.a_accepted_events):
            event = env.a_accepted_events[processed]
            processed += 1
            if event["address"] not in line_map:
                await env.send_d(
                    source=event["source"], data=0, opcode=0, size=0
                )
                continue
            vpn, level = line_map[event["address"]]
            slot = pte_slot(vpn, level)
            if level == 2:
                pte = make_pte(0x3000)
            elif level == 1:
                pte = make_pte(0x4000)
            else:
                pte = leaf_pte
            use_double = slot >= 4 or rng.randrange(2) == 0
            if use_double:
                opcode = rng.randrange(1, 16, 2)
                size = rng.choice([6, 7])
                gap = rng.randrange(0, 3)
                low_data = rng.getrandbits(256)
                high_data = rng.getrandbits(256)
                if slot < 4:
                    low_data = (
                        low_data & ~(((1 << 64) - 1) << (64 * slot))
                    ) | (pte << (64 * slot))
                else:
                    high_data = (
                        high_data & ~(((1 << 64) - 1) << (64 * (slot - 4)))
                    ) | (pte << (64 * (slot - 4)))
                await env.send_d(
                    source=event["source"], data=low_data, opcode=opcode, size=size
                )
                for _ in range(gap):
                    await env.run_cycles(1)
                await env.send_d(
                    source=event["source"], data=high_data, opcode=opcode, size=size
                )
            else:
                opcode = rng.randrange(0, 16, 2)
                size = rng.choice([0, 5, 7])
                await env.send_d(
                    source=event["source"],
                    data=pte << (64 * slot),
                    opcode=opcode,
                    size=size,
                )
        ut_check(
            "M-FLOW-COUNT",
            expected=env.ledger.count,
            actual=env.read_tlb_counter(),
        )
        if env.ledger.settled():
            settled_cycle = cycle
            break
    env.set_a_ready(0)
    env.set_r0_ready(0)
    ut_check("M-FLOW-DRAIN", expected=True, actual=settled_cycle is not None)
    ut_check("M-FLOW-DRAIN", expected=0, actual=env.ledger.count)
    ut_check("M-FLOW-DRAIN", expected=0, actual=env.ledger.wait_bits)
    ut_check("M-FLOW-DRAIN", expected=0, actual=env.read_tlb_counter())
    ut_check("M-FLOW-DRAIN", expected=[], actual=env.ledger.violations)
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-FLOW-DRAIN", expected=True, actual=status.finished)
    ut_check("M-FLOW-DRAIN", expected=0, actual=status.wait_bits)


@pytest.mark.random
@pytest.mark.scenario("S-SAFE-WFI-WAIT")
async def test_random_safe_wfi_wait_multi_source_drain(uca_l2tlbwrapper_env, ut_check, request):
    env = uca_l2tlbwrapper_env
    _, rng = _seed_and_rng(request)
    await configure_sv39(env)
    env.set_a_ready(0)
    env.set_r0_ready(0)
    k = rng.randrange(2, 4)
    vpns = []
    used_l2 = set()
    used_l1 = set()
    used_l0 = set()

    def low_slot_slice():
        return (rng.randrange(0, 1 << 6) << 3) | rng.randrange(4)

    while len(vpns) < k:
        l2 = low_slot_slice()
        l1 = low_slot_slice()
        l0 = low_slot_slice()
        if l2 in used_l2 or l1 in used_l1 or l0 in used_l0:
            continue
        used_l2.add(l2)
        used_l1.add(l1)
        used_l0.add(l0)
        vpns.append((l2 << 18) | (l1 << 9) | l0)
    for vpn in vpns:
        issued = env.issue_q(0, vpn=vpn, s2xlate=0)
        await env.wait_q_accepted(issued, timeout_cycles=30)
        env.deassert_q(0)
    ut_check("M-SAFE-WFI-WAIT", expected=k, actual=env.read_tlb_counter())
    line_map = {}
    for vpn in vpns:
        for level, table_ppn in ((2, 0x2000), (1, 0x3000), (0, 0x4000)):
            line = aligned_line(table_ppn, vpn_slice(vpn, level))
            line_map[line] = (vpn, level)
    env.set_a_ready(1)
    processed = len(env.a_accepted_events)
    pending_sources = []
    for _ in range(400):
        await env.run_cycles(1)
        while processed < len(env.a_accepted_events):
            event = env.a_accepted_events[processed]
            processed += 1
            if event["address"] not in line_map:
                await env.send_d(
                    source=event["source"], data=0, opcode=0, size=0
                )
                continue
            vpn, level = line_map[event["address"]]
            slot = pte_slot(vpn, level)
            if level == 2:
                pte = make_pte(0x3000)
            elif level == 1:
                pte = make_pte(0x4000)
            else:
                if event["source"] not in pending_sources:
                    pending_sources.append(event["source"])
                if len(pending_sources) >= 2:
                    env.set_a_ready(0)
                continue
            await env.send_d(
                source=event["source"],
                data=pte << (64 * slot),
                opcode=0,
                size=0,
            )
        if len(pending_sources) >= 2 and processed >= len(env.a_accepted_events):
            break
    env.set_a_ready(0)
    ut_check("M-SAFE-WFI-WAIT", expected=True, actual=len(pending_sources) >= 2)
    for source in pending_sources:
        ut_check(
            "M-SAFE-WFI-WAIT", expected=1, actual=env.read_waiting_resp(source)
        )
    env.set_wfi(1)
    for _ in range(4):
        snap_wait = await env.run_cycles(1)
        ut_check(
            "M-SAFE-WFI-WAIT", expected=0, actual=snap_wait.ch("w_out")["wfiSafe"]
        )
    order = list(pending_sources)
    rng.shuffle(order)
    last = order[-1]
    for source in order[:-1]:
        await env.send_d(source=source, data=0, opcode=0, size=0)
        ut_check(
            "M-SAFE-WFI-WAIT", expected=0, actual=env.read_waiting_resp(source)
        )
        snap_still = await env.run_cycles(1)
        ut_check(
            "M-SAFE-WFI-WAIT", expected=0, actual=snap_still.ch("w_out")["wfiSafe"]
        )
    snap_m = await env.send_d(source=last, data=0, opcode=0, size=0)
    ut_check("M-SAFE-WFI-WAIT", expected=0, actual=env.read_waiting_resp(last))
    ut_check("M-SAFE-WFI-WAIT", expected=0, actual=snap_m.ch("w_out")["wfiSafe"])
    snap_m1 = await env.run_cycles(1)
    ut_check("M-SAFE-WFI-WAIT", expected=0, actual=snap_m1.ch("w_out")["wfiSafe"])
    snap_m2 = await env.run_cycles(1)
    ut_check("M-SAFE-WFI-WAIT", expected=1, actual=snap_m2.ch("w_out")["wfiSafe"])
    ut_check(
        "M-SAFE-WFI-WAIT", expected=[], actual=env.ledger.violations_of("WFI_SAFE")
    )
    env.set_wfi(0)
    await env.run_cycles(2)
    await pulse_flush(env, "satp_changed")
    await env.run_cycles(2)
    ut_check("M-SAFE-WFI-WAIT", expected=0, actual=env.read_tlb_counter())
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-SAFE-WFI-WAIT", expected=True, actual=status.finished)
    ut_check("M-SAFE-WFI-WAIT", expected=0, actual=status.wait_bits)


@pytest.mark.random
@pytest.mark.scenario("S-SAFE-FLUSH")
async def test_random_safe_flush_source_and_wait_drain(uca_l2tlbwrapper_env, ut_check, request):
    env = uca_l2tlbwrapper_env
    _, rng = _seed_and_rng(request)
    await configure_sv39(env)
    env.set_a_ready(0)
    env.set_r0_ready(0)
    vpn = rng.randrange(0, 1 << 27)
    issued = env.issue_q(0, vpn=vpn, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    first = await wait_first_a_handshake(env)
    env.set_a_ready(0)
    source = first["source"]
    ut_check("M-SAFE-FLUSH-WAIT", expected=1, actual=env.read_waiting_resp(source))
    ut_check("M-SAFE-FLUSH-CLEAR", expected=1, actual=env.read_tlb_counter())
    flush_source = rng.choice(
        ("f_valid", "satp_changed", "vsatp_changed", "hgatp_changed", "virt_changed")
    )
    await pulse_flush(env, flush_source)
    snap_flush = None
    for _ in range(2):
        snap_flush = await env.run_cycles(1)
    ut_check(
        "M-SAFE-FLUSH-CLEAR", expected=0, actual=snap_flush.ch("a_out")["valid"]
    )
    ut_check("M-SAFE-FLUSH-CLEAR", expected=0, actual=env.read_tlb_counter())
    ut_check("M-SAFE-FLUSH-WAIT", expected=1, actual=env.read_waiting_resp(source))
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
    await env.send_d(source=source, data=0, opcode=0, size=0)
    ut_check("M-SAFE-FLUSH-WAIT", expected=0, actual=env.read_waiting_resp(source))
    safe_seen = False
    for _ in range(10):
        snap_safe = await env.run_cycles(1)
        if snap_safe.ch("w_out")["wfiSafe"]:
            safe_seen = True
            break
    ut_check("M-SAFE-FLUSH-WAIT", expected=True, actual=safe_seen)
    ut_check(
        "M-SAFE-FLUSH-WAIT", expected=[], actual=env.ledger.violations_of("WFI_SAFE")
    )
    ut_check("M-SAFE-FLUSH-WAIT", expected=0, actual=env.ledger.wait_bits)
    env.set_wfi(0)
    await env.run_cycles(2)
    status = await env.finish(timeout_cycles=50, observe_cycles=1)
    ut_check("M-SAFE-FLUSH-WAIT", expected=True, actual=status.finished)


@pytest.mark.random
@pytest.mark.scenario("S-SAFE-CONCUR")
async def test_random_safe_concur_flush_and_sleep_order(uca_l2tlbwrapper_env, ut_check, request):
    env = uca_l2tlbwrapper_env
    _, rng = _seed_and_rng(request)
    await configure_sv39(env)
    env.set_r0_ready(0)
    env.set_a_ready(0)
    vpn = rng.randrange(0, 1 << 27)
    issued = env.issue_q(0, vpn=vpn, s2xlate=0)
    await env.wait_q_accepted(issued, timeout_cycles=30)
    snap_valid = await wait_a_valid(env)
    ut_check("M-SAFE-CONCUR", expected=1, actual=snap_valid.ch("a_out")["valid"])
    ut_check("M-SAFE-CONCUR", expected=1, actual=env.read_tlb_counter())
    env.set_wfi(1)
    await env.run_cycles(rng.randrange(1, 3))
    snap_sleep = await env.run_cycles(1)
    ut_check("M-SAFE-CONCUR", expected=0, actual=snap_sleep.ch("a_out")["valid"])
    ut_check("M-SAFE-CONCUR", expected=1, actual=env.read_tlb_counter())
    flush_source = rng.choice(
        ("f_valid", "satp_changed", "vsatp_changed", "hgatp_changed", "virt_changed")
    )
    await pulse_flush(env, flush_source)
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
    ut_check("M-SAFE-CONCUR", expected=0, actual=status.wait_bits)
