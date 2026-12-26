"""Seeded constrained-random scenario tests for DCacheEccDetect.

Every random test drives the real native DUT only through the transaction API
(``env.apply`` -> emit/accept/respond/complete -> ``env.finish``).  The random
samples are generated from a local ``random.Random(requested_seed)`` instance,
where ``requested_seed`` is the same value the root fixture forwards to the
native DUT constructor via ``+verilator+seed+<seed>``.  Expected values still
come only from the independent ``model.SECDEDModel`` on the request vector; the
seeded random generator only widens the legal input space sampled beyond the
directed boundary/bit-position/bit-pair traversal.

The ``random`` marker records the declared task seed so the receipt can be
reconciled with targeted and full runs made with the same requested seed.
"""

import random

import pytest

from model import SECDEDModel, encode_codeword, flip_bits
from transactions import (
    NO_SINGLE_ERROR,
    STIM_DATA_SINGLE,
    STIM_DOUBLE,
    STIM_IRREGULAR,
    STIM_NO_ERROR,
    STIM_PARITY_SINGLE,
    ExpectedResult,
)

RANDOM_SEED = 819915
DATA_SPACE = 1 << 16
ENCODED_SPACE = 1 << 22
SAMPLES_PER_SCENARIO = 64
ALL_OUTPUT_FIELDS = ("error_mask", "correctable", "uncorrectable")


def _rng(seed: int) -> random.Random:
    return random.Random(f"dcacheeccdetect-random:{seed}")


@pytest.mark.scenario("S-NO-ERROR-BOUNDARY")
@pytest.mark.random(seed=RANDOM_SEED)
async def test_random_no_error_boundary(env, requested_seed):
    """S-NO-ERROR-BOUNDARY: seeded random 16-bit data values encode cleanly.

    Directed tests cover boundary data values; this test widens the sampled
    2^16 data space with seeded random values, each encoded by the independent
    software encoder and decoded by the independent SECDED model.
    """
    await env.reset()
    rng = _rng(requested_seed)
    model = SECDEDModel()
    checks = 0
    for _ in range(SAMPLES_PER_SCENARIO):
        data = rng.randrange(DATA_SPACE)
        encoded = encode_codeword(data)
        assert (encoded & 0xFFFF) == data
        expected = model.decode(encoded, 1)
        assert expected == ExpectedResult(
            error_mask=0x0000, correctable=0, uncorrectable=0
        )
        sample = await env.apply(
            encoded=encoded,
            valid=1,
            mode="full",
            stimulus_error_domain=STIM_NO_ERROR,
            single_error_bit=NO_SINGLE_ERROR,
            label=f"random-no-error-{data:04x}",
            context={"data": data, "seed": requested_seed},
        )
        assert sample.request.encoded == encoded
        assert sample.request.valid == 1
        assert sample.expected == expected
        assert sample.outcome.ok is True
        assert sample.outcome.compared_fields == ALL_OUTPUT_FIELDS
        assert sample.actual.error_mask == 0x0000
        assert sample.actual.correctable == 0
        assert sample.actual.uncorrectable == 0
        checks += 1
    assert checks == SAMPLES_PER_SCENARIO
    summary = await env.finish()
    assert summary["evaluations"] == checks
    assert summary["full_checks"] == checks
    assert summary["mutex_checks"] == 0
    assert summary["open_observations"] == 0
    assert summary["emitted"] == summary["accepted"] == checks
    assert summary["responded"] == summary["completed"] == checks
    assert summary["outstanding"] == 0
    print(
        f"S-NO-ERROR-BOUNDARY random: seed={requested_seed} "
        f"samples={checks} data_space={DATA_SPACE}"
    )


@pytest.mark.scenario("S-SEC-DATA-BIT")
@pytest.mark.random(seed=RANDOM_SEED)
async def test_random_sec_data_bit_single_error_mask(env, requested_seed):
    """S-SEC-DATA-BIT: random data value x data bit single-error combinations.

    Each seeded sample pairs a random 16-bit data value with a random data
    bit position 0..15; expected one-hot mask comes from the independent model.
    """
    await env.reset()
    rng = _rng(requested_seed)
    model = SECDEDModel()
    checks = 0
    for _ in range(SAMPLES_PER_SCENARIO):
        data = rng.randrange(DATA_SPACE)
        bit = rng.randrange(16)
        codeword = encode_codeword(data)
        encoded = flip_bits(codeword, [bit])
        assert encoded == (codeword ^ (1 << bit))
        expected = model.decode(encoded, 1)
        assert expected == ExpectedResult(
            error_mask=1 << bit, correctable=1, uncorrectable=0
        )
        sample = await env.apply(
            encoded=encoded,
            valid=1,
            mode="full",
            stimulus_error_domain=STIM_DATA_SINGLE,
            single_error_bit=bit,
            label=f"random-data-bit-{bit}-data-{data:04x}",
            context={"data": data, "flipped_bit": bit, "seed": requested_seed},
        )
        assert sample.request.encoded == encoded
        assert sample.request.valid == 1
        assert sample.request.single_error_bit == bit
        assert sample.expected == expected
        assert sample.outcome.ok is True
        assert sample.outcome.compared_fields == ALL_OUTPUT_FIELDS
        assert sample.actual.error_mask == (1 << bit)
        assert sample.actual.correctable == 1
        assert sample.actual.uncorrectable == 0
        checks += 1
    assert checks == SAMPLES_PER_SCENARIO
    summary = await env.finish()
    assert summary["evaluations"] == checks
    assert summary["full_checks"] == checks
    assert summary["mutex_checks"] == 0
    assert summary["open_observations"] == 0
    assert summary["emitted"] == summary["accepted"] == checks
    assert summary["responded"] == summary["completed"] == checks
    assert summary["outstanding"] == 0
    print(
        f"S-SEC-DATA-BIT random: seed={requested_seed} "
        f"samples={checks} data_space={DATA_SPACE}"
    )


@pytest.mark.scenario("S-SEC-PARITY-BIT")
@pytest.mark.random(seed=RANDOM_SEED)
async def test_random_sec_parity_bit_single_error_mask(env, requested_seed):
    """S-SEC-PARITY-BIT: random data value x parity bit single-error samples.

    Each seeded sample flips one of encoded bits 16..21 (five Hamming parity
    bits plus overall parity) on a random legal codeword; expected mask is 0.
    """
    await env.reset()
    rng = _rng(requested_seed)
    model = SECDEDModel()
    checks = 0
    for _ in range(SAMPLES_PER_SCENARIO):
        data = rng.randrange(DATA_SPACE)
        bit = rng.randrange(16, 22)
        codeword = encode_codeword(data)
        encoded = flip_bits(codeword, [bit])
        assert (encoded & 0xFFFF) == data
        expected = model.decode(encoded, 1)
        assert expected == ExpectedResult(
            error_mask=0x0000, correctable=1, uncorrectable=0
        )
        sample = await env.apply(
            encoded=encoded,
            valid=1,
            mode="full",
            stimulus_error_domain=STIM_PARITY_SINGLE,
            single_error_bit=bit,
            label=f"random-parity-bit-{bit}-data-{data:04x}",
            context={"data": data, "flipped_bit": bit, "seed": requested_seed},
        )
        assert sample.request.encoded == encoded
        assert sample.request.valid == 1
        assert sample.request.single_error_bit == bit
        assert sample.expected == expected
        assert sample.outcome.ok is True
        assert sample.outcome.compared_fields == ALL_OUTPUT_FIELDS
        assert sample.actual.error_mask == 0x0000
        assert sample.actual.correctable == 1
        assert sample.actual.uncorrectable == 0
        checks += 1
    assert checks == SAMPLES_PER_SCENARIO
    summary = await env.finish()
    assert summary["evaluations"] == checks
    assert summary["full_checks"] == checks
    assert summary["mutex_checks"] == 0
    assert summary["open_observations"] == 0
    assert summary["emitted"] == summary["accepted"] == checks
    assert summary["responded"] == summary["completed"] == checks
    assert summary["outstanding"] == 0
    print(
        f"S-SEC-PARITY-BIT random: seed={requested_seed} "
        f"samples={checks} data_space={DATA_SPACE}"
    )


@pytest.mark.scenario("S-DED-ALL-PAIRS")
@pytest.mark.random(seed=RANDOM_SEED)
async def test_random_ded_two_bit_pairs(env, requested_seed):
    """S-DED-ALL-PAIRS: random data value x two-bit flip pair samples.

    Directed traversal covers all 231 pairs with selected data values; this
    test samples random distinct encoded bit pairs on random 16-bit data
    values, keeping the SECDED two-bit guarantee domain.
    """
    await env.reset()
    rng = _rng(requested_seed)
    model = SECDEDModel()
    checks = 0
    for _ in range(SAMPLES_PER_SCENARIO):
        data = rng.randrange(DATA_SPACE)
        a = rng.randrange(22)
        b = rng.randrange(21)
        if b >= a:
            b += 1
        pair = (a, b) if a < b else (b, a)
        codeword = encode_codeword(data)
        encoded = flip_bits(codeword, pair)
        assert encoded == (codeword ^ (1 << pair[0]) ^ (1 << pair[1]))
        expected = model.decode(encoded, 1)
        assert expected == ExpectedResult(
            error_mask=0x0000, correctable=0, uncorrectable=1
        )
        sample = await env.apply(
            encoded=encoded,
            valid=1,
            mode="full",
            stimulus_error_domain=STIM_DOUBLE,
            single_error_bit=NO_SINGLE_ERROR,
            label=f"random-ded-{pair[0]}-{pair[1]}-data-{data:04x}",
            context={"data": data, "pair": pair, "seed": requested_seed},
        )
        assert sample.request.encoded == encoded
        assert sample.request.valid == 1
        assert sample.expected == expected
        assert sample.outcome.ok is True
        assert sample.outcome.compared_fields == ALL_OUTPUT_FIELDS
        assert sample.actual.error_mask == 0x0000
        assert sample.actual.correctable == 0
        assert sample.actual.uncorrectable == 1
        checks += 1
    assert checks == SAMPLES_PER_SCENARIO
    summary = await env.finish()
    assert summary["evaluations"] == checks
    assert summary["full_checks"] == checks
    assert summary["mutex_checks"] == 0
    assert summary["open_observations"] == 0
    assert summary["emitted"] == summary["accepted"] == checks
    assert summary["responded"] == summary["completed"] == checks
    assert summary["outstanding"] == 0
    print(
        f"S-DED-ALL-PAIRS random: seed={requested_seed} "
        f"samples={checks} data_space={DATA_SPACE}"
    )


@pytest.mark.scenario("S-CLASS-MUTEX")
@pytest.mark.random(seed=RANDOM_SEED)
async def test_random_irregular_class_mutex_invariant(env, requested_seed):
    """S-CLASS-MUTEX: random arbitrary 22-bit words keep classification mutex.

    For both io_valid levels, seeded random arbitrary 22-bit patterns are
    sampled; only the independent interface invariant
    !(io_correctable && io_uncorrectable) is judged, never a multi-bit
    classification expectation.
    """
    await env.reset()
    rng = _rng(requested_seed)
    checks = 0
    for valid in (0, 1):
        for _ in range(SAMPLES_PER_SCENARIO // 2):
            encoded = rng.randrange(ENCODED_SPACE)
            sample = await env.apply(
                encoded=encoded,
                valid=valid,
                mode="mutex",
                stimulus_error_domain=STIM_IRREGULAR,
                single_error_bit=NO_SINGLE_ERROR,
                label=f"random-mutex-valid-{valid}-enc-{encoded:06x}",
                context={"encoded": encoded, "valid": valid, "seed": requested_seed},
            )
            assert sample.request.encoded == encoded
            assert sample.request.valid == valid
            assert sample.outcome.ok is True
            assert sample.outcome.compared_fields == (
                "correctable",
                "uncorrectable",
            )
            assert sample.actual.correctable in (0, 1)
            assert sample.actual.uncorrectable in (0, 1)
            assert not (
                sample.actual.correctable == 1
                and sample.actual.uncorrectable == 1
            )
            checks += 1
    assert checks == SAMPLES_PER_SCENARIO
    summary = await env.finish()
    assert summary["evaluations"] == checks
    assert summary["mutex_checks"] == checks
    assert summary["full_checks"] == 0
    assert summary["open_observations"] == 0
    assert summary["emitted"] == summary["accepted"] == checks
    assert summary["responded"] == summary["completed"] == checks
    assert summary["outstanding"] == 0
    print(
        f"S-CLASS-MUTEX random: seed={requested_seed} "
        f"samples={checks} encoded_space={ENCODED_SPACE}"
    )
