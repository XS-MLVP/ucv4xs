"""Real-DUT scenarios for R-BYPASS (writeback lane selection family).

The execution operand is observed at ``sq.wb.data`` only while ``sq.wb.valid=1``
(OBS-SQ-DATA-HOLD); the independent expected operand is the documented selection
rule (any read enable clears the raw read, delay 0/1/2 picks wbM1/wb0/wb1 by
``idx[2:0]``, delay 3 adds the raw read back, terms OR-combined).  The ex0
``data_src_0`` is separately the raw read from the request history.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd.tests.scenario_support import (
    assert_ex0_matches,
    assert_sq_wb_data,
    bypass_result,
    legal_request,
)

RAW = 0x0F1E2D3C4B5A69788796A5B4C3D2E1F0
M1_0 = 0x11111111111111111111111111111111
M1_3 = 0x33333333333333333333333333333333
B0_0 = 0x22222222222222222222222222222222
B0_3 = 0x44444444444444444444444444444444
B1_0 = 0x55555555555555555555555555555555
B1_3 = 0x66666666666666666666666666666666


def _setup_operands(env):
    env.set_raw_vp_data(RAW)
    for lane, value in ((0, M1_0), (3, M1_3)):
        env.set_writeback_lane("vp_wb_m1", lane, value)
    for lane, value in ((0, B0_0), (3, B0_3)):
        env.set_writeback_lane("vp_wb0", lane, value)
    for lane, value in ((0, B1_0), (3, B1_3)):
        env.set_writeback_lane("vp_wb1", lane, value)
    lanes_m1 = [0] * 8
    lanes_m1[0], lanes_m1[3] = M1_0, M1_3
    lanes_b0 = [0] * 8
    lanes_b0[0], lanes_b0[3] = B0_0, B0_3
    lanes_b1 = [0] * 8
    lanes_b1[0], lanes_b1[3] = B1_0, B1_3
    return lanes_m1, lanes_b0, lanes_b1


async def _sample(env, uid, *, delay, index, gp_ren=0, fp_ren=0, vp_ren=1,
                  lanes_m1, lanes_b0, lanes_b1):
    request = legal_request(
        uid,
        vpRen=vp_ren,
        gpRen=gp_ren,
        fpRen=fp_ren,
        bypassDelay=delay,
        bypassSource_idx=index,
        latency=0,
        robIdx_value=0x60 + uid,
    )
    acceptance = await env.send(request)
    assert acceptance.accepted is True
    snapshot = await env.receive_ex0(timeout_cycles=6)
    assert_ex0_matches(request, snapshot["ex0_uop"], RAW)
    expected = bypass_result(
        RAW,
        lanes_m1,
        lanes_b0,
        lanes_b1,
        gp_ren=gp_ren,
        fp_ren=fp_ren,
        vp_ren=vp_ren,
        delay=delay,
        index=index,
    )
    assert_sq_wb_data(snapshot, expected, request.uid)
    return expected


@pytest.mark.scenario("S-BYPASS-DELAY012")
async def test_bypass_delay0_1_2_selects_writeback_lane(pipe_vstd__env):
    """R-BYPASS: delay 0/1/2 pick wbM1/wb0/wb1 by idx[2:0].

    Directed samples cover delay 0 at idx 0/3/7 (7==0 boundary and a mid value)
    and delay 1/2 at idx 0/7, with mutually distinct raw and writeback patterns.
    """
    env = pipe_vstd__env
    lanes_m1, lanes_b0, lanes_b1 = _setup_operands(env)
    results = {}
    for delay, index in [(0, 0), (0, 7), (0, 3), (1, 0), (1, 7), (2, 0), (2, 3)]:
        results[(delay, index)] = await _sample(
            env,
            60 + delay * 8 + index,
            delay=delay,
            index=index,
            lanes_m1=lanes_m1,
            lanes_b0=lanes_b0,
            lanes_b1=lanes_b1,
        )

    assert results[(0, 0)] == M1_0
    assert results[(0, 7)] == M1_0, "idx 7 must select the same element as idx 0"
    assert results[(0, 3)] == M1_3
    assert results[(1, 0)] == B0_0
    assert results[(1, 7)] == B0_0
    assert results[(2, 0)] == B1_0
    assert results[(2, 3)] == B1_3

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-BYPASS-DELAY3")
async def test_bypass_delay3_falls_back_to_raw_read(pipe_vstd__env):
    """R-BYPASS: delay 3 adds the raw read back instead of any writeback lane.

    Legal samples cover both index buckets: a mid value (idx 1) plus the 0/7
    equivalent boundary, so the delay3 x idx0_7_equiv cross bin is reached with
    the same independent raw-read oracle (the delay-3 fallback is independent of
    the source index).
    """
    env = pipe_vstd__env
    lanes_m1, lanes_b0, lanes_b1 = _setup_operands(env)
    results = {}
    for index in (1, 0, 7):
        results[index] = await _sample(
            env,
            90 + index,
            delay=3,
            index=index,
            lanes_m1=lanes_m1,
            lanes_b0=lanes_b0,
            lanes_b1=lanes_b1,
        )
    for index, result in results.items():
        assert result == RAW, f"delay3 idx={index} must fall back to raw read"
        assert result not in (M1_0, M1_3, B0_0, B0_3, B1_0, B1_3)

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-BYPASS-GPFPREN-ZERO")
async def test_bypass_gp_or_fp_only_clears_to_zero(pipe_vstd__env):
    """R-BYPASS: gp-only or fp-only read enable yields an all-zero operand."""
    env = pipe_vstd__env
    lanes_m1, lanes_b0, lanes_b1 = _setup_operands(env)
    gp_only = await _sample(
        env,
        95,
        delay=0,
        index=0,
        gp_ren=1,
        vp_ren=0,
        lanes_m1=lanes_m1,
        lanes_b0=lanes_b0,
        lanes_b1=lanes_b1,
    )
    fp_only = await _sample(
        env,
        96,
        delay=1,
        index=2,
        fp_ren=1,
        vp_ren=0,
        lanes_m1=lanes_m1,
        lanes_b0=lanes_b0,
        lanes_b1=lanes_b1,
    )
    assert gp_only == 0
    assert fp_only == 0

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-BYPASS-NO-REN-KEEP")
async def test_bypass_without_read_enable_keeps_raw_read(pipe_vstd__env):
    """R-BYPASS: with all read enables 0 the raw read is preserved."""
    env = pipe_vstd__env
    lanes_m1, lanes_b0, lanes_b1 = _setup_operands(env)
    result = await _sample(
        env,
        99,
        delay=0,
        index=0,
        gp_ren=0,
        fp_ren=0,
        vp_ren=0,
        lanes_m1=lanes_m1,
        lanes_b0=lanes_b0,
        lanes_b1=lanes_b1,
    )
    assert result == RAW

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["outstanding"] == 0
