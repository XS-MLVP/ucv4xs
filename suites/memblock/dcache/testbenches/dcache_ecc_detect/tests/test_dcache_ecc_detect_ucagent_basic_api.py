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


def word_with_syndrome(syndrome, overall_parity_bit):
    return (syndrome << 16) | (overall_parity_bit << 21)


def double_pair_kind(first, second):
    if 21 in (first, second):
        return 3
    if first < 16 and second < 16:
        return 0
    if (first < 16) != (second < 16):
        return 1
    return 2


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario("S-VALID-GATE")
async def test_valid_gate_api(uca_dcache_ecc_detect_env):
    clean = model.encode(0x1234)
    single_data = clean ^ (1 << 3)
    double = clean ^ (1 << 1) ^ (1 << 17)
    for encoded in (0, clean, single_data, double, 0x2A5A5A):
        await uca_dcache_ecc_detect_env.check(
            "M-VALID-GATE",
            encoded=encoded,
            valid=0,
            on_observed=lambda enc, valid, response: sample_observed(
                valid, enc, response
            ),
        )
    summary = await uca_dcache_ecc_detect_env.finish()
    assert summary["offered"] == summary["accepted"] == summary["completed"] == 5
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario("S-NO-ERROR")
async def test_no_error_api(uca_dcache_ecc_detect_env):
    patterns = [
        (0, 0x0000),
        (1, 0xFFFF),
        (2, 0xA5A5),
        (3, 0x5A5A),
    ]
    patterns.extend((4, 1 << bit) for bit in range(16))
    patterns.extend((4, (~(1 << bit)) & 0xFFFF) for bit in range(16))
    patterns.append((5, 0x1234))
    for pattern_id, data in patterns:
        encoded = model.encode(data)
        await uca_dcache_ecc_detect_env.check(
            "M-NO-ERROR",
            encoded=encoded,
            valid=1,
            on_observed=lambda enc, valid, response, pid=pattern_id: sample_observed(
                valid,
                enc,
                response,
                extra=lambda _response: coverage.sample_no_error(pid),
            ),
        )
    summary = await uca_dcache_ecc_detect_env.finish()
    assert summary["completed"] == len(patterns)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario("S-SINGLE-DATA")
async def test_single_data_api(uca_dcache_ecc_detect_env):
    base = model.encode(0xA5A5)
    for bit_index in range(16):
        encoded = base ^ (1 << bit_index)
        await uca_dcache_ecc_detect_env.check(
            "M-SINGLE-DATA",
            encoded=encoded,
            valid=1,
            on_observed=lambda enc, valid, response, bit=bit_index: sample_observed(
                valid,
                enc,
                response,
                extra=lambda _response: coverage.sample_single_data(bit),
            ),
        )
    summary = await uca_dcache_ecc_detect_env.finish()
    assert summary["completed"] == 16
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario("S-SINGLE-PARITY")
async def test_single_parity_api(uca_dcache_ecc_detect_env):
    base = model.encode(0x5A5A)
    for bit_index in range(16, 22):
        encoded = base ^ (1 << bit_index)
        await uca_dcache_ecc_detect_env.check(
            "M-SINGLE-PARITY",
            encoded=encoded,
            valid=1,
            on_observed=lambda enc, valid, response, bit=bit_index: sample_observed(
                valid,
                enc,
                response,
                extra=lambda _response: coverage.sample_single_parity(bit),
            ),
        )
    summary = await uca_dcache_ecc_detect_env.finish()
    assert summary["completed"] == 6
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario("S-DOUBLE-ERROR")
async def test_double_error_api(uca_dcache_ecc_detect_env):
    base = model.encode(0xA5A5)
    pairs = [
        (first, second)
        for first in range(22)
        for second in range(first + 1, 22)
    ]
    for first, second in pairs:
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
    assert summary["completed"] == 231
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario("S-ODD-GENERAL")
async def test_odd_general_api(uca_dcache_ecc_detect_env):
    for syndrome in range(32):
        parity_bit = 1 ^ (bin(syndrome).count("1") & 1)
        encoded = word_with_syndrome(syndrome, parity_bit)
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
    assert summary["completed"] == 32
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario("S-EVEN-NONZERO")
async def test_even_nonzero_api(uca_dcache_ecc_detect_env):
    for syndrome in range(1, 32):
        parity_bit = bin(syndrome).count("1") & 1
        encoded = word_with_syndrome(syndrome, parity_bit)
        await uca_dcache_ecc_detect_env.check(
            "M-EVEN-NONZERO",
            encoded=encoded,
            valid=1,
            on_observed=lambda enc, valid, response: sample_observed(
                valid, enc, response
            ),
        )
    summary = await uca_dcache_ecc_detect_env.finish()
    assert summary["completed"] == 31
    assert summary["outstanding"] == 0
