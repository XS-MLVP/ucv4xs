"""Opt-in native fixture lifecycle and Verilator seed evidence for stage 6.2."""

import ctypes
import os
from pathlib import Path

import pytest

from suites.soc.mbist.dut.l2_cache_pipeline import DUTL2CacheDut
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
    """Read the seed parsed into the linked Verilator context."""
    library = ctypes.CDLL(
        str(Path(generated.__file__).with_name("libUTl2_cache_pipeline.so"))
    )
    get_context = _native_symbol(
        library, "_ZN9Verilated14threadContextpEv", ctypes.c_void_p
    )
    plus_match = _native_symbol(
        library,
        "_ZN16VerilatedContext20commandArgsPlusMatchEPKc",
        ctypes.c_char_p,
        (ctypes.c_void_p, ctypes.c_char_p),
    )
    seed_default64 = _native_symbol(
        library,
        "_ZNK19VerilatedContextImp17randSeedDefault64Ev",
        ctypes.c_uint64,
        (ctypes.c_void_p,),
    )
    context = get_context()
    assert context, "No native Verilator thread context"
    matched = plus_match(context, b"verilator+seed")
    prefix = b"+verilator+seed+"
    assert matched and matched.startswith(prefix), (
        f"Native context did not retain +verilator+seed: {matched!r}"
    )
    seed = int(matched[len(prefix):])
    effective_seed = seed_default64(context)
    print(f"native context seed={seed}, randSeedDefault64={effective_seed}")
    assert effective_seed == (seed << 32) | seed, (
        f"Native Verilator seed state {effective_seed:#x} does not encode seed {seed}"
    )
    assert type(dut) is DUTL2CacheDut
    return seed


@pytest.fixture(autouse=True)
def observe_lifecycle(request, monkeypatch, tmp_path):
    """Pass through to real eval and Finish and verify teardown after each control."""
    case = request.node.name
    if "override" in case:
        monkeypatch.setenv("TOFFEE_UT_SEED", "137")
        expected_seed = 137
    elif "invalid" in case:
        monkeypatch.setenv("TOFFEE_UT_SEED", "0")
        expected_seed = None
    else:
        expected_seed = int(os.environ.get("UCV_SEED", os.environ.get("TOFFEE_UT_SEED", "1")))

    events = []
    instances = []
    construct = DUTL2CacheDut.__init__
    refresh = DUTL2CacheDut.RefreshComb
    finish = DUTL2CacheDut.Finish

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

    monkeypatch.setattr(DUTL2CacheDut, "__init__", construct_observed)
    monkeypatch.setattr(DUTL2CacheDut, "RefreshComb", refresh_observed)
    monkeypatch.setattr(DUTL2CacheDut, "Finish", finish_observed)
    yield
    print(f"fixture lifecycle for {case}: {events}")
    if "invalid" in case:
        assert events == []
    else:
        assert len(instances) == 1
        assert events[-2:] == ["Finish entered", "Finish returned"]
        reset_events = (
            [(0, 0)]
            if "setup_failure" in case
            else [(0, 0), (0, 1), (0, 0)]
        )
        assert events[:-2] == ["constructed", *reset_events]


@pytest.mark.parametrize(
    "expected_seed",
    [1, 137, 1],
    ids=["task", "override", "task_again"],
)
def test_native_fixture_seed(l2_cache_pipeline_native_dut, expected_seed):
    assert _native_seed(l2_cache_pipeline_native_dut) == expected_seed
    assert l2_cache_pipeline_native_dut.clock.value == 0
    assert l2_cache_pipeline_native_dut.reset.value == 0
    assert l2_cache_pipeline_native_dut.toNextPipeline_0_req.value == 0


@pytest.mark.xfail(raises=InjectedFixtureProbeError, strict=True)
def test_native_fixture_setup_failure(l2_cache_pipeline_native_dut):
    pytest.fail("Body reached after the injected setup failure")


@pytest.mark.xfail(raises=InjectedFixtureProbeError, strict=True)
def test_native_fixture_body_failure(l2_cache_pipeline_native_dut):
    raise InjectedFixtureProbeError("fixture probe interrupted test body")


@pytest.mark.xfail(raises=ValueError, strict=True)
def test_native_fixture_invalid_seed(l2_cache_pipeline_native_dut):
    pytest.fail("Body reached after an invalid seed was accepted")
