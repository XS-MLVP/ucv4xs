"""Real-DUT scenarios for R-VSTD / R-VSTD-SEL (writeback completion family).

Completion is observed at ``rob.wb``/``sq.wb`` on the same posedge as ``ex0.uop``;
``sq.wb.data`` is judged only while ``sq.wb.valid=1``.  ``S-VSTD-SEL`` is the
documented characterization/gap: the ``fuType[17]`` select bit is RTL-inferred,
so only the observable relation is recorded (marked uncertain).
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd.tests.scenario_support import (
    assert_ex0_matches,
    assert_sq_wb_data,
    bypass_result,
    legal_request,
)

RAW = 0xDEADBEEF00112233445566778899AABB
M1_0 = 0x0A0B0C0D0E0F10111213141516171819


@pytest.mark.scenario("S-VSTD-COMPLETE")
async def test_vstd_completes_forwarded_uop_to_rob_and_sq(pipe_vstd__env):
    """R-VSTD: select-on, latency-0 execution uop completes with bypass data."""
    env = pipe_vstd__env
    env.set_raw_vp_data(RAW)
    env.set_writeback_lane("vp_wb_m1", 0, M1_0)
    request = legal_request(
        71,
        vpRen=1,
        latency=0,
        bypassDelay=0,
        bypassSource_idx=0,
        opcode=0x2C3,
        robIdx_flag=1,
        robIdx_value=0x71,
        robIdx_isFormer=1,
        sqIdx_first_flag=1,
        sqIdx_second_flag=1,
        sqIdx_value=0x2A,
    )
    acceptance = await env.send(request)
    assert acceptance.accepted is True
    snapshot = await env.receive_ex0(timeout_cycles=6)

    assert int(snapshot["ex0_uop"]["valid"]) == 1
    assert_ex0_matches(request, snapshot["ex0_uop"], RAW)

    rob = snapshot["rob_wb"]
    sq = snapshot["sq_wb"]
    assert int(rob["valid"]) == 1
    assert int(rob["robIdx_flag"]) == request.robIdx_flag
    assert int(rob["robIdx_value"]) == request.robIdx_value
    assert int(rob["robIdx_isFormer"]) == request.robIdx_isFormer

    assert int(sq["valid"]) == 1
    assert int(sq["fuType"]) == 0x00020000
    assert int(sq["fuOpType"]) == request.opcode
    assert int(sq["sqIdx_first_flag"]) == request.sqIdx_first_flag
    assert int(sq["sqIdx_second_flag"]) == request.sqIdx_second_flag
    assert int(sq["sqIdx_value"]) == request.sqIdx_value
    expected_data = bypass_result(
        RAW, [M1_0] + [0] * 7, [0] * 8, [0] * 8,
        gp_ren=0, fp_ren=0, vp_ren=1, delay=0, index=0,
    )
    assert_sq_wb_data(snapshot, expected_data, request.uid)

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["checked_writebacks"] >= 1
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-VSTD-NOCOMPLETE")
async def test_vstd_no_writeback_when_latency_nonzero_or_select_off(pipe_vstd__env):
    """R-VSTD: no writeback when latency is nonzero or the select bit is off."""
    env = pipe_vstd__env
    env.set_raw_vp_data(RAW)

    slow = legal_request(72, vpRen=1, latency=1, robIdx_value=0x72)
    await env.send(slow)
    snapshot = await env.receive_ex0(timeout_cycles=6)
    assert int(snapshot["ex0_uop"]["valid"]) == 1
    assert_ex0_matches(slow, snapshot["ex0_uop"], RAW)
    assert int(snapshot["rob_wb"]["valid"]) == 0
    assert int(snapshot["sq_wb"]["valid"]) == 0

    select_off = legal_request(73, fuType=0x00000000, vpRen=1, latency=0,
                               robIdx_value=0x73)
    await env.send(select_off)
    snapshot = await env.receive_ex0(timeout_cycles=6)
    assert int(snapshot["ex0_uop"]["valid"]) == 1
    assert_ex0_matches(select_off, snapshot["ex0_uop"], RAW)
    assert int(snapshot["rob_wb"]["valid"]) == 0
    assert int(snapshot["sq_wb"]["valid"]) == 0

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-VSTD-SEL")
@pytest.mark.uncertain(
    reason="fuType[17] as the write-enable select bit is RTL-inferred (VSTD0.sv#L143)"
    " without an independent issue/execute protocol oracle; only consistency is recorded",
    reference="docs/spec/verification/IssuePipeVstd.md#S-VSTD-SEL",
)
async def test_vstd_write_select_bit_characterization(pipe_vstd__env):
    """R-VSTD-SEL (characterization): record the fuType[17] x latency relation.

    Four combinations of the select bit and zero/nonzero latency are driven; only
    the same-cycle observable relation among ``ex0.uop.ctrl.fuType[17]``,
    ``rob.wb.valid`` and ``sq.wb.valid`` is checked.  Protocol correctness is not
    claimed (OBS-VSTD-SEL stays open).
    """
    env = pipe_vstd__env
    env.set_raw_vp_data(RAW)
    recorded = []
    for uid, (select, latency) in enumerate(
        [(0, 0), (0, 1), (1, 0), (1, 1)], start=80
    ):
        fu_type = 0x00020000 if select else 0x00000000
        request = legal_request(
            uid, fuType=fu_type, vpRen=1, latency=latency, robIdx_value=0x80 + uid
        )
        await env.send(request)
        snapshot = await env.receive_ex0(timeout_cycles=6)
        assert int(snapshot["ex0_uop"]["valid"]) == 1
        assert_ex0_matches(request, snapshot["ex0_uop"], RAW)
        sel_bit = (int(snapshot["ex0_uop"]["ctrl_fuType"]) >> 17) & 0x1
        rob_valid = int(snapshot["rob_wb"]["valid"])
        sq_valid = int(snapshot["sq_wb"]["valid"])
        recorded.append((select, latency, sel_bit, rob_valid, sq_valid))
        expected = 1 if (select and latency == 0) else 0
        assert sel_bit == select
        assert rob_valid == expected
        assert sq_valid == expected

    assert [(s, l) for s, l, *_ in recorded] == [(0, 0), (0, 1), (1, 0), (1, 1)]

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["outstanding"] == 0
