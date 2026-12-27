"""Fixture-only probes for the root native DUT harness."""

from __future__ import annotations

import pytest



@pytest.fixture
def v_best_offset_prefetch_finish_probe(monkeypatch):
    """Record the root fixture's first teardown call to Finish."""
    from suites.cache.l2.dut.v_best_offset_prefetch import DUTVBestOffsetPrefetchDut
    calls = []
    original_finish = DUTVBestOffsetPrefetchDut.Finish

    def tracked_finish(self):
        # Restore the class method before native cleanup can reach __del__.
        DUTVBestOffsetPrefetchDut.Finish = original_finish
        calls.append(id(self))
        return original_finish(self)

    monkeypatch.setattr(DUTVBestOffsetPrefetchDut, "Finish", tracked_finish)
    yield calls
    assert calls, "native_dut teardown did not call Finish()"
    assert len(calls) == 1, f"Finish() called {len(calls)} times, expected once"
