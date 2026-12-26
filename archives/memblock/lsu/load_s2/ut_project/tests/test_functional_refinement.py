"""Functional-point refinement tests for LoadUnitS2 coverage closure.

Each test drives only validated LoadUnitS2Request transactions through the
environment API.  Every cycle is compared by the independent model/checker in
env/__init__.py; the explicit assertions below document the functional point
being exercised.  Scenarios are legal candidates from the verification spec
(producer encoding contracts remain inferred/open per S2-LEGAL-DOMAIN).
"""

import pytest

from transactions import LoadUnitS2Request


def _apply(request, updates):
    for channel, values in updates.items():
        request = request.update_fields(channel, **values)
    return request


def _mask_fields(mask):
    return {f"bits_forwardMask_{index}": (mask >> index) & 1 for index in range(16)}


async def _run(env, requests, *, extra_idles=2):
    outcomes = [await env.drive(request) for request in requests]
    for _ in range(extra_idles):
        outcomes.append(await env.drive(LoadUnitS2Request.idle()))
    responses = []
    while env.pending_response_count:
        responses.append(await env.receive())
    result = await env.finish(timeout_cycles=4)
    assert result["scoreboard"].failed == 0
    return outcomes, responses, result


def _zero_payload_request():
    return LoadUnitS2Request.minimal_load(
        bits_paddr=0,
        bits_vaddr=0,
        bits_fullva=0,
        bits_uop_robIdx_value=0,
        bits_uop_lqIdx_value=0,
        bits_uop_sqIdx_value=0,
        bits_replayQueueIdx=0,
        bits_entrance=0,
        bits_size=0,
        bits_accessType_instrType=0,
        bits_accessType_pftType=0,
        bits_uop_trigger=0,
    )


@pytest.mark.scenario("S-PAYLOAD-PASS-THROUGH")
@pytest.mark.scenario("S-RESET-ASYNC-CLEAR")
async def test_zero_payload_fields_and_reset_payload_observation(env):
    """Zero payload fields cover zero-value bins and reset payload observation."""
    zero_request = _zero_payload_request()
    assert zero_request.pipe_in["bits_paddr"] == 0
    outcome0 = await env.drive(zero_request)
    outcome1 = await env.drive(LoadUnitS2Request.idle())
    outcome2 = await env.drive(LoadUnitS2Request.idle())
    assert outcome0.accepted is True
    out = outcome1.sample.channel("pipe_out")
    assert out["valid"] == 1
    assert out["bits_paddr"] == 0 and out["bits_vaddr"] == 0 and out["bits_fullva"] == 0
    assert out["bits_uop_robIdx_value"] == 0
    assert out["bits_uop_lqIdx_value"] == 0
    assert out["bits_uop_sqIdx_value"] == 0
    assert out["bits_replayQueueIdx"] == 0
    assert out["bits_entrance"] == 0 and out["bits_size"] == 0
    assert out["bits_accessType_instrType"] == 0
    assert out["bits_accessType_pftType"] == 0
    assert out["bits_uop_trigger"] == 0
    # Hold after valid compares identical held payload on the next idle cycle.
    held = outcome2.sample.channel("pipe_out")
    assert held["valid"] == 0
    for field in (
        "bits_paddr", "bits_vaddr", "bits_fullva", "bits_mask", "bits_size",
        "bits_entrance", "bits_accessType_instrType", "bits_uop_robIdx_value",
        "bits_uop_lqIdx_value", "bits_uop_sqIdx_value", "bits_replayQueueIdx",
    ):
        assert held[field] == out[field], field
    while env.pending_response_count:
        await env.receive()
    # Reset keeps payload registers (no reset branch); observe zero values only.
    await env.reset(cycles=1)
    await env.drive(LoadUnitS2Request.idle())
    await env.drive(LoadUnitS2Request.idle())
    while env.pending_response_count:
        await env.receive()
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 1, "accepted": 1, "completed": 1,
        "cancelled": 0, "outstanding": 0,
    }
    assert result["scoreboard"].failed == 0


def _quiet_zero_payload_request():
    return LoadUnitS2Request.minimal_load(
        bits_paddr=0,
        bits_vaddr=0,
        bits_fullva=0,
        bits_uop_robIdx_value=0,
        bits_uop_lqIdx_value=0,
        bits_uop_sqIdx_value=0,
        bits_replayQueueIdx=0,
        bits_entrance=0,
        bits_size=0,
        bits_mask=0,
        bits_accessType_instrType=0,
        bits_accessType_pftType=0,
        bits_uop_trigger=0,
        bits_uncacheReplay=1,
        bits_ncReplay=0,
        bits_shouldFastReplay=1,
    )


@pytest.mark.scenario("S-RESET-ASYNC-CLEAR")
@pytest.mark.scenario("S-PAYLOAD-HOLD-IDLE")
async def test_reset_payload_zero_observation(env):
    """Observe all-zero registered payload across reset assertion and release."""
    request = _quiet_zero_payload_request()
    outcome0 = await env.drive(request)
    outcome1 = await env.drive(LoadUnitS2Request.idle())
    outcome2 = await env.drive(LoadUnitS2Request.idle())
    assert outcome0.accepted is True
    out = outcome1.sample.channel("pipe_out")
    assert out["valid"] == 1
    assert out["bits_troubleMaker"] == 0
    assert out["bits_shouldWakeup"] == 0
    assert out["bits_shouldWriteback"] == 0
    assert out["bits_causeOrR"] == 0
    assert out["bits_paddr"] == 0 and out["bits_mask"] == 0 and out["bits_size"] == 0
    assert outcome2.sample.channel("pipe_out")["bits_shouldWakeup"] == 0
    while env.pending_response_count:
        await env.receive()
    await env.reset(cycles=1)
    await env.drive(LoadUnitS2Request.idle())
    await env.drive(LoadUnitS2Request.idle())
    while env.pending_response_count:
        await env.receive()
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"]["completed"] == 1
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-RESET-ASYNC-CLEAR")
async def test_reset_release_first_valid_transaction(env):
    """The first cycle after reset release can carry a valid load transaction."""
    release_request = LoadUnitS2Request.minimal_load()
    await env.reset(cycles=1, release_request=release_request)
    release_outcome = env.last_outcome
    assert release_outcome.sample.field("clock_reset", "reset") == 0
    assert release_outcome.sample.field("pipe_in", "valid") == 1
    assert release_outcome.accepted is True
    await env.idle(2)
    responses = []
    while env.pending_response_count:
        responses.append(await env.receive())
    assert len(responses) == 1
    assert responses[0].valid == 1
    assert responses[0].pipe_out["bits_paddr"] == release_request.pipe_in["bits_paddr"]
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"]["accepted"] == 1
    assert result["ledger"]["completed"] == 1
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-PAYLOAD-KILL-WRITE")
async def test_payload_kill_writes_identical_payload_and_suppresses_valid(env):
    """A killed valid request still writes identical payload while valid is low."""
    base = LoadUnitS2Request.minimal_load()
    killed = base.update_fields(
        "redirect",
        valid=1, bits_level=1,
        bits_robIdx_flag=base.pipe_in["bits_uop_robIdx_flag"],
        bits_robIdx_value=base.pipe_in["bits_uop_robIdx_value"],
        bits_robIdx_isFormer=base.pipe_in["bits_uop_robIdx_isFormer"],
    )
    outcomes, responses, result = await _run(env, [base, killed])
    assert len(responses) == 2
    assert responses[0].valid == 1
    assert responses[1].valid == 0 and responses[1].cancelled is True
    assert responses[1].expected_valid == 0
    assert responses[1].pipe_out["bits_paddr"] == responses[0].pipe_out["bits_paddr"]
    assert responses[1].pipe_out["bits_uop_robIdx_value"] == base.pipe_in["bits_uop_robIdx_value"]
    assert outcomes[1].sample.field("comb", "dcacheKill") == 1
    assert result["ledger"] == {
        "offered": 2, "accepted": 2, "completed": 1,
        "cancelled": 1, "outstanding": 0,
    }


@pytest.mark.scenario("S-FWD-COVER-FULL")
@pytest.mark.scenario("S-FWD-PARTIAL-BOUNDARY")
async def test_forward_store_and_mshr_full_and_three_terms(env):
    """Store union and MSHR full coverage with and without TLD term."""
    base = LoadUnitS2Request.minimal_load()
    store_mshr = _apply(base, {
        "sq_forward": {"valid": 1, **_mask_fields(0x000F)},
        "mshr_forward": {"valid": 1, **_mask_fields(0x000F)},
    })
    all_three = _apply(store_mshr, {"tld_forward": {"valid": 1}})
    outcomes, responses, result = await _run(env, [store_mshr, all_three])
    assert len(responses) == 2
    for response in responses:
        assert response.valid == 1
        assert response.pipe_out["bits_causeOrR"] == 0
        assert response.pipe_out["bits_shouldWakeup"] == 1
    assert outcomes[0].sample.field("rar_nuke_query", "bits_dataValid") == 1
    assert outcomes[1].sample.field("rar_nuke_query", "bits_dataValid") == 1
    assert outcomes[1].sample.field("raw_nuke_query", "bits_dataValid") == 1
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-AF-PMP-LD")
@pytest.mark.scenario("S-AF-SOURCES")
@pytest.mark.parametrize(
    "case_id,fu_op_type,tlb_access,expected_exc5",
    [
        ("instr-nonhlvx-hit", 0x000, 0b010, 0),
        ("instr-nonhlvx-miss", 0x000, 0b000, 0),
        ("instr-hlvx-miss", 0x060, 0b000, 0),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_pmp_instr_nonhlvx_and_hlvx_miss_do_not_set_af(
    env, case_id, fu_op_type, tlb_access, expected_exc5
):
    """Non-HLVX instruction PMP and TLB-miss HLVX do not raise AF on either side."""
    request = LoadUnitS2Request.minimal_load(
        bits_uop_fuOpType=fu_op_type, bits_tlbAccessResult=tlb_access
    )
    request = _apply(request, {"pmp": {"instr": 1, "ld": 0}})
    outcomes, responses, result = await _run(env, [request])
    assert len(responses) == 1
    assert responses[0].valid == 1
    assert responses[0].pipe_out["bits_uop_exceptionVec_5"] == expected_exc5
    assert responses[0].pipe_out["bits_troubleMaker"] == 1
    assert result["scoreboard"].failed == 0


@pytest.mark.uncertain(
    reason="S-AF-PMP-HLVX summary omits the HLVX term while RTL/Scala include it; observed value recorded without judging either side",
    reference="ut_project/docs/spec/verification/LoadUnitS2.md#4",
)
@pytest.mark.scenario("S-AF-PMP-HLVX")
async def test_pmp_instr_hlvx_hit_conflict_observation(env):
    """Drive the deferred HLVX-hit sample and check only unaffected fields."""
    request = LoadUnitS2Request.minimal_load(
        bits_uop_fuOpType=0x060, bits_tlbAccessResult=0b010
    )
    request = _apply(request, {"pmp": {"instr": 1, "ld": 0}})
    outcomes, responses, result = await _run(env, [request])
    assert len(responses) == 1
    assert responses[0].valid == 1
    assert responses[0].pipe_out["bits_shouldWakeup"] == 0
    assert responses[0].pipe_out["bits_shouldWriteback"] == 1
    assert outcomes[0].sample.field("comb", "dcacheKill") == 1
    # Conflicted bit is recorded as an observation (either side of the conflict).
    assert responses[0].pipe_out["bits_uop_exceptionVec_5"] in (0, 1)
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-HWE-SOURCES")
async def test_hwe_multiple_sources_simultaneously(env):
    """Two independent HWE sources active in the same request."""
    request = _apply(LoadUnitS2Request.minimal_load(), {
        "mshr_forward": {"valid": 1, "bits_corrupt": 1, "bits_denied": 0},
        "tld_forward": {"valid": 1, "bits_corrupt": 1, "bits_denied": 0},
    })
    outcomes, responses, result = await _run(env, [request])
    assert len(responses) == 1
    assert responses[0].valid == 1
    assert responses[0].pipe_out["bits_uop_exceptionVec_19"] == 1
    assert responses[0].pipe_out["bits_shouldWriteback"] == 1
    assert outcomes[0].sample.field("comb", "dcacheKill") == 1
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-CAUSE-TROUBLEMAKER")
@pytest.mark.parametrize(
    "case_id,pipe_updates,expected_tm",
    [
        ("it20-exc1-mmioreplay1", {"bits_uop_exceptionVec_3": 1, "bits_uncacheReplay": 1, "bits_ncReplay": 0}, 0),
        ("it21-exc0-mmioreplay1", {"bits_accessType_instrType": 4, "bits_uncacheReplay": 1, "bits_ncReplay": 0}, 0),
        ("it21-exc1-mmioreplay0", {"bits_accessType_instrType": 4, "bits_uop_exceptionVec_3": 1}, 0),
        ("it21-exc1-mmioreplay1", {"bits_accessType_instrType": 4, "bits_uop_exceptionVec_3": 1, "bits_uncacheReplay": 1, "bits_ncReplay": 0}, 0),
        ("it21-trigger-noexc", {"bits_accessType_instrType": 4, "bits_uop_trigger": 1}, 0),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_cause_gating_combo_missing_cases(env, case_id, pipe_updates, expected_tm):
    """Complete the 8 troubleMaker gating combinations (it2 x exception x mmioReplay)."""
    request = LoadUnitS2Request.minimal_load(**pipe_updates)
    outcomes, responses, result = await _run(env, [request])
    assert len(responses) == 1
    assert responses[0].pipe_out["bits_troubleMaker"] == expected_tm
    assert responses[0].pipe_out["bits_causeOrR"] == 0
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-CAUSE-SPECIAL-CAUSE3")
async def test_cause3_special_under_tm0_and_tlb_miss(env):
    """specialModeReplay sets cause_3 while troubleMaker is 0 under TLB miss."""
    request = LoadUnitS2Request.minimal_load(
        bits_uop_exceptionVec_3=1,
        bits_tlbAccessResult=0b110,
        bits_specialModeReplay=1,
    )
    outcomes, responses, result = await _run(env, [request])
    assert len(responses) == 1
    assert responses[0].pipe_out["bits_troubleMaker"] == 0
    assert responses[0].pipe_out["bits_cause_3"] == 1
    assert responses[0].pipe_out["bits_specialModeReplay"] == 1
    assert outcomes[0].sample.field("comb", "dcacheKill") == 1
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-CAUSE-STORE-PATHS")
@pytest.mark.scenario("S-CAUSE-STORE-UNCACHE0")
@pytest.mark.parametrize("combo", list(range(16)))
async def test_store_cause_bits_all_combinations(env, combo):
    """All 16 cause_0/1/2/4 combinations from SQ forward and uncache classification."""
    c0 = (combo >> 0) & 1
    c1 = (combo >> 1) & 1
    c2 = (combo >> 2) & 1
    c4 = (combo >> 3) & 1
    request = LoadUnitS2Request.minimal_load(
        bits_pbmt=1 if c0 else 0,
        bits_uop_storeSetHit=c2,
    )
    request = _apply(request, {
        "sq_forward": {
            "valid": 1,
            "bits_forwardInvalid": c1,
            "bits_addrInvalid_valid": c2,
            "bits_dataInvalid_valid": c4,
        },
    })
    outcomes, responses, result = await _run(env, [request])
    out = responses[0].pipe_out
    assert out["bits_cause_0"] == c0
    assert out["bits_cause_1"] == c1
    assert out["bits_cause_2"] == c2
    assert out["bits_cause_4"] == c4
    assert out["bits_causeOrR"] == int(any((c0, c1, c2, c4)))
    assert out["bits_shouldWakeup"] == int(not any((c0, c1, c2, c4)))
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-CAUSE-MEM-NEEDDC")
@pytest.mark.parametrize("combo", list(range(8)))
async def test_mem_cause_bits_all_combinations(env, combo):
    """All 8 cause_5/6/8 combinations with needDCacheAccess=1 and isolated triggers."""
    c5 = (combo >> 0) & 1
    c6 = (combo >> 1) & 1
    c8 = (combo >> 2) & 1
    request = _apply(LoadUnitS2Request.minimal_load(), {
        "dcache_ctrl": {"mshrNack": c5, "bankConflict": c8},
        "dcache_resp": {"bits_miss": c6},
    })
    outcomes, responses, result = await _run(env, [request])
    out = responses[0].pipe_out
    assert out["bits_cause_5"] == c5
    assert out["bits_cause_6"] == c6
    assert out["bits_cause_8"] == c8
    assert out["bits_causeOrR"] == int(any((c5, c6, c8)))
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-CAUSE-NUKE-MATCH")
async def test_nuke_both_sta_requests_match_effective(env):
    """Both STA nuke requests matching simultaneously set cause_11."""
    request = LoadUnitS2Request.minimal_load()
    pipe = request.pipe_in
    common = {
        "bits_robIdx_flag": pipe["bits_uop_robIdx_flag"],
        "bits_robIdx_value": pipe["bits_uop_robIdx_value"],
        "bits_robIdx_isFormer": 1,
        "bits_paddr": pipe["bits_paddr"],
        "bits_mask": 1,
    }
    request = _apply(request, {
        "sta_nuke_query": {
            "req0_valid": 1, **{f"req0_{k}": v for k, v in common.items()},
            "req1_valid": 1, **{f"req1_{k}": v for k, v in common.items()},
        },
    })
    outcomes, responses, result = await _run(env, [request])
    out = responses[0].pipe_out
    assert out["bits_cause_11"] == 1
    assert out["bits_causeOrR"] == 1
    assert out["bits_shouldFastReplay"] == 1
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-CAUSE-NUKE-AGE")
@pytest.mark.parametrize(
    "case_id,in_flag,in_value,req_flag,req_value",
    [
        ("same_idx_same_former", 0, 0x11, 0, 0x11),
        ("wrap_value_boundary_older", 0, 0, 1, 7),
        ("wrap_value_boundary_not_older", 0, 7, 1, 0),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_nuke_age_boundary_classes(env, case_id, in_flag, in_value, req_flag, req_value):
    """ROB index ring age/isFormer boundary samples are observed with a valid STA request."""
    request = LoadUnitS2Request.minimal_load(
        bits_uop_robIdx_flag=in_flag,
        bits_uop_robIdx_value=in_value,
        bits_uop_robIdx_isFormer=0,
    )
    request = _apply(request, {
        "sta_nuke_query": {
            "req0_valid": 1,
            "req0_bits_robIdx_flag": req_flag,
            "req0_bits_robIdx_value": req_value,
            "req0_bits_robIdx_isFormer": 0,
            "req0_bits_paddr": 0,
            "req0_bits_mask": 0,
        },
    })
    outcomes, responses, result = await _run(env, [request])
    out = responses[0].pipe_out
    assert out["bits_cause_11"] == 0
    assert out["bits_troubleMaker"] == 1
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-QUERY-NACK")
@pytest.mark.scenario("S-CAUSE-NACK-9-10")
async def test_query_both_nack_sets_cause9_and_cause10(env):
    """Both RAR and RAW ready=0 produce simultaneous nack causes."""
    request = _apply(LoadUnitS2Request.minimal_load(), {
        "rar_query_ready": {"ready": 0},
        "raw_query_ready": {"ready": 0},
    })
    outcomes, responses, result = await _run(env, [request])
    assert outcomes[0].sample.field("rar_nuke_query", "valid") == 1
    assert outcomes[0].sample.field("raw_nuke_query", "valid") == 1
    assert outcomes[0].sample.field("rar_nuke_query", "bits_dataValid") == 1
    out = responses[0].pipe_out
    assert out["bits_cause_9"] == 1
    assert out["bits_cause_10"] == 1
    assert out["bits_causeOrR"] == 1
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-FAST-ELIG")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates",
    [
        ("pipe_label", {"bits_fastReplayNukeFirst": 1}, {}),
        (
            "sta0_sqidx_match",
            {"bits_uop_storeSetHit": 1, "bits_uop_waitSqIdx_value": 5},
            {"sta_nuke_query": {"req0_valid": 1, "req0_bits_sqIdx_value": 5}},
        ),
        (
            "sta1_sqidx_match",
            {"bits_uop_storeSetHit": 1, "bits_uop_waitSqIdx_value": 5},
            {"sta_nuke_query": {"req1_valid": 1, "req1_bits_sqIdx_value": 5}},
        ),
        (
            "multiple",
            {"bits_uop_storeSetHit": 1, "bits_uop_waitSqIdx_value": 5, "bits_fastReplayNukeFirst": 1},
            {"sta_nuke_query": {"req0_valid": 1, "req0_bits_sqIdx_value": 5}},
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_fast_replay_nuke_first_sources(env, case_id, pipe_updates, channel_updates):
    """All nukeFirst source combinations (STA sqIdx matches and pipe label)."""
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    outcomes, responses, result = await _run(env, [request])
    out = responses[0].pipe_out
    assert out["bits_troubleMaker"] == 1
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-FAST-ELIG")
@pytest.mark.parametrize(
    "case_id,slots",
    [
        ("current1", {"current_1_valid": 1}),
        ("previous0", {"previous_0_valid": 1}),
        ("previous1", {"previous_1_valid": 1}),
        ("multiple", {"current_1_valid": 1, "previous_0_valid": 1}),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_fast_std_data_write_slots(env, case_id, slots):
    """All stdDataWrite index-matching slots including a multiple-slot match."""
    updates = {}
    for slot, values in slots.items():
        prefix = slot.replace("_valid", "")
        updates[slot] = 1
        updates[f"{prefix}_bits_first_flag"] = 0
        updates[f"{prefix}_bits_second_flag"] = 0
        updates[f"{prefix}_bits_value"] = 3
    request = _apply(LoadUnitS2Request.minimal_load(), {
        "sq_forward": {
            "valid": 1,
            "bits_dataInvalid_valid": 1,
            "bits_dataInvalid_bits_first_flag": 0,
            "bits_dataInvalid_bits_second_flag": 0,
            "bits_dataInvalid_bits_value": 3,
        },
        "std_data_write": updates,
    })
    outcomes, responses, result = await _run(env, [request])
    out = responses[0].pipe_out
    assert out["bits_cause_4"] == 1
    assert out["bits_shouldFastReplay"] == 1
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-FAST-PATHS")
async def test_fast_replay_exception_with_pipe_label(env):
    """Pipe-in shouldFastReplay label is preserved even when an exception is present."""
    request = LoadUnitS2Request.minimal_load(
        bits_uop_exceptionVec_3=1, bits_shouldFastReplay=1
    )
    outcomes, responses, result = await _run(env, [request])
    out = responses[0].pipe_out
    assert out["bits_shouldFastReplay"] == 1
    assert out["bits_troubleMaker"] == 0
    assert out["bits_shouldWakeup"] == 0
    assert out["bits_shouldWriteback"] == 1
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-STATUS-FIELDS")
@pytest.mark.parametrize(
    "uncache_replay,nc_replay,special,expected_flags",
    [
        (0, 1, 1, 3),
        (1, 0, 1, 5),
    ],
    ids=["flags3", "flags5"],
)
async def test_status_replay_flag_combinations(env, uncache_replay, nc_replay, special, expected_flags):
    """Output replay-label flag combinations 3 and 5 are observed."""
    request = LoadUnitS2Request.minimal_load(
        bits_uncacheReplay=uncache_replay,
        bits_ncReplay=nc_replay,
        bits_specialModeReplay=special,
    )
    outcomes, responses, result = await _run(env, [request])
    out = responses[0].pipe_out
    assert out["bits_uncacheReplay"] == uncache_replay
    assert out["bits_ncReplay"] == nc_replay
    assert out["bits_specialModeReplay"] == special
    observed_flags = (
        (out["bits_uncacheReplay"] << 2)
        | (out["bits_ncReplay"] << 1)
        | out["bits_specialModeReplay"]
    )
    assert observed_flags == expected_flags
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-TRAIN-BITS")
@pytest.mark.parametrize("meta_source", [1, 2, 4, 6, 7])
async def test_train_meta_source_values(env, meta_source):
    """All remaining metaSource training values with a valid first-issue request."""
    request = _apply(
        LoadUnitS2Request.minimal_load(bits_entrance=0x20),
        {"dcache_resp": {"bits_meta_prefetch": meta_source}},
    )
    outcomes, responses, result = await _run(env, [request])
    train = outcomes[0].sample.channel("prefetch_train")
    assert train["valid"] == 1
    assert train["bits_metaSource"] == meta_source
    assert train["bits_isFirstIssue"] == 1
    assert result["scoreboard"].failed == 0


@pytest.mark.scenario("S-QUERY-REQ")
async def test_query_blocked_multiple_and_data_source_multiple(env):
    """Query blocker aggregation and multiple dataValid sources."""
    blocked = LoadUnitS2Request.minimal_load(
        bits_uncacheReplay=1, bits_ncReplay=0, bits_cause_11=1
    )
    multi_source = _apply(
        LoadUnitS2Request.minimal_load(bits_uncacheReplay=1, bits_ncReplay=1),
        {"tld_forward": {"valid": 1}},
    )
    outcomes, responses, result = await _run(env, [blocked, multi_source])
    assert outcomes[0].sample.field("rar_nuke_query", "valid") == 0
    assert outcomes[0].sample.field("raw_nuke_query", "valid") == 0
    assert outcomes[1].sample.field("rar_nuke_query", "valid") == 1
    assert outcomes[1].sample.field("raw_nuke_query", "valid") == 1
    assert outcomes[1].sample.field("rar_nuke_query", "bits_dataValid") == 1
    assert outcomes[1].sample.field("raw_nuke_query", "bits_dataValid") == 1
    assert result["scoreboard"].failed == 0
