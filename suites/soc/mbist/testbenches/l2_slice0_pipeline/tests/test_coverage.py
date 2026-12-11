"""Exercise the coverage adapter in isolation from native test evidence."""

from dataclasses import replace

import pytest


@pytest.mark.selftest
def test_coverage_sampling():
    from suites.soc.mbist.testbenches.l2_slice0_pipeline.coverage import ComparedSnapshot, FunctionalCoverage, INPUTS, OUTPUTS

    coverage = FunctionalCoverage(capture=False)
    select = coverage.groups["G-SELECT"]
    command_inputs = dict.fromkeys(INPUTS, 0)
    outputs = dict.fromkeys(OUTPUTS, 0)
    reset = ComparedSnapshot(
        ("preflight", 1, 0, "assert"), 0, "window",
        {**command_inputs, "reset": 1}, outputs, OUTPUTS - {"mbist_outdata"},
    )
    coverage.sample_compared(reset)
    initial = select.report()

    payload = {
        **command_inputs, "mbist_req": 1, "mbist_readen": 1,
        "mbist_addr": 17, "mbist_addr_rd": 23, "mbist_be": 1, "mbist_indata": 5,
    }
    for edge, (array, route) in enumerate(((0x1B, 1), (0x1A, 0)), 1):
        drive = {
            **payload, "mbist_array": array, "mbist_addr": 16 + edge,
            "mbist_addr_rd": 22 + edge, "mbist_be": 2 * edge - 1, "mbist_indata": 4 + edge,
        }
        observed = {
            **outputs, "toNextPipeline_0_req": 1, "toNextPipeline_1_req": 1,
            f"toNextPipeline_{route}_array": array,
            f"toNextPipeline_{route}_readen": 1,
            f"toNextPipeline_{route}_addr": drive["mbist_addr"],
            f"toNextPipeline_{route}_addr_rd": drive["mbist_addr_rd"],
            "toNextPipeline_0_be": drive["mbist_be"], "toNextPipeline_1_be": 1,
            "toNextPipeline_0_indata": drive["mbist_indata"], "toNextPipeline_1_indata": drive["mbist_indata"],
        }
        sample = ComparedSnapshot(
            ("preflight", 1, edge, "edge"), edge, "edge",
            drive, observed, OUTPUTS,
        )
        if edge == 2:
            with pytest.raises(ValueError, match="complete compared stable snapshot"):
                coverage.sample_compared(replace(sample, compared=OUTPUTS - {"mbist_ack"}))
            assert select.report() == initial
        coverage.sample_compared(sample)
    sampled = select.report()
    array_point = next(point for point in sampled["points"] if point["name"] == "array_code")
    assert array_point["counts"]["0x1a"] == 1
    assert sum(array_point["counts"].values()) == 1

    payload_group = coverage.groups["G-PAYLOAD"]
    payload_report = payload_group.report()
    source_enable = next(cross for cross in payload_report["crosses"] if cross["name"] == "source_enable")
    assert len(source_enable["counts"]) == 16
    assert source_enable["counts"]['["request","10"]'] == 1
    assert sum(source_enable["counts"].values()) == 1

    for group in coverage.groups.values():
        report = group.report()
        for item in (report, *report["points"], *report["crosses"]):
            assert item["goal"] == 100
        assert report["illegal_hits"] == []
    with pytest.raises(ValueError, match="duplicate coverage obligation"):
        coverage.sample_compared(sample)
    assert select.report() == sampled
    assert payload_group.report() == payload_report
