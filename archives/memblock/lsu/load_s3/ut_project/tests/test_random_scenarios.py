"""Constrained-random LoadUnitS3 scenarios (stage 17).

Every case drives the real native DUT through the stable transaction API
(env.request(inputs=...), env.submit), derives expected values from the
independent input history / hand-derived formulas in this file and the
environment semantics model (never by reading DUT outputs), and settles all
completion obligations through env.submit / env.finish.

Random stimulus is seeded from the pytest option "toffee_ut_seed" passed by
RunToffee; the root fixture passes the same requested seed to the native
Verilator constructor (+verilator+seed+...).  Directed tests remain the primary
credit for exhaustive small matrices; these cases add input/history space for
wide fields, multi-bit conflict patterns and multi-cycle sequences only.
"""

from __future__ import annotations

import random

import pytest

pytestmark = pytest.mark.random

EXC_BITS = (23, 21, 19, 15, 13, 7, 6, 5, 4, 3)
CAUSE_BITS = (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11)
EXC_KEYS = tuple(f"uop_exceptionVec_{bit}" for bit in EXC_BITS)
UOP_LQ_FIELDS = (
    "isRVC",
    "ftqPtr_flag",
    "ftqPtr_value",
    "ftqOffset",
    "fuOpType",
    "rfWen",
    "fpWen",
    "vecWen",
    "v0Wen",
    "pdest",
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "storeSetHit",
    "waitSqIdx_first_flag",
    "waitSqIdx_second_flag",
    "waitSqIdx_value",
    "loadWaitBit",
    "loadWaitStrict",
    "lqIdx_flag",
    "lqIdx_value",
    "sqIdx_first_flag",
    "sqIdx_second_flag",
    "sqIdx_value",
)
FAST_REPLAY_FIELDS = (
    "entrance",
    "accessType_instrType",
    "accessType_pftType",
    "accessType_pftCoh",
    "uop_exceptionVec_23",
    "uop_exceptionVec_19",
    "uop_exceptionVec_15",
    "uop_exceptionVec_7",
    "uop_exceptionVec_6",
    "uop_isRVC",
    "uop_ftqPtr_flag",
    "uop_ftqPtr_value",
    "uop_ftqOffset",
    "uop_fuOpType",
    "uop_rfWen",
    "uop_fpWen",
    "uop_vecWen",
    "uop_v0Wen",
    "uop_pdest",
    "uop_robIdx_flag",
    "uop_robIdx_value",
    "uop_robIdx_isFormer",
    "uop_storeSetHit",
    "uop_waitSqIdx_first_flag",
    "uop_waitSqIdx_second_flag",
    "uop_waitSqIdx_value",
    "uop_loadWaitBit",
    "uop_loadWaitStrict",
    "uop_lqIdx_flag",
    "uop_lqIdx_value",
    "uop_sqIdx_first_flag",
    "uop_sqIdx_second_flag",
    "uop_sqIdx_value",
    "vaddr",
    "fullva",
    "size",
    "mask",
    "paddr",
    "mshrId",
    "replayQueueIdx",
    "uncacheReplay",
    "ncReplay",
)


def _seed(request) -> int:
    try:
        return int(request.config.getoption("toffee_ut_seed"))
    except (ValueError, AttributeError):
        return 1


def _rng(request, salt: int) -> random.Random:
    return random.Random(_seed(request) * 1000003 + salt)


def _p(values, key):
    return values[f"io_pipeIn_bits_{key}"]


def _c(values, key):
    return values[f"io_unalignConcat_bits_{key}"]


def _b(values, port):
    return int(values[port]) & 1


def _v(values):
    return _b(values, "io_pipeIn_valid")


def _assert_fields(result, expected):
    for name, value in expected.items():
        actual = result.comb_output(name)
        assert actual == value, f"{name}: expected {value:#x}, observed {actual:#x}"


def _random_inputs(
    env,
    rng: random.Random,
    *,
    valid=None,
    force_concat_valid=None,
    force_redirect_valid=None,
    force_unalign_tail=None,
    force_ready=None,
):
    values = dict(env.minimal_legal_request("writeback").inputs)
    for key, port in env.schema.channel_fields["pipeIn"].items():
        width = env.schema.specs[port].width
        if key == "accessType_instrType":
            # OBS-15 inferred legal non-prefetch encodings only (bit2=0).
            values[port] = rng.choice((0b001, 0b010, 0b011))
        elif key == "uop_trigger":
            # Keep head trigger 0: trigger==1 in s3Exception is an open doc/RTL conflict.
            values[port] = 0
        elif key == "rrBankConflictFastReplayGrant":
            continue
        elif key == "valid" and valid is not None:
            values[port] = valid
        else:
            values[port] = rng.getrandbits(width)
    marker_port = env.schema.channel_fields["pipeIn"]["rrBankConflictFastReplay"]
    grant_port = env.schema.channel_fields["pipeIn"]["rrBankConflictFastReplayGrant"]
    values[grant_port] = rng.getrandbits(1) if values[marker_port] else 0
    exc_mode = rng.choice(("zero", "single", "random"))
    if exc_mode == "zero":
        for key in EXC_KEYS:
            values[f"io_pipeIn_bits_{key}"] = 0
    elif exc_mode == "single":
        for key in EXC_KEYS:
            values[f"io_pipeIn_bits_{key}"] = 0
        values[f"io_pipeIn_bits_{rng.choice(EXC_KEYS)}"] = 1
    for channel in ("unalignConcat", "redirect", "dcache", "csrCtrl", "rarNukeQueryResp"):
        for key, port in env.schema.channel_fields[channel].items():
            values[port] = rng.getrandbits(env.schema.specs[port].width)
    if force_concat_valid is not None:
        values["io_unalignConcat_valid"] = force_concat_valid
    if force_redirect_valid is not None:
        values["io_redirect_valid"] = force_redirect_valid
    values["io_unalignTailValid"] = (
        rng.getrandbits(1) if force_unalign_tail is None else force_unalign_tail
    )
    values["io_fastReplay_ready"] = (
        rng.getrandbits(1) if force_ready is None else force_ready
    )
    values["reset"] = 0
    return values


def _clear_head_exceptions(values):
    for key in EXC_KEYS:
        values[f"io_pipeIn_bits_{key}"] = 0
    values["io_csrCtrl_cacheErrorEnable"] = 0
    values["io_dcacheDenied"] = 0
    values["io_dcacheCorrupt"] = 0
    values["io_dcacheError"] = 0
    values["io_dcacheReplay"] = 0
    values["io_pipeIn_bits_troubleMaker"] = 0


def _force_kill_match(values):
    values["io_redirect_valid"] = 1
    values["io_redirect_bits_level"] = 1
    values["io_redirect_bits_robIdx_flag"] = _p(values, "uop_robIdx_flag")
    values["io_redirect_bits_robIdx_value"] = _p(values, "uop_robIdx_value")
    values["io_redirect_bits_robIdx_isFormer"] = _p(values, "uop_robIdx_isFormer")


def _force_kill_miss(values):
    values["io_redirect_valid"] = 1
    values["io_redirect_bits_level"] = 0
    values["io_redirect_bits_robIdx_flag"] = _p(values, "uop_robIdx_flag")
    values["io_redirect_bits_robIdx_value"] = _p(values, "uop_robIdx_value")
    values["io_redirect_bits_robIdx_isFormer"] = _p(values, "uop_robIdx_isFormer")


def _force_clean_replay(values, *, ready=1):
    values["io_pipeIn_valid"] = 1
    values["io_pipeIn_bits_shouldFastReplay"] = 1
    values["io_pipeIn_bits_rrBankConflictFastReplay"] = 0
    values["io_pipeIn_bits_rrBankConflictFastReplayGrant"] = 0
    values["io_fastReplay_ready"] = ready
    values["io_redirect_valid"] = 0
    _clear_head_exceptions(values)
    values["io_unalignConcat_valid"] = 0
    values["io_unalignTailValid"] = 0
    values["io_pipeIn_bits_unalignHead"] = 0


def _dcache_fault(values):
    gate = _b(values, "io_csrCtrl_cacheErrorEnable") & _p(values, "troubleMaker")
    denied = gate & _b(values, "io_dcacheDenied")
    corrupt = gate & (_b(values, "io_dcacheCorrupt") | _b(values, "io_dcacheError"))
    return denied, corrupt, denied | corrupt


def _s3_exc(values, denied, corrupt):
    exc5 = _p(values, "uop_exceptionVec_5") | denied
    exc19 = (_p(values, "uop_exceptionVec_19") | corrupt) & (1 - denied)
    terms = [_p(values, f"uop_exceptionVec_{bit}") for bit in (23, 21, 15, 13, 7, 6, 4, 3)]
    terms.extend((exc19, exc5))
    return int(any(terms)), exc5, exc19


def _exception_merged(values, s3_exc):
    return s3_exc | (_b(values, "io_unalignConcat_valid") & _c(values, "hasException"))


def _ecc_replay(values, exc_merged):
    return _p(values, "troubleMaker") & _b(values, "io_dcacheReplay") & (1 - exc_merged)


def _cancel_t(values):
    return _p(values, "unalignHead") & _b(values, "io_unalignTailValid")


def _kill(values):
    pipe_flag = _p(values, "uop_robIdx_flag")
    pipe_value = _p(values, "uop_robIdx_value")
    pipe_former = _p(values, "uop_robIdx_isFormer")
    rvalid = _b(values, "io_redirect_valid")
    level = _b(values, "io_redirect_bits_level")
    rflag = _b(values, "io_redirect_bits_robIdx_flag")
    rvalue = values["io_redirect_bits_robIdx_value"]
    rformer = _b(values, "io_redirect_bits_robIdx_isFormer")
    same_rob = int(pipe_flag == rflag and pipe_value == rvalue)
    former_term = same_rob & (1 - pipe_former) & rformer
    ring_term = pipe_flag ^ rflag ^ int(pipe_value > rvalue)
    hit = (level & same_rob & int(pipe_former == rformer)) or ring_term or former_term
    return int(bool(rvalid) and bool(hit))


def _merged_exc_vector(values, s3_exc5, s3_exc19, tail_select):
    result = {}
    for bit in EXC_BITS:
        if tail_select:
            result[bit] = _c(values, f"uop_exceptionVec_{bit}")
        elif bit == 5:
            result[bit] = s3_exc5
        elif bit == 19:
            result[bit] = s3_exc19
        else:
            result[bit] = _p(values, f"uop_exceptionVec_{bit}")
    return result


def _writeback(values, denied, corrupt, s3_exc, ecc):
    fault = denied | corrupt
    s3_wake = _p(values, "shouldWakeup") & (1 - fault) & (1 - ecc)
    concat_valid = _b(values, "io_unalignConcat_valid")
    wake_merged = s3_wake & ((1 - concat_valid) | _c(values, "shouldWakeup"))
    s3_wb = (_p(values, "shouldWriteback") | fault) & (1 - ecc)
    if concat_valid:
        wb_armed = _c(values, "headAlwaysWriteback") | (
            _c(values, "writebackDependOnTail") & s3_wb
        )
    else:
        wb_armed = s3_wb
    valid = _v(values)
    cancel_t = _cancel_t(values)
    wb = valid & wb_armed
    vec_wen = _p(values, "uop_vecWen")
    ldout = wb & (1 - vec_wen) & (1 - cancel_t)
    vldout = wb & vec_wen & (1 - cancel_t)
    return {
        "fault": fault,
        "s3_wake": s3_wake,
        "wake_merged": wake_merged,
        "s3_wb": s3_wb,
        "ldout": ldout,
        "vldout": vldout,
    }


def _fast_replay(values, kill, exc_merged, ecc):
    valid = _v(values)
    sfr = _p(values, "shouldFastReplay")
    rr = _p(values, "rrBankConflictFastReplay")
    grant = _p(values, "rrBankConflictFastReplayGrant")
    allow = (1 - (sfr & rr)) | grant
    frv = valid & (1 - kill) & (1 - exc_merged) & sfr & allow & (1 - ecc)
    ready = _b(values, "io_fastReplay_ready")
    accepted = frv & ready
    cancel_t = _cancel_t(values)
    lq = valid & (1 - (1 - exc_merged) * sfr * ready * allow * (1 - ecc)) & (1 - cancel_t)
    return {"allow": allow, "frv": frv, "accepted": accepted, "lq": lq}


def _cause_bits(values, ecc):
    concat_valid = _b(values, "io_unalignConcat_valid")
    use_s4 = concat_valid & _c(values, "causeOrR")
    causes = {}
    for bit in CAUSE_BITS:
        if use_s4:
            causes[bit] = _c(values, f"cause_{bit}")
        else:
            causes[bit] = _p(values, f"cause_{bit}")
    if not use_s4:
        causes[5] = causes[5] | ecc
    bits = [0] * 13
    for bit in CAUSE_BITS:
        if causes[bit]:
            bits[bit] = 1
            break
    return bits, use_s4, causes


def _revoke(values, s3_exc, ecc):
    cause_or_r_corrected = _p(values, "causeOrR") | ecc
    s3_rev = s3_exc | cause_or_r_corrected
    s4_rev = _c(values, "hasException") | _c(values, "causeOrR")
    concat_valid = _b(values, "io_unalignConcat_valid")
    last = s3_rev | (concat_valid & s4_rev)
    lastlast = concat_valid & (1 - s4_rev) & s3_rev
    return int(bool(last)), int(bool(lastlast)), s3_rev, s4_rev


def _rollback(values, s3_exc):
    rar_v = _b(values, "io_rarNukeQueryResp_valid")
    nuke = _b(values, "io_rarNukeQueryResp_bits_nuke")
    ldld = _b(values, "io_csrCtrl_ldldVioCheckEnable")
    s3_rar = rar_v & nuke & ldld & (1 - s3_exc)
    s3_mi = _p(values, "matchInvalid") & (1 - s3_exc)
    concat_valid = _b(values, "io_unalignConcat_valid")
    match_invalid = s3_mi | (concat_valid & _c(values, "matchInvalid"))
    valid = (
        _v(values)
        & (s3_rar | (concat_valid & _c(values, "shouldRarViolation")) | match_invalid)
        & (1 - _cancel_t(values))
    )
    return {"s3_rar": s3_rar, "s3_mi": s3_mi, "mi": match_invalid, "valid": int(bool(valid))}


def _exc_info_valid(ldout, values):
    uncache = _p(values, "uncacheReplay")
    nc = _p(values, "ncReplay")
    return ldout & (1 - (uncache & (1 - nc)))


def _pipeout_bits(
    values,
    s3_exc,
    s3_exc5,
    s3_exc19,
    cause_5_corr,
    cause_or_r_corr,
    s3_wb,
    s3_mi,
    s3_rar,
    s3_wake,
):
    po = "io_pipeOut_bits_"
    bits = {
        po + "entrance": _p(values, "entrance"),
        po + "uop_trigger": _p(values, "uop_trigger"),
        po + "vaddr": _p(values, "vaddr"),
        po + "fullva": _p(values, "fullva"),
        po + "mask": _p(values, "mask"),
        po + "paddr": _p(values, "paddr"),
        po + "gpaddr": _p(values, "gpaddr"),
        po + "mshrId": _p(values, "mshrId"),
        po + "replayQueueIdx": _p(values, "replayQueueIdx"),
        po + "tlbException_vaNeedExt": _p(values, "tlbException_vaNeedExt"),
        po + "isForVSnonLeafPTE": _p(values, "isForVSnonLeafPTE"),
        po + "specialModeReplay": _p(values, "specialModeReplay"),
        po + "handledByMSHR": _p(values, "handledByMSHR"),
        po + "tlbId": _p(values, "tlbId"),
        po + "tlbFull": _p(values, "tlbFull"),
        po + "causeOrR": cause_or_r_corr,
        po + "matchInvalid": s3_mi,
        po + "shouldWakeup": s3_wake,
        po + "hasException": s3_exc,
        po + "headAlwaysWriteback": s3_exc | s3_mi,
        po + "writebackDependOnTail": s3_wb & (1 - s3_exc) & (1 - s3_mi),
        po + "shouldRarViolation": s3_rar,
    }
    for bit in EXC_BITS:
        if bit == 5:
            value = s3_exc5
        elif bit == 19:
            value = s3_exc19
        else:
            value = _p(values, f"uop_exceptionVec_{bit}")
        bits[po + f"uop_exceptionVec_{bit}"] = value
    for bit in CAUSE_BITS:
        bits[po + f"cause_{bit}"] = cause_5_corr if bit == 5 else _p(values, f"cause_{bit}")
    return bits


# ---------------------------------------------------------------------------
# G-DOMAIN
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S3-DOMAIN-IFACE")
async def test_random_domain_iface_ready_noninterference(env, request):
    """R-DOMAIN-001: random legal transactions; ready only affects fastReplay/LQ."""
    await env.reset()
    rng = _rng(request, 1)
    for forbidden in ("io_pipeIn_ready", "io_pipeOut_ready", "io_lqWrite_ready"):
        assert forbidden not in env.bundle.spec_by_name
    for _ in range(16):
        values = _random_inputs(env, rng)
        v0 = dict(values, io_fastReplay_ready=0)
        v1 = dict(values, io_fastReplay_ready=1)
        r0 = await env.submit(env.request(inputs=v0))
        r1 = await env.submit(env.request(inputs=v1))
        for name in r0.comb_outputs:
            if name == "io_lqWrite_valid" or name.startswith("io_pipeOut_"):
                continue
            assert r1.comb_outputs[name] == r0.comb_outputs[name], name
        kill = _kill(values)
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, _s3_5, _s3_19 = _s3_exc(values, denied, corrupt)
        exc_merged = _exception_merged(values, s3_exc)
        ecc = _ecc_replay(values, exc_merged)
        cancel_t = _cancel_t(values)
        valid = _v(values)
        sfr = _p(values, "shouldFastReplay")
        rr = _p(values, "rrBankConflictFastReplay")
        grant = _p(values, "rrBankConflictFastReplayGrant")
        allow = (1 - (sfr & rr)) | grant
        lq0 = valid & (1 - cancel_t)
        lq1 = valid & (1 - (1 - exc_merged) * sfr * 1 * allow * (1 - ecc)) & (1 - cancel_t)
        assert r0.comb_output("io_lqWrite_valid") == lq0
        assert r1.comb_output("io_lqWrite_valid") == lq1
        assert r0.pipe_out_valid == r1.pipe_out_valid == (valid & cancel_t & (1 - kill))
    await env.finish()


# ---------------------------------------------------------------------------
# G-KILL / G-CANCEL
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S3-KILL-PAIR")
async def test_random_kill_pair_formula_and_effects(env, request):
    """R-KILL-001: random redirect/head identity pairs hit and miss the kill formula."""
    await env.reset()
    rng = _rng(request, 2)
    seen_kill = set()
    for i in range(24):
        values = _random_inputs(env, rng, valid=1)
        if i % 4 == 0:
            _force_kill_match(values)
        elif i % 4 == 1:
            _force_kill_miss(values)
        result = await env.submit(env.request(inputs=values))
        kill = _kill(values)
        seen_kill.add(kill)
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, _s3_5, _s3_19 = _s3_exc(values, denied, corrupt)
        exc_merged = _exception_merged(values, s3_exc)
        ecc = _ecc_replay(values, exc_merged)
        wb = _writeback(values, denied, corrupt, s3_exc, ecc)
        fr = _fast_replay(values, kill, exc_merged, ecc)
        cancel_t = _cancel_t(values)
        valid = _v(values)
        assert result.comb_output("io_fastReplay_valid") == fr["frv"]
        assert result.pipe_out_valid == (valid & cancel_t & (1 - kill))
        assert result.comb_output("io_ldout_toRob_valid") == wb["ldout"]
        assert result.comb_output("io_vldout_toRob_valid") == wb["vldout"]
        assert result.comb_output("io_lqWrite_valid") == fr["lq"]
        wake_active = wb["wake_merged"] & valid & (1 - cancel_t)
        assert result.comb_output("io_ldout_toIntRf_valid") == (_p(values, "uop_rfWen") & wake_active)
    assert seen_kill == {0, 1}
    await env.finish()


@pytest.mark.scenario("S3-CANCEL-SIGNAL")
async def test_random_cancel_signal_formula(env, request):
    """R-CANCEL-001: io_cancel = valid & (cancel_T | ~shouldWakeup & instrType[0])."""
    await env.reset()
    rng = _rng(request, 3)
    seen = set()
    for i in range(24):
        values = _random_inputs(env, rng)
        if i == 0:
            values["io_pipeIn_valid"] = 1
            values["io_pipeIn_bits_unalignHead"] = 1
            values["io_unalignTailValid"] = 1
        elif i == 1:
            values["io_pipeIn_valid"] = 1
            values["io_pipeIn_bits_unalignHead"] = 0
            values["io_pipeIn_bits_shouldWakeup"] = 0
            values["io_pipeIn_bits_accessType_instrType"] = 0b001
            values["io_unalignConcat_valid"] = 1
            values["io_unalignConcat_bits_shouldWakeup"] = 1
        elif i == 2:
            values["io_pipeIn_valid"] = 1
            values["io_pipeIn_bits_unalignHead"] = 0
            values["io_pipeIn_bits_shouldWakeup"] = 1
            values["io_pipeIn_bits_accessType_instrType"] = 0b001
            values["io_unalignConcat_valid"] = 0
            _clear_head_exceptions(values)
        result = await env.submit(env.request(inputs=values))
        kill = _kill(values)
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, _s3_5, _s3_19 = _s3_exc(values, denied, corrupt)
        exc_merged = _exception_merged(values, s3_exc)
        ecc = _ecc_replay(values, exc_merged)
        wb = _writeback(values, denied, corrupt, s3_exc, ecc)
        cancel_t = _cancel_t(values)
        valid = _v(values)
        instr0 = _p(values, "accessType_instrType") & 1
        io_cancel = valid & (cancel_t | ((1 - wb["wake_merged"]) & instr0))
        assert result.comb_output("io_cancel") == io_cancel
        assert result.pipe_out_valid == (valid & cancel_t & (1 - kill))
        wake_active = wb["wake_merged"] & valid & (1 - cancel_t)
        assert result.comb_output("io_ldout_toIntRf_valid") == (_p(values, "uop_rfWen") & wake_active)
        assert result.comb_output("io_ldout_toFpRf_valid") == (_p(values, "uop_fpWen") & wake_active)
        assert result.comb_output("io_vldout_toVecRf_valid") == (_p(values, "uop_vecWen") & wake_active)
        assert result.comb_output("io_vldout_toV0Rf_valid") == (_p(values, "uop_v0Wen") & wake_active)
        assert result.comb_output("io_vldS3WakeUp_wen") == (_p(values, "uop_vecWen") & wake_active)
        seen.add(io_cancel)
    assert seen == {0, 1}
    await env.finish()


# ---------------------------------------------------------------------------
# G-CONCAT
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S3-CONCAT-FIELDS")
async def test_random_concat_fields_selection(env, request):
    """R-CONCAT-001: E=concat.valid&hasException and useS4HeadReplay select independently."""
    await env.reset()
    rng = _rng(request, 4)
    for i in range(24):
        values = _random_inputs(env, rng)
        if i % 4 == 0:
            values["io_unalignConcat_valid"] = 0
        elif i % 4 == 1:
            values["io_unalignConcat_valid"] = 1
            values["io_unalignConcat_bits_hasException"] = 0
            values["io_unalignConcat_bits_causeOrR"] = 1
        elif i % 4 == 2:
            values["io_unalignConcat_valid"] = 1
            values["io_unalignConcat_bits_hasException"] = 1
            values["io_unalignConcat_bits_causeOrR"] = 0
        else:
            values["io_unalignConcat_valid"] = 1
            values["io_unalignConcat_bits_hasException"] = 1
            values["io_unalignConcat_bits_causeOrR"] = 1
        result = await env.submit(env.request(inputs=values))
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, s3_exc5, s3_exc19 = _s3_exc(values, denied, corrupt)
        concat_valid = _b(values, "io_unalignConcat_valid")
        tail_select = concat_valid & _c(values, "hasException")
        exc_merged = s3_exc | tail_select
        ecc = _ecc_replay(values, exc_merged)
        merged_exc = _merged_exc_vector(values, s3_exc5, s3_exc19, tail_select)
        use_s4 = concat_valid & _c(values, "causeOrR")
        mshr_tail = concat_valid & _c(values, "cause_6")
        sel_paddr = _c(values, "paddr") if concat_valid else _p(values, "paddr")
        expected = {
            "io_ldout_toRob_bits_trigger": _c(values, "uop_trigger") if tail_select else _p(values, "uop_trigger"),
            "io_lqWrite_bits_fullva": _c(values, "fullva") if tail_select else _p(values, "fullva"),
            "io_lqWrite_bits_gpaddr": _c(values, "gpaddr") if tail_select else _p(values, "gpaddr"),
            "io_lqWrite_bits_isForVSnonLeafPTE": _c(values, "isForVSnonLeafPTE") if tail_select else _p(values, "isForVSnonLeafPTE"),
            "io_lqWrite_bits_vaddr": _c(values, "vaddr") if concat_valid else _p(values, "vaddr"),
            "io_lqWrite_bits_mask": _c(values, "mask") if concat_valid else _p(values, "mask"),
            "io_lqWrite_bits_paddr": sel_paddr,
            "io_lqWrite_bits_schedIndex": _c(values, "replayQueueIdx") if concat_valid else _p(values, "replayQueueIdx"),
            "io_lqWrite_bits_handledByMSHR": _c(values, "handledByMSHR") if mshr_tail else _p(values, "handledByMSHR"),
            "io_lqWrite_bits_rep_info_mshr_id": _c(values, "mshrId") if mshr_tail else _p(values, "mshrId"),
            "io_lqWrite_bits_rep_info_last_beat": (sel_paddr >> 5) & 1,
            "io_lqWrite_bits_rep_info_need_rep": int(bool(use_s4 or (_p(values, "causeOrR") | ecc))),
            "io_lqWrite_bits_rep_info_rep_from_unalign_head": int(bool(use_s4)),
            "io_lqWrite_bits_rep_info_tlb_id": _c(values, "tlbId") if use_s4 else _p(values, "tlbId"),
            "io_lqWrite_bits_rep_info_tlb_full": _c(values, "tlbFull") if use_s4 else _p(values, "tlbFull"),
            "io_exceptionInfo_bits_vaNeedExt": _c(values, "tlbException_vaNeedExt") if tail_select else _p(values, "tlbException_vaNeedExt"),
            "io_exceptionInfo_bits_isHyper": _p(values, "tlbException_isHyper"),
            "io_exceptionInfo_bits_vaddr": _c(values, "fullva") if tail_select else _p(values, "fullva"),
            "io_exceptionInfo_bits_gpaddr": _c(values, "gpaddr") if tail_select else _p(values, "gpaddr"),
            "io_exceptionInfo_bits_isForVSnonLeafPTE": _c(values, "isForVSnonLeafPTE") if tail_select else _p(values, "isForVSnonLeafPTE"),
        }
        for bit in EXC_BITS:
            expected[f"io_ldout_toRob_bits_exceptionVec_{bit}"] = merged_exc[bit]
            expected[f"io_vldout_toRob_bits_exceptionVec_{bit}"] = merged_exc[bit]
            expected[f"io_lqWrite_bits_uop_exceptionVec_{bit}"] = merged_exc[bit]
            expected[f"io_exceptionInfo_bits_exceptionVec_{bit}"] = merged_exc[bit]
        cause_bits, _use_s4, _causes = _cause_bits(values, ecc)
        for bit in range(13):
            expected[f"io_lqWrite_bits_rep_info_cause_{bit}"] = cause_bits[bit]
        _assert_fields(result, expected)
    await env.finish()


@pytest.mark.scenario("S3-CONCAT-PIPEOUT")
async def test_random_concat_pipeout_head_sequence(env, request):
    """R-CONCAT-001/R-REG-001: registered pipeOut always keeps head+s3 fields."""
    await env.reset()
    rng = _rng(request, 5)
    expected_bits = None
    for i in range(16):
        values = _random_inputs(env, rng, valid=1 if i == 0 else None)
        if i > 0:
            values["io_pipeIn_valid"] = rng.getrandbits(1)
        if i % 3 == 1:
            values["io_pipeIn_bits_unalignHead"] = 1
            values["io_unalignTailValid"] = 1
        elif i % 3 == 2:
            values["io_pipeIn_bits_unalignHead"] = 0
        result = await env.submit(env.request(inputs=values))
        kill = _kill(values)
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, s3_exc5, s3_exc19 = _s3_exc(values, denied, corrupt)
        concat_valid = _b(values, "io_unalignConcat_valid")
        tail_select = concat_valid & _c(values, "hasException")
        ecc = _ecc_replay(values, s3_exc | tail_select)
        wb = _writeback(values, denied, corrupt, s3_exc, ecc)
        rb = _rollback(values, s3_exc)
        cause_5_corr = _p(values, "cause_5") | ecc
        cause_or_r_corr = _p(values, "causeOrR") | ecc
        bits = _pipeout_bits(
            values,
            s3_exc,
            s3_exc5,
            s3_exc19,
            cause_5_corr,
            cause_or_r_corr,
            wb["s3_wb"],
            rb["s3_mi"],
            rb["s3_rar"],
            wb["s3_wake"],
        )
        if _v(values):
            expected_bits = bits
        if expected_bits is not None:
            for name, value in expected_bits.items():
                assert result.edge_outputs[name] == value, (i, name)
        assert result.pipe_out_valid == (_v(values) & _cancel_t(values) & (1 - kill))
    await env.finish()


# ---------------------------------------------------------------------------
# G-WB / G-RFW
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S3-WB-ARM")
async def test_random_wb_arm_and_rf_independence(env, request):
    """R-WB-001/R-RFW-001: random writeback arming, mutual exclusion, RF independence."""
    await env.reset()
    rng = _rng(request, 6)
    seen = set()
    for i in range(24):
        values = _random_inputs(env, rng)
        if i < 3:
            values["io_pipeIn_valid"] = 1
            values["io_pipeIn_bits_unalignHead"] = 0
            values["io_unalignTailValid"] = 0
            values["io_unalignConcat_valid"] = 0
            _clear_head_exceptions(values)
            values["io_pipeIn_bits_shouldWriteback"] = 1 if i < 2 else 0
            values["io_pipeIn_bits_uop_vecWen"] = 0 if i in (0, 2) else 1
        result = await env.submit(env.request(inputs=values))
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, _s3_5, _s3_19 = _s3_exc(values, denied, corrupt)
        tail_select = _b(values, "io_unalignConcat_valid") & _c(values, "hasException")
        ecc = _ecc_replay(values, s3_exc | tail_select)
        wb = _writeback(values, denied, corrupt, s3_exc, ecc)
        ldout = wb["ldout"]
        vldout = wb["vldout"]
        seen.add((ldout, vldout))
        assert result.comb_output("io_ldout_toRob_valid") == ldout
        assert result.comb_output("io_vldout_toRob_valid") == vldout
        assert not (ldout and vldout)
        assert result.comb_output("io_lqWrite_bits_updateAddrValid") == (ldout | vldout)
        assert result.comb_output("io_exceptionInfo_valid") == _exc_info_valid(ldout, values)
        cancel_t = _cancel_t(values)
        wake_active = wb["wake_merged"] & _v(values) & (1 - cancel_t)
        assert result.comb_output("io_ldout_toIntRf_valid") == (_p(values, "uop_rfWen") & wake_active)
        assert result.comb_output("io_ldout_toFpRf_valid") == (_p(values, "uop_fpWen") & wake_active)
        assert result.comb_output("io_vldout_toVecRf_valid") == (_p(values, "uop_vecWen") & wake_active)
        assert result.comb_output("io_vldout_toV0Rf_valid") == (_p(values, "uop_v0Wen") & wake_active)
        assert result.comb_output("io_vldS3WakeUp_wen") == (_p(values, "uop_vecWen") & wake_active)
    assert {(1, 0), (0, 1), (0, 0)} <= seen
    await env.finish()


@pytest.mark.scenario("S3-RFW-PDEST")
async def test_random_rfw_pdest_width_mapping(env, request):
    """R-RFW-001: random 8-bit pdest passes through; vldS3WakeUp truncates to 7 bits."""
    await env.reset()
    rng = _rng(request, 7)
    seen_rf = False
    seen_lq = False
    seen_fr = False
    for i in range(16):
        values = _random_inputs(env, rng, valid=1)
        pdest = (0x00, 0x7F, 0x80, 0xFF)[i] if i < 4 else rng.getrandbits(8)
        values["io_pipeIn_bits_uop_pdest"] = pdest
        if i % 2 == 0:
            values["io_pipeIn_bits_shouldWakeup"] = 1
            values["io_pipeIn_bits_unalignHead"] = 0
            values["io_unalignTailValid"] = 0
            values["io_unalignConcat_valid"] = 0
            _clear_head_exceptions(values)
            values["io_pipeIn_bits_shouldFastReplay"] = 0
            values["io_pipeIn_bits_uop_rfWen"] = 1
        else:
            _force_clean_replay(values, ready=1)
        result = await env.submit(env.request(inputs=values))
        assert result.comb_output("io_ldout_toIntRf_bits_pdest") == pdest
        assert result.comb_output("io_ldout_toFpRf_bits_pdest") == pdest
        assert result.comb_output("io_vldout_pdest") == pdest
        assert result.comb_output("io_vldS3WakeUp_pdest") == (pdest & 0x7F)
        if result.comb_output("io_lqWrite_valid"):
            assert result.comb_output("io_lqWrite_bits_uop_pdest") == pdest
            seen_lq = True
        if result.comb_output("io_fastReplay_valid"):
            assert result.comb_output("io_fastReplay_bits_uop_pdest") == pdest
            seen_fr = True
        if any(
            result.comb_output(name)
            for name in (
                "io_ldout_toIntRf_valid",
                "io_ldout_toFpRf_valid",
                "io_vldout_toVecRf_valid",
                "io_vldout_toV0Rf_valid",
            )
        ):
            seen_rf = True
    assert seen_rf and seen_lq and seen_fr
    await env.finish()


# ---------------------------------------------------------------------------
# G-LQ
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S3-LQ-ADDR-SELECT")
async def test_random_lq_addr_select_fields(env, request):
    """R-LQ-001: random head/tail address and attribute field selection."""
    await env.reset()
    rng = _rng(request, 8)
    for i in range(24):
        values = _random_inputs(env, rng)
        if i % 4 == 0:
            values["io_unalignConcat_valid"] = 0
        else:
            values["io_unalignConcat_valid"] = 1
        result = await env.submit(env.request(inputs=values))
        concat_valid = _b(values, "io_unalignConcat_valid")
        tail_select = concat_valid & _c(values, "hasException")
        entrance = _p(values, "entrance")
        concat_entrance = _c(values, "entrance")
        mshr_tail = concat_valid & _c(values, "cause_6")
        expected = {
            "io_lqWrite_bits_vaddr": _c(values, "vaddr") if concat_valid else _p(values, "vaddr"),
            "io_lqWrite_bits_mask": _c(values, "mask") if concat_valid else _p(values, "mask"),
            "io_lqWrite_bits_paddr": _c(values, "paddr") if concat_valid else _p(values, "paddr"),
            "io_lqWrite_bits_fullva": _c(values, "fullva") if tail_select else _p(values, "fullva"),
            "io_lqWrite_bits_gpaddr": _c(values, "gpaddr") if tail_select else _p(values, "gpaddr"),
            "io_lqWrite_bits_isForVSnonLeafPTE": _c(values, "isForVSnonLeafPTE") if tail_select else _p(values, "isForVSnonLeafPTE"),
            "io_lqWrite_bits_nc": _p(values, "nc") | (_p(values, "uncacheReplay") & _p(values, "ncReplay")),
            "io_lqWrite_bits_mmio": _p(values, "mmio"),
            "io_lqWrite_bits_memBackTypeMM": 1 - _p(values, "pmp_mmio"),
            "io_lqWrite_bits_isvec": (_p(values, "accessType_instrType") >> 1) & 1,
            "io_lqWrite_bits_alignedType": _p(values, "size"),
            "io_lqWrite_bits_isLoadReplay": (
                ((entrance >> 1) & 1)
                | ((entrance >> 3) & 1)
                | ((((concat_entrance >> 1) & 1) | ((concat_entrance >> 3) & 1)) & concat_valid)
            ),
            "io_lqWrite_bits_handledByMSHR": _c(values, "handledByMSHR") if mshr_tail else _p(values, "handledByMSHR"),
            "io_lqWrite_bits_schedIndex": _c(values, "replayQueueIdx") if concat_valid else _p(values, "replayQueueIdx"),
            "io_lqWrite_bits_isHyper": _p(values, "tlbException_isHyper"),
        }
        _assert_fields(result, expected)
    await env.finish()


@pytest.mark.scenario("S3-LQ-UOP-HEAD")
async def test_random_lq_uop_fields_from_head(env, request):
    """R-LQ-001: random LQ uop fields equal head input; invalid/cancel cycles do not write."""
    await env.reset()
    rng = _rng(request, 9)
    for i in range(16):
        values = _random_inputs(env, rng)
        if i % 4 == 0:
            values["io_pipeIn_valid"] = 0
        result = await env.submit(env.request(inputs=values))
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, _s3_5, _s3_19 = _s3_exc(values, denied, corrupt)
        tail_select = _b(values, "io_unalignConcat_valid") & _c(values, "hasException")
        ecc = _ecc_replay(values, s3_exc | tail_select)
        wb = _writeback(values, denied, corrupt, s3_exc, ecc)
        cancel_t = _cancel_t(values)
        expected = {
            f"io_lqWrite_bits_uop_{field}": _p(values, f"uop_{field}")
            for field in UOP_LQ_FIELDS
        }
        expected["io_lqWrite_bits_updateAddrValid"] = wb["ldout"] | wb["vldout"]
        expected["io_lqWrite_bits_isHyper"] = _p(values, "tlbException_isHyper")
        _assert_fields(result, expected)
        if _v(values) == 0 or cancel_t == 1:
            assert result.comb_output("io_lqWrite_valid") == 0
    await env.finish()


@pytest.mark.scenario("S3-LQ-CAUSE-PRIORITY")
async def test_random_lq_cause_priority_and_ecc(env, request):
    """R-LQ-002/R-FAULT-001: random multi-bit causes, priority, useS4HeadReplay and ecc."""
    await env.reset()
    rng = _rng(request, 10)
    seen_use_s4 = set()
    seen_conflict = False
    for i in range(24):
        values = _random_inputs(env, rng)
        if i % 4 == 0:
            values["io_unalignConcat_valid"] = 1
            values["io_unalignConcat_bits_causeOrR"] = 1
        elif i % 4 == 1:
            values["io_unalignConcat_valid"] = 1
            values["io_unalignConcat_bits_causeOrR"] = 0
        result = await env.submit(env.request(inputs=values))
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, _s3_5, _s3_19 = _s3_exc(values, denied, corrupt)
        tail_select = _b(values, "io_unalignConcat_valid") & _c(values, "hasException")
        ecc = _ecc_replay(values, s3_exc | tail_select)
        bits, use_s4, causes = _cause_bits(values, ecc)
        seen_use_s4.add(int(bool(use_s4)))
        if sum(causes[bit] for bit in CAUSE_BITS) >= 2:
            seen_conflict = True
        for bit in range(13):
            assert result.comb_output(f"io_lqWrite_bits_rep_info_cause_{bit}") == bits[bit], (i, bit)
        assert result.comb_output("io_lqWrite_bits_rep_info_cause_7") == 0
        assert result.comb_output("io_lqWrite_bits_rep_info_cause_12") == 0
        assert result.comb_output("io_lqWrite_bits_rep_info_need_rep") == int(
            bool(use_s4 or (_p(values, "causeOrR") | ecc))
        )
        assert result.comb_output("io_lqWrite_bits_rep_info_rep_from_unalign_head") == int(bool(use_s4))
    assert seen_use_s4 == {0, 1}
    assert seen_conflict
    await env.finish()


@pytest.mark.scenario("S3-LQ-REPINFO")
async def test_random_lq_repinfo_selection(env, request):
    """R-LQ-002/R-LQ-001: random rep_info/mshr/tlb/sched field selection."""
    await env.reset()
    rng = _rng(request, 11)
    for i in range(24):
        values = _random_inputs(env, rng)
        result = await env.submit(env.request(inputs=values))
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, _s3_5, _s3_19 = _s3_exc(values, denied, corrupt)
        concat_valid = _b(values, "io_unalignConcat_valid")
        tail_select = concat_valid & _c(values, "hasException")
        ecc = _ecc_replay(values, s3_exc | tail_select)
        use_s4 = concat_valid & _c(values, "causeOrR")
        mshr_tail = concat_valid & _c(values, "cause_6")
        sel_paddr = _c(values, "paddr") if concat_valid else _p(values, "paddr")
        expected = {
            "io_lqWrite_bits_rep_info_need_rep": int(bool(use_s4 or (_p(values, "causeOrR") | ecc))),
            "io_lqWrite_bits_rep_info_last_beat": (sel_paddr >> 5) & 1,
            "io_lqWrite_bits_rep_info_mshr_id": _c(values, "mshrId") if mshr_tail else _p(values, "mshrId"),
            "io_lqWrite_bits_rep_info_tlb_id": _c(values, "tlbId") if use_s4 else _p(values, "tlbId"),
            "io_lqWrite_bits_rep_info_tlb_full": _c(values, "tlbFull") if use_s4 else _p(values, "tlbFull"),
            "io_lqWrite_bits_rep_info_rep_from_unalign_head": int(bool(use_s4)),
            "io_lqWrite_bits_handledByMSHR": _c(values, "handledByMSHR") if mshr_tail else _p(values, "handledByMSHR"),
            "io_lqWrite_bits_schedIndex": _c(values, "replayQueueIdx") if concat_valid else _p(values, "replayQueueIdx"),
            "io_lqWrite_bits_rep_info_data_inv_sq_idx_first_flag": _p(values, "dataInvalidSqIdx_first_flag"),
            "io_lqWrite_bits_rep_info_data_inv_sq_idx_second_flag": _p(values, "dataInvalidSqIdx_second_flag"),
            "io_lqWrite_bits_rep_info_data_inv_sq_idx_value": _p(values, "dataInvalidSqIdx_value"),
            "io_lqWrite_bits_rep_info_addr_inv_sq_idx_first_flag": _p(values, "addrInvalidSqIdx_first_flag"),
            "io_lqWrite_bits_rep_info_addr_inv_sq_idx_second_flag": _p(values, "addrInvalidSqIdx_second_flag"),
            "io_lqWrite_bits_rep_info_addr_inv_sq_idx_value": _p(values, "addrInvalidSqIdx_value"),
        }
        _assert_fields(result, expected)
    await env.finish()


@pytest.mark.scenario("S3-LQ-VALID")
async def test_random_lq_valid_gates(env, request):
    """R-LQ-001/R-REPLAY-001: random lqWrite_valid gates and accepted-fastReplay exclusion."""
    await env.reset()
    rng = _rng(request, 12)
    for i in range(24):
        values = _random_inputs(env, rng)
        if i < 8:
            if i == 0:
                _force_clean_replay(values, ready=1)
            elif i == 1:
                _force_clean_replay(values, ready=0)
            elif i == 2:
                _force_clean_replay(values, ready=1)
                values["io_pipeIn_bits_rrBankConflictFastReplay"] = 1
                values["io_pipeIn_bits_rrBankConflictFastReplayGrant"] = 0
            elif i == 3:
                _force_clean_replay(values, ready=1)
                _force_kill_match(values)
            elif i == 4:
                _force_clean_replay(values, ready=1)
                values["io_pipeIn_bits_uop_exceptionVec_5"] = 1
            elif i == 5:
                _force_clean_replay(values, ready=1)
                values["io_pipeIn_bits_troubleMaker"] = 1
                values["io_dcacheReplay"] = 1
            elif i == 6:
                _force_clean_replay(values, ready=1)
                values["io_pipeIn_valid"] = 0
            else:
                _force_clean_replay(values, ready=1)
                values["io_pipeIn_bits_unalignHead"] = 1
                values["io_unalignTailValid"] = 1
        result = await env.submit(env.request(inputs=values))
        kill = _kill(values)
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, _s3_5, _s3_19 = _s3_exc(values, denied, corrupt)
        exc_merged = _exception_merged(values, s3_exc)
        ecc = _ecc_replay(values, exc_merged)
        fr = _fast_replay(values, kill, exc_merged, ecc)
        cancel_t = _cancel_t(values)
        assert result.comb_output("io_fastReplay_valid") == fr["frv"]
        assert result.comb_output("io_lqWrite_valid") == fr["lq"]
        if fr["accepted"]:
            assert fr["lq"] == 0
        if _v(values) == 0 or cancel_t == 1:
            assert fr["lq"] == 0
    await env.finish()


# ---------------------------------------------------------------------------
# G-REPLAY / G-REVOKE / G-ROLLBACK / G-EXCINFO / G-FAULT / G-REG
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S3-REPLAY-ACCEPT")
async def test_random_replay_accept_gates(env, request):
    """R-REPLAY-001: random valid/ready/grant/kill/exception/ecc acceptance gates."""
    await env.reset()
    rng = _rng(request, 13)
    seen = {
        "accepted": 0,
        "backpressured": 0,
        "no_grant": 0,
        "kill_suppressed": 0,
        "exc_suppressed": 0,
        "ecc_suppressed": 0,
    }
    for i in range(24):
        values = _random_inputs(env, rng)
        if i < 6:
            if i == 0:
                _force_clean_replay(values, ready=1)
            elif i == 1:
                _force_clean_replay(values, ready=0)
            elif i == 2:
                _force_clean_replay(values, ready=1)
                values["io_pipeIn_bits_rrBankConflictFastReplay"] = 1
                values["io_pipeIn_bits_rrBankConflictFastReplayGrant"] = 0
            elif i == 3:
                _force_clean_replay(values, ready=1)
                _force_kill_match(values)
            elif i == 4:
                _force_clean_replay(values, ready=1)
                values["io_pipeIn_bits_uop_exceptionVec_5"] = 1
            else:
                _force_clean_replay(values, ready=1)
                values["io_pipeIn_bits_troubleMaker"] = 1
                values["io_dcacheReplay"] = 1
        result = await env.submit(env.request(inputs=values))
        kill = _kill(values)
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, _s3_5, _s3_19 = _s3_exc(values, denied, corrupt)
        exc_merged = _exception_merged(values, s3_exc)
        ecc = _ecc_replay(values, exc_merged)
        fr = _fast_replay(values, kill, exc_merged, ecc)
        assert result.comb_output("io_fastReplay_valid") == fr["frv"]
        assert result.comb_output("io_lqWrite_valid") == fr["lq"]
        ready = _b(values, "io_fastReplay_ready")
        if fr["frv"] and ready:
            seen["accepted"] += 1
        if fr["frv"] and not ready:
            seen["backpressured"] += 1
        if _p(values, "shouldFastReplay") and _p(values, "rrBankConflictFastReplay") and not _p(
            values, "rrBankConflictFastReplayGrant"
        ):
            seen["no_grant"] += 1
        if kill:
            seen["kill_suppressed"] += 1
        if exc_merged:
            seen["exc_suppressed"] += 1
        if ecc:
            seen["ecc_suppressed"] += 1
    assert all(count > 0 for count in seen.values()), seen
    await env.finish()


@pytest.mark.scenario("S3-REPLAY-PAYLOAD")
async def test_random_replay_payload_head_only(env, request):
    """R-REPLAY-001: accepted fastReplay exports head fields only, never tail."""
    await env.reset()
    rng = _rng(request, 14)
    for i in range(12):
        values = _random_inputs(env, rng, valid=1)
        _force_clean_replay(values, ready=1)
        values["io_unalignConcat_valid"] = 1
        values["io_unalignConcat_bits_hasException"] = 0
        values["io_unalignConcat_bits_causeOrR"] = 0
        values["io_unalignConcat_bits_entrance"] = _p(values, "entrance") ^ 0xFF
        values["io_unalignConcat_bits_vaddr"] = _p(values, "vaddr") ^ 0x1
        result = await env.submit(env.request(inputs=values))
        assert result.comb_output("io_fastReplay_valid") == 1
        assert result.comb_output("io_lqWrite_valid") == 0
        expected = {f"io_fastReplay_bits_{field}": _p(values, field) for field in FAST_REPLAY_FIELDS}
        _assert_fields(result, expected)
    await env.finish()


@pytest.mark.scenario("S3-REVOKE-ENCODE")
async def test_random_revoke_encode_formula(env, request):
    """R-REVOKE-001: random two-level revoke formulas and concat gating."""
    await env.reset()
    rng = _rng(request, 15)
    seen = set()
    for i in range(24):
        values = _random_inputs(env, rng)
        if i < 4:
            _clear_head_exceptions(values)
            values["io_pipeIn_bits_causeOrR"] = 0
            if i == 0:
                values["io_unalignConcat_valid"] = 1
                values["io_unalignConcat_bits_hasException"] = 0
                values["io_unalignConcat_bits_causeOrR"] = 0
            elif i == 1:
                values["io_pipeIn_bits_causeOrR"] = 1
                values["io_unalignConcat_valid"] = 1
                values["io_unalignConcat_bits_hasException"] = 0
                values["io_unalignConcat_bits_causeOrR"] = 0
            elif i == 2:
                values["io_pipeIn_bits_causeOrR"] = 1
                values["io_unalignConcat_valid"] = 1
                values["io_unalignConcat_bits_hasException"] = 1
                values["io_unalignConcat_bits_causeOrR"] = 0
            else:
                values["io_pipeIn_bits_causeOrR"] = 1
                values["io_unalignConcat_valid"] = 1
                values["io_unalignConcat_bits_hasException"] = 1
                values["io_unalignConcat_bits_causeOrR"] = 1
        result = await env.submit(env.request(inputs=values))
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, _s3_5, _s3_19 = _s3_exc(values, denied, corrupt)
        tail_select = _b(values, "io_unalignConcat_valid") & _c(values, "hasException")
        ecc = _ecc_replay(values, s3_exc | tail_select)
        last, lastlast, _s3_rev, _s4_rev = _revoke(values, s3_exc, ecc)
        assert result.comb_output("io_revokeLastCycle") == last
        assert result.comb_output("io_revokeLastLastCycle") == lastlast
        seen.add((last, lastlast))
    assert {(0, 0), (1, 1), (1, 0)} <= seen
    await env.finish()


@pytest.mark.scenario("S3-ROLLBACK-TRIGGER")
async def test_random_rollback_trigger_and_masking(env, request):
    """R-ROLLBACK-001: random RAR/matchInvalid triggers and s3Exception masking."""
    await env.reset()
    rng = _rng(request, 16)
    for i in range(24):
        values = _random_inputs(env, rng)
        if i < 6:
            _clear_head_exceptions(values)
            values["io_pipeIn_bits_unalignHead"] = 0
            values["io_unalignTailValid"] = 0
            values["io_pipeIn_bits_matchInvalid"] = 0
            values["io_rarNukeQueryResp_valid"] = 0
            values["io_csrCtrl_ldldVioCheckEnable"] = 0
            values["io_unalignConcat_valid"] = 0
            values["io_unalignConcat_bits_matchInvalid"] = 0
            values["io_unalignConcat_bits_shouldRarViolation"] = 0
            values["io_pipeIn_valid"] = 1
            if i == 0:
                values["io_rarNukeQueryResp_valid"] = 1
                values["io_rarNukeQueryResp_bits_nuke"] = 1
                values["io_csrCtrl_ldldVioCheckEnable"] = 1
            elif i == 1:
                values["io_pipeIn_bits_matchInvalid"] = 1
            elif i == 2:
                values["io_pipeIn_bits_uop_exceptionVec_5"] = 1
                values["io_pipeIn_bits_matchInvalid"] = 1
                values["io_rarNukeQueryResp_valid"] = 1
                values["io_rarNukeQueryResp_bits_nuke"] = 1
                values["io_csrCtrl_ldldVioCheckEnable"] = 1
            elif i == 3:
                values["io_pipeIn_bits_uop_exceptionVec_5"] = 1
                values["io_unalignConcat_valid"] = 1
                values["io_unalignConcat_bits_matchInvalid"] = 1
            elif i == 4:
                values["io_pipeIn_bits_uop_exceptionVec_5"] = 1
                values["io_unalignConcat_valid"] = 1
                values["io_unalignConcat_bits_shouldRarViolation"] = 1
            else:
                values["io_pipeIn_valid"] = 0
                values["io_rarNukeQueryResp_valid"] = 1
                values["io_rarNukeQueryResp_bits_nuke"] = 1
                values["io_csrCtrl_ldldVioCheckEnable"] = 1
        result = await env.submit(env.request(inputs=values))
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, _s3_5, _s3_19 = _s3_exc(values, denied, corrupt)
        rb = _rollback(values, s3_exc)
        assert result.comb_output("io_rollback_valid") == rb["valid"]
        if rb["valid"]:
            assert result.comb_output("io_rollback_bits_level") == rb["mi"]
        if s3_exc:
            assert rb["s3_rar"] == 0
            assert rb["s3_mi"] == 0
    await env.finish()


@pytest.mark.scenario("S3-ROLLBACK-LEVEL-PAYLOAD")
async def test_random_rollback_level_and_head_payload(env, request):
    """R-ROLLBACK-001: level=matchInvalid; payload always from head."""
    await env.reset()
    rng = _rng(request, 17)
    for i in range(16):
        values = _random_inputs(env, rng, valid=1)
        _clear_head_exceptions(values)
        values["io_pipeIn_bits_unalignHead"] = 0
        values["io_unalignTailValid"] = 0
        if i % 3 == 0:
            values["io_pipeIn_bits_matchInvalid"] = 1
            values["io_unalignConcat_valid"] = 0
        elif i % 3 == 1:
            values["io_pipeIn_bits_matchInvalid"] = 0
            values["io_rarNukeQueryResp_valid"] = 1
            values["io_rarNukeQueryResp_bits_nuke"] = 1
            values["io_csrCtrl_ldldVioCheckEnable"] = 1
            values["io_unalignConcat_valid"] = 0
        else:
            values["io_pipeIn_bits_matchInvalid"] = 0
            values["io_unalignConcat_valid"] = 1
            values["io_unalignConcat_bits_matchInvalid"] = 1
            values["io_unalignConcat_bits_shouldRarViolation"] = 0
        result = await env.submit(env.request(inputs=values))
        rb = _rollback(values, 0)
        assert result.comb_output("io_rollback_valid") == 1
        assert result.comb_output("io_rollback_bits_level") == rb["mi"]
        expected = {
            "io_rollback_bits_ftqIdx_flag": _p(values, "uop_ftqPtr_flag"),
            "io_rollback_bits_ftqIdx_value": _p(values, "uop_ftqPtr_value"),
            "io_rollback_bits_ftqOffset": _p(values, "uop_ftqOffset"),
            "io_rollback_bits_isRVC": _p(values, "uop_isRVC"),
            "io_rollback_bits_robIdx_flag": _p(values, "uop_robIdx_flag"),
            "io_rollback_bits_robIdx_value": _p(values, "uop_robIdx_value"),
            "io_rollback_bits_robIdx_isFormer": _p(values, "uop_robIdx_isFormer"),
        }
        _assert_fields(result, expected)
    await env.finish()


@pytest.mark.scenario("S3-EXCINFO-FIELDS")
async def test_random_excinfo_fields_merge(env, request):
    """R-EXCINFO-001: random exceptionInfo merged fields; isHyper always head."""
    await env.reset()
    rng = _rng(request, 18)
    for i in range(24):
        values = _random_inputs(env, rng)
        if i % 4 == 0:
            values["io_unalignConcat_valid"] = 0
        else:
            values["io_unalignConcat_valid"] = 1
        result = await env.submit(env.request(inputs=values))
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, s3_exc5, s3_exc19 = _s3_exc(values, denied, corrupt)
        concat_valid = _b(values, "io_unalignConcat_valid")
        tail_select = concat_valid & _c(values, "hasException")
        ecc = _ecc_replay(values, s3_exc | tail_select)
        wb = _writeback(values, denied, corrupt, s3_exc, ecc)
        merged_exc = _merged_exc_vector(values, s3_exc5, s3_exc19, tail_select)
        expected = {
            "io_exceptionInfo_valid": _exc_info_valid(wb["ldout"], values),
            "io_exceptionInfo_bits_robIdx_flag": _p(values, "uop_robIdx_flag"),
            "io_exceptionInfo_bits_robIdx_value": _p(values, "uop_robIdx_value"),
            "io_exceptionInfo_bits_robIdx_isFormer": _p(values, "uop_robIdx_isFormer"),
            "io_exceptionInfo_bits_vaddr": _c(values, "fullva") if tail_select else _p(values, "fullva"),
            "io_exceptionInfo_bits_gpaddr": _c(values, "gpaddr") if tail_select else _p(values, "gpaddr"),
            "io_exceptionInfo_bits_isForVSnonLeafPTE": _c(values, "isForVSnonLeafPTE") if tail_select else _p(values, "isForVSnonLeafPTE"),
            "io_exceptionInfo_bits_vaNeedExt": _c(values, "tlbException_vaNeedExt") if tail_select else _p(values, "tlbException_vaNeedExt"),
            "io_exceptionInfo_bits_isHyper": _p(values, "tlbException_isHyper"),
        }
        for bit in EXC_BITS:
            expected[f"io_exceptionInfo_bits_exceptionVec_{bit}"] = merged_exc[bit]
        _assert_fields(result, expected)
    await env.finish()


@pytest.mark.scenario("S3-FAULT-DCACHE")
async def test_random_fault_dcache_priority(env, request):
    """R-FAULT-001: random cacheErrorEnable/troubleMaker gating and denied>corrupt priority."""
    await env.reset()
    rng = _rng(request, 19)
    seen = set()
    for i in range(24):
        values = _random_inputs(env, rng)
        if i == 0:
            values["io_csrCtrl_cacheErrorEnable"] = 1
            values["io_pipeIn_bits_troubleMaker"] = 1
            values["io_dcacheDenied"] = 1
            values["io_dcacheCorrupt"] = 1
            values["io_dcacheError"] = 0
        elif i == 1:
            values["io_csrCtrl_cacheErrorEnable"] = 1
            values["io_pipeIn_bits_troubleMaker"] = 1
            values["io_dcacheDenied"] = 0
            values["io_dcacheCorrupt"] = 0
            values["io_dcacheError"] = 1
        elif i == 2:
            values["io_csrCtrl_cacheErrorEnable"] = 1
            values["io_pipeIn_bits_troubleMaker"] = 1
            values["io_dcacheDenied"] = 1
            values["io_dcacheCorrupt"] = 0
            values["io_dcacheError"] = 0
        elif i == 3:
            values["io_csrCtrl_cacheErrorEnable"] = 0
            values["io_pipeIn_bits_troubleMaker"] = 1
            values["io_dcacheDenied"] = 1
            values["io_dcacheCorrupt"] = 1
            values["io_dcacheError"] = 1
        result = await env.submit(env.request(inputs=values))
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, s3_exc5, s3_exc19 = _s3_exc(values, denied, corrupt)
        concat_valid = _b(values, "io_unalignConcat_valid")
        tail_select = concat_valid & _c(values, "hasException")
        ecc = _ecc_replay(values, s3_exc | tail_select)
        wb = _writeback(values, denied, corrupt, s3_exc, ecc)
        merged_exc = _merged_exc_vector(values, s3_exc5, s3_exc19, tail_select)
        seen.add((denied, corrupt))
        assert result.comb_output("io_ldout_toRob_bits_exceptionVec_5") == merged_exc[5]
        assert result.comb_output("io_ldout_toRob_bits_exceptionVec_19") == merged_exc[19]
        assert result.comb_output("io_ldout_toRob_valid") == wb["ldout"]
        assert result.comb_output("io_vldout_toRob_valid") == wb["vldout"]
        cancel_t = _cancel_t(values)
        wake_active = wb["wake_merged"] & _v(values) & (1 - cancel_t)
        assert result.comb_output("io_ldout_toIntRf_valid") == (_p(values, "uop_rfWen") & wake_active)
        assert result.comb_output("io_ldout_toFpRf_valid") == (_p(values, "uop_fpWen") & wake_active)
        assert result.comb_output("io_vldout_toVecRf_valid") == (_p(values, "uop_vecWen") & wake_active)
        assert result.comb_output("io_vldout_toV0Rf_valid") == (_p(values, "uop_v0Wen") & wake_active)
        if _v(values):
            assert result.edge_outputs["io_pipeOut_bits_uop_exceptionVec_5"] == s3_exc5
            assert result.edge_outputs["io_pipeOut_bits_uop_exceptionVec_19"] == s3_exc19
            assert result.edge_outputs["io_pipeOut_bits_hasException"] == s3_exc
        if denied:
            assert s3_exc19 == 0 and s3_exc5 == 1
    assert {(1, 0), (0, 1), (1, 1), (0, 0)} <= seen
    await env.finish()


@pytest.mark.scenario("S3-FAULT-ECC")
async def test_random_fault_ecc_gate_and_injection(env, request):
    """R-FAULT-001: random eccReplay ~exception gate, cause injection and side effects."""
    await env.reset()
    rng = _rng(request, 20)
    seen_ecc = set()
    for i in range(24):
        values = _random_inputs(env, rng)
        if i < 4:
            _clear_head_exceptions(values)
            values["io_pipeIn_bits_troubleMaker"] = 1
            values["io_dcacheReplay"] = 1
            values["io_csrCtrl_cacheErrorEnable"] = 0
            values["io_unalignConcat_valid"] = 0
            if i == 1:
                values["io_unalignConcat_valid"] = 1
                values["io_unalignConcat_bits_hasException"] = 1
            elif i == 2:
                values["io_pipeIn_bits_uop_exceptionVec_5"] = 1
            elif i == 3:
                values["io_pipeIn_bits_troubleMaker"] = 0
        result = await env.submit(env.request(inputs=values))
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, s3_exc5, s3_exc19 = _s3_exc(values, denied, corrupt)
        concat_valid = _b(values, "io_unalignConcat_valid")
        tail_select = concat_valid & _c(values, "hasException")
        exc_merged = s3_exc | tail_select
        ecc = _ecc_replay(values, exc_merged)
        seen_ecc.add(ecc)
        wb = _writeback(values, denied, corrupt, s3_exc, ecc)
        kill = _kill(values)
        fr = _fast_replay(values, kill, exc_merged, ecc)
        cause_bits, use_s4, _causes = _cause_bits(values, ecc)
        cause_or_r_corr = _p(values, "causeOrR") | ecc
        last, lastlast, _s3_rev, _s4_rev = _revoke(values, s3_exc, ecc)
        for bit in range(13):
            assert result.comb_output(f"io_lqWrite_bits_rep_info_cause_{bit}") == cause_bits[bit], (i, bit)
        assert result.comb_output("io_lqWrite_bits_rep_info_need_rep") == int(
            bool(use_s4 or cause_or_r_corr)
        )
        assert result.comb_output("io_revokeLastCycle") == last
        assert result.comb_output("io_revokeLastLastCycle") == lastlast
        assert result.comb_output("io_fastReplay_valid") == fr["frv"]
        assert result.comb_output("io_lqWrite_valid") == fr["lq"]
        assert result.comb_output("io_ldout_toRob_valid") == wb["ldout"]
        assert result.comb_output("io_vldout_toRob_valid") == wb["vldout"]
        cancel_t = _cancel_t(values)
        wake_active = wb["wake_merged"] & _v(values) & (1 - cancel_t)
        assert result.comb_output("io_ldout_toIntRf_valid") == (_p(values, "uop_rfWen") & wake_active)
        if _v(values):
            assert result.edge_outputs["io_pipeOut_bits_cause_5"] == (_p(values, "cause_5") | ecc)
            assert result.edge_outputs["io_pipeOut_bits_causeOrR"] == cause_or_r_corr
            assert result.edge_outputs["io_pipeOut_bits_shouldWakeup"] == wb["s3_wake"]
            assert result.edge_outputs["io_pipeOut_bits_writebackDependOnTail"] == (
                wb["s3_wb"] & (1 - s3_exc) & (1 - _rollback(values, s3_exc)["s3_mi"])
            )
    assert seen_ecc == {0, 1}
    await env.finish()


@pytest.mark.scenario("S3-REG-VALID")
async def test_random_reg_valid_sequence_and_reset(env, request):
    """R-REG-001: random multi-cycle pipeOutValid formula and async reset."""
    await env.reset()
    rng = _rng(request, 21)
    seen_kill = set()
    seen_cancel = set()
    for i in range(16):
        values = _random_inputs(env, rng)
        if i == 0:
            values["io_pipeIn_valid"] = 1
            values["io_pipeIn_bits_unalignHead"] = 1
            values["io_unalignTailValid"] = 1
            values["io_redirect_valid"] = 0
        elif i == 1:
            values["io_pipeIn_valid"] = 1
            values["io_pipeIn_bits_unalignHead"] = 0
            values["io_redirect_valid"] = 0
        elif i == 2:
            values["io_pipeIn_valid"] = 1
            values["io_pipeIn_bits_unalignHead"] = 1
            values["io_unalignTailValid"] = 1
            _force_kill_match(values)
        elif i == 3:
            values["io_pipeIn_valid"] = 0
        result = await env.submit(env.request(inputs=values))
        kill = _kill(values)
        cancel_t = _cancel_t(values)
        valid = _v(values)
        expected_valid = valid & cancel_t & (1 - kill)
        seen_kill.add(kill)
        seen_cancel.add(cancel_t)
        assert result.pipe_out_valid == expected_valid
        expected_state = "completed" if expected_valid else ("idle" if not valid else "cancelled")
        assert result.state == expected_state
    assert seen_kill == {0, 1}
    assert seen_cancel == {0, 1}
    await env.reset()
    idle = await env.submit(env.request())
    assert idle.pipe_out_valid == 0
    assert idle.state == "idle"
    valid_values = _random_inputs(env, rng, valid=1)
    valid_values["io_pipeIn_bits_unalignHead"] = 1
    valid_values["io_unalignTailValid"] = 1
    valid_values["io_redirect_valid"] = 0
    r_valid = await env.submit(env.request(inputs=valid_values))
    assert r_valid.pipe_out_valid == 1
    assert r_valid.state == "completed"
    await env.finish()


@pytest.mark.scenario("S3-REG-BITS")
async def test_random_reg_bits_update_hold_sequence(env, request):
    """R-REG-001/R-CONCAT-001: random multi-cycle pipeOutBits head update/hold."""
    await env.reset()
    rng = _rng(request, 22)
    expected_bits = None
    for i in range(16):
        values = _random_inputs(env, rng, valid=1 if i == 0 else None)
        if i > 0:
            values["io_pipeIn_valid"] = rng.getrandbits(1)
        if i == 1:
            values["io_pipeIn_valid"] = 1
            values["io_pipeIn_bits_unalignHead"] = 1
            values["io_unalignTailValid"] = 1
            _force_kill_match(values)
        elif i == 2:
            values["io_pipeIn_valid"] = 1
            values["io_pipeIn_bits_unalignHead"] = 0
            values["io_redirect_valid"] = 0
        elif i == 3:
            values["io_pipeIn_valid"] = 0
        if i % 2 == 1:
            values["io_unalignConcat_bits_entrance"] = _p(values, "entrance") ^ 0xFF
            values["io_unalignConcat_bits_vaddr"] = _p(values, "vaddr") ^ 0x1
        result = await env.submit(env.request(inputs=values))
        denied, corrupt, _fault = _dcache_fault(values)
        s3_exc, s3_exc5, s3_exc19 = _s3_exc(values, denied, corrupt)
        concat_valid = _b(values, "io_unalignConcat_valid")
        tail_select = concat_valid & _c(values, "hasException")
        ecc = _ecc_replay(values, s3_exc | tail_select)
        wb = _writeback(values, denied, corrupt, s3_exc, ecc)
        rb = _rollback(values, s3_exc)
        cause_5_corr = _p(values, "cause_5") | ecc
        cause_or_r_corr = _p(values, "causeOrR") | ecc
        bits = _pipeout_bits(
            values,
            s3_exc,
            s3_exc5,
            s3_exc19,
            cause_5_corr,
            cause_or_r_corr,
            wb["s3_wb"],
            rb["s3_mi"],
            rb["s3_rar"],
            wb["s3_wake"],
        )
        if _v(values):
            expected_bits = bits
        if expected_bits is not None:
            for name, value in expected_bits.items():
                assert result.edge_outputs[name] == value, (i, name)
        assert result.pipe_out_valid == (_v(values) & _cancel_t(values) & (1 - _kill(values)))
    await env.reset()
    idle = await env.submit(env.request())
    assert idle.pipe_out_valid == 0
    if expected_bits is not None:
        for name, value in expected_bits.items():
            assert idle.edge_outputs[name] == value, name
    await env.finish()
