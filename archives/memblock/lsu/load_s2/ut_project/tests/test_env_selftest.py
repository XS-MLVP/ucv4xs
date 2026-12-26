"""Environment self-check controls for LoadUnitS2 (not DUT functional credit).

Positive controls exercise the real DUT, Driver, SamplingMonitor, candidate
model, Toffee Scoreboard and completion ledger.  Negative controls inject a
single wrong expected field, an input-delivery/reset mismatch, finish debt,
blocked zero-valid offer or absent response and require the expected checkpoint
to reject it.  Every test is marked selftest + envcheck and must leave fixture
cleanup error-free.
"""

import pytest

from checker import CycleCheckError, InputDeliveryError, LoadUnitS2Checker
from env.bundle import FIELD_BY_CHANNEL
from model import ExpectedOutputs
from transactions import TRANSACTION_INPUT_CHANNELS, LoadUnitS2Request


def _load_request(paddr=0x1234, pdest=0x77, **pipe_overrides):
    fields = dict(
        valid=1,
        bits_entrance=0,
        bits_accessType_instrType=0,
        bits_accessType_pftType=0,
        bits_accessType_pftCoh=0,
        bits_mask=0x000F,
        bits_paddr=paddr,
        bits_vaddr=0x5678,
        bits_fullva=0x00005678,
        bits_size=3,
        bits_tlbAccessResult=0b010,
        bits_pbmt=0,
        bits_uop_robIdx_flag=0,
        bits_uop_robIdx_value=0x11,
        bits_uop_robIdx_isFormer=0,
        bits_uop_lqIdx_flag=0,
        bits_uop_lqIdx_value=0x21,
        bits_uop_sqIdx_first_flag=0,
        bits_uop_sqIdx_second_flag=0,
        bits_uop_sqIdx_value=0x12,
        bits_uop_pdest=pdest,
        bits_uop_isRVC=1,
    )
    fields.update(pipe_overrides)
    return LoadUnitS2Request.idle().update_fields("pipe_in", **fields)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_legal_pipeline_identity_order_and_finish(env):
    r0 = _load_request(paddr=0x1234, pdest=0x77).update_fields(
        "pipe_in", bits_uop_robIdx_value=0x11
    )
    r1 = _load_request(paddr=0x2345, pdest=0x88).update_fields(
        "pipe_in", bits_uop_robIdx_value=0x22
    )
    await env.offer(r0)
    await env.offer(r1)

    first = await env.receive(timeout_cycles=0)
    assert first.uid == 0
    assert first.valid == 1
    assert first.pipe_out["bits_paddr"] == 0x1234
    assert first.pipe_out["bits_uop_pdest"] == 0x77
    assert first.input_identity["rob_value"] == 0x11

    second = await env.receive(timeout_cycles=2)
    assert second.uid == 1
    assert second.valid == 1
    assert second.pipe_out["bits_paddr"] == 0x2345
    assert second.pipe_out["bits_uop_pdest"] == 0x88
    assert second.input_identity["rob_value"] == 0x22

    await env.idle(2)
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 2, "accepted": 2, "completed": 2,
        "cancelled": 0, "outstanding": 0,
    }
    assert result["checked_fields"] > 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_legal_comb_sampling_same_cycle(env):
    r = _load_request().update_fields(
        "pipe_in", bits_entrance=0x41, bits_tlbAccessResult=0b010
    )
    outcome = await env.offer(r)
    sample = outcome.sample
    assert sample.field("prefetch_train", "valid") == 1
    assert sample.field("prefetch_train", "bits_isFirstIssue") == 1
    assert sample.field("rar_nuke_query", "valid") == 1
    assert sample.field("raw_nuke_query", "valid") == 1
    assert sample.field("rar_nuke_query", "bits_dataValid") == 1
    assert sample.field("comb", "unalignTailValid") == 1

    response = await env.receive(timeout_cycles=2)
    assert response.valid == 1
    assert response.pipe_out["bits_entrance"] == 0x41
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"]["completed"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_payload_hold_and_two_stage_perf_positive(env):
    r0 = _load_request(paddr=0x3456, pdest=0x99)
    await env.offer(r0)
    out1 = (await env.idle(1))[0]
    first = await env.receive(timeout_cycles=0)
    assert first.valid == 1
    assert out1.sample.field("pipe_out", "valid") == 1
    assert out1.sample.field("pipe_out", "bits_paddr") == 0x3456

    out2 = (await env.idle(1))[0]
    assert out2.sample.field("pipe_out", "valid") == 0
    assert out2.sample.field("pipe_out", "bits_paddr") == 0x3456
    assert out2.sample.field("pipe_out", "bits_uop_pdest") == 0x99
    # perf at sample t reflects the event generated two sampled cycles earlier.
    assert out2.sample.field("perf", "event_0_value") == 1
    assert out2.sample.field("perf", "event_1_value") == 0
    assert out2.sample.field("perf", "event_2_value") == 0
    assert out2.sample.field("perf", "event_3_value") == 0

    out3 = (await env.idle(1))[0]
    assert out3.sample.field("pipe_out", "bits_paddr") == 0x3456
    assert out3.sample.field("perf", "event_0_value") == 0
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"]["completed"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_reset_and_cancelled_accounting_positive(env):
    r_ok = _load_request(paddr=0x1234, pdest=0x77)
    r_suppressed = _load_request(paddr=0x2222, pdest=0x33).update_fields(
        "pipe_in", bits_accessType_instrType=0b100
    )
    await env.offer(r_ok)
    first = await env.receive(timeout_cycles=2)
    assert first.valid == 1
    assert first.completed and not first.cancelled

    await env.offer(r_suppressed)
    second = await env.receive(timeout_cycles=2)
    assert second.valid == 0
    assert second.cancelled and not second.completed
    assert second.pipe_out["bits_paddr"] == 0x2222

    await env.idle(2)
    await env.reset(cycles=1)
    await env.idle(1)
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 2, "accepted": 2, "completed": 1,
        "cancelled": 1, "outstanding": 0,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_single_wrong_output_field_rejected(env):
    good = (await env.idle(1))[0]
    actual = good.sample.output_channels()
    checker_ok = LoadUnitS2Checker()
    checker_ok.check_cycle(good.expected, actual, cycle_index=good.cycle_index)
    assert checker_ok.status.checked == 1
    assert checker_ok.status.failed == 0

    bad_channels = good.expected.output_dict()
    bad_channels["comb"]["dcacheKill"] ^= 1
    bad_expected = ExpectedOutputs(bad_channels, good.expected.unchecked)
    checker_bad = LoadUnitS2Checker()
    with pytest.raises(CycleCheckError) as info:
        checker_bad.check_cycle(bad_expected, actual, cycle_index=good.cycle_index)
    assert info.value.cycle_index == good.cycle_index
    assert "comb.dcacheKill" in str(info.value)
    assert checker_bad.status.failed == 1
    await env.finish(timeout_cycles=4)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_input_delivery_and_reset_mismatch_rejected(env):
    out = (await env.idle(1))[0]
    good_request = LoadUnitS2Request.idle()
    env.checker.check_input_delivery(good_request, out.sample, expected_reset=0)

    wrong_request = _load_request()
    with pytest.raises(InputDeliveryError) as info:
        env.checker.check_input_delivery(wrong_request, out.sample, expected_reset=0)
    assert "pipe_in.valid" in str(info.value)
    assert f"cycle {out.sample.index}" in str(info.value)

    with pytest.raises(InputDeliveryError) as reset_info:
        env.checker.check_input_delivery(good_request, out.sample, expected_reset=1)
    assert "clock_reset.reset" in str(reset_info.value)
    await env.finish(timeout_cycles=4)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_finish_rejects_pending_and_unconsumed_response(env):
    r0 = _load_request(paddr=0x1111, pdest=0x11)
    await env.offer(r0)
    cycles_before = env.checker.cycles
    with pytest.raises(AssertionError, match="still awaits response"):
        await env.finish(timeout_cycles=4)
    assert env.checker.cycles == cycles_before
    first = await env.receive(timeout_cycles=2)
    assert first.valid == 1
    await env.finish(timeout_cycles=4)

    r1 = _load_request(paddr=0x2222, pdest=0x22)
    await env.offer(r1)
    await env.idle(1)
    assert env.pending_response_count == 1
    with pytest.raises(AssertionError, match="unconsumed LoadUnitS2 response"):
        await env.finish(timeout_cycles=4)
    assert env.pending_response_count == 1
    second = await env.receive(timeout_cycles=0)
    assert second.valid == 1
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"]["completed"] == 2


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_no_fabricated_duplicate_or_zero_acceptance(env):
    # Offer with valid=0 is rejected at the offer boundary without cycle/ledger changes.
    with pytest.raises(ValueError, match="pipe_in.valid=1"):
        await env.offer(LoadUnitS2Request.idle())
    assert env.checker.cycles == 0
    assert env.ledger["offered"] == 0 and env.ledger["accepted"] == 0

    # No pending response: receive must timeout without advancing the clock.
    with pytest.raises(TimeoutError, match="no pending LoadUnitS2 response"):
        await env.receive(timeout_cycles=3)
    assert env.checker.cycles == 0

    await env.offer(_load_request())
    response = await env.receive(timeout_cycles=2)
    assert response.valid == 1
    cycles_after_first = env.checker.cycles
    # A second receive with no pending transaction cannot duplicate the response.
    with pytest.raises(TimeoutError, match="no pending LoadUnitS2 response"):
        await env.receive(timeout_cycles=2)
    assert env.checker.cycles == cycles_after_first
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"]["completed"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_missing_or_extra_fields_rejected_without_zero_fill():
    complete = LoadUnitS2Request.idle().to_bundle_values()
    missing = {ch: dict(values) for ch, values in complete.items()}
    missing["pipe_in"].pop("bits_paddr")
    with pytest.raises(ValueError, match="bits_paddr"):
        LoadUnitS2Request.from_channels(missing)

    extra = {ch: dict(values) for ch, values in complete.items()}
    extra["pipe_in"]["not_a_port"] = 0
    with pytest.raises(ValueError, match="not_a_port"):
        LoadUnitS2Request.from_channels(extra)

    with pytest.raises(ValueError, match="outside its 8-bit unsigned range"):
        LoadUnitS2Request.idle().update_fields("pipe_in", bits_entrance=0x1FF)
