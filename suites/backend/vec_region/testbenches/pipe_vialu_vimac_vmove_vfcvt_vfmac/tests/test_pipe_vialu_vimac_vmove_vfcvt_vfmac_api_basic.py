"""Basic API functional test: one real DUT transaction with independent check."""

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_vimac_vmove_vfcvt_vfmac.checker import check_pipe_basic
from suites.backend.vec_region.testbenches.pipe_vialu_vimac_vmove_vfcvt_vfmac.transactions import IssueUop


def _discriminating_uop():
    return IssueUop(
        fuType=0,
        opcode=0x123,
        robIdx_flag=1,
        robIdx_value=0x5A,
        robIdx_isFormer=1,
        chanelIdx=3,
        uopIdx=5,
        gpRen_0=1,
        gpRen_1=0,
        gpRen_2=1,
        fpRen_0=1,
        fpRen_1=1,
        fpRen_2=0,
        vpRen_0=1,
        vpRen_1=0,
        vpRen_2=1,
        psrc_0=0x81,
        psrc_1=0x42,
        psrc_2=0xC3,
        psrcV0_valid=1,
        psrcV0_bits=0x15,
        psrcVl_valid=1,
        psrcVl_bits=0x0B,
        imm=0x1D,
        immType=8,
        bypassDelay_0=2,
        bypassDelay_1=1,
        bypassDelay_2=3,
        bypassSource_0_idx=5,
        bypassSource_1_idx=2,
        bypassSource_2_idx=7,
        gpWen=1,
        fpWen=1,
        vpWen=1,
        pdest=0x33,
        v0Wen=1,
        vlWen=1,
        pdestV0=0x0C,
        fflagsWen=1,
        vxsatWen=1,
        latency=1,
        vm=1,
        src12Rev=0,
        frm=2,
        vtype_vma=1,
        vtype_vta=0,
        vtype_vsew=2,
        vtype_vlmul=1,
    )


@pytest.mark.api
@pytest.mark.scenario("S-PIPE-BASIC")
@pytest.mark.asyncio
async def test_basic_uop_reaches_ex0_with_expected_payload(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    uop = _discriminating_uop()
    await env.send_uop(uop)
    snaps = await env.wait_cycles(5)
    valid_cycles = [i for i, s in enumerate(snaps) if int(s["out_ex0_valid"].as_int()) == 1]
    assert len(valid_cycles) == 1, f"expected one ex0 beat, got {valid_cycles}, snaps={[int(s['out_ex0_valid'].as_int()) for s in snaps]}"
    snap = snaps[valid_cycles[0]]
    expected = {
        "robIdx_flag": uop.robIdx_flag,
        "robIdx_value": uop.robIdx_value,
        "robIdx_isFormer": uop.robIdx_isFormer,
        "uopIdx": uop.uopIdx,
        "fuType": uop.fuType,
        "opcode": uop.opcode,
        "latency": uop.latency,
        "gpWen": uop.gpWen,
        "fpWen": uop.fpWen,
        "vpWen": uop.vpWen,
        "pdest": uop.pdest,
        "v0Wen": uop.v0Wen,
        "pdestV0": uop.pdestV0,
        "vxsatWen": uop.vxsatWen,
        "frm": uop.frm,
        "vm": uop.vm,
        "vtype_vma": uop.vtype_vma,
        "vtype_vta": uop.vtype_vta,
        "vtype_vsew": uop.vtype_vsew,
        "gpRen_0": uop.gpRen_0,
        "gpRen_1": uop.gpRen_1,
        "gpRen_2": uop.gpRen_2,
        "fpRen_0": uop.fpRen_0,
        "fpRen_1": uop.fpRen_1,
        "fpRen_2": uop.fpRen_2,
        "vpRen_0": uop.vpRen_0,
        "vpRen_1": uop.vpRen_1,
        "vpRen_2": uop.vpRen_2,
        "bypassSource_0_idx": uop.bypassSource_0_idx,
        "bypassSource_1_idx": uop.bypassSource_1_idx,
        "bypassSource_2_idx": uop.bypassSource_2_idx,
        "bypassDelay_0": uop.bypassDelay_0,
        "bypassDelay_1": uop.bypassDelay_1,
        "bypassDelay_2": uop.bypassDelay_2,
    }
    check_pipe_basic(ut_check, env, snap, expected)
