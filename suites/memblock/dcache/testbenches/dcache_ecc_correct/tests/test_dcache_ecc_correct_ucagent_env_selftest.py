
import pytest
from toffee import ScoreboardMismatch


@pytest.mark.selftest
@pytest.mark.envcheck
def test_data_compare_selftest(ut_check):
    expected = [0x1234] * 32
    actual = list(expected)
    ut_check("M-DATA-ZERO", expected=expected, actual=actual)
    wrong = list(actual)
    wrong[7] ^= 0x0100
    with pytest.raises(ScoreboardMismatch, match="M-DATA-ZERO"):
        ut_check("M-DATA-ZERO", expected=expected, actual=wrong)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_tag_compare_selftest(ut_check):
    expected = [0x123456789] * 4
    actual = list(expected)
    ut_check("M-TAG-CAPTURE", expected=expected, actual=actual)
    wrong = list(actual)
    wrong[2] ^= 1 << 20
    with pytest.raises(ScoreboardMismatch, match="M-TAG-CAPTURE"):
        ut_check("M-TAG-CAPTURE", expected=expected, actual=wrong)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_real_sampling_selftest(uca_dcache_ecc_correct_env, ut_check):
    await uca_dcache_ecc_correct_env.reset()
    tag_widths, data_widths = uca_dcache_ecc_correct_env.port_widths()
    assert tag_widths == (36,) * 4
    assert data_widths == (16,) * 32

    data = [(i * 257 + 0x5A) & 0xFFFF for i in range(32)]
    data_masks = [0xFFFF if i % 2 else 0 for i in range(32)]
    actual_data = await uca_dcache_ecc_correct_env.read_data(data, data_masks)
    ut_check(
        "M-DATA-ALL-LANES",
        expected=[d ^ m for d, m in zip(data, data_masks)],
        actual=actual_data,
    )

    tags = [0x123456789 + i for i in range(4)]
    tag_masks = [0x1, 1 << 35, int("01" * 18, 2), 0]
    actual_tags = await uca_dcache_ecc_correct_env.read_tag_capture(tags, tag_masks)
    ut_check(
        "M-TAG-CAPTURE",
        expected=[t ^ m for t, m in zip(tags, tag_masks)],
        actual=actual_tags,
    )
