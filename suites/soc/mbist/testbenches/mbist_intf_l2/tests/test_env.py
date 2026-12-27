"""Positive and single-fault controls on the real leaf environment."""

from dataclasses import replace

import pytest
from toffee import Scoreboard

from suites.soc.mbist.testbenches.mbist_intf_l2 import checker as checker_module
from suites.soc.mbist.testbenches.mbist_intf_l2.checker import WindowChecker, WindowError
from suites.soc.mbist.testbenches.mbist_intf_l2.coverage import CheckedWindowCoverage, FIELD_CHECKPOINTS
from suites.soc.mbist.testbenches.mbist_intf_l2.env import MbistLevels
from suites.soc.mbist.testbenches.mbist_intf_l2.env.monitor import StableWindowMonitor
from suites.soc.mbist.testbenches.mbist_intf_l2.transactions import PlannedWindow


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

A = MbistLevels(
    array=0x41, all=0, req=1, writeen=1, be=(1 << 63) | 0x172,
    addr=0x1123, indata=(1 << 255) | 0x1234, readen=0, addr_rd=0x0421,
    ack=0, outdata=(1 << 255) | 0xABCD,
)
B = MbistLevels(
    array=0x23, all=1, req=0, writeen=0, be=0x987,
    addr=0x003A, indata=0xDA7A, readen=1, addr_rd=0x1105,
    ack=1, outdata=0x721A,
)


@pytest.fixture
def coverage_samples(monkeypatch):
    samples = []
    sample = CheckedWindowCoverage.sample

    def record(coverage, inputs, compared):
        sample(coverage, inputs, compared)
        samples.append((dict(inputs), compared))

    monkeypatch.setattr(CheckedWindowCoverage, "sample", record)
    return samples


def test_real_stable_windows_and_checked_sampling(mbist_intf_l2_env, coverage_samples, monkeypatch):
    comparisons = []
    check = Scoreboard.check

    def count_check(scoreboard, *, expected, actual):
        check(scoreboard, expected=expected, actual=actual)
        comparisons.append((expected, actual))

    monkeypatch.setattr(Scoreboard, "check", count_check)
    vectors = (A, B, B, A)
    observed = mbist_intf_l2_env.execute(vectors)

    assert len(observed) == len(vectors)
    assert len({snapshot.window_id for snapshot in observed}) == len(vectors)
    for vector, snapshot in zip(vectors, observed, strict=True):
        assert snapshot.inputs == snapshot.outputs == vector.as_fields()
    assert observed[1].window_id != observed[2].window_id
    assert len(comparisons) == 11 * len(vectors)
    assert coverage_samples == [
        (vector.as_fields(), frozenset(FIELD_CHECKPOINTS)) for vector in vectors
    ]


@pytest.mark.parametrize(
    ("fault", "exception", "diagnostic", "valid_samples"),
    [
        ("absent", WindowError, "missing snapshot for window 1", 0),
        ("duplicate", WindowError, "duplicate snapshot for window 1", 1),
        ("wrong_window", WindowError, "wrong snapshot window 2, expected 1", 0),
        ("unexpected_window", WindowError, "unexpected snapshot window 99, expected 1", 0),
        ("missing_field", WindowError, "window 1 output fields: missing=['addr_rd']", 0),
        ("input_readback", WindowError, "window 1 input readback addr:", 0),
        ("wrong_payload", AssertionError, "window 1 C-RET-OUTDATA outdata[256 bits]", 0),
    ],
    ids=["absent", "duplicate", "wrong_window", "unexpected_window", "missing_field",
         "input_readback", "wrong_payload"],
)
def test_invalid_snapshot_is_rejected(
    mbist_intf_l2_env, monkeypatch, coverage_samples, fault, exception, diagnostic, valid_samples, record_property
):
    capture = StableWindowMonitor.capture
    previous = None

    def faulted_capture(monitor, window_id):
        nonlocal previous
        actual = capture(monitor, window_id)
        if fault == "duplicate":
            if previous is not None:
                return previous
            previous = actual
            return actual
        if fault == "absent":
            return None
        if fault == "wrong_window":
            return replace(actual, window_id=window_id + 1)
        if fault == "unexpected_window":
            return replace(actual, window_id=99)
        if fault == "missing_field":
            outputs = dict(actual.outputs)
            del outputs["addr_rd"]
            return replace(actual, outputs=outputs)
        if fault == "input_readback":
            return replace(actual, inputs=dict(actual.inputs, addr=actual.inputs["addr"] ^ 1))
        assert fault == "wrong_payload"
        outputs = dict(actual.outputs, outdata=actual.outputs["outdata"] ^ (1 << 255))
        return replace(actual, outputs=outputs)

    with monkeypatch.context() as patch:
        patch.setattr(StableWindowMonitor, "capture", faulted_capture)
        with pytest.raises(exception) as caught:
            mbist_intf_l2_env.execute((A, B))

    original_diagnostic = "\n".join((str(caught.value), *getattr(caught.value, "__notes__", ())))
    record_property("expected_diagnostic", original_diagnostic)
    assert diagnostic in original_diagnostic
    if fault == "wrong_payload":
        assert f"differing bits {1 << 255:#x}" in original_diagnostic
    assert len(coverage_samples) == valid_samples

    # A failed batch releases the claim so the next valid batch can run.
    (recovered,) = mbist_intf_l2_env.execute((B,))
    assert recovered.inputs == recovered.outputs == B.as_fields()
    assert len(coverage_samples) == valid_samples + 1


@pytest.mark.parametrize(
    ("checkpoints", "diagnostic"),
    [
        (FIELD_CHECKPOINTS[:-1], "window 1 comparisons: missing=['C-RET-OUTDATA']"),
        (FIELD_CHECKPOINTS + (FIELD_CHECKPOINTS[-1],),
         "window 1: duplicate comparison C-RET-OUTDATA"),
    ],
    ids=["missing_comparison", "duplicate_comparison"],
)
def test_comparison_inventory_gates_coverage(
    mbist_intf_l2_env, coverage_samples, monkeypatch, checkpoints, diagnostic, record_property
):
    monkeypatch.setattr(checker_module, "FIELD_CHECKPOINTS", checkpoints)
    with pytest.raises(WindowError) as caught:
        mbist_intf_l2_env.execute((A,))
    record_property("expected_diagnostic", str(caught.value))
    assert diagnostic in str(caught.value)
    assert not coverage_samples


def test_completion_rejects_unobserved_planned_window(mbist_intf_l2_env, record_property):
    (observed,) = mbist_intf_l2_env.execute((A,))
    missing = observed.window_id + 1
    checker = WindowChecker((PlannedWindow(observed.window_id, A), PlannedWindow(missing, B)))

    assert len(checker.observe(observed.window_id, observed)) == 11
    with pytest.raises(WindowError, match=r"missing snapshots for windows \[2\]") as caught:
        checker.finish()
    record_property("expected_diagnostic", str(caught.value))
