"""Fixture self-test: real native DUT, seed wiring and lifecycle."""

import pytest

from dut.LoadQueueUncache import DUTLoadQueueUncache


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_native_dut_fixture_lifecycle(request, native_dut, execution):
    """Fixture yields one real native DUT with declared seed and clean lifecycle."""
    assert isinstance(native_dut, DUTLoadQueueUncache)
    assert type(native_dut).__name__ == "DUTLoadQueueUncache"
    seed = request.config.getoption("toffee_ut_seed")
    assert isinstance(seed, int) and seed >= 1
    assert ("toffee_ut_seed", seed) in request.node.user_properties
    # Reset was applied before yield: valid outputs are inactive.
    assert native_dut.io_uncache_req_valid.value == 0
    assert native_dut.io_mmioWakeup_valid.value == 0
    assert native_dut.io_ncWakeup_valid.value == 0
    assert native_dut.io_rollback_valid.value == 0
    assert native_dut.io_exceptionInfo_valid.value == 0
    assert native_dut.io_rob_mmioBusy.value == 0
    # Execution owns timing advance through the DUT clock backend.
    assert execution is not None
