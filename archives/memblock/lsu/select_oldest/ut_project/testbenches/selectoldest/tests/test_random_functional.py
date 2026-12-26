"""Constrained-random real-DUT scenarios for SelectOldest.

Each test derives its pseudo-random stream directly from the RunToffee
requested seed exposed by the `ut_seed` fixture, drives complete four-lane
vectors through the transaction API, and compares the captured combinational
response against the independent candidate model.  Random sampling supplements
the large port-syntax input space (2^(4x152)); it never replaces the directed
equivalence-class and boundary tests.
"""

from __future__ import annotations

import random

import pytest

from env.bundle import FIELD_WIDTHS, PAYLOAD_FIELDS
from model import expected_from_inputs, is_older
from transactions import SelectVector


def _lane(valid, payload):
    lane = {"valid": int(valid)}
    lane.update(payload)
    return lane


def _random_payload(rng):
    return {field: rng.getrandbits(FIELD_WIDTHS[field]) for field in PAYLOAD_FIELDS}


def _random_rob_idx(rng):
    return {
        "robIdx_flag": rng.getrandbits(1),
        "robIdx_value": rng.getrandbits(8),
        "robIdx_isFormer": rng.getrandbits(1),
    }


def _seed_wiring(request, ut_seed):
    declared = dict(request.node.user_properties).get("toffee_ut_seed")
    assert declared == ut_seed, (
        f"declared fixture seed {declared} != requested seed {ut_seed}"
    )
    return ut_seed


def _run_vector(env, lanes):
    vector = SelectVector(tuple(lanes))
    expected = expected_from_inputs(vector.as_mappings())
    before_checked = env.checked_samples
    handle = env.emit(vector)
    env.accept(handle)
    response = env.response(handle)
    env.complete(handle, expected=expected)
    assert handle.completed and env.outstanding_count == 0
    assert env.checked_samples == before_checked + 1
    assert env.applied_samples == env.checked_samples
    assert response.valid == int(expected["valid"])
    if int(expected["valid"]) == 1:
        assert dict(response.payload) == dict(expected["bits"])
    return expected


def _finish(env, samples):
    assert env.outstanding_count == 0
    assert env.applied_samples == env.checked_samples
    assert env.checker.stats.samples_checked == env.checked_samples
    assert env.checked_samples == samples + 1  # + fixture reset
    env.finish()
    assert env.closed


@pytest.mark.random
@pytest.mark.scenario("S-TREE-OLDEST")
def test_random_tree_oldest_selection(env, ut_seed, request):
    """Random 4-lane robIdx triples and valid masks through the halving tree."""
    seed = _seed_wiring(request, ut_seed)
    rng = random.Random(seed)
    winners = set()
    triples = set()
    samples = 0
    for _ in range(64):
        mask = rng.randrange(1, 16)
        lanes = []
        for index in range(4):
            payload = _random_payload(rng)
            payload.update(_random_rob_idx(rng))
            lanes.append(_lane((mask >> index) & 1, payload))
            triples.add(
                (
                    payload["robIdx_flag"],
                    payload["robIdx_value"],
                    payload["robIdx_isFormer"],
                )
            )
        expected = _run_vector(env, lanes)
        assert expected["valid"] == 1
        winners.add(expected["selected_index"])
        samples += 1
    assert winners == {0, 1, 2, 3}
    assert len(triples) >= 64
    print(
        f"seed={seed} samples={samples} winners={sorted(winners)} "
        f"distinct_triples={len(triples)}"
    )
    _finish(env, samples)


@pytest.mark.random
@pytest.mark.scenario("S-COMPARE-PRED")
def test_random_compare_predicate_pairs(env, ut_seed, request):
    """Stratified random predicate classes with random values and payloads."""
    seed = _seed_wiring(request, ut_seed)
    rng = random.Random(seed)
    classes = set()
    value_pairs = set()
    samples = 0
    for flag_rel in (0, 1):
        for value_rel in ("lt", "eq", "gt"):
            for former_a in (0, 1):
                for former_b in (0, 1):
                    pair = rng.randrange(2)
                    flag_a = rng.getrandbits(1)
                    flag_b = flag_a ^ flag_rel
                    if value_rel == "lt":
                        value_a = rng.randrange(0, 255)
                        value_b = rng.randrange(value_a + 1, 256)
                    elif value_rel == "gt":
                        value_b = rng.randrange(0, 255)
                        value_a = rng.randrange(value_b + 1, 256)
                    else:
                        value_a = rng.getrandbits(8)
                        value_b = value_a
                    left = 2 * pair
                    right = left + 1
                    lanes = []
                    for index in range(4):
                        payload = _random_payload(rng)
                        if index == left:
                            payload.update(
                                robIdx_flag=flag_a,
                                robIdx_value=value_a,
                                robIdx_isFormer=former_a,
                            )
                            lanes.append(_lane(1, payload))
                        elif index == right:
                            payload.update(
                                robIdx_flag=flag_b,
                                robIdx_value=value_b,
                                robIdx_isFormer=former_b,
                            )
                            lanes.append(_lane(1, payload))
                        else:
                            payload.update(_random_rob_idx(rng))
                            lanes.append(_lane(0, payload))
                    expected = _run_vector(env, lanes)
                    left_wins = is_older(lanes[left], lanes[right])
                    assert expected["selected_index"] == (left if left_wins else right)
                    classes.add((flag_rel, value_rel, former_a, former_b))
                    value_pairs.add((value_a, value_b))
                    samples += 1
    assert len(classes) == 24
    assert len(value_pairs) >= 16
    print(
        f"seed={seed} samples={samples} classes={len(classes)} "
        f"distinct_value_pairs={len(value_pairs)}"
    )
    _finish(env, samples)


@pytest.mark.random
@pytest.mark.scenario("S-TIE-RIGHT")
def test_random_tie_vectors(env, ut_seed, request):
    """Random common robIdx triples and masks with two or more tied lanes."""
    seed = _seed_wiring(request, ut_seed)
    rng = random.Random(seed)
    masks = [0b0011, 0b1100, 0b0101, 0b1010, 0b0111, 0b1111]
    triples = set()
    samples = 0
    for _ in range(4):
        for mask in masks:
            common = _random_rob_idx(rng)
            triples.add(
                (
                    common["robIdx_flag"],
                    common["robIdx_value"],
                    common["robIdx_isFormer"],
                )
            )
            lanes = []
            for index in range(4):
                payload = _random_payload(rng)
                payload.update(common)
                lanes.append(_lane((mask >> index) & 1, payload))
            expected = _run_vector(env, lanes)
            valid_indices = [index for index in range(4) if (mask >> index) & 1]
            assert expected["valid"] == 1
            assert expected["selected_index"] == max(valid_indices)
            samples += 1
    assert len(triples) >= 12
    print(
        f"seed={seed} samples={samples} distinct_tie_triples={len(triples)}"
    )
    _finish(env, samples)


@pytest.mark.random
@pytest.mark.scenario("S-PAYLOAD-ALL")
def test_random_payload_propagation(env, ut_seed, request):
    """Random 151-bit payloads across random winning lanes, all bits compared."""
    seed = _seed_wiring(request, ut_seed)
    rng = random.Random(seed)
    selected_seen = set()
    samples = 0
    for _ in range(48):
        mask = rng.randrange(1, 16)
        lanes = []
        for index in range(4):
            payload = _random_payload(rng)
            payload.update(_random_rob_idx(rng))
            lanes.append(_lane((mask >> index) & 1, payload))
        before_bits = env.checker.stats.bits_compared
        expected = _run_vector(env, lanes)
        assert env.checker.stats.bits_compared - before_bits == 151
        assert expected["valid"] == 1
        selected_seen.add(expected["selected_index"])
        samples += 1
    assert selected_seen == {0, 1, 2, 3}
    print(
        f"seed={seed} samples={samples} selected={sorted(selected_seen)} "
        f"bits_compared={env.checker.stats.bits_compared}"
    )
    _finish(env, samples)
