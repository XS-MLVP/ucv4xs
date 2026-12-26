"""Constrained-random real-DUT scenarios for NewLoadUnit (stage 17).

Each test below derives its stimulus vectors from the pytest seed fixture
(which the root fixture routes into the native Verilator constructor and
xspcomm seed) so that a targeted run and a full run with the same requested
seed reproduce identical stimulus.  Expected values come only from the
independent input-history/candidate algorithms recorded in the verification
specification, never from DUT outputs.  The random tests focus on the large
combinational input/data spaces (address/mask, byte-forward merge, extension,
forward priority and trigger match); small finite flag matrices stay covered
by the directed scenario tests.  All oracle levels remain inferred/open as
declared in the verification spec; passing random vectors do not close those
residuals.
"""

import random

import pytest

from transactions import LdinRequest
from scenario_support import (
    assert_lq_identity,
    beat,
    completion_events,
    dcache_resp,
    drive,
    forward_fields,
    quiesce,
    replay_beat,
    settle_all_completed,
    tlb_hit,
    value,
)


@pytest.fixture(autouse=True)
def _report_seed(request, seed):
    """Record the actual requested seed in captured diagnostics for the node."""
    print(f"[random] node={request.node.nodeid} seed={seed}")


def _trigger_config(
    tdata2,
    *,
    action=1,
    match_type=0,
    slot=0,
    enable=1,
    select=0,
    debug=0,
    load=1,
    chain=0,
    timing=0,
    raise_bp=0,
):
    """Build one CSR trigger slot plus debug/BpExp controls for csr_driver."""
    fields = {
        "io_csrTrigger_debugMode": debug,
        "io_csrTrigger_triggerCanRaiseBpExp": raise_bp,
        f"io_csrTrigger_tEnableVec_{slot}": enable,
        f"io_csrTrigger_tdataVec_{slot}_matchType": match_type,
        f"io_csrTrigger_tdataVec_{slot}_select": select,
        f"io_csrTrigger_tdataVec_{slot}_timing": timing,
        f"io_csrTrigger_tdataVec_{slot}_action": action,
        f"io_csrTrigger_tdataVec_{slot}_chain": chain,
        f"io_csrTrigger_tdataVec_{slot}_load": load,
        f"io_csrTrigger_tdataVec_{slot}_tdata2": tdata2,
    }
    for other in range(4):
        if other == slot:
            continue
        fields[f"io_csrTrigger_tEnableVec_{other}"] = 0
        fields[f"io_csrTrigger_tdataVec_{other}_matchType"] = 0
        fields[f"io_csrTrigger_tdataVec_{other}_select"] = 0
        fields[f"io_csrTrigger_tdataVec_{other}_timing"] = 0
        fields[f"io_csrTrigger_tdataVec_{other}_action"] = 0
        fields[f"io_csrTrigger_tdataVec_{other}_chain"] = 0
        fields[f"io_csrTrigger_tdataVec_{other}_load"] = 0
        fields[f"io_csrTrigger_tdataVec_{other}_tdata2"] = 0
    return fields


@pytest.mark.random
@pytest.mark.scenario("S-S0-02-ADDR")
async def test_random_s0_02_addr_matrix(env, seed):
    """Random address/src/imm/size vectors against the independent S0 model."""
    rng = random.Random(seed)
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    MASK48 = (1 << 48) - 1
    MASK50 = (1 << 50) - 1
    MASK64 = (1 << 64) - 1

    def model(src, imm, fu):
        imm12 = imm & 0xFFF
        sext = imm12 - 0x1000 if imm12 & 0x800 else imm12
        fullva = (src + sext) & MASK64
        vaddr = fullva & MASK50
        size = (fu >> 1) & 0x7
        nbytes = 16 if size >= 4 else (1 << size)
        base_mask = (1 << nbytes) - 1
        mask = (base_mask << (vaddr & 0xF)) & 0xFFFF
        tail_mask = ((base_mask << (vaddr & 0xF)) >> 16) & 0xFFFF
        upper = (nbytes - 1) + (vaddr & 0xF)
        cross = upper >= 16
        no_align_check = bool(fu & 1)
        is128 = (
            (not no_align_check)
            and ((upper & 16) == 0)
            and ((vaddr & 8) == 0)
            and bool(upper & 8)
        )
        return fullva, vaddr, mask, tail_mask, cross, is128

    forced_nibbles = [0, 1, 7, 8, 15]
    cases = []
    for index in range(10):
        fu = rng.choice([0, 2, 4, 6])
        src = (rng.randrange(0x1000, 0x10000) << 4) & MASK64
        imm = rng.randrange(0x1000)
        if index < len(forced_nibbles):
            imm = (imm + ((forced_nibbles[index] - (src + imm)) & 0xF)) & 0xFFF
        cases.append((fu, src, imm))
    print(f"[random] S-S0-02-ADDR seed={seed} cases={len(cases)}")

    for index, (fu, src, imm) in enumerate(cases):
        uid = index + 1
        fullva, vaddr, mask, tail_mask, cross, is128 = model(src, imm, fu)
        paddr = vaddr & MASK48
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rng.randrange(256),
            pdest=rng.randrange(32),
            lqIdx_value=rng.randrange(64),
            fuOpType=fu,
            src_0=src,
            imm=imm,
        )
        result = await beat(
            env,
            request,
            tlb=tlb_hit(paddr=paddr, fullva=fullva, pbmt=0),
            s2={"dcache_driver": dcache_resp(data=rng.getrandbits(128))},
            extra_steps=12,
        )
        if not cross:
            assert value(result.s0, "io_tlb_req_bits_vaddr") == vaddr, index
            assert value(result.s0, "io_tlb_req_bits_fullva") == fullva, index
            assert value(result.s0, "io_dcache_req_bits_vaddr") == vaddr, index
            assert value(result.s0, "io_dcache_req_bits_mask") == mask, index
            assert value(result.s0, "io_dcache_is128Req") == (
                1 if is128 else 0
            ), index
        else:
            tail_vaddr = (vaddr & ~0xF) + 0x10
            tail_fullva = (fullva & ~0xF) + 0x10
            assert value(result.s0, "io_tlb_req_bits_vaddr") == tail_vaddr, index
            assert value(result.s0, "io_tlb_req_bits_fullva") == tail_fullva, index
            assert value(result.s0, "io_dcache_req_bits_vaddr") == tail_vaddr, index
            assert value(result.s0, "io_dcache_req_bits_mask") == tail_mask, index
            assert value(result.s0, "io_dcache_is128Req") == 1, index
        snapshots = [result.s0, result.s1, result.s2, *result.after]
        writes = [
            snapshot
            for snapshot in snapshots
            if value(snapshot, "io_lqWrite_valid") == 1
        ]
        assert len(writes) == 1, (index, cross, [s.tick for s in writes])
        wb = writes[0]
        assert_lq_identity(wb, request)
        assert value(wb, "io_lqWrite_bits_vaddr") == vaddr, index
        assert value(wb, "io_lqWrite_bits_paddr") == paddr, index
        assert value(wb, "io_lqWrite_bits_mask") == mask, index
        assert value(wb, "io_lqWrite_bits_fullva") == (
            0 if cross else fullva
        ), index
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick, index
        generated = len(completion_events(env))
        await env.step(2)
        assert len(completion_events(env)) == generated, index

    await settle_all_completed(env, offered=len(cases))


@pytest.mark.random
@pytest.mark.scenario("S-WB-02-MERGE")
async def test_random_wb_02_merge_priority(env, seed):
    """Random forward masks/data for the independent byte-priority model."""
    rng = random.Random(seed)
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)

    def expected_merge(
        raw,
        *,
        tld=None,
        mshr_mask=0,
        mshr=b"",
        sbuf_mask=0,
        sbuf=b"",
        uncache_mask=0,
        uncache=b"",
        sq_mask=0,
        sq=b"",
    ):
        out = bytearray(raw)
        if tld is not None:
            out[:] = tld[:8]
        for byte in range(8):
            if (mshr_mask >> byte) & 1 and byte < len(mshr):
                out[byte] = mshr[byte]
            if (sbuf_mask >> byte) & 1 and byte < len(sbuf):
                out[byte] = sbuf[byte]
            if (uncache_mask >> byte) & 1 and byte < len(uncache):
                out[byte] = uncache[byte]
            if (sq_mask >> byte) & 1 and byte < len(sq):
                out[byte] = sq[byte]
        return int.from_bytes(out, "little")

    cases = 10
    print(f"[random] S-WB-02-MERGE seed={seed} cases={cases}")
    for index in range(cases):
        uid = index + 1
        replay = rng.random() < 0.35
        raw_bytes = bytes(rng.randrange(256) for _ in range(8))
        sq_bytes = bytes(rng.randrange(256) for _ in range(8))
        sbuf_bytes = bytes(rng.randrange(256) for _ in range(8))
        mshr_bytes = bytes(rng.randrange(256) for _ in range(8))
        tld_bytes = bytes(rng.randrange(256) for _ in range(8))
        uncache_bytes = bytes(rng.randrange(256) for _ in range(8))
        bypass_bytes = bytes(rng.randrange(256) for _ in range(8))
        sq_mask = rng.randrange(0x100)
        sbuf_mask = rng.randrange(0x100)
        mshr_mask = rng.randrange(0x100)
        uncache_mask = rng.randrange(0x100)
        tld_valid = (not replay) and (rng.random() < 0.4)
        bypass_data = int.from_bytes(bypass_bytes, "little")
        # Established legal domain: SQ/Sbuffer/MSHR/uncache sources are valid
        # responses whose forwardMask (possibly zero) selects bytes; TLD has no
        # mask and its valid flag sends all bytes.  valid=0 together with a
        # nonzero mask is not part of the directed candidate domain.
        fwd = {}
        fwd.update(forward_fields("sqForward_s2Resp", sq_mask, sq_bytes, valid=True))
        fwd.update(
            forward_fields("sbufferForward_s2Resp", sbuf_mask, sbuf_bytes, valid=True)
        )
        fwd.update(
            forward_fields(
                "uncacheForward_s2Resp",
                uncache_mask,
                uncache_bytes,
                valid=True,
            )
        )
        fwd.update(forward_fields("mshrForward_s2Resp", mshr_mask, mshr_bytes, valid=True))
        fwd.update(forward_fields("tldForward_0_s2Resp", 0, tld_bytes, valid=tld_valid))
        fwd.update(
            {
                "io_uncacheBypass_s2Resp_valid": 1 if replay else 0,
                "io_uncacheBypass_s2Resp_bits_data": bypass_data,
                "io_uncacheBypass_s2Resp_bits_nderr": 0,
                "io_uncacheBypass_s2Resp_bits_derr": 0,
            }
        )
        if replay:
            expected = expected_merge(
                bypass_bytes,
                mshr_mask=mshr_mask,
                mshr=mshr_bytes,
                sbuf_mask=sbuf_mask,
                sbuf=sbuf_bytes,
                uncache_mask=uncache_mask,
                uncache=uncache_bytes,
                sq_mask=sq_mask,
                sq=sq_bytes,
            )
            request = LdinRequest.scalar_load(
                uid=uid,
                robIdx_value=rng.randrange(256),
                pdest=rng.randrange(32),
                lqIdx_value=rng.randrange(64),
                fuOpType=0x6,
                src_0=0,
                imm=0,
            )
            result = await replay_beat(
                env,
                request,
                pre={"nuke_driver": ready},
                replay_kwargs={
                    "entrance": 0x02,
                    "access_instr_type": 1,
                    "vaddr": 0x1000,
                    "fullva": 0x9000,
                    "size": 3,
                    "mask": 0xFF,
                    "extra": {
                        "io_replay_bits_uncacheReplay": 1,
                        "io_replay_bits_ncReplay": 1,
                    },
                },
                s2={"forward_driver": fwd},
                extra_steps=2,
            )
        else:
            raw_data = int.from_bytes(raw_bytes, "little")
            expected = expected_merge(
                raw_bytes,
                tld=tld_bytes if tld_valid else None,
                mshr_mask=mshr_mask,
                mshr=mshr_bytes,
                sbuf_mask=sbuf_mask,
                sbuf=sbuf_bytes,
                sq_mask=sq_mask,
                sq=sq_bytes,
            )
            request = LdinRequest.scalar_load(
                uid=uid,
                robIdx_value=rng.randrange(256),
                pdest=rng.randrange(32),
                lqIdx_value=rng.randrange(64),
                fuOpType=0x6,
                src_0=0x1000,
                imm=0,
            )
            result = await beat(
                env,
                request,
                pre={"nuke_driver": ready},
                tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
                s2={
                    "forward_driver": fwd,
                    "dcache_driver": dcache_resp(data=raw_data),
                },
                extra_steps=2,
            )
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1, (index, replay)
        assert_lq_identity(wb, request)
        assert value(wb, "io_ldout_toIntRf_valid") == 1, (index, replay)
        assert value(wb, "io_ldout_toIntRf_bits_data") == expected, (
            index,
            replay,
            hex(expected),
            hex(value(wb, "io_ldout_toIntRf_bits_data")),
        )
        assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 0, (index, replay)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick, (index, replay)
        await env.step(2)

    await settle_all_completed(env, offered=cases)


@pytest.mark.random
@pytest.mark.scenario("S-WB-02-EXT")
async def test_random_wb_02_ext_matrix(env, seed):
    """Random extension/offset/data vectors against the independent model."""
    rng = random.Random(seed)
    await env.reset(2)
    drive(
        env,
        "nuke_driver",
        {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1},
    )
    MASK64 = (1 << 64) - 1

    def nbytes_for(fu):
        return {0: 1, 1: 2, 2: 4, 3: 8}[(fu >> 1) & 0x7]

    def expected_ext(raw, nbytes, fu, fp):
        if fp and fu == 0x2:
            return (((1 << 48) - 1) << 16) | (raw & 0xFFFF)
        if fp and fu == 0x4:
            return (((1 << 32) - 1) << 32) | (raw & 0xFFFFFFFF)
        mask = (1 << (8 * nbytes)) - 1
        value_bits = raw & mask
        signed = fu in (0x0, 0x40, 0x2, 0x42, 0x4, 0x44)
        if signed and (value_bits & (1 << (8 * nbytes - 1))):
            value_bits |= (~mask) & MASK64
        return value_bits & MASK64

    fu_int = [
        0x0, 0x40, 0x10, 0x50, 0x2, 0x42, 0x12, 0x52, 0x72,
        0x4, 0x44, 0x14, 0x54, 0x74, 0x6, 0x46,
    ]
    fu_fp = [0x2, 0x4, 0x6]
    cases = 10
    print(f"[random] S-WB-02-EXT seed={seed} cases={cases}")
    for index in range(cases):
        uid = index + 1
        fp_wen = rng.random() < 0.3
        fu = rng.choice(fu_fp if fp_wen else fu_int)
        nbytes = nbytes_for(fu)
        offset = rng.randrange(0, 16 - nbytes + 1)
        pattern = rng.getrandbits(128)
        raw = (pattern >> (8 * offset)) & ((1 << (8 * nbytes)) - 1)
        expected = expected_ext(raw, nbytes, fu, fp_wen)
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rng.randrange(256),
            pdest=rng.randrange(32),
            lqIdx_value=rng.randrange(64),
            fuOpType=fu,
            src_0=0x1000 + offset,
            imm=0,
            rfWen=0 if fp_wen else 1,
            fpWen=1 if fp_wen else 0,
        )
        result = await beat(
            env,
            request,
            tlb=tlb_hit(paddr=0x2000 + offset, fullva=0x1000 + offset, pbmt=0),
            s2={"dcache_driver": dcache_resp(data=pattern)},
            extra_steps=2,
        )
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1, (index, fu, offset, fp_wen)
        assert_lq_identity(wb, request)
        if fp_wen:
            assert value(wb, "io_ldout_toFpRf_valid") == 1, (index, fu, offset)
            assert value(wb, "io_ldout_toIntRf_valid") == 0, (index, fu, offset)
            assert value(wb, "io_ldout_toFpRf_bits_data") == expected, (
                index,
                fu,
                offset,
                hex(expected),
                hex(value(wb, "io_ldout_toFpRf_bits_data")),
            )
        else:
            assert value(wb, "io_ldout_toIntRf_valid") == 1, (index, fu, offset)
            assert value(wb, "io_ldout_toFpRf_valid") == 0, (index, fu, offset)
            assert value(wb, "io_ldout_toIntRf_bits_data") == expected, (
                index,
                fu,
                offset,
                hex(expected),
                hex(value(wb, "io_ldout_toIntRf_bits_data")),
            )
        assert value(wb, "io_ldout_toRob_valid") == 1, (index, fu, offset)
        assert value(wb, "io_exceptionInfo_valid") == 1, (index, fu, offset)
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick, (index, fu, offset)
        await env.step(2)
        assert len(completion_events(env)) == index + 1, (index, fu, offset)

    await settle_all_completed(env, offered=cases)


@pytest.mark.random
@pytest.mark.scenario("S-FWD-01-FORWARD")
async def test_random_fwd_01_forward_priority(env, seed):
    """Random mask/data combinations for the forward byte-priority model."""
    rng = random.Random(seed)
    await env.reset(2)
    drive(
        env,
        "nuke_driver",
        {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1},
    )
    cases = 10
    print(f"[random] S-FWD-01-FORWARD seed={seed} cases={cases}")
    for index in range(cases):
        uid = index + 1
        raw_bytes = bytes(rng.randrange(256) for _ in range(8))
        sq_bytes = bytes(rng.randrange(256) for _ in range(8))
        sbuf_bytes = bytes(rng.randrange(256) for _ in range(8))
        mshr_bytes = bytes(rng.randrange(256) for _ in range(8))
        tld_bytes = bytes(rng.randrange(256) for _ in range(8))
        sq_mask = rng.randrange(0x100)
        sbuf_mask = rng.randrange(0x100)
        mshr_mask = rng.randrange(0x100)
        tld_valid = rng.random() < 0.5
        # Established legal domain: SQ/Sbuffer/MSHR are valid responses whose
        # forwardMask (possibly zero) selects bytes; TLD has no mask and its
        # valid flag sends all bytes.
        fwd = {}
        fwd.update(forward_fields("sqForward_s2Resp", sq_mask, sq_bytes, valid=True))
        fwd.update(
            forward_fields("sbufferForward_s2Resp", sbuf_mask, sbuf_bytes, valid=True)
        )
        fwd.update(forward_fields("mshrForward_s2Resp", mshr_mask, mshr_bytes, valid=True))
        fwd.update(forward_fields("tldForward_0_s2Resp", 0, tld_bytes, valid=tld_valid))
        out = bytearray(raw_bytes)
        if tld_valid:
            out[:] = tld_bytes[:8]
        for byte in range(8):
            if (mshr_mask >> byte) & 1:
                out[byte] = mshr_bytes[byte]
            if (sbuf_mask >> byte) & 1:
                out[byte] = sbuf_bytes[byte]
            if (sq_mask >> byte) & 1:
                out[byte] = sq_bytes[byte]
        expected = int.from_bytes(out, "little")
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rng.randrange(256),
            pdest=rng.randrange(32),
            lqIdx_value=rng.randrange(64),
            fuOpType=0x6,
            src_0=0,
            imm=0,
        )
        result = await beat(
            env,
            request,
            tlb=tlb_hit(paddr=0x1000, fullva=0x8000, pbmt=0),
            s2={
                "forward_driver": fwd,
                "dcache_driver": dcache_resp(data=int.from_bytes(raw_bytes, "little")),
            },
        )
        wb = result.writeback
        assert value(wb, "io_lqWrite_valid") == 1, index
        assert_lq_identity(wb, request)
        assert value(wb, "io_ldout_toIntRf_valid") == 1, index
        assert value(wb, "io_ldout_toIntRf_bits_data") == expected, (
            index,
            hex(expected),
            hex(value(wb, "io_ldout_toIntRf_bits_data")),
        )
        assert value(wb, "io_lqWrite_bits_rep_info_need_rep") == 0, index
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick, index

    await settle_all_completed(env, offered=cases)


@pytest.mark.random
@pytest.mark.scenario("S-TRIG-01-MATCH")
async def test_random_trig_01_match_slots(env, seed):
    """Random trigger slot/match/action vectors against the candidate model."""
    rng = random.Random(seed)
    await env.reset(2)
    ready = {"io_rarNukeQuery_req_ready": 1, "io_rawNukeQuery_req_ready": 1}
    drive(env, "nuke_driver", ready)
    cases = 10
    print(f"[random] S-TRIG-01-MATCH seed={seed} cases={cases}")
    for index in range(cases):
        uid = index + 1
        fullva = rng.randrange(1 << 40, 1 << 49)
        match_type = rng.choice([0, 2, 3])
        want_match = rng.random() < 0.65
        delta = 1 + rng.randrange(1 << 20)
        if match_type == 0:
            tdata2 = fullva if want_match else fullva + delta
        elif match_type == 2:
            tdata2 = rng.randrange(0, fullva + 1) if want_match else fullva + delta
        else:
            tdata2 = fullva + delta if want_match else rng.randrange(0, fullva + 1)
        action = rng.choice([0, 1, 2])
        raise_bp = rng.choice([0, 1])
        slot = rng.randrange(4)
        enable = 1 if rng.random() < 0.85 else 0
        select = 1 if rng.random() < 0.08 else 0
        debug = 1 if rng.random() < 0.08 else 0
        load = 1 if rng.random() < 0.9 else 0
        vec_wen = rng.choice([0, 0, 1])
        matched = (
            (match_type == 0 and fullva == tdata2)
            or (match_type == 2 and fullva >= tdata2)
            or (match_type == 3 and fullva < tdata2)
        )
        fired = bool(enable and not select and not debug and load and matched)
        if not fired:
            expected_action = 0xF
            expect_bp = False
        elif action == 1:
            expected_action = 1
            expect_bp = True
        elif action == 0:
            expected_action = 0xA if raise_bp else 0xF
            expect_bp = bool(raise_bp)
        else:
            expected_action = 0xF
            expect_bp = False
        data = rng.getrandbits(64)
        request = LdinRequest.scalar_load(
            uid=uid,
            robIdx_value=rng.randrange(256),
            pdest=rng.randrange(32),
            lqIdx_value=rng.randrange(64),
            fuOpType=0x6,
            src_0=0x1000,
            imm=0,
            rfWen=0 if vec_wen else 1,
            vecWen=vec_wen,
        )
        cfg = _trigger_config(
            tdata2,
            action=action,
            match_type=match_type,
            slot=slot,
            enable=enable,
            select=select,
            debug=debug,
            load=load,
            raise_bp=raise_bp,
        )
        result = await beat(
            env,
            request,
            pre={"nuke_driver": ready, "csr_driver": cfg},
            tlb=tlb_hit(paddr=0x1000 + 0x40 * index, fullva=fullva, pbmt=0),
            s2={"dcache_driver": dcache_resp(data=data)},
            extra_steps=4,
        )
        quiesce(env, "csr_driver")
        wb = result.writeback
        label = (index, match_type, matched, action, raise_bp, slot, enable, vec_wen)
        assert value(wb, "io_lqWrite_valid") == 1, label
        assert_lq_identity(wb, request)
        assert value(wb, "io_ldout_toRob_bits_trigger") == expected_action, label
        assert value(wb, "io_vldout_toRob_bits_trigger") == expected_action, label
        vec3 = 1 if expect_bp else 0
        assert value(wb, "io_lqWrite_bits_uop_exceptionVec_3") == vec3, label
        assert value(wb, "io_ldout_toRob_bits_exceptionVec_3") == vec3, label
        assert value(wb, "io_vldout_toRob_bits_exceptionVec_3") == vec3, label
        assert value(wb, "io_exceptionInfo_bits_exceptionVec_3") == vec3, label
        if vec_wen:
            assert value(wb, "io_vldout_toRob_valid") == 1, label
            assert value(wb, "io_ldout_toRob_valid") == 0, label
            assert value(wb, "io_exceptionInfo_valid") == 0, label
        else:
            assert value(wb, "io_ldout_toRob_valid") == 1, label
            assert value(wb, "io_vldout_toRob_valid") == 0, label
            assert value(wb, "io_exceptionInfo_valid") == 1, label
            assert value(wb, "io_ldout_toIntRf_valid") == (
                0 if expect_bp else 1
            ), label
            if not expect_bp:
                assert value(wb, "io_ldout_toIntRf_bits_data") == data, label
        event = await env.receive(timeout_cycles=4)
        assert event.tick == wb.tick, label
        await env.step(2)
        assert len(completion_events(env)) == index + 1, label

    await settle_all_completed(env, offered=cases)
