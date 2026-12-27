"""Functional scenarios for the real ExuBlock RTL."""

from __future__ import annotations

import pytest

from suites.backend.int_region.testbenches.exu_block.transactions import ChannelRequest


ALU_FU = 1 << 6
BJU_FU = 1 << 2
DIV_FU = 1 << 8
MUL_FU = 1 << 7
I2F_FU = 1 << 3
BKU_FU = 1 << 10
VSET_FU = 1 << 19

ALU_ADD = 0b010_0010
BEQ = 0b000_000
DIVU = 0b10010
MUL = 0b00000
I2F_ZERO = 0b1100_0000
CLZ = 0b001_000
VSETVL_AVL_REG = 0b00100
VSETVL_KEEP = 0b00110
READVL = 0b10010
MASK64 = (1 << 64) - 1


def _response_value(response, key: str) -> int:
    return response.get(key)


@pytest.mark.api
@pytest.mark.scenario("SC-BJU")
async def test_bju_taken_and_mispredict(exu_block_env, exu_block_check):
    env = exu_block_env
    ut_check = exu_block_check
    base = {
        "bits_data_pc": 0x1000,
        "bits_data_imm": 0x20,
        "bits_data_nextPcOffset": 0,
        "bits_ctrl_predictInfo_predTaken": 0,
        "bits_ctrl_predictInfo_target": 0,
        "bits_ctrl_ftqIdx_flag": 0,
        "bits_ctrl_ftqIdx_value": 0x11,
        "bits_ctrl_ftqOffset": 3,
    }
    req1 = ChannelRequest(
        channel="0_1",
        fu_type=BJU_FU,
        op_type=BEQ,
        src0=5,
        src1=5,
        rob_value=0x22,
        extra=base,
    )
    resp1 = await env.execute(req1, timeout_cycles=8)
    env.sample_event("bju", "taken")
    env.sample_event("bju", "mispredict")
    actual1 = {
        "toRob_valid": resp1.to_rob_valid,
        "redirect_valid": resp1.redirect_valid,
        "taken": resp1.redirect_taken,
        "mispredict": resp1.redirect_mispredict,
        "target": resp1.redirect_target,
        "resolve_valid": resp1.resolve_valid,
        "resolve_taken": resp1.resolve_taken,
        "resolve_mispredict": resp1.resolve_mispredict,
        "resolve_target": resp1.resolve_target,
    }
    expected1 = {
        "toRob_valid": 1,
        "redirect_valid": 1,
        "taken": 1,
        "mispredict": 1,
        "target": 0x1020,
        "resolve_valid": 1,
        "resolve_taken": 1,
        "resolve_mispredict": 1,
        "resolve_target": 0x1020 >> 1,
    }
    ut_check("M-BJU-MISPREDICT", expected=expected1, actual=actual1)

    predicted = dict(base)
    predicted["bits_ctrl_predictInfo_predTaken"] = 1
    predicted["bits_ctrl_predictInfo_target"] = 0x1020
    req2 = ChannelRequest(
        channel="0_1",
        fu_type=BJU_FU,
        op_type=BEQ,
        src0=5,
        src1=5,
        rob_value=0x23,
        extra=predicted,
    )
    resp2 = await env.execute(req2, timeout_cycles=8)
    env.sample_event("bju", "taken")
    actual2 = {
        "toRob_valid": resp2.to_rob_valid,
        "redirect_valid": resp2.redirect_valid,
        "taken": resp2.redirect_taken,
        "mispredict": resp2.redirect_mispredict,
        "target": resp2.redirect_target,
        "resolve_valid": resp2.resolve_valid,
        "resolve_taken": resp2.resolve_taken,
        "resolve_mispredict": resp2.resolve_mispredict,
        "resolve_target": resp2.resolve_target,
    }
    expected2 = {
        "toRob_valid": 1,
        "redirect_valid": 0,
        "taken": 1,
        "mispredict": 0,
        "target": 0x1020,
        "resolve_valid": 1,
        "resolve_taken": 1,
        "resolve_mispredict": 0,
        "resolve_target": 0x1020 >> 1,
    }
    ut_check("M-BJU-TAKEN", expected=expected2, actual=actual2)


@pytest.mark.api
@pytest.mark.scenario("SC-DIV")
async def test_divu_completion(exu_block_env, exu_block_check):
    env = exu_block_env
    ut_check = exu_block_check
    req = ChannelRequest(
        channel="1_0",
        fu_type=DIV_FU,
        op_type=DIVU,
        src0=1000,
        src1=7,
        rob_value=0x31,
        pdest=0x51,
    )
    resp = await env.execute(req, timeout_cycles=256)
    env.sample_event("div", "divu")
    actual = {
        "valid": resp.valid,
        "toIntRf_valid": resp.to_int_rf_valid,
        "result": resp.result,
        "pdest": resp.pdest,
        "rob_value": resp.rob_value,
    }
    expected = {
        "valid": 1,
        "toIntRf_valid": 1,
        "result": 1000 // 7,
        "pdest": 0x51,
        "rob_value": 0x31,
    }
    ut_check("M-DIV-U32", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-MUL")
async def test_mul_low_on_both_channels(exu_block_env, exu_block_check):
    env = exu_block_env
    ut_check = exu_block_check
    a0, b0 = 0x123456789ABCDEF0, 0x10
    a1, b1 = 0x8000000000000000, 3
    req0 = ChannelRequest(
        channel="4_0", fu_type=MUL_FU, op_type=MUL, src0=a0, src1=b0,
        rob_value=0x41, pdest=0x61,
    )
    req1 = ChannelRequest(
        channel="5_0", fu_type=MUL_FU, op_type=MUL, src0=a1, src1=b1,
        rob_value=0x42, pdest=0x62,
    )
    resp0 = await env.execute(req0, timeout_cycles=64)
    env.sample_event("mul", "alu4")
    resp1 = await env.execute(req1, timeout_cycles=64)
    env.sample_event("mul", "alu5")
    actual = {
        "alu4_result": resp0.result,
        "alu4_pdest": resp0.pdest,
        "alu4_rob": resp0.rob_value,
        "alu5_result": resp1.result,
        "alu5_pdest": resp1.pdest,
        "alu5_rob": resp1.rob_value,
    }
    expected = {
        "alu4_result": (a0 * b0) & MASK64,
        "alu4_pdest": 0x61,
        "alu4_rob": 0x41,
        "alu5_result": (a1 * b1) & MASK64,
        "alu5_pdest": 0x62,
        "alu5_rob": 0x42,
    }
    ut_check("M-MUL-LOW", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-I2F")
async def test_i2f_zero_conversion(exu_block_env, exu_block_check):
    env = exu_block_env
    ut_check = exu_block_check
    req = ChannelRequest(
        channel="2_0",
        fu_type=I2F_FU,
        op_type=I2F_ZERO,
        src0=0,
        src1=0,
        rob_value=0x51,
        pdest=0x71,
        extra={
            "bits_ctrl_fpWen": 1,
            "bits_ctrl_fflagsWen": 1,
            "bits_ctrl_frm": 0,
            "bits_data_imm": 0,
        },
    )
    resp = await env.execute(req, timeout_cycles=64)
    env.sample_event("i2f", "zero")
    actual = {
        "valid": resp.valid,
        "toFpRf_valid": resp.to_fp_rf_valid,
        "toFpRf_bits": resp.to_fp_rf_bits,
        "fflags": resp.fflags,
        "fflagsWen": resp.fflags_wen,
        "pdest": resp.pdest,
        "rob_value": resp.rob_value,
    }
    expected = {
        "valid": 1,
        "toFpRf_valid": 1,
        "toFpRf_bits": 0xFFFFFFFFFFFF0000,
        "fflags": 0,
        "fflagsWen": 1,
        "pdest": 0x71,
        "rob_value": 0x51,
    }
    ut_check("M-I2F-ZERO", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-BKU")
async def test_bku_clz(exu_block_env, exu_block_check):
    env = exu_block_env
    ut_check = exu_block_check
    req = ChannelRequest(
        channel="3_0",
        fu_type=BKU_FU,
        op_type=CLZ,
        src0=0x0001000000000000,
        src1=0,
        rob_value=0x61,
        pdest=0x81,
    )
    resp = await env.execute(req, timeout_cycles=64)
    env.sample_event("bku", "clz")
    actual = {
        "valid": resp.valid,
        "toIntRf_valid": resp.to_int_rf_valid,
        "result": resp.result,
        "pdest": resp.pdest,
        "rob_value": resp.rob_value,
    }
    expected = {
        "valid": 1,
        "toIntRf_valid": 1,
        "result": 15,
        "pdest": 0x81,
        "rob_value": 0x61,
    }
    ut_check("M-BKU-CLZ", expected=expected, actual=actual)


async def _vset_transaction(env, *, avl: int, vtype: int, rob: int):
    req = ChannelRequest(
        channel="3_0",
        fu_type=VSET_FU,
        op_type=VSETVL_AVL_REG,
        src0=avl,
        src1=vtype,
        rob_value=rob,
        pdest=0x91,
        extra={
            "bits_ctrl_vlWen": 1,
            "bits_toRF_pdestVl": 0x12,
        },
    )
    return await env.execute(req, timeout_cycles=16)


def _vset_view(response) -> dict[str, int]:
    return {
        "valid": response.valid,
        "vl": response.result,
        "vl_valid": response.to_int_rf_valid,
        "vl_rf": response.vl_rf,
        "vl_rf_valid": response.vl_rf_valid,
        "pdest": response.pdest,
        "pdestVl": response.pdest_vl,
        "vtype_valid": response.vtype_valid,
        "illegal": response.illegal,
        "vma": response.vma,
        "vta": response.vta,
        "vsew": response.vsew,
        "vlmul": response.vlmul,
    }


@pytest.mark.api
@pytest.mark.scenario("SC-VSET-LEGAL")
async def test_vset_legal_and_illegal(exu_block_env, exu_block_check):
    env = exu_block_env
    ut_check = exu_block_check
    e32_m1 = 0b010_000
    for matrix_id, avl, event in (
        ("M-VSET-AVL-LT", 3, "avl_lt"),
        ("M-VSET-AVL-EQ", 4, "avl_eq"),
        ("M-VSET-AVL-GT", 5, "avl_gt"),
    ):
        response = await _vset_transaction(env, avl=avl, vtype=e32_m1, rob=0x70 + avl)
        env.sample_event("vset", event)
        actual = _vset_view(response)
        vl = avl if avl <= 4 else 4
        expected = {
            "valid": 1,
            "vl": vl,
            "vl_valid": 1,
            "vl_rf": vl,
            "vl_rf_valid": 1,
            "pdest": 0x91,
            "pdestVl": 0x12,
            "vtype_valid": 1,
            "illegal": 0,
            "vma": 0,
            "vta": 0,
            "vsew": 2,
            "vlmul": 0,
        }
        ut_check(matrix_id, expected=expected, actual=actual)

    illegal = await _vset_transaction(env, avl=3, vtype=0b111_000, rob=0x7A)
    env.sample_event("vset", "illegal")
    actual = _vset_view(illegal)
    expected = {
        "valid": 1,
        "vl": 0,
        "vl_valid": 1,
        "vl_rf": 0,
        "vl_rf_valid": 1,
        "pdest": 0x91,
        "pdestVl": 0x12,
        "vtype_valid": 1,
        "illegal": 1,
        "vma": 0,
        "vta": 0,
        "vsew": 0,
        "vlmul": 0,
    }
    ut_check("M-VSET-ILLEGAL", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-VSET-PRESERVE")
async def test_vset_preserve_default_old_config(exu_block_env, exu_block_check):
    env = exu_block_env
    ut_check = exu_block_check
    req = ChannelRequest(
        channel="3_0",
        fu_type=VSET_FU,
        op_type=VSETVL_KEEP,
        src0=0,
        src1=0,
        rob_value=0x7B,
        pdest=0x92,
        extra={
            "bits_ctrl_vlWen": 1,
            "bits_toRF_pdestVl": 0x13,
            "bits_data_vl": 1,
        },
    )
    response = await env.execute(req, timeout_cycles=16)
    env.sample_event("vset", "preserve_default")
    actual = _vset_view(response)
    expected = {
        "valid": 1,
        "vl": 1,
        "vl_valid": 1,
        "vl_rf": 1,
        "vl_rf_valid": 1,
        "pdest": 0x92,
        "pdestVl": 0x13,
        "vtype_valid": 1,
        "illegal": 0,
        "vma": 0,
        "vta": 0,
        "vsew": 0,
        "vlmul": 0,
    }
    ut_check("M-VSET-PRESERVE-DEFAULT", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-VSET-READVL")
async def test_vset_readvl(exu_block_env, exu_block_check):
    env = exu_block_env
    ut_check = exu_block_check
    req = ChannelRequest(
        channel="3_0",
        fu_type=VSET_FU,
        op_type=READVL,
        src0=0,
        src1=0,
        rob_value=0x7C,
        pdest=0x93,
        rf_wen=1,
        extra={
            "bits_ctrl_vlWen": 0,
            "bits_toRF_pdestVl": 0x14,
            "bits_data_vl": 0x2A,
        },
    )
    response = await env.execute(req, timeout_cycles=16)
    env.sample_event("vset", "readvl")
    actual = _vset_view(response)
    expected = {
        "valid": 1,
        "vl": 0x2A,
        "vl_valid": 1,
        "vl_rf": 0x2A,
        "vl_rf_valid": 0,
        "pdest": 0x93,
        "pdestVl": 0x14,
        "vtype_valid": 0,
        "illegal": 0,
        "vma": 0,
        "vta": 0,
        "vsew": 0,
        "vlmul": 0,
    }
    ut_check("M-VSET-READVL", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-FLUSH")
async def test_div_flush_cancel(exu_block_env, exu_block_check):
    env = exu_block_env
    ut_check = exu_block_check
    fields = ChannelRequest(
        channel="1_0",
        fu_type=DIV_FU,
        op_type=DIVU,
        src0=1000,
        src1=7,
        rob_value=0x55,
        pdest=0x45,
    ).to_fields()
    initial = await env.offer("1_0", fields, timeout_cycles=32)
    await env.drive_flush(rob_value=0x55, level=1, rob_flag=0, is_former=0)
    await env.advance(1)
    env.clear_inputs()
    unexpected = await env.observe_quiet(cycles=128)

    follow = ChannelRequest(
        channel="1_0",
        fu_type=DIV_FU,
        op_type=DIVU,
        src0=1000,
        src1=7,
        rob_value=0x56,
        pdest=0x46,
    )
    response = await env.execute(follow, timeout_cycles=256)
    env.sample_event("control", "flush_cancel")
    actual = {
        "cancelled_responses": len(unexpected),
        "followup_result": response.result,
        "followup_pdest": response.pdest,
        "followup_rob": response.rob_value,
    }
    expected = {
        "cancelled_responses": 0,
        "followup_result": 1000 // 7,
        "followup_pdest": 0x46,
        "followup_rob": 0x56,
    }
    ut_check("M-FLUSH-CANCEL", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-CROSS")
async def test_i2f_wakeup_and_control(exu_block_env, exu_block_check):
    env = exu_block_env
    ut_check = exu_block_check
    base = {
        "fu_type": I2F_FU,
        "op_type": I2F_ZERO,
        "src0": 0,
        "src1": 0,
        "pdest": 0x74,
        "extra": {
            "bits_ctrl_fpWen": 1,
            "bits_ctrl_fflagsWen": 1,
            "bits_ctrl_frm": 0,
            "bits_data_imm": 0,
        },
    }
    req1 = ChannelRequest(channel="2_0", rob_value=0x54, **base)
    fields1 = req1.to_fields()
    snap1 = await env.offer("2_0", fields1, timeout_cycles=64)
    wakeup1 = env.cross_i2f_wakeup(snap1)
    await env.wait_response("2_0", timeout_cycles=64, initial=snap1)
    env.sample_event("control", "cross_wakeup")

    no_fp = dict(base)
    no_fp["extra"] = dict(base["extra"])
    no_fp["extra"]["bits_ctrl_fpWen"] = 0
    req2 = ChannelRequest(channel="2_0", rob_value=0x57, **no_fp)
    snap2 = await env.offer("2_0", req2.to_fields(), timeout_cycles=64)
    wakeup2 = env.cross_i2f_wakeup(snap2)["valid"]
    await env.wait_response("2_0", timeout_cycles=64, initial=snap2)
    env.sample_event("control", "cross_no_wakeup")

    actual = {
        "wakeup_valid": wakeup1["valid"],
        "wakeup_fpWen": wakeup1["fpWen"],
        "wakeup_pdest": wakeup1["pdest"],
        "control_wakeup": wakeup2,
    }
    expected = {
        "wakeup_valid": 1,
        "wakeup_fpWen": 1,
        "wakeup_pdest": 0x74,
        "control_wakeup": 0,
    }
    ut_check("M-CROSS-WAKEUP", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-RESET-HANDSHAKE")
async def test_reset_and_ready_handshake(exu_block_env, exu_block_check):
    env = exu_block_env
    ut_check = exu_block_check
    old = ChannelRequest(
        channel="1_0",
        fu_type=DIV_FU,
        op_type=DIVU,
        src0=1000,
        src1=7,
        rob_value=0x66,
        pdest=0x56,
    )
    await env.offer("1_0", old.to_fields(), timeout_cycles=32)
    await env.reset(cycles=2)
    unexpected = await env.observe_quiet(cycles=5)
    env.sample_event("control", "reset_quiet")

    alu = ChannelRequest(
        channel="0_0",
        fu_type=ALU_FU,
        op_type=ALU_ADD,
        src0=0x123456789ABCDEF0,
        src1=0x0000000011111111,
        rob_value=0x67,
        pdest=0x57,
    )
    alu_resp = await env.execute(alu, timeout_cycles=8)
    env.sample_event("control", "ready_accept")
    div = ChannelRequest(
        channel="1_0",
        fu_type=DIV_FU,
        op_type=DIVU,
        src0=1000,
        src1=7,
        rob_value=0x68,
        pdest=0x58,
    )
    div_resp = await env.execute(div, timeout_cycles=256)

    actual_reset = {"old_responses": len(unexpected)}
    ut_check("M-RESET-NO-RESIDUAL", expected={"old_responses": 0}, actual=actual_reset)

    actual_handshake = {
        "alu_result": alu_resp.result,
        "alu_rob": alu_resp.rob_value,
        "div_result": div_resp.result,
        "div_rob": div_resp.rob_value,
    }
    expected_handshake = {
        "alu_result": (0x123456789ABCDEF0 + 0x11111111) & MASK64,
        "alu_rob": 0x67,
        "div_result": 1000 // 7,
        "div_rob": 0x68,
    }
    ut_check("M-HANDSHAKE-READY", expected=expected_handshake, actual=actual_handshake)
