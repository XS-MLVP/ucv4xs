"""Scenario templates for LoadUnitS2 cause gating, store/forward, memory and nuke causes."""

import pytest

from transactions import LoadUnitS2Request


def _mask_fields(value):
    return {f"bits_forwardMask_{bit}": (value >> bit) & 1 for bit in range(16)}


def _apply(request, channel_updates):
    for channel, values in channel_updates.items():
        request = request.update_fields(channel, **values)
    return request


async def _settle(env, request, *, expect_valid=1, extra_idle=0):
    """Offer one valid transaction, settle its response, optionally idle, finish."""
    outcome = await env.offer(request)
    assert outcome.accepted is True
    assert outcome.uid == 0
    assert outcome.cycle_index == 0
    response = await env.receive(timeout_cycles=1)
    assert response.uid == 0
    assert response.cycle_index == 1
    assert response.valid == expect_valid
    assert response.expected_valid == expect_valid
    assert response.completed is (expect_valid == 1)
    assert response.cancelled is (expect_valid == 0)
    assert response.input_identity == request.pipe_identity()
    idle_samples = []
    for _ in range(extra_idle):
        idle_samples.append((await env.idle(1))[0].sample)
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 1,
        "accepted": 1,
        "completed": expect_valid,
        "cancelled": 1 - expect_valid,
        "outstanding": 0,
    }
    assert result["cycles"] == 2 + extra_idle
    assert result["scoreboard"].failed == 0
    return outcome, response, idle_samples


def _classify(request):
    """Independent classification/is-uncache/replay flags from request inputs."""
    pipe = request.pipe_in
    pmp = request.channel("pmp")
    tlb_hit = (pipe["bits_tlbAccessResult"] >> 1) & 1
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
    uncache_replay = bool(pipe["bits_uncacheReplay"])
    nc_replay = bool(pipe["bits_ncReplay"])
    is_mmio_replay = uncache_replay and not nc_replay
    is_nc_replay = uncache_replay and nc_replay
    return is_nc, is_mmio, is_uncache, is_nc_replay, is_mmio_replay


def _recomputed_exception(request):
    """Independent OR of exported exception bits plus recomputed AF/AM/HWE."""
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
    return bool(exported or af or am or hwe)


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


def _query_valid(request):
    pipe = request.pipe_in
    _, _, _, is_nc_replay, is_mmio_replay = _classify(request)
    return bool(
        not is_mmio_replay
        and not ((pipe["bits_accessType_instrType"] >> 2) & 1)
        and not pipe["bits_cause_11"]
        and pipe["valid"]
    )


def _full_forward(request):
    pipe = request.pipe_in
    sq = request.channel("sq_forward")
    sbuf = request.channel("sbuffer_forward")
    unc = request.channel("uncache_forward")
    mshr = request.channel("mshr_forward")
    tld = request.channel("tld_forward")
    sq_mask = sum((sq[f"bits_forwardMask_{b}"] & 1) << b for b in range(16))
    sbuf_mask = sum((sbuf[f"bits_forwardMask_{b}"] & 1) << b for b in range(16))
    unc_mask = sum((unc[f"bits_forwardMask_{b}"] & 1) << b for b in range(16))
    mshr_mask = sum((mshr[f"bits_forwardMask_{b}"] & 1) << b for b in range(16))
    mask = pipe["bits_mask"]
    sq_data_invalid = bool(sq["valid"] and sq["bits_dataInvalid_valid"])
    store_covers = bool((((~(sq_mask | sbuf_mask | unc_mask)) & mask) == 0) and not sq_data_invalid)
    mshr_covers = bool(((~mshr_mask) & mask) == 0)
    return bool(store_covers or mshr_covers or tld["valid"])


def _need_dcache_access(request):
    _, _, is_uncache, _, _ = _classify(request)
    return bool(
        not _full_forward(request)
        and not is_uncache
        and not request.pipe_in["bits_uncacheReplay"]
    )


def _sta_match_base():
    return {
        "req0_valid": 1,
        "req0_bits_robIdx_flag": 0,
        "req0_bits_robIdx_value": 0x10,
        "req0_bits_robIdx_isFormer": 0,
        "req0_bits_paddr": 0x1230,
        "req0_bits_mask": 0x0001,
        "req0_bits_matchType": 0,
    }


@pytest.mark.scenario("S-CAUSE-TROUBLEMAKER")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates,expected_trouble_maker,expected_cause_or",
    [
        ("baseline", {}, {}, 1, 0),
        ("instrtype2-gate", {"bits_accessType_instrType": 4}, {}, 0, 0),
        ("exception-exc3", {"bits_uop_exceptionVec_3": 1}, {}, 0, 0),
        ("mmio-replay", {"bits_uncacheReplay": 1, "bits_ncReplay": 0}, {}, 0, 0),
        ("rar-nack-cause9", {}, {"rar_query_ready": {"ready": 0}}, 1, 1),
        (
            "forward-invalid-cause1",
            {},
            {"sq_forward": {"valid": 1, "bits_forwardInvalid": 1}},
            1,
            1,
        ),
        (
            "store-set-addr-invalid-cause2",
            {"bits_uop_storeSetHit": 1},
            {"sq_forward": {"valid": 1, "bits_addrInvalid_valid": 1}},
            1,
            1,
        ),
        (
            "sq-data-invalid-cause4",
            {},
            {"sq_forward": {"valid": 1, "bits_dataInvalid_valid": 1}},
            1,
            1,
        ),
        ("mshr-nack-cause5", {}, {"dcache_ctrl": {"mshrNack": 1}}, 1, 1),
        ("dcache-miss-cause6", {}, {"dcache_resp": {"bits_miss": 1}}, 1, 1),
        ("bank-conflict-cause8", {}, {"dcache_ctrl": {"bankConflict": 1}}, 1, 1),
        ("cause11-tag", {"bits_cause_11": 1}, {}, 1, 1),
        ("special-mode-cause3", {"bits_specialModeReplay": 1}, {}, 1, 1),
        ("uncache-cause0", {"bits_pbmt": 1}, {}, 1, 1),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_cause_trouble_maker_gating_and_cause_or(
    env,
    case_id,
    pipe_updates,
    channel_updates,
    expected_trouble_maker,
    expected_cause_or,
):
    """Stimulus: valid=1 and trigger=0 (trigger conflict is deferred separately);
    isolate input exceptionVec_{3,6,7,13,15,21,23}, recomputed af/am/hwe,
    isMMIOReplay (uncacheReplay&~ncReplay), instrType[2]=1, and each cause_0..11
    source, recording the same-cycle input.

    Expected: troubleMaker=~instrType[2]&~(exception|isMMIOReplay), with
    exception the OR of exported exception bits; except the specialModeReplay
    term of cause_3, each cause is ANDed with troubleMaker; causeOrR =
    |{cause_0..6, 8..11}; next-cycle outputs troubleMaker/causeOrR/cause_* and
    derived shouldWakeup/shouldWriteback/query valid follow the model.

    Completion: forcing each gate condition to 0 changes the related causes and
    derived outputs per model; isolate each cause for causeOrR with no
    cross-talk.
    """
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    assert request.pipe_in["valid"] == 1
    pipe = request.pipe_in
    instr2 = (pipe["bits_accessType_instrType"] >> 2) & 1
    _, _, is_uncache, _, is_mmio_replay = _classify(request)
    exception = _recomputed_exception(request)
    expect_valid = 0 if instr2 else 1
    outcome, response, _ = await _settle(env, request, expect_valid=expect_valid)
    out = response.pipe_out
    expected_cause_bits = {
        "baseline": (),
        "instrtype2-gate": (),
        "exception-exc3": (),
        "mmio-replay": (),
        "rar-nack-cause9": ("bits_cause_9",),
        "forward-invalid-cause1": ("bits_cause_1",),
        "store-set-addr-invalid-cause2": ("bits_cause_2",),
        "sq-data-invalid-cause4": ("bits_cause_4",),
        "mshr-nack-cause5": ("bits_cause_5",),
        "dcache-miss-cause6": ("bits_cause_6",),
        "bank-conflict-cause8": ("bits_cause_8",),
        "cause11-tag": ("bits_cause_11",),
        "special-mode-cause3": ("bits_cause_3",),
        "uncache-cause0": ("bits_cause_0",),
    }[case_id]
    set_bits = set(expected_cause_bits)
    for cause in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        field = f"bits_cause_{cause}"
        assert out[field] == (1 if field in set_bits else 0), field
    assert expected_trouble_maker == int(not instr2 and not (exception or is_mmio_replay))
    assert out["bits_troubleMaker"] == expected_trouble_maker
    assert out["bits_causeOrR"] == expected_cause_or
    assert expected_cause_or == int(bool(set_bits))
    path_c5 = "bits_cause_5" in set_bits and not (
        set_bits
        & {"bits_cause_0", "bits_cause_1", "bits_cause_2", "bits_cause_3", "bits_cause_4"}
    )
    path_bank = "bits_cause_8" in set_bits and not (
        set_bits & {f"bits_cause_{c}" for c in (0, 1, 2, 3, 4, 5, 6)}
    )
    path_c11 = "bits_cause_11" in set_bits and not (
        set_bits
        & {
            "bits_cause_0",
            "bits_cause_1",
            "bits_cause_2",
            "bits_cause_3",
            "bits_cause_4",
            "bits_cause_5",
            "bits_cause_6",
            "bits_cause_8",
        }
    )
    should_fast = int(
        pipe["bits_shouldFastReplay"]
        or (_fast_eligible(request) and (path_c5 or path_bank or path_c11) and not exception)
    )
    assert out["bits_shouldFastReplay"] == should_fast
    should_wakeup = int(
        not (expected_cause_or or should_fast)
        and not is_uncache
        and not exception
        and not instr2
    )
    should_writeback = int(should_wakeup or exception)
    assert out["bits_shouldWakeup"] == should_wakeup
    assert out["bits_shouldWriteback"] == should_writeback
    dcache_kill = int(
        exception
        or is_uncache
        or bool(pipe["bits_uncacheReplay"])
        or bool(pipe["bits_specialModeReplay"])
    )
    assert outcome.sample.field("comb", "dcacheKill") == dcache_kill
    query_valid = int(_query_valid(request))
    assert outcome.sample.field("rar_nuke_query", "valid") == query_valid
    assert outcome.sample.field("raw_nuke_query", "valid") == query_valid


@pytest.mark.scenario("S-CAUSE-SPECIAL-CAUSE3")
@pytest.mark.parametrize(
    "case_id,tm_mode,tlb_bit2,special_mode_replay,expected_trouble_maker,expected_cause3",
    [
        ("normal-tlb0-smr0", "normal", 0, 0, 1, 0),
        ("normal-tlb1-smr0", "normal", 1, 0, 1, 1),
        ("normal-tlb0-smr1", "normal", 0, 1, 1, 1),
        ("normal-tlb1-smr1", "normal", 1, 1, 1, 1),
        ("instrtype2-tlb0-smr0", "instrType2", 0, 0, 0, 0),
        ("instrtype2-tlb1-smr0", "instrType2", 1, 0, 0, 0),
        ("instrtype2-tlb0-smr1", "instrType2", 0, 1, 0, 1),
        ("exception-tlb1-smr0", "exception", 1, 0, 0, 0),
        ("mmio-replay-tlb1-smr0", "mmioReplay", 1, 0, 0, 0),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_cause_special_cause3_not_trouble_maker_gated(
    env,
    case_id,
    tm_mode,
    tlb_bit2,
    special_mode_replay,
    expected_trouble_maker,
    expected_cause3,
):
    """Stimulus: valid=1; traverse troubleMaker sources TM=0/1
    (instrType[2]=1, any exception bit, or isMMIOReplay=1) x
    tlbAccessResult[2]=1/0 x specialModeReplay=1/0, with all other cause
    sources zero.

    Expected: next-cycle cause_3 = (troubleMaker & tlbAccessResult[2]) |
    specialModeReplay; specialModeReplay is not gated by troubleMaker and the
    tlbAccessResult[2] term is 0 when TM=0; also check specialModeReplay
    passthrough, shouldWakeup/shouldWriteback and comb.dcacheKill.

    Completion: cover both TM states and both sources across all combinations,
    confirming the special path is the sole ungated path and no cause
    cross-talk occurs.
    """
    pipe_updates = {
        "bits_tlbAccessResult": 0b110 if tlb_bit2 else 0b010,
        "bits_specialModeReplay": special_mode_replay,
    }
    if tm_mode == "instrType2":
        pipe_updates["bits_accessType_instrType"] = 4
    elif tm_mode == "exception":
        pipe_updates["bits_uop_exceptionVec_3"] = 1
    elif tm_mode == "mmioReplay":
        pipe_updates["bits_uncacheReplay"] = 1
        pipe_updates["bits_ncReplay"] = 0
    request = LoadUnitS2Request.minimal_load(**pipe_updates)
    assert request.pipe_in["valid"] == 1
    pipe = request.pipe_in
    instr2 = (pipe["bits_accessType_instrType"] >> 2) & 1
    _, _, is_uncache, _, _ = _classify(request)
    exception = _recomputed_exception(request)
    expect_valid = 0 if instr2 else 1
    outcome, response, _ = await _settle(env, request, expect_valid=expect_valid)
    out = response.pipe_out
    assert tm_mode in ("normal", "instrType2", "exception", "mmioReplay")
    assert out["bits_troubleMaker"] == expected_trouble_maker
    assert out["bits_cause_3"] == expected_cause3
    assert expected_cause3 == int((expected_trouble_maker and tlb_bit2) or special_mode_replay)
    assert out["bits_specialModeReplay"] == special_mode_replay
    assert out["bits_causeOrR"] == expected_cause3
    for cause in (0, 1, 2, 4, 5, 6, 8, 9, 10, 11):
        assert out[f"bits_cause_{cause}"] == 0
    should_wakeup = int(
        not expected_cause3 and not is_uncache and not exception and not instr2
    )
    assert out["bits_shouldWakeup"] == should_wakeup
    assert out["bits_shouldWriteback"] == int(should_wakeup or exception)
    dcache_kill = int(
        exception
        or is_uncache
        or bool(pipe["bits_uncacheReplay"])
        or special_mode_replay
    )
    assert outcome.sample.field("comb", "dcacheKill") == dcache_kill
    query_valid = int(_query_valid(request))
    assert outcome.sample.field("rar_nuke_query", "valid") == query_valid
    assert outcome.sample.field("raw_nuke_query", "valid") == query_valid


@pytest.mark.scenario("S-CAUSE-STORE-PATHS")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates,expected_cause_field,expected_value",
    [
        (
            "cause1-positive",
            {},
            {"sq_forward": {"valid": 1, "bits_forwardInvalid": 1}},
            "bits_cause_1",
            1,
        ),
        (
            "cause1-tm0-blocked",
            {"bits_accessType_instrType": 4},
            {"sq_forward": {"valid": 1, "bits_forwardInvalid": 1}},
            "bits_cause_1",
            0,
        ),
        (
            "cause1-sq-valid0-blocked",
            {},
            {"sq_forward": {"valid": 0, "bits_forwardInvalid": 1}},
            "bits_cause_1",
            0,
        ),
        (
            "cause2-positive",
            {"bits_uop_storeSetHit": 1},
            {
                "sq_forward": {
                    "valid": 1,
                    "bits_addrInvalid_valid": 1,
                    "bits_addrInvalid_bits_value": 0x2A,
                }
            },
            "bits_cause_2",
            1,
        ),
        (
            "cause2-store-set-hit0-blocked",
            {"bits_uop_storeSetHit": 0},
            {"sq_forward": {"valid": 1, "bits_addrInvalid_valid": 1}},
            "bits_cause_2",
            0,
        ),
        (
            "cause4-positive",
            {},
            {
                "sq_forward": {
                    "valid": 1,
                    "bits_dataInvalid_valid": 1,
                    "bits_dataInvalid_bits_value": 0x15,
                }
            },
            "bits_cause_4",
            1,
        ),
        (
            "cause4-sq-valid0-blocked",
            {},
            {"sq_forward": {"valid": 0, "bits_dataInvalid_valid": 1}},
            "bits_cause_4",
            0,
        ),
        (
            "cause0-nonreplay-uncache",
            {"bits_pbmt": 1, "bits_uncacheReplay": 0},
            {},
            "bits_cause_0",
            1,
        ),
        (
            "cause0-nonreplay-tm0-blocked",
            {"bits_pbmt": 1, "bits_uncacheReplay": 0, "bits_accessType_instrType": 4},
            {},
            "bits_cause_0",
            0,
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_cause_store_forward_paths(
    env,
    case_id,
    pipe_updates,
    channel_updates,
    expected_cause_field,
    expected_value,
):
    """Stimulus: valid=1; separately construct and block the store/forward
    causes: cause_1 from sqForwardResp.valid&forwardInvalid; cause_2 from
    storeSetHit&sqForwardResp.valid&addrInvalid_valid; cause_4 from
    sqDataInvalid; cause_0 non-replay branch isUncache (uncacheReplay=0).  Each
    group includes troubleMaker=1/0 and source=0 controls with distinguishable
    addrInvalid/dataInvalid sqIdx fields.

    Expected: next-cycle cause_1 = troubleMaker&sq.valid&forwardInvalid;
    cause_2 = troubleMaker&storeSetHit&sq.valid&addrInvalid.valid;
    cause_4 = troubleMaker&sqDataInvalid; cause_0 =
    troubleMaker&(uncacheReplay ? ... : isUncache);
    dataInvalidSqIdx_*/addrInvalidSqIdx_* pass through input.

    Completion: each cause has an independent positive sample and a control
    removing its unique condition/gate; idx fields compared item by item.
    """
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    assert request.pipe_in["valid"] == 1
    pipe = request.pipe_in
    instr2 = (pipe["bits_accessType_instrType"] >> 2) & 1
    _, _, is_uncache, _, _ = _classify(request)
    exception = _recomputed_exception(request)
    trouble_maker = int(not instr2 and not exception)
    expect_valid = 0 if instr2 else 1
    outcome, response, _ = await _settle(env, request, expect_valid=expect_valid)
    out = response.pipe_out
    assert out[expected_cause_field] == expected_value
    for cause in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        field = f"bits_cause_{cause}"
        assert out[field] == (expected_value if field == expected_cause_field else 0), field
    assert out["bits_causeOrR"] == expected_value
    assert out["bits_troubleMaker"] == trouble_maker
    should_wakeup = int(
        not expected_value and not is_uncache and not exception and not instr2
    )
    assert out["bits_shouldWakeup"] == should_wakeup
    assert out["bits_shouldWriteback"] == int(should_wakeup or exception)
    dcache_kill = int(
        exception
        or is_uncache
        or bool(pipe["bits_uncacheReplay"])
        or bool(pipe["bits_specialModeReplay"])
    )
    assert outcome.sample.field("comb", "dcacheKill") == dcache_kill
    sq = request.channel("sq_forward")
    assert out["bits_dataInvalidSqIdx_first_flag"] == sq["bits_dataInvalid_bits_first_flag"]
    assert out["bits_dataInvalidSqIdx_second_flag"] == sq["bits_dataInvalid_bits_second_flag"]
    assert out["bits_dataInvalidSqIdx_value"] == sq["bits_dataInvalid_bits_value"]
    assert out["bits_addrInvalidSqIdx_first_flag"] == sq["bits_addrInvalid_bits_first_flag"]
    assert out["bits_addrInvalidSqIdx_second_flag"] == sq["bits_addrInvalid_bits_second_flag"]
    assert out["bits_addrInvalidSqIdx_value"] == sq["bits_addrInvalid_bits_value"]
    query_valid = int(_query_valid(request))
    assert outcome.sample.field("rar_nuke_query", "valid") == query_valid
    assert outcome.sample.field("raw_nuke_query", "valid") == query_valid


@pytest.mark.scenario("S-CAUSE-STORE-UNCACHE0")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates,expected_cause0",
    [
        ("nonreplay-not-uncache", {}, {}, 0),
        ("nonreplay-uncache", {"bits_pbmt": 1}, {}, 1),
        (
            "nonreplay-uncache-tm0",
            {"bits_pbmt": 1, "bits_accessType_instrType": 4},
            {},
            0,
        ),
        (
            "replay-mmio-even-uncache",
            {"bits_pbmt": 1, "bits_uncacheReplay": 1, "bits_ncReplay": 0},
            {},
            0,
        ),
        ("replay-nc-no-reason", {"bits_uncacheReplay": 1, "bits_ncReplay": 1}, {}, 0),
        (
            "replay-nc-sq-data-invalid",
            {"bits_uncacheReplay": 1, "bits_ncReplay": 1},
            {"sq_forward": {"valid": 1, "bits_dataInvalid_valid": 1}},
            1,
        ),
        (
            "replay-nc-rar-nack",
            {"bits_uncacheReplay": 1, "bits_ncReplay": 1},
            {"rar_query_ready": {"ready": 0}},
            1,
        ),
        (
            "replay-nc-raw-nack",
            {"bits_uncacheReplay": 1, "bits_ncReplay": 1},
            {"raw_query_ready": {"ready": 0}},
            1,
        ),
        (
            "replay-nc-nuke",
            {"bits_uncacheReplay": 1, "bits_ncReplay": 1},
            {"sta_nuke_query": _sta_match_base()},
            1,
        ),
        (
            "replay-nc-forward-invalid",
            {"bits_uncacheReplay": 1, "bits_ncReplay": 1},
            {"sq_forward": {"valid": 1, "bits_forwardInvalid": 1}},
            1,
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_cause_store_uncache0_replay_and_nonreplay(
    env, case_id, pipe_updates, channel_updates, expected_cause0
):
    """Stimulus: valid=1; under uncacheReplay/ncReplay combinations build
    cause_0: uncacheReplay=0 x isUncache=0/1; uncacheReplay=1 x ncReplay=0;
    uncacheReplay=1 x ncReplay=1 with isolated sqDataInvalid, rarNack
    (ready=0 and queryValid=1), rawNack, nuke (matching staNukeQueryReq), and
    forwardInvalid; record same-cycle input and troubleMaker gate.

    Expected: next-cycle cause_0 is set only when troubleMaker=1 and
    (uncacheReplay=0 and isUncache=1) or (uncacheReplay=1&ncReplay=1 and any
    listed reason factor=1); uncacheReplay=1&ncReplay=0 gives 0 even when
    isUncache=1; each reason factor is individually distinguishable.

    Completion: compare both branches and each single-variable reason control
    on cause_0/causeOrR/shouldWakeup.
    """
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    assert request.pipe_in["valid"] == 1
    pipe = request.pipe_in
    instr2 = (pipe["bits_accessType_instrType"] >> 2) & 1
    is_nc, _, is_uncache, is_nc_replay, is_mmio_replay = _classify(request)
    exception = _recomputed_exception(request)
    trouble_maker = int(not instr2 and not (exception or is_mmio_replay))
    expect_valid = 0 if instr2 else 1
    outcome, response, _ = await _settle(env, request, expect_valid=expect_valid)
    out = response.pipe_out
    assert out["bits_cause_0"] == expected_cause0
    assert out["bits_causeOrR"] == expected_cause0
    companion = {
        "replay-nc-sq-data-invalid": "bits_cause_4",
        "replay-nc-rar-nack": "bits_cause_9",
        "replay-nc-raw-nack": "bits_cause_10",
        "replay-nc-nuke": "bits_cause_11",
        "replay-nc-forward-invalid": "bits_cause_1",
    }.get(case_id)
    for cause in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        field = f"bits_cause_{cause}"
        expected = 1 if (field == "bits_cause_0" and expected_cause0) or field == companion else 0
        assert out[field] == expected, (case_id, field)
    assert out["bits_troubleMaker"] == trouble_maker
    should_wakeup = int(
        not expected_cause0 and not is_uncache and not exception and not instr2
    )
    assert out["bits_shouldWakeup"] == should_wakeup
    assert out["bits_shouldWriteback"] == int(should_wakeup or exception)
    dcache_kill = int(
        exception
        or is_uncache
        or bool(pipe["bits_uncacheReplay"])
        or bool(pipe["bits_specialModeReplay"])
    )
    assert outcome.sample.field("comb", "dcacheKill") == dcache_kill
    query_valid = int(_query_valid(request))
    assert outcome.sample.field("rar_nuke_query", "valid") == query_valid
    assert outcome.sample.field("raw_nuke_query", "valid") == query_valid
    assert outcome.sample.field("rar_nuke_query", "bits_nc") == int(is_nc_replay)
    assert out["bits_nc"] == int(is_nc)


@pytest.mark.scenario("S-CAUSE-MEM-NEEDDC")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates,expected_cause_field,expected_value",
    [
        (
            "cause5-need1-mshr-nack",
            {},
            {"dcache_ctrl": {"mshrNack": 1}},
            "bits_cause_5",
            1,
        ),
        (
            "cause5-tm0-blocked",
            {"bits_accessType_instrType": 4},
            {"dcache_ctrl": {"mshrNack": 1}},
            "bits_cause_5",
            0,
        ),
        (
            "cause5-need0-fullforward",
            {},
            {
                "sq_forward": {"valid": 1, **_mask_fields(0x000F)},
                "dcache_ctrl": {"mshrNack": 1},
            },
            "bits_cause_5",
            0,
        ),
        (
            "cause6-miss-need1",
            {},
            {"dcache_resp": {"bits_miss": 1}},
            "bits_cause_6",
            1,
        ),
        (
            "cause6-need0-isuncache",
            {"bits_pbmt": 1},
            {"dcache_resp": {"bits_miss": 1}},
            "bits_cause_6",
            0,
        ),
        (
            "cause8-bank-need1",
            {},
            {"dcache_ctrl": {"bankConflict": 1}},
            "bits_cause_8",
            1,
        ),
        (
            "cause8-unalign-fast",
            {"bits_unalignHead": 1, "bits_shouldFastReplay": 1},
            {},
            "bits_cause_8",
            1,
        ),
        (
            "cause8-tm0-blocked",
            {"bits_accessType_instrType": 4},
            {"dcache_ctrl": {"bankConflict": 1}},
            "bits_cause_8",
            0,
        ),
        (
            "cause8-need0-bank",
            {"bits_pbmt": 1},
            {"dcache_ctrl": {"bankConflict": 1}},
            "bits_cause_8",
            0,
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_cause_memory_need_dcache_gate(
    env,
    case_id,
    pipe_updates,
    channel_updates,
    expected_cause_field,
    expected_value,
):
    """Stimulus: valid=1; use the five forward inputs to build
    needDCacheAccess=1 (fullForward=0 and isUncache=uncacheReplay=0) and
    needDCacheAccess=0 (full coverage or isUncache/uncacheReplay=1); isolate
    dcacheMSHRNack=1, dcacheResp.bits_miss=1, dcacheBankConflict=1, and
    unalignHead=1 & pipeIn.shouldFastReplay=1; include troubleMaker=0 controls.

    Expected: next-cycle cause_5 = troubleMaker&needDCacheAccess&dcacheMSHRNack;
    cause_6 = troubleMaker&needDCacheAccess&dcacheResp.bits.miss; cause_8 =
    troubleMaker&((needDCacheAccess&dcacheBankConflict)|(unalignHead&
    pipeIn.shouldFastReplay)); needDCacheAccess=0 clears 5/6; also check
    shouldFastReplay, rrBankConflictFastReplayCandidate and perf_1/3 (perf_3
    known defect observed, not passed).

    Completion: each cause has an independent positive sample and a
    needDCacheAccess=0/TM=0 blocker control; record perf_3 observation with
    LSU-HWPF-MISS-001 rather than treating it as pass.
    """
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    assert request.pipe_in["valid"] == 1
    pipe = request.pipe_in
    instr2 = (pipe["bits_accessType_instrType"] >> 2) & 1
    is_nc, is_mmio, is_uncache, is_nc_replay, is_mmio_replay = _classify(request)
    exception = _recomputed_exception(request)
    trouble_maker = int(not instr2 and not (exception or is_mmio_replay))
    need_dcache = _need_dcache_access(request)
    expect_valid = 0 if instr2 else 1
    outcome, response, idle_samples = await _settle(
        env, request, expect_valid=expect_valid, extra_idle=1
    )
    out = response.pipe_out
    assert out[expected_cause_field] == expected_value
    expected_cause_or = int(trouble_maker and (expected_value or is_uncache))
    cause_0_expected = int(trouble_maker and is_uncache and not pipe["bits_uncacheReplay"])
    for cause in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        field = f"bits_cause_{cause}"
        if field == expected_cause_field:
            wanted = expected_value
        elif field == "bits_cause_0":
            wanted = cause_0_expected
        else:
            wanted = 0
        assert out[field] == wanted, (case_id, field)
    assert out["bits_causeOrR"] == expected_cause_or
    assert out["bits_troubleMaker"] == trouble_maker
    should_fast_expected = case_id in (
        "cause5-need1-mshr-nack",
        "cause8-bank-need1",
        "cause8-unalign-fast",
    )
    assert out["bits_shouldFastReplay"] == int(should_fast_expected)
    should_wakeup = int(
        not expected_cause_or
        and not should_fast_expected
        and not is_uncache
        and not exception
        and not instr2
    )
    assert out["bits_shouldWakeup"] == should_wakeup
    assert out["bits_shouldWriteback"] == int(should_wakeup or exception)
    assert out["bits_nc"] == int(is_nc)
    assert out["bits_mmio"] == int(is_mmio)
    dcache_kill = int(
        exception
        or is_uncache
        or bool(pipe["bits_uncacheReplay"])
        or bool(pipe["bits_specialModeReplay"])
    )
    assert outcome.sample.field("comb", "dcacheKill") == dcache_kill
    assert outcome.sample.field("comb", "rrBankConflictFastReplayCandidate") == 0
    query_valid = int(_query_valid(request))
    assert outcome.sample.field("rar_nuke_query", "valid") == query_valid
    assert outcome.sample.field("raw_nuke_query", "valid") == query_valid
    dcache_resp = request.channel("dcache_resp")
    dcache_ctrl = request.channel("dcache_ctrl")
    data_valid_expected = int(
        _full_forward(request)
        or is_nc_replay
        or (
            need_dcache
            and not dcache_resp["bits_miss"]
            and not dcache_ctrl["bankConflict"]
        )
    )
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == data_valid_expected
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == data_valid_expected
    # Perf pulse observation at the second edge after the event request.
    perf = idle_samples[0].channel("perf")
    is_hw_prefetch = int(bool(instr2 and not ((pipe["bits_accessType_pftType"] >> 1) & 1)))
    assert perf["event_0_value"] == 1
    assert perf["event_1_value"] == int(
        expected_cause_field == "bits_cause_6" and expected_value == 1
    )
    assert perf["event_2_value"] == is_hw_prefetch
    # Observation only: perf_3 is structurally 0 (known LSU-HWPF-MISS-001, S-PERF-PERF3 gap);
    # this is recorded, not claimed as a correctness PASS.
    assert perf["event_3_value"] == 0


@pytest.mark.scenario("S-CAUSE-NUKE-MATCH")
@pytest.mark.parametrize(
    "case_id,pipe_updates,sta_updates,expected_cause11",
    [
        ("match-16b", {}, {}, 1),
        ("low-bit-diff-16b", {}, {"req0_bits_paddr": 0x1240}, 0),
        ("match-64b", {}, {"req0_bits_paddr": 0x1200, "req0_bits_matchType": 2}, 1),
        ("64b-diff", {}, {"req0_bits_paddr": 0x1280, "req0_bits_matchType": 2}, 0),
        ("mask-no-overlap", {}, {"req0_bits_mask": 0x0010}, 0),
        ("rob-not-older", {}, {"req0_bits_robIdx_value": 0x12}, 0),
        ("tlb-miss-gates-sta", {"bits_tlbAccessResult": 0b110}, {}, 0),
        (
            "cause11-tag-under-tlb-miss",
            {"bits_tlbAccessResult": 0b110, "bits_cause_11": 1},
            {"req0_valid": 0},
            1,
        ),
        (
            "match-req1",
            {},
            {
                "req0_valid": 0,
                "req1_valid": 1,
                "req1_bits_robIdx_flag": 0,
                "req1_bits_robIdx_value": 0x10,
                "req1_bits_robIdx_isFormer": 0,
                "req1_bits_paddr": 0x1230,
                "req1_bits_mask": 0x0001,
                "req1_bits_matchType": 0,
            },
            1,
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_cause_nuke_match_dimensions(
    env, case_id, pipe_updates, sta_updates, expected_cause11
):
    """Stimulus: valid=1; drive staNukeQueryReq_0/1 valid, bits_paddr, bits_mask,
    bits_matchType (==2 compares [47:6] 64B, otherwise [47:4] 16B), and
    bits_robIdx_*; make pipeIn robIdx/paddr/mask match or mismatch including
    low-bit-only paddr differences, mask overlap/non-overlap, robIdx older/newer,
    tlbAccessResult[2]=0/1 and pipeIn.cause_11=0/1 dimension controls.

    Expected: nuke = ((nukeMatch0|nukeMatch1) & ~tlbAccessResult[2]) |
    pipeIn.cause_11, where nukeMatchI requires valid, paddr granularity, robIdx
    age relation and mask overlap; next-cycle cause_11 = troubleMaker & nuke;
    a TLB miss gates the staNuke match but the pipeIn.cause_11 tag still applies.

    Completion: single-variable controls per match dimension prove necessity and
    sufficiency, including tlb-miss+cause_11; compare cause_11/causeOrR/
    shouldFastReplay.
    """
    sta = _sta_match_base()
    sta.update(sta_updates)
    request = LoadUnitS2Request.minimal_load(**pipe_updates).update_fields(
        "sta_nuke_query", **sta
    )
    assert request.pipe_in["valid"] == 1
    pipe = request.pipe_in
    tlb_miss = (pipe["bits_tlbAccessResult"] >> 2) & 1
    exception = _recomputed_exception(request)
    trouble_maker = int(not exception)
    outcome, response, _ = await _settle(env, request, expect_valid=1)
    out = response.pipe_out
    cause_3_expected = int(trouble_maker and tlb_miss)
    assert out["bits_cause_11"] == expected_cause11
    assert out["bits_cause_3"] == cause_3_expected
    expected_cause_or = int(bool(expected_cause11) or bool(cause_3_expected))
    assert out["bits_causeOrR"] == expected_cause_or
    for cause in (0, 1, 2, 4, 5, 6, 8, 9, 10):
        assert out[f"bits_cause_{cause}"] == 0, (case_id, cause)
    assert out["bits_troubleMaker"] == trouble_maker
    should_wakeup = int(not expected_cause_or)
    assert out["bits_shouldWakeup"] == should_wakeup
    assert out["bits_shouldWriteback"] == should_wakeup
    expected_should_fast = int(expected_cause11 and not tlb_miss)
    assert out["bits_shouldFastReplay"] == expected_should_fast
    assert outcome.sample.field("comb", "dcacheKill") == 0
    query_valid = int(_query_valid(request))
    assert outcome.sample.field("rar_nuke_query", "valid") == query_valid
    assert outcome.sample.field("raw_nuke_query", "valid") == query_valid
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == 1
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == 1


@pytest.mark.scenario("S-CAUSE-NUKE-AGE")
@pytest.mark.parametrize(
    "case_id,pipe_updates,req_updates,expected_cause11",
    [
        ("same-flag-pipe-newer", {}, {}, 1),
        ("same-flag-pipe-older", {"bits_uop_robIdx_value": 0x0F}, {}, 0),
        (
            "flag-diff",
            {},
            {"req0_bits_robIdx_flag": 1, "req0_bits_robIdx_value": 0x20},
            1,
        ),
        ("flag-diff-value-greater", {}, {"req0_bits_robIdx_flag": 1}, 0),
        (
            "same-value-former-forward",
            {},
            {"req0_bits_robIdx_value": 0x11, "req0_bits_robIdx_isFormer": 1},
            1,
        ),
        (
            "same-value-former-reverse",
            {"bits_uop_robIdx_isFormer": 1},
            {"req0_bits_robIdx_value": 0x11, "req0_bits_robIdx_isFormer": 0},
            0,
        ),
        ("wrap-7-to-0", {"bits_uop_robIdx_value": 7}, {"req0_bits_robIdx_value": 0}, 1),
        ("wrap-0-to-7", {"bits_uop_robIdx_value": 0}, {"req0_bits_robIdx_value": 7}, 0),
        ("mask-zero", {}, {"req0_bits_mask": 0}, 0),
        ("mask-single-bit-overlap", {}, {"req0_bits_mask": 0x0008}, 1),
        (
            "mask-single-bit-no-overlap",
            {"bits_mask": 0x0001},
            {"req0_bits_mask": 0x0008},
            0,
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_cause_nuke_ring_age_boundaries(
    env, case_id, pipe_updates, req_updates, expected_cause11
):
    """Stimulus: valid=1; fix equal paddr, overlapping mask, staNukeQueryReq_0
    valid=1 and tlbAccessResult[2]=0; traverse robIdx ring boundaries between
    pipeIn.robIdx and req.robIdx: same flag/value isFormer combinations
    (~pipeIn.isFormer & req.isFormer and reverse), different flag, adjacent/wrap
    values (7->0, 0->7), and req.mask=0/single-bit; record input snapshot.

    Expected: age older = (flag ^ reqFlag ^ (value > reqValue)) or (same
    flag/value & ~pipeIn.isFormer & req.isFormer); mask overlap =
    ((req.mask & pipeIn.mask) != 0) is also required; all relations satisfied
    sets nuke (cause_11), otherwise clear.

    Completion: at least one positive/negative sample per boundary direction
    compares cause_11 and same-cycle match; a direct numeric-comparison error
    algorithm must differ on the wrap boundaries.
    """
    sta = _sta_match_base()
    sta["req0_bits_paddr"] = 0x1234
    sta.update(req_updates)
    request = LoadUnitS2Request.minimal_load(**pipe_updates).update_fields(
        "sta_nuke_query", **sta
    )
    assert request.pipe_in["valid"] == 1
    pipe = request.pipe_in
    exception = _recomputed_exception(request)
    trouble_maker = int(not exception)
    outcome, response, _ = await _settle(env, request, expect_valid=1)
    out = response.pipe_out
    assert out["bits_cause_11"] == expected_cause11
    assert out["bits_causeOrR"] == expected_cause11
    for cause in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10):
        assert out[f"bits_cause_{cause}"] == 0, (case_id, cause)
    assert out["bits_troubleMaker"] == trouble_maker
    should_wakeup = int(not expected_cause11)
    assert out["bits_shouldWakeup"] == should_wakeup
    assert out["bits_shouldWriteback"] == should_wakeup
    assert out["bits_shouldFastReplay"] == expected_cause11
    assert outcome.sample.field("comb", "dcacheKill") == 0
    assert outcome.sample.field("rar_nuke_query", "valid") == 1
    assert outcome.sample.field("raw_nuke_query", "valid") == 1
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == 1
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == 1
