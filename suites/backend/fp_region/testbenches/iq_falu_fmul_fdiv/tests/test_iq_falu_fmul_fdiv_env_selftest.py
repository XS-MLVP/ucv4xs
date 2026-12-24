"""Environment self-checks (``@pytest.mark.envcheck`` / ``selftest``).

These verify the real port map, single ownership, the transaction interaction
and the independent comparison chain.  They are infrastructure credit only and
do not claim DUT functional verification.
"""

from __future__ import annotations

import pytest
from toffee.scoreboard import ScoreboardMismatch

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.env import EnqRequest
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.env.bundle import INPUT_GROUPS, OUTPUT_GROUPS, PortMapError, PortOwnership


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_port_map_matches_real_export(iq_falu_fmul_fdiv__native_dut):
    native_dut = iq_falu_fmul_fdiv__native_dut
    ownership = PortOwnership(native_dut, INPUT_GROUPS, OUTPUT_GROUPS)
    assert len(ownership.claims) == 194
    assert len(ownership.observers) == 48
    assert set(ownership.claims).isdisjoint(ownership.observers)
    assert native_dut.out_validNum.W() == 5
    assert native_dut.in_enq_0_bits_fuType.W() == 32


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_missing_or_conflicting_claim_errors(iq_falu_fmul_fdiv__native_dut):
    native_dut = iq_falu_fmul_fdiv__native_dut
    broken_inputs = {key: value for key, value in INPUT_GROUPS.items() if key != "ld_cancel"}
    with pytest.raises(PortMapError):
        PortOwnership(native_dut, broken_inputs, OUTPUT_GROUPS)
    duplicate = dict(INPUT_GROUPS)
    duplicate["ld_cancel_dup"] = ("in_ldCancel_0_ld2Cancel",)
    with pytest.raises(PortMapError):
        PortOwnership(native_dut, duplicate, OUTPUT_GROUPS)
    crossed = dict(OUTPUT_GROUPS)
    crossed["issue_bad"] = ("in_ldCancel_0_ld2Cancel",)
    with pytest.raises(PortMapError):
        PortOwnership(native_dut, INPUT_GROUPS, crossed)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_reset_zeroes_real_outputs(iq_falu_fmul_fdiv__env):
    env = iq_falu_fmul_fdiv__env
    async with env:
        await env.reset()
        assert env.current_occupancy() == 0
        assert env.can_accept() is True
        assert int(env.dut.out_deq_0_valid.value) == 0
        assert int(env.dut.out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_valid.value) == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_issue_and_occupancy_match_input_history(iq_falu_fmul_fdiv__env):
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = EnqRequest(
            fuType=1 << 14, opcode=0x123, latency=2, frm=5,
            robIdx_flag=1, robIdx_value=0x42, robIdx_isFormer=0, chanelIdx=3,
            uopIdx=2, psrc_0=0x21, psrc_1=0x22, psrc_2=0x23, pdest=0x11,
            fpWen=1, fflagsWen=1, src12Rev=1, srcType_0=0b0101, tag="first",
        )
        sample = await env.offer_and_check(request)
        assert sample.valid == 1
        assert sample.bits["pdest"] == 0x11
        assert env.model.occupancy() == 1
        assert env.current_occupancy() == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_single_valid_sample_per_issue_edge(iq_falu_fmul_fdiv__env):
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = EnqRequest(robIdx_value=0x33, pdest=0x41, psrc_0=0x51, tag="once")
        await env.offer(request)
        await env.wait(3)
        valid = [sample for sample in env.take_issues() if sample.valid]
        assert len(valid) == 1
        env.checker.check_issue(request, valid[0])


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_not_ready_sources_do_not_issue(iq_falu_fmul_fdiv__env):
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = EnqRequest(robIdx_value=0x77, pdest=0x13, srcState_0=0,
                             srcState_1=0, srcState_2=0, tag="notready")
        entry = await env.offer(request)
        assert entry is not None
        await env.wait(2)
        assert env.current_occupancy() == 1
        assert [sample for sample in env.take_issues() if sample.valid] == []


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_oldest_ready_request_issues_next(iq_falu_fmul_fdiv__env):
    env = iq_falu_fmul_fdiv__env
    async with env:
        first = EnqRequest(robIdx_value=0x10, pdest=0x31, psrc_0=0x41, tag="old")
        second = EnqRequest(robIdx_value=0x20, pdest=0x32, psrc_0=0x42, tag="new")
        await env.offer_and_check(first)
        sample = await env.offer_and_check(second)
        assert sample.bits["robIdx_value"] == 0x20
        assert env.model.occupancy() == 2


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_flush_masks_same_cycle_enqueue(iq_falu_fmul_fdiv__env):
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = EnqRequest(robIdx_value=0x55, pdest=0x12, tag="masked")
        entry = await env.offer(request, flush=True)
        assert entry is None
        await env.wait(2)
        assert env.model.occupancy() == 0
        assert env.current_occupancy() == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_reset_clears_sampled_and_model_state(iq_falu_fmul_fdiv__env):
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = EnqRequest(robIdx_value=0x66, pdest=0x14, tag="reset")
        await env.offer(request)
        await env.wait(1)
        await env.reset()
        assert env.model.occupancy() == 0
        assert env.current_occupancy() == 0
        assert env.take_issues() == []


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_rejects_wrong_expected_and_occupancy(iq_falu_fmul_fdiv__env):
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = EnqRequest(pdest=0x21, psrc_0=0x31, robIdx_value=0x3, tag="neg")
        sample = await env.offer_and_check(request)
        wrong = request.direct_payload()
        wrong["pdest"] = (wrong["pdest"] + 1) & 0xFF
        with pytest.raises(ScoreboardMismatch):
            env.checker.check_issue(
                EnqRequest(**{name: wrong[name] for name in wrong}), sample)
        with pytest.raises(ScoreboardMismatch):
            env.checker.check_occupancy(7, env.current_occupancy())


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_body_error_propagates_and_execution_released(iq_falu_fmul_fdiv__env):
    env = iq_falu_fmul_fdiv__env
    with pytest.raises(RuntimeError, match="body sentinel"):
        async with env:
            raise RuntimeError("body sentinel")
    assert env._execution is None
