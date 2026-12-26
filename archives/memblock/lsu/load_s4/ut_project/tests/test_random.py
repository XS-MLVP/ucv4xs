"""Constrained-random real-DUT scenarios for LoadUnitS4.

Both nodes are classified with `@pytest.mark.random` and use the runner-requested
seed shared with the native DUT fixture.  Vectors are generated inside the
declared port-pressure legal domain (valid in {0,1}, all 43 payload fields fit
their widths) and every output is checked against an independent expected
snapshot derived from the driven input, never from the DUT output.

Only scenarios where randomization adds genuine input/combination space are
covered here:
* S-LEGAL-PORT-PRESSURE: random valid + 43-field bit patterns over the port
  boundary (the specification explicitly asks for fixed-seed random patterns).
* S-PAYLOAD-SWAP: random distinguishable multi-vector payloads under the
  constraint that same-width fields have pairwise-distinct value sequences, so
  any field swap/rename still changes at least one observed response.
"""

import random

import pytest

from env import PORT_PRESSURE_CLASSIFICATION
from env.bundle import PAYLOAD_FIELDS, PAYLOAD_FIELD_NAMES

pytestmark = pytest.mark.random


def _random_port_pressure_vectors(rng, count=32):
    vectors = []
    for _ in range(count):
        valid = rng.getrandbits(1)
        payload = {
            field.name: rng.getrandbits(field.width)
            for field in PAYLOAD_FIELDS
        }
        vectors.append((valid, payload))
    return vectors


def _random_distinct_vectors(rng, count=8):
    """Generate payload vectors with distinguishable same-width field sequences."""
    by_width = {}
    for field in PAYLOAD_FIELDS:
        by_width.setdefault(field.width, []).append(field)
    vectors = [dict() for _ in range(count)]
    for width, fields in by_width.items():
        seen = set()
        for field in fields:
            while True:
                sequence = tuple(rng.getrandbits(width) for _ in range(count))
                if sequence not in seen:
                    seen.add(sequence)
                    break
            for index, value in enumerate(sequence):
                vectors[index][field.name] = value
    return vectors


def _assert_field_sequences_distinct(vectors):
    sequences = {
        name: tuple(vector[name] for vector in vectors)
        for name in PAYLOAD_FIELD_NAMES
    }
    for field in PAYLOAD_FIELDS:
        same_width = [
            other.name for other in PAYLOAD_FIELDS if other.width == field.width
        ]
        seen = {}
        for name in same_width:
            sequence = sequences[name]
            assert sequence not in seen, (
                f"random field sequences not distinguishable: "
                f"{name} and {seen[sequence]}"
            )
            seen[sequence] = name


def _assert_first_response(env, result, valid, payload):
    assert result.expected_input["valid"] == valid
    assert dict(result.expected_input["bits"]) == payload
    assert result.actual_output["valid"] == valid
    if valid == 1:
        assert result.payload_compared is True
        assert result.payload_fields_compared == PAYLOAD_FIELD_NAMES
        assert set(result.actual_output["bits"]) == set(PAYLOAD_FIELD_NAMES)
        for field in PAYLOAD_FIELDS:
            assert result.actual_output["bits"][field.name] == payload[field.name]
    else:
        # R2 open: valid is compared; payload is observed but not counted.
        assert result.payload_compared is False
        assert result.payload_fields_compared == ()
        assert set(result.actual_output["bits"]) == set(PAYLOAD_FIELD_NAMES)
    record = env.transactions[-1]
    assert record.offered and record.accepted
    assert record.responded and record.completed
    assert record.result is result


async def _assert_settled(env, *, count, valid1_count, valid0_count):
    assert env.offered == env.accepted == env.observed == env.completed == count
    assert env.outstanding == 0
    assert env.monitor_captures == count
    assert len(env.transactions) == count
    status = await env.finish()
    assert status["offered"] == count
    assert status["accepted"] == count
    assert status["observed"] == count
    assert status["completed"] == count
    assert status["outstanding"] == 0
    assert status["monitor_captures"] == count
    checker = status["checker"]
    assert checker["checked"] == count
    assert checker["valid_comparisons"] == count
    assert checker["payload_field_comparisons"] == 43 * valid1_count
    assert checker["valid0_payload_uncompared"] == valid0_count
    assert checker["scoreboard_failed"] == 0


@pytest.mark.scenario("S-LEGAL-PORT-PRESSURE")
async def test_random_port_pressure_payloads(env, requested_seed):
    """Task-seed random valid and 43-field patterns within the port boundary."""
    assert isinstance(requested_seed, int)
    rng = random.Random(requested_seed)
    vectors = _random_port_pressure_vectors(rng, count=32)
    assert len({valid for valid, _ in vectors}) == 2

    valid1_count = 0
    valid0_count = 0
    for valid, payload in vectors:
        transaction = env.build_transaction(
            valid=valid,
            payload=payload,
            classification=PORT_PRESSURE_CLASSIFICATION,
            payload_class="port_pressure",
        )
        assert transaction.classification == PORT_PRESSURE_CLASSIFICATION
        result = await env.execute(transaction)
        assert env.transactions[-1].classification == PORT_PRESSURE_CLASSIFICATION
        _assert_first_response(env, result, valid, payload)
        if valid == 1:
            valid1_count += 1
        else:
            valid0_count += 1
    await _assert_settled(
        env,
        count=len(vectors),
        valid1_count=valid1_count,
        valid0_count=valid0_count,
    )


@pytest.mark.scenario("S-PAYLOAD-SWAP")
async def test_random_distinct_payload_identity(env, requested_seed):
    """Task-seed random distinguishable payloads preserve 43-field identity."""
    assert isinstance(requested_seed, int)
    rng = random.Random(requested_seed ^ 0x5A17)
    vectors = _random_distinct_vectors(rng, count=8)
    _assert_field_sequences_distinct(vectors)
    assert all(
        set(vector) == set(PAYLOAD_FIELD_NAMES) for vector in vectors
    )

    for payload in vectors:
        result = await env.apply(
            valid=1, payload=payload, payload_class="distinct_swap"
        )
        _assert_first_response(env, result, 1, payload)
        assert result.payload_fields_compared == PAYLOAD_FIELD_NAMES
    await _assert_settled(
        env,
        count=len(vectors),
        valid1_count=len(vectors),
        valid0_count=0,
    )
