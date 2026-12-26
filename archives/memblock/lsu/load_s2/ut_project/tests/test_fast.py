"""Scenario templates for LoadUnitS2 fast-replay eligibility, paths and RR-bank candidate."""

import pytest

from transactions import LoadUnitS2Request


def _apply(request, channel_updates):
    for channel, values in channel_updates.items():
        request = request.update_fields(channel, **values)
    return request


async def _settle(env, request, *, expect_valid=1):
    outcome = await env.offer(request)
    assert outcome.accepted is True
    assert outcome.uid == 0
    response = await env.receive(timeout_cycles=1)
    assert response.uid == 0
    assert response.cycle_index == 1
    assert response.valid == expect_valid
    assert response.completed is (expect_valid == 1)
    assert response.cancelled is (expect_valid == 0)
    assert response.input_identity == request.pipe_identity()
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 1,
        "accepted": 1,
        "completed": expect_valid,
        "cancelled": 1 - expect_valid,
        "outstanding": 0,
    }
    assert result["cycles"] == 2
    assert result["scoreboard"].failed == 0
    return outcome, response


def _fast_eligible(request):
    pipe = request.pipe_in
    entrance = pipe["bits_entrance"]
    tlb_miss = (pipe["bits_tlbAccessResult"] >> 2) & 1
    return bool(
        not ((entrance >> 2) & 1)
        and not (pipe["bits_unalignHead"] or (entrance & 1))
        and not tlb_miss
        and not pipe["bits_specialModeReplay"]
    )


def _std_data_write_match(request):
    sq = request.channel("sq_forward")
    std = request.channel("std_data_write")
    key = (
        sq["bits_dataInvalid_bits_first_flag"],
        sq["bits_dataInvalid_bits_second_flag"],
        sq["bits_dataInvalid_bits_value"],
    )
    return any(
        std[f"{slot}_valid"]
        and (
            std[f"{slot}_bits_first_flag"],
            std[f"{slot}_bits_second_flag"],
            std[f"{slot}_bits_value"],
        )
        == key
        for slot in ("current_0", "current_1", "previous_0", "previous_1")
    )


def _assert_cause_bits(out, expected_set, case_id):
    for cause in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        field = f"bits_cause_{cause}"
        assert out[field] == int(field in expected_set), (case_id, field)
    assert out["bits_causeOrR"] == int(bool(expected_set))


_RRBANK_BASE = {
    "dcache_ctrl": {"bankConflict": 1, "rrBankConflict": 1},
    "rr_bank": {"grant": 0},
}


@pytest.mark.scenario("S-FAST-ELIG")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates,expected_should_fast_replay",
    [
        ("baseline-cause5-path", {}, {"dcache_ctrl": {"mshrNack": 1}}, 1),
        (
            "entrance-bit2-blocks",
            {"bits_entrance": 0x04},
            {"dcache_ctrl": {"mshrNack": 1}},
            0,
        ),
        (
            "unalignhead-blocks",
            {"bits_unalignHead": 1},
            {"dcache_ctrl": {"mshrNack": 1}},
            0,
        ),
        (
            "entrance-bit0-blocks",
            {"bits_entrance": 0x01},
            {"dcache_ctrl": {"mshrNack": 1}},
            0,
        ),
        (
            "tlb-miss-bit2-blocks",
            {"bits_tlbAccessResult": 0b110},
            {"dcache_ctrl": {"mshrNack": 1}},
            0,
        ),
        (
            "special-mode-blocks",
            {"bits_specialModeReplay": 1},
            {"dcache_ctrl": {"mshrNack": 1}},
            0,
        ),
        ("pipe-label-priority", {"bits_shouldFastReplay": 1}, {}, 1),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_fast_replay_eligibility_and_matching_factors(
    env, case_id, pipe_updates, channel_updates, expected_should_fast_replay
):
    """Stimulus: valid=1; flip each fastReplayEligible factor one at a time:
    entrance[2], unalignHead|entrance[0], tlbAccessResult[2], specialModeReplay;
    also cover nukeFirst's two sources (storeSetHit & staNukeQueryReq_0/1
    sqIdx==waitSqIdx & valid; fastReplayNukeFirst) and the four
    stdDataWrite current_0/1, previous_0/1 slots matching dataInvalidSqIdx;
    record the input snapshot.

    Expected: fastReplayEligible = ~entrance[2] & ~(unalignHead|entrance[0]) &
    ~tlbAccessResult[2] & ~specialModeReplay;
    nukeFirst = storeSetHit&((staReq0.sqIdx==waitSqIdx&staReq0.valid) |
    (staReq1.sqIdx==waitSqIdx&staReq1.valid)) | pipeIn.fastReplayNukeFirst;
    stdDataWriteMatch = any of the four slots valid with idx==dataInvalidSqIdx;
    changing a single premise must change eligibility/match and be reflected in
    next-cycle shouldFastReplay/causeOrR/shouldWakeup.

    Completion: every eligibility and matching factor has a single-variable
    flip control compared; bind actual run/nodeid.
    """
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    assert request.pipe_in["valid"] == 1
    pipe = request.pipe_in
    expected_cause_set = {
        "baseline-cause5-path": {"bits_cause_5"},
        "entrance-bit2-blocks": {"bits_cause_5"},
        "unalignhead-blocks": {"bits_cause_5"},
        "entrance-bit0-blocks": {"bits_cause_5"},
        "tlb-miss-bit2-blocks": {"bits_cause_5", "bits_cause_3"},
        "special-mode-blocks": {"bits_cause_5", "bits_cause_3"},
        "pipe-label-priority": set(),
    }[case_id]
    path_c5 = "bits_cause_5" in expected_cause_set and not (
        expected_cause_set
        & {"bits_cause_0", "bits_cause_1", "bits_cause_2", "bits_cause_3", "bits_cause_4"}
    )
    should_fast_formula = int(
        bool(pipe["bits_shouldFastReplay"])
        or (_fast_eligible(request) and path_c5)
    )
    assert expected_should_fast_replay == should_fast_formula
    outcome, response = await _settle(env, request, expect_valid=1)
    out = response.pipe_out
    _assert_cause_bits(out, expected_cause_set, case_id)
    assert out["bits_troubleMaker"] == 1
    assert out["bits_shouldFastReplay"] == expected_should_fast_replay
    should_wakeup = int(
        not (bool(expected_cause_set) or expected_should_fast_replay)
    )
    assert out["bits_shouldWakeup"] == should_wakeup
    assert out["bits_shouldWriteback"] == should_wakeup
    special = bool(pipe["bits_specialModeReplay"])
    assert outcome.sample.field("comb", "dcacheKill") == int(special)
    assert outcome.sample.field(
        "comb", "unalignTailValid"
    ) == int(bool(pipe["bits_entrance"] & 1))
    assert outcome.sample.field("comb", "rrBankConflictFastReplayCandidate") == 0
    assert outcome.sample.field("rar_nuke_query", "valid") == 1
    assert outcome.sample.field("raw_nuke_query", "valid") == 1
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == 1
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == 1


@pytest.mark.scenario("S-FAST-PATHS")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates,expected_should_fast_replay",
    [
        ("path-cause5", {}, {"dcache_ctrl": {"mshrNack": 1}}, 1),
        ("path-cause8-bank", {}, {"dcache_ctrl": {"bankConflict": 1}}, 1),
        ("path-cause11-tag", {"bits_cause_11": 1}, {}, 1),
        (
            "path-cause4-stddw",
            {},
            {
                "sq_forward": {
                    "valid": 1,
                    "bits_dataInvalid_valid": 1,
                    "bits_dataInvalid_bits_first_flag": 0,
                    "bits_dataInvalid_bits_second_flag": 0,
                    "bits_dataInvalid_bits_value": 0x2A,
                },
                "std_data_write": {
                    "current_0_valid": 1,
                    "current_0_bits_first_flag": 0,
                    "current_0_bits_second_flag": 0,
                    "current_0_bits_value": 0x2A,
                },
            },
            1,
        ),
        (
            "path-cause4-no-stddw-blocks",
            {},
            {"sq_forward": {"valid": 1, "bits_dataInvalid_valid": 1}},
            0,
        ),
        (
            "cause5-with-cause4-blocks",
            {},
            {
                "dcache_ctrl": {"mshrNack": 1},
                "sq_forward": {"valid": 1, "bits_dataInvalid_valid": 1},
            },
            0,
        ),
        (
            "exception-blocks-cause5",
            {"bits_uop_exceptionVec_3": 1},
            {"dcache_ctrl": {"mshrNack": 1}},
            0,
        ),
        (
            "cause11-with-cause4-blocks",
            {"bits_cause_11": 1},
            {"sq_forward": {"valid": 1, "bits_dataInvalid_valid": 1}},
            0,
        ),
        ("pipe-label-priority", {"bits_shouldFastReplay": 1}, {}, 1),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_fast_replay_paths_and_blockers(
    env, case_id, pipe_updates, channel_updates, expected_should_fast_replay
):
    """Stimulus: valid=1; construct the four shouldFastReplay paths separately:
    cause_5 with cause_0..4 all 0; cause_8 with cause_0..6 all 0; cause_11 with
    all except cause_2 zero and cause_2 cancelled by nukeFirst; cause_4 with
    cause_0..3 all 0 and stdDataWriteMatch.  Each path has a control removing its
    unique condition; also include any-exception block, extra-cause block, and
    pipeIn.shouldFastReplay=1 (pipeIn label priority) samples.

    Expected: shouldFastReplay output = pipeIn.shouldFastReplay |
    (fastReplayEligible & ((cause_5 and cause_0..4==0) | fastReplayBankConflict
    | (cause_11 and all except cause_2 zero and cause_2 cancelled by nukeFirst)
    | (cause_4 and cause_0..3==0 and stdDataWriteMatch)) & ~exception); the
    pipeIn label is preserved directly and ~exception is a global blocker.

    Completion: each path has an independent positive sample and a
    remove-unique-condition control proving paths do not impersonate each other.
    """
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    assert request.pipe_in["valid"] == 1
    pipe = request.pipe_in
    expected_cause_set = {
        "path-cause5": {"bits_cause_5"},
        "path-cause8-bank": {"bits_cause_8"},
        "path-cause11-tag": {"bits_cause_11"},
        "path-cause4-stddw": {"bits_cause_4"},
        "path-cause4-no-stddw-blocks": {"bits_cause_4"},
        "cause5-with-cause4-blocks": {"bits_cause_5", "bits_cause_4"},
        "exception-blocks-cause5": set(),
        "cause11-with-cause4-blocks": {"bits_cause_11", "bits_cause_4"},
        "pipe-label-priority": set(),
    }[case_id]
    exception = bool(pipe["bits_uop_exceptionVec_3"])
    assert exception == (case_id == "exception-blocks-cause5")
    set_bits = expected_cause_set
    path_c5 = "bits_cause_5" in set_bits and not (
        set_bits & {"bits_cause_0", "bits_cause_1", "bits_cause_2", "bits_cause_3", "bits_cause_4"}
    )
    path_bank = "bits_cause_8" in set_bits and not (
        set_bits & {f"bits_cause_{c}" for c in (0, 1, 2, 3, 4, 5, 6)}
    )
    other_for_c11 = set_bits & {
        "bits_cause_0",
        "bits_cause_1",
        "bits_cause_2",
        "bits_cause_3",
        "bits_cause_4",
        "bits_cause_5",
        "bits_cause_6",
        "bits_cause_8",
    }
    # No cause_2/nukeFirst interplay in these samples, so cause_2 is not exempted.
    path_c11 = "bits_cause_11" in set_bits and not other_for_c11
    path_c4 = (
        "bits_cause_4" in set_bits
        and not (set_bits & {"bits_cause_0", "bits_cause_1", "bits_cause_2", "bits_cause_3"})
        and _std_data_write_match(request)
    )
    should_fast_formula = int(
        bool(pipe["bits_shouldFastReplay"])
        or (
            _fast_eligible(request)
            and (path_c5 or path_bank or path_c11 or path_c4)
            and not exception
        )
    )
    assert expected_should_fast_replay == should_fast_formula
    outcome, response = await _settle(env, request, expect_valid=1)
    out = response.pipe_out
    _assert_cause_bits(out, expected_cause_set, case_id)
    assert out["bits_troubleMaker"] == int(not exception)
    assert out["bits_shouldFastReplay"] == expected_should_fast_replay
    should_wakeup = int(
        not (bool(expected_cause_set) or expected_should_fast_replay)
        and not exception
    )
    assert out["bits_shouldWakeup"] == should_wakeup
    assert out["bits_shouldWriteback"] == int(should_wakeup or exception)
    assert outcome.sample.field("comb", "dcacheKill") == int(exception)
    assert outcome.sample.field("comb", "rrBankConflictFastReplayCandidate") == 0
    assert outcome.sample.field("comb", "unalignTailValid") == 0
    expected_query_valid = int(not bool(pipe["bits_cause_11"]))
    assert outcome.sample.field("rar_nuke_query", "valid") == expected_query_valid
    assert outcome.sample.field("raw_nuke_query", "valid") == expected_query_valid
    expected_data_valid = 0 if case_id == "path-cause8-bank" else 1
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == expected_data_valid
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == expected_data_valid


@pytest.mark.scenario("S-RRBANK-CANDIDATE")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates,expected_candidate",
    [
        ("candidate-high-grant0", {}, dict(_RRBANK_BASE), 1),
        (
            "candidate-high-grant1",
            {},
            {
                "dcache_ctrl": {"bankConflict": 1, "rrBankConflict": 1},
                "rr_bank": {"grant": 1},
            },
            1,
        ),
        (
            "rr-bank-conflict-low",
            {},
            {"dcache_ctrl": {"bankConflict": 1, "rrBankConflict": 0}},
            0,
        ),
        (
            "bank-conflict-low",
            {},
            {"dcache_ctrl": {"bankConflict": 0, "rrBankConflict": 1}},
            0,
        ),
        ("elig-ineligible", {"bits_entrance": 0x04}, dict(_RRBANK_BASE), 0),
        (
            "kill-blocks",
            {},
            {
                **_RRBANK_BASE,
                "redirect": {
                    "valid": 1,
                    "bits_level": 1,
                    "bits_robIdx_flag": 0,
                    "bits_robIdx_value": 0x11,
                    "bits_robIdx_isFormer": 0,
                },
            },
            0,
        ),
        ("valid-low", {"valid": 0}, dict(_RRBANK_BASE), 0),
        (
            "grant-without-candidate",
            {},
            {
                "dcache_ctrl": {"bankConflict": 1, "rrBankConflict": 0},
                "rr_bank": {"grant": 1},
            },
            0,
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_rr_bank_conflict_candidate_and_registered_fields(
    env, case_id, pipe_updates, channel_updates, expected_candidate
):
    """Stimulus: pipeIn_valid=0/1; flip kill (redirect/robIdx), fastReplayEligible
    (entrance/tlbAccessResult[2]/specialModeReplay/unalignHead),
    fastReplayBankConflict (cause_8 with cause_0..6 all 0),
    dcacheRRBankConflict and rrBankConflictFastReplayGrant=1/0; sample same-cycle
    comb.rrBankConflictFastReplayCandidate and next-cycle pipe_out
    bits_rrBankConflictFastReplay/Grant.

    Expected: rrBankConflictFastReplay = ~kill & fastReplayEligible &
    fastReplayBankConflict & dcacheRRBankConflict; candidate = pipeIn_valid &
    rrBankConflictFastReplay (same-cycle combinational after inputs settle);
    next-cycle registered fields correspond to the previous-cycle judgement and
    grant input; grant-without-candidate protocol is unconfirmed, so that sample
    is only recorded and not judged as PASS.

    Completion: compare candidate=1/0 prerequisite contrasts and grant=1/0
    registered samples; record grant-without-candidate as an open observation.
    """
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    pipe = request.pipe_in
    dcache_ctrl = request.channel("dcache_ctrl")
    grant = request.channel("rr_bank")["grant"]
    red = request.channel("redirect")
    same_flag = pipe["bits_uop_robIdx_flag"] == red["bits_robIdx_flag"]
    same_value = pipe["bits_uop_robIdx_value"] == red["bits_robIdx_value"]
    same_entry = same_flag and same_value
    level_term = (
        red["bits_level"]
        and same_entry
        and pipe["bits_uop_robIdx_isFormer"] == red["bits_robIdx_isFormer"]
    )
    older_term = bool(
        pipe["bits_uop_robIdx_flag"]
        ^ red["bits_robIdx_flag"]
        ^ int(pipe["bits_uop_robIdx_value"] > red["bits_robIdx_value"])
    )
    former_term = (
        same_entry
        and not pipe["bits_uop_robIdx_isFormer"]
        and red["bits_robIdx_isFormer"]
    )
    kill = bool(red["valid"] and (level_term or older_term or former_term))
    cause_8_expected = int(bool(dcache_ctrl["bankConflict"]))
    expected_should_fast = int(bool(cause_8_expected) and _fast_eligible(request))
    expected_should_wakeup = int(not cause_8_expected and not expected_should_fast)
    expected_dcache_kill = int(kill)
    expected_data_valid = int(not dcache_ctrl["bankConflict"])
    if pipe["valid"] == 0:
        outcome = await env.drive(request)
        assert outcome.accepted is False
        assert outcome.uid is None
        assert (
            outcome.sample.field("comb", "rrBankConflictFastReplayCandidate")
            == expected_candidate
            == 0
        )
        assert outcome.sample.field("comb", "dcacheKill") == expected_dcache_kill
        assert outcome.sample.field("rar_nuke_query", "valid") == 0
        assert outcome.sample.field("raw_nuke_query", "valid") == 0
        assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == expected_data_valid
        with pytest.raises(TimeoutError):
            await env.receive(timeout_cycles=0)
        result = await env.finish(timeout_cycles=4)
        assert result["ledger"] == {
            "offered": 0,
            "accepted": 0,
            "completed": 0,
            "cancelled": 0,
            "outstanding": 0,
        }
        assert result["cycles"] == 1
        assert result["scoreboard"].failed == 0
        return
    expect_valid = 0 if kill else 1
    outcome, response = await _settle(env, request, expect_valid=expect_valid)
    assert (
        outcome.sample.field("comb", "rrBankConflictFastReplayCandidate")
        == expected_candidate
    )
    assert outcome.sample.field("comb", "dcacheKill") == expected_dcache_kill
    assert outcome.sample.field("rar_nuke_query", "valid") == 1
    assert outcome.sample.field("raw_nuke_query", "valid") == 1
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == expected_data_valid
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == expected_data_valid
    out = response.pipe_out
    assert out["bits_rrBankConflictFastReplay"] == expected_candidate
    assert out["bits_rrBankConflictFastReplayGrant"] == grant
    assert out["bits_cause_8"] == cause_8_expected
    for cause in (0, 1, 2, 3, 4, 5, 6, 9, 10, 11):
        assert out[f"bits_cause_{cause}"] == 0, (case_id, cause)
    assert out["bits_causeOrR"] == cause_8_expected
    assert out["bits_troubleMaker"] == 1
    assert out["bits_shouldFastReplay"] == expected_should_fast
    assert out["bits_shouldWakeup"] == expected_should_wakeup
    assert out["bits_shouldWriteback"] == expected_should_wakeup
