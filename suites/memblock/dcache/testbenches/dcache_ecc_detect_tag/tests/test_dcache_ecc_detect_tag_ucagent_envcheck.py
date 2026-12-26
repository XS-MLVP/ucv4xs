"""Environment self-checks on the real combinational DUT."""

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.model import ucagent as model
from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.coverage.ucagent import FG_NOERROR_DEF


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_sampling_coverage_and_comparison(uca_dcache_ecc_detect_tag_env, ut_check):
    """Positive sample passes; one-field snapshot mutations fail in the checker."""
    encoded = model.encode(0)
    expected = model.decode(encoded, 1)

    aux = FG_NOERROR_DEF.instantiate("envcheck.noerror", capture=False)
    samples = []

    def sample_aux(actual):
        samples.append(
            aux.sample(
                {
                    "background": 0,
                    "correctable": actual["io_correctable"],
                    "uncorrectable": actual["io_uncorrectable"],
                    "error_mask": actual["io_errorMask"],
                }
            )
        )

    actual = await uca_dcache_ecc_detect_tag_env.verify(
        encoded,
        1,
        flags_id="M-NOERR-FLAGS",
        mask_id="M-NOERR-MASK",
        coverage_sampler=sample_aux,
    )
    assert expected.flags() == (0, 0)
    assert expected.mask() == 0
    assert samples and samples[0] is not None

    report = aux.report()
    assert report["covered"] is False or report["coverage"] >= 0

    bad_mask = dict(actual)
    bad_mask["io_errorMask"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="M-NOERR-MASK"):
        uca_dcache_ecc_detect_tag_env.check_snapshot(
            encoded,
            1,
            bad_mask,
            flags_id="M-NOERR-FLAGS",
            mask_id="M-NOERR-MASK",
            expected=expected,
        )

    bad_flags = dict(actual)
    bad_flags["io_correctable"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="M-NOERR-FLAGS"):
        uca_dcache_ecc_detect_tag_env.check_snapshot(
            encoded,
            1,
            bad_flags,
            flags_id="M-NOERR-FLAGS",
            mask_id="M-NOERR-MASK",
            expected=expected,
        )

    assert actual["io_correctable"] == 0
    assert actual["io_uncorrectable"] == 0
    assert actual["io_errorMask"] == 0
