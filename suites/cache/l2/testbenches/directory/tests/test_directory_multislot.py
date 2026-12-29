"""Source and native tests for reviewed Directory multi-slot histories."""

from dataclasses import replace
from types import MappingProxyType

import pytest

from suites.cache.l2.testbenches.directory.env.multislot_source import load_multislot_history, multislot_replay


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize("count", [14, 15])
def test_multislot_producer_bindings(count):
    accepted_a, frames, accepts, returns, writes, holds = load_multislot_history(count)
    assert len(accepted_a) == count + 1
    assert len(frames[1187]) == count + 1
    assert len(accepts) == len(returns) == 2 * (count + 1) + 1
    assert len(holds) == 2 * (count + 1)
    assert 1206 in writes


@pytest.mark.scenario("S-RESP-REFILL", "S-WRITE-PAIR")
@pytest.mark.uncertain(
    reason="Checks qualified cold installs and reply identity under reviewed distinct-set histories. "
           "Victim priority, same-set exclusion/retry and general parent integration remain open.",
    reference="operator_inputs/directory-multislot-20261224/review.md",
)
@pytest.mark.parametrize("count", [14, 15])
async def test_multislot_native_history(directory_env, count):
    await directory_env.replay_multislot(multislot_replay(count))


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(("fault", "message"), [
    ("wrong-id", "replacement id mismatch"),
    ("wrong-set", "replacement set mismatch"),
    ("hold-repeated", "unexpected replacement valid"),
], ids=["wrong-id", "wrong-set", "hold-repeated"])
async def test_multislot_checker_rejects_wrong_feedback(directory_env, fault, message):
    pending = None

    def inject(sample):
        nonlocal pending
        if sample.replacement is not None and sample.replacement["id"] == 1:
            fields = dict(sample.replacement)
            if fault == "wrong-id":
                fields["id"] = 0
            elif fault == "wrong-set":
                fields["set"] = 1
            else:
                pending = sample.replacement
            return replace(sample, replacement=MappingProxyType(fields))
        if pending is not None and sample.replacement_hold:
            return replace(sample, replacement=pending, edge=replace(sample.edge, replacement_valid=True))
        return sample

    directory_env.set_selftest_filter(inject)
    with pytest.raises(AssertionError, match=message):
        await directory_env.replay_multislot(multislot_replay(14))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_occupancy_window_source_controls():
    from suites.cache.l2.testbenches.directory.env.occupancy_source import historical_occupancy_control, multislot_occupancy_windows

    reports = multislot_occupancy_windows()
    assert sum(report["refill"] for report, _ in reports.values()) == 16
    assert not any(report["refill_witness"] or report["unbound"] for report, _ in reports.values())

    b_read, _ = reports[1184]
    assert b_read["accepted"] and not b_read["refill"]
    held_probe, _ = reports[1190]
    assert not held_probe["accepted"]
    assert held_probe["unpaired"] == ((15, 0, 0, 8200, 0x633, 1182, (1080, 1080)),)
    assert not held_probe["other"]
    assert 14 in held_probe["unqualified"] and not held_probe["duplicate_ways"]

    warm, stage, _ = historical_occupancy_control("cross", 1186)
    assert warm["accepted"] and not warm["refill"] and not warm["same_ways"]
    assert stage[:4] == ("hit", 12, 8256, 0)
    cold, stage, entries = historical_occupancy_control("data0", 1108)
    assert cold["refill"] and cold["unqualified"] == (0,) and not cold["same_ways"]
    assert entries[12, 0][0] == 8257
    assert stage == ("bubble",)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_occupancy_window_classifier_controls():
    from suites.cache.l2.testbenches.directory.env.occupancy_source import OldWayOrigin, classify_window, prior_entries

    a = 8200 << 18
    b = 8201 << 18
    other = b | (1 << 8)
    meta = (0, 2, 1, 0, 0, 0, 1, 0, 0, 0)
    dead = (0,) * len(meta)
    writes = {
        2: ((1, 0, 2, 8200), (1, 0, 2, *meta)),
        3: ((1, 0, 128, 8201), (1, 0, 128, *meta)),
        4: ((1, 1, 2, 8201), (1, 1, 2, *meta)),
        10: (None, (1, 0, 2, *dead)),
    }
    entries = prior_entries(writes, 10)
    assert (0, 1) in entries and (0, 1) not in prior_entries(writes, 11)
    refill = (1, 1, 0, 8202, 255, 1, 5, 3, 0, 1, 0, 0, 0)
    slots = {2: (2, 0, 8200, 1, 8200, 1, 0), 3: (1, 0, 8201, 1, 8200, 0, 1),
             4: (2, 1, 8201, 1, 8201, 1, 0)}
    origins = {2: OldWayOrigin(2, 21, a, 6, a),
               3: OldWayOrigin(1, 17, b, 5, a),
               4: OldWayOrigin(2, 22, other, 7, other)}

    single = classify_window(refill, {2: slots[2], 4: slots[4]}, origins, entries, 10)
    assert single["refill_witness"] and single["same_ways"] == (1,) and not single["duplicate_ways"]
    assert [row[:3] for row in single["other"]] == [(4, 1, 1)]
    duplicate = classify_window(refill, slots, origins, entries, 10)
    assert duplicate["same_ways"] == duplicate["duplicate_ways"] == (1,)
    assert len(duplicate["same"]) == 2

    distinct_slots = slots | {3: (1, 0, 8201, 7, 8201, 0, 1)}
    distinct_origins = origins | {3: replace(origins[3], old_address=b)}
    distinct = classify_window(refill, distinct_slots, distinct_origins, entries, 10)
    assert distinct["same_ways"] == (1, 7) and not distinct["duplicate_ways"]
    mismatch = classify_window(refill, distinct_slots, origins, entries, 10)
    assert mismatch["unbound"] == (3,) and not mismatch["refill_witness"]
    wrong_generation = origins | {3: replace(origins[3], accepted_edge=10)}
    stale = classify_window(refill, slots, wrong_generation, entries, 10)
    assert stale["unbound"] == (3,) and not stale["refill_witness"]

    stalled = classify_window((1, 0, *refill[2:]), slots, origins, entries, 10)
    assert not stalled["refill"] and not stalled["refill_witness"] and len(stalled["unpaired"]) == 3



@pytest.mark.selftest
@pytest.mark.envcheck
def test_hot_get_s3_source_pair():
    from suites.cache.l2.testbenches.directory.env.occupancy_source import _check_chi_word, hot_get_s3_source_pair

    wrong_inputs = []
    hot_get_s3_source_pair(wrong_inputs)
    assert len(wrong_inputs) == 3
    for wave, pin, edge, word, step_input in wrong_inputs:
        with pytest.raises(AssertionError, match="CHI fixed phase"):
            _check_chi_word(wave, pin, edge, word, step_input=step_input)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize("trace", ["hot", "burst"])
def test_later_s3_source_pairs(trace):
    from suites.cache.l2.testbenches.directory.env.occupancy_source import later_s3_source_pairs

    later_s3_source_pairs(trace)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_same_target_refill_phase_sources():
    from suites.cache.l2.testbenches.directory.env.refill_phase_source import refill_phase_sources

    refill_phase_sources()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_refill_slot_generations():
    from suites.cache.l2.testbenches.directory.env.refill_phase_source import refill_slot_generations

    wrong_inputs = []
    refill_slot_generations(wrong_inputs)
    assert len(wrong_inputs) == 2
    for failure, check, args in wrong_inputs:
        with pytest.raises(AssertionError, match=failure):
            check(*args)
