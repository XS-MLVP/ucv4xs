"""Basic public transaction API test on the real DUT."""

import pytest

from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.coverage import ucagent as coverage
from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.model import ucagent as model


@pytest.mark.api
@pytest.mark.scenario("S-NOERR")
@pytest.mark.asyncio
async def test_api_basic_noerror_transaction(uca_dcache_ecc_detect_tag_env):
    """Send one legal no-error codeword through the public API."""
    request = uca_dcache_ecc_detect_tag_env.request(encoded=model.encode(0), valid=1)
    response = await uca_dcache_ecc_detect_tag_env.execute(
        request,
        flags_id="M-NOERR-FLAGS",
        mask_id="M-NOERR-MASK",
        coverage_sampler=lambda actual: coverage.sample_noerror(
            0,
            actual["io_correctable"],
            actual["io_uncorrectable"],
            actual["io_errorMask"],
        ),
    )

    assert response.request == request
    assert response.expected.flags() == (0, 0)
    assert response.expected.mask() == 0
    assert response.actual() == {
        "io_errorMask": 0,
        "io_correctable": 0,
        "io_uncorrectable": 0,
    }
    assert response.width("io_encoded") == 43
    assert response.width("io_valid") == 1
    assert response.width("io_errorMask") == 36
    assert response.width("io_correctable") == 1
    assert response.width("io_uncorrectable") == 1
    assert uca_dcache_ecc_detect_tag_env.finish() == {"outstanding": 0}
