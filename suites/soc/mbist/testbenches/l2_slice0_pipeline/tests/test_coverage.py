"""Isolated coverage model checks with no native DUT or functional credit."""

from dataclasses import replace
from pathlib import Path

import pytest


WORKSPACE_ROOT = Path(__file__).resolve().parents[2]


def _coverage_module(monkeypatch):
    # Use the project-qualified name so pytest-cov's coverage.py cannot shadow it.
    monkeypatch.syspath_prepend(str(WORKSPACE_ROOT))
    from suites.soc.mbist.testbenches.l2_slice0_pipeline import coverage

    return coverage


def _base_inputs(coverage):
    return dict.fromkeys(coverage.INPUTS, 0)


def _base_outputs(coverage):
    return dict.fromkeys(coverage.OUTPUTS, 0)


def _snapshot(coverage, obligation, edge, phase, inputs, outputs, compared=None):
    return coverage.ComparedSnapshot(
        obligation,
        edge,
        phase,
        inputs,
        outputs,
        coverage.OUTPUTS if compared is None else compared,
    )


def _reports(coverage):
    return {name: group.report() for name, group in coverage.groups.items()}


@pytest.mark.selftest
def test_coverage_contract_goals_and_checkpoint_traceability(monkeypatch):
    coverage = _coverage_module(monkeypatch)
    runtime = coverage.FunctionalCoverage(capture=False)

    assert tuple(runtime.groups) == (
        "G-SELECT",
        "G-PAYLOAD",
        "G-ACK",
        "G-RETURN",
        "G-RESET",
    )

    descriptions = list(coverage.GROUP_DESCRIPTIONS.values())
    for definition in coverage.GROUP_DEFINITIONS:
        descriptions.extend(point.description for point in definition.points)
        descriptions.extend(cross.description for cross in definition.crosses)

    for checkpoint in (
        "CK-ACK",
        "CK-COVER-WAIT",
        "CK-PAYLOAD",
        "CK-RESET",
        "CK-RETURN",
        "CK-SELECT",
    ):
        assert checkpoint in descriptions

    traceability_text = "\n".join(descriptions)
    for scenario in (
        "SC-SELECT-RANGE",
        "SC-SELECT-HOLD",
        "SC-SELECT-BROADCAST",
        "SC-PAYLOAD-ENABLE",
        "SC-PAYLOAD-WIDTH",
        "SC-ACK-QUAL",
        "SC-ACK-PHASE",
        "SC-RETURN-SWAP",
        "SC-RETURN-BROADCAST",
        "SC-RETURN-WAIT-EMPTY",
        "SC-RESET-CLEAR",
        "SC-RESET-RECOVER",
    ):
        assert scenario in traceability_text

    for report in _reports(runtime).values():
        for item in (report, *report["points"], *report["crosses"]):
            assert item["goal"] == 100
        assert report["illegal_hits"] == []


@pytest.mark.selftest
def test_sampling_requires_complete_compared_snapshot_and_unique_order(monkeypatch):
    coverage = _coverage_module(monkeypatch)
    runtime = coverage.FunctionalCoverage(capture=False)
    select = runtime.groups["G-SELECT"]
    command_inputs = _base_inputs(coverage)
    outputs = _base_outputs(coverage)

    reset = _snapshot(
        coverage,
        ("preflight", 1, 0, "assert"),
        0,
        "window",
        {**command_inputs, "reset": 1},
        outputs,
        coverage.OUTPUTS - {"mbist_outdata"},
    )
    runtime.sample_compared(reset)
    initial = select.report()

    payload = {
        **command_inputs,
        "mbist_req": 1,
        "mbist_readen": 1,
        "mbist_addr": 17,
        "mbist_addr_rd": 23,
        "mbist_be": 1,
        "mbist_indata": 5,
    }
    samples = []
    for edge, (array, route) in enumerate(((0x1B, 1), (0x1A, 0)), 1):
        drive = {
            **payload,
            "mbist_array": array,
            "mbist_addr": 16 + edge,
            "mbist_addr_rd": 22 + edge,
            "mbist_be": 2 * edge - 1,
            "mbist_indata": 4 + edge,
        }
        observed = {
            **outputs,
            "toNextPipeline_0_req": 1,
            "toNextPipeline_1_req": 1,
            f"toNextPipeline_{route}_array": array,
            f"toNextPipeline_{route}_readen": 1,
            f"toNextPipeline_{route}_addr": drive["mbist_addr"],
            f"toNextPipeline_{route}_addr_rd": drive["mbist_addr_rd"],
            "toNextPipeline_0_be": drive["mbist_be"],
            "toNextPipeline_1_be": 1,
            "toNextPipeline_0_indata": drive["mbist_indata"],
            "toNextPipeline_1_indata": drive["mbist_indata"],
        }
        sample = _snapshot(
            coverage,
            ("preflight", 1, edge, "edge"),
            edge,
            "edge",
            drive,
            observed,
        )
        samples.append(sample)

        if edge == 2:
            with pytest.raises(ValueError, match="complete compared stable snapshot"):
                runtime.sample_compared(
                    replace(sample, compared=coverage.OUTPUTS - {"mbist_ack"})
                )
            assert select.report() == initial
        runtime.sample_compared(sample)

    sampled = select.report()
    array_point = next(
        point for point in sampled["points"] if point["name"] == "array_code"
    )
    assert array_point["counts"]["0x1a"] == 1
    assert sum(array_point["counts"].values()) == 1

    payload_group = runtime.groups["G-PAYLOAD"]
    payload_report = payload_group.report()
    source_enable = next(
        cross for cross in payload_report["crosses"] if cross["name"] == "source_enable"
    )
    assert len(source_enable["counts"]) == 16
    assert source_enable["counts"]['["request","10"]'] == 1
    assert sum(source_enable["counts"].values()) == 1

    with pytest.raises(ValueError, match="duplicate coverage obligation"):
        runtime.sample_compared(samples[-1])
    assert select.report() == sampled
    assert payload_group.report() == payload_report

    with pytest.raises(ValueError, match="preserve all observed rising edges"):
        runtime.sample_compared(
            replace(
                samples[-1],
                obligation=("preflight", 1, 99, "edge"),
                edge=4,
            )
        )
    assert select.report() == sampled
    assert payload_group.report() == payload_report


@pytest.mark.selftest
def test_reset_clears_cross_edge_width_history_before_new_sequence(monkeypatch):
    coverage = _coverage_module(monkeypatch)
    runtime = coverage.FunctionalCoverage(capture=False)
    inputs = _base_inputs(coverage)
    outputs = _base_outputs(coverage)

    runtime.sample_compared(
        _snapshot(
            coverage,
            ("reset", 1, 0, "assert"),
            0,
            "window",
            {**inputs, "reset": 1},
            outputs,
            coverage.OUTPUTS - {"mbist_outdata"},
        )
    )

    base_payload = coverage.PAYLOAD_BASE
    base_drive = {
        **inputs,
        "mbist_array": 0x11,
        "mbist_all": 1,
        "mbist_readen": 1,
        "mbist_addr": base_payload[0],
        "mbist_addr_rd": base_payload[1],
        "mbist_be": base_payload[2],
        "mbist_indata": base_payload[3],
    }
    runtime.sample_compared(
        _snapshot(
            coverage,
            ("reset", 1, 1, "base"),
            1,
            "edge",
            base_drive,
            outputs,
        )
    )

    runtime.sample_compared(
        _snapshot(
            coverage,
            ("reset", 1, 1, "assert"),
            1,
            "window",
            {**base_drive, "reset": 1},
            outputs,
        )
    )
    idle_release = {
        **inputs,
        "reset": 0,
    }
    runtime.sample_compared(
        _snapshot(
            coverage,
            ("reset", 1, 1, "release"),
            1,
            "window",
            idle_release,
            outputs,
        )
    )

    flipped_payload = next(iter(coverage.FLIPS))
    flipped_drive = {
        **base_drive,
        "mbist_addr": flipped_payload[0],
        "mbist_addr_rd": flipped_payload[1],
        "mbist_be": flipped_payload[2],
        "mbist_indata": flipped_payload[3],
    }
    runtime.sample_compared(
        _snapshot(
            coverage,
            ("reset", 1, 2, "flipped-after-reset"),
            2,
            "edge",
            flipped_drive,
            outputs,
        )
    )

    payload_report = runtime.groups["G-PAYLOAD"].report()
    width_point = next(
        point for point in payload_report["points"] if point["name"] == "width_vectors"
    )
    assert width_point["counts"][coverage.FLIPS[flipped_payload]] == 0
    assert width_point["counts"]["base"] == 1

    # Re-establish the baseline after reset, then verify the same flip can hit.
    runtime.sample_compared(
        _snapshot(
            coverage,
            ("reset", 1, 3, "base-after-reset"),
            3,
            "edge",
            base_drive,
            outputs,
        )
    )
    runtime.sample_compared(
        _snapshot(
            coverage,
            ("reset", 1, 4, "flipped-after-new-base"),
            4,
            "edge",
            flipped_drive,
            outputs,
        )
    )
    width_point = next(
        point
        for point in runtime.groups["G-PAYLOAD"].report()["points"]
        if point["name"] == "width_vectors"
    )
    assert width_point["counts"][coverage.FLIPS[flipped_payload]] == 1
