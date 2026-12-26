"""Scenario tests for LoadUnitS2 combinational unalignTailValid and dcacheKill."""

import pytest

from transactions import LoadUnitS2Request


def _apply(request, channel_updates):
    for channel, values in channel_updates.items():
        request = request.update_fields(channel, **values)
    return request


async def _settle(env, request, *, expect_valid):
    outcome = await env.offer(request)
    assert outcome.accepted is True
    assert outcome.uid == 0
    response = await env.receive(timeout_cycles=1)
    assert response.uid == 0
    assert response.cycle_index == 1
    assert response.valid == expect_valid
    assert response.expected_valid == expect_valid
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


def _kill_from_redirect(request):
    pipe = request.pipe_in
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
    return bool(red["valid"] and (level_term or older_term or former_term))


def _recomputed_exception(request):
    pipe = request.pipe_in
    pmp = request.channel("pmp")
    mshr = request.channel("mshr_forward")
    tld = request.channel("tld_forward")
    bypass = request.channel("uncache_bypass")
    instr = pipe["bits_accessType_instrType"]
    tlb_hit = (pipe["bits_tlbAccessResult"] >> 1) & 1
    fu = pipe["bits_uop_fuOpType"]
    hlvx = ((fu >> 5) & 0x3) == 0x3 and not (fu & 1)
    pmp_unaccessable = bool((pmp["ld"] or (pmp["instr"] and hlvx)) and tlb_hit)
    fault = (
        pipe["bits_uop_exceptionVec_5"]
        | pipe["bits_uop_exceptionVec_13"]
        | pipe["bits_uop_exceptionVec_21"]
    )
    mmio_base = bool(tlb_hit and not fault)
    pbmt = pipe["bits_pbmt"]
    is_nc = bool(mmio_base and pbmt == 1)
    is_mmio = bool(mmio_base and (pbmt == 2 or (pbmt == 0 and pmp["mmio"])))
    is_uncache = is_nc or is_mmio
    af = bool(
        pipe["bits_uop_exceptionVec_5"]
        or pmp_unaccessable
        or (((instr >> 1) & 1) and is_uncache)
        or (not pipe["bits_align"] and is_mmio)
        or (mshr["valid"] and mshr["bits_denied"])
        or (tld["valid"] and tld["bits_denied"])
        or (bypass["valid"] and bypass["bits_nderr"])
    )
    am = bool(
        not pipe["bits_align"]
        and (instr & 1)
        and is_nc
        and not pmp_unaccessable
    )
    hwe = bool(
        pipe["bits_uop_exceptionVec_19"]
        or (mshr["valid"] and mshr["bits_corrupt"] and not mshr["bits_denied"])
        or (tld["valid"] and tld["bits_corrupt"] and not tld["bits_denied"])
        or (bypass["valid"] and bypass["bits_derr"])
    )
    exported = any(
        pipe[f"bits_uop_exceptionVec_{bit}"]
        for bit in (3, 6, 7, 13, 15, 19, 21, 23)
    )
    return bool(exported or af or am or hwe), is_uncache


@pytest.mark.scenario("S-MISC-UNALIGN-TAIL")
@pytest.mark.parametrize(
    "valid,entrance0,expected_unalign_tail_valid",
    [
        (0, 0, 0),
        (0, 1, 0),
        (1, 0, 0),
        (1, 1, 1),
    ],
    ids=["valid0-ent0", "valid0-ent1", "valid1-ent0", "valid1-ent1"],
)
async def test_misc_unalign_tail_comb_truth_table(
    env, valid, entrance0, expected_unalign_tail_valid
):
    """Same-cycle unalignTailValid truth table."""
    if valid:
        request = LoadUnitS2Request.minimal_load(bits_entrance=entrance0)
    else:
        request = LoadUnitS2Request.idle().update_fields("pipe_in", bits_entrance=entrance0)
    assert request.pipe_in["valid"] == valid
    expected = int(bool(valid) and bool(entrance0))
    assert expected == expected_unalign_tail_valid
    if valid:
        outcome, response = await _settle(env, request, expect_valid=1)
        assert outcome.sample.field("comb", "unalignTailValid") == expected
        assert outcome.sample.field("comb", "dcacheKill") == 0
        assert response.pipe_out["bits_entrance"] == entrance0
    else:
        outcome = await env.drive(request)
        assert outcome.accepted is False
        assert outcome.uid is None
        assert outcome.sample.field("comb", "unalignTailValid") == expected == 0
        assert outcome.sample.field("comb", "dcacheKill") == 0
        assert outcome.sample.field("rar_nuke_query", "valid") == 0
        assert outcome.sample.field("raw_nuke_query", "valid") == 0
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


@pytest.mark.scenario("S-MISC-DCACHEKILL")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates,expected_dcache_kill",
    [
        ("zero-control", {}, {}, 0),
        (
            "kill-redirect",
            {},
            {
                "redirect": {
                    "valid": 1,
                    "bits_level": 1,
                    "bits_robIdx_flag": 0,
                    "bits_robIdx_value": 0x11,
                    "bits_robIdx_isFormer": 0,
                }
            },
            1,
        ),
        ("exc3", {"bits_uop_exceptionVec_3": 1}, {}, 1),
        ("exc6", {"bits_uop_exceptionVec_6": 1}, {}, 1),
        ("exc7", {"bits_uop_exceptionVec_7": 1}, {}, 1),
        ("exc13", {"bits_uop_exceptionVec_13": 1}, {}, 1),
        ("exc15", {"bits_uop_exceptionVec_15": 1}, {}, 1),
        ("exc19", {"bits_uop_exceptionVec_19": 1}, {}, 1),
        ("exc21", {"bits_uop_exceptionVec_21": 1}, {}, 1),
        ("exc23", {"bits_uop_exceptionVec_23": 1}, {}, 1),
        ("recomputed-af", {"bits_uop_exceptionVec_5": 1}, {}, 1),
        (
            "recomputed-am",
            {
                "bits_align": 0,
                "bits_accessType_instrType": 1,
                "bits_pbmt": 1,
            },
            {},
            1,
        ),
        (
            "recomputed-hwe",
            {},
            {"mshr_forward": {"valid": 1, "bits_corrupt": 1, "bits_denied": 0}},
            1,
        ),
        ("is-uncache", {"bits_pbmt": 1}, {}, 1),
        ("uncache-replay", {"bits_uncacheReplay": 1}, {}, 1),
        ("special-mode-replay", {"bits_specialModeReplay": 1}, {}, 1),
    ],
    ids=lambda value: value if isinstance(value, str) else None,
)
async def test_misc_dcache_kill_or_sources_and_zero_control(
    env, case_id, pipe_updates, channel_updates, expected_dcache_kill
):
    """Same-cycle dcacheKill OR sources, zero control and derived fields."""
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    assert request.pipe_in["valid"] == 1
    pipe = request.pipe_in
    instr2 = (pipe["bits_accessType_instrType"] >> 2) & 1
    kill = _kill_from_redirect(request)
    exception, is_uncache = _recomputed_exception(request)
    uncache_replay = bool(pipe["bits_uncacheReplay"])
    nc_replay = bool(pipe["bits_ncReplay"])
    is_mmio_replay = uncache_replay and not nc_replay
    special = bool(pipe["bits_specialModeReplay"])
    computed_dcache_kill = int(
        kill or exception or is_uncache or uncache_replay or special
    )
    assert computed_dcache_kill == expected_dcache_kill
    expect_valid = 0 if (kill or instr2) else 1
    outcome, response = await _settle(env, request, expect_valid=expect_valid)
    assert outcome.sample.field("comb", "dcacheKill") == expected_dcache_kill
    assert outcome.sample.field("comb", "unalignTailValid") == 0
    out = response.pipe_out
    trouble_maker = int(not instr2 and not (exception or is_mmio_replay))
    cause_0 = int(trouble_maker and is_uncache and not uncache_replay)
    cause_3 = int((trouble_maker and bool((pipe["bits_tlbAccessResult"] >> 2) & 1)) or special)
    assert out["bits_troubleMaker"] == trouble_maker
    assert out["bits_cause_0"] == cause_0
    assert out["bits_cause_3"] == cause_3
    expected_cause_or = int(bool(cause_0) or bool(cause_3))
    assert out["bits_causeOrR"] == expected_cause_or
    for cause in (1, 2, 4, 5, 6, 8, 9, 10, 11):
        assert out[f"bits_cause_{cause}"] == 0, (case_id, cause)
    should_wakeup = int(
        not expected_cause_or and not is_uncache and not exception and not instr2
    )
    assert out["bits_shouldWakeup"] == should_wakeup
    assert out["bits_shouldWriteback"] == int(should_wakeup or exception)
    expected_query_valid = int(
        not is_mmio_replay and not instr2 and not bool(pipe["bits_cause_11"])
    )
    assert outcome.sample.field("rar_nuke_query", "valid") == expected_query_valid
    assert outcome.sample.field("raw_nuke_query", "valid") == expected_query_valid
    assert out["bits_nc"] == int(bool((pipe["bits_tlbAccessResult"] >> 1) & 1) and pipe["bits_pbmt"] == 1 and not (pipe["bits_uop_exceptionVec_5"] | pipe["bits_uop_exceptionVec_13"] | pipe["bits_uop_exceptionVec_21"]))
