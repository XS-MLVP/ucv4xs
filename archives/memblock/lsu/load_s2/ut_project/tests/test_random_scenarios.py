"""Constrained random scenario tests for LoadUnitS2.

Stimulus is generated deterministically from the same seed requested by
RunToffee / --toffee-ut-seed and wired into the native DUT by conftest.py
(declared native seed).  Every cycle is still compared against the independent
model/checker for all exported ports; the explicit diversity assertions below
prove that the random stream exercised the intended behavior families instead
of a degenerate path.

Constraints (inferred legal-domain candidates per S2-LEGAL-DOMAIN):

* uop_trigger is held at 0: trigger behavior conflicts with the summary
  (S-CAUSE-TRIGGER-CONFLICT) and has no unique expected value.
* pmp_instr is held at 0: the HLVX pmpUnaccessable term is deferred
  (S-AF-PMP-HLVX).
* pftType[1] is held at 0: full-prefetch suppression conflicts with the
  summary (S-PIPE-HWPREF-END).

Random stimulus supplements the directed boundary/cross tests; it does not
replace any missing independent expected value or key directed combination.
"""

import random

import pytest

from env.bundle import FIELD_BY_CHANNEL
from transactions import TRANSACTION_INPUT_CHANNELS, LoadUnitS2Request


def _mask_fields(mask):
    return {f"bits_forwardMask_{index}": (mask >> index) & 1 for index in range(16)}


def _random_general_request(rng):
    """Build one complete request with constrained random input values."""
    channels = {
        channel: {
            name: rng.getrandbits(spec.width)
            for name, spec in FIELD_BY_CHANNEL[channel].items()
        }
        for channel in TRANSACTION_INPUT_CHANNELS
    }
    p = channels["pipe_in"]
    p["valid"] = int(rng.random() < 0.75)
    # Deferred/conflicting domains stay out of random stimulus.
    p["bits_uop_trigger"] = 0
    p["bits_accessType_pftType"] &= 0b01
    channels["pmp"]["instr"] = 0
    # Bias exception bits and type bits so clean control and exception paths
    # both occur with useful frequency.
    for bit in (3, 5, 6, 7, 13, 15, 19, 21, 23):
        p[f"bits_uop_exceptionVec_{bit}"] = int(rng.random() < 0.12)
    p["bits_accessType_instrType"] = (
        (int(rng.random() < 0.2) << 2)
        | (int(rng.random() < 0.35) << 1)
        | int(rng.random() < 0.5)
    )
    p["bits_tlbAccessResult"] = (
        (int(rng.random() < 0.25) << 2)
        | (int(rng.random() < 0.8) << 1)
        | int(rng.random() < 0.5)
    )
    p["bits_uop_robIdx_flag"] = rng.getrandbits(1)
    p["bits_uop_robIdx_value"] = rng.getrandbits(8)
    p["bits_uop_robIdx_isFormer"] = rng.getrandbits(1)
    p["bits_uop_storeSetHit"] = int(rng.random() < 0.35)
    p["bits_unalignHead"] = int(rng.random() < 0.2)
    p["bits_shouldFastReplay"] = int(rng.random() < 0.2)
    p["bits_fastReplayNukeFirst"] = int(rng.random() < 0.15)
    p["bits_uncacheReplay"] = int(rng.random() < 0.2)
    p["bits_ncReplay"] = int(rng.random() < 0.2)
    p["bits_specialModeReplay"] = int(rng.random() < 0.15)
    p["bits_cause_11"] = int(rng.random() < 0.15)

    channels["pmp"]["ld"] = int(rng.random() < 0.4)
    channels["pmp"]["mmio"] = int(rng.random() < 0.4)

    for channel in ("sq_forward", "sbuffer_forward", "uncache_forward", "mshr_forward"):
        channels[channel]["valid"] = int(rng.random() < 0.3)
    channels["sq_forward"]["bits_dataInvalid_valid"] = int(rng.random() < 0.2)
    channels["sq_forward"]["bits_forwardInvalid"] = int(rng.random() < 0.15)
    channels["sq_forward"]["bits_addrInvalid_valid"] = int(rng.random() < 0.2)
    for channel in ("sq_forward", "sbuffer_forward", "uncache_forward"):
        channels[channel]["bits_matchInvalid"] = int(rng.random() < 0.15)
    for channel in ("mshr_forward", "tld_forward"):
        channels[channel]["bits_denied"] = int(rng.random() < 0.2)
        channels[channel]["bits_corrupt"] = int(rng.random() < 0.2)
    channels["tld_forward"]["valid"] = int(rng.random() < 0.2)
    channels["uncache_bypass"]["valid"] = int(rng.random() < 0.2)
    channels["uncache_bypass"]["bits_nderr"] = int(rng.random() < 0.2)
    channels["uncache_bypass"]["bits_derr"] = int(rng.random() < 0.2)

    channels["dcache_resp"]["bits_miss"] = int(rng.random() < 0.35)
    channels["dcache_ctrl"]["mshrNack"] = int(rng.random() < 0.3)
    channels["dcache_ctrl"]["bankConflict"] = int(rng.random() < 0.3)
    channels["dcache_ctrl"]["rrBankConflict"] = int(rng.random() < 0.3)
    channels["rar_query_ready"]["ready"] = int(rng.random() < 0.65)
    channels["raw_query_ready"]["ready"] = int(rng.random() < 0.65)
    channels["rr_bank"]["grant"] = rng.getrandbits(1)

    redirect = channels["redirect"]
    redirect["valid"] = int(rng.random() < 0.4)
    if rng.random() < 0.5:
        redirect["bits_robIdx_flag"] = p["bits_uop_robIdx_flag"]
        redirect["bits_robIdx_value"] = p["bits_uop_robIdx_value"]
        redirect["bits_robIdx_isFormer"] = p["bits_uop_robIdx_isFormer"]

    pipe_paddr = p["bits_paddr"]
    pipe_mask = p["bits_mask"]
    sta = channels["sta_nuke_query"]
    for prefix in ("req0", "req1"):
        sta[f"{prefix}_valid"] = int(rng.random() < 0.3)
        match_type = rng.getrandbits(2)
        sta[f"{prefix}_bits_matchType"] = match_type
        if rng.random() < 0.5:
            shift = 6 if match_type == 2 else 4
            low = rng.getrandbits(shift)
            sta[f"{prefix}_bits_paddr"] = (pipe_paddr & ~((1 << shift) - 1)) | low
        else:
            sta[f"{prefix}_bits_paddr"] = rng.getrandbits(48)
        if rng.random() < 0.5:
            sta[f"{prefix}_bits_robIdx_flag"] = p["bits_uop_robIdx_flag"]
            sta[f"{prefix}_bits_robIdx_value"] = p["bits_uop_robIdx_value"]
        sta[f"{prefix}_bits_robIdx_isFormer"] = rng.getrandbits(1)
        if rng.random() < 0.5:
            sta[f"{prefix}_bits_mask"] = pipe_mask & rng.getrandbits(16)
        else:
            sta[f"{prefix}_bits_mask"] = rng.getrandbits(16)

    sq = channels["sq_forward"]
    stdw = channels["std_data_write"]
    for slot in ("current_0", "current_1", "previous_0", "previous_1"):
        stdw[f"{slot}_valid"] = int(rng.random() < 0.25)
        if rng.random() < 0.5:
            stdw[f"{slot}_bits_first_flag"] = sq["bits_dataInvalid_bits_first_flag"]
            stdw[f"{slot}_bits_second_flag"] = sq["bits_dataInvalid_bits_second_flag"]
            stdw[f"{slot}_bits_value"] = sq["bits_dataInvalid_bits_value"]
    return LoadUnitS2Request.from_channels(channels)


def _random_forward_request(rng):
    """Build a request focused on the five-source forward mask space."""
    choice = rng.randrange(4)
    if choice == 0:
        mask = 0
    elif choice == 1:
        mask = 1 << rng.randrange(16)
    elif choice == 2:
        mask = rng.getrandbits(16)
    else:
        shift = rng.choice((0, 4, 8, 12))
        mask = (rng.choice((0x1, 0x3, 0x7, 0xF)) << shift) & 0xFFFF

    def submask():
        roll = rng.random()
        if roll < 0.15:
            return 0
        if roll < 0.5:
            return mask & rng.getrandbits(16)
        if roll < 0.8:
            return rng.getrandbits(16)
        return mask

    request = LoadUnitS2Request.minimal_load(
        bits_mask=mask,
        bits_paddr=rng.getrandbits(48),
        bits_vaddr=rng.getrandbits(50),
        bits_fullva=rng.getrandbits(64),
        bits_uop_robIdx_flag=rng.getrandbits(1),
        bits_uop_robIdx_value=rng.getrandbits(8),
        bits_uop_robIdx_isFormer=rng.getrandbits(1),
        bits_uop_lqIdx_flag=rng.getrandbits(1),
        bits_uop_lqIdx_value=rng.getrandbits(7),
        bits_uop_sqIdx_first_flag=rng.getrandbits(1),
        bits_uop_sqIdx_second_flag=rng.getrandbits(1),
        bits_uop_sqIdx_value=rng.getrandbits(6),
        bits_uop_isRVC=rng.getrandbits(1),
        bits_uop_ftqPtr_flag=rng.getrandbits(1),
        bits_uop_ftqPtr_value=rng.getrandbits(6),
        bits_uop_ftqOffset=rng.getrandbits(5),
    )
    request = request.update_fields(
        "sq_forward",
        valid=int(rng.random() < 0.7),
        bits_dataInvalid_valid=int(rng.random() < 0.25),
        bits_dataInvalid_bits_first_flag=rng.getrandbits(1),
        bits_dataInvalid_bits_second_flag=rng.getrandbits(1),
        bits_dataInvalid_bits_value=rng.getrandbits(6),
        **_mask_fields(submask()),
    )
    request = request.update_fields(
        "sbuffer_forward",
        valid=int(rng.random() < 0.7),
        **_mask_fields(submask()),
    )
    request = request.update_fields(
        "uncache_forward",
        valid=int(rng.random() < 0.7),
        **_mask_fields(submask()),
    )
    request = request.update_fields(
        "mshr_forward",
        valid=int(rng.random() < 0.7),
        bits_denied=0,
        bits_corrupt=0,
        **_mask_fields(submask()),
    )
    request = request.update_fields("tld_forward", valid=int(rng.random() < 0.15))
    # Keep miss=1 and classification non-uncache so cause_6 projects
    # needDCacheAccess and query dataValid projects fullForward directly.
    request = request.update_fields("dcache_resp", bits_miss=1)
    request = request.update_fields(
        "dcache_ctrl",
        mshrNack=int(rng.random() < 0.5),
        bankConflict=int(rng.random() < 0.5),
        rrBankConflict=int(rng.random() < 0.5),
    )
    request = request.update_fields("rar_query_ready", ready=rng.getrandbits(1))
    request = request.update_fields("raw_query_ready", ready=rng.getrandbits(1))
    return request


def _random_nuke_request(rng):
    """Build a request focused on nuke address/mask/age matching."""
    paddr = rng.getrandbits(48)
    mask_choice = rng.randrange(3)
    if mask_choice == 0:
        mask = 0
    elif mask_choice == 1:
        mask = 1 << rng.randrange(16)
    else:
        mask = rng.getrandbits(16)
    rob_flag = rng.getrandbits(1)
    rob_value = rng.getrandbits(8)
    rob_former = rng.getrandbits(1)
    tlb = (
        (int(rng.random() < 0.2) << 2)
        | (int(rng.random() < 0.8) << 1)
        | int(rng.random() < 0.5)
    )
    request = LoadUnitS2Request.minimal_load(
        bits_paddr=paddr,
        bits_mask=mask,
        bits_uop_robIdx_flag=rob_flag,
        bits_uop_robIdx_value=rob_value,
        bits_uop_robIdx_isFormer=rob_former,
        bits_tlbAccessResult=tlb,
        bits_cause_11=int(rng.random() < 0.15),
    )
    updates = {}
    for prefix in ("req0", "req1"):
        match_type = rng.getrandbits(2)
        updates[f"{prefix}_valid"] = int(rng.random() < 0.6)
        updates[f"{prefix}_bits_matchType"] = match_type
        if rng.random() < 0.5:
            shift = 6 if match_type == 2 else 4
            low = rng.getrandbits(shift)
            updates[f"{prefix}_bits_paddr"] = (paddr & ~((1 << shift) - 1)) | low
        else:
            updates[f"{prefix}_bits_paddr"] = rng.getrandbits(48)
        if rng.random() < 0.5:
            updates[f"{prefix}_bits_robIdx_flag"] = rob_flag
            updates[f"{prefix}_bits_robIdx_value"] = rob_value
        else:
            updates[f"{prefix}_bits_robIdx_flag"] = rng.getrandbits(1)
            updates[f"{prefix}_bits_robIdx_value"] = rng.getrandbits(8)
        updates[f"{prefix}_bits_robIdx_isFormer"] = rng.getrandbits(1)
        mask_roll = rng.random()
        if mask_roll < 0.2:
            q_mask = 0
        elif mask_roll < 0.5:
            q_mask = mask & rng.getrandbits(16)
        elif mask_roll < 0.8:
            q_mask = 1 << rng.randrange(16)
        else:
            q_mask = rng.getrandbits(16)
        updates[f"{prefix}_bits_mask"] = q_mask
        updates[f"{prefix}_bits_sqIdx_first_flag"] = rng.getrandbits(1)
        updates[f"{prefix}_bits_sqIdx_second_flag"] = rng.getrandbits(1)
        updates[f"{prefix}_bits_sqIdx_value"] = rng.getrandbits(6)
    return request.update_fields("sta_nuke_query", **updates)


async def _drive_and_collect(env, requests):
    outcomes = [await env.drive(request) for request in requests]
    for _ in range(3):
        outcomes.append(await env.drive(LoadUnitS2Request.idle()))
    responses = []
    while env.pending_response_count:
        responses.append(await env.receive())
    result = await env.finish(timeout_cycles=4)
    assert result["scoreboard"].failed == 0
    return outcomes, responses, result


@pytest.mark.random
@pytest.mark.scenario("S-PIPE-ADV-NORMAL")
@pytest.mark.scenario("S-PIPE-KILL-MATCH")
@pytest.mark.scenario("S-PIPE-KILL-CONTROL")
@pytest.mark.scenario("S-PAYLOAD-PASS-THROUGH")
@pytest.mark.scenario("S-PAYLOAD-HOLD-IDLE")
@pytest.mark.scenario("S-PAYLOAD-KILL-WRITE")
@pytest.mark.scenario("S-CLASS-NCMMIO")
@pytest.mark.scenario("S-CLASS-REPLAY-DERIVE")
@pytest.mark.scenario("S-AF-SOURCES")
@pytest.mark.scenario("S-AM-TRUTH")
@pytest.mark.scenario("S-HWE-SOURCES")
@pytest.mark.scenario("S-CAUSE-TROUBLEMAKER")
@pytest.mark.scenario("S-CAUSE-STORE-PATHS")
@pytest.mark.scenario("S-CAUSE-STORE-UNCACHE0")
@pytest.mark.scenario("S-CAUSE-MEM-NEEDDC")
@pytest.mark.scenario("S-CAUSE-NUKE-MATCH")
@pytest.mark.scenario("S-CAUSE-NUKE-AGE")
@pytest.mark.scenario("S-FAST-ELIG")
@pytest.mark.scenario("S-FAST-PATHS")
@pytest.mark.scenario("S-RRBANK-CANDIDATE")
@pytest.mark.scenario("S-QUERY-REQ")
@pytest.mark.scenario("S-STATUS-WAKE-COMMON")
@pytest.mark.scenario("S-STATUS-FIELDS")
@pytest.mark.scenario("S-TRAIN-BITS")
@pytest.mark.scenario("S-MISC-DCACHEKILL")
@pytest.mark.scenario("S-PERF-PULSES")
async def test_random_constrained_pipeline_payload_and_control_stream(env, run_seed):
    """Random multi-cycle stream over pipeline, payload, control and status."""
    rng = random.Random(run_seed)
    requests = [_random_general_request(rng) for _ in range(48)]
    outcomes, responses, result = await _drive_and_collect(env, requests)
    ledger = result["ledger"]
    assert ledger["accepted"] >= 20
    assert ledger["completed"] >= 1 and ledger["cancelled"] >= 1
    assert ledger["completed"] + ledger["cancelled"] == ledger["accepted"]

    pipe_valid = {o.sample.field("pipe_out", "valid") for o in outcomes}
    assert pipe_valid == {0, 1}
    cause_or = {o.sample.field("pipe_out", "bits_causeOrR") for o in outcomes}
    assert cause_or == {0, 1}
    trouble_maker = {o.sample.field("pipe_out", "bits_troubleMaker") for o in outcomes}
    assert trouble_maker == {0, 1}
    query_valid = {o.sample.field("rar_nuke_query", "valid") for o in outcomes}
    assert query_valid == {0, 1}
    data_valid = {o.sample.field("rar_nuke_query", "bits_dataValid") for o in outcomes}
    assert data_valid == {0, 1}
    dcache_kill = {o.sample.field("comb", "dcacheKill") for o in outcomes}
    assert dcache_kill == {0, 1}
    assert any(
        o.sample.field("prefetch_train", "valid") == 1 for o in outcomes
    )
    perf0 = [o.sample.field("perf", "event_0_value") for o in outcomes]
    perf2 = [o.sample.field("perf", "event_2_value") for o in outcomes]
    assert any(value == 1 for value in perf0)
    assert any(value == 1 for value in perf2)
    # Idle cycles with random non-valid input fields must hold payload.
    assert any(not o.accepted for o in outcomes[:-3])


@pytest.mark.random
@pytest.mark.scenario("S-FWD-COVER-FULL")
@pytest.mark.scenario("S-FWD-PARTIAL-BOUNDARY")
@pytest.mark.scenario("S-CAUSE-MEM-NEEDDC")
@pytest.mark.scenario("S-QUERY-REQ")
async def test_random_forward_mask_byte_coverage(env, run_seed):
    """Random five-source byte-mask coverage and needDCacheAccess projection."""
    rng = random.Random(run_seed)
    requests = [_random_forward_request(rng) for _ in range(64)]
    outcomes, responses, result = await _drive_and_collect(env, requests)
    assert result["ledger"]["accepted"] == 64
    assert len(responses) == 64

    full_forward = {o.sample.field("rar_nuke_query", "bits_dataValid") for o in outcomes}
    assert full_forward == {0, 1}
    need_dcache = {r.pipe_out["bits_cause_6"] for r in responses}
    assert need_dcache == {0, 1}
    assert sum(1 for r in responses if r.pipe_out["bits_cause_6"] == 1) >= 5
    assert sum(
        1 for o in outcomes if o.sample.field("rar_nuke_query", "bits_dataValid") == 1
    ) >= 5


@pytest.mark.random
@pytest.mark.scenario("S-CAUSE-NUKE-MATCH")
@pytest.mark.scenario("S-CAUSE-NUKE-AGE")
async def test_random_nuke_address_mask_and_age_matching(env, run_seed):
    """Random nuke paddr granularity, mask overlap and robIdx age matching."""
    rng = random.Random(run_seed)
    requests = [_random_nuke_request(rng) for _ in range(64)]
    outcomes, responses, result = await _drive_and_collect(env, requests)
    assert result["ledger"]["accepted"] == 64
    assert len(responses) == 64
    cause_11 = {r.pipe_out["bits_cause_11"] for r in responses}
    assert cause_11 == {0, 1}
    assert sum(1 for r in responses if r.pipe_out["bits_cause_11"] == 1) >= 5
