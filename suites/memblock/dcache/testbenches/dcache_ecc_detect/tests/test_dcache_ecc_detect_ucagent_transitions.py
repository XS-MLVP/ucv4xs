import pytest

from suites.memblock.dcache.testbenches.dcache_ecc_detect.coverage import ucagent as coverage
from suites.memblock.dcache.testbenches.dcache_ecc_detect.model import ucagent as model


def sample_observed(valid, encoded, response):
    coverage.sample_observation(
        valid,
        encoded,
        model.syndrome_of(encoded),
        response.correctable,
        response.uncorrectable,
        response.error_mask,
    )


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario("S-VALID-GATE", "S-NO-ERROR", "S-SINGLE-DATA", "S-DOUBLE-ERROR")
async def test_output_transition_api(uca_dcache_ecc_detect_env):
    base = model.encode(0x1234)
    await uca_dcache_ecc_detect_env.check(
        "M-NO-ERROR",
        encoded=base,
        valid=1,
        on_observed=lambda enc, valid, response: sample_observed(
            valid, enc, response
        ),
    )
    await uca_dcache_ecc_detect_env.check(
        "M-SINGLE-DATA",
        encoded=base ^ (1 << 0),
        valid=1,
        on_observed=lambda enc, valid, response: sample_observed(
            valid, enc, response
        ),
    )
    await uca_dcache_ecc_detect_env.check(
        "M-NO-ERROR",
        encoded=base,
        valid=1,
        on_observed=lambda enc, valid, response: sample_observed(
            valid, enc, response
        ),
    )
    await uca_dcache_ecc_detect_env.check(
        "M-DOUBLE-ERROR",
        encoded=base ^ (1 << 1) ^ (1 << 17),
        valid=1,
        on_observed=lambda enc, valid, response: sample_observed(
            valid, enc, response
        ),
    )
    await uca_dcache_ecc_detect_env.check(
        "M-NO-ERROR",
        encoded=base,
        valid=1,
        on_observed=lambda enc, valid, response: sample_observed(
            valid, enc, response
        ),
    )
    await uca_dcache_ecc_detect_env.check(
        "M-VALID-GATE",
        encoded=base,
        valid=0,
        on_observed=lambda enc, valid, response: sample_observed(
            valid, enc, response
        ),
    )
    summary = await uca_dcache_ecc_detect_env.finish()
    assert summary["completed"] == 6
    assert summary["outstanding"] == 0
