"""Exercise the coverage sampling contract with isolated Toffee groups."""

import pytest

from suites.cache.l2.testbenches.prefetch_receiver.coverage import DEFERRED_CHECKPOINTS, PrefetchReceiverCoverage
from suites.cache.l2.testbenches.prefetch_receiver.transactions import StableWindow, WindowOutputs


pytestmark = pytest.mark.selftest

# Candidate output values come from the stable-window table in the design spec.
_CONCURRENT_WINDOWS = (
    StableWindow(0, 1, 1, 0x0123800000010055, 0x01, WindowOutputs(1, 0x80000001, 0x001, 0x01)),
    StableWindow(1, 0, 1, 0x4567400000024082, 0x12, WindowOutputs(0, 0x40000002, 0x102, 0x12)),
    StableWindow(2, 1, 1, 0xABCD2000000480FF, 0x03, WindowOutputs(1, 0x20000004, 0x203, 0x03)),
    StableWindow(3, 1, 0, 0x432110000008C100, 0x14, WindowOutputs(0, 0x10000008, 0x304, 0x14)),
    StableWindow(4, 1, 1, 0x8000080000100173, 0x05, WindowOutputs(1, 0x08000010, 0x005, 0x05)),
)


def test_local_coverage_report(record_property):
    coverage = PrefetchReceiverCoverage(capture=False)
    initial = coverage.report()
    assert set(initial) == {"COV-VALID", "COV-ADDRESS", "COV-SOURCE", "COV-CONCURRENT"}
    for group in initial.values():
        assert group["goal"] == 100
        assert group["samples"] == 0
        assert not group["has_illegal"]
        for item in (*group["schema"]["points"], *group["schema"]["crosses"]):
            assert item["goal"] == 100
            assert item["weight"] == 1
            assert item.get("description") not in DEFERRED_CHECKPOINTS
        for point in group["schema"]["points"]:
            assert all(bin_def["at_least"] == 1 for bin_def in point["bins"])

    for window in _CONCURRENT_WINDOWS:
        coverage.sample_checked_window(window, expected=window.observed)

    report = coverage.report()
    assert report["COV-VALID"]["points"][0]["counts"] == {"00": 0, "01": 1, "10": 1, "11": 3}
    assert report["COV-ADDRESS"]["samples"] == 0
    assert report["COV-SOURCE"]["samples"] == 5
    concurrent_counts = report["COV-CONCURRENT"]["points"][0]["counts"]
    assert concurrent_counts == {"11_to_01": 1, "01_to_11": 1, "11_to_10": 1, "10_to_11": 1}
    record_property("local_concurrent_counts", repr(concurrent_counts))


def test_address_and_source_cross_counts(record_property):
    coverage = PrefetchReceiverCoverage(capture=False)
    address_vectors = (0, 0xFFFFFFFFFFFFFFFF, *(2**bit for bit in range(64)))
    address_fields = (
        (0, 0),
        (0xFFFFFFFF, 0x3FF),
        *((0, 0) for _ in range(6)),
        *((0, 2**bit) for bit in range(10)),
        *((2**bit, 0) for bit in range(32)),
        *((0, 0) for _ in range(16)),
    )

    index = 0
    for enable, recv_valid, valid in ((0, 0, 0), (0, 1, 0), (1, 0, 0), (1, 1, 1)):
        for address, (tag, set_index) in zip(address_vectors, address_fields, strict=True):
            outputs = WindowOutputs(valid, tag, set_index, 31)
            window = StableWindow(index, enable, recv_valid, address, 31, outputs)
            coverage.sample_checked_window(window, expected=outputs)
            index += 1

        for source in range(32):
            outputs = WindowOutputs(valid, 0x80000001, 1, source)
            window = StableWindow(index, enable, recv_valid, 0x0123800000010055, source, outputs)
            coverage.sample_checked_window(window, expected=outputs)
            index += 1

    report = coverage.report()
    for group, size, samples in (("COV-ADDRESS", 264, 264), ("COV-SOURCE", 128, 392)):
        assert report[group]["samples"] == samples
        cross, = report[group]["crosses"]
        counts = cross["counts"]
        assert len(counts) == size
        assert all(count > 0 for count in counts.values())
        assert sum(counts.values()) == samples
        assert cross["goal_met"]
        assert report[group]["items_goal_met"]
        record_property(group, f"{size} hit cross bins, {samples} samples")


@pytest.mark.parametrize("field", WindowOutputs._fields)
def test_bad_output_fails_and_breaks_window_adjacency(field):
    coverage = PrefetchReceiverCoverage(capture=False)
    first, current, recovered = _CONCURRENT_WINDOWS[:3]
    coverage.sample_checked_window(first, expected=first.observed)
    stale_value = getattr(first.observed, field)
    bad = current._replace(observed=current.observed._replace(**{field: stale_value}))

    with pytest.raises(AssertionError, match=f"Window 1 output {field}"):
        coverage.sample_checked_window(bad, expected=current.observed)
    assert coverage.report()["COV-VALID"]["samples"] == 1

    coverage.sample_checked_window(recovered, expected=recovered.observed)
    assert coverage.report()["COV-CONCURRENT"]["samples"] == 0


def test_ineligible_or_nonadjacent_windows_do_not_hit_transition():
    coverage = PrefetchReceiverCoverage(capture=False)
    first, withdrawn, recovered = _CONCURRENT_WINDOWS[:3]
    coverage.sample_checked_window(first, expected=first.observed)

    # Only an ignored address bit and the source change.
    outputs = WindowOutputs(0, first.observed.tag, first.observed.set_index, withdrawn.source)
    ineligible = withdrawn._replace(address=first.address ^ 1, observed=outputs)
    coverage.sample_checked_window(ineligible, expected=outputs)
    assert coverage.report()["COV-CONCURRENT"]["samples"] == 0

    with pytest.raises(ValueError, match="Repeated or out-of-order"):
        coverage.sample_checked_window(ineligible, expected=outputs)
    coverage.sample_checked_window(recovered._replace(index=3), expected=recovered.observed)
    assert coverage.report()["COV-VALID"]["samples"] == 3
    assert coverage.report()["COV-CONCURRENT"]["samples"] == 0


def test_unknown_output_is_a_comparison_failure():
    coverage = PrefetchReceiverCoverage(capture=False)
    window = _CONCURRENT_WINDOWS[0]
    unknown = window._replace(observed=window.observed._replace(source="X"))
    with pytest.raises(AssertionError, match="Window 0 output source"):
        coverage.sample_checked_window(unknown, expected=window.observed)
    assert all(group["samples"] == 0 for group in coverage.report().values())
