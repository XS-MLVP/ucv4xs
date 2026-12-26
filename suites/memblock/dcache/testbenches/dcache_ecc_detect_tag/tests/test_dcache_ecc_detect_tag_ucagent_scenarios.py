"""Functional scenario tests for DCacheEccDetect_160."""

from random import Random

import pytest

from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.coverage import ucagent as coverage
from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.model import ucagent as model


def _backgrounds(seed):
    rng = Random(seed)
    alternating = 0xAAAAAAAAA
    return (
        0,
        (1 << 36) - 1,
        1 << 17,
        alternating,
        rng.getrandbits(36),
    )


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


@pytest.mark.scenario("S-NOERR")
@pytest.mark.asyncio
async def test_noerror_all_backgrounds(uca_dcache_ecc_detect_tag_env, request):
    """Verify clean codewords across zero, ones, single-bit, alternating, random."""
    backgrounds = _backgrounds(request.config.getoption("toffee_ut_seed"))
    for background, data in enumerate(backgrounds):
        response = await uca_dcache_ecc_detect_tag_env.execute(
            uca_dcache_ecc_detect_tag_env.request(encoded=model.encode(data), valid=1),
            flags_id="M-NOERR-FLAGS",
            mask_id="M-NOERR-MASK",
            coverage_sampler=_coverage_adapter(coverage.sample_noerror, background),
        )
        assert response.actual() == {
            "io_errorMask": 0,
            "io_correctable": 0,
            "io_uncorrectable": 0,
        }
    assert uca_dcache_ecc_detect_tag_env.finish() == {"outstanding": 0}


@pytest.mark.scenario("S-SEC-DATA")
@pytest.mark.asyncio
async def test_sec_data_all_positions(uca_dcache_ecc_detect_tag_env, request):
    """Flip every data bit j=0..35 and compare flags and one-hot mask."""
    backgrounds = _backgrounds(request.config.getoption("toffee_ut_seed"))
    for j in range(36):
        background = j % len(backgrounds)
        encoded = model.flip_bits(model.encode(backgrounds[background]), [j])
        response = await uca_dcache_ecc_detect_tag_env.execute(
            uca_dcache_ecc_detect_tag_env.request(encoded=encoded, valid=1),
            flags_id="M-SEC-DATA-FLAGS",
            mask_id="M-SEC-DATA-MASK",
            coverage_sampler=_coverage_adapter(
                coverage.sample_sec_data, j, background
            ),
        )
        assert response.actual() == {
            "io_errorMask": 1 << j,
            "io_correctable": 1,
            "io_uncorrectable": 0,
        }
    assert uca_dcache_ecc_detect_tag_env.finish() == {"outstanding": 0}


@pytest.mark.scenario("S-SEC-CHECK")
@pytest.mark.asyncio
async def test_sec_check_all_positions(uca_dcache_ecc_detect_tag_env, request):
    """Flip each Hamming check bit 36..41 across all data backgrounds."""
    backgrounds = _backgrounds(request.config.getoption("toffee_ut_seed"))
    for check_index, encoded_bit in enumerate(range(36, 42)):
        for background, data in enumerate(backgrounds):
            encoded = model.flip_bits(model.encode(data), [encoded_bit])
            response = await uca_dcache_ecc_detect_tag_env.execute(
                uca_dcache_ecc_detect_tag_env.request(encoded=encoded, valid=1),
                flags_id="M-SEC-CHECK-FLAGS",
                mask_id="M-SEC-CHECK-MASK",
                coverage_sampler=_coverage_adapter(
                    coverage.sample_sec_check, check_index, background
                ),
            )
            assert response.actual() == {
                "io_errorMask": 0,
                "io_correctable": 1,
                "io_uncorrectable": 0,
            }
    assert uca_dcache_ecc_detect_tag_env.finish() == {"outstanding": 0}


@pytest.mark.scenario("S-SEC-OVERALL")
@pytest.mark.asyncio
async def test_sec_overall_all_backgrounds(uca_dcache_ecc_detect_tag_env, request):
    """Flip overall parity bit 42 across all data backgrounds."""
    backgrounds = _backgrounds(request.config.getoption("toffee_ut_seed"))
    for background, data in enumerate(backgrounds):
        encoded = model.flip_bits(model.encode(data), [42])
        response = await uca_dcache_ecc_detect_tag_env.execute(
            uca_dcache_ecc_detect_tag_env.request(encoded=encoded, valid=1),
            flags_id="M-SEC-OVERALL-FLAGS",
            mask_id="M-SEC-OVERALL-MASK",
            coverage_sampler=_coverage_adapter(
                coverage.sample_sec_overall, background
            ),
        )
        assert response.actual() == {
            "io_errorMask": 0,
            "io_correctable": 1,
            "io_uncorrectable": 0,
        }
    assert uca_dcache_ecc_detect_tag_env.finish() == {"outstanding": 0}


@pytest.mark.scenario("S-DED")
@pytest.mark.asyncio
async def test_ded_all_pairs(uca_dcache_ecc_detect_tag_env, request):
    """Flip all 903 distinct two-bit pairs and compare DED outputs."""
    backgrounds = _backgrounds(request.config.getoption("toffee_ut_seed"))
    pair_index = 0
    for first in range(43):
        for second in range(first + 1, 43):
            background = pair_index % len(backgrounds)
            encoded = model.flip_bits(
                model.encode(backgrounds[background]), [first, second]
            )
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
            pair_index += 1
    assert pair_index == 903
    assert uca_dcache_ecc_detect_tag_env.finish() == {"outstanding": 0}


@pytest.mark.scenario("S-VALID-GATE")
@pytest.mark.asyncio
async def test_valid_gate_all_encoded_classes(uca_dcache_ecc_detect_tag_env, request):
    """Drive valid=0 for six encoded-word classes and compare zero outputs."""
    seed = request.config.getoption("toffee_ut_seed")
    backgrounds = _backgrounds(seed)
    rng = Random(seed)
    clean = model.encode(backgrounds[3])
    encoded_classes = (
        clean,
        model.flip_bits(clean, [7]),
        model.flip_bits(clean, [39]),
        model.flip_bits(clean, [5, 38]),
        (1 << 43) - 1,
        rng.getrandbits(43),
    )
    for encoded_class, encoded in enumerate(encoded_classes):
        response = await uca_dcache_ecc_detect_tag_env.execute(
            uca_dcache_ecc_detect_tag_env.request(encoded=encoded, valid=0),
            flags_id="M-VALID-FLAGS",
            mask_id="M-VALID-MASK",
            coverage_sampler=_coverage_adapter(
                coverage.sample_valid_gate, encoded_class
            ),
        )
        assert response.actual() == {
            "io_errorMask": 0,
            "io_correctable": 0,
            "io_uncorrectable": 0,
        }
    assert uca_dcache_ecc_detect_tag_env.finish() == {"outstanding": 0}
