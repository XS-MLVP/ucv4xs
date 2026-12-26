"""Positive and single-error self-checks for the SelectOldest environment.

These tests are marked selftest + envcheck: they verify the fixture, snapshot,
comparison, ownership and completion paths themselves, not DUT functional
requirements.  Each negative control injects one error at a known checkpoint
and expects the checker/completion path to reject it there.
"""

import pytest

from env import CheckMismatch
from env.bundle import ClaimConflictError, PAYLOAD_FIELDS, PayloadEncodingError


def _lane(**overrides):
    payload = {field: 0 for field in PAYLOAD_FIELDS}
    payload.update(overrides)
    return payload


def _distinct_lanes():
    return [
        _lane(valid=1, robIdx_flag=0, robIdx_value=0x10, robIdx_isFormer=0,
              vaddr=0x1000, gpaddr=0x2000),
        _lane(valid=1, robIdx_flag=0, robIdx_value=0x20, robIdx_isFormer=0,
              vaddr=0x1001, gpaddr=0x2001),
        _lane(valid=1, robIdx_flag=0, robIdx_value=0x30, robIdx_isFormer=0,
              vaddr=0x1002, gpaddr=0x2002),
        _lane(valid=1, robIdx_flag=0, robIdx_value=0x40, robIdx_isFormer=0,
              vaddr=0x1003, gpaddr=0x2003),
    ]


def _tie_lanes():
    return [
        _lane(valid=1, robIdx_flag=0, robIdx_value=0x55, robIdx_isFormer=0,
              vaddr=0x4000, gpaddr=0x5000),
        _lane(valid=1, robIdx_flag=0, robIdx_value=0x55, robIdx_isFormer=0,
              vaddr=0x4001, gpaddr=0x5001),
        _lane(valid=1, robIdx_flag=0, robIdx_value=0x55, robIdx_isFormer=0,
              vaddr=0x4002, gpaddr=0x5002),
        _lane(valid=1, robIdx_flag=0, robIdx_value=0x55, robIdx_isFormer=0,
              vaddr=0x4003, gpaddr=0x5003),
    ]


def _all_invalid_lanes():
    return [_lane(valid=0, vaddr=0x6000 + index, gpaddr=0x7000 + index)
            for index in range(4)]


@pytest.mark.selftest
@pytest.mark.envcheck
def test_positive_sampling_comparison_and_finish(env):
    """Legal controls compare through the real DUT and settle all obligations."""
    lanes = _distinct_lanes()
    sample = env.apply(lanes)
    expected = env.expected_for(lanes)
    assert expected["valid"] == 1 and expected["selected_index"] == 0
    assert sample.out_valid == 1
    assert sample.out_bits["vaddr"] == 0x1000
    assert sample.out_bits["robIdx_value"] == 0x10
    # The returned snapshot is immutable and is the exact checked snapshot.
    with pytest.raises(TypeError):
        sample.out_bits["vaddr"] = 0

    tie = _tie_lanes()
    tie_sample = env.apply(tie)
    tie_expected = env.expected_for(tie)
    assert tie_expected["selected_index"] == 3  # inferred right/highest tie rule
    assert tie_sample.out_valid == 1
    assert tie_sample.out_bits["vaddr"] == 0x4003
    # The earlier same-settle snapshot is a copy, not a live pin view.
    assert sample.out_bits["vaddr"] == 0x1000

    invalid_sample = env.apply(_all_invalid_lanes())
    assert invalid_sample.out_valid == 0

    assert env.applied_samples == 4
    assert env.checked_samples == 4
    assert env.checker.stats.samples_checked == 4
    assert env.checker.stats.valid_samples == 2
    assert env.checker.stats.invalid_samples == 2
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_wrong_payload_field(env):
    """A single flipped payload bit is rejected at the exact field/bit."""
    lanes = _distinct_lanes()
    expected = env.expected_for(lanes)
    actual = {
        "out_valid": expected["valid"],
        "out_bits": dict(expected["bits"]),
    }
    actual["out_bits"]["vaddr"] ^= 1
    with pytest.raises(CheckMismatch) as excinfo:
        env.checker.check(expected, actual)
    mismatch = excinfo.value.mismatches[0]
    assert mismatch["field"] == "vaddr"
    assert mismatch["bits"] == [0]
    assert mismatch["expected"] == expected["bits"]["vaddr"]
    assert mismatch["actual"] == expected["bits"]["vaddr"] ^ 1


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_wrong_valid(env):
    """A single wrong io_out_valid is rejected at the valid checkpoint."""
    expected = env.expected_for(_distinct_lanes())
    actual = {
        "out_valid": 0,
        "out_bits": dict(expected["bits"]),
    }
    with pytest.raises(CheckMismatch) as excinfo:
        env.checker.check(expected, actual)
    assert excinfo.value.mismatches[0]["field"] == "io_out_valid"
    assert excinfo.value.mismatches[0]["expected"] == 1
    assert excinfo.value.mismatches[0]["actual"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_completion_obligation_detects_unchecked_sample(env):
    """finish() must report an unchecked applied sample instead of clearing it."""
    env.reset()
    env.apply(_distinct_lanes(), check=False, sample_coverage=False)
    with pytest.raises(AssertionError) as excinfo:
        env.finish(require_all_checked=True)
    message = str(excinfo.value)
    assert "completion obligation" in message or "checked samples" in message
    assert env.closed


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_duplicate_claims_and_bad_payload(env):
    """Unique ownership and strict payload encoding are enforced before writes."""
    with pytest.raises(ClaimConflictError):
        env.bundle.claim_inputs("second-driver")
    with pytest.raises(ClaimConflictError):
        env.bundle.claim_outputs("second-monitor")
    with pytest.raises(PayloadEncodingError):
        env.bundle.validate_lane_payload({})
    bad = _lane(valid=1, vaddr=1 << 64)
    with pytest.raises(PayloadEncodingError):
        env.bundle.validate_lane_payload({k: v for k, v in bad.items() if k != "valid"})
    with pytest.raises(PayloadEncodingError):
        env.driver.drive_lanes([bad, bad, bad, bad])


@pytest.mark.selftest
@pytest.mark.envcheck
def test_oracle_error_algorithm_controls(env):
    """Representative wrong algorithms E1-E5 are rejected at exact fields."""
    def pair_lanes(a_over, b_over):
        lanes = [
            _lane(valid=1, robIdx_flag=0, robIdx_value=0x20, robIdx_isFormer=0,
                  vaddr=0x1000, gpaddr=0x2000),
            _lane(valid=1, robIdx_flag=1, robIdx_value=0x10, robIdx_isFormer=0,
                  vaddr=0x1001, gpaddr=0x2001),
            _lane(valid=0, robIdx_flag=0, robIdx_value=0xE2, robIdx_isFormer=0,
                  vaddr=0x1002, gpaddr=0x2002),
            _lane(valid=0, robIdx_flag=0, robIdx_value=0xE3, robIdx_isFormer=0,
                  vaddr=0x1003, gpaddr=0x2003),
        ]
        lanes[0].update(a_over)
        lanes[1].update(b_over)
        return lanes

    cases = [
        ("E1_ignore_flag",
         pair_lanes({}, {}),
         1),
        ("E2_flag_diff_value_eq_strict_gt",
         pair_lanes({"robIdx_flag": 0, "robIdx_value": 0x40},
                    {"robIdx_flag": 1, "robIdx_value": 0x40}),
         1),
        ("E3_ignore_isFormer_tie",
         pair_lanes({"robIdx_flag": 0, "robIdx_value": 0x40, "robIdx_isFormer": 1},
                    {"robIdx_flag": 0, "robIdx_value": 0x40, "robIdx_isFormer": 0}),
         1),
        ("E4_tie_select_left",
         pair_lanes({"robIdx_flag": 0, "robIdx_value": 0x55, "robIdx_isFormer": 0},
                    {"robIdx_flag": 0, "robIdx_value": 0x55, "robIdx_isFormer": 0}),
         0),
    ]
    for name, lanes, wrong_index in cases:
        handle = env.emit(lanes)
        env.accept(handle)
        response = env.response(handle)
        expected = env.expected_for(lanes)
        assert expected["valid"] == 1, name
        assert expected["selected_index"] != wrong_index, name
        wrong_expected = {
            "valid": 1,
            "selected_index": wrong_index,
            "bits": {field: lanes[wrong_index][field] for field in PAYLOAD_FIELDS},
        }
        actual = {"out_valid": response.valid, "out_bits": dict(response.payload)}
        mismatches = env.checker.compare(wrong_expected, actual)
        assert mismatches, name
        assert any(
            mismatch["field"] in ("vaddr", "gpaddr") for mismatch in mismatches
        ), name
        env.complete(handle, expected=expected)

    # E5: mixing an adjacent lane field into the observed payload is rejected.
    lanes = _distinct_lanes()
    handle = env.emit(lanes)
    env.accept(handle)
    response = env.response(handle)
    expected = env.expected_for(lanes)
    mixed = {"out_valid": response.valid, "out_bits": dict(response.payload)}
    mixed["out_bits"]["vaddr"] = lanes[1]["vaddr"]
    mismatches = env.checker.compare(expected, mixed)
    assert any(mismatch["field"] == "vaddr" for mismatch in mismatches)
    env.complete(handle, expected=expected)

    assert env.applied_samples == 6
    assert env.checked_samples == 6
    env.finish()
