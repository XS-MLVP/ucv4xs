"""Real DUT basic transaction API functional tests for LoadUnitS2 (role: api).

These tests drive only the transaction API in `env/__init__.py` over the
registered native DUT and associate each case with declared verification
scenarios.  Fixed expected values below come from the recorded contract rules
in docs/spec/verification/LoadUnitS2.md (all inferred/open until an independent
owner specification is provided); the environment cycle checker additionally
compares every projected output field against the independent candidate model.
"""

import pytest

from transactions import LoadUnitS2Request


PASSTHROUGH_CHECK_FIELDS = (
    "bits_entrance",
    "bits_accessType_instrType",
    "bits_accessType_pftType",
    "bits_accessType_pftCoh",
    "bits_uop_isRVC",
    "bits_uop_ftqPtr_flag",
    "bits_uop_ftqPtr_value",
    "bits_uop_ftqOffset",
    "bits_uop_fuOpType",
    "bits_uop_rfWen",
    "bits_uop_fpWen",
    "bits_uop_vecWen",
    "bits_uop_v0Wen",
    "bits_uop_pdest",
    "bits_uop_robIdx_flag",
    "bits_uop_robIdx_value",
    "bits_uop_robIdx_isFormer",
    "bits_uop_lqIdx_flag",
    "bits_uop_lqIdx_value",
    "bits_uop_sqIdx_first_flag",
    "bits_uop_sqIdx_second_flag",
    "bits_uop_sqIdx_value",
    "bits_vaddr",
    "bits_fullva",
    "bits_size",
    "bits_mask",
    "bits_paddr",
    "bits_unalignHead",
    "bits_tlbException_vaNeedExt",
    "bits_tlbException_isHyper",
    "bits_gpaddr",
    "bits_isForVSnonLeafPTE",
    "bits_replayQueueIdx",
    "bits_specialModeReplay",
    "bits_uncacheReplay",
    "bits_ncReplay",
)


def _assert_baseline_response(response, request, *, uid, cycle_index):
    """Check one accepted minimal-load response from fixed contract values."""
    assert response.uid == uid
    assert response.cycle_index == cycle_index
    assert response.valid == 1
    assert response.expected_valid == 1
    assert response.completed is True
    assert response.cancelled is False
    assert response.input_identity == request.pipe_identity()

    out = response.pipe_out
    for field in PASSTHROUGH_CHECK_FIELDS:
        expected = request.pipe_in[field]
        assert out[field] == expected, (
            f"passthrough {field}: expected={expected:#x}, observed={out[field]:#x}"
        )
    assert out["bits_paddr"] == request.pipe_in["bits_paddr"]
    assert out["bits_vaddr"] == request.pipe_in["bits_vaddr"]
    assert out["bits_fullva"] == request.pipe_in["bits_fullva"]
    assert out["bits_size"] == request.pipe_in["bits_size"]
    assert out["bits_mask"] == request.pipe_in["bits_mask"]
    assert out["bits_uop_pdest"] == request.pipe_in["bits_uop_pdest"]
    assert out["bits_uop_robIdx_value"] == request.pipe_in["bits_uop_robIdx_value"]
    assert out["bits_uop_lqIdx_value"] == request.pipe_in["bits_uop_lqIdx_value"]
    assert out["bits_uop_sqIdx_value"] == request.pipe_in["bits_uop_sqIdx_value"]
    assert out["bits_uop_isRVC"] == request.pipe_in["bits_uop_isRVC"]

    # Recomputed fields for the no-fault, no-forward, normal-load baseline.
    for exc in (3, 4, 5, 6, 7, 13, 15, 19, 21, 23):
        assert out[f"bits_uop_exceptionVec_{exc}"] == 0
    assert out["bits_uop_trigger"] == request.pipe_in["bits_uop_trigger"]
    assert out["bits_nc"] == 0
    assert out["bits_mmio"] == 0
    assert out["bits_pmp_mmio"] == 0
    assert out["bits_matchInvalid"] == 0
    assert out["bits_mshrId"] == 0
    assert out["bits_handledByMSHR"] == 0
    assert out["bits_tlbId"] == 0
    assert out["bits_tlbFull"] == 0
    assert out["bits_troubleMaker"] == 1
    assert out["bits_causeOrR"] == 0
    assert out["bits_shouldFastReplay"] == 0
    assert out["bits_rrBankConflictFastReplay"] == 0
    assert out["bits_rrBankConflictFastReplayGrant"] == 0
    assert out["bits_shouldWakeup"] == 1
    assert out["bits_shouldWriteback"] == 1
    for cause in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        assert out[f"bits_cause_{cause}"] == 0


def _assert_same_cycle_baseline_queries(outcome, request):
    """Check the fixed same-cycle combinational and query outputs."""
    sample = outcome.sample
    assert sample.field("comb", "unalignTailValid") == 0
    assert sample.field("comb", "dcacheKill") == 0
    assert sample.field("comb", "rrBankConflictFastReplayCandidate") == 0
    assert sample.field("prefetch_train", "valid") == 0

    rar = sample.channel("rar_nuke_query")
    assert rar["valid"] == 1
    assert rar["bits_dataValid"] == 1
    assert rar["bits_paddr"] == request.pipe_in["bits_paddr"]
    assert rar["bits_robIdx_value"] == request.pipe_in["bits_uop_robIdx_value"]
    assert rar["bits_lqIdx_value"] == request.pipe_in["bits_uop_lqIdx_value"]
    assert rar["bits_nc"] == 0

    raw = sample.channel("raw_nuke_query")
    assert raw["valid"] == 1
    assert raw["bits_dataValid"] == 1
    assert raw["bits_paddr"] == request.pipe_in["bits_paddr"]
    assert raw["bits_sqIdx_value"] == request.pipe_in["bits_uop_sqIdx_value"]
    assert raw["bits_mask"] == request.pipe_in["bits_mask"]
    assert raw["bits_isRVC"] == request.pipe_in["bits_uop_isRVC"]


@pytest.mark.api
@pytest.mark.scenario("S-PIPE-ADV-NORMAL")
@pytest.mark.scenario("S-PAYLOAD-PASS-THROUGH")
@pytest.mark.scenario("S-QUERY-REQ")
async def test_api_minimal_load_acceptance_first_response_and_finish(env):
    """Offer one minimal legal load, check acceptance, first t+1 response and finish."""
    request = LoadUnitS2Request.minimal_load()
    assert request.validate_domain() is request
    assert env.ledger == {
        "offered": 0, "accepted": 0, "completed": 0,
        "cancelled": 0, "outstanding": 0,
    }

    outcome = await env.offer(request)
    assert outcome.cycle_index == 0
    assert outcome.accepted is True
    assert outcome.uid == 0
    assert outcome.response is None
    # Emission and acceptance are recorded, but the contract response is not ready.
    assert env.ledger == {
        "offered": 1, "accepted": 1, "completed": 0,
        "cancelled": 0, "outstanding": 1,
    }
    assert env.checker.cycles == 1
    assert env.checker.status.checked == 1
    assert env.pending_response_count == 0
    _assert_same_cycle_baseline_queries(outcome, request)

    # The first contractual response point is t+1: zero budget must not advance.
    with pytest.raises(TimeoutError, match="no pending LoadUnitS2 response"):
        await env.receive(timeout_cycles=0)
    assert env.checker.cycles == 1
    assert env.pending_response_count == 0

    response = await env.receive(timeout_cycles=1)
    assert env.checker.cycles == 2
    _assert_baseline_response(response, request, uid=0, cycle_index=1)
    assert env.last_outcome.sample.field("pipe_out", "valid") == 1
    assert env.last_outcome.sample.field("pipe_out", "bits_paddr") == 0x1234

    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 1, "accepted": 1, "completed": 1,
        "cancelled": 0, "outstanding": 0,
    }
    assert result["cycles"] == 2
    assert result["checked_fields"] > 0
    assert result["scoreboard"].failed == 0


@pytest.mark.api
@pytest.mark.scenario("S-PAYLOAD-HOLD-IDLE")
@pytest.mark.scenario("S-PERF-PULSES")
async def test_api_idle_payload_hold_and_two_stage_perf(env):
    """Check payload hold through idle cycles and the two-cycle perf pulse."""
    first = LoadUnitS2Request.minimal_load(
        bits_paddr=0x2468,
        bits_vaddr=0x1357,
        bits_fullva=0x1357,
        bits_uop_pdest=0x5A,
        bits_uop_robIdx_value=0x2A,
        bits_uop_lqIdx_value=0x35,
        bits_uop_sqIdx_value=0x29,
    )
    await env.offer(first)
    response = await env.receive(timeout_cycles=1)
    _assert_baseline_response(response, first, uid=0, cycle_index=1)

    first_payload = env.last_outcome.sample.channel("pipe_out")
    assert first_payload["valid"] == 1
    assert first_payload["bits_paddr"] == 0x2468
    assert first_payload["bits_uop_pdest"] == 0x5A

    # After one idle input cycle the output valid drops while payload holds;
    # at the second edge after the event the perf_0 pulse is checked.
    hold1 = (await env.idle(1))[0]
    hold1_out = hold1.sample.channel("pipe_out")
    assert hold1_out["valid"] == 0
    for field in ("bits_paddr", "bits_vaddr", "bits_fullva", "bits_uop_pdest",
                  "bits_uop_robIdx_value", "bits_uop_lqIdx_value", "bits_uop_sqIdx_value"):
        assert hold1_out[field] == first_payload[field], field
    assert hold1.sample.field("perf", "event_0_value") == 1
    assert hold1.sample.field("perf", "event_1_value") == 0
    assert hold1.sample.field("perf", "event_2_value") == 0
    assert hold1.sample.field("perf", "event_3_value") == 0

    hold2 = (await env.idle(1))[0]
    hold2_out = hold2.sample.channel("pipe_out")
    assert hold2_out["valid"] == 0
    for field in ("bits_paddr", "bits_vaddr", "bits_fullva", "bits_uop_pdest",
                  "bits_uop_robIdx_value", "bits_uop_lqIdx_value", "bits_uop_sqIdx_value"):
        assert hold2_out[field] == first_payload[field], field
    assert hold2.sample.field("perf", "event_0_value") == 0
    assert hold2.sample.field("perf", "event_1_value") == 0
    assert hold2.sample.field("perf", "event_2_value") == 0
    assert hold2.sample.field("perf", "event_3_value") == 0

    # A new distinct load after idle cycles updates the held payload.
    second = LoadUnitS2Request.minimal_load(
        bits_paddr=0x3A5C,
        bits_vaddr=0x0F1E,
        bits_fullva=0x0F1E,
        bits_uop_pdest=0x6B,
        bits_uop_robIdx_value=0x3B,
        bits_uop_lqIdx_value=0x46,
        bits_uop_sqIdx_value=0x3A,
    )
    await env.offer(second)
    response2 = await env.receive(timeout_cycles=1)
    _assert_baseline_response(response2, second, uid=1, cycle_index=5)
    assert env.last_outcome.sample.field("pipe_out", "valid") == 1
    assert env.last_outcome.sample.field("pipe_out", "bits_paddr") == 0x3A5C
    assert env.last_outcome.sample.field("pipe_out", "bits_uop_pdest") == 0x6B

    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 2, "accepted": 2, "completed": 2,
        "cancelled": 0, "outstanding": 0,
    }
    assert result["cycles"] == 6
    assert result["scoreboard"].failed == 0


@pytest.mark.api
@pytest.mark.scenario("S-PIPE-ADV-NORMAL")
async def test_api_consecutive_loads_keep_one_cycle_latency_and_order(env):
    """Offer back-to-back valid loads and settle responses in identity order."""
    req_a = LoadUnitS2Request.minimal_load(
        bits_paddr=0x1110,
        bits_vaddr=0x0100,
        bits_fullva=0x0100,
        bits_uop_pdest=0x21,
        bits_uop_robIdx_value=0x31,
        bits_uop_lqIdx_value=0x41,
        bits_uop_sqIdx_value=0x21,
    )
    req_b = LoadUnitS2Request.minimal_load(
        bits_paddr=0x2220,
        bits_vaddr=0x0200,
        bits_fullva=0x0200,
        bits_uop_pdest=0x42,
        bits_uop_robIdx_value=0x32,
        bits_uop_lqIdx_value=0x42,
        bits_uop_sqIdx_value=0x22,
    )
    out_a = await env.offer(req_a)
    assert out_a.uid == 0 and out_a.accepted is True and out_a.response is None
    out_b = await env.offer(req_b)
    assert out_b.uid == 1 and out_b.accepted is True
    assert env.ledger == {
        "offered": 2, "accepted": 2, "completed": 1,
        "cancelled": 0, "outstanding": 1,
    }
    # At cycle 1 the registered output answers request A (one-cycle latency).
    assert out_b.sample.field("pipe_out", "valid") == 1
    assert out_b.sample.field("pipe_out", "bits_paddr") == 0x1110
    assert out_b.sample.field("pipe_out", "bits_uop_pdest") == 0x21
    assert env.pending_response_count == 1

    first = await env.receive(timeout_cycles=0)
    _assert_baseline_response(first, req_a, uid=0, cycle_index=1)

    # B's response is checked at the first possible next edge (cycle 2).
    second = await env.receive(timeout_cycles=1)
    _assert_baseline_response(second, req_b, uid=1, cycle_index=2)
    assert env.last_outcome.sample.field("pipe_out", "valid") == 1
    assert env.last_outcome.sample.field("pipe_out", "bits_paddr") == 0x2220

    # A finite idle tail produces no extra valid and keeps B's payload held.
    tail = (await env.idle(1))[0]
    assert tail.sample.field("pipe_out", "valid") == 0
    assert tail.sample.field("pipe_out", "bits_paddr") == 0x2220
    assert tail.sample.field("pipe_out", "bits_uop_pdest") == 0x42

    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 2, "accepted": 2, "completed": 2,
        "cancelled": 0, "outstanding": 0,
    }
    assert result["cycles"] == 4
    assert result["scoreboard"].failed == 0


@pytest.mark.api
@pytest.mark.scenario("S-QUERY-NACK")
@pytest.mark.scenario("S-CAUSE-NACK-9-10")
@pytest.mark.parametrize(
    "rar_ready,raw_ready,cause_9,cause_10",
    [(0, 1, 1, 0), (1, 0, 0, 1)],
    ids=["rar-nack", "raw-nack"],
)
async def test_api_query_nack_sets_matching_cause_and_stat_fields(
    env, rar_ready, raw_ready, cause_9, cause_10
):
    """A query nack must set cause_9/cause_10 independently and suppress wakeup."""
    request = LoadUnitS2Request.minimal_load().update_fields(
        "rar_query_ready", ready=rar_ready
    )
    request = request.update_fields("raw_query_ready", ready=raw_ready)

    outcome = await env.offer(request)
    assert outcome.accepted is True and outcome.uid == 0
    sample = outcome.sample
    assert sample.field("rar_nuke_query", "valid") == 1
    assert sample.field("raw_nuke_query", "valid") == 1
    assert sample.field("rar_nuke_query", "bits_dataValid") == 1
    assert sample.field("raw_nuke_query", "bits_dataValid") == 1
    assert sample.field("comb", "dcacheKill") == 0
    assert sample.field("prefetch_train", "valid") == 0

    response = await env.receive(timeout_cycles=1)
    assert response.uid == 0
    assert response.cycle_index == 1
    assert response.valid == 1
    assert response.completed is True and response.cancelled is False
    out = response.pipe_out
    assert out["bits_troubleMaker"] == 1
    assert out["bits_causeOrR"] == 1
    assert out["bits_cause_9"] == cause_9
    assert out["bits_cause_10"] == cause_10
    assert out["bits_cause_0"] == 0
    assert out["bits_cause_1"] == 0
    assert out["bits_cause_2"] == 0
    assert out["bits_cause_3"] == 0
    assert out["bits_cause_4"] == 0
    assert out["bits_cause_5"] == 0
    assert out["bits_cause_6"] == 0
    assert out["bits_cause_8"] == 0
    assert out["bits_cause_11"] == 0
    assert out["bits_shouldWakeup"] == 0
    assert out["bits_shouldWriteback"] == 0
    assert out["bits_shouldFastReplay"] == 0
    assert out["bits_paddr"] == request.pipe_in["bits_paddr"]

    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 1, "accepted": 1, "completed": 1,
        "cancelled": 0, "outstanding": 0,
    }
    assert result["cycles"] == 2
    assert result["scoreboard"].failed == 0
