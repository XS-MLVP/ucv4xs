"""IQ wakeup path coverage for IssueQueueAluCsrFenceLinkBrhNjmp."""

import pytest

from suites.backend.int_region.testbenches.iq_alu_csr_fence_link_brh_njmp.model import (
    DATA_SOURCE_BYPASS,
    DATA_SOURCE_IQ_WAKEUP,
    FU_ALU,
    FU_BRH,
    expected_port0_payload,
    expected_port1_payload,
)
from suites.backend.int_region.testbenches.iq_alu_csr_fence_link_brh_njmp.transactions import EnqTransaction


def _without_exu_sources(payload):
    """Drop the inferred exuSources encoding from this comparison."""
    projected = dict(payload)
    projected.pop("exu_source_0", None)
    projected.pop("exu_source_1", None)
    return projected


async def _wait_for_rob(env, rob_value, timeout_cycles=12):
    for event in env.deq_events:
        if event.rob_value == rob_value:
            return event
    for _ in range(timeout_cycles):
        await env.step({})
        for event in env.deq_events:
            if event.rob_value == rob_value:
                return event
    return None


def _blocked_tx(uid, *, rob, psrc, block_src1=False, fu_type=FU_ALU):
    common = dict(
        uid=uid,
        fu_type=fu_type,
        rob_value=rob,
        ftq_value=(uid + 5) & 0x3F,
        ftq_offset=(uid + 3) & 0x1F,
        fu_op_type=(0x100 + uid) & 0xFFF,
        imm=(0x10000000 + uid * 0x11) & 0xFFFFFFFF,
        sel_imm=uid & 0xF,
        pdest=(uid * 7 + 3) & 0xFF,
        rf_wen=bool(uid & 1),
        rob_flag=bool((uid >> 1) & 1),
        rob_is_former=bool((uid >> 2) & 1),
        ftq_flag=bool((uid >> 3) & 1),
        channel_idx=uid & 0x7,
        is_rvc=bool(uid & 1),
        pred_taken=bool((uid >> 1) & 1),
        ras_action=uid & 0x3,
    )
    if block_src1:
        return EnqTransaction(
            **common,
            psrc_0=(0x10 + uid) & 0xFF,
            psrc_1=psrc,
            src_type_0=0,
            src_state_0=True,
            src_type_1=1,
            src_state_1=False,
        )
    return EnqTransaction(
        **common,
        psrc_0=psrc,
        psrc_1=(0x10 + uid) & 0xFF,
        src_type_0=1,
        src_state_0=False,
        src_type_1=0,
        src_state_1=True,
    )


@pytest.mark.asyncio
@pytest.mark.scenario("Q-WAKEUP-IN")
@pytest.mark.scenario("Q-DEQ-PAYLOAD")
async def test_iq_wakeup_all_sources(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """Immediate IQ wakeups bypass and unblock all entry tiers and both sources."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    block_src1_indices = {8, 9, 12, 13, 15}
    transactions = []
    for index in range(16):
        transactions.append(
            _blocked_tx(
                200 + index,
                rob=0xC0 + index,
                psrc=0x40 + index,
                block_src1=index in block_src1_indices,
            )
        )

    async with env:
        await env.reset()
        for index, tx in enumerate(transactions):
            await env.offer(tx, lane=index & 1, timeout_cycles=20)
        await env.idle(2)
        ut_check(
            "M-WAKEUP-IN-MISS",
            expected={"deq_count": 0},
            actual={"deq_count": len(env.deq_events)},
        )

        await env.drive_iq_wakeup(0, 0xEE, is0lat=1, rc_dest=0x2F)
        await env.idle(2)
        ut_check(
            "M-WAKEUP-IN-MISS",
            expected={"deq_count": 0},
            actual={"deq_count": len(env.deq_events)},
        )
        env.coverage.sample_source_wakeup(0)

        for index, tx in enumerate(transactions):
            source_index = index % 9
            wakeup_psrc = (
                tx.psrc_1
                if index in block_src1_indices
                else tx.psrc_0
            )
            wake_snapshot = await env.drive_iq_wakeup(
                source_index,
                wakeup_psrc,
                is0lat=index & 1,
                rc_dest=0x20 + index,
            )
            event = await _wait_for_rob(env, tx.rob_value, timeout_cycles=12)
            actual_port = event.port if event is not None else None
            actual_rob = event.rob_value if event is not None else None
            ut_check(
                "M-WAKEUP-IN-MATCH",
                expected={"rob": tx.rob_value},
                actual={"rob": actual_rob},
            )
            bypassed = event is not None and event.cycle == wake_snapshot.cycle
            woken_data_source = (
                DATA_SOURCE_BYPASS if bypassed else DATA_SOURCE_IQ_WAKEUP
            )
            load_dependency_value = 1 if bypassed else 2
            expected_payload = expected_port0_payload(
                tx,
                data_source_0=(
                    woken_data_source
                    if index not in block_src1_indices
                    else None
                ),
                data_source_1=(
                    woken_data_source
                    if index in block_src1_indices
                    else None
                ),
                load_dependency_0=(
                    load_dependency_value if source_index == 6 else 0
                ),
                load_dependency_1=(
                    load_dependency_value if source_index == 7 else 0
                ),
                load_dependency_2=(
                    load_dependency_value if source_index == 8 else 0
                ),
            )
            actual_payload = event.payload() if actual_port == 0 else {}
            ut_check(
                "M-PAYLOAD-0",
                expected=_without_exu_sources(expected_payload),
                actual=_without_exu_sources(actual_payload),
            )
            env.coverage.sample_issue(
                eligible_port=actual_port if actual_port is not None else 0,
                mutex_ok=actual_port == 0,
                payload_port=actual_port if actual_port is not None else 0,
            )

        env.coverage.sample_source_wakeup(1)
        await env.idle(1)
        await env.drive_response(port=0, final_success=True)
        await env.idle(3)
        ut_check(
            "M-WAKEUP-IN-MISS",
            expected={"deq_count": len(transactions)},
            actual={"deq_count": len(env.deq_events)},
        )


@pytest.mark.asyncio
@pytest.mark.scenario("Q-WAKEUP-IN")
async def test_blocked_descriptor_and_wakeup_field_sweep(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """Varied blocked descriptors and non-matching wakeups must stay quiescent."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    transactions = []
    for index in range(16):
        uid = 240 + index
        transactions.append(
            EnqTransaction(
                uid=uid,
                fu_type=FU_ALU,
                rob_value=0xE0 + index,
                ftq_value=(uid + 7) & 0x3F,
                ftq_offset=(uid + 5) & 0x1F,
                fu_op_type=(0x300 + uid) & 0xFFF,
                imm=(0x40000000 + uid * 0x13) & 0xFFFFFFFF,
                sel_imm=uid & 0xF,
                pdest=(uid * 9 + 1) & 0xFF,
                rf_wen=bool(uid & 1),
                psrc_0=0x80 + index,
                psrc_1=0x90 + index,
                src_type_0=(0, 1, 2, 4, 8)[index % 5],
                src_state_0=False,
                src_type_1=(0, 1, 2, 4, 8)[(index + 2) % 5],
                src_state_1=bool(index & 1),
                rob_flag=bool((uid >> 1) & 1),
                rob_is_former=bool((uid >> 2) & 1),
                ftq_flag=bool((uid >> 3) & 1),
                channel_idx=uid & 0x7,
                is_rvc=bool(uid & 1),
                pred_taken=bool((uid >> 1) & 1),
                ras_action=uid & 0x3,
                src_load_dependency=tuple(
                    ((index >> 1) + dep) & 0x3 for dep in range(6)
                ),
                use_reg_cache=(bool(index & 1), bool((index >> 1) & 1)),
                reg_cache_idx=(
                    ((index >> 1) * 5) & 0x3F,
                    ((index >> 1) * 11 + 7) & 0x3F,
                ),
            )
        )

    pdest_patterns = (0x00, 0xFF, 0x55, 0xAA, 0x0F, 0xF0, 0x33, 0xCC)
    rc_patterns = (0x00, 0x3F, 0x15, 0x2A, 0x0A, 0x35)
    dep_patterns = (0, 1, 2, 3)

    async with env:
        await env.reset()
        for index, tx in enumerate(transactions):
            await env.offer(tx, lane=index & 1, timeout_cycles=20)
        await env.idle(2)

        for step, pdest in enumerate(pdest_patterns):
            overrides = {}
            rc_dest = rc_patterns[step % len(rc_patterns)]
            load_dep = (dep_patterns[step % 4],) * 3
            rf_wen = step & 1
            is0lat = (step >> 1) & 1
            for source_index in range(9):
                overrides.update(
                    env.iq_wakeup_overrides(
                        source_index,
                        pdest,
                        rf_wen=rf_wen,
                        is0lat=is0lat,
                        rc_dest=rc_dest,
                        load_dependency=load_dep,
                    )
                )
                overrides.update(
                    env.iq_wakeup_overrides(
                        source_index,
                        pdest,
                        rf_wen=rf_wen,
                        is0lat=is0lat,
                        rc_dest=rc_dest,
                        load_dependency=load_dep,
                        delayed=True,
                    )
                )
            overrides.update(
                env.wb_wakeup_overrides(pdest, rf_wen=rf_wen)
            )
            overrides.update(
                env.wb_wakeup_overrides(
                    pdest,
                    rf_wen=rf_wen,
                    delayed=True,
                )
            )
            await env.step(overrides)

        await env.idle(2)
        env.coverage.sample_source_wakeup(0)
        ut_check(
            "M-WAKEUP-IN-MISS",
            expected={"deq_count": 0},
            actual={"deq_count": len(env.deq_events)},
        )


@pytest.mark.asyncio
@pytest.mark.scenario("Q-WAKEUP-IN")
async def test_quiescent_control_input_field_sweep(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """Control inputs on an empty queue must not create a dequeue."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    patterns = (0x00, 0xFF, 0x55, 0xAA, 0x0F, 0xF0, 0x33, 0xCC)

    async with env:
        await env.reset()
        for step, pattern in enumerate(patterns):
            await env.step(env.quiescent_control_overrides(step, pattern))

        await env.idle(2)
        ut_check(
            "M-WAKEUP-IN-MISS",
            expected={"deq_count": 0},
            actual={"deq_count": len(env.deq_events)},
        )
        await env.reset()


@pytest.mark.asyncio
@pytest.mark.scenario("Q-WAKEUP-IN")
@pytest.mark.scenario("Q-DEQ-PAYLOAD")
async def test_delayed_iq_wakeup_all_sources(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """Delayed IQ wakeups unblock both source operands on both deq ports."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    tx0 = _blocked_tx(220, rob=0xD0, psrc=0x60, block_src1=False, fu_type=FU_ALU)
    tx1 = _blocked_tx(221, rob=0xD1, psrc=0x61, block_src1=True, fu_type=FU_BRH)

    async with env:
        await env.reset()
        await env.enqueue_pair(tx0, tx1, timeout_cycles=8)

        overrides = {}
        overrides.update(
            env.iq_wakeup_overrides(
                0, 0x60, is0lat=1, rc_dest=0x30, delayed=True
            )
        )
        overrides.update(
            env.iq_wakeup_overrides(
                1, 0x61, is0lat=0, rc_dest=0x31, delayed=True
            )
        )
        for source_index in range(2, 9):
            overrides.update(
                env.iq_wakeup_overrides(
                    source_index,
                    0xEE,
                    is0lat=source_index & 1,
                    rc_dest=(0x42 + source_index) & 0x3F,
                    delayed=True,
                )
            )
        await env.step(overrides)

        event0 = await _wait_for_rob(env, tx0.rob_value, timeout_cycles=12)
        event1 = await _wait_for_rob(env, tx1.rob_value, timeout_cycles=12)
        actual_port0 = event0.port if event0 is not None else None
        actual_port1 = event1.port if event1 is not None else None

        ut_check(
            "M-WAKEUP-IN-MATCH",
            expected={"rob": tx0.rob_value},
            actual={"rob": event0.rob_value if event0 is not None else None},
        )
        ut_check(
            "M-WAKEUP-IN-MATCH",
            expected={"rob": tx1.rob_value},
            actual={"rob": event1.rob_value if event1 is not None else None},
        )
        ut_check(
            "M-PAYLOAD-0",
            expected=_without_exu_sources(
                expected_port0_payload(
                    tx0, data_source_0=DATA_SOURCE_IQ_WAKEUP
                )
            ),
            actual=_without_exu_sources(
                event0.payload() if actual_port0 == 0 else {}
            ),
        )
        ut_check(
            "M-PAYLOAD-1",
            expected=_without_exu_sources(
                expected_port1_payload(
                    tx1, data_source_1=DATA_SOURCE_IQ_WAKEUP
                )
            ),
            actual=_without_exu_sources(
                event1.payload() if actual_port1 == 1 else {}
            ),
        )
        env.coverage.sample_issue(
            eligible_port=0,
            mutex_ok=actual_port0 == 0 and actual_port1 == 1,
            payload_port=0,
        )
        env.coverage.sample_issue(
            eligible_port=1,
            mutex_ok=actual_port0 == 0 and actual_port1 == 1,
            payload_port=1,
        )
        env.coverage.sample_source_wakeup(0)
        env.coverage.sample_source_wakeup(1)

        await env.idle(1)
        await env.drive_response(port=0, final_success=True)
        await env.drive_response(port=1, final_success=True)
        await env.idle(3)
        ut_check(
            "M-WAKEUP-IN-MISS",
            expected={"deq_count": 2},
            actual={"deq_count": len(env.deq_events)},
        )
