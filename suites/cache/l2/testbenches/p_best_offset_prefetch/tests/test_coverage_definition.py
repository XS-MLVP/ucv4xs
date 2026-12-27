"""Check local Toffee coverage plumbing and specification traceability."""

from suites.cache.l2 import ROOT as SUITE_ROOT

import re
from dataclasses import replace
from pathlib import Path

import pytest
import yaml
from toffee import Bin, CoverGroupDef, CoverPointDef

from suites.cache.l2.testbenches.p_best_offset_prefetch.coverage import (
    COVERAGE_DEFS,
    OPEN_CHECKPOINTS,
    BoreCommand,
    BoreReturn,
    Edge,
    FunctionalCoverage,
    make_groups,
)


pytestmark = pytest.mark.selftest


def _contract(kind):
    spec = SUITE_ROOT / "docs" / "spec"
    markdown = (spec / kind / "p_best_offset_prefetch.md").read_text(encoding="utf-8")
    return yaml.safe_load(re.search(r"```yaml\n(.*?)\n```", markdown, re.DOTALL)[1])


def test_coverage_definition_traceability():
    design = _contract("design")
    verification = _contract("verification")
    requirements = {item["id"]: item for item in design["requirements"]}
    assert len(requirements) == len(design["requirements"])

    design_checkpoints = {
        item["id"]: item for item in design["checkpoints"]
    }
    assert len(design_checkpoints) == len(design["checkpoints"])
    assert all(
        item["requirement"] in requirements
        for item in design_checkpoints.values()
    )
    open_requirements = {
        requirement_id for requirement_id, item in requirements.items()
        if item["basis"] == "open"
    }
    assert len(open_requirements) == 7
    functional_checkpoints = {
        checkpoint_id for checkpoint_id, item in design_checkpoints.items()
        if item["requirement"] not in open_requirements
    }
    definitions = [
        point for group in COVERAGE_DEFS.values() for point in group.points
    ]
    assert len(definitions) == len(functional_checkpoints)
    assert {
        point.description.split()[0] for point in definitions
    } == functional_checkpoints

    scenario_list = verification["scenarios"]
    scenario_ids = [item["id"] for item in scenario_list]
    assert len(scenario_ids) == len(set(scenario_ids))
    scenarios = {item["id"]: item for item in scenario_list}
    assert all(item["requirement"] in requirements for item in scenario_list)
    assert all(
        item["status"] in {"active", "deferred", "out-of-domain"}
        for item in scenario_list
    )
    assert all(
        item.get("reason")
        for item in scenario_list
        if item["status"] != "active"
    )

    referenced_checkpoints = set()
    for scenario in scenario_list:
        assert scenario["checkpoints"]
        assert all(
            checkpoint_id in design_checkpoints
            and design_checkpoints[checkpoint_id]["requirement"]
            == scenario["requirement"]
            for checkpoint_id in scenario["checkpoints"]
        )
        referenced_checkpoints.update(scenario["checkpoints"])
    assert referenced_checkpoints == set(design_checkpoints)

    for requirement_id, requirement in requirements.items():
        linked = [
            scenario for scenario in scenario_list
            if scenario["requirement"] == requirement_id
        ]
        assert linked, f"{requirement_id} has no scenario or disposition"
        if requirement["basis"] == "open":
            assert any(
                scenario["status"] in {"deferred", "out-of-domain"}
                for scenario in linked
            )
        else:
            assert any(scenario["status"] == "active" for scenario in linked)

    assert {
        requirement for requirement, _ in OPEN_CHECKPOINTS.values()
    } == open_requirements
    assert set(OPEN_CHECKPOINTS) == set(design_checkpoints) - functional_checkpoints
    for checkpoint, (requirement, scenario) in OPEN_CHECKPOINTS.items():
        assert scenarios[scenario]["requirement"] == requirement
        assert scenarios[scenario]["checkpoints"] == [checkpoint]
        assert scenarios[scenario]["status"] == "deferred"
    for point in definitions:
        checkpoint = point.description.split()[0]
        links = set(re.findall(r"S-[A-Z-]+", point.description))
        assert links
        assert all(checkpoint in scenarios[link]["checkpoints"] for link in links)

    matrix = verification["behavior_matrix"]
    allowed_matrix_status = {"planned", "gap", "na", "out-of-domain"}
    assert {item["scenario"] for item in matrix} == scenarios.keys()
    assert all(item["status"] in allowed_matrix_status for item in matrix)
    assert all(
        item.get("reason")
        for item in matrix
        if item["status"] != "planned"
    )
    for scenario_id, scenario in scenarios.items():
        rows = [item for item in matrix if item["scenario"] == scenario_id]
        if scenario["status"] == "active":
            assert any(item["status"] == "planned" for item in rows)
        elif scenario["status"] == "deferred":
            assert any(item["status"] == "gap" for item in rows)
        else:
            assert any(
                item["status"] in {"na", "out-of-domain"} for item in rows
            )


def test_local_cover_group_does_not_capture():
    groups = make_groups(capture=False)
    assert groups.keys() == COVERAGE_DEFS.keys()

    group = CoverGroupDef("coverage_selftest", (
        CoverPointDef("phase", {"before": Bin.values(0), "after": Bin.values(1)}),
    )).instantiate("p_best_offset_prefetch.coverage_selftest", capture=False)
    group.sample({"phase": 0})
    group.sample({"phase": 0})
    group.sample({"phase": 1})
    point, = group.report()["points"]
    assert point["counts"] == {"before": 2, "after": 1}


    for runtime in groups.values():
        report = runtime.report()
        assert report["goal"] == 100
        for point in report["points"]:
            assert point["goal"] == 100
            assert not any(point["counts"].values())


def test_local_monitor_hooks_require_observation_and_deduplicate():
    """Use isolated coverage runtimes to test keys and boundary classification."""
    coverage = FunctionalCoverage(capture=False)
    train = Edge(
        epoch=1, cycle=20, train_valid=True, train_ready=True, train_block=64 + 61,
        req_valid=False, req_ready=True, req_payload=None, enable=True, feedback=1,
    )

    coverage.sample_train(train)
    coverage.sample_train(train)
    with pytest.raises(ValueError, match="Inconsistent observation"):
        coverage.sample_train(replace(train, train_ready=False))

    coverage.sample_train(replace(train, epoch=2))
    cross_page = replace(train, cycle=21, train_block=train.train_block + 1)
    coverage.sample_generated(train, offset=2, new_valid=True)
    coverage.sample_generated(cross_page, offset=2, new_valid=True)
    coverage.sample_generated(cross_page, offset=2, new_valid=False)
    coverage.sample_generated(replace(train, cycle=22, train_block=64 + 10),
                              offset=2, new_valid=True)
    coverage.sample_generated(replace(train, cycle=23, train_block=64 + 2),
                              offset=-2, new_valid=True)
    coverage.sample_generated(replace(train, cycle=24, train_block=64 + 1),
                              offset=-2, new_valid=False)

    ingress = {point["name"]: point["counts"] for point in coverage.groups["ingress"].report()["points"]}
    assert ingress["train_fire"] == {"idle": 0, "blocked": 0, "accepted": 2}
    assert not any(ingress["train_fanout"].values())

    generation = {
        point["name"]: point["counts"] for point in coverage.groups["generation"].report()["points"]
    }
    assert generation["gen_addr"] == {
        "positive_in_page": 1,
        "positive_cross_page": 1,
        "negative_in_page": 1,
        "negative_cross_page": 1,
    }


def test_local_bore_hooks_use_return_phase_and_distinguishable_writes():
    coverage = FunctionalCoverage(capture=False)
    read = BoreCommand(
        epoch=1, cycle=30, bank=1, selected=True, read=True, write=False,
        hold=True, addr_rd=7, addr=8, write_word=0xC3, write_mask=0x0F, selected_bit=True,
    )
    # An early change must not count as an E+1 read.
    observed = BoreReturn(read, before=0x5A, after_e=0xC3, after_e1=0xC3, after_e2=0xC3)
    coverage.sample_bore_return(observed)
    assert not any(
        count for point in coverage.groups["dft"].report()["points"]
        for count in point["counts"].values()
    )
    coverage.sample_bore_return(replace(observed, after_e=0x5A))

    held = replace(read, cycle=31, read=False, write=True)
    coverage.sample_bore_write(replace(held, write_mask=0), before_word=0x5A, after_word=0x5A)
    coverage.sample_bore_write(held, before_word=0x5A, after_word=0x5A)
    partial = replace(held, cycle=32, hold=False)
    coverage.sample_bore_write(partial, before_word=0x5A, after_word=0x53)

    points = {point["name"]: point["counts"] for point in coverage.groups["dft"].report()["points"]}
    assert {key for key, count in points["dft_read"].items() if count} == {"read_with_hold"}
    assert {key: count for key, count in points["dft_write"].items() if count} == {
        "hold_preserves_word": 1, "student_partial_mask": 1,
    }
    assert not any(points["dft_select"].values())


def test_reset_sweep_collects_two_independent_readbacks_once():
    coverage = FunctionalCoverage(capture=False)
    student = {(bank, bank): 0x15 + bank for bank in range(1, 9)}
    for _ in range(2):
        coverage.sample_reset_sweep(
            1, 30, rrt_rows=dict.fromkeys(range(256), 0),
            student_before=student, student_after=student.copy(),
        )
    reset = {point["name"]: point["counts"] for point in coverage.groups["reset"].report()["points"]}
    assert reset["reset_sweep"]["all_rrt_rows_zero"] == 1
    assert reset["reset_sweep"]["student_words_retained"] == 1
