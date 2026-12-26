
import pytest


@pytest.mark.api
@pytest.mark.scenario("S-DATA-XOR")
@pytest.mark.asyncio
async def test_basic_data_xor(uca_dcache_ecc_correct_env):
    await uca_dcache_ecc_correct_env.reset()
    tag_widths, data_widths = uca_dcache_ecc_correct_env.port_widths()
    assert tag_widths == (36,) * 4
    assert data_widths == (16,) * 32
    data = [(0x1234 + i * 0x1111) & 0xFFFF for i in range(32)]
    patterns = {
        "zero": ("M-DATA-ZERO", [0] * 32),
        "all_ones": ("M-DATA-ALLONES", [0xFFFF] * 32),
        "single_bit_lsb": ("M-DATA-BOUNDARY", [1] * 32),
        "single_bit_msb": ("M-DATA-BOUNDARY", [1 << 15] * 32),
        "alternating": (
            "M-DATA-ALL-LANES",
            [0x5555 if i % 2 == 0 else 0xAAAA for i in range(32)],
        ),
        "half": ("M-DATA-ALL-LANES", [0xFF] * 32),
        "random_other": (
            "M-DATA-ALL-LANES",
            [(0x0101 * (i + 1)) & 0xFFFF for i in range(32)],
        ),
    }
    controls = (
        (0, 0, "M-DATA-CTRL-INDEPENDENT"),
        (0, 1, "M-DATA-CTRL-INDEPENDENT"),
        (1, 0, "M-DATA-CTRL-INDEPENDENT"),
    )
    for _, (base_id, masks) in patterns.items():
        for reset, tag_enable, control_id in controls:
            matrix_id = (
                base_id
                if reset == 0 and tag_enable == 0
                else control_id
            )
            await uca_dcache_ecc_correct_env.check_data_xor(
                matrix_id, data, masks, reset=reset, tag_enable=tag_enable
            )


@pytest.mark.api
@pytest.mark.scenario("S-TAG-CAPTURE")
@pytest.mark.asyncio
async def test_basic_tag_capture(uca_dcache_ecc_correct_env):
    await uca_dcache_ecc_correct_env.reset()
    tags = [0x123456789 + i for i in range(4)]
    masks = [0x1, 1 << 35, int("01" * 18, 2), 0xFFFFF]
    await uca_dcache_ecc_correct_env.check_tag_capture(
        "M-TAG-CAPTURE", tags, masks, phase="first_capture"
    )
    new_tags = [0x0F0F0F0F0 + i * 0x111111111 for i in range(4)]
    new_masks = [0xFFFFF, 0x1, 1 << 35, 0x555555555]
    await uca_dcache_ecc_correct_env.check_tag_capture(
        "M-TAG-UPDATE", new_tags, new_masks, phase="update_capture"
    )
    more_tags = [0xABCDEF012, 0x123456789, 0xFEDCBA987, 0x0F0F0F0F0]
    more_masks = [0, (1 << 36) - 1, (1 << 18) - 1, 0xFFFFF]
    await uca_dcache_ecc_correct_env.check_tag_capture(
        "M-TAG-UPDATE", more_tags, more_masks, phase="update_capture"
    )


@pytest.mark.api
@pytest.mark.scenario("S-TAG-HOLD")
@pytest.mark.asyncio
async def test_basic_tag_hold(uca_dcache_ecc_correct_env):
    await uca_dcache_ecc_correct_env.reset()
    await uca_dcache_ecc_correct_env.capture_only(
        [0x111111111, 0x222222222, 0x333333333, 0x444444444],
        [0x1, 0x2, 0x4, 0x8],
    )
    hold_tags = [0x555555555, 0x666666666, 0x777777777, 0x888888888]
    hold_masks = [0xFFFFF, 0xFFFFF, 0xFFFFF, 0xFFFFF]
    await uca_dcache_ecc_correct_env.check_tag_hold(
        "M-TAG-HOLD", hold_tags, hold_masks, edges=1, input_changed=True
    )
    await uca_dcache_ecc_correct_env.check_tag_hold(
        "M-TAG-HOLD", hold_tags, hold_masks, edges=1, input_changed=False
    )
    await uca_dcache_ecc_correct_env.check_tag_hold(
        "M-TAG-HOLD", hold_tags, hold_masks, edges=2, input_changed=True
    )
    await uca_dcache_ecc_correct_env.check_tag_hold(
        "M-TAG-HOLD", hold_tags, hold_masks, edges=2, input_changed=False
    )


@pytest.mark.api
@pytest.mark.scenario("S-TAG-RESET")
@pytest.mark.asyncio
async def test_basic_tag_reset(uca_dcache_ecc_correct_env):
    await uca_dcache_ecc_correct_env.reset()
    await uca_dcache_ecc_correct_env.capture_only(
        [0x111111111, 0x222222222, 0x333333333, 0x444444444],
        [0x1, 0x2, 0x4, 0x8],
    )
    await uca_dcache_ecc_correct_env.check_tag_reset_sequence(
        "M-TAG-RESET-ASYNC",
        "M-TAG-RESET-DEASSERT",
        "M-TAG-RESET-RECOVER",
        [0xABCDEF012, 0x123456789, 0xFEDCBA987, 0x0F0F0F0F0],
        [0xFFFFF, 0x1, 1 << 35, 0x555555555],
    )


@pytest.mark.api
@pytest.mark.scenario("S-DATA-XOR")
@pytest.mark.scenario("S-TAG-CAPTURE")
@pytest.mark.asyncio
async def test_input_toggle_full_swing(uca_dcache_ecc_correct_env):
    await uca_dcache_ecc_correct_env.reset()
    full_tags = [(1 << 36) - 1] * 4
    full_tag_masks = [(1 << 36) - 1] * 4
    full_data = [(1 << 16) - 1] * 32
    full_data_masks = [(1 << 16) - 1] * 32
    await uca_dcache_ecc_correct_env.check_data_xor("M-DATA-ALLONES", full_data, full_data_masks)
    await uca_dcache_ecc_correct_env.check_tag_capture(
        "M-TAG-UPDATE", full_tags, full_tag_masks, phase="update_capture"
    )
    await uca_dcache_ecc_correct_env.check_data_xor("M-DATA-ZERO", [0] * 32, [0] * 32)
    await uca_dcache_ecc_correct_env.check_tag_capture(
        "M-TAG-UPDATE", [0] * 4, [0] * 4, phase="update_capture"
    )
    await uca_dcache_ecc_correct_env.reset()
