"""Directed transitions to exercise native high-to-low toggles."""

import pytest

from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.coverage import ucagent as coverage
from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.model import ucagent as model


def _coverage_adapter(fn, *prefix):
    def sample(actual):
        fn(
            *prefix,
            actual["io_correctable"],
            actual["io_uncorrectable"],
            actual["io_errorMask"],
        )

    return sample


@pytest.mark.scenario("S-SEC-DATA", "S-DED", "S-NOERR", "S-VALID-GATE")
@pytest.mark.asyncio
async def test_toggle_high_to_low_transitions(uca_dcache_ecc_detect_tag_env):
    """Drive correctable, uncorrectable, mask[35] and valid back to zero."""
    ded_encoded = model.flip_bits(model.encode(0), [0, 1])
    response = await uca_dcache_ecc_detect_tag_env.execute(
        uca_dcache_ecc_detect_tag_env.request(encoded=ded_encoded, valid=1),
        flags_id="M-DED-FLAGS",
        mask_id="M-DED-MASK",
        coverage_sampler=_coverage_adapter(coverage.sample_ded, 0),
    )
    assert response.actual() == {
        "io_errorMask": 0,
        "io_correctable": 0,
        "io_uncorrectable": 1,
    }

    sec_encoded = model.flip_bits(model.encode(0), [35])
    response = await uca_dcache_ecc_detect_tag_env.execute(
        uca_dcache_ecc_detect_tag_env.request(encoded=sec_encoded, valid=1),
        flags_id="M-SEC-DATA-FLAGS",
        mask_id="M-SEC-DATA-MASK",
        coverage_sampler=_coverage_adapter(coverage.sample_sec_data, 35, 0),
    )
    assert response.actual() == {
        "io_errorMask": 1 << 35,
        "io_correctable": 1,
        "io_uncorrectable": 0,
    }

    response = await uca_dcache_ecc_detect_tag_env.execute(
        uca_dcache_ecc_detect_tag_env.request(encoded=model.encode(0), valid=1),
        flags_id="M-NOERR-FLAGS",
        mask_id="M-NOERR-MASK",
        coverage_sampler=_coverage_adapter(coverage.sample_noerror, 0),
    )
    assert response.actual() == {
        "io_errorMask": 0,
        "io_correctable": 0,
        "io_uncorrectable": 0,
    }

    response = await uca_dcache_ecc_detect_tag_env.execute(
        uca_dcache_ecc_detect_tag_env.request(encoded=sec_encoded, valid=0),
        flags_id="M-VALID-FLAGS",
        mask_id="M-VALID-MASK",
        coverage_sampler=_coverage_adapter(coverage.sample_valid_gate, 0),
    )
    assert response.actual() == {
        "io_errorMask": 0,
        "io_correctable": 0,
        "io_uncorrectable": 0,
    }
    assert uca_dcache_ecc_detect_tag_env.finish() == {"outstanding": 0}
