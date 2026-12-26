"""Reference model self-checks with exact answers and wrong-algorithm controls."""

import pytest
from toffee import Scoreboard, ScoreboardMismatch


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_imm_extend_known_answers(pipe_vialu_vimac_vmove_vfcvt_vfmac__model):
    # signed 8-bit: imm5=0x1F -> 0xFF repeated 16 times
    model = pipe_vialu_vimac_vmove_vfcvt_vfmac__model
    assert model.imm_extend(0x1F, 8, 0) == int("ff" * 16, 16)
    # zero-extend 8-bit: imm5=0x1F -> 0x1F repeated
    assert model.imm_extend(0x1F, 9, 0) == int("1f" * 16, 16)
    # signed 16-bit: imm5=0x1E -> 0xFFFE repeated 8 times
    assert model.imm_extend(0x1E, 8, 1) == int("fffe" * 8, 16)
    # zero 32-bit: 0x05 repeated 4 times
    assert model.imm_extend(0x05, 9, 2) == ((1 << 128) - 1) // ((1 << 32) - 1) * 0x05
    # 64-bit one element each
    assert model.imm_extend(0x10, 8, 3) == (0xFFFFFFFFFFFFFFF0 << 64) | 0xFFFFFFFFFFFFFFF0
    # unmatched immType is all-zero
    assert model.imm_extend(0x1F, 0, 0) == 0
    assert model.imm_extend(0x1F, 8, 4) == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_imm_extend_sign_control_rejects_wrong_extension(pipe_vialu_vimac_vmove_vfcvt_vfmac__model):
    model = pipe_vialu_vimac_vmove_vfcvt_vfmac__model
    correct = model.imm_extend(0x10, 8, 0)  # 0xF0 each byte
    wrong_zero = model.imm_extend(0x10, 9, 0)  # 0x10 each byte
    assert correct != wrong_zero
    Scoreboard("model_positive").check(expected=int("f0" * 16, 16), actual=correct)
    with pytest.raises(ScoreboardMismatch):
        Scoreboard("model_negative").check(expected=int("f0" * 16, 16), actual=wrong_zero)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_response_bypass_merge_and_fp_known_answers(pipe_vialu_vimac_vmove_vfcvt_vfmac__model):
    model = pipe_vialu_vimac_vmove_vfcvt_vfmac__model
    assert model.response_expected(1, 1, 1, 1, 1, 1) == (1, 0, 1, 1)
    assert model.response_expected(1, 1, 0, 0, 1, 0) == (0, 0, 0, 0)

    # bypass: vp delay 0/1/2 selects wb entries; delay 3 selects direct; none uses direct
    wb = (0x1111, 0x2222, 0x3333)
    assert model.bypass_expected("vp", 0, 0, 0, 0xAAAA, (0,), wb, 0) == 0x1111
    assert model.bypass_expected("vp", 2, 0, 0, 0xAAAA, (0,), wb, 0) == 0x3333
    assert model.bypass_expected("vp", 3, 0, 0, 0xAAAA, (0,), wb, 0) == 0xAAAA
    assert model.bypass_expected("none", 0, 0, 0, 0xAAAA, (0,), wb, 0) == 0xAAAA
    # fp broadcast: delay==1 picks fpWb[src] broadcast per sew=1 (16-bit)
    fpw = (0x0000000000001234,)
    assert model.bypass_expected("fp", 1, 0, 1, 0, fpw, wb, 0) == int("1234" * 8, 16)
    assert model.bypass_expected("fp", 2, 0, 0, 0, fpw, wb, 0x55) == int("55" * 16, 16)

    # merge bytes: low 2 active, old bytes elsewhere; tail agnostic FF variant
    vd = 0x112233445566778899AABBCCDDEEFF00
    old = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF
    assert model.merge_bytes(vd, old, 0x0003, 0, 0) == (old & ~0xFFFF) | (vd & 0xFFFF)
    assert model.merge_bytes(vd, old, 0x0003, 1, 0) == (int("ff" * 14, 16) << 16) | (vd & 0xFFFF)

    # element logical operations and multiply
    a = int("0f0f0f0f", 16) * ((1 << 96) + 1)
    b = int("00ff00ff", 16) * ((1 << 96) + 1)
    assert model.elem_apply(a, b, 2, "and") == int("000f000f", 16) * ((1 << 96) + 1)
    two_repeat = 2 * ((1 << 96) + (1 << 64) + (1 << 32) + 1)
    three_repeat = 3 * ((1 << 96) + (1 << 64) + (1 << 32) + 1)
    six_repeat = 6 * ((1 << 96) + (1 << 64) + (1 << 32) + 1)
    assert model.elem_apply(two_repeat, three_repeat, 2, "mul") == six_repeat

    # VMove group 2 returns vs2; group 6 sign extends low element
    vs1 = 0x11112222333344445555666677778888
    vs2 = 0x0102030405060708090A0B0C0D0E0F10
    assert model.vmove_expected(0x08, 2, 1, 0, vs1, vs2) == vs2
    assert model.vmove_expected(0x18 | 1, 1, 1, 0, vs1, vs2) == 0x0000000000000F10
    assert model.vmove_expected(0x18 | 0, 0, 1, 0, vs1, 0x80) == 0xFFFFFFFFFFFFFF80

    # FP32 add 1.0 + 2.0 = 3.0 in each lane, and sub 5.0 - 1.5 = 3.5
    one = model.fp32_pack([1.0] * 4)
    two = model.fp32_pack([2.0] * 4)
    assert model.fp32_add(one, two) == model.fp32_pack([3.0] * 4)
    five = model.fp32_pack([5.0] * 4)
    onefive = model.fp32_pack([1.5] * 4)
    assert model.fp32_sub(five, onefive) == model.fp32_pack([3.5] * 4)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_wakeup_known_answers_and_collision_visibility(pipe_vialu_vimac_vmove_vfcvt_vfmac__model):
    model = pipe_vialu_vimac_vmove_vfcvt_vfmac__model
    futype = 0
    levels = [
        (1, 1, futype, 0, 0x11),
        (1, 1, futype, 1, 0x22),
        (1, 1, futype, 2, 0x33),
        (1, 1, futype, 3, 0x44),
    ]
    wen, hits, delay = model.wakeup_expected(levels, None)
    assert (wen, hits, delay) == (1, [0x11, 0x22, 0x33, 0x44], 0)
    assert ((futype >> 23) & 1) == 0
    suppress_levels = [(1, 1, 1 << 23, 0, 0x55), (0, 1, futype, 1, 0x66)]
    assert model.wakeup_expected(suppress_levels, None)[0] == 0
