"""Exercise the coverage adapter with local samples isolated from DUT credit."""

from suites.cache.l2 import ROOT as SUITE_ROOT

import json
import re
from pathlib import Path

import pytest
import yaml

from suites.cache.l2.testbenches.prefetch_controller.coverage import (
    ACTIVE_SCENARIOS,
    CHECKPOINT_COVERAGE,
    COVERAGE_DEFINITIONS,
    DEGREE_PORTS,
    OPEN_CHECKPOINTS,
    PrefetchCoverage,
)


pytestmark = pytest.mark.selftest


def _contract(kind, path):
    document = path.read_text(encoding="utf-8")
    blocks = [yaml.safe_load(block) for block in re.findall(r"```yaml\n(.*?)\n```", document, re.S)]
    return next(block for block in blocks if block.get("kind") == kind)


def _named(report, section, name):
    entries = report[section]
    if isinstance(entries, dict):
        return entries[name]
    return next(entry for entry in entries if entry["name"] == name)


def _report(coverage, group, section, name):
    return _named(coverage.groups[group].report(), section, name)


def _hits(report):
    return {name: count for name, count in report["counts"].items() if count}


def _cross_id(*labels):
    return json.dumps(labels, separators=(",", ":"))


def _prefix(coverage, scenario):
    window = coverage.window(scenario)
    asserted = window.observe_reset(tick=1, clock=0, reset_before=0, reset_after=1)
    reset_edge = _edge(window, 4, reset=1)
    released = window.observe_reset(tick=7, clock=0, reset_before=1, reset_after=0)
    return window, [asserted, reset_edge, released]


def _edge(window, tick, *, reset=0, train=0, mask=0, latency=(0, 0, 0, 0)):
    return window.observe_edge(
        before_tick=tick - 1, rise_tick=tick, clock_before=0, clock_after=1,
        reset=reset, training=train, valid=tuple((mask >> lane) & 1 for lane in range(4)),
        latency=latency,
    )


def test_contract_and_coverage_definitions_agree():
    specs = SUITE_ROOT / "docs" / "spec"
    design = _contract("design", specs / "design" / "prefetch_controller.md")
    plan = _contract("verification", specs / "verification" / "prefetch_controller.md")
    descriptions = {}
    for group, definition in COVERAGE_DEFINITIONS.items():
        assert definition.goal == 100
        for item in (*definition.points, *definition.crosses):
            assert item.goal == 100
            descriptions[group, item.name] = set(re.findall(r"\bCK-[A-Z-]+\b", item.description))
    assert set(CHECKPOINT_COVERAGE).isdisjoint(OPEN_CHECKPOINTS)
    assert CHECKPOINT_COVERAGE.keys() | OPEN_CHECKPOINTS.keys() == {
        row["id"] for row in design["checkpoints"]
    }
    for checkpoint, items in CHECKPOINT_COVERAGE.items():
        assert all(checkpoint in descriptions[item] for item in items)
    open_requirements = {
        row["requirement"] for row in design["checkpoints"] if row["id"] in OPEN_CHECKPOINTS
    }
    assert open_requirements == {row["id"] for row in design["requirements"] if row["basis"] == "open"}
    deferred = {row["id"]: row["requirement"] for row in plan["scenarios"] if row["status"] == "deferred"}
    gap_scenarios = {row["scenario"] for row in plan["behavior_matrix"] if row["status"] == "gap"}
    assert set(deferred) <= gap_scenarios
    assert set(deferred.values()) <= {row["id"] for row in design["requirements"]}
    assert set(ACTIVE_SCENARIOS) == {row["id"] for row in plan["scenarios"] if row["status"] == "active"}
    assert all(
        any(row["scenario"] == scenario and row["status"] == "planned" for row in plan["behavior_matrix"])
        for scenario in ACTIVE_SCENARIOS
    )
    assert all(row.get("reason") for row in plan["behavior_matrix"] if row["status"] != "planned")


def test_auxiliary_coverage_group_records_a_sample():
    coverage = PrefetchCoverage(capture=False)
    window, _ = _prefix(coverage, "SC-FEEDBACK-MASK")
    _edge(window, 10, train=1, mask=5, latency=(40, 80, 120, 160))
    _edge(window, 13)
    _edge(window, 16)
    degree_before = coverage.groups["degree"].report()
    completion_before = coverage.groups["completion"].report()
    before = _report(coverage, "feedback", "crosses", "mask_by_training")
    window.finish_observation()
    cross = _report(coverage, "feedback", "crosses", "mask_by_training")
    assert len(cross["counts"]) == 32
    assert all(bin_info["at_least"] == 1 and bin_info["kind"] == "normal" for bin_info in cross["bins"])
    assert _hits(cross) == {_cross_id("mask_5", "high"): 1}
    assert not _hits(before)
    assert coverage.groups["degree"].report() == degree_before
    assert coverage.groups["completion"].report() == completion_before


def test_sample_uses_stable_named_outputs_and_requires_comparison_ledger():
    coverage = PrefetchCoverage(capture=False)
    window = coverage.window("SC-RESET-START")
    event = window.observe_reset(tick=1, clock=0, reset_before=0, reset_after=1)
    actual = dict.fromkeys(DEGREE_PORTS, 1)
    missing = actual.copy()
    bad_pin = DEGREE_PORTS[-1]
    del missing[bad_pin]
    with pytest.raises(ValueError, match="six named output ports"):
        window.observe_degree(event, stable_tick=1, pins=missing)

    actual[bad_pin] = 3
    window.observe_degree(event, stable_tick=1, pins=actual)
    good_pin = _report(coverage, "degree", "points", DEGREE_PORTS[0])
    wrong_pin = _report(coverage, "degree", "points", bad_pin)
    assert _hits(good_pin) == {"code_01": 1}
    assert not _hits(wrong_pin)
    window.finish_observation()

    before = coverage.groups["completion"].report()
    with pytest.raises(ValueError, match="six-port comparison"):
        window.complete(expected_inputs=[event], checked_inputs=[event],
                        expected_outputs=[event], compared_pins={event: tuple(missing)})
    assert coverage.groups["completion"].report() == before

    legal = coverage.window("SC-RESET-START")
    schedule = [("assert_stable", 1), ("edge", 4), ("release_stable", 7),
                ("edge", 10), ("edge", 13)]
    def sample_degree(event):
        legal.observe_degree(event, stable_tick=event[1] + 1, pins=dict.fromkeys(DEGREE_PORTS, 1))
        return event

    observed = [
        sample_degree(legal.observe_reset(tick=1, clock=0, reset_before=0, reset_after=1)),
        sample_degree(_edge(legal, 4, reset=1)),
        sample_degree(legal.observe_reset(tick=7, clock=0, reset_before=1, reset_after=0)),
        sample_degree(_edge(legal, 10)),
        sample_degree(_edge(legal, 13)),
    ]
    assert observed == schedule
    legal.finish_observation()
    comparisons = dict.fromkeys(schedule, DEGREE_PORTS)
    with pytest.raises(ValueError, match="event obligations"):
        legal.complete(expected_inputs=schedule, checked_inputs=schedule[:-1],
                       expected_outputs=schedule, compared_pins=comparisons)
    repeated_pin = {**comparisons, schedule[-1]: (*DEGREE_PORTS, DEGREE_PORTS[-1])}
    with pytest.raises(ValueError, match="six-port comparison"):
        legal.complete(expected_inputs=schedule, checked_inputs=schedule,
                       expected_outputs=schedule, compared_pins=repeated_pin)
    legal.complete(expected_inputs=schedule, checked_inputs=schedule,
                   expected_outputs=schedule, compared_pins=comparisons)
    point = _report(coverage, "completion", "points", "compared_window")
    assert _hits(point) == {"SC-RESET-START": 1}


def test_threshold_offsets_require_uninterrupted_observed_prefix():
    coverage = PrefetchCoverage(capture=False)
    interrupted, _ = _prefix(coverage, "SC-FEEDBACK-THRESHOLD")
    _edge(interrupted, 10, mask=15, latency=(400,) * 4)
    _edge(interrupted, 13)
    interrupted.observe_reset(tick=14, clock=0, reset_before=0, reset_after=1)
    interrupted.observe_reset(tick=15, clock=0, reset_before=1, reset_after=0)
    _edge(interrupted, 17, mask=15, latency=(500,) * 4)
    _edge(interrupted, 20)
    _edge(interrupted, 23)
    interrupted.finish_observation()
    name = "threshold_by_prefix_and_offset"
    cross = _report(coverage, "feedback", "crosses", name)
    assert not _hits(cross)

    replay, _ = _prefix(coverage, "SC-FEEDBACK-THRESHOLD")
    _edge(replay, 10, mask=15, latency=(400,) * 4)
    _edge(replay, 13)
    _edge(replay, 16, mask=15, latency=(500,) * 4)
    _edge(replay, 19)
    _edge(replay, 22)
    replay.finish_observation()
    cross = _report(coverage, "feedback", "crosses", name)
    assert len(cross["counts"]) == 18
    assert _hits(cross) == {
        _cross_id("primed_400_then_empty", "500", offset): 1
        for offset in ("feedback", "next_edge", "second_next_edge")
    }


def test_window_cross_uses_physical_neighbors_of_candidate_boundary():
    coverage = PrefetchCoverage(capture=False)
    replay, _ = _prefix(coverage, "SC-DEMAND-WINDOW")
    for index in range(255):
        _edge(replay, 10 + index * 3, train=1)
    _edge(replay, 775)
    _edge(replay, 778)
    _edge(replay, 781, mask=1)
    _edge(replay, 784, train=1, mask=7)
    _edge(replay, 787, train=1)
    replay.finish_observation()
    cross = _report(coverage, "demand", "crosses", "window_position_by_mask")
    assert len(cross["counts"]) == 18
    assert _hits(cross) == {
        _cross_id("interrupted", "before", "one"): 1,
        _cross_id("interrupted", "boundary", "multiple"): 1,
        _cross_id("interrupted", "after", "none"): 1,
    }


def test_reset_replay_distinguishes_zero_edge_pulse_from_no_reset():
    coverage = PrefetchCoverage(capture=False)
    for pulse in (False, True):
        replay, _ = _prefix(coverage, "SC-RESET-BOUNDARY")
        for index in range(254):
            _edge(replay, 10 + index * 3, train=1)
        _edge(replay, 772, train=1, mask=1, latency=(320, 0, 0, 0))
        if pulse:
            replay.observe_reset(tick=773, clock=0, reset_before=0, reset_after=1)
            replay.observe_reset(tick=774, clock=0, reset_before=1, reset_after=0)
        _edge(replay, 776, train=1)
        _edge(replay, 779, train=1)
        replay.finish_observation()
    assert _hits(_report(coverage, "reset", "points", "window_history")) == {
        "no_reset": 1, "async_only": 1,
    }


def test_wrap_history_samples_untruncated_input_sum():
    coverage = PrefetchCoverage(capture=False)
    replay, _ = _prefix(coverage, "SC-LATENCY-WRAP")
    _edge(replay, 10, mask=15, latency=(16384,) * 4)
    _edge(replay, 13)
    _edge(replay, 16)
    replay.finish_observation()
    cross = _report(coverage, "latency", "crosses", "raw_sum_by_offset")
    assert len(cross["counts"]) == 12
    assert _hits(cross) == {
        _cross_id("65536", offset): 1 for offset in ("feedback", "next_edge", "second_next_edge")
    }
