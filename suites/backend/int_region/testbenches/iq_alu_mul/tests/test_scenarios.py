"""Functional scenarios for IssueQueueAluMul on the real generated RTL."""

import pytest

from suites.backend.int_region.testbenches.iq_alu_mul.checker import check_response_fields, check_sequence
from suites.backend.int_region.testbenches.iq_alu_mul.model import IssueQueueModel
from suites.backend.int_region.testbenches.iq_alu_mul.transactions import IssueRequest


def _request(
    uid: int,
    *,
    kind: int = 0,
    source_route: int = 2,
    wake_pdest: int | None = None,
    **overrides,
) -> IssueRequest:
    if wake_pdest is None:
        if source_route == 0:
            src_type_0, psrc_0 = 1, 0
        elif source_route == 1:
            src_type_0, psrc_0 = 0, 0
        else:
            src_type_0, psrc_0 = 1, 1
        src_state_0 = 1
    else:
        src_type_0, psrc_0, src_state_0 = 1, wake_pdest, 0

    defaults = dict(
        uid=uid,
        kind=kind,
        fu_op_type=(0x100 + uid * 7 + kind) & 0xFFF,
        imm=(0x10000000 + uid * 0x101) & 0xFFFFFFFF,
        sel_imm=(uid & 0xF),
        rob_value=uid & 0xFF,
        chanel_idx=(uid & 0x7),
        psrc_0=psrc_0,
        psrc_1=2,
        pdest=(uid + 0x20) & 0xFF,
        src_type_0=src_type_0,
        src_type_1=0,
        src_state_0=src_state_0,
        src_state_1=1,
    )
    defaults.update(overrides)
    return IssueRequest(**defaults)


@pytest.mark.scenario("S-ENQ-ACCEPT")
async def test_enqueue_accept_handshake(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        await env.reset()
        request = _request(1, kind=0, imm=0x12345678)
        accepted = await env.offer(0, request)
        response = await env.receive(timeout_cycles=6)

        ut_check(
            "M-ENQ-ACCEPT",
            expected={"accepted": True, "response_uid": 1},
            actual={
                "accepted": accepted.accepted_on(0),
                "response_uid": response.uid,
            },
        )
        env.sample_coverage(
            "enq_handshake",
            {"result": 0},
            metadata={"uid": request.uid, "cycle": accepted.cycle},
        )
        await env.response(final_success=1)
        await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-ENQ-ACCEPT", "S-ENQ-PAYLOAD")
async def test_enqueue_port1_accept_and_payload(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        await env.reset()
        request = _request(
            2,
            kind=1,
            imm=0x5A5A5A5A,
            sel_imm=0xB,
            psrc_0=0x19,
            psrc_1=0x2A,
            pdest=0x73,
        )
        accepted = await env.offer(1, request)
        response = await env.receive(timeout_cycles=6)
        expected = IssueQueueModel.expected_issue_fields(request)

        ut_check(
            "M-ENQ-ACCEPT",
            expected={"accepted": True, "response_uid": request.uid},
            actual={
                "accepted": accepted.accepted_on(1),
                "response_uid": response.uid,
            },
        )
        check_response_fields(ut_check, "M-ENQ-PAYLOAD", expected, response)
        env.sample_coverage(
            "enq_handshake",
            {"result": 0},
            metadata={
                "uid": request.uid,
                "port": 1,
                "cycle": accepted.cycle,
            },
        )
        env.sample_coverage(
            "enq_payload",
            {"kind": request.kind, "source_route": request.source_route},
            metadata={"uid": request.uid, "port": 1},
        )
        await env.response(final_success=1)
        await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-WAKEUP-MATCH")
async def test_iq_wakeup_after_slot_migration(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        results = {}
        expected = {}
        placements = ("complex", "simple", "enqueue")
        for placement_index, placement in enumerate(placements):
            for kind in (0, 1):
                for source_index in (0, 1):
                    await env.reset()
                    key = f"{placement}_{'mul' if kind else 'alu'}_src{source_index}"
                    target_uid = 110 + placement_index * 4 + kind * 2 + source_index
                    expected[key] = {
                        "blocked_initial": True,
                        "held_after_wake": True,
                        "issued_uid": target_uid,
                        "wakeup_output": True,
                    }
                    target_pdest = (
                        0x50
                        + placement_index * 0x10
                        + kind * 0x08
                        + source_index
                    )
                    source_states = [1, 1]
                    source_states[source_index] = 0
                    psrc = [1, 2]
                    psrc[source_index] = target_pdest
                    target = _request(
                        target_uid,
                        kind=kind,
                        rob_value=target_uid,
                        psrc_0=psrc[0],
                        psrc_1=psrc[1],
                        src_type_0=1,
                        src_type_1=1,
                        src_state_0=source_states[0],
                        src_state_1=source_states[1],
                    )

                    next_uid = (
                        130
                        + placement_index * 30
                        + kind * 10
                        + source_index * 4
                    )

                    def filler(index: int):
                        return _request(
                            next_uid + index,
                            kind=kind,
                            wake_pdest=0xA0 + (index & 0x3F),
                        )

                    if placement == "complex":
                        staged = [target, *(filler(offset) for offset in range(3))]
                    elif placement == "simple":
                        # The complex partition accepts first. Twelve blocked
                        # fillers plus one tail move the target into simple.
                        staged = [
                            *(filler(offset) for offset in range(12)),
                            target,
                            filler(12),
                        ]
                    else:
                        staged = [*(filler(offset) for offset in range(3)), target]

                    for request in staged:
                        await env.offer(
                            0,
                            request,
                            busy_table_read=0b101,
                        )
                    await env.run_idle(2, busy_table_read=0b101)
                    blocked_initial = len(env.responses) == 0

                    response_start = len(env.responses)
                    await env.wakeup_iq(
                        0,
                        pdest=target_pdest,
                        rf_wen=1,
                        rc_dest=(0x14 + placement_index * 5 + source_index),
                        is0_lat=1,
                        busy_table_read=0b101,
                    )
                    hold = await env.idle_cycle(busy_table_read=0b101)
                    held_after_wake = (
                        len(env.responses) == response_start and not hold.deq_valid
                    )

                    await env.idle_cycle(busy_table_read=0)
                    response = await env.receive(
                        start_index=response_start,
                        timeout_cycles=8,
                    )
                    await env.run_idle(3)
                    wakeup_output = any(
                        wake.pdest == target.effective_pdest
                        and wake.rf_wen == target.rf_wen
                        for wake in env.wakeups
                    )
                    results[key] = {
                        "blocked_initial": blocked_initial,
                        "held_after_wake": held_after_wake,
                        "issued_uid": (
                            response.uid
                            if response.uid == target.uid
                            else None
                        ),
                        "wakeup_output": wakeup_output,
                    }

        ut_check("M-WAKEUP-MATCH", expected=expected, actual=results)
        for key in results:
            env.sample_coverage(
                "wakeup",
                {"source": 1, "result": 0},
                metadata={"control": "iq_after_migration", "case": key},
            )


@pytest.mark.scenario("S-WAKEUP-MATCH")
async def test_delayed_wakeup_in_enqueue_slot(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        results = {}
        expected = {}
        cases = (
            ("wb", 0),
            ("wb", 1),
            ("iq", 0),
            ("iq", 1),
        )
        for case_index, (wakeup_kind, source_index) in enumerate(cases):
            await env.reset()
            key = f"delayed_{wakeup_kind}_src{source_index}"
            target_uid = 140 + case_index
            target_pdest = 0x60 + case_index
            source_states = [1, 1]
            source_states[source_index] = 0
            psrc = [1, 2]
            psrc[source_index] = target_pdest
            target = _request(
                target_uid,
                kind=case_index & 1,
                rob_value=target_uid,
                psrc_0=psrc[0],
                psrc_1=psrc[1],
                src_type_0=1,
                src_type_1=1,
                src_state_0=source_states[0],
                src_state_1=source_states[1],
            )
            expected[key] = {
                "issued_uid": target_uid,
                "wakeup_output": True,
            }

            # The delayed input is consumed only in the cycle immediately after
            # acceptance while the entry is still in the enqueue slot.
            response_start = len(env.responses)
            await env.offer(0, target)
            if wakeup_kind == "wb":
                await env.wakeup_wb_delayed(
                    pdest=target_pdest,
                    rf_wen=1,
                )
            else:
                await env.wakeup_iq_delayed(
                    0,
                    pdest=target_pdest,
                    rf_wen=1,
                    rc_dest=0x20 + case_index,
                    is0_lat=1,
                )
            response = await env.receive(
                start_index=response_start,
                timeout_cycles=8,
            )
            await env.run_idle(3)
            results[key] = {
                "issued_uid": (
                    response.uid if response.uid == target.uid else None
                ),
                "wakeup_output": any(
                    wake.pdest == target.effective_pdest
                    and wake.rf_wen == target.rf_wen
                    for wake in env.wakeups
                ),
            }

        ut_check("M-WAKEUP-MATCH", expected=expected, actual=results)
        for key in results:
            env.sample_coverage(
                "wakeup",
                {"source": 1 if key.startswith("delayed_iq") else 0, "result": 0},
                metadata={"control": "delayed_wakeup", "case": key},
            )


@pytest.mark.scenario("S-ENQ-ACCEPT", "S-DEQ-LATENCY")
async def test_quiescent_payload_and_control_toggle_sweep(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        payload_results = {}
        patterns = (0x00000000, 0xFFFFFFFF, 0x55555555, 0xAAAAAAAA)
        for index, pattern in enumerate(patterns):
            await env.reset()
            port = index & 1
            accepted_all = True
            for slot in range(18):
                request = IssueRequest(
                    uid=0x20 + index * 18 + slot,
                    kind=index & 1,
                    fu_op_type=pattern & 0xFFF,
                    rf_wen=(pattern >> 2) & 1,
                    sel_imm=pattern & 0xF,
                    imm=pattern,
                    rob_flag=(pattern >> 3) & 1,
                    rob_value=pattern & 0xFF,
                    rob_is_former=(pattern >> 4) & 1,
                    chanel_idx=pattern & 0x7,
                    psrc_0=pattern & 0xFF,
                    psrc_1=(pattern >> 8) & 0xFF,
                    pdest=(pattern >> 16) & 0xFF,
                    src_type_0=(pattern >> 5) & 1,
                    src_type_1=(pattern >> 6) & 1,
                    src_state_0=0,
                    src_state_1=0,
                    src_load_dependency_0=(
                        (pattern >> 0) & 0x3,
                        (pattern >> 2) & 0x3,
                        (pattern >> 4) & 0x3,
                    ),
                    src_load_dependency_1=(
                        (pattern >> 6) & 0x3,
                        (pattern >> 8) & 0x3,
                        (pattern >> 10) & 0x3,
                    ),
                    use_reg_cache_0=(pattern >> 7) & 1,
                    use_reg_cache_1=(pattern >> 9) & 1,
                    reg_cache_idx_0=(pattern >> 12) & 0x3F,
                    reg_cache_idx_1=(pattern >> 18) & 0x3F,
                )
                accepted = await env.offer(port, request)
                accepted_all = accepted_all and accepted.accepted_on(port)
            window = await env.run_idle(1)
            payload_results[f"pattern_{index}"] = {
                "accepted": accepted_all,
                "blocked": len(env.responses) == 0
                and not any(obs.deq_valid for obs in window),
            }
        ut_check(
            "M-ENQ-ACCEPT",
            expected={
                key: {"accepted": True, "blocked": True}
                for key in payload_results
            },
            actual=payload_results,
        )

        await env.reset()
        control_window = []
        for source in range(9):
            control_window.append(
                await env.wakeup_iq(
                    source,
                    pdest=0x00 if source & 1 else 0xFF,
                    rf_wen=1,
                    rc_dest=0x3F if source & 1 else 0x00,
                    load_dependency=(0x3, 0x0, 0x3),
                    is0_lat=source & 1,
                )
            )
            control_window.append(
                await env.wakeup_iq_delayed(
                    source,
                    pdest=0xFF if source & 1 else 0x00,
                    rf_wen=1,
                    rc_dest=0x00 if source & 1 else 0x3F,
                    load_dependency=(0x0, 0x3, 0x0),
                    is0_lat=(source + 1) & 1,
                )
            )
        control_window.append(
            await env.wakeup_wb(pdest=0xFF, rf_wen=1)
        )
        control_window.append(
            await env.wakeup_wb_delayed(pdest=0x00, rf_wen=0)
        )
        for value in range(8):
            control_window.append(
                await env.idle_cycle(busy_table_read=value)
            )
        for og_index in (0, 2, 4, 6, 7, 8):
            control_window.append(
                await env.cancel(og0_index=og_index)
            )
        for ld_lane in (0, 1, 2):
            control_window.append(
                await env.cancel(ld_lane=ld_lane)
            )
        control_window.append(
            await env.response(failed=1, fu_type=1 << 6)
        )
        control_window.append(
            await env.response(failed=1, fu_type=1 << 7)
        )
        control_window.append(
            await env.response(final_success=1)
        )
        empty_no_output = (
            len(env.responses) == 0
            and not any(obs.deq_valid for obs in control_window)
        )
        ut_check(
            "M-DEQ-LATENCY",
            expected={"empty_no_output": True},
            actual={"empty_no_output": empty_no_output},
        )
        await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-WAKEUP-MATCH")
async def test_iq_wakeup_source_sweep(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        results = {}
        expected = {}
        for source in range(9):
            await env.reset()
            uid = 160 + source
            pdest = 0x40 + source
            request = _request(
                uid,
                kind=source & 1,
                rob_value=uid,
                wake_pdest=pdest,
            )
            response_start = len(env.responses)
            await env.offer(0, request)
            await env.run_idle(2)
            await env.wakeup_iq(
                source,
                pdest=pdest,
                rf_wen=1,
                rc_dest=(source * 7) & 0x3F,
                is0_lat=source & 1,
            )
            response = await env.receive(
                start_index=response_start,
                timeout_cycles=8,
            )
            await env.run_idle(3)
            key = f"source_{source}"
            expected[key] = {
                "issued_uid": uid,
                "wakeup_output": True,
            }
            results[key] = {
                "issued_uid": response.uid if response.uid == uid else None,
                "wakeup_output": any(
                    wake.pdest == request.effective_pdest
                    and wake.rf_wen == request.rf_wen
                    for wake in env.wakeups
                ),
            }
        ut_check("M-WAKEUP-MATCH", expected=expected, actual=results)


@pytest.mark.scenario("S-ENQ-REJECT")
async def test_enqueue_reject_flush_or_not_ready(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        await env.reset()
        flush_request = _request(2, kind=0, imm=0x2222)
        rejected = await env.offer_with_flush(
            0, flush_request, rob_value=0x80, level=0
        )
        await env.run_idle(3)
        flush_blocked = not rejected.accepted_on(0)
        flush_no_ghost = len(env.responses) == 0

        # Fill until the shared ready drops, then offer one more entry in the
        # same cycle. The rejected offer must not enter the queue or emit.
        await env.reset()
        accepted_uids: list[int] = []
        not_ready_observation = None
        not_ready_request = None
        for uid in range(200, 225):
            candidate = _request(uid, kind=0, wake_pdest=0x90)
            observation = await env.offer_once(0, candidate)
            if observation.accepted_on(0):
                accepted_uids.append(uid)
                continue
            if observation.pre["enqReady"] == 0:
                not_ready_observation = observation
                not_ready_request = candidate
                break
            raise AssertionError(
                f"offer uid={uid} was neither accepted nor backpressured"
            )
        if not_ready_observation is None:
            raise AssertionError("ready never dropped while filling the queue")

        not_ready_blocked = not not_ready_observation.accepted_on(0)
        await env.run_idle(2)
        not_ready_no_ghost = len(env.responses) == 0

        env.cancel_tracking(accepted_uids)
        await env.flush(rob_value=0, flag=0, level=0, is_former=0)
        await env.run_idle(2)
        ready_resumed = env.observe_ready() == 1

        control = _request(35, kind=0, source_route=2)
        accepted = await env.offer(0, control)
        response = await env.receive(timeout_cycles=6)
        positive_control = (
            accepted.accepted_on(0)
            and response.uid == control.uid
            and ready_resumed
        )

        if flush_blocked:
            env.sample_coverage(
                "enq_handshake",
                {"result": 1},
                metadata={"uid": flush_request.uid, "cycle": rejected.cycle},
            )
        if not_ready_blocked:
            env.sample_coverage(
                "enq_handshake",
                {"result": 2},
                metadata={
                    "uid": not_ready_request.uid,
                    "cycle": not_ready_observation.cycle,
                    "ready": not_ready_observation.pre["enqReady"],
                    "accepted_count": len(accepted_uids),
                },
            )
        if accepted.accepted_on(0):
            env.sample_coverage(
                "enq_handshake",
                {"result": 0},
                metadata={"uid": control.uid, "cycle": accepted.cycle},
            )

        ut_check(
            "M-ENQ-REJECT",
            expected={
                "flush_blocked": True,
                "flush_no_ghost": True,
                "not_ready_blocked": True,
                "not_ready_no_ghost": True,
                "ready_resumed": True,
                "positive_control": True,
            },
            actual={
                "flush_blocked": flush_blocked,
                "flush_no_ghost": flush_no_ghost,
                "not_ready_blocked": not_ready_blocked,
                "not_ready_no_ghost": not_ready_no_ghost,
                "ready_resumed": ready_resumed,
                "positive_control": positive_control,
            },
        )
        await env.response(final_success=1)
        await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-ENQ-PAYLOAD")
async def test_enqueue_payload_roundtrip(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        for index, (kind, route) in enumerate(
            (kind, route) for kind in (0, 1) for route in (0, 1, 2)
        ):
            await env.reset()
            request = _request(
                10 + index,
                kind=kind,
                source_route=route,
                fu_op_type=(0x300 + index) & 0xFFF,
                imm=(0xA0000000 + index * 0x111) & 0xFFFFFFFF,
                sel_imm=index & 0xF,
                chanel_idx=index & 0x7,
                rob_value=(0x40 + index) & 0xFF,
                pdest=(0x60 + index) & 0xFF,
            )
            accepted, response = await env.submit_and_receive(0, request)
            expected = IssueQueueModel.expected_issue_fields(request)
            check_response_fields(ut_check, "M-ENQ-PAYLOAD", expected, response)

            metadata = {
                "uid": request.uid,
                "kind": kind,
                "route": route,
                "cycle": accepted.cycle,
            }
            env.sample_coverage(
                "enq_payload",
                {"kind": kind, "source_route": route},
                metadata=metadata,
            )
            env.sample_coverage(
                "enq_handshake", {"result": 0}, metadata=metadata
            )
            await env.response(final_success=1)
            await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-ENQ-CAPACITY")
async def test_enqueue_capacity_backpressure_and_resume(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        await env.reset()
        accepted_uids: list[int] = []
        backpressure_cycle: int | None = None
        for uid in range(1, 26):
            request = _request(uid, kind=0, wake_pdest=0x90)
            observation = await env.offer_once(0, request)
            if observation.accepted_on(0):
                accepted_uids.append(uid)
                continue
            if observation.pre["enqReady"] == 0:
                backpressure_cycle = observation.cycle
                break
            raise AssertionError(
                f"offer uid={uid} was neither accepted nor backpressured"
            )

        await env.run_idle(2)
        no_issue_while_unready = len(env.responses) == 0

        # Independent ROB model: entries with rob_value > 0 are younger than
        # flush pointer 0 and are cancelled by the flush.
        env.cancel_tracking(accepted_uids)
        await env.flush(rob_value=0, flag=0, level=0, is_former=0)
        await env.run_idle(2)
        ready_after_flush = env.observe_ready() == 1

        new_request = _request(100, kind=1, source_route=2)
        accepted_new, response = await env.submit_and_receive(
            0, new_request, timeout_cycles=10
        )
        resumed = accepted_new.accepted_on(0) and response.uid == 100

        ut_check(
            "M-ENQ-CAPACITY",
            expected={
                "backpressure": True,
                "no_issue_while_unready": True,
                "ready_resumed": True,
                "new_uid": 100,
            },
            actual={
                "backpressure": backpressure_cycle is not None,
                "no_issue_while_unready": no_issue_while_unready,
                "ready_resumed": ready_after_flush,
                "new_uid": response.uid if resumed else None,
            },
        )
        metadata = {
            "accepted_count": len(accepted_uids),
            "backpressure_cycle": backpressure_cycle,
        }
        env.sample_coverage(
            "enq_capacity", {"state": 0}, metadata=metadata
        )
        env.sample_coverage(
            "enq_capacity", {"state": 1}, metadata=metadata
        )
        await env.response(final_success=1)
        await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-SRC-READY")
async def test_source_ready_wait_and_release(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        await env.reset()
        request = _request(20, kind=0, wake_pdest=0x33)
        accepted = await env.offer(0, request)
        wait_observations = await env.run_idle(3)
        blocked_while_unready = (
            len(env.responses) == 0
            and not any(obs.deq_valid for obs in wait_observations)
        )

        response_start = len(env.responses)
        wake = await env.wakeup_wb(pdest=0x33, rf_wen=1)
        response = await env.receive(
            start_index=response_start, timeout_cycles=6
        )

        ut_check(
            "M-SRC-READY",
            expected={"blocked": True, "released_uid": 20},
            actual={
                "blocked": blocked_while_unready,
                "released_uid": response.uid,
            },
        )
        metadata = {
            "uid": request.uid,
            "accepted_cycle": accepted.cycle,
            "wake_cycle": wake.cycle,
        }
        env.sample_coverage("src_ready", {"phase": 0}, metadata=metadata)
        env.sample_coverage("src_ready", {"phase": 1}, metadata=metadata)
        await env.response(final_success=1)
        await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-WAKEUP-MATCH")
async def test_wakeup_match_wb_and_iq(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        results = {}
        for label, source_kind, pdest in (
            ("wb", "wb", 0x41),
            ("iq", "iq", 0x42),
        ):
            await env.reset()
            request = _request(
                30 + (source_kind == "iq"),
                kind=0,
                wake_pdest=pdest,
            )
            await env.offer(0, request)
            await env.run_idle(2)
            response_start = len(env.responses)
            if source_kind == "wb":
                await env.wakeup_wb(pdest=pdest, rf_wen=1)
            else:
                await env.wakeup_iq(
                    0, pdest=pdest, rf_wen=1, rc_dest=0, is0_lat=1
                )
            response = await env.receive(
                start_index=response_start, timeout_cycles=6
            )
            await env.run_idle(3)
            wakeup_seen = any(
                wake.pdest == request.effective_pdest and wake.rf_wen == 1
                for wake in env.wakeups
            )
            results[label] = {
                "issue": response.uid == request.uid,
                "wakeup": wakeup_seen,
                "wakeup_pdests": [wake.pdest for wake in env.wakeups],
            }
            await env.response(final_success=1)
            await env.finish(observe_cycles=1)

        ut_check(
            "M-WAKEUP-MATCH",
            expected={
                "wb": {
                    "issue": True,
                    "wakeup": True,
                    "wakeup_pdests": [0x3E],
                },
                "iq": {
                    "issue": True,
                    "wakeup": True,
                    "wakeup_pdests": [0x3F],
                },
            },
            actual={"wb": results["wb"], "iq": results["iq"]},
        )
        env.sample_coverage(
            "wakeup",
            {"source": 0, "result": 0},
            metadata={"control": "wb_match"},
        )
        env.sample_coverage(
            "wakeup",
            {"source": 1, "result": 0},
            metadata={"control": "iq_match"},
        )


@pytest.mark.scenario("S-WAKEUP-REJECT")
async def test_wakeup_reject_mismatch_and_cancel(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        blocked = {}
        for name, pdest, rf_wen, kind in (
            ("mismatch", 0x56, 1, "wb"),
            ("rfwen0", 0x55, 0, "wb"),
            ("cancel", 0x55, 1, "iq"),
        ):
            await env.reset()
            request = _request(
                31 + len(blocked), kind=0, wake_pdest=0x55
            )
            await env.offer(0, request)
            if kind == "wb":
                await env.wakeup_wb(pdest=pdest, rf_wen=rf_wen)
            else:
                await env.wakeup_iq(
                    0,
                    pdest=pdest,
                    rf_wen=rf_wen,
                    rc_dest=0,
                    is0_lat=1,
                    cancelled=True,
                    og0_cancel_index=0,
                )
            rejected_window = await env.run_idle(3)
            blocked[name] = (
                len(env.responses) == 0
                and not any(obs.deq_valid for obs in rejected_window)
            )

        # Fresh queue positive control so a rejection failure cannot be hidden.
        await env.reset()
        control = _request(35, kind=0, wake_pdest=0x57)
        await env.offer(0, control)
        await env.run_idle(2)
        response_start = len(env.responses)
        await env.wakeup_wb(pdest=0x57, rf_wen=1)
        response = await env.receive(
            start_index=response_start, timeout_cycles=6
        )

        # Record the WB rejection case before the assertion. The canceled
        # wakeup rejection bin is sampled from the legal ldCancel control in
        # S-CANCEL; this node preserves the failing og0Cancel outcome below.
        if blocked["mismatch"] or blocked["rfwen0"]:
            env.sample_coverage(
                "wakeup",
                {"result": 1, "source": 0},
                metadata={
                    "control": "wb_reject",
                    "mismatch": blocked["mismatch"],
                    "rfwen0": blocked["rfwen0"],
                },
            )

        ut_check(
            "M-WAKEUP-REJECT",
            expected={
                "mismatch": True,
                "rfwen0": True,
                "cancel": True,
                "positive_uid": 35,
            },
            actual={
                **blocked,
                "positive_uid": response.uid,
            },
        )
        await env.response(final_success=1)
        await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-AGE-SELECT")
async def test_age_select_priority_and_fifo(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        await env.reset()
        # One-port staging fills 12 complex, 6 simple, then 1 enqueue slot.
        # All entries start unready, so no selection occurs during staging.
        requests = [
            _request(60 + idx, kind=0, wake_pdest=0x66)
            for idx in range(19)
        ]
        for request in requests:
            await env.offer(0, request)
        await env.run_idle(2)

        # Hold all ALU candidates with the busy-table read mask while a
        # matching wakeup makes every staged entry ready. This avoids letting
        # same-cycle wakeup bypass differences change the candidate set.
        await env.wakeup_wb(pdest=0x66, rf_wen=1, busy_table_read=1)
        await env.run_idle(2, busy_table_read=1)
        held = len(env.responses) == 0

        response_start = len(env.responses)
        # Release the mask and issue every entry once without sending final
        # success, so occupied complex/simple slots do not migrate and blur
        # the category boundary under test.
        await env.idle_cycle(busy_table_read=0)
        observed_uids = []
        for index in range(len(requests)):
            response = await env.receive(
                start_index=response_start + index, timeout_cycles=12
            )
            observed_uids.append(response.uid)

        expected_uids = [request.uid for request in requests]
        check_sequence(ut_check, "M-AGE-SELECT", expected_uids, observed_uids)
        ut_check(
            "M-AGE-SELECT",
            expected={"held": True, "count": len(requests)},
            actual={"held": held, "count": len(env.responses)},
        )

        metadata = {"uids": expected_uids}
        if observed_uids[:1] == expected_uids[:1]:
            env.sample_coverage(
                "age_select", {"choice": 0}, metadata=metadata
            )
        if observed_uids[:12] == expected_uids[:12]:
            env.sample_coverage(
                "age_select", {"choice": 3}, metadata=metadata
            )
        if observed_uids[12:13] == expected_uids[12:13]:
            env.sample_coverage(
                "age_select", {"choice": 1}, metadata=metadata
            )
        if observed_uids[18:19] == expected_uids[18:19]:
            env.sample_coverage(
                "age_select", {"choice": 2}, metadata=metadata
            )

        await env.reset()
        await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-DEQ-LATENCY")
async def test_deq_latency_empty_ready_and_unready(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        await env.reset()
        idle_window = await env.run_idle(2)
        idle_suppressed = not any(obs.deq_valid for obs in idle_window)

        unready_request = _request(70, kind=0, wake_pdest=0x77)
        await env.offer(0, unready_request)
        unready_window = await env.run_idle(2)
        unready_suppressed = not any(
            obs.deq_valid for obs in unready_window
        )

        ready_request = _request(71, kind=0, source_route=2)
        accepted = await env.offer(0, ready_request, busy_table_read=1)
        held_window = await env.run_idle(4, busy_table_read=1)
        held_by_busy_table = not any(obs.deq_valid for obs in held_window)

        response_start = len(env.responses)
        # The release step itself is the selection cycle: busy_table_read is
        # driven low before the rising edge, and deqDelay_0 is registered at
        # that edge. A correct result therefore appears on the release step
        # itself (zero additional cycles after the release observation).
        release = await env.idle_cycle(busy_table_read=0)
        cycles_after_release = 0
        while not release.deq_valid and cycles_after_release < 3:
            release = await env.idle_cycle(busy_table_read=0)
            cycles_after_release += 1
        release_issued = (
            release.deq_valid and len(env.responses) > response_start
        )
        response = env.responses[response_start] if release_issued else None

        metadata = {
            "accepted_cycle": accepted.cycle,
            "release_cycle": release.cycle,
            "response_cycle": response.cycle if response is not None else None,
        }
        if idle_suppressed:
            env.sample_coverage("deq_latency", {"phase": 0}, metadata=metadata)
        if unready_suppressed:
            env.sample_coverage("deq_latency", {"phase": 2}, metadata=metadata)
        if release_issued and cycles_after_release == 0:
            env.sample_coverage("deq_latency", {"phase": 1}, metadata=metadata)

        ut_check(
            "M-DEQ-LATENCY",
            expected={
                "idle_suppressed": True,
                "unready_suppressed": True,
                "held_by_busy_table": True,
                "cycles_after_release": 0,
                "released_uid": 71,
            },
            actual={
                "idle_suppressed": idle_suppressed,
                "unready_suppressed": unready_suppressed,
                "held_by_busy_table": held_by_busy_table,
                "cycles_after_release": cycles_after_release,
                "released_uid": response.uid if response is not None else None,
            },
        )
        if response is not None:
            await env.response(final_success=1)
        await env.finish(observe_cycles=2, expected_outstanding={70})


@pytest.mark.scenario("S-BUSY-TABLE")
async def test_busy_table_lifecycle_and_issue_gating(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        await env.reset()
        mul_request = _request(80, kind=1, source_route=2)
        await env.offer(0, mul_request)
        mul_response = await env.receive(timeout_cycles=6)
        mul_busy_nonzero = any(
            value != 0
            for cycle, value in env.busy_table_history
            if cycle >= mul_response.cycle - 1
        )
        failed = await env.response(failed=1, fu_type=mul_request.fu_type)
        fail_clear = failed.post["busyTableWrite"] == 0
        await env.idle_cycle()
        await env.response(final_success=1)
        await env.run_idle(3)
        success_clear = env.observe_busy_table_write() == 0

        await env.reset()
        alu_request = _request(81, kind=0, source_route=2)
        await env.offer(0, alu_request)
        alu_response = await env.receive(timeout_cycles=6)
        await env.response(final_success=1)
        await env.run_idle(2)
        alu_completed = (
            alu_response.uid == 81
            and env.observe_busy_table_write() == 0
        )

        # Sample the formal busy-table cases before the assertion so a real
        # failure does not suppress the exercised-case coverage.
        if alu_completed:
            env.sample_coverage("busy_table", {"case": 0}, metadata={"uid": 81})
        if mul_response.uid == 80:
            env.sample_coverage(
                "busy_table",
                {"case": 1},
                metadata={
                    "uid": 80,
                    "busy_nonzero": mul_busy_nonzero,
                },
            )
        env.sample_coverage(
            "busy_table",
            {"case": 2},
            metadata={
                "uid": 80,
                "failed": failed.inputs["og0_failed"],
                "fu_type": failed.inputs["og0_fuType"],
                "expected_busy_table": 0,
                "observed_busy_table": failed.post["busyTableWrite"],
            },
        )
        if success_clear:
            env.sample_coverage(
                "busy_table", {"case": 3}, metadata={"uid": mul_request.uid}
            )

        ut_check(
            "M-BUSY-TABLE",
            expected={
                "mul_busy_nonzero": True,
                "fail_clear": True,
                "success_clear": True,
                "alu_completed": True,
                "failed_busy_table": 0,
                "failed_deq_valid": False,
                "failed_input_fu_type": mul_request.fu_type,
                "failed_input_failed": 1,
            },
            actual={
                "mul_busy_nonzero": mul_busy_nonzero,
                "fail_clear": fail_clear,
                "success_clear": success_clear,
                "alu_completed": alu_completed,
                "failed_busy_table": failed.post["busyTableWrite"],
                "failed_deq_valid": bool(failed.post["deq_valid"]),
                "failed_input_fu_type": failed.inputs["og0_fuType"],
                "failed_input_failed": failed.inputs["og0_failed"],
            },
        )
        await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-BUSY-TABLE")
async def test_busy_table_mul_gating_candidate(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        await env.reset()
        mul_a = _request(80, kind=1, source_route=2)
        mul_b = _request(81, kind=1, source_route=2)
        step_a = await env.offer(0, mul_a)
        step_b = await env.offer(0, mul_b)
        idle_steps = await env.run_idle(6)
        steps = [step_a, step_b, *idle_steps]
        step_by_cycle = {step.cycle: step for step in steps}
        responses = list(env.responses)
        resp_a = next((item for item in responses if item.uid == 80), None)
        resp_b = next((item for item in responses if item.uid == 81), None)
        step_resp_a = (
            step_by_cycle.get(resp_a.cycle) if resp_a is not None else None
        )
        step_resp_b = (
            step_by_cycle.get(resp_b.cycle) if resp_b is not None else None
        )
        busy_after_a = (
            step_resp_a.post["busyTableWrite"] if step_resp_a is not None else None
        )
        busy_before_b = (
            step_resp_b.pre["busyTableWrite"] if step_resp_b is not None else None
        )

        ut_check(
            "M-BUSY-TABLE",
            expected={
                "mul_a_issued": True,
                "mul_b_issued": True,
                "mul_a_busy_nonzero": True,
                "mul_b_issued_while_busy": False,
                "mul_b_pre_busy": 0,
            },
            actual={
                "mul_a_issued": resp_a is not None,
                "mul_b_issued": resp_b is not None,
                "mul_a_busy_nonzero": bool(busy_after_a),
                "mul_b_issued_while_busy": bool(busy_before_b),
                "mul_b_pre_busy": busy_before_b,
            },
        )
        await env.finish(observe_cycles=2, expected_outstanding={80, 81})


@pytest.mark.scenario("S-RESPONSE-LIFECYCLE")
async def test_response_hold_fail_retry_success_clear(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        results = {}
        for kind in (0, 1):
            await env.reset()
            request = _request(82 + kind, kind=kind, source_route=2)
            await env.offer(0, request)
            first = await env.receive(timeout_cycles=6)

            await env.run_idle(2)
            held = len(env.responses) == 1

            retry_start = len(env.responses)
            await env.response(failed=1, fu_type=request.fu_type)
            await env.run_idle(6)
            retry_response = (
                env.responses[retry_start]
                if len(env.responses) > retry_start
                else None
            )
            retried = (
                retry_response is not None
                and retry_response.uid == request.uid
                and retry_response.cycle > first.cycle
            )

            await env.response(final_success=1)
            tail = await env.run_idle(3)
            cleared = not any(obs.deq_valid for obs in tail)

            results[kind] = {
                "uid": request.uid,
                "held": held,
                "retried": retried,
                "retry_uid": retry_response.uid if retry_response else None,
                "cleared": cleared,
            }
            metadata = {"uid": request.uid, "kind": kind}
            if held:
                env.sample_coverage(
                    "response_lifecycle", {"phase": 0}, metadata=metadata
                )
            # Record that the failure-retry case was exercised even when the
            # DUT does not retry; the assertion below preserves the FAIL.
            env.sample_coverage(
                "response_lifecycle",
                {"phase": 1},
                metadata={
                    **metadata,
                    "retried": retried,
                    "retry_uid": retry_response.uid
                    if retry_response is not None
                    else None,
                },
            )
            if cleared:
                env.sample_coverage(
                    "response_lifecycle", {"phase": 2}, metadata=metadata
                )

        ut_check(
            "M-RESP-HOLD",
            expected={0: True, 1: True},
            actual={kind: results[kind]["held"] for kind in (0, 1)},
        )
        ut_check(
            "M-RESP-SUCCESS-CLEAR",
            expected={0: True, 1: True},
            actual={kind: results[kind]["cleared"] for kind in (0, 1)},
        )
        ut_check(
            "M-RESP-FAIL-RETRY",
            expected={0: 82, 1: 83},
            actual={kind: results[kind]["retry_uid"] for kind in (0, 1)},
        )
        await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-FLUSH")
async def test_flush_removes_only_affected_rob_entries(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        await env.reset()
        requests = [
            _request(91 + idx, kind=idx & 1, wake_pdest=0x88)
            for idx in range(3)
        ]
        for request in requests:
            await env.offer(0, request)

        # ROB pointers 91 and 92 are older than flush point 92; pointer 93 is
        # younger and must be removed.
        env.cancel_tracking([93])
        await env.flush(rob_value=92, flag=0, level=0, is_former=0)
        await env.run_idle(2)
        response_start = len(env.responses)
        await env.wakeup_wb(pdest=0x88, rf_wen=1)
        for index in range(2):
            await env.receive(
                start_index=response_start + index, timeout_cycles=8
            )
            await env.response(final_success=1)
        await env.run_idle(2)
        observed_uids = [response.uid for response in env.responses]
        kept = observed_uids == [91, 92]
        removed = 93 not in observed_uids

        ut_check(
            "M-FLUSH-REMOVE",
            expected={"removed_93": True, "kept": [91, 92]},
            actual={"removed_93": removed, "kept": observed_uids},
        )
        env.sample_coverage(
            "flush_cancel", {"control": 0}, metadata={"flushed_uid": 93}
        )
        env.sample_coverage(
            "flush_cancel", {"control": 1}, metadata={"kept_uids": kept and [91, 92]}
        )
        await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-CANCEL")
async def test_cancel_suppresses_matching_and_ignores_nonmatching(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        await env.reset()
        blocked_request = _request(94, kind=0, wake_pdest=0xA0)
        await env.offer(0, blocked_request)
        await env.wakeup_iq(
            0,
            pdest=0xA0,
            rf_wen=1,
            load_dependency=(2, 0, 0),
            is0_lat=1,
            cancelled=True,
            ld_cancel_lane=0,
        )
        blocked_window = await env.run_idle(3)
        matching_blocked = len(env.responses) == 0 and not any(
            obs.deq_valid for obs in blocked_window
        )

        await env.reset()
        allowed_request = _request(95, kind=0, wake_pdest=0xA1)
        await env.offer(0, allowed_request)
        response_start = len(env.responses)
        await env.wakeup_iq(
            0,
            pdest=0xA1,
            rf_wen=1,
            load_dependency=(2, 0, 0),
            is0_lat=1,
            ld_cancel_lane=1,
        )
        response = await env.receive(
            start_index=response_start, timeout_cycles=6
        )
        nonmatching_allowed = response.uid == allowed_request.uid

        if matching_blocked:
            env.sample_coverage(
                "wakeup",
                {"result": 2, "source": 1},
                metadata={
                    "control": "ld_cancel_suppressed",
                    "uid": blocked_request.uid,
                    "lane": 0,
                },
            )
            env.sample_coverage(
                "flush_cancel", {"control": 2}, metadata={"lane": 0}
            )
        if nonmatching_allowed:
            env.sample_coverage(
                "flush_cancel", {"control": 3}, metadata={"lane": 1}
            )

        ut_check(
            "M-CANCEL-SUPPRESS",
            expected={"matching_blocked": True, "nonmatching_uid": 95},
            actual={
                "matching_blocked": matching_blocked,
                "nonmatching_uid": response.uid,
            },
        )
        await env.response(final_success=1)
        await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-RESET")
async def test_reset_clears_inflight_and_accepts_new_identity(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        await env.reset()
        old_unready = _request(96, kind=0, wake_pdest=0xB0)
        old_ready = _request(97, kind=1, source_route=2)
        await env.offer(0, old_unready)
        await env.offer(0, old_ready)
        await env.receive(timeout_cycles=6)
        old_uids = {96, 97}

        await env.reset()
        old_window = await env.run_idle(3)
        old_cleared = len(env.responses) == 0 and not any(
            obs.deq_valid for obs in old_window
        )
        ready_resumed = env.observe_ready() == 1

        new_request = _request(98, kind=0, source_route=2)
        accepted, new_response = await env.submit_and_receive(0, new_request)
        new_issue = (
            accepted.accepted_on(0)
            and new_response.uid == 98
            and new_response.uid not in old_uids
        )

        ut_check(
            "M-RESET-CLEAR",
            expected={
                "old_cleared": True,
                "ready_resumed": True,
                "new_uid": 98,
            },
            actual={
                "old_cleared": old_cleared,
                "ready_resumed": ready_resumed,
                "new_uid": new_response.uid if new_issue else None,
            },
        )
        metadata = {"old_uids": sorted(old_uids), "new_uid": 98}
        env.sample_coverage("reset", {"phase": 0}, metadata=metadata)
        env.sample_coverage("reset", {"phase": 1}, metadata=metadata)
        env.sample_coverage("reset", {"phase": 2}, metadata=metadata)
        await env.response(final_success=1)
        await env.finish(observe_cycles=2)
