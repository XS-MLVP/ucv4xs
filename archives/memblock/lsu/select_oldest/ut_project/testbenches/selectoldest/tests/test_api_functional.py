"""Real-DUT transaction-API functional scenarios for SelectOldest.

Each test drives a complete four-lane request through the environment facade
(emit -> accept -> response -> complete -> finish), reads the first immediate
combinational response snapshot, compares it with the independent candidate
model or scenario property, and settles every completion obligation.  Tests
are marked api and link to existing verification-specification scenario IDs.
"""

from __future__ import annotations

import pytest

from env.bundle import EXPORTED_EXCEPTION_VEC_BITS, EXPECTED_PORT_NAMES, PAYLOAD_FIELDS
from model import expected_from_inputs, is_older
from transactions import SelectVector


def _lane(valid, **overrides):
    payload = {field: 0 for field in PAYLOAD_FIELDS}
    payload.update(overrides)
    lane = {"valid": int(valid)}
    lane.update(payload)
    return lane


def _identity_lane(index, valid=1, **overrides):
    base = {
        "robIdx_flag": 0,
        "robIdx_value": 0x10 + 0x10 * index,
        "robIdx_isFormer": 0,
        "vaddr": 0x1000 + index,
        "gpaddr": 0x2000 + index,
    }
    base.update(overrides)
    return _lane(valid, **base)


def _tx(env, lanes, expected=None):
    """Run one complete transaction lifecycle and assert every contract phase."""
    vector = SelectVector(tuple(lanes))
    if expected is None:
        expected = expected_from_inputs(vector.as_mappings())
    else:
        expected = dict(expected)

    before_checked = env.checked_samples
    handle = env.emit(vector)
    assert handle.phase == "emitted"
    assert handle.emitted and not handle.accepted and not handle.responded
    assert env.outstanding_count == 1

    env.accept(handle)
    assert handle.phase == "accepted"
    assert handle.accepted and not handle.responded
    assert handle.response is None

    response = env.response(handle)
    assert handle.phase == "responded"
    assert handle.responded and not handle.completed
    assert env.response_of(handle) is response

    sample = env.complete(handle, expected=expected)
    assert handle.phase == "completed"
    assert handle.completed and handle.checked
    assert env.outstanding_count == 0
    assert env.checked_samples == before_checked + 1
    assert env.applied_samples == env.checked_samples
    assert response.valid == int(expected["valid"])
    if int(expected["valid"]) == 1:
        assert dict(response.payload) == dict(expected["bits"])
    return handle, response, sample


def _finish(env, expected_transactions):
    """Assert the bounded completion obligation and release the environment."""
    assert env.outstanding_count == 0
    assert env.applied_samples == env.checked_samples
    assert env.checker.stats.samples_checked == env.checked_samples
    assert env.checked_samples == expected_transactions + 1  # + fixture reset
    env.finish()
    assert env.closed


@pytest.mark.api
@pytest.mark.scenario("S-VALID-MASK")
def test_valid_mask_exhaustive_or(env):
    """Exhaust all 16 valid masks; io_out_valid equals the independent OR."""
    samples = 0
    for mask in range(16):
        lanes = [
            _identity_lane(
                index,
                valid=(mask >> index) & 1,
                vaddr=0x1100 + index,
                gpaddr=0x2100 + index,
            )
            for index in range(4)
        ]
        expected = expected_from_inputs(SelectVector(tuple(lanes)).as_mappings())
        assert expected["valid"] == (1 if mask else 0)
        _tx(env, lanes, expected)
        samples += 1
    _finish(env, samples)


@pytest.mark.api
@pytest.mark.scenario("S-PAIR-SELECT")
def test_unique_valid_pair_selection(env):
    """Each fixed pair observes left/right/predicate true/false/invalid."""
    cases = [
        (0, 1, 0, {"robIdx_value": 0x10}, {"robIdx_value": 0x30}, 0),
        (0, 0, 1, {"robIdx_value": 0x10}, {"robIdx_value": 0x30}, 1),
        (0, 1, 1, {"robIdx_value": 0x10}, {"robIdx_value": 0x30}, 0),
        (0, 1, 1, {"robIdx_value": 0x30}, {"robIdx_value": 0x10}, 1),
        (1, 1, 0, {"robIdx_value": 0x10}, {"robIdx_value": 0x30}, 2),
        (1, 0, 1, {"robIdx_value": 0x10}, {"robIdx_value": 0x30}, 3),
        (1, 1, 1, {"robIdx_value": 0x10}, {"robIdx_value": 0x30}, 2),
        (1, 1, 1, {"robIdx_value": 0x30}, {"robIdx_value": 0x10}, 3),
        (0, 0, 0, {"robIdx_value": 0x10}, {"robIdx_value": 0x30}, None),
        (1, 0, 0, {"robIdx_value": 0x10}, {"robIdx_value": 0x30}, None),
    ]
    samples = 0
    for pair, left_valid, right_valid, left_ov, right_ov, select in cases:
        left_idx = 2 * pair
        right_idx = left_idx + 1
        lanes = []
        for index in range(4):
            if index == left_idx:
                lanes.append(_identity_lane(index, valid=left_valid, **left_ov))
            elif index == right_idx:
                lanes.append(_identity_lane(index, valid=right_valid, **right_ov))
            else:
                lanes.append(
                    _identity_lane(
                        index,
                        valid=0,
                        robIdx_value=0xE0 + index,
                        vaddr=0x1A00 + index,
                        gpaddr=0x2A00 + index,
                    )
                )
        expected = expected_from_inputs(SelectVector(tuple(lanes)).as_mappings())
        if select is None:
            assert expected["valid"] == 0
            assert expected["selected_index"] is None
        else:
            assert expected["valid"] == 1
            assert expected["selected_index"] == select
        _tx(env, lanes, expected)
        samples += 1
    _finish(env, samples)


@pytest.mark.api
@pytest.mark.scenario("S-TREE-OLDEST")
def test_halving_tree_winner_and_group_boundaries(env):
    """Cover each winning index and left/right/group predicate boundaries."""
    cases = [
        ("idx0", 0xF, [0x10, 0x20, 0x30, 0x40], 0),
        ("idx1", 0xF, [0x20, 0x10, 0x30, 0x40], 1),
        ("idx2", 0xF, [0x30, 0x40, 0x10, 0x20], 2),
        ("idx3", 0xF, [0x40, 0x30, 0x20, 0x10], 3),
        ("left_group_only", 0b0011, [0x30, 0x10, 0x20, 0x40], 1),
        ("right_group_only", 0b1100, [0x10, 0x20, 0x40, 0x30], 3),
        ("group_pred_true", 0b0101, [0x10, 0x20, 0x30, 0x40], 0),
        ("group_pred_false", 0b0101, [0x30, 0x20, 0x10, 0x40], 2),
        ("cross_group_pairs", 0b1010, [0x00, 0x10, 0x00, 0x30], 1),
    ]
    samples = 0
    for _name, mask, values, selected in cases:
        lanes = [
            _identity_lane(
                index,
                valid=(mask >> index) & 1,
                robIdx_value=values[index],
                vaddr=0x1200 + index,
                gpaddr=0x2200 + index,
            )
            for index in range(4)
        ]
        expected = expected_from_inputs(SelectVector(tuple(lanes)).as_mappings())
        assert expected["valid"] == 1
        assert expected["selected_index"] == selected
        _, response, _ = _tx(env, lanes, expected)
        assert response.payload["robIdx_flag"] == lanes[selected]["robIdx_flag"]
        assert response.payload["robIdx_value"] == lanes[selected]["robIdx_value"]
        assert response.payload["robIdx_isFormer"] == lanes[selected]["robIdx_isFormer"]
        samples += 1
    _finish(env, samples)


def _compare_lanes(flag_a, flag_b, value_a, value_b, former_a, former_b):
    lanes = [
        _identity_lane(
            0,
            valid=1,
            robIdx_flag=flag_a,
            robIdx_value=value_a,
            robIdx_isFormer=former_a,
            vaddr=0x1300,
            gpaddr=0x2300,
        ),
        _identity_lane(
            1,
            valid=1,
            robIdx_flag=flag_b,
            robIdx_value=value_b,
            robIdx_isFormer=former_b,
            vaddr=0x1301,
            gpaddr=0x2301,
        ),
    ]
    for index in (2, 3):
        lanes.append(
            _identity_lane(
                index,
                valid=0,
                robIdx_value=0xD0 + index,
                vaddr=0x1B00 + index,
                gpaddr=0x2B00 + index,
            )
        )
    return lanes


@pytest.mark.api
@pytest.mark.scenario("S-COMPARE-PRED")
def test_compare_predicate_classes_and_value_boundaries(env):
    """Cover flag/value/isFormer cross product plus value boundaries."""
    samples = 0
    value_pairs = {"lt": (0x10, 0x20), "eq": (0x40, 0x40), "gt": (0x30, 0x20)}
    for flag_a in (0, 1):
        for flag_b in (0, 1):
            for _rel, (value_a, value_b) in value_pairs.items():
                for former_a in (0, 1):
                    for former_b in (0, 1):
                        lanes = _compare_lanes(
                            flag_a, flag_b, value_a, value_b, former_a, former_b
                        )
                        expected = expected_from_inputs(
                            SelectVector(tuple(lanes)).as_mappings()
                        )
                        left_wins = is_older(lanes[0], lanes[1])
                        assert expected["selected_index"] == (0 if left_wins else 1)
                        _tx(env, lanes, expected)
                        samples += 1

    boundary_pairs = [
        (0x00, 0x01),
        (0x01, 0x7F),
        (0x7F, 0x80),
        (0x80, 0xFE),
        (0xFE, 0xFF),
        (0xFF, 0x00),
    ]
    for flag_pair in ((0, 0), (0, 1)):
        for former_pair in ((0, 0), (1, 0)):
            for value_a, value_b in boundary_pairs:
                lanes = _compare_lanes(
                    flag_pair[0],
                    flag_pair[1],
                    value_a,
                    value_b,
                    former_pair[0],
                    former_pair[1],
                )
                expected = expected_from_inputs(SelectVector(tuple(lanes)).as_mappings())
                left_wins = is_older(lanes[0], lanes[1])
                assert expected["selected_index"] == (0 if left_wins else 1)
                _tx(env, lanes, expected)
                samples += 1
    _finish(env, samples)


@pytest.mark.api
@pytest.mark.scenario("S-TIE-RIGHT")
def test_tie_direction_pair_cross_and_four_way(env):
    """Two-lane, cross-pair and four-lane full robIdx ties select right/highest."""
    rob = (0, 0x55, 0)
    cases = [
        ("pair_01_tie", 0b0011, 1),
        ("pair_23_tie", 0b1100, 3),
        ("cross_pair_tie_02", 0b0101, 2),
        ("cross_pair_tie_13", 0b1010, 3),
        ("four_way_tie", 0b1111, 3),
    ]
    samples = 0
    for _name, mask, selected in cases:
        lanes = [
            _identity_lane(
                index,
                valid=(mask >> index) & 1,
                robIdx_flag=rob[0],
                robIdx_value=rob[1],
                robIdx_isFormer=rob[2],
                vaddr=0x1400 + index,
                gpaddr=0x2400 + index,
            )
            for index in range(4)
        ]
        expected = expected_from_inputs(SelectVector(tuple(lanes)).as_mappings())
        assert expected["valid"] == 1
        assert expected["selected_index"] == selected
        _, response, _ = _tx(env, lanes, expected)
        assert response.payload["vaddr"] == 0x1400 + selected
        samples += 1
    _finish(env, samples)


def _rich_lane(index, rob_value):
    mask64 = (1 << 64) - 1
    exception_values = {
        f"exceptionVec_{bit}": 1 if ((bit + index) % 2 == 0) else 0
        for bit in EXPORTED_EXCEPTION_VEC_BITS
    }
    return _lane(
        1,
        robIdx_flag=[0, 1, 1, 0][index],
        robIdx_value=rob_value,
        robIdx_isFormer=[0, 1, 0, 1][index],
        vaddr=(0x0123456789ABCDEF + index * 0x1111111111111111) & mask64,
        vaNeedExt=index & 1,
        isHyper=(index >> 1) & 1,
        gpaddr=(0xFEDCBA9876543210 - index * 0x0101010101010101) & mask64,
        isForVSnonLeafPTE=1 if index in (0, 3) else 0,
        **exception_values,
    )


@pytest.mark.api
@pytest.mark.scenario("S-PAYLOAD-ALL")
def test_all_151_payload_bits_propagate_for_each_winning_lane(env):
    """All four lanes win in turn with distinct exported field values."""
    target_values = [
        (0, [0xFF, 0x01, 0x03, 0x02]),
        (1, [0x00, 0x01, 0x03, 0x02]),
        (2, [0x02, 0x04, 0x03, 0x01]),
        (3, [0x04, 0x01, 0x02, 0x03]),
    ]
    samples = 0
    start_bits = env.checker.stats.bits_compared
    for target, values in target_values:
        lanes = [_rich_lane(index, values[index]) for index in range(4)]
        expected = expected_from_inputs(SelectVector(tuple(lanes)).as_mappings())
        assert expected["valid"] == 1
        assert expected["selected_index"] == target
        before_fields = env.checker.stats.fields_compared
        before_bits = env.checker.stats.bits_compared
        _, response, _ = _tx(env, lanes, expected)
        assert env.checker.stats.fields_compared - before_fields == len(PAYLOAD_FIELDS)
        assert env.checker.stats.bits_compared - before_bits == 151
        for field in PAYLOAD_FIELDS:
            assert response.payload[field] == lanes[target][field]
        samples += 1
    assert env.checker.stats.bits_compared - start_bits == samples * 151
    _finish(env, samples)


def _base_boundary_lanes():
    return [
        _identity_lane(
            index,
            valid=1,
            vaddr=0x1500 + index,
            gpaddr=0x2500 + index,
        )
        for index in range(4)
    ]


def _tx_selected_lane0(env, lanes):
    expected = expected_from_inputs(SelectVector(tuple(lanes)).as_mappings())
    assert expected["valid"] == 1
    assert expected["selected_index"] == 0
    return _tx(env, lanes, expected)


@pytest.mark.api
@pytest.mark.scenario("S-PAYLOAD-BOUNDARY")
def test_payload_field_boundary_patterns_on_selected_lane(env):
    """Cover 64/8/1-bit boundary patterns and all 151 compared bits per sample."""
    mask64 = (1 << 64) - 1
    samples = 0

    patterns = [
        0,
        mask64,
        0x5555555555555555,
        0xAAAAAAAAAAAAAAAA,
        1 << 0,
        1 << 31,
        1 << 63,
    ]
    for pattern in patterns:
        lanes = _base_boundary_lanes()
        lanes[0].update(vaddr=pattern, gpaddr=pattern)
        _tx_selected_lane0(env, lanes)
        samples += 1

    for rob_value in (0x00, 0xFF, 0x55, 0xAA):
        lanes = _base_boundary_lanes()
        lanes[0].update(robIdx_flag=1, robIdx_value=rob_value, robIdx_isFormer=0)
        for index in (1, 2, 3):
            lanes[index].update(robIdx_flag=0, robIdx_value=0x00, robIdx_isFormer=0)
        _tx_selected_lane0(env, lanes)
        samples += 1

    # Exception bit classes: all-zero, all-one and each exported bit one-hot.
    lanes = _base_boundary_lanes()
    _tx_selected_lane0(env, lanes)
    samples += 1

    lanes = _base_boundary_lanes()
    for bit in EXPORTED_EXCEPTION_VEC_BITS:
        lanes[0][f"exceptionVec_{bit}"] = 1
    _tx_selected_lane0(env, lanes)
    samples += 1

    for bit in EXPORTED_EXCEPTION_VEC_BITS:
        lanes = _base_boundary_lanes()
        lanes[0][f"exceptionVec_{bit}"] = 1
        _tx_selected_lane0(env, lanes)
        samples += 1

    # Single-bit fields cover the one state; the base samples cover zero.
    for field in ("vaNeedExt", "isHyper", "isForVSnonLeafPTE", "robIdx_isFormer"):
        lanes = _base_boundary_lanes()
        lanes[0][field] = 1
        _tx_selected_lane0(env, lanes)
        samples += 1

    assert env.checker.stats.bits_compared == samples * 151
    _finish(env, samples)


@pytest.mark.api
@pytest.mark.scenario("S-INVALID-CYCLE")
def test_all_invalid_output_valid_zero_and_bits_observation_only(env):
    """All-invalid checks valid=0 by OR property; bits stay observation-only."""
    lanes = [
        _identity_lane(
            0, valid=0, robIdx_value=0x50, vaddr=0x3000, gpaddr=0x4000
        ),
        _identity_lane(
            1, valid=0, robIdx_value=0x51, vaddr=0x3001, gpaddr=0x4001
        ),
        _identity_lane(
            2, valid=0, robIdx_value=0x52, vaddr=0x3002, gpaddr=0x4002
        ),
        _identity_lane(
            3,
            valid=0,
            robIdx_value=0x53,
            vaddr=0x3003,
            gpaddr=0x4003,
            exceptionVec_23=1,
            isHyper=1,
        ),
    ]
    before_invalid = env.checker.stats.invalid_samples
    before_bits = env.checker.stats.bits_compared
    _, response, _ = _tx(env, lanes, expected={"valid": 0})
    assert response.valid == 0
    assert env.checker.stats.invalid_samples == before_invalid + 1
    assert env.checker.stats.bits_compared == before_bits
    observation = env.checker.stats.invalid_observations[-1]
    assert observation["out_valid"] == 0
    assert isinstance(observation["out_bits_equals_in3"], bool)
    _finish(env, 1)


@pytest.mark.api
@pytest.mark.scenario("S-INTERFACE-COMP")
def test_combinational_interface_repeat_and_switch(env):
    """No clock/reset/ready; repeated eval matches and switching has no history."""
    metadata = dict(env.bundle.metadata)
    keys = set(env.dut.xport.GetKeys())
    assert metadata["has_clock"] is False
    assert metadata["has_reset"] is False
    assert metadata["has_ready"] is False
    assert "clock" not in keys and "reset" not in keys
    assert not any(key.endswith("_ready") for key in keys)
    assert keys == set(EXPECTED_PORT_NAMES)
    assert metadata["port_count"] == len(EXPECTED_PORT_NAMES)
    assert metadata["payload_width"] == 151

    lanes_a = [
        _identity_lane(
            index,
            valid=1,
            robIdx_value=[0x10, 0x20, 0x30, 0x40][index],
            vaddr=0x0A00 + index,
            gpaddr=0x0B00 + index,
        )
        for index in range(4)
    ]
    lanes_b = [
        _identity_lane(
            index,
            valid=1,
            robIdx_value=[0x40, 0x30, 0x20, 0x10][index],
            vaddr=0x0C00 + index,
            gpaddr=0x0D00 + index,
        )
        for index in range(4)
    ]
    expected_a = expected_from_inputs(SelectVector(tuple(lanes_a)).as_mappings())
    expected_b = expected_from_inputs(SelectVector(tuple(lanes_b)).as_mappings())
    assert expected_a["selected_index"] == 0
    assert expected_b["selected_index"] == 3

    _, response_a1, _ = _tx(env, lanes_a, expected_a)
    first_a = response_a1.to_dict()

    # Repeated evaluation of the same stable input vector: the response must be
    # identical and the independent checker must compare the repeated sample
    # again (exercises the repeated_eval interface coverage bin).
    before_checked = env.checked_samples
    repeated = env.observe()
    assert repeated.out_valid == response_a1.valid
    assert dict(repeated.out_bits) == dict(response_a1.payload)
    assert env.checked_samples == before_checked + 1
    assert env.checker.stats.samples_checked == env.checked_samples
    assert env.applied_samples == env.checked_samples

    # Switch to a distinct second input vector: output follows current input.
    _, response_b, _ = _tx(env, lanes_b, expected_b)
    assert response_b.to_dict()["out_valid"] == expected_b["valid"]
    assert response_b.payload["vaddr"] == 0x0C03
    assert response_b.to_dict() != first_a

    # Switch back to the first vector: no history hold from the second vector.
    _, response_a2, _ = _tx(env, lanes_a, expected_a)
    assert response_a2.to_dict() == first_a
    _finish(env, 4)
