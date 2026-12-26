"""Scenario tests for IssuePipeVialuVimacVmoveVfcvtVfmac (batch 1 implemented)."""

import hashlib
import json
import random
from pathlib import Path

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_vimac_vmove_vfcvt_vfmac import model
from suites.backend.vec_region.testbenches.pipe_vialu_vimac_vmove_vfcvt_vfmac.env import field_int
from suites.backend.vec_region.testbenches.pipe_vialu_vimac_vmove_vfcvt_vfmac.tests.scenario_utils import (
    bypass_inputs,
    ex0_valid_snaps,
    is2_inputs,
    run_steps,
    wb_valid_snaps,
)
from suites.backend.vec_region.testbenches.pipe_vialu_vimac_vmove_vfcvt_vfmac.transactions import IssueUop


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _pack_lanes(vals, sew):
    bits = 8 << sew
    mask = (1 << bits) - 1
    out = 0
    for i in range(128 // bits):
        out |= (vals[i % len(vals)] & mask) << (i * bits)
    return out


def _wb(snaps):
    wb = wb_valid_snaps(snaps)
    if not wb:
        return 0, -1, None
    idx, snap = wb[0]
    return len(wb), idx, snap


def _ex0(snaps):
    ex = ex0_valid_snaps(snaps)
    if not ex:
        return 0, -1, None
    idx, snap = ex[0]
    return len(ex), idx, snap


def _wb_actual(snaps, with_flags=False):
    cnt, idx, s = _wb(snaps)
    if s is None:
        out = {
            "count": cnt, "index": idx, "valid": 0, "wen": 0, "pdest": 0,
            "data": 0, "robIdx_value": 0, "v0_wen": 0, "gp_wen": 0,
            "fp_wen": 0, "exceptionVec_2": 0, "v0_data": 0,
        }
        if with_flags:
            out.update({"vxsat": 0, "fflags": 0})
        return out
    out = {
        "count": cnt,
        "index": idx,
        "valid": 1,
        "wen": field_int(s, "out_vpWbNext_wen"),
        "pdest": field_int(s, "out_vpWbNext_pdest"),
        "data": field_int(s, "out_vpWbNext_data"),
        "robIdx_value": field_int(s, "out_robWbNext_bits_robIdx_value"),
        "v0_wen": field_int(s, "out_v0WbNext_wen"),
        "gp_wen": field_int(s, "out_gpWbNext_wen"),
        "fp_wen": field_int(s, "out_fpWbNext_wen"),
        "exceptionVec_2": field_int(s, "out_robWbNext_bits_exceptionVec_2"),
        "v0_data": field_int(s, "out_v0WbNext_data"),
    }
    if with_flags:
        out.update({
            "vxsat": field_int(s, "out_robWbNext_bits_vxsat"),
            "fflags": field_int(s, "out_robWbNext_bits_fflags"),
        })
    return out


def _wb_expected(index, pdest, data, robidx=0x11, with_flags=False,
                 vxsat=0, fflags=0):
    out = {
        "count": 1, "index": index, "valid": 1, "wen": 1,
        "pdest": pdest & 0x7F, "data": data & model.MASK128,
        "robIdx_value": robidx, "v0_wen": 0, "gp_wen": 0, "fp_wen": 0,
        "exceptionVec_2": 0, "v0_data": 0,
    }
    if with_flags:
        out.update({"vxsat": vxsat, "fflags": fflags})
    return out


def _full_wb_actual(snaps):
    cnt, idx, s = _wb(snaps)
    if s is None:
        return {
            "count": cnt, "index": idx, "valid": 0, "robIdx_flag": 0,
            "robIdx_value": 0, "robIdx_isFormer": 0, "fflags": 0, "vxsat": 0,
            "exceptionVec_2": 0,
            "vp_wen": 0, "vp_pdest": 0, "vp_data": 0,
            "gp_wen": 0, "gp_pdest": 0, "gp_data": 0,
            "fp_wen": 0, "fp_pdest": 0, "fp_data": 0,
            "v0_wen": 0, "v0_pdest": 0, "v0_data": 0,
        }
    return {
        "count": cnt, "index": idx, "valid": 1,
        "robIdx_flag": field_int(s, "out_robWbNext_bits_robIdx_flag"),
        "robIdx_value": field_int(s, "out_robWbNext_bits_robIdx_value"),
        "robIdx_isFormer": field_int(s, "out_robWbNext_bits_robIdx_isFormer"),
        "fflags": field_int(s, "out_robWbNext_bits_fflags"),
        "vxsat": field_int(s, "out_robWbNext_bits_vxsat"),
        "exceptionVec_2": field_int(s, "out_robWbNext_bits_exceptionVec_2"),
        "vp_wen": field_int(s, "out_vpWbNext_wen"),
        "vp_pdest": field_int(s, "out_vpWbNext_pdest"),
        "vp_data": field_int(s, "out_vpWbNext_data"),
        "gp_wen": field_int(s, "out_gpWbNext_wen"),
        "gp_pdest": field_int(s, "out_gpWbNext_pdest"),
        "gp_data": field_int(s, "out_gpWbNext_data"),
        "fp_wen": field_int(s, "out_fpWbNext_wen"),
        "fp_pdest": field_int(s, "out_fpWbNext_pdest"),
        "fp_data": field_int(s, "out_fpWbNext_data"),
        "v0_wen": field_int(s, "out_v0WbNext_wen"),
        "v0_pdest": field_int(s, "out_v0WbNext_pdest"),
        "v0_data": field_int(s, "out_v0WbNext_data"),
    }


def _full_wb_expected(index, pdest, data, robidx, robflag=0, robformer=1,
                      gp_wen=0, gp_data=0, fp_wen=0, fp_data=0,
                      v0_wen=0, v0_pdest=0, fflags=0, vxsat=0):
    return {
        "count": 1, "index": index, "valid": 1,
        "robIdx_flag": robflag, "robIdx_value": robidx,
        "robIdx_isFormer": robformer, "fflags": fflags, "vxsat": vxsat,
        "exceptionVec_2": 0,
        "vp_wen": 1, "vp_pdest": pdest & 0x7F, "vp_data": data & model.MASK128,
        "gp_wen": gp_wen, "gp_pdest": pdest,
        "gp_data": gp_data & ((1 << 64) - 1),
        "fp_wen": fp_wen, "fp_pdest": pdest,
        "fp_data": fp_data & ((1 << 64) - 1),
        "v0_wen": v0_wen, "v0_pdest": v0_pdest & 0x1F,
        "v0_data": 0,
    }


def _ex0_payload_actual(snap):
    names = [
        "robIdx_flag", "robIdx_value", "robIdx_isFormer", "uopIdx", "fuType",
        "opcode", "latency", "gpWen", "fpWen", "vpWen", "pdest", "v0Wen",
        "pdestV0", "fflagsWen", "vxsatWen", "frm", "vm", "src12Rev",
        "vtype_illegal", "vtype_vma", "vtype_vta", "vtype_vsew", "vtype_vlmul",
        "gpRen_0", "gpRen_1", "gpRen_2", "fpRen_0", "fpRen_1", "fpRen_2",
        "vpRen_0", "vpRen_1", "vpRen_2", "bypassSource_0_idx",
        "bypassSource_1_idx", "bypassSource_2_idx", "bypassDelay_0",
        "bypassDelay_1", "bypassDelay_2",
    ]
    bypass_names = {
        "gpRen_0", "gpRen_1", "gpRen_2", "fpRen_0", "fpRen_1", "fpRen_2",
        "vpRen_0", "vpRen_1", "vpRen_2", "bypassSource_0_idx",
        "bypassSource_1_idx", "bypassSource_2_idx", "bypassDelay_0",
        "bypassDelay_1", "bypassDelay_2",
    }
    out = {
        n: field_int(
            snap,
            f"out_ex0_bits_{'bypassCtrl' if n in bypass_names else 'ctrl'}_{n}",
        )
        for n in names
    }
    out.update({
        "data_src_0": field_int(snap, "out_ex0_bits_data_src_0"),
        "data_src_1": field_int(snap, "out_ex0_bits_data_src_1"),
        "data_src_2": field_int(snap, "out_ex0_bits_data_src_2"),
        "data_v0": field_int(snap, "out_ex0_bits_data_v0"),
        "data_vl": field_int(snap, "out_ex0_bits_data_vl"),
        "data_imm": field_int(snap, "out_ex0_bits_data_imm"),
    })
    return out


def _ex0_payload_expected(uop, imm128, vl=0):
    names = [
        "robIdx_flag", "robIdx_value", "robIdx_isFormer", "uopIdx", "fuType",
        "opcode", "latency", "gpWen", "fpWen", "vpWen", "pdest", "v0Wen",
        "pdestV0", "fflagsWen", "vxsatWen", "frm", "vm", "src12Rev",
        "vtype_illegal", "vtype_vma", "vtype_vta", "vtype_vsew", "vtype_vlmul",
        "gpRen_0", "gpRen_1", "gpRen_2", "fpRen_0", "fpRen_1", "fpRen_2",
        "vpRen_0", "vpRen_1", "vpRen_2", "bypassSource_0_idx",
        "bypassSource_1_idx", "bypassSource_2_idx", "bypassDelay_0",
        "bypassDelay_1", "bypassDelay_2",
    ]
    out = {n: getattr(uop, n) for n in names}
    out.update({
        "data_src_0": imm128, "data_src_1": imm128, "data_src_2": imm128,
        "data_v0": 0, "data_vl": vl & 0xFF, "data_imm": uop.imm,
    })
    return out


async def _run_exec(env, uop, src0=0, src1=0, src2=None, vl=16,
                    step2=None, step3_extra=None, step4=None, tail=4):
    s3 = is2_inputs(src0=src0, src1=src1, src2=src2, vl=vl)
    if step3_extra:
        s3.update(step3_extra)
    steps = [uop.to_inputs(), step2 or {}, s3, step4 or {}]
    return await run_steps(env, steps, tail=tail)


def _alu_uop(opcode, latency, sew, pdest=0x21, vxsatWen=0, **kw):
    fields = dict(
        fuType=1 << 21, opcode=opcode, latency=latency, vtype_vsew=sew,
        vm=1, vpWen=1, pdest=pdest, vxsatWen=vxsatWen,
        vpRen_0=1, vpRen_1=1, bypassDelay_0=3, bypassDelay_1=3,
        frm=0, robIdx_value=0x11, robIdx_flag=0, robIdx_isFormer=1,
        chanelIdx=2, uopIdx=0,
    )
    fields.update(kw)
    return IssueUop(**fields)


def _mac_uop(opcode, latency, sew, pdest=0x31, vxsatWen=1, **kw):
    fields = dict(
        fuType=1 << 22, opcode=opcode, latency=latency, vtype_vsew=sew,
        vm=1, vpWen=1, pdest=pdest, vxsatWen=vxsatWen,
        vpRen_0=1, vpRen_1=1, bypassDelay_0=3, bypassDelay_1=3,
        frm=0, robIdx_value=0x12, robIdx_flag=0, robIdx_isFormer=1,
        chanelIdx=2, uopIdx=0,
    )
    fields.update(kw)
    return IssueUop(**fields)


def _move_uop(opcode, latency=0, sew=0, pdest=0x41, **kw):
    fields = dict(
        fuType=1 << 27, opcode=opcode, latency=latency, vtype_vsew=sew,
        vm=1, vpWen=1, pdest=pdest,
        vpRen_0=1, vpRen_1=1, bypassDelay_0=3, bypassDelay_1=3,
        frm=0, robIdx_value=0x13, robIdx_flag=0, robIdx_isFormer=1,
        chanelIdx=2, uopIdx=0,
    )
    fields.update(kw)
    return IssueUop(**fields)


def _cvt_uop(opcode, latency=1, sew=2, pdest=0x51, **kw):
    fields = dict(
        fuType=1 << 26, opcode=opcode, latency=latency, vtype_vsew=sew,
        vm=1, vpWen=1, pdest=pdest, fflagsWen=1,
        vpRen_0=0, vpRen_1=1, vpRen_2=0, bypassDelay_1=3,
        frm=0, robIdx_value=0x14, robIdx_flag=0, robIdx_isFormer=1,
        chanelIdx=2, uopIdx=0,
    )
    fields.update(kw)
    return IssueUop(**fields)


def _fmac_uop(opcode, latency=1, sew=2, pdest=0x61, **kw):
    fields = dict(
        fuType=1 << 24, opcode=opcode, latency=latency, vtype_vsew=sew,
        vm=1, vpWen=1, pdest=pdest, fflagsWen=1,
        vpRen_0=1, vpRen_1=1, vpRen_2=0,
        bypassDelay_0=3, bypassDelay_1=3,
        frm=0, robIdx_value=0x15, robIdx_flag=0, robIdx_isFormer=1,
        chanelIdx=2, uopIdx=0,
    )
    fields.update(kw)
    return IssueUop(**fields)


# ---------------------------------------------------------------------------
# S-EXEC-ALU
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-EXEC-ALU")
@pytest.mark.asyncio
async def test_s_exec_alu_add_sub(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    cases = []
    for sew in range(4):
        bits = 8 << sew
        mask = (1 << bits) - 1
        avals = [0, 1, mask, (1 << (bits - 1)), 3]
        bvals = [0, 1, 2, (1 << (bits - 1)), mask - 1]
        a = _pack_lanes(avals, sew)
        b = _pack_lanes(bvals, sew)
        cases.append(("add", sew, 0, 0x0400 | sew, a, b))
        cases.append(("sub", sew, 0, 0x0C00 | sew, a, b))
    for op_name, sew, lat, opcode, a, b in cases:
        uop = _alu_uop(opcode, lat, sew)
        snaps = await _run_exec(env, uop, src0=a, src1=b)
        # top src_0 maps to vs1 and src_1 to vs2; vsub computes vs2 - vs1
        exp_data = model.int_vec_op(a, b, sew, "add") if op_name == "add" else model.int_vec_op(b, a, sew, "sub")
        expected = _wb_expected(3 + lat, uop.pdest, exp_data)
        actual = _wb_actual(snaps)
        ut_check("M-ALU-ADD", expected=expected, actual=actual)


@pytest.mark.scenario("S-EXEC-ALU")
@pytest.mark.asyncio
async def test_s_exec_alu_vxsat(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    cases = [
        (0, _pack_lanes([0x64], 0), _pack_lanes([0x64], 0), 1),
        (0, _pack_lanes([0x9C], 0), _pack_lanes([0x9C], 0), 1),
        (0, _pack_lanes([0x01], 0), _pack_lanes([0x02], 0), 0),
        (1, _pack_lanes([0x7FFF], 1), _pack_lanes([0x0001], 1), 1),
    ]
    for sew, a, b, exp_sat in cases:
        uop = _alu_uop(0x0620 | sew, 1, sew, vxsatWen=1)
        exp_data, flags = model.saturating_add(a, b, sew, signed=True)
        exp_vxsat = 1 if any(flags) else 0
        snaps = await _run_exec(env, uop, src0=a, src1=b)
        expected = _wb_expected(4, uop.pdest, exp_data, with_flags=True, vxsat=exp_vxsat)
        actual = _wb_actual(snaps, with_flags=True)
        ut_check("M-ALU-VXSAT", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# S-EXEC-MAC
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-EXEC-MAC")
@pytest.mark.asyncio
async def test_s_exec_mac_mul_and_macc(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    for sew in range(4):
        bits = 8 << sew
        mask = (1 << bits) - 1
        a = _pack_lanes([2, 3, 5, 7], sew)
        b = _pack_lanes([5, 6, 7, 8], sew)
        uop = _mac_uop(sew, 2, sew, vxsatWen=0)
        snaps = await _run_exec(env, uop, src0=a, src1=b)
        exp = model.int_vec_op(a, b, sew, "mul")
        expected = _wb_expected(5, uop.pdest, exp, robidx=0x12, with_flags=True)
        actual = _wb_actual(snaps, with_flags=True)
        ut_check("M-MAC-MUL", expected=expected, actual=actual)

    # macc (isMacc=1, exchange=0): opcode group=2, bit3=1 => 0x28|sel
    sew = 0
    a = _pack_lanes([2, 3, 5, 7], sew)
    b = _pack_lanes([5, 6, 7, 8], sew)
    c = _pack_lanes([9, 10, 11, 12], sew)
    uop = _mac_uop(0x28 | sew, 2, sew, vxsatWen=0,
                   vpRen_2=1, bypassDelay_2=3)
    snaps = await _run_exec(env, uop, src0=a, src1=b, src2=c)
    exp = model.int_vec_op(model.int_vec_op(a, b, sew, "mul"), c, sew, "add")
    expected = _wb_expected(5, uop.pdest, exp, robidx=0x12, with_flags=True)
    actual = _wb_actual(snaps, with_flags=True)
    ut_check("M-MAC-MUL", expected=expected, actual=actual)


@pytest.mark.scenario("S-EXEC-MAC")
@pytest.mark.asyncio
async def test_s_exec_mac_vxsat_fixp(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    # FixP signed multiply (group=2, bit3=0, bits7:8 signs) with SEW=8
    opcode = 0x20 | 0x180 | 0  # 0x1A0
    cases = [
        (_pack_lanes([0x80], 0), _pack_lanes([0x80], 0), _pack_lanes([0x7F], 0), 1),
        (_pack_lanes([0x40], 0), _pack_lanes([0x40], 0), _pack_lanes([0x20], 0), 0),
        (_pack_lanes([0x80], 0), _pack_lanes([0x40], 0), _pack_lanes([0xC0], 0), 0),
    ]
    for a, b, exp_data, exp_sat in cases:
        uop = _mac_uop(opcode, 2, 0, vxsatWen=1)
        snaps = await _run_exec(env, uop, src0=a, src1=b)
        expected = _wb_expected(5, uop.pdest, exp_data, robidx=0x12,
                                with_flags=True, vxsat=exp_sat)
        actual = _wb_actual(snaps, with_flags=True)
        ut_check("M-MAC-VXSAT", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# S-EXEC-MOVE
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-EXEC-MOVE")
@pytest.mark.asyncio
async def test_s_exec_move_vec(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    src0 = 0x0F1E2D3C4B5A69788796A5B4C3D2E1F0
    src1 = 0x102030405060708090A0B0C0D0E0F001
    cases = [
        (0x08, 0),  # group 2 -> vs2 (src_1)
        (0x0C, 0),  # group 3 -> vs1 (src_0)
        (0x10, 0),  # group 4 -> vs1
        (0x14, 0),  # group 5 -> vs1
        (0x00, 0),  # group 0 vmerge vm=1 -> vs1
        (0x04 | 1, 1),  # group 1 broadcast 16b of src_0
    ]
    for opcode, sew in cases:
        uop = _move_uop(opcode, 0, sew, gpWen=1, fpWen=1)
        snaps = await _run_exec(env, uop, src0=src0, src1=src1)
        exp = model.vmove_expected(opcode, sew, 1, 0, src0, src1)
        expected = _wb_expected(3, uop.pdest, exp, robidx=0x13)
        actual = _wb_actual(snaps)
        # gp/fp writeback enables are part of the VMove contract
        actual["gp_wen"] = field_int(_wb(snaps)[2], "out_gpWbNext_wen") if _wb(snaps)[2] else 0
        actual["fp_wen"] = field_int(_wb(snaps)[2], "out_fpWbNext_wen") if _wb(snaps)[2] else 0
        expected["gp_wen"] = 1
        expected["fp_wen"] = 1
        ut_check("M-MOVE-VEC", expected=expected, actual=actual)

    # sign-extend low element group 6 for sew 0..3
    for sew in range(4):
        bits = 8 << sew
        emask = (1 << bits) - 1
        low_neg = (1 << (bits - 1)) | 1
        s1 = _pack_lanes([low_neg], sew)
        opcode = 0x18 | sew
        uop = _move_uop(opcode, 0, sew)
        snaps = await _run_exec(env, uop, src0=src0, src1=s1)
        exp = model.vmove_expected(opcode, sew, 1, 0, src0, s1)
        expected = _wb_expected(3, uop.pdest, exp, robidx=0x13)
        actual = _wb_actual(snaps)
        ut_check("M-MOVE-VEC", expected=expected, actual=actual)

    # latency != 0 must not produce a VMove result
    uop = _move_uop(0x08, 1, 0)
    snaps = await _run_exec(env, uop, src0=src0, src1=src1)
    cnt, idx, _ = _wb(snaps)
    ut_check("M-MOVE-VEC", expected={"count": 0}, actual={"count": cnt})


@pytest.mark.scenario("S-EXEC-MOVE")
@pytest.mark.asyncio
async def test_s_exec_move_fp_truncation(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    src0 = 0x8001_7FFF_DEAD_BEEF_0123_8000_FFFF_7FFF
    src1 = 0x11112222333344445555666677778888
    for low2 in range(4):
        opcode = 0x0C | low2  # group 3 returns vs1=src_0
        uop = _move_uop(opcode, 0, 0, gpWen=1, fpWen=1, vpWen=1)
        snaps = await _run_exec(env, uop, src0=src0, src1=src1)
        vd = model.vmove_expected(opcode, 0, 1, 0, src0, src1)
        cnt, idx, s = _wb(snaps)
        if s is None:
            actual = {"count": cnt, "fp_wen": 0, "fp_data": 0, "gp_data": 0,
                      "vp_data": 0, "pdest": 0}
        else:
            actual = {
                "count": cnt,
                "fp_wen": field_int(s, "out_fpWbNext_wen"),
                "fp_data": field_int(s, "out_fpWbNext_data"),
                "gp_data": field_int(s, "out_gpWbNext_data"),
                "vp_data": field_int(s, "out_vpWbNext_data"),
                "pdest": field_int(s, "out_fpWbNext_pdest"),
            }
        expected = {
            "count": 1,
            "fp_wen": 1,
            "fp_data": model.vmove_fp_data(vd & ((1 << 64) - 1), low2),
            "gp_data": vd & ((1 << 64) - 1),
            "vp_data": vd,
            "pdest": uop.pdest,
        }
        ut_check("M-MOVE-FP", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# S-EXEC-CVT
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-EXEC-CVT")
@pytest.mark.asyncio
async def test_s_exec_cvt_basic_int2fp(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    src1 = model.pack_words32([0, 1, 0xFFFFFFFF, 0x00800000])
    exp_data, _ = model.int32_vec_to_fp32(src1, signed=True)
    for lat in (1, 2):
        uop = _cvt_uop(0x144, lat, 2)
        snaps = await _run_exec(env, uop, src0=0, src1=src1)
        expected = _wb_expected(3 + lat, uop.pdest, exp_data,
                                robidx=0x14, with_flags=True, fflags=0)
        actual = _wb_actual(snaps, with_flags=True)
        ut_check("M-CVT-BASIC", expected=expected, actual=actual)


@pytest.mark.scenario("S-EXEC-CVT")
@pytest.mark.asyncio
async def test_s_exec_cvt_fflags_inexact(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    src1 = model.pack_words32([0x01000001, 0x01000001, 0x01000001, 0x01000001])
    exp_data, nx = model.int32_vec_to_fp32(src1, signed=True)
    uop = _cvt_uop(0x144, 1, 2)
    snaps = await _run_exec(env, uop, src0=0, src1=src1)
    expected = _wb_expected(4, uop.pdest, exp_data,
                            robidx=0x14, with_flags=True, fflags=nx)
    actual = _wb_actual(snaps, with_flags=True)
    ut_check("M-CVT-FFLAGS", expected=expected, actual=actual)

    # exact conversion must leave aggregate fflags clear
    src1_exact = model.pack_words32([1, 2, 3, 4])
    exp_exact, nx_exact = model.int32_vec_to_fp32(src1_exact, signed=True)
    snaps = await _run_exec(env, uop, src0=0, src1=src1_exact)
    expected = _wb_expected(4, uop.pdest, exp_exact,
                            robidx=0x14, with_flags=True, fflags=nx_exact)
    actual = _wb_actual(snaps, with_flags=True)
    ut_check("M-CVT-FFLAGS", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# S-EXEC-FMAC
# ---------------------------------------------------------------------------
def _fp32_vec(words):
    return model.pack_words32(words)


@pytest.mark.scenario("S-EXEC-FMAC")
@pytest.mark.asyncio
async def test_s_exec_fmac_add_sub_mul_fma(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    w1 = model.fp32_word_bits(1.0)
    w2 = model.fp32_word_bits(2.0)
    wm1 = model.fp32_word_bits(-1.0)
    w05 = model.fp32_word_bits(0.5)
    w3 = model.fp32_word_bits(3.0)
    src0 = _fp32_vec([w1, w2, wm1, w3])
    src1 = _fp32_vec([w2, wm1, w05, w05])
    src2 = _fp32_vec([w3, w1, w2, w1])

    # latency 1: fp32 add
    uop = _fmac_uop(0x004, 1, 2)
    snaps = await _run_exec(env, uop, src0=src0, src1=src1)
    exp = model.fp32_add(src0, src1)
    ut_check("M-FMAC-ADD",
             expected=_wb_expected(4, uop.pdest, exp, robidx=0x15, with_flags=True),
             actual=_wb_actual(snaps, with_flags=True))

    # latency 1: fp32 sub (fpA=src_1, fpB=src_0)
    uop = _fmac_uop(0x044, 1, 2)
    snaps = await _run_exec(env, uop, src0=src0, src1=src1)
    exp = model.fp32_sub(src1, src0)
    ut_check("M-FMAC-ADD",
             expected=_wb_expected(4, uop.pdest, exp, robidx=0x15, with_flags=True),
             actual=_wb_actual(snaps, with_flags=True))

    # latency 2: fp32 multiply
    uop = _fmac_uop(0x104, 2, 2)
    snaps = await _run_exec(env, uop, src0=src0, src1=src1)
    exp = model.fp32_mul(src0, src1)
    ut_check("M-FMAC-ADD",
             expected=_wb_expected(5, uop.pdest, exp, robidx=0x15, with_flags=True),
             actual=_wb_actual(snaps, with_flags=True))

    # latency 3: fma src_0 * src_1 + src_2
    uop = _fmac_uop(0x004, 3, 2, vpRen_2=1, bypassDelay_2=3)
    snaps = await _run_exec(env, uop, src0=src0, src1=src1, src2=src2)
    exp = model.fp32_fma(src0, src1, src2)
    ut_check("M-FMAC-ADD",
             expected=_wb_expected(6, uop.pdest, exp, robidx=0x15, with_flags=True),
             actual=_wb_actual(snaps, with_flags=True))


@pytest.mark.scenario("S-EXEC-FMAC")
@pytest.mark.asyncio
async def test_s_exec_fmac_fflags(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    w1 = model.fp32_word_bits(1.0)
    wtiny = 0x30800000  # 2^-30
    winf = 0x7F800000
    wninf = 0xFF800000
    wmax = 0x7F7FFFFF

    # latency 1: 1.0 + 2^-30 -> 1.0, NX
    uop = _fmac_uop(0x004, 1, 2)
    src0 = _fp32_vec([wtiny] * 4)
    src1 = _fp32_vec([w1] * 4)
    snaps = await _run_exec(env, uop, src0=src0, src1=src1)
    exp = model.fp32_add(src0, src1)
    ut_check("M-FMAC-FFLAGS",
             expected=_wb_expected(4, uop.pdest, exp, robidx=0x15,
                                   with_flags=True, fflags=0x01),
             actual=_wb_actual(snaps, with_flags=True))

    # latency 1: inf + (-inf) -> NaN, NV
    src0 = _fp32_vec([wninf] * 4)
    src1 = _fp32_vec([winf] * 4)
    snaps = await _run_exec(env, uop, src0=src0, src1=src1)
    cnt, idx, s = _wb(snaps)
    act_flags = field_int(s, "out_robWbNext_bits_fflags") if s else 0
    ut_check("M-FMAC-FFLAGS",
             expected={"count": 1, "index": 4, "fflags": 0x10},
             actual={"count": cnt, "index": idx, "fflags": act_flags})

    # latency 2: max finite * 2.0 -> inf, OF|NX
    uop2 = _fmac_uop(0x104, 2, 2)
    src0 = _fp32_vec([wmax] * 4)
    src1 = _fp32_vec([model.fp32_word_bits(2.0)] * 4)
    snaps = await _run_exec(env, uop2, src0=src0, src1=src1)
    cnt, idx, s = _wb(snaps)
    act_flags = field_int(s, "out_robWbNext_bits_fflags") if s else 0
    ut_check("M-FMAC-FFLAGS",
             expected={"count": 1, "index": 5, "fflags": 0x05},
             actual={"count": cnt, "index": idx, "fflags": act_flags})

    # latency 3: fma 1.0 * 1.0 + 2^-30 -> 1.0, NX
    uop3 = _fmac_uop(0x004, 3, 2, vpRen_2=1, bypassDelay_2=3)
    src0 = _fp32_vec([w1] * 4)
    src1 = _fp32_vec([w1] * 4)
    src2 = _fp32_vec([wtiny] * 4)
    snaps = await _run_exec(env, uop3, src0=src0, src1=src1, src2=src2)
    exp = model.fp32_fma(src0, src1, src2)
    ut_check("M-FMAC-FFLAGS",
             expected=_wb_expected(6, uop3.pdest, exp, robidx=0x15,
                                   with_flags=True, fflags=0x01),
             actual=_wb_actual(snaps, with_flags=True))


# ---------------------------------------------------------------------------
# S-IMM-EXTEND
# ---------------------------------------------------------------------------
def _imm_uop(imm, imm_type, vsew, vp_ren=(0, 0, 0), fp_ren=(0, 0, 0), **kw):
    fields = dict(
        fuType=0, opcode=0, latency=0, imm=imm, immType=imm_type,
        vtype_vsew=vsew, vm=1, vpRen_0=vp_ren[0], vpRen_1=vp_ren[1],
        vpRen_2=vp_ren[2], fpRen_0=fp_ren[0], fpRen_1=fp_ren[1],
        fpRen_2=fp_ren[2], robIdx_value=0x21, robIdx_flag=0,
        robIdx_isFormer=1, chanelIdx=1, uopIdx=0,
    )
    fields.update(kw)
    return IssueUop(**fields)


def _ex0_src_actual(snaps):
    cnt, idx, s = _ex0(snaps)
    if s is None:
        return {"count": cnt, "index": idx, "src0": 0, "src1": 0, "src2": 0, "imm": 0}
    return {
        "count": cnt, "index": idx,
        "src0": field_int(s, "out_ex0_bits_data_src_0"),
        "src1": field_int(s, "out_ex0_bits_data_src_1"),
        "src2": field_int(s, "out_ex0_bits_data_src_2"),
        "imm": field_int(s, "out_ex0_bits_data_imm"),
    }


@pytest.mark.scenario("S-IMM-EXTEND")
@pytest.mark.asyncio
async def test_s_imm_sign(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    for vsew in range(4):
        for imm in (0x1F, 0x10, 0x0F, 0x00):
            uop = _imm_uop(imm, 8, vsew)
            snaps = await _run_exec(env, uop, src0=0, src1=0, src2=0)
            exp = model.imm_extend(imm, 8, vsew)
            actual = _ex0_src_actual(snaps)
            expected = {"count": 1, "index": 3, "src0": exp, "src1": exp,
                        "src2": exp, "imm": imm}
            ut_check("M-IMM-SIGN", expected=expected, actual=actual)


@pytest.mark.scenario("S-IMM-EXTEND")
@pytest.mark.asyncio
async def test_s_imm_zero(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    for vsew in range(4):
        for imm in (0x1F, 0x10, 0x0F, 0x00):
            uop = _imm_uop(imm, 9, vsew)
            snaps = await _run_exec(env, uop, src0=0, src1=0, src2=0)
            exp = model.imm_extend(imm, 9, vsew)
            actual = _ex0_src_actual(snaps)
            expected = {"count": 1, "index": 3, "src0": exp, "src1": exp,
                        "src2": exp, "imm": imm}
            ut_check("M-IMM-ZERO", expected=expected, actual=actual)


@pytest.mark.scenario("S-IMM-EXTEND")
@pytest.mark.asyncio
async def test_s_imm_unmatched(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    for imm_type in (0, 7, 10, 15):
        for vsew in (0, 2, 3):
            uop = _imm_uop(0x1F, imm_type, vsew)
            snaps = await _run_exec(env, uop, src0=0, src1=0, src2=0)
            exp = model.imm_extend(0x1F, imm_type, vsew)
            actual = _ex0_src_actual(snaps)
            expected = {"count": 1, "index": 3, "src0": exp, "src1": exp,
                        "src2": exp, "imm": 0x1F}
            ut_check("M-IMM-UNMATCHED", expected=expected, actual=actual)


@pytest.mark.scenario("S-IMM-EXTEND")
@pytest.mark.asyncio
async def test_s_imm_srcsel(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    rd = (0x1111_2222_3333_4444_5555_6666_7777_8888,
          0x9999_AAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0001,
          0x0123_4567_89AB_CDEF_FEDC_BA98_7654_3210)
    combos = [
        ((1, 1, 1), (0, 0, 0)),
        ((0, 0, 0), (1, 0, 0)),
        ((1, 0, 1), (0, 1, 0)),
        ((0, 1, 0), (1, 1, 0)),
        ((0, 0, 0), (1, 1, 1)),
    ]
    imm = 0x15
    imm_type = 9
    vsew = 0
    exp_imm = model.imm_extend(imm, imm_type, vsew)
    for vp_ren, fp_ren in combos:
        uop = _imm_uop(imm, imm_type, vsew, vp_ren=vp_ren, fp_ren=fp_ren)
        snaps = await _run_exec(env, uop, src0=rd[0], src1=rd[1], src2=rd[2])
        exp = model.source_operands(exp_imm, rd, vp_ren, fp_ren)
        actual = _ex0_src_actual(snaps)
        expected = {"count": 1, "index": 3, "src0": exp[0], "src1": exp[1],
                    "src2": exp[2], "imm": imm}
        ut_check("M-IMM-SRCSEL", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# S-DISPATCH-SINGLE
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-DISPATCH-SINGLE")
@pytest.mark.asyncio
async def test_s_dispatch_single_alu(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    sew = 0
    a = _pack_lanes([1, 2, 3, 4], sew)
    b = _pack_lanes([10, 20, 30, 40], sew)
    uop = _alu_uop(0x0400 | sew, 0, sew)
    snaps = await _run_exec(env, uop, src0=a, src1=b)
    exp = model.int_vec_op(a, b, sew, "add")
    ut_check("M-DISPATCH-ALU",
             expected=_wb_expected(3, uop.pdest, exp),
             actual=_wb_actual(snaps))


@pytest.mark.scenario("S-DISPATCH-SINGLE")
@pytest.mark.asyncio
async def test_s_dispatch_single_mac(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    sew = 0
    a = _pack_lanes([2, 3, 4, 5], sew)
    b = _pack_lanes([5, 6, 7, 8], sew)
    uop = _mac_uop(sew, 2, sew, vxsatWen=0)
    snaps = await _run_exec(env, uop, src0=a, src1=b)
    exp = model.int_vec_op(a, b, sew, "mul")
    ut_check("M-DISPATCH-MAC",
             expected=_wb_expected(5, uop.pdest, exp, robidx=0x12),
             actual=_wb_actual(snaps))


@pytest.mark.scenario("S-DISPATCH-SINGLE")
@pytest.mark.asyncio
async def test_s_dispatch_single_move(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    src0 = 0x11112222333344445555666677778888
    src1 = 0x9999AAAABBBBCCCCDDDDEEEEFFFF0001
    uop = _move_uop(0x08, 0, 0)
    snaps = await _run_exec(env, uop, src0=src0, src1=src1)
    exp = model.vmove_expected(0x08, 0, 1, 0, src0, src1)
    ut_check("M-DISPATCH-MOVE",
             expected=_wb_expected(3, uop.pdest, exp, robidx=0x13),
             actual=_wb_actual(snaps))


@pytest.mark.scenario("S-DISPATCH-SINGLE")
@pytest.mark.asyncio
async def test_s_dispatch_single_cvt(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    src1 = model.pack_words32([0, 1, 0xFFFFFFFF, 0x00800000])
    exp, _ = model.int32_vec_to_fp32(src1, signed=True)
    uop = _cvt_uop(0x144, 1, 2)
    snaps = await _run_exec(env, uop, src0=0, src1=src1)
    ut_check("M-DISPATCH-CVT",
             expected=_wb_expected(4, uop.pdest, exp, robidx=0x14),
             actual=_wb_actual(snaps))


@pytest.mark.scenario("S-DISPATCH-SINGLE")
@pytest.mark.asyncio
async def test_s_dispatch_single_fmac(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    w1 = model.fp32_word_bits(1.0)
    w2 = model.fp32_word_bits(2.0)
    src0 = _fp32_vec([w1] * 4)
    src1 = _fp32_vec([w2] * 4)
    exp = model.fp32_add(src0, src1)
    uop = _fmac_uop(0x004, 1, 2)
    snaps = await _run_exec(env, uop, src0=src0, src1=src1)
    ut_check("M-DISPATCH-FMAC",
             expected=_wb_expected(4, uop.pdest, exp, robidx=0x15),
             actual=_wb_actual(snaps))


# ---------------------------------------------------------------------------
# S-MERGE
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-MERGE")
@pytest.mark.asyncio
async def test_s_merge_mask(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    sew = 0
    a = _pack_lanes([0x10, 0x20, 0x30, 0x40], sew)
    b = _pack_lanes([0x01, 0x02, 0x03, 0x04], sew)
    old = _pack_lanes([0xA0, 0xA1, 0xA2, 0xA3], sew)
    vd = model.int_vec_op(a, b, sew, "add")
    cases = [
        # (vm, vta, vma, vl)
        (1, 0, 0, 16),
        (0, 0, 0, 16),
        (0, 0, 1, 16),
        (0, 1, 0, 8),
        (1, 1, 1, 8),
    ]
    for vm, vta, vma, vl in cases:
        uop = _alu_uop(0x0400 | sew, 0, sew, vm=vm, vtype_vta=vta,
                       vtype_vma=vma, vpRen_2=1, bypassDelay_2=3)
        snaps = await _run_exec(env, uop, src0=a, src1=b, src2=old, vl=vl)
        mask = 0xFFFF if vm else 0x0000  # top-level v0 data is tied to 0
        end = model.end_bytes_expected(vl, sew, uop_idx=0)
        exp = model.merge_unit_bytes(vd, old, mask, end, vta, vma)
        ut_check("M-MERGE-MASK",
                 expected=_wb_expected(3, uop.pdest, exp),
                 actual=_wb_actual(snaps))


@pytest.mark.scenario("S-MERGE")
@pytest.mark.asyncio
async def test_s_merge_tail(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    sew = 0
    a = _pack_lanes([0x10, 0x20, 0x30, 0x40], sew)
    b = _pack_lanes([0x01, 0x02, 0x03, 0x04], sew)
    old = _pack_lanes([0xA0, 0xA1, 0xA2, 0xA3], sew)
    vd = model.int_vec_op(a, b, sew, "add")
    for vl in (0, 1, 5, 15, 16):
        for vta, vma in ((0, 0), (0, 1), (1, 0), (1, 1)):
            uop = _alu_uop(0x0400 | sew, 0, sew, vm=1, vtype_vta=vta,
                           vtype_vma=vma, vpRen_2=1, bypassDelay_2=3)
            snaps = await _run_exec(env, uop, src0=a, src1=b, src2=old, vl=vl)
            end = model.end_bytes_expected(vl, sew, uop_idx=0)
            exp = model.merge_unit_bytes(vd, old, 0xFFFF, end, vta, vma)
            ut_check("M-MERGE-TAIL",
                     expected=_wb_expected(3, uop.pdest, exp),
                     actual=_wb_actual(snaps))

    # activeEn gating of aggregate vxsat: overflow only in tail lane 1
    sat_a = _pack_lanes([0x01, 0x64], 0)
    sat_b = _pack_lanes([0x01, 0x64], 0)
    for vl, exp_sat in ((1, 0), (2, 1)):
        uop = _alu_uop(0x0620, 1, 0, vxsatWen=1, vm=1)
        snaps = await _run_exec(env, uop, src0=sat_a, src1=sat_b, vl=vl)
        sat_vd, _ = model.saturating_add(sat_a, sat_b, 0)
        end = model.end_bytes_expected(vl, 0, uop_idx=0)
        exp_data = model.merge_unit_bytes(sat_vd, 0, 0xFFFF, end, 0, 0)
        expected = _wb_expected(4, uop.pdest, exp_data,
                                with_flags=True, vxsat=exp_sat)
        actual = _wb_actual(snaps, with_flags=True)
        ut_check("M-MERGE-TAIL", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# S-BYPASS
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-BYPASS")
@pytest.mark.asyncio
async def test_s_bypass_vp(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    src0_rd = 0xAAAA_0000_AAAA_0000_AAAA_0000_AAAA_0000
    src1_rd = 0xBBBB_0000_BBBB_0000_BBBB_0000_BBBB_0000
    for delay in range(4):
        for idx in (0, 3, 6):
            m1 = {i: (0x1111_0000_0000_0000_0000_0000_0000_0000 | (i << 8) | 0x01) for i in range(7)}
            w0 = {i: (0x2222_0000_0000_0000_0000_0000_0000_0000 | (i << 8) | 0x02) for i in range(7)}
            w1 = {i: (0x3333_0000_0000_0000_0000_0000_0000_0000 | (i << 8) | 0x03) for i in range(7)}
            uop = _move_uop(0x0C, 0, 0, vpRen_0=1, vpRen_1=0,
                            bypassDelay_0=delay, bypassSource_0_idx=idx)
            step4 = bypass_inputs(vp_m1=m1, vp0=w0, vp1=w1)
            snaps = await _run_exec(env, uop, src0=src0_rd, src1=src1_rd,
                                    step4=step4)
            exp = model.bypass_expected(
                "vp", delay, idx, 0, src0_rd, (0,),
                (m1[idx], w0[idx], w1[idx]), 0,
            )
            ut_check("M-BYPASS-VP",
                     expected=_wb_expected(3, uop.pdest, exp, robidx=0x13),
                     actual=_wb_actual(snaps))

    # src_1 vp path across all delays
    for delay in range(4):
        idx = 2
        m1 = {i: (0x4444_0000_0000_0000_0000_0000_0000_0000 | (i << 8) | 0x04) for i in range(7)}
        w0 = {i: (0x5555_0000_0000_0000_0000_0000_0000_0000 | (i << 8) | 0x05) for i in range(7)}
        w1 = {i: (0x6666_0000_0000_0000_0000_0000_0000_0000 | (i << 8) | 0x06) for i in range(7)}
        uop = _move_uop(0x08, 0, 0, vpRen_0=0, vpRen_1=1,
                        bypassDelay_1=delay, bypassSource_1_idx=idx)
        step4 = bypass_inputs(vp_m1=m1, vp0=w0, vp1=w1)
        snaps = await _run_exec(env, uop, src0=src0_rd, src1=src1_rd,
                                step4=step4)
        exp = model.bypass_expected(
            "vp", delay, idx, 0, src1_rd, (0,),
            (m1[idx], w0[idx], w1[idx]), 0,
        )
        ut_check("M-BYPASS-VP",
                 expected=_wb_expected(3, uop.pdest, exp, robidx=0x13),
                 actual=_wb_actual(snaps))


@pytest.mark.scenario("S-BYPASS")
@pytest.mark.asyncio
async def test_s_bypass_fp(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    for sew in range(4):
        fpw_val = 0x8123_4567_89AB_CDEF
        fp_rd_val = 0x0FED_CBA9_8765_4321
        idx = 3
        fp0 = {i: (fpw_val if i == idx else 0x1000_0000_0000_0000 | i) for i in range(7)}
        for delay in (0, 1, 2):
            uop = _move_uop(0x0C, 0, sew, vpRen_0=0, vpRen_1=0,
                            fpRen_0=1, bypassDelay_0=delay,
                            bypassSource_0_idx=idx)
            step4 = bypass_inputs(fp0=fp0, fp_rd=fp_rd_val)
            snaps = await _run_exec(env, uop, src0=0, src1=0, step4=step4)
            fpw = tuple(fp0.get(i, 0) for i in range(7))
            exp = model.bypass_expected("fp", delay, idx, sew, 0, fpw,
                                        (0, 0, 0), fp_rd_val)
            ut_check("M-BYPASS-FP",
                     expected=_wb_expected(3, uop.pdest, exp, robidx=0x13),
                     actual=_wb_actual(snaps))


@pytest.mark.scenario("S-BYPASS")
@pytest.mark.asyncio
async def test_s_bypass_direct_and_src12rev(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    imm = 0x15
    exp_imm = model.imm_extend(imm, 9, 0)
    # all ren = 0: bypass direct path carries the assembled source operand (imm)
    uop = IssueUop(
        fuType=1 << 27, opcode=0x0C, latency=0, vtype_vsew=0, vm=1,
        vpWen=1, pdest=0x41, imm=imm, immType=9, vpRen_0=0, vpRen_1=0,
        vpRen_2=0, fpRen_0=0, fpRen_1=0, fpRen_2=0,
        gpRen_0=0, gpRen_1=0, gpRen_2=0,
        bypassDelay_0=0, bypassDelay_1=0, bypassDelay_2=0,
        robIdx_value=0x13, robIdx_flag=0, robIdx_isFormer=1,
        chanelIdx=2, uopIdx=0,
    )
    snaps = await _run_exec(env, uop, src0=0, src1=0)
    ut_check("M-BYPASS-DIRECT",
             expected=_wb_expected(3, uop.pdest, exp_imm, robidx=0x13),
             actual=_wb_actual(snaps))

    # src12Rev swaps bypassed src_0 (vp rdData via delay=3) and src_1 (direct imm)
    rd0 = 0xDEAD_BEEF_CAFE_0001_1234_5678_9ABC_DEF0
    for rev in (0, 1):
        uop = IssueUop(
            fuType=1 << 27, opcode=0x0C, latency=0, vtype_vsew=0, vm=1,
            vpWen=1, pdest=0x41, imm=0x0A, immType=9,
            vpRen_0=1, vpRen_1=0, vpRen_2=0,
            bypassDelay_0=3, bypassDelay_1=0, bypassDelay_2=0,
            src12Rev=rev, robIdx_value=0x13, robIdx_flag=0,
            robIdx_isFormer=1, chanelIdx=2, uopIdx=0,
        )
        snaps = await _run_exec(env, uop, src0=rd0, src1=0)
        exp = model.imm_extend(0x0A, 9, 0) if rev else rd0
        ut_check("M-BYPASS-DIRECT",
                 expected=_wb_expected(3, uop.pdest, exp, robidx=0x13),
                 actual=_wb_actual(snaps))

    # gpRen set with no gp data path clears direct source to zero
    uop = IssueUop(
        fuType=1 << 27, opcode=0x0C, latency=0, vtype_vsew=0, vm=1,
        vpWen=1, pdest=0x41, gpRen_0=1, imm=0x15, immType=9,
        robIdx_value=0x13, robIdx_flag=0, robIdx_isFormer=1,
        chanelIdx=2, uopIdx=0,
    )
    snaps = await _run_exec(env, uop, src0=0, src1=0)
    ut_check("M-BYPASS-DIRECT",
             expected=_wb_expected(3, uop.pdest, 0, robidx=0x13),
             actual=_wb_actual(snaps))


# ---------------------------------------------------------------------------
# S-FLUSH-YOUNGER
# ---------------------------------------------------------------------------
def _flush_ov(flag, value, is_former, level):
    return {
        "in_flush_valid": 1,
        "in_flush_bits_robIdx_flag": flag,
        "in_flush_bits_robIdx_value": value,
        "in_flush_bits_robIdx_isFormer": is_former,
        "in_flush_bits_level": level,
    }


@pytest.mark.scenario("S-FLUSH-YOUNGER")
@pytest.mark.asyncio
async def test_s_flush_cancel(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    sew = 0
    a = _pack_lanes([1, 2, 3, 4], sew)
    b = _pack_lanes([10, 20, 30, 40], sew)
    # (uop_flag, uop_value, uop_isFormer, stage, flush_flag, flush_value, flush_isFormer, level, latency)
    cases = [
        (0, 5, 1, "is0", 0, 5, 1, 1, 0),
        (0, 5, 1, "is1", 0, 3, 0, 0, 0),
        (0, 2, 1, "is2", 1, 7, 0, 0, 0),
        (0, 4, 0, "is2", 0, 4, 1, 0, 0),
        (0, 5, 1, "ex0", 0, 5, 1, 1, 1),
    ]
    for (uf, uv, ufm, stage, ff, fv, ffm, level, lat) in cases:
        assert model.flush_cancel_expected(uf, uv, ufm, ff, fv, ffm, level)
        uop = _alu_uop(0x0400 | sew, lat, sew,
                       robIdx_flag=uf, robIdx_value=uv, robIdx_isFormer=ufm)
        fo = _flush_ov(ff, fv, ffm, level)
        steps = [uop.to_inputs(), {}, is2_inputs(src0=a, src1=b, vl=16), {}]
        if stage == "is0":
            steps[1] = fo
        elif stage == "is1":
            steps[2].update(fo)
        elif stage == "is2":
            steps[3] = fo
        elif stage == "ex0":
            steps.append(fo)  # step 5: ex0 -> ex1
        snaps = await run_steps(env, steps, tail=5)
        cnt, idx, s = _wb(snaps)
        ex_cnt, ex_idx, _ = _ex0(snaps)
        exp_ex0 = 1 if stage == "ex0" else 0
        ut_check("M-FLUSH-CANCEL",
                 expected={"wb_count": 0, "ex0_count": exp_ex0},
                 actual={"wb_count": cnt, "ex0_count": ex_cnt})


@pytest.mark.scenario("S-FLUSH-YOUNGER")
@pytest.mark.asyncio
async def test_s_flush_keep(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    sew = 0
    a = _pack_lanes([1, 2, 3, 4], sew)
    b = _pack_lanes([10, 20, 30, 40], sew)
    exp_add = model.int_vec_op(a, b, sew, "add")
    exp_sat, _ = model.saturating_add(a, b, sew, signed=True)
    # (uop_flag, uop_value, uop_isFormer, stage, flush_flag, flush_value, flush_isFormer, level, latency)
    cases = [
        (0, 2, 1, "is0", 0, 5, 0, 0, 0),
        (0, 5, 1, "is1", 0, 5, 0, 1, 0),
        (1, 7, 1, "is2", 0, 2, 0, 0, 0),
        (0, 1, 1, "is2", 0, 4, 1, 0, 0),
        (0, 5, 1, "ex0", 0, 7, 0, 0, 1),
    ]
    for (uf, uv, ufm, stage, ff, fv, ffm, level, lat) in cases:
        assert not model.flush_cancel_expected(uf, uv, ufm, ff, fv, ffm, level)
        opcode = (0x0620 | sew) if lat == 1 else (0x0400 | sew)
        exp_data = exp_sat if lat == 1 else exp_add
        uop = _alu_uop(opcode, lat, sew,
                       robIdx_flag=uf, robIdx_value=uv, robIdx_isFormer=ufm)
        fo = _flush_ov(ff, fv, ffm, level)
        steps = [uop.to_inputs(), {}, is2_inputs(src0=a, src1=b, vl=16), {}]
        if stage == "is0":
            steps[1] = fo
        elif stage == "is1":
            steps[2].update(fo)
        elif stage == "is2":
            steps[3] = fo
        elif stage == "ex0":
            steps.append(fo)
        snaps = await run_steps(env, steps, tail=5)
        expected = _wb_expected(3 + lat, uop.pdest, exp_data, robidx=uv)
        expected["robIdx_value"] = uv
        ut_check("M-FLUSH-KEEP", expected=expected, actual=_wb_actual(snaps))


# ---------------------------------------------------------------------------
# S-PIPE-STREAM
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-PIPE-STREAM")
@pytest.mark.asyncio
async def test_s_pipe_stream(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    uops = []
    for i in range(8):
        u = IssueUop(
            fuType=0, opcode=0x100 + i, robIdx_flag=i & 1,
            robIdx_value=0x30 + i, robIdx_isFormer=(i >> 1) & 1,
            chanelIdx=i & 7, uopIdx=i & 7, pdest=0x40 + i,
            gpRen_0=i & 1, gpRen_1=(i >> 1) & 1, gpRen_2=(i >> 2) & 1,
            fpRen_0=0, fpRen_1=0, fpRen_2=0,
            vpRen_0=0, vpRen_1=0, vpRen_2=0,
            bypassDelay_0=i & 3, bypassDelay_1=(i + 1) & 3,
            bypassDelay_2=(i + 2) & 3,
            bypassSource_0_idx=i & 0xF, bypassSource_1_idx=(i + 3) & 0xF,
            bypassSource_2_idx=(i + 5) & 0xF,
            gpWen=i & 1, fpWen=(i >> 1) & 1, vpWen=(i >> 2) & 1,
            v0Wen=(i >> 3) & 1, vlWen=0, pdestV0=(i * 3) & 0x1F,
            fflagsWen=(i + 1) & 1, vxsatWen=(i >> 1) & 1,
            latency=i & 3, vm=i & 1, src12Rev=(i >> 2) & 1,
            frm=i % 6, vtype_illegal=0, vtype_vma=i & 1,
            vtype_vta=(i >> 1) & 1, vtype_vsew=i & 3,
            vtype_vlmul=(i + 1) & 7, imm=i + 1, immType=9,
        )
        uops.append(u)
    steps = [u.to_inputs() for u in uops]
    snaps = await run_steps(env, steps, tail=4)
    actual_indices = [i for i, s in enumerate(snaps) if field_int(s, "out_ex0_valid") == 1]
    ut_check("M-PIPE-STREAM",
             expected={"valid_indices": list(range(3, 11))},
             actual={"valid_indices": actual_indices})
    for i, u in enumerate(uops):
        imm128 = model.imm_extend(u.imm, u.immType, u.vtype_vsew)
        exp = _ex0_payload_expected(u, imm128, vl=0)
        act = _ex0_payload_actual(snaps[3 + i])
        ut_check("M-PIPE-STREAM", expected=exp, actual=act)


# ---------------------------------------------------------------------------
# S-READ-ADDR
# ---------------------------------------------------------------------------
def _read_ren_actual(snap):
    return {
        "fp": field_int(snap, "out_is1FpRdAddrNext_0_ren"),
        "vp0": field_int(snap, "out_is1VpRdAddrNext_0_ren"),
        "vp1": field_int(snap, "out_is1VpRdAddrNext_1_ren"),
        "vp2": field_int(snap, "out_is1VpRdAddrNext_2_ren"),
        "v0": field_int(snap, "out_is1V0RdAddrNext_0_ren"),
        "vl": field_int(snap, "out_is1VlRdAddrNext_0_ren"),
    }


@pytest.mark.scenario("S-READ-ADDR")
@pytest.mark.asyncio
async def test_s_read_addr_ren(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    cases = []
    for d0 in range(4):
        cases.append(dict(fpRen_0=1, bypassDelay_0=d0, vpRen=(0, 0, 0),
                          v0v=0, vlv=0, rd_fail=0, ld_cancel=0))
    for vp in [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0),
               (1, 0, 1), (0, 1, 1), (1, 1, 1)]:
        cases.append(dict(fpRen_0=0, bypassDelay_0=0, vpRen=vp,
                          v0v=0, vlv=0, rd_fail=0, ld_cancel=0))
    for v0v, vlv in [(1, 0), (0, 1), (1, 1), (0, 0)]:
        cases.append(dict(fpRen_0=0, bypassDelay_0=0, vpRen=(0, 0, 0),
                          v0v=v0v, vlv=vlv, rd_fail=0, ld_cancel=0))
    # is0Failed suppresses is1Next_valid and all read ren
    cases.append(dict(fpRen_0=1, bypassDelay_0=2, vpRen=(1, 1, 1),
                      v0v=1, vlv=1, rd_fail=1, ld_cancel=1))
    for c in cases:
        vp = c["vpRen"]
        uop = IssueUop(
            fuType=0, latency=0, fpRen_0=c["fpRen_0"],
            bypassDelay_0=c["bypassDelay_0"],
            vpRen_0=vp[0], vpRen_1=vp[1], vpRen_2=vp[2],
            psrcV0_valid=c["v0v"], psrcV0_bits=0x15,
            psrcVl_valid=c["vlv"], psrcVl_bits=0x0B,
            psrc_0=0xAA, psrc_1=0x55, psrc_2=0xC3,
            robIdx_flag=1, robIdx_value=0x5A, robIdx_isFormer=1,
            chanelIdx=3, uopIdx=1,
        )
        snap = await env.send_uop(
            uop, in_is0RdFail=c["rd_fail"], in_is0LdCancel=c["ld_cancel"]
        )
        is1_next = 0 if (c["rd_fail"] and c["ld_cancel"]) else 1
        fp_ren, vp_bits, v0_ren, vl_ren, _ = model.read_addr_expected(uop, is1_next)
        expected = {
            "fp": fp_ren, "vp0": vp_bits & 1, "vp1": (vp_bits >> 1) & 1,
            "vp2": (vp_bits >> 2) & 1, "v0": v0_ren, "vl": vl_ren,
        }
        ut_check("M-READ-REN", expected=expected, actual=_read_ren_actual(snap))

    # idle is0_valid = 0 -> all ren zero
    snap = await env.step()
    ut_check("M-READ-REN",
             expected={"fp": 0, "vp0": 0, "vp1": 0, "vp2": 0, "v0": 0, "vl": 0},
             actual=_read_ren_actual(snap))


def _read_addr_actual(snap):
    out = {}
    for port, prefix in (
        ("fp", "out_is1FpRdAddrNext_0_"),
        ("vp2", "out_is1VpRdAddrNext_2_"),
        ("vp1", "out_is1VpRdAddrNext_1_"),
        ("vp0", "out_is1VpRdAddrNext_0_"),
        ("v0", "out_is1V0RdAddrNext_0_"),
        ("vl", "out_is1VlRdAddrNext_0_"),
    ):
        out[port] = {
            "ren": field_int(snap, prefix + "ren"),
            "addr": field_int(snap, prefix + "addr"),
            "robIdx_flag": field_int(snap, prefix + "robIdx_flag"),
            "robIdx_value": field_int(snap, prefix + "robIdx_value"),
            "robIdx_isFormer": field_int(snap, prefix + "robIdx_isFormer"),
            "chanelIdx": field_int(snap, prefix + "chanelIdx"),
        }
    return out


@pytest.mark.scenario("S-READ-ADDR")
@pytest.mark.asyncio
async def test_s_read_addr_fields(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    cases = [
        dict(psrc=(0x81, 0x42, 0xC3), v0bits=0x15, vlbits=0x0B,
             rob=(1, 0x5A, 1), chanel=3, enables=(1, (1, 1, 1), 1, 1)),
        dict(psrc=(0x7F, 0x80, 0xFF), v0bits=0x1F, vlbits=0x1F,
             rob=(0, 0xA5, 0), chanel=7, enables=(1, (1, 1, 1), 1, 1)),
        dict(psrc=(0x00, 0x01, 0x02), v0bits=0x00, vlbits=0x00,
             rob=(1, 0x01, 0), chanel=0, enables=(0, (0, 0, 0), 0, 0)),
    ]
    for c in cases:
        fp_ren, vp_ren, v0_ren, vl_ren = c["enables"]
        vp = vp_ren
        uop = IssueUop(
            fuType=0, latency=0, fpRen_0=fp_ren,
            bypassDelay_0=2 if fp_ren else 0,
            vpRen_0=vp[0], vpRen_1=vp[1], vpRen_2=vp[2],
            psrc_0=c["psrc"][0], psrc_1=c["psrc"][1], psrc_2=c["psrc"][2],
            psrcV0_valid=v0_ren, psrcV0_bits=c["v0bits"],
            psrcVl_valid=vl_ren, psrcVl_bits=c["vlbits"],
            robIdx_flag=c["rob"][0], robIdx_value=c["rob"][1],
            robIdx_isFormer=c["rob"][2], chanelIdx=c["chanel"], uopIdx=2,
        )
        snap = await env.send_uop(uop)
        is1_next = 1
        fp_r, vp_bits, v0_r, vl_r, addr = model.read_addr_expected(uop, is1_next)
        meta = {
            "robIdx_flag": c["rob"][0], "robIdx_value": c["rob"][1],
            "robIdx_isFormer": c["rob"][2], "chanelIdx": c["chanel"],
        }
        expected = {
            "fp": dict(ren=fp_r, addr=addr["fp0"], **meta),
            "vp2": dict(ren=(vp_bits >> 2) & 1, addr=addr["vp2"], **meta),
            "vp1": dict(ren=(vp_bits >> 1) & 1, addr=addr["vp1"], **meta),
            "vp0": dict(ren=vp_bits & 1, addr=addr["vp0"], **meta),
            "v0": dict(ren=v0_r, addr=addr["v0"], **meta),
            "vl": dict(ren=vl_r, addr=addr["vl"], **meta),
        }
        ut_check("M-READ-ADDR", expected=expected,
                 actual=_read_addr_actual(snap))


# ---------------------------------------------------------------------------
# S-RESPONSE
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-RESPONSE")
@pytest.mark.asyncio
async def test_s_response(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    for rd_fail, ld_cancel in [(1, 1), (1, 0), (0, 1), (0, 0)]:
        uop = IssueUop(fuType=0, latency=0, robIdx_value=0x11,
                       robIdx_flag=0, robIdx_isFormer=1, chanelIdx=1, uopIdx=0)
        snap = await env.send_uop(
            uop, in_is0RdFail=rd_fail, in_is0LdCancel=ld_cancel
        )
        exp_fail, exp_succ, _, _ = model.response_expected(
            1, rd_fail, ld_cancel, 0, 0, 0
        )
        ut_check("M-RESP-IS0",
                 expected={"fail": exp_fail, "success": exp_succ},
                 actual={"fail": field_int(snap, "out_is0Resp_fail"),
                         "success": field_int(snap, "out_is0Resp_success")})
    snap = await env.step()
    ut_check("M-RESP-IS0", expected={"fail": 0, "success": 0},
             actual={"fail": field_int(snap, "out_is0Resp_fail"),
                     "success": field_int(snap, "out_is0Resp_success")})

    for fp_fail in (1, 0):
        await env.reset()
        uop = IssueUop(fuType=0, latency=0, robIdx_value=0x22,
                       robIdx_flag=0, robIdx_isFormer=1, chanelIdx=1, uopIdx=0)
        await env.step(**uop.to_inputs())
        snap = await env.step(in_is2FpRdFailNext_0=fp_fail)
        is2_next = 1 if not fp_fail else 0
        _, _, exp_fail, exp_succ = model.response_expected(
            0, 0, 0, 1, fp_fail, is2_next
        )
        ut_check("M-RESP-IS1",
                 expected={"fail": exp_fail, "success": exp_succ},
                 actual={"fail": field_int(snap, "out_is1Resp_fail"),
                         "success": field_int(snap, "out_is1Resp_success")})
    await env.reset()
    snap = await env.step()
    ut_check("M-RESP-IS1", expected={"fail": 0, "success": 0},
             actual={"fail": field_int(snap, "out_is1Resp_fail"),
                     "success": field_int(snap, "out_is1Resp_success")})


# ---------------------------------------------------------------------------
# S-RESET
# ---------------------------------------------------------------------------
def _reset_outputs(snap):
    return {
        "ex0_valid": field_int(snap, "out_ex0_valid"),
        "rob_valid": field_int(snap, "out_robWbNext_valid"),
        "wake_wen": field_int(snap, "out_vpWbM3Wakeup_wen"),
        "is0_fail": field_int(snap, "out_is0Resp_fail"),
        "is0_succ": field_int(snap, "out_is0Resp_success"),
        "is1_fail": field_int(snap, "out_is1Resp_fail"),
        "is1_succ": field_int(snap, "out_is1Resp_success"),
        "fp_ren": field_int(snap, "out_is1FpRdAddrNext_0_ren"),
        "vp0_ren": field_int(snap, "out_is1VpRdAddrNext_0_ren"),
        "vp1_ren": field_int(snap, "out_is1VpRdAddrNext_1_ren"),
        "vp2_ren": field_int(snap, "out_is1VpRdAddrNext_2_ren"),
        "v0_ren": field_int(snap, "out_is1V0RdAddrNext_0_ren"),
        "vl_ren": field_int(snap, "out_is1VlRdAddrNext_0_ren"),
    }


@pytest.mark.scenario("S-RESET")
@pytest.mark.asyncio
async def test_s_reset_clear(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    uops = []
    for i in range(3):
        uops.append(IssueUop(
            fuType=1 << 21, opcode=0x0400, latency=0, vtype_vsew=0, vm=1,
            vpWen=1, pdest=0x10 + i, vpRen_0=1, bypassDelay_0=2,
            psrc_0=0x55, robIdx_value=0x30 + i, robIdx_flag=0,
            robIdx_isFormer=1, chanelIdx=1, uopIdx=0,
        ))
    steps = [u.to_inputs() for u in uops] + [
        {"reset": 1},
        {"reset": 1, "in_is0Next_valid": 1},
    ]
    snaps = await run_steps(env, steps, tail=1)
    pre = snaps[2]
    pre_actual = {
        "vp0_ren": field_int(pre, "out_is1VpRdAddrNext_0_ren"),
        "wake_wen": field_int(pre, "out_vpWbM3Wakeup_wen"),
    }
    ut_check("M-RESET-CLEAR", expected={"vp0_ren": 1, "wake_wen": 1},
             actual=pre_actual)
    zero = {k: 0 for k in _reset_outputs(snaps[3])}
    for idx in (3, 4):
        ut_check("M-RESET-CLEAR", expected=zero,
                 actual=_reset_outputs(snaps[idx]))


@pytest.mark.scenario("S-RESET")
@pytest.mark.asyncio
async def test_s_reset_recover(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    a = _pack_lanes([1, 2, 3, 4], 0)
    b = _pack_lanes([10, 20, 30, 40], 0)
    u_old = IssueUop(fuType=1 << 21, opcode=0x0400, latency=0,
                     vtype_vsew=0, vm=1, vpWen=1, pdest=0x18,
                     vpRen_0=1, vpRen_1=1, bypassDelay_0=3,
                     bypassDelay_1=3, robIdx_value=0x40, robIdx_flag=0,
                     robIdx_isFormer=1, chanelIdx=1, uopIdx=0)
    u_new = _alu_uop(0x0400, 0, 0, pdest=0x21, robIdx_value=0x55)
    steps = [
        u_old.to_inputs(),
        u_old.to_inputs(),
        {"reset": 1},
        {"reset": 1},
        {},
        u_new.to_inputs(),
        {},
        is2_inputs(src0=a, src1=b, vl=16),
        {},
    ]
    snaps = await run_steps(env, steps, tail=4)
    exp_data = model.int_vec_op(a, b, 0, "add")
    expected = _wb_expected(8, u_new.pdest, exp_data, robidx=0x55)
    ut_check("M-RESET-RECOVER", expected=expected,
             actual=_wb_actual(snaps))


# ---------------------------------------------------------------------------
# S-WAKEUP
# ---------------------------------------------------------------------------
def _wake_beats(snaps):
    return [
        (i, field_int(s, "out_vpWbM3Wakeup_pdest"),
         field_int(s, "out_vpWbM3Wakeup_delay"))
        for i, s in enumerate(snaps)
        if field_int(s, "out_vpWbM3Wakeup_wen") == 1
    ]


@pytest.mark.scenario("S-WAKEUP")
@pytest.mark.asyncio
async def test_s_wakeup_delay(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    for lat in range(4):
        pdest = 0xA0 + lat
        uop = IssueUop(fuType=0, latency=lat, vpWen=1, pdest=pdest,
                       robIdx_value=0x60 + lat, robIdx_flag=0,
                       robIdx_isFormer=1, chanelIdx=1, uopIdx=0)
        snaps = await run_steps(env, [uop.to_inputs()], tail=5)
        expected = [(lat, pdest & 0x7F, 0)]
        ut_check("M-WAKE-DELAY",
                 expected={"beats": expected},
                 actual={"beats": _wake_beats(snaps)})


@pytest.mark.scenario("S-WAKEUP")
@pytest.mark.asyncio
async def test_s_wakeup_suppress(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    cases = [
        dict(fuType=0, latency=0, vpWen=0),
        dict(fuType=1 << 23, latency=1, vpWen=1),
        dict(fuType=1 << 25, latency=2, vpWen=1),
        dict(fuType=0, latency=4, vpWen=1),
        dict(fuType=0, latency=5, vpWen=1),
        dict(fuType=0, latency=6, vpWen=1),
        dict(fuType=0, latency=7, vpWen=1),
    ]
    for c in cases:
        uop = IssueUop(fuType=c["fuType"], latency=c["latency"],
                       vpWen=c["vpWen"], pdest=0x33, robIdx_value=0x70,
                       robIdx_flag=0, robIdx_isFormer=1, chanelIdx=1,
                       uopIdx=0)
        snaps = await run_steps(env, [uop.to_inputs()], tail=5)
        ut_check("M-WAKE-SUPPRESS",
                 expected={"beats": []},
                 actual={"beats": _wake_beats(snaps)})


@pytest.mark.scenario("S-WAKEUP-COLLIDE")
@pytest.mark.asyncio
async def test_s_wakeup_collide(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    a = IssueUop(fuType=0, latency=2, vpWen=1, pdest=0x01,
                 robIdx_value=0x01, robIdx_flag=0, robIdx_isFormer=1,
                 chanelIdx=1, uopIdx=0)
    b = IssueUop(fuType=0, latency=1, vpWen=1, pdest=0x02,
                 robIdx_value=0x02, robIdx_flag=0, robIdx_isFormer=1,
                 chanelIdx=1, uopIdx=0)
    snaps = await run_steps(env, [a.to_inputs(), b.to_inputs()], tail=5)
    s = snaps[2]
    wen = field_int(s, "out_vpWbM3Wakeup_wen")
    pd = field_int(s, "out_vpWbM3Wakeup_pdest")
    delay = field_int(s, "out_vpWbM3Wakeup_delay")
    beats = _wake_beats(snaps)
    other = [bt for bt in beats if bt[0] != 2]
    target = "one_of_the_two_targets" if pd in (0x01, 0x02) else f"mixed(pdest={pd:#x})"
    ut_check("M-WAKE-COLLIDE",
             expected={"wen": 1, "delay": 0,
                       "target": "one_of_the_two_targets",
                       "other_wake_count": 0},
             actual={"wen": wen, "delay": delay, "target": target,
                     "other_wake_count": len(other)})


# ---------------------------------------------------------------------------
# S-WRITEBACK-SINGLE / COLLIDE
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-WRITEBACK-SINGLE")
@pytest.mark.asyncio
async def test_s_writeback_single_units(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    a = _pack_lanes([1, 2, 3, 4], 0)
    b = _pack_lanes([10, 20, 30, 40], 0)
    src0 = 0x11112222333344445555666677778888
    src1 = 0x9999AAAABBBBCCCCDDDDEEEEFFFF0001
    cvt_in = model.pack_words32([0, 1, 0xFFFFFFFF, 0x00800000])
    cvt_exp, _ = model.int32_vec_to_fp32(cvt_in, signed=True)
    w1 = model.fp32_word_bits(1.0)
    w2 = model.fp32_word_bits(2.0)
    fsrc0 = _fp32_vec([w1] * 4)
    fsrc1 = _fp32_vec([w2] * 4)
    fexp = model.fp32_add(fsrc0, fsrc1)

    cases = [
        dict(uop=_alu_uop(0x0400, 0, 0, pdest=0x11, robIdx_value=0x21),
             src0=a, src1=b, lat=0,
             data=model.int_vec_op(a, b, 0, "add")),
        dict(uop=_mac_uop(0, 2, 0, pdest=0x12, vxsatWen=0,
                          robIdx_value=0x22, robIdx_flag=1,
                          robIdx_isFormer=0),
             src0=a, src1=b, lat=2,
             data=model.int_vec_op(a, b, 0, "mul")),
        dict(uop=_move_uop(0x08, 0, 0, pdest=0x13, gpWen=1, fpWen=1,
                           v0Wen=1, pdestV0=0x07, robIdx_value=0x23),
             src0=src0, src1=src1, lat=0,
             data=src1 & model.MASK128),
        dict(uop=_cvt_uop(0x144, 1, 2, pdest=0x14, robIdx_value=0x24,
                          robIdx_flag=1, robIdx_isFormer=1),
             src0=0, src1=cvt_in, lat=1, data=cvt_exp),
        dict(uop=_fmac_uop(0x004, 1, 2, pdest=0x15, robIdx_value=0x25,
                           robIdx_isFormer=0),
             src0=fsrc0, src1=fsrc1, lat=1, data=fexp),
    ]
    for c in cases:
        uop = c["uop"]
        snaps = await _run_exec(env, uop, src0=c["src0"], src1=c["src1"])
        gp_wen = 1 if (uop.fuType == (1 << 27) and uop.gpWen) else 0
        fp_wen = 1 if (uop.fuType == (1 << 27) and uop.fpWen) else 0
        gp_data = (c["data"] & ((1 << 64) - 1)) if gp_wen else 0
        fp_data = 0 if fp_wen else 0
        expected = _full_wb_expected(
            3 + c["lat"], uop.pdest, c["data"], uop.robIdx_value,
            robflag=uop.robIdx_flag, robformer=uop.robIdx_isFormer,
            gp_wen=gp_wen, gp_data=gp_data, fp_wen=fp_wen, fp_data=fp_data,
            v0_wen=uop.v0Wen, v0_pdest=uop.pdestV0,
        )
        ut_check("M-WB-SINGLE", expected=expected,
                 actual=_full_wb_actual(snaps))


@pytest.mark.scenario("S-WRITEBACK-SINGLE")
@pytest.mark.asyncio
async def test_s_writeback_const_and_idle(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    idle = await env.step()
    actual = {
        "valid": field_int(idle, "out_robWbNext_valid"),
        "vp_wen": field_int(idle, "out_vpWbNext_wen"),
        "gp_wen": field_int(idle, "out_gpWbNext_wen"),
        "fp_wen": field_int(idle, "out_fpWbNext_wen"),
        "v0_wen": field_int(idle, "out_v0WbNext_wen"),
        "vp_data": field_int(idle, "out_vpWbNext_data"),
        "gp_data": field_int(idle, "out_gpWbNext_data"),
        "fp_data": field_int(idle, "out_fpWbNext_data"),
        "v0_data": field_int(idle, "out_v0WbNext_data"),
        "exceptionVec_2": field_int(idle, "out_robWbNext_bits_exceptionVec_2"),
    }
    expected = {k: 0 for k in actual}
    ut_check("M-WB-CONST", expected=expected, actual=actual)

    a = _pack_lanes([1, 2, 3, 4], 0)
    b = _pack_lanes([10, 20, 30, 40], 0)
    uop = _alu_uop(0x0400, 0, 0, pdest=0x11)
    snaps = await _run_exec(env, uop, src0=a, src1=b)
    cnt, idx, s = _wb(snaps)
    if s is None:
        act = {"valid": 0, "v0_data": 0, "exceptionVec_2": 0}
    else:
        act = {
            "valid": 1,
            "v0_data": field_int(s, "out_v0WbNext_data"),
            "exceptionVec_2": field_int(s, "out_robWbNext_bits_exceptionVec_2"),
        }
    ut_check("M-WB-CONST",
             expected={"valid": 1, "v0_data": 0, "exceptionVec_2": 0},
             actual=act)


@pytest.mark.scenario("S-WRITEBACK-COLLIDE")
@pytest.mark.asyncio
async def test_s_writeback_collide(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    sew = 0
    a = _pack_lanes([2, 3, 5, 7], sew)
    b = _pack_lanes([5, 6, 7, 8], sew)
    data_a = model.int_vec_op(a, b, sew, "mul")
    w1 = model.fp32_word_bits(1.0)
    w2 = model.fp32_word_bits(2.0)
    fsrc0 = _fp32_vec([w1] * 4)
    fsrc1 = _fp32_vec([w2] * 4)
    data_b = model.fp32_add(fsrc0, fsrc1)

    uop_a = _mac_uop(sew, 2, sew, pdest=0x11, vxsatWen=0,
                     robIdx_value=0x21, robIdx_flag=0, robIdx_isFormer=1)
    uop_b = _fmac_uop(0x004, 1, 2, pdest=0x22, robIdx_value=0x42,
                      robIdx_flag=1, robIdx_isFormer=0)
    steps = [
        uop_a.to_inputs(),
        uop_b.to_inputs(),
        is2_inputs(src0=a, src1=b, vl=16),
        is2_inputs(src0=fsrc0, src1=fsrc1, vl=16),
        {},
        {},
        {},
    ]
    snaps = await run_steps(env, steps, tail=3)
    s = snaps[5]
    valid = field_int(s, "out_robWbNext_valid")
    wen = field_int(s, "out_vpWbNext_wen")
    pd = field_int(s, "out_vpWbNext_pdest")
    rob = field_int(s, "out_robWbNext_bits_robIdx_value")
    robflag = field_int(s, "out_robWbNext_bits_robIdx_flag")
    data = field_int(s, "out_vpWbNext_data")
    exp_a = (0x11 & 0x7F, 0x21, data_a)
    exp_b = (0x22 & 0x7F, 0x42, data_b)
    beat = "exactly_one_uop" if ((pd, rob, data) == exp_a or (pd, rob, data) == exp_b) else (
        f"mixed(pdest={pd:#x},robIdx={rob:#x},data={data:#x})"
    )
    ut_check("M-WB-COLLIDE",
             expected={"valid": 1, "wen": 1, "beat": "exactly_one_uop"},
             actual={"valid": valid, "wen": wen, "beat": beat})


# ---------------------------------------------------------------------------
# S-PARAM
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-PARAM")
@pytest.mark.asyncio
async def test_s_param_build_identity(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    root = Path(__file__).resolve().parents[1]
    workspace = root.parent
    inv = json.loads((root / "results" / "input_inventory.json").read_text())
    build_files = sorted((root / "results").glob("build-*/build.json"))
    assert build_files, "no build receipt found"
    build = json.loads(build_files[-1].read_text())
    current_hashes = {}
    for rel in inv["rtl"]:
        current_hashes[rel] = hashlib.sha256((workspace / rel).read_bytes()).hexdigest()
    top_key = "IssuePipeVialuVimacVmoveVfcvtVfmac/IssuePipeVialuVimacVmoveVfcvtVfmac.sv"
    actual = {
        "build_ok": bool(build.get("ok")),
        "top": build.get("top"),
        "options_top": build.get("options", {}).get("top"),
        "rtl_defines": build.get("options", {}).get("rtl_defines"),
        "include_dirs": build.get("options", {}).get("include_dirs"),
        "changed_inputs": build.get("changed_inputs"),
        "inputs_match_inventory": build.get("inputs") == inv["rtl"],
        "file_count": len(build.get("inputs", {})),
        "current_rtl_matches_inventory": current_hashes == inv["rtl"],
        "top_sha_matches": build.get("package_files", {}).get(top_key.split("/")[-1]) == inv["rtl"][top_key],
    }
    expected = {
        "build_ok": True,
        "top": inv["dut"],
        "options_top": inv["dut"],
        "rtl_defines": [],
        "include_dirs": [],
        "changed_inputs": [],
        "inputs_match_inventory": True,
        "file_count": len(inv["rtl"]),
        "current_rtl_matches_inventory": True,
        "top_sha_matches": True,
    }
    ut_check("M-PARAM-BUILD", expected=expected, actual=actual)
    env.coverage.sample_param(1)


# ---------------------------------------------------------------------------
# Additional legal operation classes required by CK-EXEC-* and dispatch probes
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-EXEC-ALU")
@pytest.mark.asyncio
async def test_s_exec_alu_logical(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    sew = 2
    a = _pack_lanes([0x0F0F0F0F, 0x12345678, 0xFFFFFFFF, 0x00000000], sew)
    b = _pack_lanes([0x00FF00FF, 0x87654321, 0xAAAA5555, 0x11111111], sew)
    for op_name, opcode in (("and", 0x142), ("or", 0x242), ("xor", 0x342)):
        uop = _alu_uop(opcode, 0, sew)
        snaps = await _run_exec(env, uop, src0=a, src1=b)
        exp_data = model.int_vec_op(a, b, sew, op_name)
        expected = _wb_expected(3, uop.pdest, exp_data)
        actual = _wb_actual(snaps)
        ut_check("M-ALU-ADD", expected=expected, actual=actual)


@pytest.mark.scenario("S-EXEC-FMAC")
@pytest.mark.asyncio
async def test_s_exec_fmac_fmin(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    w = model.fp32_word_bits
    a = _fp32_vec([w(1.0), w(-2.0), w(7.0), w(0.5)])
    b = _fp32_vec([w(0.5), w(3.0), w(-1.0), w(-0.5)])
    exp = model.fp32_pack([
        min(x, y) for x, y in zip(model.fp32_words(a), model.fp32_words(b))
    ])
    uop = _fmac_uop(0x084, 1, 2)
    snaps = await _run_exec(env, uop, src0=a, src1=b)
    expected = _wb_expected(4, uop.pdest, exp, robidx=0x15,
                            with_flags=True, fflags=0)
    actual = _wb_actual(snaps, with_flags=True)
    ut_check("M-FMAC-ADD", expected=expected, actual=actual)


@pytest.mark.scenario("S-EXEC-CVT")
@pytest.mark.asyncio
async def test_s_exec_cvt_fp32_to_int32(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    w = model.fp32_word_bits
    src1 = model.pack_words32([w(1.0), w(-2.0), w(3.0), w(-4.0)])
    exp = model.fp32_vec_to_int32(src1, signed=True)
    uop = _cvt_uop(0x142, 1, 2)
    snaps = await _run_exec(env, uop, src0=0, src1=src1)
    expected = _wb_expected(4, uop.pdest, exp, robidx=0x14,
                            with_flags=True, fflags=0)
    actual = _wb_actual(snaps, with_flags=True)
    ut_check("M-CVT-BASIC", expected=expected, actual=actual)


@pytest.mark.scenario("S-EXEC-FMAC")
@pytest.mark.asyncio
async def test_s_exec_fmac_fflags_special(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    w = model.fp32_word_bits
    # latency 2: 2^-80 * 2^-80 -> underflow to 0 with UF|NX = 0x03
    wtiny = 0x17800000
    uop_mul = _fmac_uop(0x104, 2, 2)
    src0 = _fp32_vec([wtiny] * 4)
    src1 = _fp32_vec([wtiny] * 4)
    snaps = await _run_exec(env, uop_mul, src0=src0, src1=src1)
    cnt, idx, s = _wb(snaps)
    act_flags = field_int(s, "out_robWbNext_bits_fflags") if s else 0
    ut_check("M-FMAC-FFLAGS",
             expected={"count": 1, "index": 5, "fflags": 0x03},
             actual={"count": cnt, "index": idx, "fflags": act_flags})

    # latency 1: lane0 inf + -inf -> NV, other lanes inexact NX -> multi 0x11
    wtiny_add = 0x30800000
    w1 = w(1.0)
    winf = 0x7F800000
    wninf = 0xFF800000
    uop_add = _fmac_uop(0x004, 1, 2)
    src0 = _fp32_vec([wninf, wtiny_add, wtiny_add, wtiny_add])
    src1 = _fp32_vec([winf, w1, w1, w1])
    snaps = await _run_exec(env, uop_add, src0=src0, src1=src1)
    cnt, idx, s = _wb(snaps)
    act_flags = field_int(s, "out_robWbNext_bits_fflags") if s else 0
    ut_check("M-FMAC-FFLAGS",
             expected={"count": 1, "index": 4, "fflags": 0x11},
             actual={"count": cnt, "index": idx, "fflags": act_flags})


@pytest.mark.scenario("S-WRITEBACK-SINGLE")
@pytest.mark.asyncio
async def test_s_writeback_single_channels(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    src0 = 0x11112222333344445555666677778888
    src1 = 0x9999AAAABBBBCCCCDDDDEEEEFFFF0001
    mask64 = (1 << 64) - 1
    cases = [
        dict(name="gp", opcode=0x08,
             kw=dict(gpWen=1, fpWen=0, vpWen=0, v0Wen=0),
             keys=["vp_wen", "gp_wen", "fp_wen", "v0_wen", "gp_data"],
             vals={"vp_wen": 0, "gp_wen": 1, "fp_wen": 0, "v0_wen": 0,
                   "gp_data": src1 & mask64}),
        dict(name="fp", opcode=0x0E,
             kw=dict(gpWen=0, fpWen=1, vpWen=0, v0Wen=0),
             keys=["vp_wen", "gp_wen", "fp_wen", "v0_wen", "fp_data"],
             vals={"vp_wen": 0, "gp_wen": 0, "fp_wen": 1, "v0_wen": 0,
                   "fp_data": model.vmove_fp_data(src0 & mask64, 2)}),
        dict(name="v0", opcode=0x08,
             kw=dict(gpWen=0, fpWen=0, vpWen=0, v0Wen=1, pdestV0=0x07),
             keys=["vp_wen", "gp_wen", "fp_wen", "v0_wen", "v0_pdest", "v0_data"],
             vals={"vp_wen": 0, "gp_wen": 0, "fp_wen": 0, "v0_wen": 1,
                   "v0_pdest": 0x07, "v0_data": 0}),
        dict(name="vp", opcode=0x08,
             kw=dict(gpWen=0, fpWen=0, vpWen=1, v0Wen=0),
             keys=["vp_wen", "gp_wen", "fp_wen", "v0_wen", "vp_data"],
             vals={"vp_wen": 1, "gp_wen": 0, "fp_wen": 0, "v0_wen": 0,
                   "vp_data": src1 & model.MASK128}),
    ]
    for case in cases:
        uop = _move_uop(case["opcode"], 0, 0, **case["kw"])
        snaps = await _run_exec(env, uop, src0=src0, src1=src1)
        full = _full_wb_actual(snaps)
        keys = ["count", "index", "valid", "robIdx_value"] + case["keys"]
        actual = {k: full[k] for k in keys}
        expected = {"count": 1, "index": 3, "valid": 1,
                    "robIdx_value": uop.robIdx_value}
        expected.update(case["vals"])
        ut_check("M-WB-SINGLE", expected=expected, actual=actual)


@pytest.mark.asyncio
async def test_s_dispatch_multi_probe(pipe_vialu_vimac_vmove_vfcvt_vfmac__env):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    uop = IssueUop(
        fuType=(1 << 21) | (1 << 24), opcode=0x004, latency=0,
        vtype_vsew=0, vm=1, vpWen=1, pdest=0x33,
        robIdx_value=0x77, robIdx_flag=0, robIdx_isFormer=1,
        chanelIdx=2, uopIdx=0,
    )
    snaps = await run_steps(env, [uop.to_inputs()], tail=4)
    valid_idx = [i for i, s in enumerate(snaps)
                 if field_int(s, "out_ex0_valid") == 1]
    s = snaps[3]
    actual = {
        "valid_indices": valid_idx,
        "fuType": field_int(s, "out_ex0_bits_ctrl_fuType"),
        "opcode": field_int(s, "out_ex0_bits_ctrl_opcode"),
        "latency": field_int(s, "out_ex0_bits_ctrl_latency"),
        "robIdx_value": field_int(s, "out_ex0_bits_ctrl_robIdx_value"),
    }
    expected = {
        "valid_indices": [3], "fuType": uop.fuType,
        "opcode": uop.opcode, "latency": uop.latency,
        "robIdx_value": uop.robIdx_value,
    }
    # Out-of-domain port-pressure probe (M-DISPATCH-MULTI, status out-of-domain):
    # only the legal passthrough payload is asserted; merged result semantics stay open.
    assert actual == expected


@pytest.mark.scenario("S-EXEC-ALU")
@pytest.mark.asyncio
async def test_s_exec_alu_shift_left(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    sew = 2
    amount = _pack_lanes([1, 2, 1, 3], sew)
    data = _pack_lanes([1, 2, 4, 8], sew)
    uop = _alu_uop(0x062, 0, sew)
    snaps = await _run_exec(env, uop, src0=amount, src1=data)
    exp = model.int_vec_shift_left(data, amount, sew)
    ut_check("M-ALU-ADD",
             expected=_wb_expected(3, uop.pdest, exp),
             actual=_wb_actual(snaps))


@pytest.mark.scenario("S-EXEC-ALU")
@pytest.mark.asyncio
async def test_s_exec_alu_ext_vf2_sew64(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    # vsext.vf2 SEW=64: opcode hi=4 (signed), mid=6 (ext), bits4:2=7 (vf2), sel64
    src1 = (0x7FFFFFFF << 32) | 0x80000001
    uop = _alu_uop(0x4DF, 0, 3)
    snaps = await _run_exec(env, uop, src0=0, src1=src1)
    def sext64(v):
        v &= 0xFFFFFFFF
        return v | ((0xFFFFFFFF << 32) if (v & 0x80000000) else 0)
    exp = (sext64(0x7FFFFFFF) << 64) | sext64(0x80000001)
    ut_check("M-ALU-ADD",
             expected=_wb_expected(3, uop.pdest, exp),
             actual=_wb_actual(snaps))


@pytest.mark.scenario("S-EXEC-MAC")
@pytest.mark.asyncio
async def test_s_exec_mac_widen_sew8(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    sew = 0
    a = _pack_lanes([2], sew)
    b = _pack_lanes([2], sew)
    uop = _mac_uop(0x04, 2, sew, vxsatWen=0)
    snaps = await _run_exec(env, uop, src0=a, src1=b)
    exp = _pack_lanes([4], 1)  # 8 lanes of 16-bit 2*2
    expected = _wb_expected(5, uop.pdest, exp, robidx=0x12,
                            with_flags=True, fflags=0)
    actual = _wb_actual(snaps, with_flags=True)
    ut_check("M-MAC-MUL", expected=expected, actual=actual)


@pytest.mark.scenario("S-EXEC-CVT")
@pytest.mark.asyncio
async def test_s_exec_cvt_widen_fp16_to_fp32(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    src1 = _pack_lanes([0x3C00], 1)  # fp16 1.0 in all 8 lanes
    uop = _cvt_uop(0x120, 1, 2)
    snaps = await _run_exec(env, uop, src0=0, src1=src1)
    exp = model.fp32_pack([1.0] * 4)
    expected = _wb_expected(4, uop.pdest, exp, robidx=0x14,
                            with_flags=True, fflags=0)
    actual = _wb_actual(snaps, with_flags=True)
    ut_check("M-CVT-BASIC", expected=expected, actual=actual)


@pytest.mark.scenario("S-EXEC-CVT")
@pytest.mark.asyncio
async def test_s_exec_cvt_narrow_fp32_to_fp16(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    ones = model.fp32_pack([1.0] * 4)
    uop = _cvt_uop(0x0C0, 1, 1, vpRen_0=1, vpRen_1=1,
                   bypassDelay_0=3, bypassDelay_1=3)
    snaps = await _run_exec(env, uop, src0=ones, src1=ones)
    exp = _pack_lanes([0x3C00], 1)
    expected = _wb_expected(4, uop.pdest, exp, robidx=0x14,
                            with_flags=True, fflags=0)
    actual = _wb_actual(snaps, with_flags=True)
    ut_check("M-CVT-BASIC", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# Replayable randomized tests (seeded from pytest --toffee_ut_seed)
# ---------------------------------------------------------------------------
def _seed_of(request):
    return int(request.config.getoption("toffee_ut_seed"))


@pytest.mark.random
@pytest.mark.scenario("S-EXEC-ALU")
@pytest.mark.asyncio
async def test_random_alu_ops(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check, request):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    rng = random.Random(_seed_of(request) ^ 0xA11)
    opcodes = {"add": 0x0400, "sub": 0x0C00, "and": 0x140, "or": 0x240, "xor": 0x340}
    for _ in range(6):
        sew = rng.randrange(4)
        op = rng.choice(list(opcodes))
        a = rng.getrandbits(128)
        b = rng.getrandbits(128)
        uop = _alu_uop(opcodes[op] | sew, 0, sew)
        snaps = await _run_exec(env, uop, src0=a, src1=b)
        if op == "sub":
            exp = model.int_vec_op(b, a, sew, "sub")
        else:
            exp = model.int_vec_op(a, b, sew, op)
        ut_check("M-ALU-ADD",
                 expected=_wb_expected(3, uop.pdest, exp),
                 actual=_wb_actual(snaps))


@pytest.mark.random
@pytest.mark.scenario("S-EXEC-MAC")
@pytest.mark.asyncio
async def test_random_mac_ops(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check, request):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    rng = random.Random(_seed_of(request) ^ 0xB22)
    for _ in range(4):
        sew = rng.randrange(4)
        a = rng.getrandbits(128)
        b = rng.getrandbits(128)
        if rng.randrange(2) == 0:
            uop = _mac_uop(sew, 2, sew, vxsatWen=0)
            snaps = await _run_exec(env, uop, src0=a, src1=b)
            exp = model.int_vec_op(a, b, sew, "mul")
        else:
            c = rng.getrandbits(128)
            uop = _mac_uop(0x28 | sew, 2, sew, vxsatWen=0,
                           vpRen_2=1, bypassDelay_2=3)
            snaps = await _run_exec(env, uop, src0=a, src1=b, src2=c)
            exp = model.int_vec_op(
                model.int_vec_op(a, b, sew, "mul"), c, sew, "add")
        ut_check("M-MAC-MUL",
                 expected=_wb_expected(5, uop.pdest, exp, robidx=0x12),
                 actual=_wb_actual(snaps))


@pytest.mark.random
@pytest.mark.scenario("S-EXEC-MOVE")
@pytest.mark.asyncio
async def test_random_move_ops(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check, request):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    rng = random.Random(_seed_of(request) ^ 0xC33)
    for _ in range(5):
        sew = rng.randrange(4)
        opcode = rng.choice([0x08, 0x0C, 0x10, 0x14, 0x00, 0x18 | sew])
        src0 = rng.getrandbits(128)
        src1 = rng.getrandbits(128)
        uop = _move_uop(opcode, 0, sew)
        snaps = await _run_exec(env, uop, src0=src0, src1=src1)
        exp = model.vmove_expected(opcode, sew, 1, 0, src0, src1)
        ut_check("M-MOVE-VEC",
                 expected=_wb_expected(3, uop.pdest, exp, robidx=0x13),
                 actual=_wb_actual(snaps))


@pytest.mark.random
@pytest.mark.scenario("S-EXEC-CVT")
@pytest.mark.asyncio
async def test_random_cvt_int2fp(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check, request):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    rng = random.Random(_seed_of(request) ^ 0xD44)
    for _ in range(4):
        lanes = [rng.randint(-(1 << 23), 1 << 23) & 0xFFFFFFFF for _ in range(4)]
        src1 = model.pack_words32(lanes)
        exp, _ = model.int32_vec_to_fp32(src1, signed=True)
        uop = _cvt_uop(0x144, 1, 2)
        snaps = await _run_exec(env, uop, src0=0, src1=src1)
        ut_check("M-CVT-BASIC",
                 expected=_wb_expected(4, uop.pdest, exp, robidx=0x14,
                                       with_flags=True, fflags=0),
                 actual=_wb_actual(snaps, with_flags=True))


@pytest.mark.random
@pytest.mark.scenario("S-EXEC-FMAC")
@pytest.mark.asyncio
async def test_random_fmac_ops(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check, request):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    rng = random.Random(_seed_of(request) ^ 0xE55)
    def rand_vec():
        return _fp32_vec([
            model.fp32_word_bits(rng.randint(-8, 8) / 4.0) for _ in range(4)
        ])
    for _ in range(5):
        a = rand_vec()
        b = rand_vec()
        kind = rng.choice(["add", "sub", "mul", "fma", "min"])
        if kind == "add":
            uop = _fmac_uop(0x004, 1, 2)
            snaps = await _run_exec(env, uop, src0=a, src1=b)
            exp = model.fp32_add(a, b)
            idx = 4
        elif kind == "sub":
            uop = _fmac_uop(0x044, 1, 2)
            snaps = await _run_exec(env, uop, src0=a, src1=b)
            exp = model.fp32_sub(b, a)
            idx = 4
        elif kind == "mul":
            uop = _fmac_uop(0x104, 2, 2)
            snaps = await _run_exec(env, uop, src0=a, src1=b)
            exp = model.fp32_mul(a, b)
            idx = 5
        elif kind == "fma":
            c = rand_vec()
            uop = _fmac_uop(0x004, 3, 2, vpRen_2=1, bypassDelay_2=3)
            snaps = await _run_exec(env, uop, src0=a, src1=b, src2=c)
            exp = model.fp32_fma(a, b, c)
            idx = 6
        else:
            uop = _fmac_uop(0x084, 1, 2)
            snaps = await _run_exec(env, uop, src0=a, src1=b)
            exp = model.fp32_pack([
                min(x, y) for x, y in zip(model.fp32_words(a), model.fp32_words(b))
            ])
            idx = 4
        ut_check("M-FMAC-ADD",
                 expected=_wb_expected(idx, uop.pdest, exp, robidx=0x15,
                                       with_flags=True, fflags=0),
                 actual=_wb_actual(snaps, with_flags=True))


@pytest.mark.random
@pytest.mark.scenario("S-MERGE")
@pytest.mark.asyncio
async def test_random_merge_combos(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check, request):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    rng = random.Random(_seed_of(request) ^ 0xF66)
    for _ in range(5):
        vm = rng.randrange(2)
        vta = rng.randrange(2)
        vma = rng.randrange(2)
        vl = rng.randrange(17)
        a = rng.getrandbits(128)
        b = rng.getrandbits(128)
        old = rng.getrandbits(128)
        uop = _alu_uop(0x0400, 0, 0, vm=vm, vtype_vta=vta,
                       vtype_vma=vma, vpRen_2=1, bypassDelay_2=3)
        snaps = await _run_exec(env, uop, src0=a, src1=b, src2=old, vl=vl)
        vd = model.int_vec_op(a, b, 0, "add")
        mask = 0xFFFF if vm else 0
        end = model.end_bytes_expected(vl, 0, uop_idx=0)
        exp = model.merge_unit_bytes(vd, old, mask, end, vta, vma)
        ut_check("M-MERGE-MASK",
                 expected=_wb_expected(3, uop.pdest, exp),
                 actual=_wb_actual(snaps))


@pytest.mark.random
@pytest.mark.scenario("S-BYPASS")
@pytest.mark.asyncio
async def test_random_bypass_vp(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check, request):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    rng = random.Random(_seed_of(request) ^ 0x1077)
    for _ in range(5):
        delay = rng.randrange(4)
        idx = rng.randrange(8)
        m1 = {i: rng.getrandbits(128) for i in range(7)}
        w0 = {i: rng.getrandbits(128) for i in range(7)}
        w1 = {i: rng.getrandbits(128) for i in range(7)}
        src0_rd = rng.getrandbits(128)
        src1_rd = rng.getrandbits(128)
        uop = _move_uop(0x0C, 0, 0, vpRen_0=1, vpRen_1=0,
                        bypassDelay_0=delay, bypassSource_0_idx=idx)
        step4 = bypass_inputs(vp_m1=m1, vp0=w0, vp1=w1)
        snaps = await _run_exec(env, uop, src0=src0_rd, src1=src1_rd,
                                step4=step4)
        exp = model.bypass_expected(
            "vp", delay, idx, 0, src0_rd, (0,),
            (m1[idx], w0[idx], w1[idx]), 0)
        ut_check("M-BYPASS-VP",
                 expected=_wb_expected(3, uop.pdest, exp, robidx=0x13),
                 actual=_wb_actual(snaps))


@pytest.mark.random
@pytest.mark.scenario("S-WAKEUP")
@pytest.mark.asyncio
async def test_random_wakeup_conditions(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check, request):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    rng = random.Random(_seed_of(request) ^ 0x1188)
    for trial in range(6):
        pdest = rng.randrange(0x80)
        if trial < 3:
            lat = rng.randrange(4)
            uop = IssueUop(fuType=0, latency=lat, vpWen=1, pdest=pdest,
                           robIdx_value=0x60 + trial, robIdx_flag=0,
                           robIdx_isFormer=1, chanelIdx=1, uopIdx=0)
            snaps = await run_steps(env, [uop.to_inputs()], tail=5)
            ut_check("M-WAKE-DELAY",
                     expected={"beats": [(lat, pdest, 0)]},
                     actual={"beats": _wake_beats(snaps)})
        else:
            cause = rng.choice(["vpwen0", "fu23", "fu25", "oor"])
            lat = rng.choice([4, 5, 6, 7]) if cause == "oor" else rng.randrange(4)
            vpWen = 0 if cause == "vpwen0" else 1
            fuType = (1 << 23) if cause == "fu23" else ((1 << 25) if cause == "fu25" else 0)
            uop = IssueUop(fuType=fuType, latency=lat, vpWen=vpWen,
                           pdest=pdest, robIdx_value=0x70 + trial,
                           robIdx_flag=0, robIdx_isFormer=1, chanelIdx=1,
                           uopIdx=0)
            snaps = await run_steps(env, [uop.to_inputs()], tail=5)
            ut_check("M-WAKE-SUPPRESS",
                     expected={"beats": []},
                     actual={"beats": _wake_beats(snaps)})


@pytest.mark.random
@pytest.mark.scenario("S-READ-ADDR")
@pytest.mark.asyncio
async def test_random_read_addr(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check, request):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    rng = random.Random(_seed_of(request) ^ 0x1299)
    for _ in range(4):
        vp = (rng.randrange(2), rng.randrange(2), rng.randrange(2))
        fp = rng.randrange(2)
        v0v = rng.randrange(2)
        vlv = rng.randrange(2)
        uop = IssueUop(
            fuType=0, latency=0, fpRen_0=fp,
            bypassDelay_0=rng.randrange(4),
            vpRen_0=vp[0], vpRen_1=vp[1], vpRen_2=vp[2],
            psrcV0_valid=v0v, psrcV0_bits=rng.randrange(32),
            psrcVl_valid=vlv, psrcVl_bits=rng.randrange(32),
            psrc_0=rng.randrange(256), psrc_1=rng.randrange(256),
            psrc_2=rng.randrange(256),
            robIdx_flag=rng.randrange(2), robIdx_value=rng.randrange(256),
            robIdx_isFormer=rng.randrange(2), chanelIdx=rng.randrange(8),
            uopIdx=rng.randrange(8),
        )
        snap = await env.send_uop(uop)
        fp_r, vp_bits, v0_r, vl_r, addr = model.read_addr_expected(uop, 1)
        ut_check("M-READ-REN",
                 expected={"fp": fp_r, "vp0": vp_bits & 1,
                           "vp1": (vp_bits >> 1) & 1,
                           "vp2": (vp_bits >> 2) & 1,
                           "v0": v0_r, "vl": vl_r},
                 actual=_read_ren_actual(snap))
        meta = {
            "robIdx_flag": uop.robIdx_flag,
            "robIdx_value": uop.robIdx_value,
            "robIdx_isFormer": uop.robIdx_isFormer,
            "chanelIdx": uop.chanelIdx,
        }
        ut_check("M-READ-ADDR",
                 expected={
                     "fp": dict(ren=fp_r, addr=addr["fp0"], **meta),
                     "vp2": dict(ren=(vp_bits >> 2) & 1, addr=addr["vp2"], **meta),
                     "vp1": dict(ren=(vp_bits >> 1) & 1, addr=addr["vp1"], **meta),
                     "vp0": dict(ren=vp_bits & 1, addr=addr["vp0"], **meta),
                     "v0": dict(ren=v0_r, addr=addr["v0"], **meta),
                     "vl": dict(ren=vl_r, addr=addr["vl"], **meta),
                 },
                 actual=_read_addr_actual(snap))


@pytest.mark.random
@pytest.mark.scenario("S-PIPE-STREAM")
@pytest.mark.asyncio
async def test_random_pipe_stream(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check, request):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    rng = random.Random(_seed_of(request) ^ 0x13AA)
    uops = []
    for i in range(6):
        u = IssueUop(
            fuType=0, opcode=rng.randrange(4096),
            robIdx_flag=rng.randrange(2), robIdx_value=rng.randrange(256),
            robIdx_isFormer=rng.randrange(2), chanelIdx=rng.randrange(8),
            uopIdx=rng.randrange(8), pdest=rng.randrange(256),
            gpWen=rng.randrange(2), fpWen=rng.randrange(2),
            vpWen=rng.randrange(2), v0Wen=rng.randrange(2),
            vlWen=rng.randrange(2), pdestV0=rng.randrange(32),
            fflagsWen=rng.randrange(2), vxsatWen=rng.randrange(2),
            latency=rng.randrange(8), vm=rng.randrange(2),
            src12Rev=rng.randrange(2), frm=rng.randrange(8),
            bypassDelay_0=rng.randrange(4), bypassDelay_1=rng.randrange(4),
            bypassDelay_2=rng.randrange(4),
            bypassSource_0_idx=rng.randrange(16),
            bypassSource_1_idx=rng.randrange(16),
            bypassSource_2_idx=rng.randrange(16),
            vtype_illegal=rng.randrange(2), vtype_vma=rng.randrange(2),
            vtype_vta=rng.randrange(2), vtype_vsew=rng.randrange(4),
            vtype_vlmul=rng.randrange(8), imm=rng.randrange(32),
            immType=rng.choice([0, 8, 9, 15]),
        )
        uops.append(u)
    snaps = await run_steps(env, [u.to_inputs() for u in uops], tail=4)
    actual_indices = [i for i, s in enumerate(snaps)
                      if field_int(s, "out_ex0_valid") == 1]
    ut_check("M-PIPE-STREAM",
             expected={"valid_indices": list(range(3, 9))},
             actual={"valid_indices": actual_indices})
    for i, u in enumerate(uops):
        imm128 = model.imm_extend(u.imm, u.immType, u.vtype_vsew)
        exp = _ex0_payload_expected(u, imm128, vl=0)
        act = _ex0_payload_actual(snaps[3 + i])
        ut_check("M-PIPE-STREAM", expected=exp, actual=act)


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH-YOUNGER")
@pytest.mark.asyncio
async def test_random_flush_matches(pipe_vialu_vimac_vmove_vfcvt_vfmac__env, ut_check, request):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    rng = random.Random(_seed_of(request) ^ 0x14BB)
    sew = 0
    a = _pack_lanes([1, 2, 3, 4], sew)
    b = _pack_lanes([10, 20, 30, 40], sew)
    exp_add = model.int_vec_op(a, b, sew, "add")
    for trial in range(5):
        uf = rng.randrange(2)
        uv = rng.randrange(16)
        ufm = rng.randrange(2)
        ff = rng.randrange(2)
        fv = rng.randrange(16)
        ffm = rng.randrange(2)
        level = rng.randrange(2)
        stage = rng.choice(["is0", "is1", "is2", "ex0"])
        # ex0-stage flush only cancels a latency-1 result before its ex_1 writeback;
        # latency-0 results already appear in the ex0 observation window.
        lat = 1 if stage == "ex0" else 0
        opcode = (0x0620 | sew) if lat == 1 else (0x0400 | sew)
        uop = _alu_uop(opcode, lat, sew,
                       robIdx_flag=uf, robIdx_value=uv,
                       robIdx_isFormer=ufm)
        fo = _flush_ov(ff, fv, ffm, level)
        steps = [uop.to_inputs(), {}, is2_inputs(src0=a, src1=b, vl=16), {}]
        if stage == "is0":
            steps[1] = fo
        elif stage == "is1":
            steps[2].update(fo)
        elif stage == "is2":
            steps[3] = fo
        else:
            steps.append(fo)
        snaps = await run_steps(env, steps, tail=5)
        canceled = model.flush_cancel_expected(uf, uv, ufm, ff, fv, ffm, level)
        if canceled:
            cnt, idx, s = _wb(snaps)
            ex_cnt, ex_idx, _ = _ex0(snaps)
            ut_check("M-FLUSH-CANCEL",
                     expected={"wb_count": 0,
                               "ex0_count": 1 if stage == "ex0" else 0},
                     actual={"wb_count": cnt, "ex0_count": ex_cnt})
        else:
            data_exp = (model.saturating_add(a, b, sew, signed=True)[0]
                        if lat == 1 else exp_add)
            expected = _wb_expected(3 + lat, uop.pdest, data_exp, robidx=uv)
            ut_check("M-FLUSH-KEEP",
                     expected=expected, actual=_wb_actual(snaps))
