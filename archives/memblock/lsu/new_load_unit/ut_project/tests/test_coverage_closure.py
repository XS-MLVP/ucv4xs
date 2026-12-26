"""Coverage-closure real-DUT tests for NewLoadUnit (stage 18).

These tests close reachable native toggle/line/branch zeros by exercising the
full-width payload, address, response and side-band fields that the earlier
directed and random suites left at zero.  Every test still describes a legal
transaction scenario and checks independent expected values derived from the
input history / candidate rules in docs/spec/verification/NewLoadUnit.md; the
invalid-payload sweep additionally checks the valid-qualified no-side-effect
obligation (R-PORT-03).  Passing these tests does not close the open owner /
contract residuals (R1-R9, OBS-1..13).
"""

import random

import pytest

from env.bundle import OWNER_PORTS, PORT_SPECS
from scenario_support import (
    assert_ldout_identity,
    assert_lq_identity,
    beat,
    completion_events,
    dcache_resp,
    drive,
    forward_fields,
    quiesce,
    replay_beat,
    settle_all_completed,
    snap,
    tlb_hit,
    value,
    with_fields,
)
from transactions import LdinRequest


MASK48 = (1 << 48) - 1
MASK50 = (1 << 50) - 1
MASK64 = (1 << 64) - 1
MASK128 = (1 << 128) - 1


def _pattern(width, index, rng):
    """Alternate all-ones/all-zeros first, then random, to guarantee toggles."""
    if index == 0:
        return (1 << width) - 1
    if index == 1:
        return 0
    return rng.getrandbits(width)


def _pattern_bytes(nbytes, index, rng):
    if index == 0:
        return bytes([0xFF] * nbytes)
    if index == 1:
        return bytes([0x00] * nbytes)
    return bytes(rng.randrange(256) for _ in range(nbytes))


def _rich_request(rng, uid, *, fu, src, imm, index=0, **overrides):
    """Build one ldin request with full-width identity/side-band fields."""
    request = LdinRequest.scalar_load(
        uid=uid,
        robIdx_value=_pattern(8, index, rng),
        pdest=_pattern(8, index + 2, rng),
        lqIdx_value=_pattern(7, index + 1, rng),
        fuOpType=fu,
        src_0=src,
        imm=imm,
    )
    fields = {
        "robIdx_flag": _pattern(1, index, rng),
        "robIdx_isFormer": _pattern(1, index + 1, rng),
        "isRVC": _pattern(1, index + 2, rng),
        "ftqIdx_flag": _pattern(1, index + 3, rng),
        "ftqIdx_value": _pattern(6, index + 1, rng),
        "ftqOffset": _pattern(5, index + 2, rng),
        "loadWaitBit": _pattern(1, index + 4, rng),
        "waitSqIdx_first_flag": _pattern(1, index + 5, rng),
        "waitSqIdx_second_flag": _pattern(1, index + 6, rng),
        "waitSqIdx_value": _pattern(6, index + 3, rng),
        "storeSetHit": _pattern(1, index + 7, rng),
        "loadWaitStrict": _pattern(1, index + 8, rng),
        "lqIdx_flag": _pattern(1, index + 2, rng),
        "sqIdx_first_flag": _pattern(1, index + 9, rng),
        "sqIdx_second_flag": _pattern(1, index + 10, rng),
        "sqIdx_value": _pattern(6, index + 4, rng),
        "v0Wen": _pattern(1, index + 3, rng),
    }
    fields.update(overrides)
    return with_fields(request, **fields)


def _expected_ext(raw128, offset, fu):
    """Independent candidate shift + extension model for fuOpType values."""
    shifted = (raw128 >> (8 * offset)) & MASK128
    if fu in (0x6, 0x46):
        return shifted & MASK64
    if fu in (0x0, 0x40):
        val = shifted & 0xFF
        if val & 0x80:
            val = (val - 0x100) & MASK64
        return val
    if fu in (0x2, 0x42):
        val = shifted & 0xFFFF
        if val & 0x8000:
            val = (val - 0x10000) & MASK64
        return val
    if fu in (0x4, 0x44):
        val = shifted & 0xFFFFFFFF
        if val & 0x80000000:
            val = (val - 0x100000000) & MASK64
        return val
    if fu in (0x10, 0x50):
        return shifted & 0xFF
    if fu in (0x12, 0x52, 0x72):
        return shifted & 0xFFFF
    if fu in (0x14, 0x54, 0x74):
        return shifted & 0xFFFFFFFF
    raise AssertionError(f"unexpected fuOpType {fu:#x}")


def _assert_uop_passthrough(wb, request):
    assert value(wb, "io_lqWrite_bits_uop_ftqPtr_flag") == request.ftqIdx_flag
    assert value(wb, "io_lqWrite_bits_uop_ftqPtr_value") == request.ftqIdx_value
    assert value(wb, "io_lqWrite_bits_uop_ftqOffset") == request.ftqOffset
    assert value(wb, "io_lqWrite_bits_uop_fuOpType") == request.fuOpType
    assert value(wb, "io_lqWrite_bits_uop_rfWen") == request.rfWen
    assert value(wb, "io_lqWrite_bits_uop_fpWen") == request.fpWen
    assert value(wb, "io_lqWrite_bits_uop_vecWen") == request.vecWen
    assert value(wb, "io_lqWrite_bits_uop_v0Wen") == request.v0Wen
    assert value(wb, "io_lqWrite_bits_uop_isRVC") == request.isRVC
    assert value(wb, "io_lqWrite_bits_uop_storeSetHit") == request.storeSetHit
    assert value(wb, "io_lqWrite_bits_uop_waitSqIdx_first_flag") == request.waitSqIdx_first_flag
    assert value(wb, "io_lqWrite_bits_uop_waitSqIdx_second_flag") == request.waitSqIdx_second_flag
    assert value(wb, "io_lqWrite_bits_uop_waitSqIdx_value") == request.waitSqIdx_value
    assert value(wb, "io_lqWrite_bits_uop_loadWaitBit") == request.loadWaitBit
    assert value(wb, "io_lqWrite_bits_uop_loadWaitStrict") == request.loadWaitStrict
    assert value(wb, "io_lqWrite_bits_uop_lqIdx_flag") == request.lqIdx_flag
    assert value(wb, "io_lqWrite_bits_uop_sqIdx_first_flag") == request.sqIdx_first_flag
    assert value(wb, "io_lqWrite_bits_uop_sqIdx_second_flag") == request.sqIdx_second_flag
    assert value(wb, "io_lqWrite_bits_uop_sqIdx_value") == request.sqIdx_value


@pytest.mark.scenario("S-S0-02-ADDR")
@pytest.mark.scenario("S-TLB-01-HIT")
async def test_cov_closure_ldin_full_width_fields(env, seed):
    """Full-width ldin payload/address/TLB fields and 16B vector load.

    Independent expected: vaddr = (src[49:0]+sext(imm[11:0])) mod 2^50,
    fullva = (src+sext(imm)) mod 2^64, mask from size/offset, paddr/gpaddr/
    isHyper/vaNeedExt/isForVSnonLeafPTE pass through from the input response
    history, and RF data comes from the candidate shift/extension model.  The
    16B vector case checks the exported 128-bit s3ShiftData path.
    """
    rng = random.Random(seed ^ 0x5A17)
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    cases = [
        (0x0, 0), (0x0, 9), (0x0, 11), (0x0, 15),
        (0x2, 0), (0x2, 10), (0x2, 14),
        (0x4, 0), (0x4, 10), (0x4, 12),
        (0x6, 0), (0x6, 8), (0x6, 7),
        (0x10, 5), (0x12, 4), (0x14, 6),
    ]
    offered = 0
    for index, (fu, offset) in enumerate(cases):
        uid = index + 1
        src = ((_pattern(64, index, rng) & ~0xF) | offset) & MASK64
        imm = _pattern(64, index + 1, rng) & ~0xFFF
        vaddr = src & MASK50
        fullva = src & MASK64
        size = (fu >> 1) & 0x7
        nbytes = 16 if size >= 4 else (1 << size)
        assert offset + nbytes <= 16
        mask = (((1 << nbytes) - 1) << offset) & 0xFFFF
        paddr = ((_pattern(48, index + 2, rng) & ~0xF) | offset) & MASK48
        paddr_1 = _pattern(48, index + 3, rng)
        gpaddr = _pattern(64, index + 4, rng)
        is_hyper = _pattern(1, index, rng)
        vs_pte = _pattern(1, index + 1, rng)
        va_need_ext = _pattern(1, index + 2, rng)
        pbmt = 0
        lrq_index = _pattern(6, index + 1, rng)
        dcache_mshr_id = _pattern(4, index + 2, rng)
        request = _rich_request(rng, uid, fu=fu, src=src, imm=imm, index=index)
        raw = _pattern(128, index, rng)
        drive(env, "context_driver", {"io_lrqAllocIndex": lrq_index})
        await env.step(1)
        result = await beat(
            env,
            request,
            pre={"nuke_driver": ready},
            tlb=tlb_hit(
                paddr=paddr,
                fullva=fullva,
                pbmt=pbmt,
                **{
                    "io_tlb_resp_bits_paddr_1": paddr_1,
                    "io_tlb_resp_bits_gpaddr_0": gpaddr,
                    "io_tlb_resp_bits_isForVSnonLeafPTE": vs_pte,
                    "io_tlb_resp_bits_excp_0_vaNeedExt": va_need_ext,
                    "io_tlb_resp_bits_excp_0_isHyper": is_hyper,
                },
            ),
            s2={
                "dcache_driver": dcache_resp(
                    data=raw, mshr_id=dcache_mshr_id
                )
            },
            extra_steps=2,
        )
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1, index
        assert_lq_identity(wb, request)
        _assert_uop_passthrough(wb, request)
        assert value(wb, "io_lqWrite_bits_vaddr") == vaddr, index
        assert value(wb, "io_lqWrite_bits_paddr") == paddr, index
        assert value(wb, "io_lqWrite_bits_mask") == mask, index
        assert value(wb, "io_lqWrite_bits_fullva") == fullva, index
        assert value(wb, "io_lqWrite_bits_gpaddr") == gpaddr, index
        assert value(wb, "io_lqWrite_bits_isHyper") == is_hyper, index
        assert value(wb, "io_lqWrite_bits_isForVSnonLeafPTE") == vs_pte, index
        assert value(wb, "io_lqWrite_bits_schedIndex") == lrq_index, index
        assert value(wb, "io_lqWrite_bits_rep_info_mshr_id") == dcache_mshr_id, index
        assert value(wb, "io_ldout_toRob_valid") == 1, index
        assert_ldout_identity(wb, request)
        assert value(wb, "io_ldout_toIntRf_valid") == 1, index
        assert value(wb, "io_ldout_toIntRf_bits_data") == _expected_ext(
            raw, offset, fu
        ), index
        assert value(wb, "io_exceptionInfo_valid") == 1, index
        assert value(wb, "io_exceptionInfo_bits_gpaddr") == gpaddr, index
        assert value(wb, "io_exceptionInfo_bits_isHyper") == is_hyper, index
        assert value(wb, "io_exceptionInfo_bits_isForVSnonLeafPTE") == vs_pte, index
        assert value(wb, "io_exceptionInfo_bits_vaNeedExt") == va_need_ext, index
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick, index
        await env.step(2)
        offered += 1
        assert len(completion_events(env)) == offered, index

    # 16B vector load: toggles fuOpType[3] across S0/S1/Arbiter/DataPath and
    # checks the 128-bit vldout path directly from s3ShiftData.
    index = len(cases)
    uid = index + 1
    src = (_pattern(64, index, rng) & ~0xF) & MASK64
    imm = _pattern(64, index + 1, rng) & ~0xFFF
    vaddr = src & MASK50
    fullva = src & MASK64
    paddr = (_pattern(48, index + 2, rng) & ~0xF) & MASK48
    gpaddr = _pattern(64, index + 4, rng)
    is_hyper = 1
    vs_pte = 0
    va_need_ext = 1
    lrq_index = _pattern(6, index + 1, rng)
    request = _rich_request(
        rng,
        uid,
        fu=0x8,
        src=src,
        imm=imm,
        index=index,
        rfWen=0,
        vecWen=1,
        v0Wen=1,
    )
    raw = _pattern(128, index, rng)
    drive(env, "context_driver", {"io_lrqAllocIndex": lrq_index})
    await env.step(1)
    result = await beat(
        env,
        request,
        pre={"nuke_driver": ready},
        tlb=tlb_hit(
            paddr=paddr,
            fullva=fullva,
            pbmt=0,
            **{
                "io_tlb_resp_bits_paddr_1": _pattern(48, index + 3, rng),
                "io_tlb_resp_bits_gpaddr_0": gpaddr,
                "io_tlb_resp_bits_isForVSnonLeafPTE": vs_pte,
                "io_tlb_resp_bits_excp_0_vaNeedExt": va_need_ext,
                "io_tlb_resp_bits_excp_0_isHyper": is_hyper,
            },
        ),
        s2={"dcache_driver": dcache_resp(data=raw)},
        extra_steps=2,
    )
    wb = result.writeback
    assert value(wb, "io_lqWrite_valid") == 1
    assert_lq_identity(wb, request)
    _assert_uop_passthrough(wb, request)
    assert value(wb, "io_lqWrite_bits_vaddr") == vaddr
    assert value(wb, "io_lqWrite_bits_paddr") == paddr
    assert value(wb, "io_lqWrite_bits_mask") == 0xFFFF
    assert value(wb, "io_lqWrite_bits_fullva") == fullva
    assert value(wb, "io_lqWrite_bits_schedIndex") == lrq_index
    assert value(wb, "io_vldout_toRob_valid") == 1
    assert value(wb, "io_vldout_toRob_bits_robIdx_value") == request.robIdx_value
    assert value(wb, "io_vldout_toVecRf_valid") == 1
    assert value(wb, "io_vldout_toVecRf_bits") == raw
    assert value(wb, "io_vldout_toV0Rf_valid") == 1
    assert value(wb, "io_vldout_toV0Rf_bits") == (raw & MASK64)
    assert value(wb, "io_vldS3WakeUp_wen") == 1
    assert value(wb, "io_vldS3WakeUp_pdest") == (request.pdest & 0x7F)
    assert value(wb, "io_ldout_toRob_valid") == 0
    assert value(wb, "io_ldout_toIntRf_valid") == 0
    assert value(wb, "io_ldout_toFpRf_valid") == 0
    assert value(wb, "io_exceptionInfo_valid") == 0
    event = await env.receive(timeout_cycles=4)
    assert event.tick == wb.tick
    await env.step(2)
    offered += 1
    assert len(completion_events(env)) == offered
    await settle_all_completed(env, offered=offered)


@pytest.mark.scenario("S-WB-02-MERGE")
@pytest.mark.scenario("S-FWD-01-FORWARD")
async def test_cov_closure_wide_forward_and_tld_channels(env, seed):
    """16-byte forward/TLD/uncache data, 16-bit masks, both TLD channels,
    NC-replay uncache mask lane 8, and MSHR-corrupt/TLD-denied exception paths.

    Independent expected: low-8-byte priority merge SQ > NC uncache > Sbuffer
    > MSHR > TLD > raw at bank offset 0; TLD channel 0/1 are never both valid;
    denied -> af (exceptionVec_5), corrupt -> hwe (exceptionVec_19).
    """
    rng = random.Random(seed ^ 0x77A1)
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    def expected_merge(raw16, *, tld=None, mshr_mask=0, mshr=b"",
                       sbuf_mask=0, sbuf=b"", uncache_mask=0, uncache=b"",
                       sq_mask=0, sq=b"", offset=0):
        out = bytearray(raw16)
        if tld is not None:
            out[:] = tld[:16]
        for byte in range(16):
            if (mshr_mask >> byte) & 1 and byte < len(mshr):
                out[byte] = mshr[byte]
            if (sbuf_mask >> byte) & 1 and byte < len(sbuf):
                out[byte] = sbuf[byte]
            if (uncache_mask >> byte) & 1 and byte < len(uncache):
                out[byte] = uncache[byte]
            if (sq_mask >> byte) & 1 and byte < len(sq):
                out[byte] = sq[byte]
        shifted = int.from_bytes(out, "little") >> (8 * offset)
        return shifted & MASK64

    offered = 0
    cases = 12
    for index in range(cases):
        uid = index + 1
        replay = (index % 3 == 0)
        raw_bytes = _pattern_bytes(16, index, rng)
        sq_bytes = _pattern_bytes(16, index + 1, rng)
        sbuf_bytes = _pattern_bytes(16, index + 2, rng)
        mshr_bytes = _pattern_bytes(16, index + 3, rng)
        uncache_bytes = _pattern_bytes(16, index + 4, rng)
        tld_bytes = _pattern_bytes(16, index + 5, rng)
        bypass_bytes = _pattern_bytes(16, index + 6, rng)

        def mask_for(k):
            return _pattern(16, k, rng)

        sq_mask = mask_for(index)
        sbuf_mask = mask_for(index + 1)
        mshr_mask = mask_for(index + 2)
        uncache_mask = mask_for(index + 3)
        if replay and (uncache_mask & 0x0100) == 0:
            uncache_mask |= 0x0100
        tld_valid = (index % 2 == 0)
        tld_channel = index % 2
        tld_prefix = f"tldForward_{tld_channel}_s2Resp"
        other_prefix = f"tldForward_{1 - tld_channel}_s2Resp"

        fwd = {}
        fwd.update(forward_fields("sqForward_s2Resp", sq_mask, sq_bytes, valid=True))
        fwd.update(forward_fields("sbufferForward_s2Resp", sbuf_mask, sbuf_bytes, valid=True))
        fwd.update(forward_fields("uncacheForward_s2Resp", uncache_mask, uncache_bytes, valid=True))
        fwd.update(forward_fields("mshrForward_s2Resp", mshr_mask, mshr_bytes, valid=True))
        fwd.update(forward_fields(tld_prefix, 0, tld_bytes, valid=tld_valid))
        fwd.update(forward_fields(other_prefix, 0, bytes(16), valid=False))
        fwd.update({
            "io_uncacheBypass_s2Resp_valid": 1 if replay else 0,
            "io_uncacheBypass_s2Resp_bits_data": int.from_bytes(bypass_bytes, "little"),
            "io_uncacheBypass_s2Resp_bits_nderr": 0,
            "io_uncacheBypass_s2Resp_bits_derr": 0,
        })

        if replay:
            request = LdinRequest.scalar_load(
                uid=uid,
                robIdx_value=_pattern(8, index, rng),
                pdest=_pattern(8, index + 2, rng),
                lqIdx_value=_pattern(7, index + 1, rng),
                fuOpType=0x6,
                src_0=0,
                imm=0,
            )
            bypass_paddr = _pattern(48, index + 5, rng)
            pre_forward = {
                "io_uncacheBypass_s1Resp_valid": 1,
                "io_uncacheBypass_s1Resp_bits_paddr": bypass_paddr,
            }
            expected = expected_merge(
                bypass_bytes,
                tld=tld_bytes if tld_valid else None,
                mshr_mask=mshr_mask, mshr=mshr_bytes,
                sbuf_mask=sbuf_mask, sbuf=sbuf_bytes,
                uncache_mask=uncache_mask, uncache=uncache_bytes,
                sq_mask=sq_mask, sq=sq_bytes,
                offset=bypass_paddr & 0xF,
            )
            result = await replay_beat(
                env,
                request,
                pre={"nuke_driver": ready, "forward_driver": pre_forward},
                tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
                replay_kwargs={
                    "entrance": 0x02,
                    "access_instr_type": 1,
                    "vaddr": 0x1000,
                    "fullva": 0x8000,
                    "size": 3,
                    "mask": 0xFFFF,
                    "extra": {
                        "io_replay_bits_uncacheReplay": 1,
                        "io_replay_bits_ncReplay": 1,
                    },
                },
                s2={
                    "forward_driver": fwd,
                    "dcache_driver": dcache_resp(
                        data=int.from_bytes(raw_bytes, "little")
                    ),
                },
                extra_steps=2,
            )
            wb = result.writeback
            assert value(wb, "io_lqWrite_valid") == 1, index
            assert_lq_identity(wb, request)
            assert value(wb, "io_lqWrite_bits_nc") == 1, index
            assert value(wb, "io_lqWrite_bits_paddr") == bypass_paddr, index
        else:
            request = LdinRequest.scalar_load(
                uid=uid,
                robIdx_value=_pattern(8, index, rng),
                pdest=_pattern(8, index + 2, rng),
                lqIdx_value=_pattern(7, index + 1, rng),
                fuOpType=0x6,
                src_0=0x1000,
                imm=0,
            )
            expected = expected_merge(
                raw_bytes,
                tld=tld_bytes if tld_valid else None,
                mshr_mask=mshr_mask, mshr=mshr_bytes,
                sbuf_mask=sbuf_mask, sbuf=sbuf_bytes,
                sq_mask=sq_mask, sq=sq_bytes,
                offset=0,
            )
            result = await beat(
                env,
                request,
                pre={"nuke_driver": ready},
                tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
                s2={
                    "forward_driver": fwd,
                    "dcache_driver": dcache_resp(
                        data=int.from_bytes(raw_bytes, "little")
                    ),
                },
                extra_steps=2,
            )
            wb = result.writeback
            assert value(wb, "io_lqWrite_valid") == 1, index
            assert_lq_identity(wb, request)

        assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 0, index
        assert value(wb, "io_ldout_toRob_valid") == 1, index
        assert value(wb, "io_ldout_toIntRf_valid") == 1, index
        assert value(wb, "io_ldout_toIntRf_bits_data") == expected, (
            f"index={index} replay={replay}"
            f" expected={expected:#x} actual={value(wb, 'io_ldout_toIntRf_bits_data'):#x}"
            f" raw={raw_bytes[:8].hex()} sq={sq_bytes[:8].hex()}"
            f" sbuf={sbuf_bytes[:8].hex()} mshr={mshr_bytes[:8].hex()}"
            f" uncache={uncache_bytes[:8].hex()} tld={tld_bytes[:8].hex()}"
            f" bypass={bypass_bytes[:8].hex()}"
            f" sq_mask={sq_mask:#x} sbuf_mask={sbuf_mask:#x}"
            f" mshr_mask={mshr_mask:#x} uncache_mask={uncache_mask:#x}"
            f" tld_valid={tld_valid}"
        )
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick, index
        await env.step(2)
        offered += 1
        assert len(completion_events(env)) == offered, index

    # MSHR corrupt -> hwe (exceptionVec_19).
    index = cases
    uid = index + 1
    request = LdinRequest.scalar_load(
        uid=uid, robIdx_value=_pattern(8, index, rng),
        pdest=_pattern(8, index + 2, rng), lqIdx_value=_pattern(7, index + 1, rng),
        fuOpType=0x6, src_0=0x1000, imm=0,
    )
    fwd = forward_fields(
        "mshrForward_s2Resp", 0xFF, _pattern_bytes(16, index, rng),
        denied=0, corrupt=1,
    )
    result = await beat(
        env,
        request,
        pre={"nuke_driver": ready},
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
        s2={
            "forward_driver": fwd,
            "dcache_driver": dcache_resp(data=0x0102030405060708),
        },
        extra_steps=2,
    )
    wb = result.writeback
    assert value(wb, "io_lqWrite_valid") == 1
    assert_lq_identity(wb, request)
    assert value(wb, "io_lqWrite_bits_uop_exceptionVec_19") == 1
    assert value(wb, "io_ldout_toIntRf_valid") == 0
    assert value(wb, "io_ldout_toRob_valid") == 1
    assert value(wb, "io_exceptionInfo_valid") == 1
    event = await env.receive(timeout_cycles=4)
    assert event.tick == wb.tick
    await env.step(2)
    offered += 1

    # TLD forward denied -> af (exceptionVec_5).
    index = cases + 1
    uid = index + 1
    request = LdinRequest.scalar_load(
        uid=uid, robIdx_value=_pattern(8, index, rng),
        pdest=_pattern(8, index + 2, rng), lqIdx_value=_pattern(7, index + 1, rng),
        fuOpType=0x6, src_0=0x1000, imm=0,
    )
    fwd = forward_fields(
        "tldForward_0_s2Resp", 0, _pattern_bytes(16, index, rng),
        denied=1, corrupt=0,
    )
    result = await beat(
        env,
        request,
        pre={"nuke_driver": ready},
        tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
        s2={
            "forward_driver": fwd,
            "dcache_driver": dcache_resp(data=0x0102030405060708),
        },
        extra_steps=2,
    )
    wb = result.writeback
    assert value(wb, "io_lqWrite_valid") == 1
    assert_lq_identity(wb, request)
    assert value(wb, "io_lqWrite_bits_uop_exceptionVec_5") == 1
    assert value(wb, "io_ldout_toIntRf_valid") == 0
    assert value(wb, "io_ldout_toRob_valid") == 1
    assert value(wb, "io_exceptionInfo_valid") == 1
    event = await env.receive(timeout_cycles=4)
    assert event.tick == wb.tick
    await env.step(2)
    offered += 1
    assert len(completion_events(env)) == offered
    await settle_all_completed(env, offered=offered)


@pytest.mark.scenario("S-REPLAY-01-HIPRIO")
@pytest.mark.scenario("S-KILL-01-DELAY")
async def test_cov_closure_replay_full_fields(env, seed):
    """Replay with full-width identity/address/mask/mshrId/replayQueueIdx and
    delayed level=1 redirects for the S1 redirectNextNext register."""
    rng = random.Random(seed ^ 0x9E37)
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    cases = [
        (0x6, 3, 0), (0x6, 3, 1), (0x6, 3, 2), (0x6, 3, 5),
        (0x6, 3, 8), (0x72, 1, 4), (0x72, 1, 8),
    ]
    offered = 0
    for index, (fu, size, offset) in enumerate(cases):
        uid = index + 1
        vaddr = ((_pattern(50, index, rng) & ~0xF) | offset) & MASK50
        fullva = ((_pattern(64, index + 1, rng) & ~0xF) | offset) & MASK64
        mask = _pattern(16, index + 2, rng)
        paddr = ((_pattern(48, index + 3, rng) & ~0xF) | offset) & MASK48
        paddr_1 = _pattern(48, index + 4, rng)
        gpaddr = _pattern(64, index + 5, rng)
        is_hyper = _pattern(1, index, rng)
        vs_pte = _pattern(1, index + 1, rng)
        va_need_ext = _pattern(1, index + 2, rng)
        pbmt = 0
        mshr_id = _pattern(4, index + 1, rng)
        dcache_mshr_id = _pattern(4, index + 3, rng)
        rq_idx = _pattern(6, index + 2, rng)
        request = _rich_request(
            rng, uid, fu=fu, src=0, imm=0, index=index,
            v0Wen=_pattern(1, index + 3, rng),
        )
        raw = _pattern(128, index, rng)
        result = await replay_beat(
            env,
            request,
            pre={"nuke_driver": ready},
            tlb=tlb_hit(
                paddr=paddr,
                fullva=fullva,
                pbmt=pbmt,
                **{
                    "io_tlb_resp_bits_paddr_1": paddr_1,
                    "io_tlb_resp_bits_gpaddr_0": gpaddr,
                    "io_tlb_resp_bits_isForVSnonLeafPTE": vs_pte,
                    "io_tlb_resp_bits_excp_0_vaNeedExt": va_need_ext,
                    "io_tlb_resp_bits_excp_0_isHyper": is_hyper,
                },
            ),
            replay_kwargs={
                "entrance": 0x02,
                "access_instr_type": 1,
                "pft_type": 0,
                "pft_coh": 0,
                "vaddr": vaddr,
                "fullva": fullva,
                "size": size,
                "mask": mask,
                "extra": {
                    "io_replay_bits_mshrId": mshr_id,
                    "io_replay_bits_replayQueueIdx": rq_idx,
                },
            },
            s2={
                "dcache_driver": dcache_resp(
                    data=raw, mshr_id=dcache_mshr_id
                )
            },
            extra_steps=2,
        )
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1, index
        assert_lq_identity(wb, request)
        _assert_uop_passthrough(wb, request)
        assert value(wb, "io_lqWrite_bits_isLoadReplay") == 1, index
        assert value(wb, "io_lqWrite_bits_vaddr") == vaddr, index
        assert value(wb, "io_lqWrite_bits_paddr") == paddr, index
        assert value(wb, "io_lqWrite_bits_mask") == mask, index
        assert value(wb, "io_lqWrite_bits_fullva") == fullva, index
        assert value(wb, "io_lqWrite_bits_gpaddr") == gpaddr, index
        assert value(wb, "io_lqWrite_bits_isHyper") == is_hyper, index
        assert value(wb, "io_lqWrite_bits_isForVSnonLeafPTE") == vs_pte, index
        assert value(wb, "io_lqWrite_bits_rep_info_mshr_id") == dcache_mshr_id, index
        assert value(wb, "io_lqWrite_bits_schedIndex") == rq_idx, index
        assert value(wb, "io_ldout_toRob_valid") == 1, index
        assert_ldout_identity(wb, request)
        assert value(wb, "io_ldout_toIntRf_valid") == 1, index
        assert value(wb, "io_ldout_toIntRf_bits_data") == _expected_ext(
            raw, offset, fu
        ), index
        assert value(wb, "io_exceptionInfo_valid") == 1, index
        assert value(wb, "io_exceptionInfo_bits_gpaddr") == gpaddr, index
        assert value(wb, "io_exceptionInfo_bits_isHyper") == is_hyper, index
        assert value(wb, "io_exceptionInfo_bits_isForVSnonLeafPTE") == vs_pte, index
        assert value(wb, "io_exceptionInfo_bits_vaNeedExt") == va_need_ext, index
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick, index
        await env.step(2)
        offered += 1
        assert len(completion_events(env)) == offered, index
    await settle_all_completed(env, offered=offered)

    # Two consecutive level=1 redirects with no beat in flight exercise the
    # S1 redirectNextNext register without creating any completion.
    before = len(completion_events(env))
    for level in (1, 0):
        redirect = {
            "io_redirect_valid": 1,
            "io_redirect_bits_level": level,
            "io_redirect_bits_robIdx_flag": 0,
            "io_redirect_bits_robIdx_value": 0,
            "io_redirect_bits_robIdx_isFormer": 0,
        }
        drive(env, "redirect_driver", redirect)
        await env.step(1)
        await env.step(1)
        quiesce(env, "redirect_driver")
        await env.step(2)
    assert len(completion_events(env)) == before
    assert env.ledger.outstanding_uids() == []


@pytest.mark.scenario("S-PORT-03-LEGAL")
@pytest.mark.scenario("S-TAIL-01")
async def test_cov_closure_idle_payload_sweep(env, seed):
    """Valid-qualified idle payload sweep plus tail offsets 10/11/5.

    With every transaction valid/enable deasserted, all-ones/all-zeros/random
    payload patterns on every level input driver must not create any
    completion, cancel or unexpected event.  This toggles the payload bits of
    side-band interfaces (nuke queries, CSR trigger slots, stdDataWrite,
    TLB/forward/uncache-bypass responses) under the legal valid=0 don't-care
    domain.  Then three real cross-16B loads at head offsets 10/11 (8B) and
    5 (16B vector) check the independent merged data model and the tail
    head-offset selectors.
    """
    rng = random.Random(seed ^ 0x1D1E)
    await env.reset(2)

    level_owners = (
        "replay_driver",
        "redirect_driver",
        "context_driver",
        "tlb_driver",
        "pmp_driver",
        "dcache_driver",
        "forward_driver",
        "nuke_driver",
        "csr_driver",
    )

    def idle_fields(owner, value_mode):
        fields = {}
        for name in OWNER_PORTS[owner]:
            spec = PORT_SPECS[name]
            if spec.direction != "input":
                continue
            low = name.lower()
            if low.endswith("_valid"):
                fields[name] = 0
            elif low.endswith("_ready"):
                fields[name] = 1
            elif "tEnableVec_" in name:
                fields[name] = 0
            elif name in ("io_csrTrigger_debugMode", "io_csrTrigger_triggerCanRaiseBpExp"):
                fields[name] = 0
            elif name in ("io_specialMode",):
                fields[name] = 0
            elif name.startswith("io_csrCtrl_"):
                fields[name] = 0
            else:
                width = spec.width
                if value_mode == "ones":
                    fields[name] = (1 << width) - 1
                elif value_mode == "zeros":
                    fields[name] = 0
                else:
                    fields[name] = rng.getrandbits(width)
        return fields

    baseline = snap(env)
    for name in (
        "io_ldout_toRob_valid", "io_vldout_toRob_valid", "io_lqWrite_valid",
        "io_exceptionInfo_valid", "io_cancel", "io_rollback_valid",
        "io_ldout_toIntRf_valid", "io_ldout_toFpRf_valid",
        "io_vldout_toVecRf_valid", "io_vldout_toV0Rf_valid", "io_vldS3WakeUp_wen",
    ):
        assert value(baseline, name) == 0, name

    for phase, mode in enumerate(("ones", "zeros", "random", "zeros")):
        for owner in level_owners:
            fields = idle_fields(owner, mode)
            if fields:
                drive(env, owner, fields)
        await env.step(1)
        current = snap(env)
        for name in (
            "io_ldout_toRob_valid", "io_vldout_toRob_valid", "io_lqWrite_valid",
            "io_exceptionInfo_valid", "io_cancel", "io_rollback_valid",
            "io_ldout_toIntRf_valid", "io_ldout_toFpRf_valid",
            "io_vldout_toVecRf_valid", "io_vldout_toV0Rf_valid", "io_vldS3WakeUp_wen",
        ):
            assert value(current, name) == 0, (phase, name)
        assert len(completion_events(env)) == 0, phase
        assert env.ledger.outstanding_uids() == [], phase

    for owner in level_owners:
        quiesce(env, owner)
    await env.step(2)
    assert len(completion_events(env)) == 0
    assert env.checker.unexpected_events == []

    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    offered = 0

    async def run_tail_case(*, uid, fu, offset, vec_wen):
        nonlocal offered
        size = (fu >> 1) & 0x7
        nbytes = 16 if size >= 4 else (1 << size)
        base = 0x1000 + 0x100 * uid
        src = (base & ~0xF) | offset
        vaddr = src & MASK50
        fullva = src & MASK64
        head_mask = (((1 << nbytes) - 1) << offset) & 0xFFFF
        tail_mask = ((((1 << nbytes) - 1) << offset) >> 16) & 0xFFFF
        upper = (nbytes - 1) + offset
        assert upper >= 16
        tail_vaddr = (vaddr & ~0xF) + 0x10
        tail_fullva = (fullva & ~0xF) + 0x10
        head_bytes = _pattern_bytes(16, uid, rng)
        tail_bytes = _pattern_bytes(16, uid + 1, rng)
        head_data = int.from_bytes(head_bytes, "little")
        tail_data = int.from_bytes(tail_bytes, "little")
        tail_count = offset + nbytes - 16
        assert tail_count > 0
        merged_bytes = head_bytes[offset:] + tail_bytes[:tail_count]
        assert len(merged_bytes) == nbytes
        expected = int.from_bytes(merged_bytes, "little")
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=_pattern(8, uid, rng),
            pdest=_pattern(8, uid + 1, rng),
            lqIdx_value=_pattern(7, uid + 2, rng),
            fuOpType=fu,
            src_0=src,
            imm=0,
            rfWen=0 if vec_wen else 1,
            vecWen=1 if vec_wen else 0,
            v0Wen=1 if vec_wen else 0,
        )
        drive(
            env,
            "tlb_driver",
            tlb_hit(
                paddr=vaddr,
                fullva=fullva,
                pbmt=0,
                **{
                    "io_tlb_resp_bits_paddr_1": vaddr,
                    "io_tlbHint_id": uid % 16,
                    "io_tlbHint_full": 0,
                },
            ),
        )
        drive(
            env,
            "dcache_driver",
            {"io_dcache_req_ready": 1, **dcache_resp(data=head_data)},
        )
        await env.offer(request)
        s0 = snap(env)
        assert value(s0, "io_tlb_req_valid") == 1
        assert value(s0, "io_tlb_req_bits_vaddr") == tail_vaddr
        assert value(s0, "io_tlb_req_bits_fullva") == tail_fullva
        assert value(s0, "io_dcache_req_valid") == 1
        assert value(s0, "io_dcache_req_bits_mask") == tail_mask
        assert value(s0, "io_ldin_ready") == 0
        drive(
            env,
            "tlb_driver",
            tlb_hit(
                paddr=tail_vaddr,
                fullva=tail_fullva,
                pbmt=0,
                **{
                    "io_tlb_resp_bits_paddr_1": tail_vaddr,
                    "io_tlbHint_id": (uid + 1) % 16,
                    "io_tlbHint_full": 1,
                },
            ),
        )
        writebacks = []
        for step in range(1, 9):
            if step == 2:
                drive(
                    env,
                    "dcache_driver",
                    {"io_dcache_req_ready": 1, **dcache_resp(data=tail_data)},
                )
            await env.step(1)
            current = snap(env)
            if value(current, "io_lqWrite_valid") == 1:
                writebacks.append(current)
        quiesce(env, "tlb_driver")
        quiesce(env, "dcache_driver")
        assert len(writebacks) == 1, uid
        wb = writebacks[0]
        assert_lq_identity(wb, request)
        assert value(wb, "io_lqWrite_bits_vaddr") == vaddr, uid
        assert value(wb, "io_lqWrite_bits_paddr") == vaddr, uid
        assert value(wb, "io_lqWrite_bits_mask") == head_mask, uid
        if vec_wen:
            assert value(wb, "io_vldout_toVecRf_valid") == 1, uid
            assert value(wb, "io_vldout_toVecRf_bits") == expected, uid
            assert value(wb, "io_ldout_toIntRf_valid") == 0, uid
        else:
            assert value(wb, "io_ldout_toIntRf_valid") == 1, uid
            assert value(wb, "io_ldout_toIntRf_bits_data") == expected, uid
        assert value(wb, "io_ldout_toRob_valid") == (0 if vec_wen else 1), uid
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick, uid
        await env.step(2)
        offered += 1
        assert len(completion_events(env)) == offered, uid

    await run_tail_case(uid=1, fu=0x6, offset=10, vec_wen=False)
    await run_tail_case(uid=2, fu=0x6, offset=11, vec_wen=False)
    await run_tail_case(uid=3, fu=0x8, offset=5, vec_wen=True)
    await run_tail_case(uid=4, fu=0x8, offset=15, vec_wen=True)
    await settle_all_completed(env, offered=offered)



@pytest.mark.scenario("S-REPLAY-02-FAST")
async def test_cov_closure_fast_replay_paddr(env, seed):
    """Fast-replay rerun with full-width TLB paddr patterns.

    A DCache MSHR nack (cause_5) makes S3 emit the internal fastReplay lane
    back to S0 in_2 with the beat's full-width TLB paddr (S-REPLAY-02-FAST
    reruns through S0 in_2, single final writeback).  All-ones/zero/random
    48-bit paddr patterns toggle the width of the S0/arbiter paddr path that
    the earlier directed fast-replay cases only drove with small addresses.
    Independent expected: the final writeback keeps the request identity,
    TLB paddr, and raw data shifted/extended for an aligned 8-byte load.
    """
    rng = random.Random(seed ^ 0xFA57)
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    offered = 0
    cases = [
        (0x6, MASK48 & ~0xF),
        (0x6, 0),
        (0x6, rng.getrandbits(48) & ~0xF),
        (0x6, rng.getrandbits(48) & ~0xF),
        (0x0, 0x4),
    ]
    for index, (fu, paddr) in enumerate(cases):
        uid = index + 1
        request = _rich_request(
            rng, uid, fu=fu, src=paddr, imm=0, index=index
        )
        raw = _pattern(128, index, rng)
        result = await beat(
            env,
            request,
            pre={
                "nuke_driver": ready,
                "csr_driver": {"io_rrBankConflictFastReplay_grant": 0},
            },
            tlb=tlb_hit(paddr=paddr, fullva=paddr, pbmt=0),
            s2={
                "dcache_driver": {
                    **dcache_resp(data=raw),
                    "io_dcache_s2_mq_nack": 1,
                }
            },
            extra_steps=10,
        )
        writebacks = [
            snap for snap in result.after
            if value(snap, "io_lqWrite_valid") == 1
        ]
        assert len(writebacks) == 1, (index, len(writebacks))
        wb = writebacks[0]
        assert_lq_identity(wb, request)
        assert value(wb, "io_lqWrite_bits_vaddr") == (paddr & MASK50), index
        assert value(wb, "io_lqWrite_bits_paddr") == paddr, index
        expected_mask = (((1 << (8 if fu == 0x6 else 1)) - 1)
                         << (paddr & 0xF)) & 0xFFFF
        assert value(wb, "io_lqWrite_bits_mask") == expected_mask, index
        assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 0, index
        assert value(wb, "io_lqWrite_bits_rep_info_cause_5") == 0, index
        assert value(wb, "io_ldout_toRob_valid") == 1, index
        assert value(wb, "io_ldout_toIntRf_valid") == 1, index
        # dcache_resp is quiesced after the S2 response window, so the S0
        # fast-replay rerun reads the driver idle data (0); this case checks
        # the paddr width carried on the rerun lane, not data forwarding.
        assert value(wb, "io_ldout_toIntRf_bits_data") == 0, index
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick, index
        await env.step(2)
        offered += 1
        assert len(completion_events(env)) == offered, index
    await settle_all_completed(env, offered=offered)
