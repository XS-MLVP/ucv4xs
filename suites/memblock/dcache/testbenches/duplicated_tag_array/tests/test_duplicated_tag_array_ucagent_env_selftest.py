from types import SimpleNamespace

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from suites.memblock.dcache.testbenches.duplicated_tag_array.coverage.ucagent import payload_kind, set_region, tag_kind, way_mask_kind
from suites.memblock.dcache.testbenches.duplicated_tag_array.env.ucagent import response_words


@pytest.mark.selftest
@pytest.mark.envcheck
def test_comparison_selftest(ut_check):
    expected = [0x11, 0x22, 0x33, 0x44]
    good = {f"io_resp_0_{i}": SimpleNamespace(as_int=lambda value=v: value) for i, v in enumerate(expected)}
    ut_check("M-READ-PORT-EQUAL", expected=expected, actual=response_words(good, 0))
    bad = {f"io_resp_0_{i}": SimpleNamespace(as_int=lambda value=v: value) for i, v in enumerate([0x11, 0x22, 0x33, 0x45])}
    with pytest.raises(ScoreboardMismatch, match="M-READ-PORT-EQUAL"):
        ut_check("M-READ-PORT-EQUAL", expected=expected, actual=response_words(bad, 0))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_coverage_sampling_selftest():
    assert way_mask_kind(0b0000) == 4
    assert way_mask_kind(0b0001) == 0
    assert way_mask_kind(0b0011) == 1
    assert way_mask_kind(0b0111) == 2
    assert way_mask_kind(0b1111) == 3
    assert tag_kind(0) == 0
    assert tag_kind(1 << 5) == 1
    assert tag_kind(0b10101) == 2
    assert tag_kind((1 << 36) - 1) == 3
    assert set_region(0) == 0
    assert set_region(1) == 1
    assert set_region(64) == 2
    assert set_region(200) == 3
    assert set_region(255) == 4
    assert payload_kind(0) == 0
    assert payload_kind(int("55" * 11, 16)) == 1
    assert payload_kind(0x3) == 2

    definition = CoverGroupDef(
        "selftest_cov",
        (
            CoverPointDef(
                "kind",
                {"zero": Bin.values(0), "one": Bin.values(1)},
                description="selftest local coverage",
            ),
        ),
    )
    group = definition.instantiate("selftest.local", capture=False)
    group.sample({"kind": 0})
    group.sample({"kind": 1})
    group.assert_coverage(100.0)
    assert group.report()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_fixture_reset_write_read_selftest(uca_duplicated_tag_array_env, ut_check):
    await uca_duplicated_tag_array_env.reset()
    tag = 0x12345
    await uca_duplicated_tag_array_env.write(0, 0xF, tag)
    result = await uca_duplicated_tag_array_env.read(0, 0)
    actual = list(result.words)
    ut_check("M-ECC-LINEAR", expected=[tag] * 4, actual=[word & 0xFFFFFFFFF for word in actual])
    with pytest.raises(ScoreboardMismatch, match="M-ECC-LINEAR"):
        ut_check("M-ECC-LINEAR", expected=[tag, tag, tag, tag + 1], actual=[word & 0xFFFFFFFFF for word in actual])
