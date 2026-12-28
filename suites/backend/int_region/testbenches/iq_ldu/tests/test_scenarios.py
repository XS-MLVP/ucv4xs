"""Functional scenarios on the real IssueQueueLdu RTL."""

import pytest

from suites.backend.int_region.testbenches.iq_ldu.checker import compare_count, compare_deq_fields, compare_deq_identity, compare_wakeup
from suites.backend.int_region.testbenches.iq_ldu.model import QueueOracle, expected_wakeup
from suites.backend.int_region.testbenches.iq_ldu.transactions import SRC_BUSY, Uop


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-CAPACITY")
@pytest.mark.asyncio
async def test_enqueue_capacity_and_recovery(iq_ldu_env, iq_ldu_check):
    """Fill the queue with busy-source uops, observe backpressure, then recover."""
    env = iq_ldu_env
    ut_check = iq_ldu_check
    async with env.execution():
        await env.reset()
        accepted_pairs = 0
        for pair in range(10):
            uop0 = Uop(
                uid=0x10 + pair * 2,
                src_state=SRC_BUSY,
                psrc=0x30 + pair * 2,
                lq_value=(pair * 2) & 0x7F,
            )
            uop1 = Uop(
                uid=0x11 + pair * 2,
                src_state=SRC_BUSY,
                psrc=0x31 + pair * 2,
                lq_value=(pair * 2 + 1) & 0x7F,
            )
            await env.send_dual(uop0, uop1)
            accepted_pairs += 1
        assert accepted_pairs == 10
        assert env.oracle.outstanding == 20
        # The accepted input is sampled at the edge; the registered queue
        # count and ready reflect the new state on the following edge.
        await env.step()
        full_snapshot = env.sample()
        ut_check("M-CAPACITY-FULL", expected=0, actual=full_snapshot.enq_ready)
        env.coverage.sample("M-CAPACITY-FULL", outstanding=env.oracle.outstanding)

        # Wake the two oldest busy sources and free two slots; a one-slot free
        # is intentionally insufficient for the shared two-port ready path.
        for psrc in (0x30, 0x31):
            await env.wake_source(psrc)
            env.oracle.mark_ready(psrc)
            deq = await env.receive_deq(timeout_cycles=16)
            expected_uop = env.oracle.pop_expected()
            compare_deq_identity(ut_check, "M-CAPACITY-RECOVER", expected_uop, deq)
            env.coverage.sample("M-CAPACITY-RECOVER", uid=expected_uop.uid)
            await env.step(2)
            await env.pulse_response(
                sn_finalSuccess=1,
                sn_lqIdx_value=expected_uop.lq_value,
            )
            await env.step(2)

        recovered = None
        for _ in range(8):
            await env.step()
            snapshot = env.sample()
            if snapshot.enq_ready:
                recovered = snapshot
                break
        assert recovered is not None, "ready did not recover after dequeue"
        # Explicit reset ends this bounded capacity experiment without claiming
        # that the remaining busy entries were consumed.
        await env.reset()
        await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-DEQ-ELIGIBLE")
@pytest.mark.asyncio
async def test_deq_eligible_and_oldest(iq_ldu_env, iq_ldu_check):
    """A busy source must not issue; two ready entries issue oldest-first."""
    env = iq_ldu_env
    ut_check = iq_ldu_check
    async with env.execution():
        await env.reset()
        busy = Uop(uid=0x21, src_state=SRC_BUSY, psrc=0x31)
        ready = Uop(uid=0x22)
        await env.send(busy, port=0)
        await env.send(ready, port=1)
        deq = await env.receive_deq(timeout_cycles=16)
        expected = env.oracle.pop_expected()
        compare_deq_identity(ut_check, "M-DEQ-READY-ONLY", expected, deq)
        env.coverage.sample("M-DEQ-READY-ONLY", uid=expected.uid)

        # A second ready entry behind the still-busy entry must also issue.
        ready2 = Uop(uid=0x23)
        await env.send(ready2, port=0)
        deq2 = await env.receive_deq(timeout_cycles=16)
        expected2 = env.oracle.pop_expected()
        compare_deq_identity(ut_check, "M-DEQ-OLDEST", expected2, deq2)
        env.coverage.sample("M-DEQ-OLDEST", uid=expected2.uid)

        await env.reset()
        await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-PAYLOAD-MATCH")
@pytest.mark.asyncio
async def test_payload_identity_and_fields(iq_ldu_env, iq_ldu_check):
    """Two accepted entries must retain distinct identity and payload fields."""
    env = iq_ldu_env
    ut_check = iq_ldu_check
    async with env.execution():
        await env.reset()
        first = Uop(
            uid=0x41,
            fu_op_type=0x111,
            imm=0x11112222,
            pdest=0x41,
            ftq_value=0x11,
            ftq_offset=0x01,
            channel=1,
            is_rvc=1,
        )
        second = Uop(
            uid=0x42,
            fu_op_type=0x222,
            imm=0x33334444,
            pdest=0x42,
            ftq_value=0x22,
            ftq_offset=0x12,
            channel=2,
            is_rvc=0,
        )
        await env.send_dual(first, second)
        for _ in range(2):
            deq = await env.receive_deq(timeout_cycles=20)
            expected_uop = env.oracle.pop_expected()
            compare_deq_fields(
                ut_check,
                "M-PAYLOAD-FIELDS",
                QueueOracle.expected_deq(expected_uop),
                deq,
            )
            compare_deq_identity(ut_check, "M-PAYLOAD-IDENTITY", expected_uop, deq)
            env.coverage.sample("M-PAYLOAD-FIELDS", uid=expected_uop.uid)
            env.coverage.sample("M-PAYLOAD-IDENTITY", uid=expected_uop.uid)
        await env.finish(observe_cycles=2)


@pytest.mark.api
@pytest.mark.scenario("S-SOURCE-WAKEUP")
@pytest.mark.asyncio
async def test_source_wakeup_match_and_nonmatch(iq_ldu_env, iq_ldu_check):
    """A non-matching wakeup must not release a busy source; matching one does."""
    env = iq_ldu_env
    ut_check = iq_ldu_check
    async with env.execution():
        await env.reset()
        uop = Uop(uid=0x51, src_state=SRC_BUSY, psrc=0x22)
        await env.send(uop, port=0)
        await env.wake_source(0x23)
        observed = await env.observe(3)
        unexpected = sum(snapshot.deq_valid for snapshot in observed)
        ut_check("M-SOURCE-NOMATCH", expected=0, actual=unexpected)
        env.coverage.sample("M-SOURCE-NOMATCH", uid=uop.uid)

        await env.wake_source(0x22)
        env.oracle.mark_ready(0x22)
        deq = await env.receive_deq(timeout_cycles=16)
        expected_uop = env.oracle.pop_expected()
        compare_deq_identity(ut_check, "M-SOURCE-MATCH", expected_uop, deq)
        env.coverage.sample("M-SOURCE-MATCH", uid=expected_uop.uid)
        await env.finish(observe_cycles=2)


@pytest.mark.api
@pytest.mark.scenario("S-WAKEUP-OUT")
@pytest.mark.asyncio
async def test_load_wakeup_output_valid_and_invalid(iq_ldu_env, iq_ldu_check):
    """The registered load wakeup output must preserve valid and invalid cycles."""
    env = iq_ldu_env
    ut_check = iq_ldu_check
    async with env.execution():
        await env.reset()
        valid_snapshot = await env.drive_mem_wakeup(
            valid=1, rf_wen=1, fp_wen=1, pdest=0x5A, rc_dest=0x15
        )
        compare_wakeup(
            ut_check,
            "M-WAKEUP-VALID",
            expected_wakeup(valid=1, rf_wen=1, fp_wen=1, pdest=0x5A, rc_dest=0x15),
            valid_snapshot,
        )
        env.coverage.sample("M-WAKEUP-VALID", pdest=0x5A)

        invalid_snapshot = await env.drive_mem_wakeup(
            valid=0, rf_wen=1, fp_wen=1, pdest=0x66, rc_dest=0x16
        )
        compare_wakeup(
            ut_check,
            "M-WAKEUP-INVALID",
            expected_wakeup(valid=0, rf_wen=1, fp_wen=1, pdest=0x66, rc_dest=0x16),
            invalid_snapshot,
        )
        env.coverage.sample("M-WAKEUP-INVALID", pdest=0x66)
        await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-COUNT-ACCURATE")
@pytest.mark.asyncio
async def test_valid_count_increment_and_decrement(iq_ldu_env, iq_ldu_check):
    """The public count must follow one accepted and one dequeued LDU."""
    env = iq_ldu_env
    ut_check = iq_ldu_check
    async with env.execution():
        await env.reset()
        uop = Uop(uid=0x61)
        await env.send(uop, port=0)
        await env.step()
        accepted = env.sample()
        compare_count(ut_check, "M-COUNT-INCREMENT", 1, accepted)
        env.coverage.sample("M-COUNT-INCREMENT", uid=uop.uid)

        deq = await env.receive_deq(timeout_cycles=16)
        expected_uop = env.oracle.pop_expected()
        compare_deq_identity(ut_check, "M-COUNT-DECREMENT", expected_uop, deq)
        compare_count(ut_check, "M-COUNT-DECREMENT", 0, deq)
        env.coverage.sample("M-COUNT-DECREMENT", uid=uop.uid)
        await env.finish(observe_cycles=2)


@pytest.mark.api
@pytest.mark.scenario("S-RESET-CLEAR")
@pytest.mark.asyncio
async def test_reset_clears_and_accepts_new_transaction(iq_ldu_env, iq_ldu_check):
    """Reset must remove an in-flight busy uop and allow a fresh transaction."""
    env = iq_ldu_env
    ut_check = iq_ldu_check
    async with env.execution():
        await env.reset()
        old = Uop(uid=0x71, src_state=SRC_BUSY, psrc=0x44)
        await env.send(old, port=0)
        await env.reset()
        quiet = await env.observe(3)
        ut_check(
            "M-RESET-CLEAR",
            expected=0,
            actual=sum(snapshot.deq_valid for snapshot in quiet),
        )
        env.coverage.sample("M-RESET-CLEAR", uid=old.uid)

        new = Uop(uid=0x72)
        await env.send(new, port=1)
        deq = await env.receive_deq(timeout_cycles=16)
        expected_uop = env.oracle.pop_expected()
        compare_deq_identity(ut_check, "M-RESET-NEW-TXN", expected_uop, deq)
        env.coverage.sample("M-RESET-NEW-TXN", uid=new.uid)
        await env.finish(observe_cycles=2)


@pytest.mark.api
@pytest.mark.scenario("S-BUSY-RESPONSE")
@pytest.mark.asyncio
async def test_busy_response_block_and_recovery(iq_ldu_env, iq_ldu_check):
    """An og1 failure response gates a retry window and the entry recovers."""
    env = iq_ldu_env
    ut_check = iq_ldu_check
    async with env.execution():
        await env.reset()
        u0 = Uop(uid=0x81, lq_value=1)
        u1 = Uop(uid=0x82, lq_value=2)
        await env.send_dual(u0, u1)
        await env.observe(1)  # accepted state is visible before first dequeue

        # Drive failed LDU responses over the two initial issue slots.
        first = await env.pulse_response(og1_failed=1, og1_fuType=0x10000)
        second = await env.pulse_response(og1_failed=1, og1_fuType=0x10000)
        ut_check(
            "M-BUSY-BLOCK",
            expected=[u0.uid, u1.uid],
            actual=[first.get("deq_robIdx_value"), second.get("deq_robIdx_value")],
        )

        blocked = await env.observe(1)
        ut_check(
            "M-BUSY-BLOCK",
            expected=0,
            actual=blocked[0].deq_valid,
        )

        recovered = await env.receive_deq(timeout_cycles=8)
        ut_check(
            "M-BUSY-RECOVER",
            expected=u0.uid,
            actual=recovered.get("deq_robIdx_value"),
        )
        env.coverage.sample("M-BUSY-BLOCK", uid=u0.uid)
        env.coverage.sample("M-BUSY-RECOVER", uid=u0.uid)
        await env.reset()
        await env.finish(observe_cycles=1)
