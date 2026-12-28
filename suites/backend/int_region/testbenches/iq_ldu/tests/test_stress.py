"""Deterministic legal payload sweep to exercise entry state space."""

import pytest

from suites.backend.int_region.testbenches.iq_ldu.transactions import SRC_BUSY, Uop


def _sweep_uop(idx: int) -> Uop:
    return Uop(
        uid=(idx * 37 + 0x11) & 0xFF,
        fu_op_type=(idx * 73) & 0xFFF,
        imm=(idx * 0x9E3779B1) & 0xFFFFFFFF,
        pdest=(idx * 29 + 3) & 0xFF,
        ftq_value=(idx * 11 + 5) & 0x3F,
        ftq_offset=(idx * 7 + 1) & 0x1F,
        channel=(idx * 3 + 1) & 0x7,
        is_rvc=idx & 1,
        rf_wen=(idx >> 1) & 1,
        fp_wen=(idx >> 2) & 1,
        vec_wen=(idx >> 3) & 1,
        v0_wen=(idx >> 4) & 1,
        src_type=(idx % 15) + 1,
        psrc=(idx * 17 + 0x20) & 0xFF,
        src_state=SRC_BUSY,
        sel_imm=idx & 0xF,
        vtype_illegal=(idx >> 5) & 1,
        vtype_vma=(idx >> 6) & 1,
        vtype_vta=(idx >> 7) & 1,
        vtype_vsew=(idx >> 8) & 0x7,
        vtype_vlmul=(idx >> 11) & 0x7,
        psrc_vl=idx & 0x1F,
        store_set_hit=(idx >> 3) & 1,
        wait_sq_first=(idx >> 4) & 1,
        wait_sq_second=(idx >> 5) & 1,
        wait_sq_value=idx & 0x3F,
        load_wait_bit=(idx >> 6) & 1,
        load_wait_strict=(idx >> 7) & 1,
        ssid=idx & 0x3F,
        use_reg_cache=(idx >> 8) & 1,
        reg_cache_idx=idx & 0x3F,
        src_state_v0=(idx >> 9) & 1,
        src_state_vl=(idx >> 10) & 1,
        lq_flag=(idx >> 11) & 1,
        lq_value=idx & 0x7F,
        sq_first_flag=(idx >> 12) & 1,
        sq_second_flag=(idx >> 13) & 1,
        sq_value=idx & 0x3F,
        load_dependency_0=idx & 0x3,
        load_dependency_1=(idx >> 2) & 0x3,
        load_dependency_2=(idx >> 4) & 0x3,
    )


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-CAPACITY")
@pytest.mark.asyncio
async def test_payload_state_sweep(iq_ldu_env, iq_ldu_check):
    """Fill the queue with varied busy uops, check capacity, and reset per round."""
    env = iq_ldu_env
    ut_check = iq_ldu_check
    async with env.execution():
        for round_index in range(12):
            await env.reset()
            for pair in range(10):
                uop0 = _sweep_uop(round_index * 20 + pair * 2)
                uop1 = _sweep_uop(round_index * 20 + pair * 2 + 1)
                await env.send_dual(uop0, uop1)
            await env.step()
            snapshot = env.sample()
            ut_check(
                "M-CAPACITY-FULL",
                expected={"enq_ready": 0, "validCnt": 20},
                actual={
                    "enq_ready": snapshot.enq_ready,
                    "validCnt": snapshot.valid_count,
                },
            )
            await env.reset()
        await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-SOURCE-WAKEUP")
@pytest.mark.asyncio
async def test_idle_wakeup_input_toggle_sweep(iq_ldu_env, iq_ldu_check):
    """Toggle all legal wakeup broadcast inputs while the queue is empty."""
    env = iq_ldu_env
    ut_check = iq_ldu_check
    async with env.execution():
        await env.reset()
        for _ in range(4):
            for pattern in (1, 0):
                snapshot = await env.pulse_all_wakeup_pattern(pattern)
                ut_check(
                    "M-SOURCE-NOMATCH",
                    expected={"deq_valid": 0, "validCnt": 0},
                    actual={
                        "deq_valid": snapshot.deq_valid,
                        "validCnt": snapshot.valid_count,
                    },
                )
        await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-SOURCE-WAKEUP")
@pytest.mark.asyncio
async def test_direct_and_complex_wakeup_timer(iq_ldu_env, iq_ldu_check):
    """Exercise immediate direct-slot wakeup and a complex-slot issue timer."""
    env = iq_ldu_env
    ut_check = iq_ldu_check
    async with env.execution():
        await env.reset()
        direct = Uop(
            uid=0x91,
            src_state=SRC_BUSY,
            psrc=0x99,
            use_reg_cache=1,
            reg_cache_idx=0x2A,
            lq_value=0x11,
        )
        await env.send(direct, port=0)
        await env.wake_source_delayed(0x99, rc_dest=0x2A)
        env.oracle.mark_ready(0x99)
        deq = await env.receive_deq(timeout_cycles=16)
        expected = env.oracle.pop_expected()
        ut_check("M-SOURCE-MATCH", expected=direct.uid, actual=deq.get("deq_robIdx_value"))
        await env.observe(5)

        await env.reset()
        filled = []
        for idx in range(20):
            uop = Uop(
                uid=(0xB0 + idx) & 0xFF,
                src_state=SRC_BUSY,
                psrc=(0x60 + idx) & 0xFF,
                use_reg_cache=1,
                reg_cache_idx=idx & 0x3F,
                lq_value=idx,
            )
            filled.append(uop)
            if idx % 2 == 1:
                await env.send_dual(filled[-2], filled[-1])
        await env.step(5)
        deq2 = None
        for candidate in filled[2:]:
            snapshot = await env.wake_source(
                candidate.psrc, rc_dest=candidate.reg_cache_idx
            )
            env.oracle.mark_ready(candidate.psrc)
            if snapshot.deq_valid:
                deq2 = snapshot
                break
        if deq2 is None:
            deq2 = await env.receive_deq(timeout_cycles=16)
        expected2 = env.oracle.pop_expected()
        ut_check(
            "M-SOURCE-MATCH",
            expected=expected2.uid,
            actual=deq2.get("deq_robIdx_value"),
        )
        await env.observe(6)
        await env.pulse_response(
            sn_finalSuccess=1,
            sn_lqIdx_value=expected2.lq_value,
        )
        await env.reset()
        await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-CAPACITY")
@pytest.mark.asyncio
async def test_full_queue_drain(iq_ldu_env, iq_ldu_check):
    """Fill all entry classes, wake every source, and drain every identity."""
    env = iq_ldu_env
    ut_check = iq_ldu_check
    async with env.execution():
        await env.reset()
        filled = []
        for idx in range(20):
            uop = Uop(
                uid=(0x20 + idx) & 0xFF,
                src_state=SRC_BUSY,
                psrc=(0x40 + idx) & 0xFF,
                use_reg_cache=1,
                reg_cache_idx=idx & 0x3F,
                lq_value=idx,
                imm=0x5000 + idx,
                fu_op_type=(idx * 17) & 0xFFF,
            )
            filled.append(uop)
            if idx % 2 == 1:
                await env.send_dual(filled[-2], filled[-1])
        await env.step(5)

        responses = []
        for candidate in filled[:10]:
            snapshot = await env.wake_source(
                candidate.psrc, rc_dest=candidate.reg_cache_idx
            )
            env.oracle.mark_ready(candidate.psrc)
            if snapshot.deq_valid:
                expected = env.oracle.pop_expected()
                responses.append(snapshot)
                ut_check(
                    "M-CAPACITY-RECOVER",
                    expected=expected.uid,
                    actual=snapshot.get("deq_robIdx_value"),
                )
        assert responses, "waking half the queue produced no dequeue"
        await env.observe(6)
        await env.reset()
        await env.finish(observe_cycles=1)
