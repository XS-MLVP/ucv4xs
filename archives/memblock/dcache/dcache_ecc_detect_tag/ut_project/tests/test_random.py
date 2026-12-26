"""Constrained-random scenario tests for the real DCacheEccDetect_160 DUT.

Random stimulus is added only for scenarios whose legal input space is large
and not exhaustively enumerated by the directed API tests:

* S-NOERR       : 2**36 candidate data codewords
* S-UNDETECTED  : even-weight multi-bit errors constrained to P=0 and S=0
* S-MISCORRECT  : odd-weight multi-bit errors across all 64 syndromes
* S-MASK-MAP    : random data codewords x random data-bit / P=1 syndrome masks

Every stimulus is derived from the requested native seed (`native_seed`
fixture, backed by `--toffee-ut-seed`), goes through the transaction API on
the real DUT, and is checked on the same evaluation against the independent
candidate SECDED oracle plus fixed algebraic invariants.  The candidate
column convention remains inferred (document_mode=derive, documents={}).
"""

from __future__ import annotations

import random

import pytest

from model import (
    DATA_COLUMNS,
    PARITY_COLUMNS,
    bit_parity,
    encode_data,
    mask_for_syndrome,
    predict_response,
    syndrome,
)
from transactions import (
    DATA_BITS,
    ENCODED_BITS,
    OVERALL_BIT,
    EccRequest,
    EccResponse,
)

COLUMN_TO_POSITION = {
    **{column: index for index, column in enumerate(DATA_COLUMNS)},
    **{column: DATA_BITS + index for index, column in enumerate(PARITY_COLUMNS)},
}
NONZERO_COLUMNS = tuple(COLUMN_TO_POSITION)


def _assert_response(result, expected: EccResponse, *, tag: str) -> None:
    assert result.expected == expected, (
        f"{tag}: candidate oracle disagrees with fixed expectation: "
        f"oracle={result.expected}, fixed={expected}"
    )
    assert result.actual == expected, (
        f"{tag}: expected={expected}, observed={result.actual}"
    )
    observation = result.observation
    assert observation.error_mask == expected.error_mask, (
        f"{tag}: io_errorMask expected={expected.error_mask:#x} "
        f"observed={observation.error_mask:#x}"
    )
    assert observation.correctable == expected.correctable, (
        f"{tag}: io_correctable expected={expected.correctable} "
        f"observed={observation.correctable}"
    )
    assert observation.uncorrectable == expected.uncorrectable, (
        f"{tag}: io_uncorrectable expected={expected.uncorrectable} "
        f"observed={observation.uncorrectable}"
    )


def _rng(native_seed: int, scenario: str) -> random.Random:
    return random.Random(f"{native_seed}:{scenario}")


def _bits_to_vector(bits) -> int:
    vector = 0
    for bit in bits:
        vector |= 1 << bit
    return vector


def _random_zero_syndrome_kernel(rng: random.Random) -> int:
    """Return a weight-4 error vector whose column XOR is zero (P=0, S=0)."""
    columns = list(NONZERO_COLUMNS)
    for _ in range(200):
        first, second, third = rng.sample(columns, 3)
        remaining = first ^ second ^ third
        positions = {
            COLUMN_TO_POSITION[first],
            COLUMN_TO_POSITION[second],
            COLUMN_TO_POSITION[third],
        }
        if remaining == 0:
            return _bits_to_vector(positions | {OVERALL_BIT})
        if remaining in COLUMN_TO_POSITION:
            fourth = COLUMN_TO_POSITION[remaining]
            if fourth not in positions:
                return _bits_to_vector(positions | {fourth})
    return _bits_to_vector(
        {
            COLUMN_TO_POSITION[1],
            COLUMN_TO_POSITION[2],
            COLUMN_TO_POSITION[3],
            OVERALL_BIT,
        }
    )


def _random_undetected_vector(rng: random.Random) -> int:
    vector = _random_zero_syndrome_kernel(rng)
    if rng.random() < 0.5:
        combined = vector ^ _random_zero_syndrome_kernel(rng)
        if combined.bit_count() >= 4:
            vector = combined
    return vector


def _random_odd_error_for_syndrome(rng: random.Random, target: int) -> int:
    """Return an odd-weight multi-bit error vector with syndrome == target."""
    columns = list(NONZERO_COLUMNS)
    base = None
    for _ in range(200):
        first, second = rng.sample(columns, 2)
        third = first ^ second ^ target
        if third == 0:
            base = _bits_to_vector(
                {
                    COLUMN_TO_POSITION[first],
                    COLUMN_TO_POSITION[second],
                    OVERALL_BIT,
                }
            )
            break
        if third in COLUMN_TO_POSITION and third not in (first, second):
            base = _bits_to_vector(
                {
                    COLUMN_TO_POSITION[first],
                    COLUMN_TO_POSITION[second],
                    COLUMN_TO_POSITION[third],
                }
            )
            break
    assert base is not None, f"cannot construct odd-weight error for S={target}"
    if rng.random() < 0.5:
        combined = base ^ _random_zero_syndrome_kernel(rng)
        if combined.bit_count() >= 3:
            base = combined
    return base


def _syndrome_class(syndrome_value: int) -> str:
    if syndrome_value == 0:
        return "zero"
    if syndrome_value in PARITY_COLUMNS:
        return "parity"
    if syndrome_value in DATA_COLUMNS:
        return "data"
    return "out_of_range"


@pytest.mark.random
@pytest.mark.scenario("S-NOERR")
async def test_random_no_error_codewords_return_zero(env, native_seed):
    """S-NOERR: random 36-bit data codewords return all-zero outputs."""
    rng = _rng(native_seed, "S-NOERR")
    samples = 256
    seen_patterns = set()
    for index in range(samples):
        data = rng.getrandbits(DATA_BITS)
        codeword = encode_data(data)
        assert bit_parity(codeword) == 0, f"sample {index}: data={data:#x}"
        assert syndrome(codeword) == 0, f"sample {index}: data={data:#x}"
        result = await env.transact(
            EccRequest(valid=1, encoded=codeword, error_vector=0)
        )
        _assert_response(
            result, EccResponse(0, 0, 0), tag=f"no-error sample {index} data={data:#x}"
        )
        if data == 0:
            seen_patterns.add("zero")
        elif data == (1 << DATA_BITS) - 1:
            seen_patterns.add("all_ones")
        else:
            seen_patterns.add("mixed")
    print(
        f"RANDOM_S_NOERR seed={native_seed} samples={samples} "
        f"patterns={sorted(seen_patterns)}"
    )
    counts = await env.finish()
    assert counts == {
        "offered": samples,
        "accepted": samples,
        "observed": samples,
        "checked": samples,
        "pending": 0,
    }


@pytest.mark.random
@pytest.mark.scenario("S-UNDETECTED")
async def test_random_undetected_multibit_errors_match_no_error(env, native_seed):
    """S-UNDETECTED: random P=0,S=0 multi-bit errors look error-free."""
    rng = _rng(native_seed, "S-UNDETECTED")
    samples = 192
    weights = set()
    for index in range(samples):
        data = rng.getrandbits(DATA_BITS)
        codeword = encode_data(data)
        error = _random_undetected_vector(rng)
        weight = error.bit_count()
        assert weight >= 4 and weight % 2 == 0, f"sample {index}: weight={weight}"
        encoded = codeword ^ error
        assert bit_parity(encoded) == 0, f"sample {index}"
        assert syndrome(encoded) == 0, f"sample {index}"
        result = await env.transact(
            EccRequest(valid=1, encoded=encoded, error_vector=error)
        )
        _assert_response(
            result,
            EccResponse(0, 0, 0),
            tag=f"undetected sample {index} weight={weight}",
        )
        weights.add(weight)
    print(
        f"RANDOM_S_UNDETECTED seed={native_seed} samples={samples} "
        f"weights={sorted(weights)}"
    )
    counts = await env.finish()
    assert counts == {
        "offered": samples,
        "accepted": samples,
        "observed": samples,
        "checked": samples,
        "pending": 0,
    }


@pytest.mark.random
@pytest.mark.scenario("S-MISCORRECT")
async def test_random_odd_multibit_miscorrection_boundaries(env, native_seed):
    """S-MISCORRECT: random P=1 multi-bit errors follow the candidate map(S)."""
    rng = _rng(native_seed, "S-MISCORRECT")
    targets = [target for _ in range(4) for target in range(64)]
    rng.shuffle(targets)
    classes = set()
    syndromes = set()
    masks = set()
    for index, target in enumerate(targets):
        data = rng.getrandbits(DATA_BITS)
        codeword = encode_data(data)
        error = _random_odd_error_for_syndrome(rng, target)
        assert error.bit_count() >= 3 and error.bit_count() % 2 == 1, (
            f"sample {index}: weight={error.bit_count()}"
        )
        encoded = codeword ^ error
        assert bit_parity(encoded) == 1, f"sample {index}: weight={error.bit_count()}"
        actual_syndrome = syndrome(encoded)
        assert actual_syndrome == target, (
            f"sample {index}: syndrome={actual_syndrome} != target={target}"
        )
        expected = predict_response(1, encoded)
        assert expected == EccResponse(mask_for_syndrome(target), 1, 0), (
            f"sample {index}: S={target}"
        )
        result = await env.transact(
            EccRequest(valid=1, encoded=encoded, error_vector=error)
        )
        _assert_response(
            result, expected, tag=f"miscorrect sample {index} S={target}"
        )
        classes.add(_syndrome_class(target))
        syndromes.add(target)
        masks.add(expected.error_mask)
    print(
        f"RANDOM_S_MISCORRECT seed={native_seed} samples={len(targets)} "
        f"classes={sorted(classes)} distinct_syndromes={len(syndromes)} "
        f"distinct_masks={len(masks)}"
    )
    assert classes == {"data", "parity", "zero", "out_of_range"}, classes
    assert len(syndromes) == 64, len(syndromes)
    counts = await env.finish()
    assert counts == {
        "offered": len(targets),
        "accepted": len(targets),
        "observed": len(targets),
        "checked": len(targets),
        "pending": 0,
    }


@pytest.mark.random
@pytest.mark.scenario("S-MASK-MAP")
async def test_random_mask_map_combinations(env, native_seed):
    """S-MASK-MAP: random codewords x random data bits and P=1 syndromes."""
    rng = _rng(native_seed, "S-MASK-MAP")
    data_bits = [bit for _ in range(3) for bit in range(DATA_BITS)]
    rng.shuffle(data_bits)
    seen_bits = set()
    for index, bit in enumerate(data_bits):
        data = rng.getrandbits(DATA_BITS)
        codeword = encode_data(data)
        error = 1 << bit
        encoded = codeword ^ error
        assert bit_parity(encoded) == 1, f"data-bit sample {index}"
        assert syndrome(encoded) == DATA_COLUMNS[bit], f"data-bit sample {index}"
        expected = EccResponse(1 << bit, 1, 0)
        result = await env.transact(
            EccRequest(valid=1, encoded=encoded, error_vector=error)
        )
        _assert_response(
            result, expected, tag=f"mask data-bit sample {index} bit={bit}"
        )
        assert result.observation.error_mask == 1 << bit
        seen_bits.add(bit)

    targets = [target for _ in range(2) for target in range(64)]
    rng.shuffle(targets)
    seen_syndromes = set()
    seen_mask_classes = set()
    for index, target in enumerate(targets):
        data = rng.getrandbits(DATA_BITS)
        codeword = encode_data(data)
        error = _random_odd_error_for_syndrome(rng, target)
        encoded = codeword ^ error
        assert bit_parity(encoded) == 1, f"syndrome sample {index}"
        assert syndrome(encoded) == target, f"syndrome sample {index}"
        expected = EccResponse(mask_for_syndrome(target), 1, 0)
        result = await env.transact(
            EccRequest(valid=1, encoded=encoded, error_vector=error)
        )
        _assert_response(
            result, expected, tag=f"mask syndrome sample {index} S={target}"
        )
        seen_syndromes.add(target)
        if expected.error_mask:
            assert expected.error_mask.bit_count() == 1
            seen_mask_classes.add("one_hot")
        else:
            seen_mask_classes.add("zero")
    print(
        f"RANDOM_S_MASK_MAP seed={native_seed} data_bit_samples={len(data_bits)} "
        f"distinct_bits={len(seen_bits)} syndrome_samples={len(targets)} "
        f"distinct_syndromes={len(seen_syndromes)} "
        f"mask_classes={sorted(seen_mask_classes)}"
    )
    assert seen_bits == set(range(DATA_BITS)), sorted(seen_bits)
    assert len(seen_syndromes) == 64, len(seen_syndromes)
    assert seen_mask_classes == {"one_hot", "zero"}, seen_mask_classes
    total = len(data_bits) + len(targets)
    counts = await env.finish()
    assert counts == {
        "offered": total,
        "accepted": total,
        "observed": total,
        "checked": total,
        "pending": 0,
    }
