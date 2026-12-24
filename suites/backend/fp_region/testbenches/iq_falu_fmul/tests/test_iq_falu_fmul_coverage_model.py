"""Structural self-check for the functional coverage declarations.

This selftest exercises the auxiliary ``capture=False`` coverage group and the
public sampler entry points.  It verifies traceability and bin presence only;
it does not drive the DUT and does not count as functional comparison evidence.
"""

import pytest


@pytest.mark.selftest
def test_coverage_traceability_and_selfcheck():
    from suites.backend.fp_region.testbenches.iq_falu_fmul import coverage

    gaps = coverage.traceability_gaps()
    assert gaps == {
        "checkpoints_without_group": [],
        "unknown_checkpoint_references": [],
    }, gaps

    summary = coverage.definition_summary()
    assert summary["functional_groups"] == 10, summary
    assert summary["cover_points"] == 30, summary
    assert summary["bins"] == 84, summary
    assert summary["crosses"] == 4, summary
    assert summary["cross_bins"] == 20, summary

    model = coverage.CoverageModel()
    model.sample_enq(2, 2, 1, 0)
    model.sample_promote(2, 1, 0)
    model.sample_issue(1, 1, 1)
    model.sample_ready(1, 1, 1, 1)
    model.sample_bypass(1, 1)
    model.sample_resp(1, 1, 1)
    model.sample_flush(1, 2, 1, 1)
    model.sample_output(20, 0, 1, 4, 0)
    model.sample_reset(1, 1)

    selfcheck = model.self_check()
    assert selfcheck
    assert model.report()["groups"].keys() == model.instances.keys()
