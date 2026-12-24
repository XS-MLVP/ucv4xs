"""Real selftest: the Bundle samples every one of the 153 declared pins."""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.bundle import PORT_INDEX, MemCtrlBundle


@pytest.mark.selftest
def test_bundle_sample_contains_every_declared_pin(mem_ctrl__native_dut):
    native_dut = mem_ctrl__native_dut
    bundle = MemCtrlBundle.from_dut(native_dut)
    sampled = bundle.sample()
    assert set(sampled) >= set(PORT_INDEX)
    for name in PORT_INDEX:
        assert sampled[name] is not None
