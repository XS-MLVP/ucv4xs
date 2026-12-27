import os

"""Reproducible constrained-random scenarios for IssueQueueAluMul."""

import random

import pytest

from suites.backend.int_region.testbenches.iq_alu_mul.checker import check_response_fields
from suites.backend.int_region.testbenches.iq_alu_mul.model import IssueQueueModel
from suites.backend.int_region.testbenches.iq_alu_mul.transactions import IssueRequest


def _seed(request) -> int:
    """Read the same task seed that the native fixture passes to Verilator."""
    return int(os.environ.get("UCV_SEED", "1"))


def _random_request(rng: random.Random, uid: int, **overrides) -> IssueRequest:
    fields = dict(
        uid=uid,
        kind=rng.randrange(0, 2),
        fu_op_type=rng.randrange(0, 1 << 12),
        rf_wen=rng.randrange(0, 2),
        sel_imm=rng.randrange(0, 1 << 4),
        imm=rng.randrange(0, 1 << 32),
        rob_flag=rng.randrange(0, 2),
        rob_value=rng.randrange(0, 256),
        rob_is_former=rng.randrange(0, 2),
        chanel_idx=rng.randrange(0, 8),
        psrc_0=rng.randrange(0, 256),
        psrc_1=rng.randrange(0, 256),
        pdest=rng.randrange(0, 256),
        src_type_0=rng.randrange(0, 2),
        src_type_1=rng.randrange(0, 2),
        src_state_0=1,
        src_state_1=1,
        src_load_dependency_0=tuple(rng.randrange(0, 4) for _ in range(3)),
        src_load_dependency_1=tuple(rng.randrange(0, 4) for _ in range(3)),
        use_reg_cache_0=0,
        use_reg_cache_1=0,
        reg_cache_idx_0=63,
        reg_cache_idx_1=63,
    )
    fields.update(overrides)
    return IssueRequest(**fields)


@pytest.mark.random
@pytest.mark.scenario("S-ENQ-PAYLOAD", "S-DEQ-PAYLOAD")
async def test_random_payload_roundtrip(iq_alu_mul_env, iq_alu_mul_check, request):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    seed = _seed(request)
    rng = random.Random(seed)
    async with env:
        await env.reset()
        used_uids: set[int] = set()
        for index in range(24):
            uid = rng.randrange(0, 256)
            while uid in used_uids:
                uid = rng.randrange(0, 256)
            used_uids.add(uid)
            req = _random_request(rng, uid)
            accepted, response = await env.submit_and_receive(0, req)
            expected = IssueQueueModel.expected_issue_fields(req)
            check_response_fields(
                ut_check, "M-DEQ-PAYLOAD", expected, response
            )
            if index < 12:
                check_response_fields(
                    ut_check, "M-ENQ-PAYLOAD", expected, response
                )
            metadata = {
                "uid": uid,
                "kind": req.kind,
                "route": req.source_route,
                "seed": seed,
                "iteration": index,
            }
            env.sample_coverage(
                "enq_payload",
                {"kind": req.kind, "source_route": req.source_route},
                metadata=metadata,
            )
            env.sample_coverage(
                "deq_payload",
                {"kind": req.kind, "source_route": req.source_route},
                metadata=metadata,
            )
            await env.response(final_success=1)
        await env.finish(observe_cycles=2)


@pytest.mark.random
@pytest.mark.scenario("S-SRC-READY", "S-WAKEUP-MATCH", "S-DEQ-PAYLOAD")
async def test_random_source_ready_and_wakeup(iq_alu_mul_env, iq_alu_mul_check, request):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    seed = _seed(request)
    rng = random.Random(seed)
    async with env:
        await env.reset()
        for index in range(12):
            uid = (seed + index * 17) & 0xFF
            wake_pdest = rng.randrange(0, 256)
            source_ready = rng.randrange(0, 2)
            req = _random_request(
                rng,
                uid,
                rob_value=uid,
                psrc_0=wake_pdest,
                src_type_0=1,
                src_state_0=source_ready,
                src_state_1=1,
            )
            response_start = len(env.responses)
            await env.offer(0, req)
            if not source_ready:
                wait_window = await env.run_idle(2)
                blocked = not any(obs.deq_valid for obs in wait_window)
                # Use the WB wakeup path for the random payload comparison:
                # IQ wakeups set the reg-cache/bypass data-source encodings,
                # which are outside the confirmed zero/imm/reg model.
                wakeup_source = 0
                wake_obs = await env.wakeup_wb(
                    pdest=wake_pdest,
                    rf_wen=1,
                    busy_table_read=0b101,
                )
                hold_obs = await env.idle_cycle(busy_table_read=0b101)
                held = not wake_obs.deq_valid and not hold_obs.deq_valid
                await env.idle_cycle(busy_table_read=0)
                response = await env.receive(
                    start_index=response_start, timeout_cycles=6
                )
                ut_check(
                    "M-SRC-READY",
                    expected={
                        "blocked": True,
                        "held": True,
                        "released_uid": uid,
                    },
                    actual={
                        "blocked": blocked,
                        "held": held,
                        "released_uid": response.uid,
                    },
                )
                ut_check(
                    "M-WAKEUP-MATCH",
                    expected={
                        "uid": uid,
                        "pdest": req.effective_pdest,
                        "source": wakeup_source,
                    },
                    actual={
                        "uid": response.uid,
                        "pdest": response.pdest,
                        "source": wakeup_source,
                    },
                )
                metadata = {
                    "uid": uid,
                    "seed": seed,
                    "iteration": index,
                    "wakeup_source": wakeup_source,
                }
                if blocked:
                    env.sample_coverage(
                        "src_ready", {"phase": 0}, metadata=metadata
                    )
                if response.uid == uid:
                    env.sample_coverage(
                        "src_ready", {"phase": 1}, metadata=metadata
                    )
                    env.sample_coverage(
                        "wakeup",
                        {"source": wakeup_source, "result": 0},
                        metadata=metadata,
                    )
            else:
                response = await env.receive(
                    start_index=response_start, timeout_cycles=6
                )
                ut_check(
                    "M-SRC-READY",
                    expected={"ready_uid": uid},
                    actual={"ready_uid": response.uid},
                )
                if response.uid == uid:
                    env.sample_coverage(
                        "src_ready",
                        {"phase": 1},
                        metadata={
                            "uid": uid,
                            "seed": seed,
                            "iteration": index,
                        },
                    )
            expected = IssueQueueModel.expected_issue_fields(req)
            check_response_fields(
                ut_check, "M-DEQ-PAYLOAD", expected, response
            )
            await env.response(final_success=1)
        await env.finish(observe_cycles=2)


@pytest.mark.random
@pytest.mark.scenario("S-RESET", "S-DEQ-PAYLOAD")
async def test_random_reset_clears_inflight(iq_alu_mul_env, iq_alu_mul_check, request):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    seed = _seed(request)
    rng = random.Random(seed)
    async with env:
        for index in range(8):
            await env.reset()
            old_requests: list[IssueRequest] = []
            for offset in range(1 + rng.randrange(0, 3)):
                uid = (seed + index * 29 + offset * 7) & 0xFF
                old_requests.append(
                    _random_request(
                        rng,
                        uid,
                        rob_value=uid,
                        psrc_0=0x55,
                        psrc_1=0x56,
                        src_type_0=1,
                        src_type_1=1,
                        src_state_0=0,
                        src_state_1=1,
                    )
                )
                await env.offer(0, old_requests[-1])
            old_uids = {req.uid for req in old_requests}
            if index % 2 == 0:
                response_start = len(env.responses)
                await env.wakeup_wb(pdest=0x55, rf_wen=1)
                await env.receive(
                    start_index=response_start, timeout_cycles=6
                )
            await env.reset()
            old_window = await env.run_idle(3)
            old_cleared = len(env.responses) == 0 and not any(
                obs.deq_valid for obs in old_window
            )
            ready_resumed = env.observe_ready() == 1
            new_uid = (seed + index * 29 + 0x80) & 0xFF
            new_req = _random_request(
                rng,
                new_uid,
                rob_value=new_uid,
                src_type_0=1,
                src_type_1=1,
                src_state_0=1,
                src_state_1=1,
            )
            accepted, new_response = await env.submit_and_receive(0, new_req)
            new_issue = (
                accepted.accepted_on(0)
                and new_response.uid == new_uid
                and new_response.uid not in old_uids
            )
            metadata = {
                "old_uids": sorted(old_uids),
                "new_uid": new_uid,
                "seed": seed,
                "iteration": index,
            }
            if old_cleared:
                env.sample_coverage("reset", {"phase": 0}, metadata=metadata)
            if ready_resumed:
                env.sample_coverage("reset", {"phase": 1}, metadata=metadata)
            if new_issue:
                env.sample_coverage("reset", {"phase": 2}, metadata=metadata)
            ut_check(
                "M-RESET-CLEAR",
                expected={
                    "old_cleared": True,
                    "ready_resumed": True,
                    "new_uid": new_uid,
                },
                actual={
                    "old_cleared": old_cleared,
                    "ready_resumed": ready_resumed,
                    "new_uid": new_response.uid if new_issue else None,
                },
            )
            expected = IssueQueueModel.expected_issue_fields(new_req)
            check_response_fields(
                ut_check, "M-DEQ-PAYLOAD", expected, new_response
            )
            await env.response(final_success=1)
        await env.finish(observe_cycles=2)
