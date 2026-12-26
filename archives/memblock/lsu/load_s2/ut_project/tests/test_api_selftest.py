"""Transaction API self-checks for LoadUnitS2 (not DUT functional credit).

These checks exercise the stable transaction API boundary only: complete
shape/unknown-field/width validation, the canonical minimal legal load
candidate, and the distinction between emission (offered), acceptance,
response and finish conservation.  Expected values are fixed from the
verification-spec rules and cross-check the independent candidate model; they
are interface self-checks and do not claim DUT functional or coverage credit.
"""

import pytest

from transactions import LoadUnitS2Request


@pytest.mark.selftest
def test_api_minimal_load_shape_and_domain_boundaries():
    req = LoadUnitS2Request.minimal_load()
    assert req.validate_domain() is req
    pipe = req.pipe_in
    assert pipe["valid"] == 1
    assert pipe["bits_accessType_instrType"] == 0
    assert pipe["bits_entrance"] == 0
    assert pipe["bits_size"] == 2 and pipe["bits_mask"] == 0x000F
    assert pipe["bits_align"] == 1
    assert pipe["bits_tlbAccessResult"] == 0b010
    assert pipe["bits_pbmt"] == 0
    assert pipe["bits_paddr"] == 0x1234
    assert pipe["bits_uop_robIdx_value"] == 0x11
    assert req.channel("rar_query_ready")["ready"] == 1
    assert req.channel("raw_query_ready")["ready"] == 1

    # Validated overrides keep the base immutable and reject unknown/out-of-range.
    overridden = LoadUnitS2Request.minimal_load(bits_paddr=0xABCD)
    assert overridden.pipe_in["bits_paddr"] == 0xABCD
    assert req.pipe_in["bits_paddr"] == 0x1234
    with pytest.raises(ValueError, match="unknown field"):
        LoadUnitS2Request.minimal_load(not_a_port=1)
    with pytest.raises(ValueError, match="16-bit unsigned range"):
        LoadUnitS2Request.minimal_load(bits_mask=0x1_0000)
    with pytest.raises(TypeError, match="must be an integer bit-vector value"):
        LoadUnitS2Request.minimal_load(bits_paddr="0x1")

    # Missing/extra channels or fields fail at the transaction boundary.
    complete = req.to_bundle_values()
    missing_field = {ch: dict(values) for ch, values in complete.items()}
    missing_field["pipe_in"].pop("bits_paddr")
    with pytest.raises(ValueError, match="bits_paddr"):
        LoadUnitS2Request.from_channels(missing_field)
    extra_field = {ch: dict(values) for ch, values in complete.items()}
    extra_field["pipe_in"]["not_a_port"] = 0
    with pytest.raises(ValueError, match="not_a_port"):
        LoadUnitS2Request.from_channels(extra_field)
    missing_channel = {ch: dict(values) for ch, values in complete.items()}
    missing_channel.pop("rar_query_ready")
    with pytest.raises(ValueError, match="rar_query_ready"):
        LoadUnitS2Request.from_channels(missing_channel)
    with pytest.raises(KeyError, match="unknown transaction input channel"):
        req.channel("no_such_channel")
    with pytest.raises(KeyError, match="unknown transaction input channel"):
        req.replace_channel("no_such_channel", {})
    with pytest.raises(ValueError, match="unknown field"):
        req.update_fields("pipe_in", not_a_port=1)
    with pytest.raises(ValueError, match="bits_paddr"):
        req.replace_channel("pipe_in", {"valid": 1})


@pytest.mark.selftest
async def test_api_emission_acceptance_response_and_finish_are_distinct(env):
    req = LoadUnitS2Request.minimal_load()
    assert env.ledger == {
        "offered": 0, "accepted": 0, "completed": 0,
        "cancelled": 0, "outstanding": 0,
    }

    outcome = await env.offer(req)
    assert outcome.accepted is True
    assert outcome.uid == 0
    assert outcome.response is None
    assert outcome.cycle_index == 0
    # Emission/acceptance are recorded, but the response is not produced yet.
    assert env.ledger == {
        "offered": 1, "accepted": 1, "completed": 0,
        "cancelled": 0, "outstanding": 1,
    }
    assert env.pending_response_count == 0
    cycles_before = env.checker.cycles
    with pytest.raises(TimeoutError, match="no pending LoadUnitS2 response"):
        await env.receive(timeout_cycles=0)
    assert env.checker.cycles == cycles_before
    assert env.pending_response_count == 0

    response = await env.receive(timeout_cycles=2)
    assert response.uid == 0
    assert response.cycle_index == 1
    assert response.valid == 1
    assert response.expected_valid == 1
    assert response.completed and not response.cancelled
    assert env.ledger == {
        "offered": 1, "accepted": 1, "completed": 1,
        "cancelled": 0, "outstanding": 0,
    }

    # Fixed independent expected values from the verification-spec rules.
    out = response.pipe_out
    assert out["bits_paddr"] == 0x1234
    assert out["bits_vaddr"] == 0x5678
    assert out["bits_fullva"] == 0x5678
    assert out["bits_size"] == 2
    assert out["bits_mask"] == 0x000F
    assert out["bits_uop_pdest"] == 0x77
    assert out["bits_uop_robIdx_value"] == 0x11
    assert out["bits_uop_lqIdx_value"] == 0x21
    assert out["bits_uop_sqIdx_value"] == 0x12
    assert out["bits_uop_isRVC"] == 1
    assert out["bits_entrance"] == 0
    assert out["bits_accessType_instrType"] == 0
    for exc in (5, 4, 19):
        assert out[f"bits_uop_exceptionVec_{exc}"] == 0
    assert out["bits_nc"] == 0
    assert out["bits_mmio"] == 0
    assert out["bits_pmp_mmio"] == 0
    assert out["bits_matchInvalid"] == 0
    assert out["bits_troubleMaker"] == 1
    assert out["bits_causeOrR"] == 0
    assert out["bits_shouldWakeup"] == 1
    assert out["bits_shouldWriteback"] == 1
    assert out["bits_shouldFastReplay"] == 0
    assert out["bits_handledByMSHR"] == 0
    assert out["bits_mshrId"] == 0
    assert out["bits_tlbId"] == 0
    assert out["bits_tlbFull"] == 0
    for cause in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        assert out[f"bits_cause_{cause}"] == 0

    # Same-cycle combinational/query outputs are sampled with the request.
    sample = outcome.sample
    assert sample.field("comb", "unalignTailValid") == 0
    assert sample.field("comb", "dcacheKill") == 0
    assert sample.field("comb", "rrBankConflictFastReplayCandidate") == 0
    assert sample.field("rar_nuke_query", "valid") == 1
    assert sample.field("rar_nuke_query", "bits_dataValid") == 1
    assert sample.field("rar_nuke_query", "bits_paddr") == 0x1234
    assert sample.field("rar_nuke_query", "bits_lqIdx_value") == 0x21
    assert sample.field("rar_nuke_query", "bits_nc") == 0
    assert sample.field("raw_nuke_query", "valid") == 1
    assert sample.field("raw_nuke_query", "bits_dataValid") == 1
    assert sample.field("raw_nuke_query", "bits_mask") == 0x000F
    assert sample.field("raw_nuke_query", "bits_sqIdx_value") == 0x12
    assert sample.field("prefetch_train", "valid") == 0

    # One idle cycle later: payload holds, valid drops, perf_0 pulses at t+2.
    idle_out = (await env.idle(1))[0]
    assert idle_out.sample.field("pipe_out", "valid") == 0
    assert idle_out.sample.field("pipe_out", "bits_paddr") == 0x1234
    assert idle_out.sample.field("perf", "event_0_value") == 1
    assert idle_out.sample.field("perf", "event_1_value") == 0
    assert idle_out.sample.field("perf", "event_2_value") == 0
    assert idle_out.sample.field("perf", "event_3_value") == 0

    result = await env.finish(timeout_cycles=4)
    assert result["ledger"]["accepted"] == 1
    assert result["ledger"]["completed"] == 1
    assert result["ledger"]["cancelled"] == 0
    assert result["ledger"]["outstanding"] == 0
    assert result["checked_fields"] > 0


@pytest.mark.selftest
async def test_api_finish_requires_response_consumption_and_rejects_idle_offer(env):
    # A valid=0 request is not emitted through offer; cycle/ledger stay unchanged.
    with pytest.raises(ValueError, match="pipe_in.valid=1"):
        await env.offer(LoadUnitS2Request.minimal_load(valid=0))
    assert env.checker.cycles == 0
    assert env.ledger["offered"] == 0 and env.ledger["accepted"] == 0

    await env.offer(LoadUnitS2Request.minimal_load())
    cycles_before = env.checker.cycles
    with pytest.raises(AssertionError, match="still awaits response"):
        await env.finish(timeout_cycles=4)
    assert env.checker.cycles == cycles_before

    # Settle the pending response into the queue; finish still requires consume.
    await env.idle(1)
    assert env.pending_response_count == 1
    with pytest.raises(AssertionError, match="unconsumed LoadUnitS2 response"):
        await env.finish(timeout_cycles=4)
    assert env.pending_response_count == 1

    response = await env.receive(timeout_cycles=0)
    assert response.uid == 0 and response.valid == 1
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"]["completed"] == 1
    assert result["ledger"]["outstanding"] == 0
