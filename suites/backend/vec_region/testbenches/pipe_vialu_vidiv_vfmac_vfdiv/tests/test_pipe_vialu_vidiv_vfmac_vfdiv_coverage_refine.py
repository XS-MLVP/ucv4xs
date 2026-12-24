"""Functional-point coverage refinement on the real DUT.

These entries exist to close the legal-domain bins and necessary crosses that
the accepted coverage model declares for the issue pipeline.  Every loop drives
legal producer uops (or an explicitly marked out-of-domain control-field probe
for the carried ``fpRen_1/2`` bits, which never claims fp1/fp2 read data),
derives the expected observation from the independent input history and the
documented ``#P-*`` contracts, and compares it on the exported ports.  The
environment checker independently compares responses, read requests, ex0
control and the documented constants on every edge.

The sweeps are not bookkeeping-only: they assert the observed ren/addr,
bypassCtrl, ex0 latency, writeback valid and flush side-effect absence against
the input-derived expectation.  Numeric functional-unit results, the post-bypass
source selection and the exact non-fixed wakeup delay remain out of this layer's
oracle (R-FU-NUMERIC / S-BYPASS-SELECT / S-WAKEUP-NONFIXED-DELAY).
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.transactions import FlushRequest, make_uop

_READ_RENS = (
    "out_is1FpRdAddrNext_0_ren",
    "out_is1VpRdAddrNext_0_ren",
    "out_is1VpRdAddrNext_1_ren",
    "out_is1VpRdAddrNext_2_ren",
    "out_is1V0RdAddrNext_0_ren",
    "out_is1VlRdAddrNext_0_ren",
)


async def _walk_to_ex0(env, cycles=6):
    """Return the first snapshot in a bounded window with ex0 valid."""
    for _ in range(cycles):
        snap = await env.idle_cycle()
        if snap.get("out_ex0_valid"):
            return snap
    return None


# ---------------------------------------------------------------------------
# Forward: all 64 ren-gating combinations (legal: fpRen_0, vpRen_n,
# psrcV0/Vl_valid are all inside this layer's legal domain).
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-READREQ-ISSUE", "S-READREQ-GATE")
async def test_readreq_all_ren_combinations(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Every combination of the six read-request ren gates is driven once.

    Independent expected: ``fp`` ren = ``fpRen_0 & bypassDelay_0[1]``;
    ``vp_n`` ren = ``vpRen_n``; ``v0``/``vl`` ren = the matching ``psrcV*_valid``.
    The addresses follow ``psrc`` with the documented 7/5-bit truncation.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    psrc0, psrc1, psrc2 = 0x85, 0xC6, 0x47
    v0_bits, vl_bits = 0x1D, 0x1E
    index = 0
    for fp in (0, 1):
        for vp0 in (0, 1):
            for vp1 in (0, 1):
                for vp2 in (0, 1):
                    for v0 in (0, 1):
                        for vl in (0, 1):
                            index += 1
                            rob = 0x40 + index
                            uop = make_uop(
                                in_is0Next_bits_robIdx_value=rob,
                                in_is0Next_bits_fpRen_0=fp,
                                in_is0Next_bits_bypassDelay_0=2 if fp else 0,
                                in_is0Next_bits_vpRen_0=vp0,
                                in_is0Next_bits_vpRen_1=vp1,
                                in_is0Next_bits_vpRen_2=vp2,
                                in_is0Next_bits_psrc_0=psrc0,
                                in_is0Next_bits_psrc_1=psrc1,
                                in_is0Next_bits_psrc_2=psrc2,
                                in_is0Next_bits_psrcV0_valid=v0,
                                in_is0Next_bits_psrcV0_bits=v0_bits,
                                in_is0Next_bits_psrcVl_valid=vl,
                                in_is0Next_bits_psrcVl_bits=vl_bits,
                                in_is0Next_bits_latency=0,
                            )
                            result = await env.present(uop)
                            assert result.accepted is True, (fp, vp0, vp1, vp2, v0, vl)
                            snap = await env.idle_cycle()
                            assert snap.get("out_is1FpRdAddrNext_0_ren") == fp
                            assert snap.get("out_is1FpRdAddrNext_0_addr") == psrc0 & 0xFF
                            assert snap.get("out_is1VpRdAddrNext_0_ren") == vp0
                            assert snap.get("out_is1VpRdAddrNext_0_addr") == psrc0 & 0x7F
                            assert snap.get("out_is1VpRdAddrNext_1_ren") == vp1
                            assert snap.get("out_is1VpRdAddrNext_1_addr") == psrc1 & 0x7F
                            assert snap.get("out_is1VpRdAddrNext_2_ren") == vp2
                            assert snap.get("out_is1VpRdAddrNext_2_addr") == psrc2 & 0x7F
                            assert snap.get("out_is1V0RdAddrNext_0_ren") == v0
                            assert snap.get("out_is1V0RdAddrNext_0_addr") == v0_bits & 0x1F
                            assert snap.get("out_is1VlRdAddrNext_0_ren") == vl
                            assert snap.get("out_is1VlRdAddrNext_0_addr") == vl_bits & 0x1F

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


# ---------------------------------------------------------------------------
# Response: is0 fail/wtFail combinations and the legal is1 response branches.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-IS0-FAIL-BRANCHES")
async def test_is0_fail_all_status_combinations(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Drive rdFail/ldCancel/wtFail over all 8 combinations on a live is0 uop.

    Independent expected: ``fail = is0_valid & rdFail & ldCancel``; ``success``
    is the constant 0; a failed uop is not forwarded (no read request).
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    index = 0
    for rd in (0, 1):
        for ld in (0, 1):
            for wt in (0, 1):
                index += 1
                rob = 0x20 + index
                uop = make_uop(
                    in_is0Next_bits_robIdx_value=rob,
                    in_is0Next_bits_vpRen_0=1,
                    in_is0Next_bits_psrc_0=0x15,
                    in_is0Next_bits_latency=0,
                )
                result = await env.present(uop)
                assert result.accepted is True
                snap = await env.cycle({
                    "in_is0RdFail": rd,
                    "in_is0LdCancel": ld,
                    "in_is0WtFail": wt,
                })
                expected_fail = 1 if (rd and ld) else 0
                assert snap.get("out_is0Resp_fail") == expected_fail, (rd, ld, wt)
                assert snap.get("out_is0Resp_success") == 0
                if expected_fail:
                    for name in _READ_RENS:
                        assert snap.get(name) == 0, name
                await env.idle_cycle()
                await env.idle_cycle()

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-IS1-RESP-BRANCHES")
async def test_is1_response_legal_combinations(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Cover the four legal (fp_fail, fail, success) combinations.

    The combinations ``fail without fp_fail`` and ``success with fp_fail`` are
    logically impossible under ``#P-IS2-OPERAND`` and are declared illegal in the
    cross; they are never driven here.
    """
    # (0,0,0): idle.
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    idle = await env.idle_cycle()
    assert idle.get("out_is1Resp_fail") == 0
    assert idle.get("out_is1Resp_success") == 0

    # (0,0,1): a live uop reaches is2 accept.
    uop = make_uop(in_is0Next_bits_robIdx_value=0x31, in_is0Next_bits_latency=0)
    assert (await env.present(uop)).accepted is True
    await env.idle_cycle()
    succ = await env.idle_cycle()
    assert succ.get("out_is1Resp_success") == 1
    assert succ.get("out_is1Resp_fail") == 0
    await env.idle_cycle()
    await env.idle_cycle()

    # (1,0,0): fp read failure while is1 is empty (no is2 accept, no fail).
    uop = make_uop(in_is0Next_bits_robIdx_value=0x32, in_is0Next_bits_latency=0)
    assert (await env.present(uop)).accepted is True
    no_is1 = await env.cycle({"in_is2FpRdFailNext_0": 1})
    assert no_is1.get("out_is1Resp_fail") == 0
    assert no_is1.get("out_is1Resp_success") == 0
    await env.idle_cycle()
    await env.idle_cycle()

    # (1,1,0): fp read failure blocks is2 and raises is1 fail.
    uop = make_uop(in_is0Next_bits_robIdx_value=0x33, in_is0Next_bits_latency=0)
    assert (await env.present(uop)).accepted is True
    await env.idle_cycle()
    fail = await env.cycle({"in_is2FpRdFailNext_0": 1})
    assert fail.get("out_is1Resp_fail") == 1
    assert fail.get("out_is1Resp_success") == 0
    await env.idle_cycle()
    await env.idle_cycle()

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


# ---------------------------------------------------------------------------
# Operand: every 5-bit imm value and the legal selection crosses.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-OPERAND-VL-V0-IMM")
async def test_operand_all_imm_values(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Drive all 32 five-bit immediate values through the immediate path.

    Independent expected: ``out_ex0_bits_data_imm`` equals the presented imm and
    ``data_v0`` stays 0.  The exact 128-bit expansion remains the documented gap.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    for imm in range(32):
        uop = make_uop(
            in_is0Next_bits_robIdx_value=imm,
            in_is0Next_bits_imm=imm,
            in_is0Next_bits_immType=8,
            in_is0Next_bits_vtype_vsew=2,
            in_is0Next_bits_latency=0,
        )
        result = await env.present(uop)
        assert result.accepted is True, imm
        await env.idle_cycle()
        await env.idle_cycle()
        await env.idle_cycle()
        ex0 = await env.idle_cycle()
        assert ex0.get("out_ex0_valid") == 1, imm
        assert ex0.get("out_ex0_bits_data_imm") == imm
        assert ex0.get("out_ex0_bits_data_v0") == 0
        await env.idle_cycle()

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario(
    "S-OPERAND-SRC0-IMM",
    "S-OPERAND-SRC12-IMM",
)
async def test_operand_selection_crosses(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Cover immType×vsew, src_0 and src_1/2 selection combinations.

    ``immType`` 8/9 and ``vsew`` 0..3 are the only encodings the immediate
    extractor implements; ``fpRen_1/2`` bits are observed as carried control
    fields only (an explicit out-of-domain probe, never an fp1/fp2 data claim).
    """
    # immType × vsew: 8 legal combinations.  Drive the ex0-visible edge with the
    # matching input immType so the same-edge cross samples (immType, vsew).
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rob = 0x10
    for imm_type in (8, 9):
        for vsew in (0, 1, 2, 3):
            rob += 1
            uop = make_uop(
                in_is0Next_bits_robIdx_value=rob,
                in_is0Next_bits_imm=0x15,
                in_is0Next_bits_immType=imm_type,
                in_is0Next_bits_vtype_vsew=vsew,
                in_is0Next_bits_latency=0,
            )
            result = await env.present(uop)
            assert result.accepted is True, (imm_type, vsew)
            await env.idle_cycle()
            await env.idle_cycle()
            await env.idle_cycle()
            ex0 = await env.cycle({"in_is0Next_bits_immType": imm_type})
            assert ex0.get("out_ex0_valid") == 1, (imm_type, vsew)
            assert ex0.get("out_ex0_bits_ctrl_vtype_vsew") == vsew
            assert ex0.get("out_ex0_bits_data_imm") == 0x15
            await env.idle_cycle()

    # src_0 selection: vpRen_0 × fpRen_0.
    vp0_data = 0x1111_2222_3333_4444_5555_6666_7777_8888
    for vp0 in (0, 1):
        for fp0 in (0, 1):
            rob += 1
            uop = make_uop(
                in_is0Next_bits_robIdx_value=rob,
                in_is0Next_bits_vpRen_0=vp0,
                in_is0Next_bits_fpRen_0=fp0,
                in_is0Next_bits_imm=0x0A,
                in_is0Next_bits_immType=8,
                in_is0Next_bits_vtype_vsew=2,
                in_is0Next_bits_latency=0,
            )
            result = await env.present(uop)
            assert result.accepted is True, (vp0, fp0)
            await env.idle_cycle()
            await env.cycle({"in_is2VpRdDataNext_0_data": vp0_data})
            await env.idle_cycle()
            ex0 = await env.idle_cycle()
            assert ex0.get("out_ex0_valid") == 1, (vp0, fp0)
            assert ex0.get("out_ex0_bits_bypassCtrl_vpRen_0") == vp0
            assert ex0.get("out_ex0_bits_bypassCtrl_fpRen_0") == fp0
            if vp0:
                assert ex0.get("out_ex0_bits_data_src_0") == vp0_data
            elif fp0:
                assert ex0.get("out_ex0_bits_data_src_0") == 0
            await env.idle_cycle()

    # src_1/src_2 selection: vpRen_n × fpRen_n over all 16 control combinations.
    vp1_data = 0xAAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0000_1111
    vp2_data = 0x0123_4567_89AB_CDEF_0123_4567_89AB_CDEF
    for vp1 in (0, 1):
        for vp2 in (0, 1):
            for fp1 in (0, 1):
                for fp2 in (0, 1):
                    rob += 1
                    uop = make_uop(
                        in_is0Next_bits_robIdx_value=rob,
                        in_is0Next_bits_vpRen_1=vp1,
                        in_is0Next_bits_vpRen_2=vp2,
                        in_is0Next_bits_fpRen_1=fp1,
                        in_is0Next_bits_fpRen_2=fp2,
                        in_is0Next_bits_imm=0x1C,
                        in_is0Next_bits_immType=8,
                        in_is0Next_bits_vtype_vsew=2,
                        in_is0Next_bits_latency=0,
                    )
                    result = await env.present(
                        uop, allow_out_of_domain=bool(fp1 or fp2))
                    assert result.accepted is True, (vp1, vp2, fp1, fp2)
                    await env.idle_cycle()
                    await env.cycle({
                        "in_is2VpRdDataNext_1_data": vp1_data,
                        "in_is2VpRdDataNext_2_data": vp2_data,
                    })
                    await env.idle_cycle()
                    ex0 = await env.idle_cycle()
                    assert ex0.get("out_ex0_valid") == 1
                    assert ex0.get("out_ex0_bits_bypassCtrl_vpRen_1") == vp1
                    assert ex0.get("out_ex0_bits_bypassCtrl_vpRen_2") == vp2
                    assert ex0.get("out_ex0_bits_bypassCtrl_fpRen_1") == fp1
                    assert ex0.get("out_ex0_bits_bypassCtrl_fpRen_2") == fp2
                    if vp1:
                        assert ex0.get("out_ex0_bits_data_src_1") == vp1_data
                    if vp2:
                        assert ex0.get("out_ex0_bits_data_src_2") == vp2_data
                    await env.idle_cycle()

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


# ---------------------------------------------------------------------------
# Exec: fixed-latency writeback, latency × writeback-valid combinations.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-EXEC-WB-FIXED", "S-EXEC-WB-NONFIXED")
async def test_exec_latency_writeback_combinations(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Drive VIALU/VFMAC latency 0..3 with vpWen 0/1.

    Independent expected: ex0 latency equals the presented latency; the ROB
    writeback identity appears at ``present_cycle + 4 + latency``; vp wen follows
    vpWen and v0 wen is set by the presented v0Wen.  Numeric data is not compared.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    index = 0
    for latency in range(4):
        fu = (1 << 21) if latency < 2 else (1 << 24)
        for vp_wen in (0, 1):
            index += 1
            rob = 0x10 + index
            pdest = 0x21 + latency
            uop = make_uop(
                in_is0Next_bits_robIdx_value=rob,
                in_is0Next_bits_fuType=fu,
                in_is0Next_bits_latency=latency,
                in_is0Next_bits_vpWen=vp_wen,
                in_is0Next_bits_v0Wen=1,
                in_is0Next_bits_pdest=pdest,
                in_is0Next_bits_imm=0x05,
                in_is0Next_bits_immType=8,
                in_is0Next_bits_vtype_vsew=2,
            )
            result = await env.present(uop)
            assert result.accepted is True, (latency, vp_wen)
            expected_writeback = result.cycle + 4 + latency
            ex0_seen = False
            wb_seen = False
            for _ in range(9):
                snap = await env.idle_cycle()
                if (snap.get("out_ex0_valid")
                        and snap.get("out_ex0_bits_ctrl_robIdx_value") == rob):
                    ex0_seen = True
                    assert snap.get("out_ex0_bits_ctrl_latency") == latency
                if (snap.get("out_robWbNext_valid")
                        and snap.get("out_robWbNext_bits_robIdx_value") == rob):
                    wb_seen = True
                    assert snap.cycle == expected_writeback, (
                        latency, vp_wen, snap.cycle, expected_writeback)
                    assert snap.get("out_vpWbNext_wen") == vp_wen
                    assert snap.get("out_v0WbNext_wen") == 1
            assert ex0_seen and wb_seen, (latency, vp_wen)
            await env.idle_cycle()

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


# ---------------------------------------------------------------------------
# Bypass: delay × source-index combinations for each source, and src12Rev.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-BYPASS-PREBYPASS")
@pytest.mark.parametrize("source", [0, 1, 2])
async def test_bypass_delay_idx_combinations(pipe_vialu_vidiv_vfmac_vfdiv__env, source):
    """Every bypassDelay × bypassSource_idx pair for one ex0 source.

    Independent expected: the exported pre-bypass control fields equal the
    presented uop fields; the pre-bypass data itself is not changed by bypass.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    index = 0
    for delay in range(4):
        for bypass_idx in range(16):
            index += 1
            rob = 0x20 + index
            fields = {
                f"in_is0Next_bits_bypassDelay_{source}": delay,
                f"in_is0Next_bits_bypassSource_{source}_idx": bypass_idx,
            }
            uop = make_uop(
                in_is0Next_bits_robIdx_value=rob,
                in_is0Next_bits_latency=0,
                in_is0Next_bits_immType=8,
                in_is0Next_bits_vtype_vsew=2,
                **fields,
            )
            result = await env.present(uop)
            assert result.accepted is True, (source, delay, bypass_idx)
            ex0 = await _walk_to_ex0(env)
            assert ex0 is not None, (source, delay, bypass_idx)
            assert ex0.get(
                f"out_ex0_bits_bypassCtrl_bypassDelay_{source}") == delay
            assert ex0.get(
                f"out_ex0_bits_bypassCtrl_bypassSource_{source}_idx") == bypass_idx
            await env.idle_cycle()

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-BYPASS-PREBYPASS")
async def test_bypass_src12_rev_both(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Cover both src12Rev control states on a real ex0 entry."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    for rev in (0, 1):
        uop = make_uop(
            in_is0Next_bits_robIdx_value=0x60 + rev,
            in_is0Next_bits_src12Rev=rev,
            in_is0Next_bits_latency=0,
        )
        result = await env.present(uop)
        assert result.accepted is True
        ex0 = await _walk_to_ex0(env)
        assert ex0 is not None
        assert ex0.get("out_ex0_bits_ctrl_src12Rev") == rev
        await env.idle_cycle()

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


# ---------------------------------------------------------------------------
# Flush: level/robIdx/isFormer combinations and request×level cross.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-FLUSH-FILTER", "S-FLUSH-SAMECYCLE")
async def test_flush_field_combinations(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Drive flush level 0/1, robIdx flag 0/1, value zero/nonzero and isFormer 0/1.

    Independent expected: every flush request produces no read request, no ex0
    entry and no writeback on the flush edge (flush cancels the resident uop).
    """
    # Quiet level 1: request=0, level=1.
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    quiet = await env.cycle({"in_flush_bits_level": 1})
    for name in _READ_RENS:
        assert quiet.get(name) == 0, name
    assert quiet.get("out_ex0_valid") == 0

    scenarios = (
        {"in_flush_bits_level": 0, "in_flush_bits_robIdx_flag": 0,
         "in_flush_bits_robIdx_value": 0x20, "in_flush_bits_robIdx_isFormer": 0},
        {"in_flush_bits_level": 0, "in_flush_bits_robIdx_flag": 1,
         "in_flush_bits_robIdx_value": 0x00, "in_flush_bits_robIdx_isFormer": 1},
        {"in_flush_bits_level": 1, "in_flush_bits_robIdx_flag": 1,
         "in_flush_bits_robIdx_value": 0x20, "in_flush_bits_robIdx_isFormer": 0},
        {"in_flush_bits_level": 1, "in_flush_bits_robIdx_flag": 0,
         "in_flush_bits_robIdx_value": 0x10, "in_flush_bits_robIdx_isFormer": 1},
    )
    for fields in scenarios:
        await env.reset()
        result = await env.flush(FlushRequest(fields=fields))
        snap = result.snapshot
        for name in _READ_RENS:
            assert snap.get(name) == 0, (fields, name)
        assert snap.get("out_is0Resp_fail") == 0
        assert snap.get("out_is1Resp_success") == 0
        assert snap.get("out_is1Resp_fail") == 0
        assert snap.get("out_ex0_valid") == 0
        assert snap.get("out_robWbNext_valid") == 0

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


# ---------------------------------------------------------------------------
# Wakeup: latency × fixed-wakeup-valid combinations.
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-WAKEUP-FIXED", "S-WAKEUP-MERGE")
async def test_wakeup_latency_combinations(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """For each latency 0..3, sample a wen=0 idle edge and a wen=1 stage edge.

    Independent expected: an idle input latency produces no wakeup; a uop with
    ``vpWen=1``, ``fuType[23]=fuType[25]=0`` and latency equal to its stage raises
    ``wen=1``, ``pdest`` = pdest[6:0] and ``delay=0``.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    for latency in range(4):
        idle = await env.cycle({"in_is0Next_bits_latency": latency})
        assert idle.get("out_vpWbM3Wakeup_wen") == 0
        assert idle.get("out_vpWbM3Wakeup_delay") == 0

        rob = 0x50 + latency
        pdest = 0x22 + latency
        uop = make_uop(
            in_is0Next_bits_robIdx_value=rob,
            in_is0Next_bits_fuType=0,
            in_is0Next_bits_latency=latency,
            in_is0Next_bits_vpWen=1,
            in_is0Next_bits_pdest=pdest,
        )
        result = await env.present(uop)
        assert result.accepted is True, latency
        for _ in range(latency):
            await env.idle_cycle()
        # Drive the matching latency on the stage edge so the same-edge cross
        # samples (in_latency=L, wakeup_wen=1); valid stays 0 so nothing new is
        # accepted and the resident uop keeps its stage.
        snap = await env.cycle({"in_is0Next_bits_latency": latency})
        assert snap.get("out_vpWbM3Wakeup_wen") == 1, latency
        assert snap.get("out_vpWbM3Wakeup_pdest") == pdest & 0x7F
        assert snap.get("out_vpWbM3Wakeup_delay") == 0
        await env.idle_cycle()

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


# ---------------------------------------------------------------------------
# Config: every frm / vxrm input value is observed on a real edge.
# ---------------------------------------------------------------------------


async def test_config_all_values(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Drive all frm (0..7) and vxrm (0..3) input values.

    The legal range contract is still open (R-CONFIG-RANGE); this only observes
    the passthrough configuration inputs and confirms no idle response/writeback
    is fabricated by a configuration change.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    for frm in range(8):
        for vxrm in range(4):
            snap = await env.cycle({"in_frm": frm, "in_vxrm": vxrm})
            assert snap.get("out_is0Resp_success") == 0
            assert snap.get("out_is0Resp_fail") == 0
            assert snap.get("out_robWbNext_valid") == 0

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]
