"""Self-check coverage traceability and sampling against the registered bench."""

from suites.cache.l2 import ROOT as SUITE_ROOT

import re
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from suites.cache.l2.testbenches.coupled_l2.checker import IdleChecker
from suites.cache.l2.testbenches.coupled_l2.env.bundle import PUBLIC_FIELDS
from suites.cache.l2.testbenches.coupled_l2.env.monitor import decode_edge
from suites.cache.l2.testbenches.coupled_l2.model import CoupledL2IdleModel
from suites.cache.l2.testbenches.coupled_l2.transactions import IdleCycle, IdlePlan, ReadyMarkers

from suites.cache.l2.testbenches.coupled_l2.coverage import (
    BEHAVIOR_GROUPS,
    CHECKPOINTS,
    CHECKPOINT_FAMILY,
    CROSSES,
    FORMAL_FAMILY_OBSERVATIONS,
    GAP_ROWS,
    MATRIX_ROWS,
    REQUIREMENTS,
    SCENARIOS,
    CoupledL2Coverage,
    Observation,
    SamplePhase,
)


def read_contract(kind):
    path = SUITE_ROOT / "docs" / "spec" / kind / "coupled_l2.md"
    blocks = re.findall(r"```yaml\n(.*?)\n```", path.read_text(encoding="utf-8"), re.DOTALL)
    return next(entry for block in blocks if (entry := yaml.safe_load(block))["kind"] == kind)


def by_id(rows, key="id"):
    indexed = {row[key]: row for row in rows}
    assert len(indexed) == len(rows)
    return indexed


@pytest.mark.selftest
def test_coverage_matches_contract():
    design = read_contract("design")
    verification = read_contract("verification")
    requirements = by_id(design["requirements"])
    families = by_id(design["behavior_groups"])
    checkpoints = by_id(design["checkpoints"])
    scenarios = by_id(verification["scenarios"])
    matrix = by_id(verification["behavior_matrix"])

    assert set(FORMAL_FAMILY_OBSERVATIONS) == set(families)
    assert set(BEHAVIOR_GROUPS) == set(families)
    assert set(REQUIREMENTS) == set(requirements)
    assert set(CHECKPOINT_FAMILY) == set(checkpoints)
    assert set(CHECKPOINTS) == set(checkpoints)
    assert set(SCENARIOS) == set(scenarios)
    assert set(MATRIX_ROWS) == set(matrix)
    assert {plan.checkpoint for plan in SCENARIOS.values()} == set(checkpoints)
    assert {plan.requirement for plan in SCENARIOS.values()} == set(requirements)

    for scenario, row in scenarios.items():
        plan = SCENARIOS[scenario]
        family = CHECKPOINT_FAMILY[plan.checkpoint]
        matrix_rows = [item for item in matrix.values() if item["scenario"] == scenario]
        assert matrix_rows
        assert {item["checkpoint"] for item in matrix_rows} == {plan.checkpoint}
        assert plan.requirement == row["requirement"] == checkpoints[plan.checkpoint]["requirement"]
        assert plan.requirement in families[family]["requirements"]
        assert len(set(plan.outcomes)) == len(plan.outcomes)
        assert plan.outcomes == tuple(
            item["id"] for item in matrix_rows if item["status"] == "planned"
        )
        assert bool(plan.outcomes) == (row["status"] == "active")
        if row["status"] != "active":
            assert row["reason"]
            assert all(matrix[item_id]["status"] != "planned" for item_id in plan.gaps)
        assert row["oracle"] and row["completion"]

    for matrix_id, row in matrix.items():
        model_row = MATRIX_ROWS[matrix_id]
        assert (model_row.status != "planned") == (matrix_id in GAP_ROWS)
        assert model_row.checkpoint == row["checkpoint"]
        assert model_row.scenario == row["scenario"]

    coverage = CoupledL2Coverage("contract-selfcheck", capture=False)
    assert set(coverage.formal_groups) == set(families)
    for family, group in coverage.formal_groups.items():
        report = group.report()
        assert report["goal"] == 100
        assert report["samples"] == 0
        assert report["schema"]["crosses"] == []
        assert all(
            item["goal"] == 100 and item["weight"] > 0
            for item in report["schema"]["points"]
        )
        assert all(
            bin_spec["at_least"] == 1 and bin_spec["kind"] == "normal"
            for point in report["schema"]["points"]
            for bin_spec in point["bins"]
        )
        assert all(
            item["description"].startswith("[CK-")
            for item in report["schema"]["points"]
        )
        assert all(
            CHECKPOINT_FAMILY[SCENARIOS[item["name"]].checkpoint] == family
            for item in report["schema"]["points"]
        )

    planned_id = next(
        matrix_id for matrix_id, row in MATRIX_ROWS.items() if row.status == "planned"
    )
    planned = MATRIX_ROWS[planned_id]
    formal_group = coverage.formal_groups[CHECKPOINT_FAMILY[planned.checkpoint]]
    coverage.sample_matrix(
        planned_id,
        cycle=7,
        tap="checked rising-edge snapshot",
        metadata={"run": "contract-selfcheck"},
    )
    sampled_point = next(
        point for point in formal_group.report()["points"] if point["name"] == planned.scenario
    )
    assert sampled_point["counts"][planned_id] == 1

    gap_id = next(iter(GAP_ROWS))
    with pytest.raises(ValueError, match="not a formal coverage bin"):
        coverage.sample_matrix(gap_id, cycle=7, tap="checked rising-edge snapshot")
    with pytest.raises(ValueError, match="concrete monitor tap"):
        coverage.sample_matrix(planned_id, cycle=7, tap=" ")
    with pytest.raises(ValueError, match="non-negative observed cycle"):
        coverage.sample_matrix(planned_id, cycle=-1, tap="checked rising-edge snapshot")

    assert set(CROSSES) <= {
        scenario for scenario, plan in _legacy_scenario_names().items() if plan
    }

    # Retired projections stay local-only while old tests are migrated.
    for scenario, outcome, axes, family in (
        ("SC-L1-D-CROSS", "same_source_one_stalled", ("same", "one_stalled"), "G-L1-BD"),
        ("SC-MMIO-D-NORMAL", "write_after_stall", ("write_ack", "after_wait"), "G-MMIO-D"),
    ):
        bad_axes = (axes[0], "invalid")
        with pytest.raises(ValueError, match="inconsistent observed axes"):
            coverage.sample(Observation(scenario, outcome, 0, SamplePhase.RISE, "selfcheck", bad_axes))
        coverage.sample(Observation(scenario, outcome, 0, SamplePhase.RISE, "selfcheck", axes))
        cross = coverage.auxiliary_groups[family].report()["crosses"][0]
        assert sum(cross["counts"].values()) == 1


def _legacy_scenario_names():
    from suites.cache.l2.testbenches.coupled_l2 import coverage as coverage_module

    return coverage_module._legacy_scenario_names()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_idle_plan_rejects_invalid_stimulus():
    markers = ReadyMarkers(lane0_probe=0, lane3_response=1)
    cycle = IdleCycle(reset=1, ready=markers)
    assert IdlePlan(cycles=(cycle,)).cycles == (cycle,)

    with pytest.raises(TypeError, match="lane3_response"):
        ReadyMarkers(lane0_probe=0)
    with pytest.raises(TypeError, match="lane"):
        ReadyMarkers(lane0_probe=0, lane3_response=1, lane=3)
    with pytest.raises(TypeError, match="ready"):
        IdleCycle(reset=1)
    with pytest.raises(TypeError, match="source"):
        IdleCycle(reset=1, ready=markers, source=0)
    with pytest.raises(ValueError, match="unsigned binary"):
        ReadyMarkers(0, 2)
    with pytest.raises(ValueError, match="unsigned binary"):
        IdleCycle(reset=-1, ready=markers)
    with pytest.raises(TypeError, match="after_rise"):
        IdleCycle(reset=1, ready=markers, after_rise=(0, 1))
    with pytest.raises(ValueError, match="IdleCycle"):
        IdlePlan(cycles=(cycle, {"reset": 0}))
    with pytest.raises(ValueError, match="IdleCycle"):
        IdlePlan(cycles=())


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_native_quiet_monitor_sampling(coupled_l2_env, record_property):
    plan = (
        IdleCycle(1, ReadyMarkers(0, 0)),
        IdleCycle(1, ReadyMarkers(1, 1)),
        IdleCycle(0, ReadyMarkers(1, 0)),
        IdleCycle(0, ReadyMarkers(0, 1), after_rise=ReadyMarkers(1, 0)),
    )
    idle_plan = IdlePlan(cycles=plan)
    async with coupled_l2_env:
        assert coupled_l2_env.pending_idle_cycles == ()
        result = await coupled_l2_env.execute_idle(idle_plan)
        assert coupled_l2_env.pending_idle_cycles == ()

    assert result.plan is idle_plan
    observed = result.observations
    first_tick = observed[0].rise_tick
    assert tuple(obs.rise_tick for obs in observed) == tuple(first_tick + 2 * i for i in range(4))
    assert result.finish_tick == observed[-1].rise_tick + 1
    assert tuple((obs.rise.reset, obs.rise.ready) for obs in observed) == (
        (1, ReadyMarkers(0, 0)), (1, ReadyMarkers(1, 1)),
        (0, ReadyMarkers(1, 0)), (0, ReadyMarkers(0, 1)),
    )
    assert observed[-1].after_rise == ReadyMarkers(1, 0)
    assert all(obs.rise.input_events == () for obs in observed)
    assert all((len(obs.rise.tl), len(obs.rise.chi), len(obs.rise.notices)) == (22, 6, 7)
               for obs in observed)

    report = coupled_l2_env.coverage_report("G-SAMPLE")
    points = {point["name"]: point["counts"] for point in report["points"]}
    assert points["SC-SAMPLE-IDLE"] == {
        "quiescent_reset": 2, "quiescent_released": 2,
        "marker_00": 1, "marker_01": 1, "marker_10": 1, "marker_11": 1,
        "post_rise_marker_change": 1,
    }
    assert all(count == 0 for count in points["SC-OPEN-004"].values())
    assert len(report["crosses"]) == 1
    assert len(report["crosses"][0]["counts"]) == 4
    assert set(report["crosses"][0]["counts"].values()) == {1}
    assert not report["has_illegal"]
    record_property("quiescent_bins", str(points["SC-SAMPLE-IDLE"]))
    record_property("ready_pair_counts", str(report["crosses"][0]["counts"]))

    # Send controlled corruptions through the same scoreboard after the real run.
    last = observed[-1]
    tl = last.rise.tl
    assert tl[0].name == "l1.0.a"
    accepted = (replace(tl[0], valid=1, ready=1), *tl[1:])
    stalled = (replace(tl[0], valid=1, ready=0), *tl[1:])
    missing = tuple(sample for sample in tl if sample.name != "mmio.a")
    wrong_identity = tuple(
        replace(sample, name="l1.0.a") if sample.name == "mmio.a" else sample for sample in tl
    )
    wrong_event_kind = tuple(
        replace(sample, ready=0) if sample.name == "l1.3.e" else sample for sample in tl
    )
    for wrong, field in (
        (replace(last, rise=replace(last.rise, ready=ReadyMarkers(1, 0))), "ready"),
        (replace(last, rise=replace(last.rise, cycle=2)), "cycle"),
        (replace(last, rise=replace(last.rise, tl=accepted)), "input_events"),
        (replace(last, rise=replace(last.rise, tl=stalled)), "input_offers"),
        (replace(last, rise=replace(last.rise, tl=missing)), "input_channels"),
        (replace(last, rise=replace(last.rise, tl=wrong_identity)), "input_channels"),
        (replace(last, rise=replace(last.rise, tl=wrong_event_kind)), "input_channels"),
        (replace(last, after_rise=None), "after_rise"),
    ):
        checker = IdleChecker(plan, model=CoupledL2IdleModel())
        for observation in observed[:-1]:
            checker.observe(observation)
        with pytest.raises((AssertionError, pytest.fail.Exception), match=field):
            checker.observe(wrong)
        assert checker.pending_cycles == (3,)

    # A quiet A input stays quiet at either DUT A.ready level.
    assert tl[0].valid == 0
    for ready in (0, 1):
        checker = IdleChecker(plan, model=CoupledL2IdleModel())
        for observation in observed[:-1]:
            checker.observe(observation)
        ready_without_valid = (replace(tl[0], ready=ready), *tl[1:])
        checker.observe(replace(last, rise=replace(last.rise, tl=ready_without_valid)))
        checker.finish()

    checker = IdleChecker(plan, model=CoupledL2IdleModel())
    for observation in observed[:-1]:
        checker.observe(observation)
    assert checker.pending_cycles == (3,)
    with pytest.raises(AssertionError, match="missing idle observation for cycle 3"):
        checker.finish()
    checker.observe(last)
    checker.finish()
    assert checker.pending_cycles == ()
    with pytest.raises(AssertionError, match="unexpected idle observation"):
        checker.observe(last)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_same_edge_decoder_distinguishes_transfer_valid_and_levels():
    # These values exercise decoder semantics in isolation. The fixture never
    # drives this synthetic traffic into the RTL or credits it as scenario coverage.
    pins = dict.fromkeys((field.name for field in PUBLIC_FIELDS), 0)
    pins.update(
        auto_in_0_a_valid=1, auto_in_0_a_ready=1, auto_in_0_a_bits_source=0xD2,
        auto_in_1_a_valid=1, auto_in_1_a_ready=0,
        auto_in_2_d_valid=1, auto_in_2_d_ready=1, auto_in_2_d_bits_data=1 << 255,
        auto_in_3_d_valid=1, auto_in_3_d_ready=0,
        auto_in_3_e_valid=1, auto_in_3_e_bits_sink=0xA5,
        auto_mmioBridge_mmio_in_a_valid=1, auto_mmioBridge_mmio_in_a_ready=1,
        io_lcreditCHI_rx_dat_flitpend=1, io_lcreditCHI_rx_dat_lcrdv=1,
        io_lcreditCHI_tx_req_flitv=1, io_lcreditCHI_tx_req_flit=1 << 161,
        auto_pf_recv_in_addr_valid=1, io_l2Miss=1,
    )
    edge = decode_edge(pins, 5)
    assert edge.input_events == ("l1.0.a", "l1.3.e", "mmio.a")
    assert tuple(sample.name for sample in edge.tl_input_offers) == (
        "l1.0.a", "l1.1.a", "l1.3.e", "mmio.a",
    )
    assert tuple(sample.name for sample in edge.tl_input_handshakes) == ("l1.0.a", "mmio.a")
    assert tuple((sample.name, sample.occurred) for sample in edge.tl_d_responses) == (
        ("l1.2.d", True), ("l1.3.d", False),
    )
    tl = {channel.name: channel for channel in edge.tl}
    assert not tl["l1.1.a"].occurred
    assert dict(tl["l1.0.a"].payload)["source"] == 0xD2
    assert tl["l1.2.d"].occurred
    assert dict(tl["l1.2.d"].payload)["data"] == 1 << 255
    assert tl["l1.3.e"].ready is None
    assert dict(tl["l1.3.e"].payload)["sink"] == 0xA5
    chi = {channel.name: channel for channel in edge.chi}
    assert (chi["rx.dat"].pending, chi["rx.dat"].valid, chi["rx.dat"].credit) == (1, 0, 1)
    assert (chi["tx.req"].valid, chi["tx.req"].flit, chi["tx.req"].credit) == (1, 1 << 161, 0)
    notices = {channel.name: channel for channel in edge.notices}
    assert notices["prefetch"].occurred
    assert dict(edge.levels)["miss"] == 1

    with pytest.raises(ValueError, match="unknown sampled control"):
        decode_edge({**pins, "auto_in_0_a_valid": None}, 5)
    with pytest.raises(ValueError, match="settled low phase"):
        decode_edge({**pins, "clock": 1}, 5)
    del pins["auto_in_2_d_bits_data"]
    with pytest.raises(KeyError, match="auto_in_2_d_bits_data"):
        decode_edge(pins, 5)
