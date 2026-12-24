"""Self-check for the functional coverage model (no DUT behavior asserted).

Managed functional sampling is paused while a ``selftest`` runs, so this
self-check uses a local ``capture=False`` sampler to exercise the same
normalisation and bin-matching path without entering the formal coverage
report.
"""

import importlib.util
import pathlib
import sys

import pytest

_PATH = pathlib.Path(__file__).resolve().parents[1] / "coverage.py"
_SPEC = importlib.util.spec_from_file_location("ipf_coverage", _PATH)
cov = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = cov
_SPEC.loader.exec_module(cov)


@pytest.mark.selftest
def test_coverage_traceability_bookkeeping():
    report = cov.validate_traceability()
    assert report["groups"] == 7
    assert report["requirements_covered"] == len(cov.DESIGN_REQUIREMENTS)
    assert report["checkpoints_covered"] == len(cov.DESIGN_CHECKPOINTS)
    assert report["goals_covered"] == len(cov.COVERAGE_GOALS)
    assert report["errors"] == 0, report["messages"]
    assert set(cov.COVERAGE_CHECKS) == set(cov.DESIGN_CHECKPOINTS)

    points = cov.validate_coverage_points()
    assert points["points"] == 30
    assert points["checkpoints_covered"] == 18
    assert points["errors"] == 0, points["messages"]


@pytest.mark.selftest
def test_coverage_sampler_reaches_declared_bins():
    sampler = cov.CoverageSampler(capture=False)
    snapshot = cov.Snapshot(
        is0_valid=True,
        accepted=True,
        advanced_to_ex0=True,
        fp_ren=(True, True, True),
        bypass_delay=(2, 2, 2),
        fma_src3_wait=0,
        ex0_next_entry=True,
        fu_type=(0, 0),
        latency=2,
        fp_wen=True,
        fp_wb_seen=True,
        m2_wen=True,
        ex0_success=True,
    )
    fields = sampler.sample(snapshot)
    assert set(fields) == set(cov.GROUPS_BY_ID)

    accept = sampler.groups["G-ACCEPT"]
    execute = sampler.groups["G-EXEC"]
    assert accept.point_coverage("accept_outcome") > 0, accept.report()
    assert execute.point_coverage("exec_writeback") > 0, execute.report()
    assert accept.report()["samples"] == 1
    assert execute.report()["samples"] == 1
