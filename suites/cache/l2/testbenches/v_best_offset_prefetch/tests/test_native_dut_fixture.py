"""Verify that the root fixture yields and releases the real native DUT."""

import os

import inspect

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.v_best_offset_prefetch.tests.fixtures import native_dut_fixture
from suites.cache.l2.dut.v_best_offset_prefetch import DUTVBestOffsetPrefetchDut


def _wrapped_fixture_function():
    getter = getattr(native_dut_fixture, "_get_wrapped_function", None)
    if callable(getter):
        return getter()
    return inspect.unwrap(native_dut_fixture)


@pytest.mark.selftest
def test_ut_check_fixture_compares_with_real_scoreboard(v_best_offset_prefetch_ut_check):
    """The current-runtime checker accepts equality and rejects one wrong field."""
    v_best_offset_prefetch_ut_check(
        "M-NATIVE-FIXTURE-UT-CHECK",
        expected={"value": 1, "enabled": True},
        actual={"value": 1, "enabled": True},
    )
    with pytest.raises(ScoreboardMismatch, match="M-NATIVE-FIXTURE-UT-CHECK"):
        v_best_offset_prefetch_ut_check(
            "M-NATIVE-FIXTURE-UT-CHECK",
            expected={"value": 1, "enabled": True},
            actual={"value": 2, "enabled": True},
        )


@pytest.mark.selftest
def test_native_dut_fixture_normal_release(request, v_best_offset_prefetch_finish_probe, v_best_offset_prefetch_native_dut):
    """A normal pytest teardown reaches Finish on this build's exported class."""
    expected_seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    assert type(v_best_offset_prefetch_native_dut) is DUTVBestOffsetPrefetchDut
    assert v_best_offset_prefetch_native_dut.__class__.__module__ == "suites.cache.l2.dut.v_best_offset_prefetch"
    assert ("toffee_ut_seed", expected_seed) in request.node.user_properties


@pytest.mark.selftest
def test_native_dut_fixture_exception_release(request, toffee_register_dut):
    """Fixture construction uses the native seed argv and cleanup reaches Finish."""
    expected_seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    calls = []
    captured_constructor_args = []
    original_init = DUTVBestOffsetPrefetchDut.__init__
    original_finish = DUTVBestOffsetPrefetchDut.Finish

    def tracked_init(self, *args, **kwargs):
        captured_constructor_args.append((args, kwargs))
        return original_init(self, *args, **kwargs)

    def tracked_finish(self):
        # Restore before cleanup can reach __del__, avoiding recursive Finish.
        DUTVBestOffsetPrefetchDut.Finish = original_finish
        calls.append(id(self))
        return original_finish(self)

    DUTVBestOffsetPrefetchDut.__init__ = tracked_init
    DUTVBestOffsetPrefetchDut.Finish = tracked_finish
    try:
        fixture_function = _wrapped_fixture_function()
        generator = fixture_function(request, toffee_register_dut)
        dut = next(generator)

        assert captured_constructor_args == [
            ((f"+verilator+seed+{expected_seed}",), {})
        ]
        assert type(dut) is DUTVBestOffsetPrefetchDut
        assert not calls

        with pytest.raises(RuntimeError, match="injected fixture consumer failure"):
            generator.throw(RuntimeError("injected fixture consumer failure"))

        assert calls == [id(dut)]
    finally:
        DUTVBestOffsetPrefetchDut.__init__ = original_init
        DUTVBestOffsetPrefetchDut.Finish = original_finish
