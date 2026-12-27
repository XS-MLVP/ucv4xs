"""Qualification controls for S-COVER, using frozen synthetic pin observations."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.arbiter.coverage import ArbiterCoverage, CheckedSample, FieldProbe, SampleKind, SettledObservation


pytestmark = [pytest.mark.selftest, pytest.mark.scenario("S-COVER")]

PINS_A = (5, 6, 2, 1, 2, 0, 0, 1 << 255, 1 << 31, 7)
PINS_B = (8, 9, 3, 2, 1, 1, 3, 5, 0xFFFFFFFF, 8)
PINS_C = (9, 10, 1, 3, 0, 0, 6, 7, 0, 9)
COMMON = ("CK-API", "CK-SELECT", "CK-READY", "CK-ACCEPT")


def record(sequence, mask, ready, ready_mask, payload, *, lanes=None, kind=SampleKind.HISTORY,
           uid=None, probe=None, preempt=False, series=0):
    drove = [PINS_C] * 16
    for lane, pins in (lanes or {}).items():
        drove[lane] = pins
    checks = (*COMMON, "CK-PAYLOAD" if mask else "CK-EMPTY")
    if preempt:
        checks += ("CK-PREEMPT",)
    return CheckedSample(
        SettledObservation(sequence, series, True, mask, ready, drove, ready_mask, int(bool(mask)), payload),
        kind, tuple((check, True) for check in checks), uid, probe,
    )


def point(cov, group, name):
    return next(entry for entry in cov.reports()[group]["points"] if entry["name"] == name)["counts"]


def hits(cov, group, name):
    return {key for key, count in point(cov, group, name).items() if count}


def test_designated_accept_and_eligibility_classes():
    cov = ArbiterCoverage(capture=False)
    probe = FieldProbe("data", "walking_bit")
    cov.sample_checked(record(0, 0x8001, 1, 1, PINS_A, lanes={0: PINS_A},
                              kind=SampleKind.MASK_SWEEP, probe=probe))
    assert hits(cov, "COV-NORMAL", "winner_field_mode") == set()
    assert hits(cov, "COV-BOUNDARY", "mask_ready") == set()
    cov.sample_checked(record(1, 0x8001, 1, 1, PINS_A, lanes={0: PINS_A},
                              kind=SampleKind.SNAPSHOT, probe=probe))
    assert hits(cov, "COV-NORMAL", "winner_field_mode") == set()
    assert hits(cov, "COV-BOUNDARY", "mask_ready") == set()
    assert hits(cov, "COV-ERROR", "winner_sideband_ready") == {
        "0/respErr=2/1", "0/poison=7/1", "0/dataCheck=walking_bit/1",
    }
    cov.sample_checked(record(2, 0x8001, 0, 0, PINS_A, lanes={0: PINS_A}, probe=probe))
    cov.sample_checked(record(3, 0x8001, 1, 1, PINS_A, lanes={0: PINS_A}, uid=0, probe=probe))
    cov.sample_checked(record(4, 0xFFFF, 0, 0, PINS_B, lanes={0: PINS_B}, series=1))
    cov.sample_checked(record(5, 0xFFFF, 1, 1, PINS_B, lanes={0: PINS_B}, series=1, uid="full"))
    assert hits(cov, "COV-NORMAL", "winner_field_mode") == {"0/data/walking_bit"}
    assert hits(cov, "COV-BOUNDARY", "mask_ready") == {"8001/0", "8001/1", "ffff/0", "ffff/1"}
    assert hits(cov, "COV-BOUNDARY", "count_lowest_ready") == {"2/0/0", "2/0/1", "16/0/0", "16/0/1"}
    assert "0/dataCheck=one/0" in hits(cov, "COV-ERROR", "winner_sideband_ready")


@pytest.mark.parametrize("ready", [0, 1])
def test_idle_raw_and_transition_endpoints(ready):
    cov = ArbiterCoverage(capture=False)
    idle_readies = 0xFFFF if ready else 0
    cov.sample_checked(record(0, 0, ready, idle_readies, PINS_A, lanes={15: PINS_A}))
    cov.sample_checked(record(1, 0, ready, idle_readies, PINS_B, lanes={15: PINS_B}))
    cov.sample_checked(record(2, 0x0001, 1, 1, PINS_C, uid="single"))
    cov.sample_checked(record(3, 0, ready, idle_readies, PINS_A, lanes={15: PINS_A}))
    assert hits(cov, "COV-EMPTY", "idle_ready") == {str(ready)}
    assert hits(cov, "COV-EMPTY", "raw_change_ready") == {str(ready)}
    assert hits(cov, "COV-EMPTY", "empty_ready_direction") == {
        f"{ready}/empty_to_valid", f"{ready}/valid_to_empty",
    }


def test_ordered_preemption_uses_both_stalls():
    cov = ArbiterCoverage(capture=False)
    cov.sample_checked(record(0, 0x8000, 0, 0, PINS_A, lanes={15: PINS_A}, preempt=True))
    assert hits(cov, "COV-BOUNDARY", "old_new") == set()
    cov.sample_checked(record(1, 0x8001, 0, 0, PINS_B, lanes={0: PINS_B, 15: PINS_A}, preempt=True))
    assert hits(cov, "COV-BOUNDARY", "old_new") == {"15/0"}
    # Reverse arrival is the nonpreempting control. No ready-high release is fed.
    cov.sample_checked(record(2, 0x0001, 0, 0, PINS_B, lanes={0: PINS_B}, preempt=True, series=1))
    cov.sample_checked(record(3, 0x8001, 0, 0, PINS_B, lanes={0: PINS_B, 15: PINS_A}, preempt=True, series=1))
    assert hits(cov, "COV-BOUNDARY", "old_new") == {"15/0"}


@pytest.mark.parametrize("fault", ["failed", "missing", "unsettled", "broken_hold"])
def test_unqualified_stall_samples_earn_no_credit(fault):
    cov = ArbiterCoverage(capture=False)
    cov.sample_checked(record(0, 0x8000, 0, 0, PINS_A, lanes={15: PINS_A}, preempt=True))
    current = record(1, 0x8001, 0, 0, PINS_B, lanes={0: PINS_B, 15: PINS_A}, preempt=True)
    if fault in {"failed", "missing"}:
        remaining = tuple(pair for pair in current.comparisons if pair[0] != "CK-PAYLOAD")
        current = replace(current, comparisons=remaining + (("CK-PAYLOAD", False),) if fault == "failed" else remaining)
    elif fault == "unsettled":
        current = replace(current, observation=replace(current.observation, settled=False))
    else:
        current = record(1, 0x8001, 0, 0, PINS_B, lanes={0: PINS_B, 15: PINS_C}, preempt=True)
    before = cov.reports()
    cov.sample_checked(current)
    assert cov.reports() == before


def test_missing_preemption_comparison_on_first_stall():
    cov = ArbiterCoverage(capture=False)
    cov.sample_checked(record(0, 0x8000, 0, 0, PINS_A, lanes={15: PINS_A}))
    cov.sample_checked(record(1, 0x8001, 0, 0, PINS_B, lanes={0: PINS_B, 15: PINS_A}, preempt=True))
    assert hits(cov, "COV-BOUNDARY", "mask_ready") == {"8001/0"}
    assert hits(cov, "COV-BOUNDARY", "old_new") == set()


def test_excluded_endpoint_breaks_adjacency():
    cov = ArbiterCoverage(capture=False)
    cov.sample_checked(record(0, 0, 1, 0xFFFF, PINS_C))
    current = record(1, 0x0001, 1, 1, PINS_C, uid="first")
    cov.sample_checked(replace(current, observation=replace(current.observation, settled=False)))
    cov.sample_checked(record(2, 0x0001, 1, 1, PINS_C, uid="second"))
    assert hits(cov, "COV-EMPTY", "empty_ready_direction") == set()


def test_required_bin_inventory():
    cov = ArbiterCoverage(capture=False)
    expected_sizes = {
        "COV-NORMAL": {"winner_field_mode": 640},
        "COV-BOUNDARY": {"mask_ready": 242, "count_lowest_ready": 272, "old_new": 120},
        "COV-EMPTY": {"idle_ready": 2, "raw_change_ready": 2, "empty_ready_direction": 4},
        "COV-ERROR": {"winner_sideband_ready": 736},
    }
    assert {
        group: {entry["name"]: len(entry["counts"]) for entry in report["points"]}
        for group, report in cov.reports().items()
    } == expected_sizes
    feasible = set()
    pairs = set()
    for mask in range(1, 1 << 16):
        count = mask.bit_count()
        lowest = (mask ^ (mask - 1)).bit_length() - 1
        for ready in (0, 1):
            feasible.add(f"{count}/{lowest}/{ready}")
            if count in (2, 16):
                pairs.add(f"{mask:04x}/{ready}")
    assert set(point(cov, "COV-BOUNDARY", "count_lowest_ready")) == feasible
    assert set(point(cov, "COV-BOUNDARY", "mask_ready")) == pairs
    assert set(point(cov, "COV-BOUNDARY", "old_new")) == {
        f"{old}/{new}" for old in range(16) for new in range(old)
    }


def test_accept_probe_intent_and_replay():
    cov = ArbiterCoverage(capture=False)
    normal = ("COV-NORMAL", "winner_field_mode")
    accepted = record(0, 1, 1, 1, PINS_B, lanes={0: PINS_B}, uid="first",
                      probe=FieldProbe("traceTag", "walking_bit"))
    cov.sample_checked(accepted)
    cov.sample_checked(accepted)
    assert hits(cov, *normal) == {"0/traceTag/walking_bit"}
    assert point(cov, *normal)["0/traceTag/walking_bit"] == 1
    cov.sample_checked(replace(accepted, observation=replace(accepted.observation, sequence=1),
                               accepted_uid="second", field_probe=FieldProbe("traceTag", "zero")))
    assert hits(cov, *normal) == {"0/traceTag/walking_bit"}


def test_contention_accept_does_not_witness_empty_to_singleton():
    cov = ArbiterCoverage(capture=False)
    cov.sample_checked(record(0, 0, 1, 0xFFFF, PINS_C))
    cov.sample_checked(record(1, 0x8001, 1, 1, PINS_A, lanes={0: PINS_A}, uid="first"))
    assert hits(cov, "COV-BOUNDARY", "mask_ready") == {"8001/1"}
    assert hits(cov, "COV-EMPTY", "empty_ready_direction") == set()
