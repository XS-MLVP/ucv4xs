"""Opt-in native fixture lifecycle and Verilator seed evidence for stage 6.2."""

import ctypes
import os
from pathlib import Path

import pytest

from suites.soc.mbist.dut.l2_cache_pipeline import DUTL2CacheDut as DUTl2_cache_pipeline
import suites.soc.mbist.dut.l2_cache_pipeline as generated

pytestmark = pytest.mark.selftest


class InjectedFixtureProbeError(RuntimeError):
    """Deliberate interruption of a known pytest phase."""


def _native_symbol(library, name, result, arguments=()):
    fn = getattr(library, name)
    fn.restype = result
    fn.argtypes = arguments
    return fn


def _native_seed(dut):
    """Read the C++ Verilator context of the linked native package."""
    library = ctypes.CDLL(str(Path(generated.__file__).with_name("libUTL2CacheDut.so")))
    get_context = _native_symbol(library, "_ZN9Verilated14threadContextpEv", ctypes.c_void_p)
    get_seed = _native_symbol(library, "_ZNK16VerilatedContext8randSeedEv", ctypes.c_int, (ctypes.c_void_p,))
    context = get_context()
    assert context, "No native Verilator thread context"
    seed = get_seed(context)
    print(f"native VerilatedContext::randSeed()={seed}")
    assert type(dut) is DUTl2_cache_pipeline
    return seed


@pytest.fixture(autouse=True)
def observe_lifecycle(request, monkeypatch, tmp_path):
    """Pass through to real eval and Finish and verify teardown after each control."""
    case = request.node.name
    if "override" in case:
        monkeypatch.setenv("UCV_SEED", "137")
        expected_seed = 137
    elif "invalid" in case:
        monkeypatch.setenv("UCV_SEED", "0")
        expected_seed = None
    else:
        expected_seed = int(os.environ.get("UCV_SEED", "1"))

    events = []
    instances = []
    construct = DUTl2_cache_pipeline.__init__
    refresh = DUTl2_cache_pipeline.RefreshComb
    finish = DUTl2_cache_pipeline.Finish

    def construct_observed(self, *args, **kwargs):
        # Keep native coverage output from the injected early setup path local.
        kwargs.setdefault("coverage_filename", str(tmp_path / "fixture-coverage.dat"))
        construct(self, *args, **kwargs)
        instances.append(self)
        events.append("constructed")
        assert _native_seed(self) == expected_seed

    def refresh_observed(self):
        events.append((self.clock.value, self.reset.value))
        if "setup_failure" in case:
            raise InjectedFixtureProbeError("fixture probe interrupted first RefreshComb")
        return refresh(self)

    def finish_observed(self):
        events.append("Finish entered")
        result = finish(self)
        events.append("Finish returned")
        return result

    monkeypatch.setattr(DUTl2_cache_pipeline, "__init__", construct_observed)
    monkeypatch.setattr(DUTl2_cache_pipeline, "RefreshComb", refresh_observed)
    monkeypatch.setattr(DUTl2_cache_pipeline, "Finish", finish_observed)
    yield
    print(f"fixture lifecycle for {case}: {events}")
    if "invalid" in case:
        assert events == []
    else:
        assert len(instances) == 1
        assert events[-2:] == ["Finish entered", "Finish returned"]
        reset_events = [(0, 0)] if "setup_failure" in case else [(0, 0), (0, 1), (0, 0)]
        assert events[:-2] == ["constructed", *reset_events]


@pytest.mark.parametrize("expected_seed", [1, 137, 1], ids=["task", "override", "task_again"])
def test_native_fixture_seed(native_dut, expected_seed):
    assert _native_seed(native_dut) == expected_seed
    assert native_dut.clock.value == 0
    assert native_dut.reset.value == 0
    assert native_dut.toNextPipeline_0_req.value == 0


@pytest.mark.xfail(raises=InjectedFixtureProbeError, strict=True)
def test_native_fixture_setup_failure(native_dut):
    pytest.fail("Body reached after the injected setup failure")


@pytest.mark.xfail(raises=InjectedFixtureProbeError, strict=True)
def test_native_fixture_body_failure(native_dut):
    raise InjectedFixtureProbeError("fixture probe interrupted test body")


@pytest.mark.xfail(raises=ValueError, strict=True)
def test_native_fixture_invalid_seed(native_dut):
    pytest.fail("Body reached after an invalid seed was accepted")
