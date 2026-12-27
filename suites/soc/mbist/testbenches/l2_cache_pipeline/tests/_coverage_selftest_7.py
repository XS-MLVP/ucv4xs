"""Isolated Toffee coverage plumbing checks with synthetic stable snapshots."""

from dataclasses import replace
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

import pytest


pytestmark = pytest.mark.selftest


@pytest.fixture
def coverage_model(monkeypatch):
    # Avoid the unrelated coverage.py package loaded by some pytest plugins.
    path = Path(__file__).resolve().parents[1] / "coverage.py"
    spec = spec_from_file_location("l2_cache_pipeline_coverage", path)
    module = module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


def test_ack_joint_bin_and_comparison_gate(coverage_model):
    model = coverage_model
    observer = model.CoverageObserver(capture=False)
    group = observer.groups[4]
    zero = model.Command(0, 0, 0, 0, 0, 0, 0, 0, 0)
    before = model.Snapshot(0, 0, zero, (zero,) * 5, (0,) * 5, (0,) * 5, 0, 0)
    observer.observe(before)
    marker = group.report()
    after = replace(before, feedback_ack=(0, 0, 0, 0, 1))
    observer.observe(after)
    assert group.report() == marker
    observer.observe(before)
    observer.observe(after, checked=("CK-ACK",))
    assert group.report() != marker


def test_missing_or_competing_phase_clears_history(coverage_model):
    model = coverage_model
    observer = model.CoverageObserver(capture=False)
    zero = model.Command(0, 0, 0, 0, 0, 0, 0, 0, 0)
    before = model.Snapshot(0, 0, zero, (zero,) * 5, (0,) * 5, (0,) * 5, 0, 0)
    observer.observe(before)
    with pytest.raises(ValueError, match="own stable snapshot pair"):
        observer.observe(replace(before, clock=1, reset=1))
    with pytest.raises(ValueError, match="baseline snapshot"):
        observer.observe(before, checked=("CK-ACK",))
    with pytest.raises(ValueError, match="no local coverage"):
        observer.observe(before, checked=("CK-INIT",))


def test_payload_hold_bins_require_distinguishing_input(coverage_model):
    model = coverage_model
    observer = model.CoverageObserver(capture=False)
    group = observer.groups[1]
    # A=1 with both enables low: every offered field differs from the held
    # selected-lane field, while the observed output correctly stays unchanged.
    incoming = model.Command(0, 0, 1, 0, 0, 0x3, 0x15, 0xA5, 0x16)
    lane = model.Command(0, 0, 1, 0, 0, 0x1, 0x12, 0x5A, 0x13)
    before = model.Snapshot(0, 0, incoming, (lane,) + (model.Command(0, 0, 0, 0, 0, 0, 0, 0, 0),) * 4,
                            (0,) * 5, (0,) * 5, 0, 0)
    after = replace(before, clock=1)
    observer.observe(before)
    marker = group.report()
    observer.observe(after, checked=("CK-PAYLOAD",))
    assert group.report() != marker


def test_payload_hold_bins_skip_uninformative_input(coverage_model):
    model = coverage_model
    observer = model.CoverageObserver(capture=False)
    group = observer.groups[1]
    lane = model.Command(0, 0, 1, 0, 0, 0x1, 0x12, 0x5A, 0x13)
    incoming = model.Command(0, 0, 1, 0, 0, 0x1, 0x12, 0x5A, 0x13)
    before = model.Snapshot(0, 0, incoming, (lane,) + (model.Command(0, 0, 0, 0, 0, 0, 0, 0, 0),) * 4,
                            (0,) * 5, (0,) * 5, 0, 0)
    after = replace(before, clock=1)
    observer.observe(before)
    marker = group.report()
    observer.observe(after, checked=("CK-PAYLOAD",))
    assert group.report() == marker
