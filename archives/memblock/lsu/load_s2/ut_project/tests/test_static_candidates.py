"""Targeted dynamic observations for static-review candidates.

These tests drive only validated LoadUnitS2Request transactions through the
environment API.  Every cycle is still compared by the model/checker; the
explicit assertions record the observed RTL-side values for candidates whose
independent requirement is unresolved (summary-vs-RTL wording conflicts or a
missing owner contract).  Each test is marked uncertain so the run records the
observation without turning it into a PASS claim.
"""

import pytest

from transactions import LoadUnitS2Request


async def _drive_settle(env, request):
    """Drive one request, settle its response, and drain queued responses."""
    outcome = await env.drive(request)
    settle = await env.drive(LoadUnitS2Request.idle())
    while env.pending_response_count:
        await env.receive()
    return outcome, settle


async def _drive_capture_perf(env, request):
    """Drive one request, settle its response, and capture the t+2 perf pulse."""
    outcome = await env.drive(request)
    settle = await env.drive(LoadUnitS2Request.idle())
    perf_cycle = await env.drive(LoadUnitS2Request.idle())
    while env.pending_response_count:
        await env.receive()
    return outcome, settle, perf_cycle, perf_cycle.sample.channel("perf")


@pytest.mark.uncertain(
    reason="S-PERF3-1: perf_3 requires isHwPrefetch (instrType[2]=1) and cause_6 (troubleMaker requires instrType[2]=0); observed hw-prefetch-miss perf_3=0 without an independent performance-owner expectation",
    reference="ut_project/docs/spec/verification/LoadUnitS2.md#4",
)
@pytest.mark.scenario("S-PERF-PERF3")
async def test_static_perf3_hw_prefetch_miss_observation(env):
    hw_prefetch_miss = LoadUnitS2Request.minimal_load(
        bits_accessType_instrType=4, bits_accessType_pftType=0
    ).update_fields("dcache_resp", bits_miss=1)
    normal_miss = LoadUnitS2Request.minimal_load().update_fields(
        "dcache_resp", bits_miss=1
    )
    sw_prefetch_miss = LoadUnitS2Request.minimal_load(
        bits_accessType_instrType=4, bits_accessType_pftType=2
    ).update_fields("dcache_resp", bits_miss=1)

    _, settle_hw, _, perf_hw = await _drive_capture_perf(env, hw_prefetch_miss)
    _, settle_norm, _, perf_norm = await _drive_capture_perf(env, normal_miss)
    _, settle_sw, _, perf_sw = await _drive_capture_perf(env, sw_prefetch_miss)

    # Prefetch outputs are suppressed at the output register (instrType[2]=1);
    # the normal miss control advances with cause_6=1.
    assert settle_hw.sample.field("pipe_out", "valid") == 0
    assert settle_hw.sample.field("pipe_out", "bits_cause_6") == 0
    assert settle_norm.sample.field("pipe_out", "valid") == 1
    assert settle_norm.sample.field("pipe_out", "bits_cause_6") == 1
    assert settle_sw.sample.field("pipe_out", "valid") == 0
    assert settle_sw.sample.field("pipe_out", "bits_cause_6") == 0

    # Observed 2-cycle perf pulses (values are 0/1 in the 6-bit ports).
    assert perf_hw["event_0_value"] == 1
    assert perf_hw["event_1_value"] == 0
    assert perf_hw["event_2_value"] == 1
    assert perf_hw["event_3_value"] == 0
    assert perf_norm["event_0_value"] == 1
    assert perf_norm["event_1_value"] == 1
    assert perf_norm["event_2_value"] == 0
    assert perf_norm["event_3_value"] == 0
    assert perf_sw["event_0_value"] == 1
    assert perf_sw["event_1_value"] == 0
    assert perf_sw["event_2_value"] == 0
    assert perf_sw["event_3_value"] == 0

    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 3, "accepted": 3, "completed": 1,
        "cancelled": 2, "outstanding": 0,
    }
    assert result["scoreboard"].failed == 0


@pytest.mark.uncertain(
    reason="S-PIPE-HWPREF-1 / S-STATUS-WAKE-1 / S-STATUS-SWPREF-WB-1: summary wording conflicts with RTL/Scala for prefetch output valid and status; observed RTL-side values recorded without judging",
    reference="ut_project/docs/spec/verification/LoadUnitS2.md#4",
)
@pytest.mark.scenario("S-PIPE-HWPREF-END")
@pytest.mark.scenario("S-STATUS-WAKE-CONFLICT")
async def test_static_prefetch_valid_and_status_observation(env):
    hw_prefetch = LoadUnitS2Request.minimal_load(
        bits_accessType_instrType=4, bits_accessType_pftType=0
    )
    sw_prefetch = LoadUnitS2Request.minimal_load(
        bits_accessType_instrType=4, bits_accessType_pftType=2
    )
    normal = LoadUnitS2Request.minimal_load()

    _, hw_settle = await _drive_settle(env, hw_prefetch)
    _, sw_settle = await _drive_settle(env, sw_prefetch)
    _, norm_settle = await _drive_settle(env, normal)

    # Observed RTL/Scala side: any prefetch (instrType[2]=1) suppresses
    # pipe_out.valid and has troubleMaker=0/shouldWakeup=0/shouldWriteback=0.
    assert hw_settle.sample.field("pipe_out", "valid") == 0
    assert hw_settle.sample.field("pipe_out", "bits_troubleMaker") == 0
    assert hw_settle.sample.field("pipe_out", "bits_causeOrR") == 0
    assert hw_settle.sample.field("pipe_out", "bits_shouldWakeup") == 0
    assert hw_settle.sample.field("pipe_out", "bits_shouldWriteback") == 0

    assert sw_settle.sample.field("pipe_out", "valid") == 0
    assert sw_settle.sample.field("pipe_out", "bits_troubleMaker") == 0
    assert sw_settle.sample.field("pipe_out", "bits_causeOrR") == 0
    assert sw_settle.sample.field("pipe_out", "bits_shouldWakeup") == 0
    assert sw_settle.sample.field("pipe_out", "bits_shouldWriteback") == 0

    assert norm_settle.sample.field("pipe_out", "valid") == 1
    assert norm_settle.sample.field("pipe_out", "bits_troubleMaker") == 1
    assert norm_settle.sample.field("pipe_out", "bits_shouldWakeup") == 1
    assert norm_settle.sample.field("pipe_out", "bits_shouldWriteback") == 1

    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 3, "accepted": 3, "completed": 1,
        "cancelled": 2, "outstanding": 0,
    }
    assert result["scoreboard"].failed == 0


@pytest.mark.uncertain(
    reason="S-CAUSE-TRIGGER-1: summary gen/dcacheKill/prefetchTrain include trigger==1 while RTL/Scala exception excludes trigger; observed RTL-side values recorded without judging",
    reference="ut_project/docs/spec/verification/LoadUnitS2.md#4",
)
@pytest.mark.scenario("S-CAUSE-TRIGGER-CONFLICT")
async def test_static_trigger_conflict_observation(env):
    trigger_only = LoadUnitS2Request.minimal_load(
        bits_entrance=0x20, bits_uop_trigger=1
    )
    trigger_control = LoadUnitS2Request.minimal_load(bits_entrance=0x20)
    trigger_nc = LoadUnitS2Request.minimal_load(
        bits_uop_trigger=1, bits_pbmt=1
    )

    out_a, settle_a = await _drive_settle(env, trigger_only)
    out_b, settle_b = await _drive_settle(env, trigger_control)
    out_c, settle_c = await _drive_settle(env, trigger_nc)

    # Trigger-only with first-issue entrance: observed dcacheKill=0,
    # troubleMaker=1, prefetchTrain.valid=1, shouldWakeup=1.
    assert out_a.sample.field("comb", "dcacheKill") == 0
    assert out_a.sample.field("prefetch_train", "valid") == 1
    assert settle_a.sample.field("pipe_out", "valid") == 1
    assert settle_a.sample.field("pipe_out", "bits_troubleMaker") == 1
    assert settle_a.sample.field("pipe_out", "bits_causeOrR") == 0
    assert settle_a.sample.field("pipe_out", "bits_shouldWakeup") == 1
    assert settle_a.sample.field("pipe_out", "bits_shouldWriteback") == 1

    # Paired trigger=0 control: identical RTL-side outputs.
    assert out_b.sample.field("comb", "dcacheKill") == 0
    assert out_b.sample.field("prefetch_train", "valid") == 1
    assert settle_b.sample.field("pipe_out", "bits_troubleMaker") == 1
    assert settle_b.sample.field("pipe_out", "bits_causeOrR") == 0
    assert settle_b.sample.field("pipe_out", "bits_shouldWakeup") == 1
    assert settle_b.sample.field("pipe_out", "bits_shouldWriteback") == 1

    # trigger + isNC: RTL-side troubleMaker=1, cause_0=1, shouldWakeup=0,
    # shouldWriteback=0 (summary trigger term would force writeback=1).
    assert out_c.sample.field("comb", "dcacheKill") == 1
    assert settle_c.sample.field("pipe_out", "bits_troubleMaker") == 1
    assert settle_c.sample.field("pipe_out", "bits_cause_0") == 1
    assert settle_c.sample.field("pipe_out", "bits_causeOrR") == 1
    assert settle_c.sample.field("pipe_out", "bits_shouldWakeup") == 0
    assert settle_c.sample.field("pipe_out", "bits_shouldWriteback") == 0

    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 3, "accepted": 3, "completed": 3,
        "cancelled": 0, "outstanding": 0,
    }
    assert result["scoreboard"].failed == 0


@pytest.mark.uncertain(
    reason="S-RESET-PAYLOAD-1: reset asynchronously clears only pipeOutValid; payload/perf registers have no reset branch and design owner has not confirmed whether reset clearing is required; observed retained nonzero payload after reset",
    reference="ut_project/docs/spec/verification/LoadUnitS2.md#4",
)
@pytest.mark.scenario("S-RESET-PAYLOAD-PERF")
async def test_static_reset_payload_retention_observation(env):
    first = LoadUnitS2Request.minimal_load(
        bits_paddr=0x2468,
        bits_vaddr=0x1357,
        bits_uop_pdest=0x5A,
        bits_uop_robIdx_value=0x33,
        bits_uop_lqIdx_value=0x22,
        bits_uop_sqIdx_value=0x11,
    )
    out0 = await env.drive(first)
    out1 = await env.drive(LoadUnitS2Request.idle())
    assert out0.accepted is True
    assert out1.sample.field("pipe_out", "valid") == 1
    assert out1.sample.field("pipe_out", "bits_paddr") == 0x2468
    assert out1.sample.field("pipe_out", "bits_vaddr") == 0x1357
    assert out1.sample.field("pipe_out", "bits_uop_pdest") == 0x5A
    assert out1.sample.field("pipe_out", "bits_uop_robIdx_value") == 0x33
    while env.pending_response_count:
        await env.receive()

    await env.reset(cycles=1)
    release = env.last_outcome
    assert release.sample.field("clock_reset", "reset") == 0
    assert release.sample.field("pipe_out", "valid") == 0
    # Observed: payload registers retain the pre-reset nonzero values.
    assert release.sample.field("pipe_out", "bits_paddr") == 0x2468
    assert release.sample.field("pipe_out", "bits_vaddr") == 0x1357
    assert release.sample.field("pipe_out", "bits_uop_pdest") == 0x5A
    assert release.sample.field("pipe_out", "bits_uop_robIdx_value") == 0x33
    assert release.sample.field("pipe_out", "bits_uop_lqIdx_value") == 0x22
    assert release.sample.field("pipe_out", "bits_uop_sqIdx_value") == 0x11

    second = LoadUnitS2Request.minimal_load(
        bits_paddr=0x3A5C, bits_uop_pdest=0x6B
    )
    out2 = await env.drive(second)
    out3 = await env.drive(LoadUnitS2Request.idle())
    assert out2.accepted is True
    assert out3.sample.field("pipe_out", "valid") == 1
    assert out3.sample.field("pipe_out", "bits_paddr") == 0x3A5C
    assert out3.sample.field("pipe_out", "bits_uop_pdest") == 0x6B
    while env.pending_response_count:
        await env.receive()

    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 2, "accepted": 2, "completed": 2,
        "cancelled": 0, "outstanding": 0,
    }
    assert result["scoreboard"].failed == 0
