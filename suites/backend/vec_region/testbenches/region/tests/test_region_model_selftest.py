"""Known-answer and distinguishing-control self-checks for the reference model."""

from __future__ import annotations

import pytest

MASK128 = (1 << 128) - 1


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_imm_pattern_known_answers_and_sign_distinction(region__reference_model):
    reference_model = region__reference_model
    model = reference_model
    assert model.imm_pattern(0x15, 9, 0) == int("15" * 16, 16)
    assert model.imm_pattern(0x1F, 8, 0) == MASK128
    assert model.imm_pattern(0x1F, 9, 0) == int("1f" * 16, 16)
    assert model.imm_pattern(0x05, 9, 2) == 0x00000005000000050000000500000005
    assert model.imm_pattern(0x1F, 8, 2) == 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF
    assert model.imm_pattern(0x1F, 8, 2) != model.imm_pattern(0x1F, 9, 2)
    with pytest.raises(ValueError):
        model.imm_pattern(0x20, 9, 0)
    with pytest.raises(ValueError):
        model.imm_pattern(1, 7, 0)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_alu_and_xor_known_answers_and_distinguishing_control(region__reference_model):
    reference_model = region__reference_model
    model = reference_model
    a = 0xF0F0F0F0F0F0F0F0F0F0F0F0F0F0F0F0
    b = 0x0F0F0F0F0F0F0F0F0F0F0F0F0F0F0F0F
    assert model.alu_and(a, b) == 0
    assert model.alu_xor(a, b) == MASK128
    assert model.alu_and(a, a) == a
    assert model.alu_xor(a, a) == 0
    assert model.alu_and(a, b) != model.alu_xor(a, b)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_mac_u8_known_answers_and_width_control(region__reference_model):
    reference_model = region__reference_model
    model = reference_model
    assert model.mac_u8(model.imm_pattern(3, 9, 0), model.imm_pattern(3, 9, 0)) == int("09" * 16, 16)
    # 0x10 * 0x10 = 0x100; the low 8 bits of each lane are zero.
    assert model.mac_u8(model.imm_pattern(0x10, 9, 0), model.imm_pattern(0x10, 9, 0)) == 0
    assert model.mac_u8(model.imm_pattern(0x0F, 9, 0), model.imm_pattern(0x0F, 9, 0)) == int("e1" * 16, 16)
    wrong_full_product = 0x100
    assert wrong_full_product != model.mac_u8(0x10, 0x10)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_cvt_i32_to_f32_known_answers_and_signed_control(region__reference_model):
    reference_model = region__reference_model
    model = reference_model
    vec = (5 << 96) | (16 << 64) | ((-1 & 0xFFFFFFFF) << 32) | 0
    actual = model.cvt_i32_to_f32(vec)
    assert actual == 0x40A0000041800000BF80000000000000
    # Unsigned interpretation of -1 would give 4F800000, not BF800000.
    assert (actual >> 32) & 0xFFFFFFFF == 0xBF800000
    assert (actual >> 32) & 0xFFFFFFFF != 0x4F800000


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_div_u32_known_answers_and_unsigned_control(region__reference_model):
    reference_model = region__reference_model
    model = reference_model
    dividend = (0xFFFFFFFF << 96) | (100 << 64) | (5 << 32) | 0
    divisor = (2 << 96) | (7 << 64) | (5 << 32) | 1
    assert model.div_u32(dividend, divisor) == 0x7FFFFFFF0000000E0000000100000000
    assert model.div_u32_remainder(dividend, divisor) == 0x00000001000000020000000000000000
    # Signed interpretation of 0xFFFFFFFF / 2 would be 0, not 0x7FFFFFFF.
    assert ((model.div_u32(dividend, divisor) >> 96) & 0xFFFFFFFF) != 0
    with pytest.raises(ValueError):
        model.div_u32(1, 0)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_vstd_payload_and_data_class_known_answers(region__reference_model):
    reference_model = region__reference_model
    model = reference_model
    value = 0x112233445566778899AABBCCDDEEFF00
    assert model.vstd_expected_payload(value) == value
    assert model.data_class(0) == 0
    assert model.data_class(MASK128) == 1
    assert model.data_class(value) == 2
    assert model.data_class(value ^ 1) == 2
