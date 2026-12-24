"""Fixture self-check: the real native DUT is created, registered and seed-documented."""

import pytest


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_fixture_smoke(pipe_vstd__native_dut, request):
    """Verify the fixture owns a real native DUT and declares the requested seed."""
    native_dut = pipe_vstd__native_dut
    assert type(native_dut).__name__ == "DUTIssuePipeVstd"
    assert type(native_dut.dut).__name__ == "DutUnifiedBase"
    assert ("toffee_ut_seed", 20261203) in request.node.user_properties
    assert any(name == "toffee_ut_native_dut" for name, _ in request.node.user_properties)
