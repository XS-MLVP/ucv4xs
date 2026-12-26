import random

import pytest

from suites.memblock.dcache.testbenches.dcache_ecc_detect.coverage import ucagent as coverage
from suites.memblock.dcache.testbenches.dcache_ecc_detect.model import ucagent as model


def sample_observed(valid, encoded, response, extra=None):
    coverage.sample_observation(
        valid,
        encoded,
        model.syndrome_of(encoded),
        response.correctable,
        response.uncorrectable,
        response.error_mask,
    )
    if extra is not None:
        extra(response)


def double_pair_kind(first, second):
    if 21 in (first, second):
        return 3
    if first < 16 and second < 16:
        return 0
    if (first < 16) != (second < 16):
        return 1
    return 2


def random_seed(request):
    return request.config.getoption("toffee_ut_seed")


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-VALID-GATE")
async def test_valid_gate_random(uca_dcache_ecc_detect_env, request):
    rng = random.Random(random_seed(request))
    for _ in range(64):
        encoded = rng.getrandbits(22)
        await uca_dcache_ecc_detect_env.check(
            "M-VALID-GATE",
            encoded=encoded,
            valid=0,
            on_observed=lambda enc, valid, response: sample_observed(
                valid, enc, response
            ),
        )
    summary = await uca_dcache_ecc_detect_env.finish()
    assert summary["completed"] == 64
    assert summary["outstanding"] == 0


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-NO-ERROR")
async def test_no_error_random(uca_dcache_ecc_detect_env, request):
    rng = random.Random(random_seed(request))
    for _ in range(64):
        data = rng.getrandbits(16)
        encoded = model.encode(data)
        await uca_dcache_ecc_detect_env.check(
            "M-NO-ERROR",
            encoded=encoded,
            valid=1,
            on_observed=lambda enc, valid, response: sample_observed(
                valid,
                enc,
                response,
                extra=lambda _response: coverage.sample_no_error(5),
            ),
        )
    summary = await uca_dcache_ecc_detect_env.finish()
    assert summary["completed"] == 64
    assert summary["outstanding"] == 0


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-DOUBLE-ERROR")
async def test_double_error_random(uca_dcache_ecc_detect_env, request):
    rng = random.Random(random_seed(request))
    for _ in range(64):
        data = rng.getrandbits(16)
        base = model.encode(data)
        first, second = rng.sample(range(22), 2)
        encoded = base ^ (1 << first) ^ (1 << second)
        kind = double_pair_kind(first, second)
        await uca_dcache_ecc_detect_env.check(
            "M-DOUBLE-ERROR",
            encoded=encoded,
            valid=1,
            on_observed=lambda enc, valid, response, pair_kind=kind: sample_observed(
                valid,
                enc,
                response,
                extra=lambda _response: coverage.sample_double_error(pair_kind),
            ),
        )
    summary = await uca_dcache_ecc_detect_env.finish()
    assert summary["completed"] == 64
    assert summary["outstanding"] == 0


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-ODD-GENERAL")
async def test_odd_general_random(uca_dcache_ecc_detect_env, request):
    rng = random.Random(random_seed(request))
    for _ in range(64):
        lower = rng.getrandbits(21)
        parity_bit = 1 ^ (bin(lower).count("1") & 1)
        encoded = lower | (parity_bit << 21)
        syndrome = model.syndrome_of(encoded)
        matrix_id = (
            "M-ODD-MAP"
            if syndrome in model.COLUMN_TO_DATA_BIT
            else "M-ODD-UNMAP"
        )
        await uca_dcache_ecc_detect_env.check(
            matrix_id,
            encoded=encoded,
            valid=1,
            on_observed=lambda enc, valid, response: sample_observed(
                valid, enc, response
            ),
        )
    summary = await uca_dcache_ecc_detect_env.finish()
    assert summary["completed"] == 64
    assert summary["outstanding"] == 0


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-EVEN-NONZERO")
async def test_even_nonzero_random(uca_dcache_ecc_detect_env, request):
    rng = random.Random(random_seed(request))
    count = 0
    while count < 64:
        lower = rng.getrandbits(21)
        if model.syndrome_of(lower) == 0:
            continue
        parity_bit = bin(lower).count("1") & 1
        encoded = lower | (parity_bit << 21)
        await uca_dcache_ecc_detect_env.check(
            "M-EVEN-NONZERO",
            encoded=encoded,
            valid=1,
            on_observed=lambda enc, valid, response: sample_observed(
                valid, enc, response
            ),
        )
        count += 1
    summary = await uca_dcache_ecc_detect_env.finish()
    assert summary["completed"] == 64
    assert summary["outstanding"] == 0
