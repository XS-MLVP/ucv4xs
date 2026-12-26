"""Basic transaction API functional tests for the real LoadUnitS4 DUT.

Every test drives only the public environment transaction API (never raw
physical pins), consumes the first same-event response snapshot and compares
it against an independent input-derived expectation.  Each test also checks
the offered/accepted/responded/completed lifecycle accounting and settles all
obligations with the bounded `finish()` audit.

Scenario tags refer to the active scenarios in
`docs/spec/verification/LoadUnitS4.md`.  Deferred/gap scenarios
(S-PAYLOAD-VALID0, S-LEGAL-PRODUCER-CANDIDATE, S-OBS-UNEXPORTED) and the
out-of-domain handshake scenario are intentionally not exercised as PASS.
"""

import random

import pytest

from env import PORT_PRESSURE_CLASSIFICATION
from env.bundle import PAYLOAD_FIELDS, PAYLOAD_FIELD_NAMES

pytestmark = pytest.mark.api


def _zero_payload():
    return {field.name: 0 for field in PAYLOAD_FIELDS}


def _ones_payload():
    return {field.name: (1 << field.width) - 1 for field in PAYLOAD_FIELDS}


def _distinct_payload(salt=0):
    """Build a deterministic payload with distinguishable field values."""
    payload = {}
    for index, field in enumerate(PAYLOAD_FIELDS):
        mask = (1 << field.width) - 1
        if field.width == 1:
            payload[field.name] = (index + salt) & 1
        else:
            payload[field.name] = (
                (index + 1) * 0x9E3779B1 + salt * 0x10001
            ) & mask
    payload["vaddr"] = (0x123456789AB + salt) & ((1 << 50) - 1)
    payload["paddr"] = (0x5566778899AA + salt * 7) & ((1 << 48) - 1)
    payload["gpaddr"] = (0x1122334455667788 + salt) & ((1 << 64) - 1)
    payload["fullva"] = (0x8877665544332211 + salt) & ((1 << 64) - 1)
    return payload


def _swap_distinct_vectors(count=6):
    """Build vectors whose per-field value sequences are pairwise distinct.

    For same-width fields the tuple of values across all vectors is unique,
    so swapping any two same-width fields changes at least one response.
    """
    one_bit_rank = {
        field.name: rank
        for rank, field in enumerate(
            field for field in PAYLOAD_FIELDS if field.width == 1
        )
    }
    vectors = []
    for salt in range(count):
        payload = {}
        for index, field in enumerate(PAYLOAD_FIELDS):
            mask = (1 << field.width) - 1
            if field.width == 1:
                payload[field.name] = (one_bit_rank[field.name] >> salt) & 1
            else:
                payload[field.name] = (
                    (index + 1) * 0x9E3779B1
                    + salt * 0x01000193
                    + 0x5A
                ) & mask
        vectors.append(payload)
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
                f"field sequences not distinguishable: {name} and {seen[sequence]}"
            )
            seen[sequence] = name


def _assert_first_response(env, result, valid, payload):
    """Check one consumed first response against the input snapshot."""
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
        # R2 open: valid is compared, payload is observed but not counted.
        assert result.payload_compared is False
        assert result.payload_fields_compared == ()
        assert set(result.actual_output["bits"]) == set(PAYLOAD_FIELD_NAMES)

    record = env.transactions[-1]
    assert record.offered and record.accepted
    assert record.responded and record.completed
    assert record.result is result
    assert env.offered == env.accepted == env.observed == env.completed
    assert env.outstanding == 0
    assert env.monitor_captures == env.completed


async def _assert_settled(env, *, count, valid1_count, valid0_count):
    """Audit bounded completion and per-obligation conservation."""
    assert env.offered == env.accepted == env.observed == env.completed == count
    assert env.outstanding == 0
    assert env.monitor_captures == count
    assert len(env.transactions) == count
    assert all(
        record.offered
        and record.accepted
        and record.responded
        and record.completed
        for record in env.transactions
    )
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


@pytest.mark.scenario("S-VALID-TOGGLE")
async def test_api_valid_toggle_same_cycle(env):
    """valid 0->1->0 with a fixed distinguishable payload follows same event."""
    payload = _distinct_payload(salt=3)
    sequence = [0, 1, 0]
    for index, valid in enumerate(sequence, start=1):
        result = await env.apply(valid=valid, payload=payload)
        _assert_first_response(env, result, valid, payload)
        assert env.completed == index
    await _assert_settled(env, count=3, valid1_count=1, valid0_count=2)


@pytest.mark.scenario("S-VALID-INDEP")
async def test_api_valid_independent_of_payload(env):
    """valid=0/all-ones and valid=1/all-zeros contrast valid vs payload."""
    controls = [
        (0, _ones_payload()),
        (1, _zero_payload()),
    ]
    for valid, payload in controls:
        result = await env.apply(valid=valid, payload=payload)
        _assert_first_response(env, result, valid, payload)
        if valid == 1:
            assert all(value == 0 for value in result.actual_output["bits"].values())
    await _assert_settled(env, count=2, valid1_count=1, valid0_count=1)


@pytest.mark.scenario("S-PAYLOAD-DIRECTED")
async def test_api_payload_directed_boundaries(env):
    """All-zero, all-one and 301-bit walking-1/walking-0 payload boundaries."""
    vectors = [("all_zero", _zero_payload()), ("all_one", _ones_payload())]
    for field in PAYLOAD_FIELDS:
        for bit in range(field.width):
            walking_one = _zero_payload()
            walking_one[field.name] = 1 << bit
            vectors.append(("walking_one", walking_one))
    for field in PAYLOAD_FIELDS:
        for bit in range(field.width):
            walking_zero = _ones_payload()
            walking_zero[field.name] = ((1 << field.width) - 1) ^ (1 << bit)
            vectors.append(("walking_zero", walking_zero))
    assert len(vectors) == 2 + 2 * 301

    for payload_class, payload in vectors:
        result = await env.apply(
            valid=1, payload=payload, payload_class=payload_class
        )
        _assert_first_response(env, result, 1, payload)
    await _assert_settled(
        env,
        count=len(vectors),
        valid1_count=len(vectors),
        valid0_count=0,
    )


@pytest.mark.scenario("S-PAYLOAD-SWAP")
async def test_api_payload_swap_identity(env):
    """Distinguishable multi-vector payloads detect field swap/rename/shift."""
    vectors = _swap_distinct_vectors(count=6)
    _assert_field_sequences_distinct(vectors)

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


@pytest.mark.scenario("S-PAYLOAD-SAMECYCLE")
async def test_api_payload_same_cycle_follows_input(env):
    """A->B->A payload changes follow the current input with no delay/hold."""
    vector_a = _distinct_payload(salt=1)
    vector_b = _distinct_payload(salt=2)
    assert vector_a != vector_b

    for payload in (vector_a, vector_b, vector_a):
        result = await env.apply(
            valid=1, payload=payload, payload_class="samecycle_a_b_a"
        )
        _assert_first_response(env, result, 1, payload)
    await _assert_settled(env, count=3, valid1_count=3, valid0_count=0)


@pytest.mark.scenario("S-LEGAL-PORT-PRESSURE")
async def test_api_port_pressure_classification(env):
    """Port-pressure vectors are tagged and compared within the port boundary."""
    rng = random.Random(0x5A17)
    vectors = [
        (1, _zero_payload()),
        (1, _ones_payload()),
        (0, _zero_payload()),
        (0, _ones_payload()),
    ]
    for field in PAYLOAD_FIELDS:
        for bit in range(field.width):
            walking_one = _zero_payload()
            walking_one[field.name] = 1 << bit
            vectors.append((1, walking_one))
            walking_zero = _ones_payload()
            walking_zero[field.name] = ((1 << field.width) - 1) ^ (1 << bit)
            vectors.append((1, walking_zero))
    for index in range(16):
        valid = index & 1
        payload = {
            field.name: rng.getrandbits(field.width)
            for field in PAYLOAD_FIELDS
        }
        vectors.append((valid, payload))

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


@pytest.mark.scenario("S-OBS-EXPORT-MAP")
async def test_api_exported_field_map_all_compared(env):
    """All 44 exported output ports are observed and compared by field name."""
    assert len(PAYLOAD_FIELDS) == 43
    assert len(PAYLOAD_FIELD_NAMES) == 43
    assert sum(field.width for field in PAYLOAD_FIELDS) == 301
    assert tuple(field.name for field in env.checker.fields) == PAYLOAD_FIELD_NAMES
    assert tuple(field.width for field in env.checker.fields) == tuple(
        field.width for field in PAYLOAD_FIELDS
    )

    payload = _distinct_payload(salt=7)
    result = await env.apply(valid=1, payload=payload)
    _assert_first_response(env, result, 1, payload)
    assert result.payload_compared is True
    assert result.payload_fields_compared == PAYLOAD_FIELD_NAMES
    assert set(result.actual_output["bits"]) == set(PAYLOAD_FIELD_NAMES)
    assert result.expected_input["valid"] == 1
    await _assert_settled(env, count=1, valid1_count=1, valid0_count=0)
