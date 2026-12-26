"""Auxiliary self-check for the MemTrigger coverage model (not DUT credit)."""

import pytest

from coverage import check_coverage_consistency, run_coverage_self_check


@pytest.mark.selftest
def test_coverage_model_selftest():
    """Check coverage traceability and capture=False local sampling assertions."""
    check_coverage_consistency()
    summary = run_coverage_self_check()
    assert summary["compared_false_skipped"] is True
    assert summary["selftest_group"]["capture"] is False
    assert summary["selftest_group"]["probe_bins"]["raw_hit"] == ("hit",)
    assert summary["scalar"]["slot0_raw_hit"] == ("hit",)
    assert summary["scalar"]["observed_action"] == ("debug_mode_4h1",)
    assert summary["vector"]["slot0_raw_hit"] == ("hit",)
    assert summary["chain"]["slot0_outcome"] == ("blocked_self_chain",)
    assert summary["report_groups"] == [
        "memtrigger.scalar",
        "memtrigger.vector",
        "memtrigger.chain",
        "memtrigger.action",
    ]
