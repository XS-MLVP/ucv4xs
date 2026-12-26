"""Seeded random real-DUT tests for DCacheEccDetect_160."""

from random import Random

import pytest

from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.coverage import ucagent as coverage
from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.model import ucagent as model

RANDOM_SAMPLES = 16


def _rng(request):
    return Random(request.config.getoption("toffee_ut_seed"))


def _coverage_adapter(fn, *prefix):
    def sample(actual):
        fn(
            *prefix,
            actual["io_correctable"],
            actual["io_uncorrectable"],
            actual["io_errorMask"],
        )

    return sample


def _pair_class(first, second):
    if 42 in (first, second):
        return 3
    first_data = first < 36
    second_data = second < 36
    if first_data and second_data:
        return 0
    if first_data or second_data:
        return 1
    return 2


@pytest.mark.random
@pytest.mark.scenario("S-NOERR")
@pytest.mark.asyncio
async def test_random_noerror_backgrounds(uca_dcache_ecc_detect_tag_env, request):
    """Check random 36-bit data backgrounds without injected errors."""
    rng = _rng(request)
    for _ in range(RANDOM_SAMPLES):
        data = rng.getrandbits(36)
        response = await uca_dcache_ecc_detect_tag_env.execute(
            uca_dcache_ecc_detect_tag_env.request(encoded=model.encode(data), valid=1),
            flags_id="M-NOERR-FLAGS",
            mask_id="M-NOERR-MASK",
            coverage_sampler=_coverage_adapter(coverage.sample_noerror, 4),
        )
        assert response.actual() == {
            "io_errorMask": 0,
            "io_correctable": 0,
            "io_uncorrectable": 0,
        }
    assert uca_dcache_ecc_detect_tag_env.finish() == {"outstanding": 0}


@pytest.mark.random
@pytest.mark.scenario("S-SEC-DATA")
@pytest.mark.asyncio
async def test_random_sec_data_positions(uca_dcache_ecc_detect_tag_env, request):
    """Check random data backgrounds combined with random data-bit flips."""
    rng = _rng(request)
    for _ in range(RANDOM_SAMPLES):
        data = rng.getrandbits(36)
        bit = rng.randrange(36)
        encoded = model.flip_bits(model.encode(data), [bit])
        response = await uca_dcache_ecc_detect_tag_env.execute(
            uca_dcache_ecc_detect_tag_env.request(encoded=encoded, valid=1),
            flags_id="M-SEC-DATA-FLAGS",
            mask_id="M-SEC-DATA-MASK",
            coverage_sampler=_coverage_adapter(coverage.sample_sec_data, bit, 4),
        )
        assert response.actual() == {
            "io_errorMask": 1 << bit,
            "io_correctable": 1,
            "io_uncorrectable": 0,
        }
    assert uca_dcache_ecc_detect_tag_env.finish() == {"outstanding": 0}


@pytest.mark.random
@pytest.mark.scenario("S-SEC-CHECK")
@pytest.mark.asyncio
async def test_random_sec_check_positions(uca_dcache_ecc_detect_tag_env, request):
    """Check random data backgrounds combined with random check-bit flips."""
    rng = _rng(request)
    for _ in range(RANDOM_SAMPLES):
        data = rng.getrandbits(36)
        check_index = rng.randrange(6)
        encoded = model.flip_bits(model.encode(data), [36 + check_index])
        response = await uca_dcache_ecc_detect_tag_env.execute(
            uca_dcache_ecc_detect_tag_env.request(encoded=encoded, valid=1),
            flags_id="M-SEC-CHECK-FLAGS",
            mask_id="M-SEC-CHECK-MASK",
            coverage_sampler=_coverage_adapter(
                coverage.sample_sec_check, check_index, 4
            ),
        )
        assert response.actual() == {
            "io_errorMask": 0,
            "io_correctable": 1,
            "io_uncorrectable": 0,
        }
    assert uca_dcache_ecc_detect_tag_env.finish() == {"outstanding": 0}


@pytest.mark.random
@pytest.mark.scenario("S-SEC-OVERALL")
@pytest.mark.asyncio
async def test_random_sec_overall_backgrounds(uca_dcache_ecc_detect_tag_env, request):
    """Check random data backgrounds combined with overall-bit flips."""
    rng = _rng(request)
    for _ in range(RANDOM_SAMPLES):
        data = rng.getrandbits(36)
        encoded = model.flip_bits(model.encode(data), [42])
        response = await uca_dcache_ecc_detect_tag_env.execute(
            uca_dcache_ecc_detect_tag_env.request(encoded=encoded, valid=1),
            flags_id="M-SEC-OVERALL-FLAGS",
            mask_id="M-SEC-OVERALL-MASK",
            coverage_sampler=_coverage_adapter(coverage.sample_sec_overall, 4),
        )
        assert response.actual() == {
            "io_errorMask": 0,
            "io_correctable": 1,
            "io_uncorrectable": 0,
        }
    assert uca_dcache_ecc_detect_tag_env.finish() == {"outstanding": 0}


@pytest.mark.random
@pytest.mark.scenario("S-DED")
@pytest.mark.asyncio
async def test_random_ded_pairs(uca_dcache_ecc_detect_tag_env, request):
    """Check random data backgrounds combined with random two-bit flips."""
    rng = _rng(request)
    for _ in range(RANDOM_SAMPLES):
        data = rng.getrandbits(36)
        first, second = sorted(rng.sample(range(43), 2))
        encoded = model.flip_bits(model.encode(data), [first, second])
        response = await uca_dcache_ecc_detect_tag_env.execute(
            uca_dcache_ecc_detect_tag_env.request(encoded=encoded, valid=1),
            flags_id="M-DED-FLAGS",
            mask_id="M-DED-MASK",
            coverage_sampler=_coverage_adapter(
                coverage.sample_ded, _pair_class(first, second)
            ),
        )
        assert response.actual() == {
            "io_errorMask": 0,
            "io_correctable": 0,
            "io_uncorrectable": 1,
        }
    assert uca_dcache_ecc_detect_tag_env.finish() == {"outstanding": 0}


@pytest.mark.random
@pytest.mark.scenario("S-VALID-GATE")
@pytest.mark.asyncio
async def test_random_valid_gate_words(uca_dcache_ecc_detect_tag_env, request):
    """Check valid=0 gating with random 43-bit encoded words."""
    rng = _rng(request)
    for _ in range(RANDOM_SAMPLES):
        encoded = rng.getrandbits(43)
        response = await uca_dcache_ecc_detect_tag_env.execute(
            uca_dcache_ecc_detect_tag_env.request(encoded=encoded, valid=0),
            flags_id="M-VALID-FLAGS",
            mask_id="M-VALID-MASK",
            coverage_sampler=_coverage_adapter(coverage.sample_valid_gate, 5),
        )
        assert response.actual() == {
            "io_errorMask": 0,
            "io_correctable": 0,
            "io_uncorrectable": 0,
        }
    assert uca_dcache_ecc_detect_tag_env.finish() == {"outstanding": 0}
