"""Scenario tests for LoadUnitS2 shouldWakeup/shouldWriteback and status fields."""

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


def _is_uncache(request):
    pipe = request.pipe_in
    pmp = request.channel("pmp")
    tlb_hit = (pipe["bits_tlbAccessResult"] >> 1) & 1
    fault = (
        pipe["bits_uop_exceptionVec_5"]
        | pipe["bits_uop_exceptionVec_13"]
        | pipe["bits_uop_exceptionVec_21"]
    )
    base = bool(tlb_hit and not fault)
    pbmt = pipe["bits_pbmt"]
    is_nc = bool(base and pbmt == 1)
    is_mmio = bool(base and (pbmt == 2 or (pbmt == 0 and pmp["mmio"])))
    return is_nc or is_mmio


def _exported_exception(request):
    pipe = request.pipe_in
    return bool(
        any(
            pipe[f"bits_uop_exceptionVec_{bit}"]
            for bit in (3, 5, 6, 7, 13, 15, 19, 21, 23)
        )
    )


@pytest.mark.scenario("S-STATUS-WAKE-COMMON")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates,expected_wakeup,expected_writeback",
    [
        ("baseline", {}, {}, 1, 1),
        ("cause9-rar-nack", {}, {"rar_query_ready": {"ready": 0}}, 0, 0),
        ("pipe-fast-replay-label", {"bits_shouldFastReplay": 1}, {}, 0, 0),
        ("is-uncache", {"bits_pbmt": 1}, {}, 0, 0),
        ("exception-exc3", {"bits_uop_exceptionVec_3": 1}, {}, 0, 1),
        ("recomputed-af-exc5", {"bits_uop_exceptionVec_5": 1}, {}, 0, 1),
        (
            "match-invalid-raw",
            {},
            {"sq_forward": {"valid": 1, "bits_matchInvalid": 1}},
            1,
            1,
        ),
        (
            "match-invalid-raw-with-cause",
            {},
            {
                "rar_query_ready": {"ready": 0},
                "sq_forward": {"valid": 1, "bits_matchInvalid": 1},
            },
            0,
            1,
        ),
        (
            "all-blocked-exception",
            {"bits_pbmt": 1, "bits_uop_exceptionVec_3": 1},
            {"rar_query_ready": {"ready": 0}},
            0,
            1,
        ),
        (
            "fast-replay-label-with-match-invalid",
            {"bits_shouldFastReplay": 1},
            {"sq_forward": {"valid": 1, "bits_matchInvalid": 1}},
            0,
            1,
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_status_wakeup_writeback_common_factors(
    env,
    case_id,
    pipe_updates,
    channel_updates,
    expected_wakeup,
    expected_writeback,
):
    """Common shouldWakeup/shouldWriteback factors with isolated controls."""
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    assert request.pipe_in["valid"] == 1
    pipe = request.pipe_in
    instr2 = (pipe["bits_accessType_instrType"] >> 2) & 1
    is_uncache = _is_uncache(request)
    exception = _exported_exception(request)
    uncache_replay = bool(pipe["bits_uncacheReplay"])
    nc_replay = bool(pipe["bits_ncReplay"])
    is_mmio_replay = uncache_replay and not nc_replay
    trouble_maker = int(not instr2 and not (exception or is_mmio_replay))
    query_valid = bool(
        not is_mmio_replay
        and not instr2
        and not pipe["bits_cause_11"]
        and pipe["valid"]
    )
    rar_ready = request.channel("rar_query_ready")["ready"]
    raw_ready = request.channel("raw_query_ready")["ready"]
    rar_nack = bool(query_valid and not rar_ready)
    raw_nack = bool(query_valid and not raw_ready)
    sq = request.channel("sq_forward")
    sbuf = request.channel("sbuffer_forward")
    unc = request.channel("uncache_forward")
    cause_0 = int(trouble_maker and is_uncache)
    cause_9 = int(trouble_maker and rar_nack)
    cause_10 = int(trouble_maker and raw_nack)
    cause_or = int(bool(cause_0 or cause_9 or cause_10))
    should_fast = int(bool(pipe["bits_shouldFastReplay"]))
    match_invalid_raw = int(
        bool(
            (sq["valid"] and sq["bits_matchInvalid"])
            or (sbuf["valid"] and sbuf["bits_matchInvalid"])
            or (unc["valid"] and unc["bits_matchInvalid"])
        )
    )
    should_wakeup = int(
        not (cause_or or should_fast)
        and not is_uncache
        and not exception
        and not instr2
    )
    should_writeback = int(should_wakeup or exception or match_invalid_raw)
    assert should_wakeup == expected_wakeup
    assert should_writeback == expected_writeback
    outcome, response = await _settle(env, request, expect_valid=1)
    out = response.pipe_out
    assert out["bits_shouldWakeup"] == expected_wakeup
    assert out["bits_shouldWriteback"] == expected_writeback
    assert out["bits_troubleMaker"] == trouble_maker
    assert out["bits_causeOrR"] == cause_or
    assert out["bits_cause_0"] == cause_0
    assert out["bits_cause_9"] == cause_9
    assert out["bits_cause_10"] == cause_10
    for cause in (1, 2, 3, 4, 5, 6, 8, 11):
        assert out[f"bits_cause_{cause}"] == 0, (case_id, cause)
    expected_match_invalid = int(bool(match_invalid_raw) and bool(trouble_maker))
    assert out["bits_matchInvalid"] == expected_match_invalid
    assert outcome.sample.field("comb", "dcacheKill") == int(exception or is_uncache)
    assert outcome.sample.field("comb", "unalignTailValid") == 0


@pytest.mark.scenario("S-STATUS-FIELDS")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates,expected_match_invalid",
    [
        (
            "sq-match-invalid",
            {},
            {"sq_forward": {"valid": 1, "bits_matchInvalid": 1}},
            1,
        ),
        (
            "sbuffer-match-invalid",
            {},
            {"sbuffer_forward": {"valid": 1, "bits_matchInvalid": 1}},
            1,
        ),
        (
            "uncache-match-invalid",
            {},
            {"uncache_forward": {"valid": 1, "bits_matchInvalid": 1}},
            1,
        ),
        (
            "sq-valid0-matchinvalid1",
            {},
            {"sq_forward": {"valid": 0, "bits_matchInvalid": 1}},
            0,
        ),
        (
            "sq-matchinvalid-tm0",
            {"bits_accessType_instrType": 4},
            {"sq_forward": {"valid": 1, "bits_matchInvalid": 1}},
            0,
        ),
        (
            "all-three-sources",
            {},
            {
                "sq_forward": {"valid": 1, "bits_matchInvalid": 1},
                "sbuffer_forward": {"valid": 1, "bits_matchInvalid": 1},
                "uncache_forward": {"valid": 1, "bits_matchInvalid": 1},
            },
            1,
        ),
        (
            "state-fields-passthrough",
            {
                "bits_uncacheReplay": 1,
                "bits_ncReplay": 1,
                "bits_specialModeReplay": 1,
            },
            {
                "dcache_resp": {"bits_mshr_id": 0xA, "bits_handled": 1},
                "tlb_hint": {"id": 0x5, "full": 1},
                "sq_forward": {
                    "valid": 1,
                    "bits_dataInvalid_bits_first_flag": 0,
                    "bits_dataInvalid_bits_second_flag": 0,
                    "bits_dataInvalid_bits_value": 0x2A,
                    "bits_addrInvalid_bits_first_flag": 0,
                    "bits_addrInvalid_bits_second_flag": 0,
                    "bits_addrInvalid_bits_value": 0x15,
                },
            },
            0,
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_status_fields_match_invalid_gate_and_passthrough(
    env, case_id, pipe_updates, channel_updates, expected_match_invalid
):
    """matchInvalid troubleMaker gate and status field passthrough."""
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    assert request.pipe_in["valid"] == 1
    pipe = request.pipe_in
    instr2 = (pipe["bits_accessType_instrType"] >> 2) & 1
    is_uncache = _is_uncache(request)
    exception = _exported_exception(request)
    uncache_replay = bool(pipe["bits_uncacheReplay"])
    nc_replay = bool(pipe["bits_ncReplay"])
    is_mmio_replay = uncache_replay and not nc_replay
    is_nc_replay = uncache_replay and nc_replay
    trouble_maker = int(not instr2 and not (exception or is_mmio_replay))
    sq = request.channel("sq_forward")
    sbuf = request.channel("sbuffer_forward")
    unc = request.channel("uncache_forward")
    match_invalid_raw = int(
        bool(
            (sq["valid"] and sq["bits_matchInvalid"])
            or (sbuf["valid"] and sbuf["bits_matchInvalid"])
            or (unc["valid"] and unc["bits_matchInvalid"])
        )
    )
    expected_match = int(bool(match_invalid_raw) and bool(trouble_maker))
    assert expected_match == expected_match_invalid
    expect_valid = 0 if instr2 else 1
    outcome, response = await _settle(env, request, expect_valid=expect_valid)
    out = response.pipe_out
    assert out["bits_matchInvalid"] == expected_match_invalid
    dcache = request.channel("dcache_resp")
    tlb_hint = request.channel("tlb_hint")
    assert out["bits_mshrId"] == dcache["bits_mshr_id"]
    assert out["bits_handledByMSHR"] == dcache["bits_handled"]
    assert out["bits_dataInvalidSqIdx_first_flag"] == sq["bits_dataInvalid_bits_first_flag"]
    assert out["bits_dataInvalidSqIdx_second_flag"] == sq["bits_dataInvalid_bits_second_flag"]
    assert out["bits_dataInvalidSqIdx_value"] == sq["bits_dataInvalid_bits_value"]
    assert out["bits_addrInvalidSqIdx_first_flag"] == sq["bits_addrInvalid_bits_first_flag"]
    assert out["bits_addrInvalidSqIdx_second_flag"] == sq["bits_addrInvalid_bits_second_flag"]
    assert out["bits_addrInvalidSqIdx_value"] == sq["bits_addrInvalid_bits_value"]
    assert out["bits_tlbId"] == tlb_hint["id"]
    assert out["bits_tlbFull"] == tlb_hint["full"]
    assert out["bits_uncacheReplay"] == int(uncache_replay)
    assert out["bits_ncReplay"] == int(nc_replay)
    assert out["bits_specialModeReplay"] == pipe["bits_specialModeReplay"]
    assert out["bits_troubleMaker"] == trouble_maker
    tlb_miss = (pipe["bits_tlbAccessResult"] >> 2) & 1
    special = bool(pipe["bits_specialModeReplay"])
    cause_3 = int((trouble_maker and tlb_miss) or special)
    for cause in (0, 1, 2, 4, 5, 6, 8, 9, 10, 11):
        assert out[f"bits_cause_{cause}"] == 0, (case_id, cause)
    assert out["bits_cause_3"] == cause_3
    cause_or = cause_3
    assert out["bits_causeOrR"] == cause_or
    should_wakeup = int(
        not cause_or and not exception and not is_uncache and not instr2
    )
    assert out["bits_shouldWakeup"] == should_wakeup
    assert out["bits_shouldWriteback"] == int(
        should_wakeup or exception or match_invalid_raw
    )
    dcache_kill = int(
        exception
        or is_uncache
        or uncache_replay
        or bool(pipe["bits_specialModeReplay"])
    )
    assert outcome.sample.field("comb", "dcacheKill") == dcache_kill
    query_valid = int(
        not is_mmio_replay
        and not instr2
        and not bool(pipe["bits_cause_11"])
        and pipe["valid"]
    )
    assert outcome.sample.field("rar_nuke_query", "valid") == query_valid
    assert outcome.sample.field("raw_nuke_query", "valid") == query_valid
    assert outcome.sample.field("rar_nuke_query", "bits_nc") == int(is_nc_replay)
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == 1
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == 1
