"""Real-DUT scenario implementations for IssueQueueAluCsrFenceLinkBrhNjmp."""

import pytest

from suites.backend.int_region.testbenches.iq_alu_csr_fence_link_brh_njmp.model import (
    FU_ALU,
    FU_BRH,
    FU_CSR,
    FU_FENCE,
    FU_JMP,
    FU_LINK,
    expected_deq_port,
    expected_port1_payload,
    expected_wakeup,
)
from suites.backend.int_region.testbenches.iq_alu_csr_fence_link_brh_njmp.transactions import EnqTransaction


async def _wait_for_ports(env, ports, timeout_cycles=30):
    wanted = set(ports)
    seen = {}
    for event in env.deq_events:
        if event.port in wanted and event.port not in seen:
            seen[event.port] = event
    if wanted <= set(seen):
        return seen
    for _ in range(timeout_cycles):
        await env.step({})
        for event in env.deq_events:
            if event.port in wanted and event.port not in seen:
                seen[event.port] = event
        if wanted <= set(seen):
            return seen
    return seen


async def _wait_for_port_event(env, port, *, after_cycle=-1, timeout_cycles=30):
    for event in env.deq_events:
        if event.port == port and event.cycle > after_cycle:
            return event
    for _ in range(timeout_cycles):
        await env.step({})
        for event in env.deq_events:
            if event.port == port and event.cycle > after_cycle:
                return event
    return None


async def _wait_for_wakeup(env, *, after_cycle=-1, timeout_cycles=30):
    for event in env.wakeup_events:
        if event.cycle > after_cycle:
            return event
    for _ in range(timeout_cycles):
        await env.step({})
        for event in env.wakeup_events:
            if event.cycle > after_cycle:
                return event
    return None


async def _wait_for_event_count(env, count, timeout_cycles=40):
    for _ in range(timeout_cycles):
        if len(env.deq_events) >= count:
            return True
        await env.step({})
    return len(env.deq_events) >= count


async def _settle_ports(env, ports):
    await env.idle(1)
    for port in sorted(set(ports)):
        await env.drive_response(port=port, final_success=True)
    await env.idle(2)


@pytest.mark.asyncio
@pytest.mark.scenario("Q-RESET")
async def test_reset_quiescence(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """Reset release must leave no spurious dequeue or wakeup."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    async with env:
        snapshot = await env.reset()
        actual = {
            "ready": snapshot.post_enq_ready,
            "deq0": snapshot.deq_valid(0),
            "deq1": snapshot.deq_valid(1),
            "wakeup": snapshot.wakeup_valid,
            "cnt0": snapshot.valid_counts()[0],
            "cnt1": snapshot.valid_counts()[1],
        }
        expected = {
            "ready": 1,
            "deq0": 0,
            "deq1": 0,
            "wakeup": 0,
            "cnt0": 0,
            "cnt1": 0,
        }
        env.coverage.sample_reset(actual == expected)
        ut_check("M-RESET", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.scenario("Q-ENQ-HANDSHAKE")
async def test_enqueue_dual_accept(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """Both enqueue lanes accept together under the shared ready."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    tx0 = EnqTransaction(uid=10, fu_type=FU_ALU, rob_value=0x30)
    tx1 = EnqTransaction(uid=11, fu_type=FU_BRH, rob_value=0x31)
    async with env:
        await env.reset()
        accepted = await env.enqueue_pair(tx0, tx1, timeout_cycles=8)
        seen = await _wait_for_ports(env, {0, 1}, timeout_cycles=30)
        lanes = ()
        if accepted.enq_ready:
            lanes = (0, 1)
        actual = {
            "accepted_lanes": lanes,
            "port0_rob": (
                seen[0].rob_value if 0 in seen else None
            ),
            "port1_rob": (
                seen[1].rob_value if 1 in seen else None
            ),
        }
        expected = {
            "accepted_lanes": (0, 1),
            "port0_rob": tx0.rob_value,
            "port1_rob": tx1.rob_value,
        }
        env.coverage.sample_enqueue(
            accepted_lane=3,
            flush_blocked=0,
            capacity_ready=int(accepted.enq_ready),
        )
        ut_check("M-ENQ-ACCEPT", expected=expected, actual=actual)
        await _settle_ports(env, {0, 1})


@pytest.mark.asyncio
@pytest.mark.scenario("Q-ENQ-HANDSHAKE")
async def test_enqueue_flush_blocks_offer(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """A same-cycle flush must prevent an offered enqueue from entering."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    tx = EnqTransaction(uid=12, fu_type=FU_ALU, rob_value=0x32)
    async with env:
        await env.reset()
        await env.enqueue(tx, lane=0, flush=True, timeout_cycles=1)
        await env.idle(5)
        actual = {"deq_count": len(env.deq_events)}
        expected = {"deq_count": 0}
        env.coverage.sample_enqueue(
            accepted_lane=0,
            flush_blocked=1,
            capacity_ready=1,
        )
        ut_check("M-ENQ-FLUSH", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.scenario("Q-ENQ-CAPACITY")
async def test_enqueue_capacity_and_recovery(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """Capacity must deassert ready, then recover without loss or duplication."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    accepted = []
    ready_low = False
    async with env:
        await env.reset()
        for uid in range(1, 21):
            tx = EnqTransaction(
                uid=uid,
                fu_type=FU_ALU,
                rob_value=uid,
                src_type_0=1,
                src_state_0=False,
                psrc_0=uid,
            )
            result = await env.try_offer(tx, lane=0)
            if result.accepted:
                accepted.append(tx)
            else:
                ready_low = True
                break

        for tx in accepted:
            await env.drive_wb_wakeup(tx.psrc_0, rf_wen=True)
        got_all = await _wait_for_event_count(env, len(accepted), timeout_cycles=50)
        await env.idle(1)
        await env.drive_response(port=0, final_success=True)
        final_snap = (await env.idle(4))[-1]

        issued_robs = tuple(
            sorted(
                event.rob_value
                for event in env.deq_events
                if event.port == 0
            )
        )
        expected_robs = tuple(sorted(tx.rob_value for tx in accepted))
        actual = {
            "ready_low": int(ready_low),
            "accepted_count": len(accepted),
            "ready_recovered": int(final_snap.enq_ready),
            "issued_robs": issued_robs,
            "duplicate": int(len(issued_robs) != len(set(issued_robs))),
        }
        expected = {
            "ready_low": 1,
            "accepted_count": 16,
            "ready_recovered": 1,
            "issued_robs": expected_robs,
            "duplicate": 0,
        }
        env.coverage.sample_enqueue(
            accepted_lane=1,
            flush_blocked=0,
            capacity_ready=0,
        )
        env.coverage.sample_enqueue(
            accepted_lane=1,
            flush_blocked=0,
            capacity_ready=int(final_snap.enq_ready),
        )
        ut_check("M-ENQ-CAPACITY", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.scenario("Q-ENQ-CAPACITY")
@pytest.mark.scenario("Q-DEQ-ELIGIBILITY")
async def test_branch_capacity_drain_on_port1(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """A full queue of branch entries must drain exactly once on port 1."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    accepted = []
    ready_low = False
    async with env:
        await env.reset()
        for index in range(20):
            tx = EnqTransaction(
                uid=300 + index,
                fu_type=FU_BRH,
                rob_value=0x50 + index,
                src_type_0=1,
                src_state_0=False,
                psrc_0=0x20 + index,
            )
            result = await env.try_offer(tx, lane=index & 1)
            if result.accepted:
                accepted.append(tx)
            else:
                ready_low = True
                break

        for tx in accepted:
            await env.drive_wb_wakeup(tx.psrc_0, rf_wen=True)
        got_all = await _wait_for_event_count(env, len(accepted), timeout_cycles=80)
        await env.idle(1)
        await env.drive_response(port=1, final_success=True)
        final_snap = (await env.idle(4))[-1]

        port1_robs = tuple(
            sorted(
                event.rob_value
                for event in env.deq_events
                if event.port == 1
            )
        )
        port0_count = sum(1 for event in env.deq_events if event.port == 0)
        expected_robs = tuple(sorted(tx.rob_value for tx in accepted))
        actual = {
            "ready_low": int(ready_low),
            "accepted_count": len(accepted),
            "got_all": int(got_all),
            "port0_count": port0_count,
            "port1_robs": port1_robs,
            "duplicate": int(len(port1_robs) != len(set(port1_robs))),
            "ready_recovered": int(final_snap.enq_ready),
        }
        expected = {
            "ready_low": 1,
            "accepted_count": 16,
            "got_all": 1,
            "port0_count": 0,
            "port1_robs": expected_robs,
            "duplicate": 0,
            "ready_recovered": 1,
        }
        env.coverage.sample_enqueue(
            accepted_lane=1,
            flush_blocked=0,
            capacity_ready=0,
        )
        env.coverage.sample_enqueue(
            accepted_lane=1,
            flush_blocked=0,
            capacity_ready=int(final_snap.enq_ready),
        )
        env.coverage.sample_issue(
            eligible_port=1,
            mutex_ok=port0_count == 0,
            payload_port=1,
        )
        ut_check("M-ENQ-CAPACITY", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.scenario("Q-DEQ-ELIGIBILITY")
async def test_deq_port_eligibility_and_mutex(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """All six supported fuType classes must route to their legal port."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    transactions = (
        EnqTransaction(uid=21, fu_type=FU_ALU, rob_value=0x41),
        EnqTransaction(uid=22, fu_type=FU_CSR, rob_value=0x42),
        EnqTransaction(uid=23, fu_type=FU_FENCE, rob_value=0x43),
        EnqTransaction(uid=24, fu_type=FU_LINK, rob_value=0x44),
        EnqTransaction(uid=25, fu_type=FU_BRH, rob_value=0x45),
        EnqTransaction(uid=26, fu_type=FU_JMP, rob_value=0x46),
    )
    async with env:
        await env.reset()
        for transaction in transactions:
            await env.offer(transaction, lane=0, timeout_cycles=8)
        got_all = await _wait_for_event_count(
            env, len(transactions), timeout_cycles=50
        )
        port0 = tuple(
            sorted(
                event.rob_value
                for event in env.deq_events
                if event.port == 0
            )
        )
        port1 = tuple(
            sorted(
                event.rob_value
                for event in env.deq_events
                if event.port == 1
            )
        )
        expected_port0 = tuple(
            sorted(
                tx.rob_value
                for tx in transactions
                if expected_deq_port(tx.fu_type) == 0
            )
        )
        expected_port1 = tuple(
            sorted(
                tx.rob_value
                for tx in transactions
                if expected_deq_port(tx.fu_type) == 1
            )
        )
        duplicate = len(port0) + len(port1) != len(set(port0) | set(port1))

        env.coverage.sample_issue(
            eligible_port=0,
            mutex_ok=not duplicate,
            payload_port=0,
        )
        env.coverage.sample_issue(
            eligible_port=1,
            mutex_ok=not duplicate,
            payload_port=1,
        )
        ut_check(
            "M-DEQ-ELIG-P0",
            expected={"robs": expected_port0},
            actual={"robs": port0},
        )
        ut_check(
            "M-DEQ-ELIG-P1",
            expected={"robs": expected_port1},
            actual={"robs": port1},
        )
        ut_check(
            "M-DEQ-MUTEX",
            expected={"duplicate": 0, "total": len(transactions)},
            actual={
                "duplicate": int(duplicate),
                "total": len(port0) + len(port1),
            },
        )
        await _settle_ports(env, {0, 1})


@pytest.mark.asyncio
@pytest.mark.scenario("Q-DEQ-PAYLOAD")
async def test_branch_port_payload(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """Port 1 must preserve its branch payload and 20-bit immediate width."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    tx = EnqTransaction(
        uid=30,
        fu_type=FU_BRH,
        rob_value=0x55,
        ftq_value=17,
        ftq_offset=9,
        fu_op_type=0x123,
        imm=0xABCDE123,
        sel_imm=6,
        pred_taken=True,
        ras_action=2,
        psrc_0=0x71,
        psrc_1=0x72,
        rob_is_former=True,
        channel_idx=5,
        is_rvc=True,
    )
    async with env:
        await env.reset()
        accepted = await env.offer(tx, lane=1, timeout_cycles=8)
        env.coverage.sample_enqueue(
            accepted_lane=2,
            flush_blocked=0,
            capacity_ready=int(accepted.accepted),
        )
        response = await env.receive(port=1, timeout_cycles=20)
        actual = response.payload()
        expected = expected_port1_payload(tx)
        env.coverage.sample_issue(
            eligible_port=1,
            mutex_ok=1,
            payload_port=1,
        )
        ut_check("M-PAYLOAD-1", expected=expected, actual=actual)
        await _settle_ports(env, {1})


@pytest.mark.asyncio
@pytest.mark.scenario("Q-WAKEUP-IN")
async def test_wakeup_input_match_and_miss(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """Matching WB wakeup releases a blocked source; mismatch does not."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    tx = EnqTransaction(
        uid=40,
        fu_type=FU_ALU,
        rob_value=0x60,
        src_type_0=1,
        src_state_0=False,
        psrc_0=0x33,
    )
    async with env:
        await env.reset()
        await env.offer(tx, lane=0, timeout_cycles=8)
        await env.drive_wb_wakeup(0x34, rf_wen=True)
        await env.idle(4)
        miss_actual = {"deq_count": len(env.deq_events)}
        env.coverage.sample_source_wakeup(0)
        ut_check(
            "M-WAKEUP-IN-MISS",
            expected={"deq_count": 0},
            actual=miss_actual,
        )

        await env.drive_wb_wakeup(0x33, rf_wen=True)
        event = await _wait_for_port_event(env, 0, timeout_cycles=20)
        match_actual = {
            "rob": event.rob_value if event is not None else None
        }
        env.coverage.sample_source_wakeup(1)
        ut_check(
            "M-WAKEUP-IN-MATCH",
            expected={"rob": tx.rob_value},
            actual=match_actual,
        )
        if event is not None:
            await _settle_ports(env, {0})


@pytest.mark.asyncio
@pytest.mark.scenario("Q-EXU-PRIORITY")
async def test_exu_priority_suppresses_deq0(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """EXU0 valid must suppress port 0 while port 1 remains independent."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    tx0 = EnqTransaction(uid=50, fu_type=FU_ALU, rob_value=0x70)
    tx1 = EnqTransaction(uid=51, fu_type=FU_BRH, rob_value=0x71)
    async with env:
        await env.reset()
        accepted = await env.enqueue_pair(tx0, tx1, timeout_cycles=8)
        start_cycle = accepted.cycle
        last_exu = None
        for _ in range(6):
            last_exu = await env.drive_exu_wakeup(0x66, rf_wen=True)
        exu_end = last_exu.cycle
        recovered = await _wait_for_port_event(
            env, 0, after_cycle=exu_end, timeout_cycles=20
        )
        deq0_during_exu = sum(
            1
            for event in env.deq_events
            if event.port == 0 and start_cycle < event.cycle <= exu_end
        )
        port1_issued = any(
            event.port == 1 and event.cycle > start_cycle
            for event in env.deq_events
        )
        actual = {
            "deq0_during_exu": deq0_during_exu,
            "port1_issued": int(port1_issued),
            "port0_recovered": int(recovered is not None),
        }
        expected = {
            "deq0_during_exu": 0,
            "port1_issued": 1,
            "port0_recovered": 1,
        }
        env.coverage.sample_exu_wakeup(
            exu_suppressed=deq0_during_exu == 0,
            wakeup_event=bool(env.wakeup_events),
        )
        ut_check("M-EXU-SUPPRESS", expected=expected, actual=actual)
        await _settle_ports(env, {0, 1})


@pytest.mark.asyncio
@pytest.mark.scenario("Q-WAKEUP-OUT")
async def test_wakeup_output_and_idle_control(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """One port-0 dequeue emits exactly one complete wakeup; idle emits none."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    tx = EnqTransaction(
        uid=60,
        fu_type=FU_ALU,
        rob_value=0x80,
        pdest=0x5A,
        rf_wen=True,
    )
    async with env:
        await env.reset()
        await env.idle(3)
        idle_actual = {"wakeup_count": len(env.wakeup_events)}
        env.coverage.sample_exu_wakeup(
            exu_suppressed=0,
            wakeup_event=0,
        )
        ut_check(
            "M-WAKEUP-OUT-IDLE",
            expected={"wakeup_count": 0},
            actual=idle_actual,
        )

        env.set_replace_rc_idx(0x2D)
        await env.offer(tx, lane=0, timeout_cycles=8)
        event = await _wait_for_wakeup(env, timeout_cycles=20)
        actual = event.payload() if event is not None else {}
        expected = expected_wakeup(tx, replace_rc_idx=0x2D)
        env.coverage.sample_exu_wakeup(
            exu_suppressed=0,
            wakeup_event=1,
        )
        ut_check("M-WAKEUP-OUT-EVENT", expected=expected, actual=actual)
        if event is not None:
            await _settle_ports(env, {0})


@pytest.mark.asyncio
@pytest.mark.scenario("Q-RESP-REPLAY")
async def test_response_failure_replay_and_final_release(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """A failed issue replays once; final success releases without reissue."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    tx = EnqTransaction(uid=70, fu_type=FU_ALU, rob_value=0x90)
    async with env:
        await env.reset()
        await env.offer(tx, lane=0, timeout_cycles=8)
        first = await env.receive(port=0, timeout_cycles=20)
        first_cycle = first.cycle
        await env.drive_response(port=0, og0_failed=True)
        replay = await _wait_for_port_event(
            env,
            0,
            after_cycle=first_cycle,
            timeout_cycles=20,
        )
        replay_rob = (
            replay.rob_value
            if replay is not None
            else None
        )
        env.coverage.sample_replay(1)
        ut_check(
            "M-REPLAY-FAIL",
            expected={"same_rob": tx.rob_value, "replayed": 1},
            actual={
                "same_rob": replay_rob,
                "replayed": int(replay is not None),
            },
        )

        await env.idle(1)
        final_snap = await env.drive_response(port=0, final_success=True)
        await env.idle(5)
        additional = sum(
            1 for event in env.deq_events if event.cycle > final_snap.cycle
        )
        env.coverage.sample_replay(2)
        ut_check(
            "M-REPLAY-FINAL",
            expected={"additional_deq_after_final": 0},
            actual={"additional_deq_after_final": additional},
        )


@pytest.mark.asyncio
@pytest.mark.scenario("Q-VALID-COUNT")
async def test_valid_count_history(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """Valid counts track blocked, issued, and finally released entries."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    tx0 = EnqTransaction(
        uid=80,
        fu_type=FU_ALU,
        rob_value=0xA0,
        src_type_0=1,
        src_state_0=False,
        psrc_0=0x41,
    )
    tx1 = EnqTransaction(
        uid=81,
        fu_type=FU_ALU,
        rob_value=0xA1,
        src_type_0=1,
        src_state_0=False,
        psrc_0=0x42,
    )
    async with env:
        await env.reset()
        await env.offer(tx0, lane=0, timeout_cycles=8)
        await env.offer(tx1, lane=0, timeout_cycles=8)
        blocked = (await env.idle(4))[-1]
        blocked_counts = blocked.valid_counts()

        await env.drive_wb_wakeup(0x41, rf_wen=True)
        await env.drive_wb_wakeup(0x42, rf_wen=True)
        await _wait_for_event_count(env, 2, timeout_cycles=30)
        issued_counts = env.deq_events[-1].valid_counts()

        await env.idle(1)
        await env.drive_response(port=0, final_success=True)
        final = (await env.idle(3))[-1]
        final_counts = final.valid_counts()
        actual = {
            "blocked": blocked_counts,
            "issued": issued_counts,
            "final": final_counts,
        }
        expected = {
            "blocked": (2, 0),
            "issued": (0, 0),
            "final": (0, 0),
        }
        env.coverage.sample_valid_count(actual == expected)
        ut_check("M-VALID-COUNT", expected=expected, actual=actual)
