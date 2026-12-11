"""Local coverage SDK/trace accounting selftest; never instantiates the DUT."""

from copy import deepcopy
from dataclasses import replace
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

import pytest


@pytest.fixture
def cov(monkeypatch):
    # The runner may already have imported the third-party `coverage` package.
    spec = spec_from_file_location("_beu_functional_coverage", Path(__file__).resolve().parents[1] / "coverage.py")
    module = module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


@pytest.mark.selftest
def test_coverage_sample_accounting(cov):
    meter = cov.Coverage(capture=False)
    before = deepcopy(meter.groups["COV-LINK"].report())
    quiet = (cov.Report(0, 0),) * 4
    a = cov.A(valid=1, ready=1, opcode=4, size=2, source=17, address=0x10, mask=0x0F, data=0)
    d = cov.D(valid=1, ready=1, opcode=1, size=2, source=17, data=0xF)
    sample = cov.Snapshot(cov.Phase.E_MINUS, 10, 1, 3, 0, a, d, quiet, 0, 0, request=1)
    key = ("COV-LINK", "input_window", "11")
    assert key in meter.sample(cov.Trace(sample), cov.Admission("fixture-only", sample.tick))
    assert meter.status()[key] == cov.Status(1, 0, 0, 0, 0, 0, "missing required comparisons")
    after = meter.groups["COV-LINK"].report()
    assert after != before and "input_window" in repr(after)

    # One flipped actual D.source, same legal synthetic request and both real-side
    # handshake fields; the comparison fails without erasing the reached bin.
    for tick, observed_d in ((20, d), (30, replace(d, source=16))):
        target = replace(sample, tick=tick, edge=tick, request=tick, d=observed_d)
        expected = {"a.ready": 1, "d.valid": 1, "d.opcode": 1, "d.size": 2, "d.source": 17,
                    "d.data": 0xF, "accept": 1, "consume": 1}
        masks = {"d.opcode": 15, "d.size": 3, "d.source": 31, "d.data": (1 << 64) - 1}
        checks = tuple(cov.Comparison("C-LINK", target, field, masks.get(field, 1), target.actual(field),
                                      target.actual(field) == value, cov.Basis.CHARACTERIZATION, "fixture-only")
                       for field, value in expected.items())
        meter.sample(cov.Trace(target), cov.Admission("fixture-only", tick), checks,
                     (cov.Completion("C-LINK", tick, "selftest UID closed"),))
    status = meter.status()[key]
    assert (status.reached, status.compared, status.checked, status.failed) == (3, 2, 2, 1)
    assert (status.independent, status.completed) == (0, 2)
    assert meter.status()["COV-LINK", "input_window", "00"].reached == 0
    assert meter.status()["COV-CAPTURE", "multi_source", "i_d__enabled"].gap == "OPEN-POLICY-01"

    # A raw report on the preceding *different* edge is not part of a 1-edge hold.
    held_a = replace(a, ready=0, address=0x08)
    pre = replace(sample, a=held_a, d=replace(d, ready=0), tick=40, edge=5, request=4)
    post = replace(pre, phase=cov.Phase.E_PLUS, tick=41)
    earlier = replace(sample, reports=(cov.Report(1, 0xA5), *quiet[1:]), tick=39, edge=4)
    trace = cov.Trace(pre, post, history=(earlier,), value_known=63, value_known_after=63)
    assert ("COV-WAIT", "hold_window", "read_1") in meter.sample(trace, cov.Admission("fixture-only", 40))
    with pytest.raises(ValueError, match="associated E-plus"):
        cov.Trace(pre, replace(post, edge=6))
