"""Exercise the seeded native fixture's strict binding and cycle transport."""

import pytest

from suites.cache.l2.testbenches.spec_miss_a_buffer.env.bundle import bound_ports


@pytest.mark.selftest
def test_native_bundle(spec_miss_a_buffer_native_dut):
    """The fixture must validate and retain one real native binding."""
    assert bound_ports(spec_miss_a_buffer_native_dut) is not None


@pytest.mark.selftest
async def test_native_cycle_transport(spec_miss_a_buffer_env):
    """Sanity-check one bound cycle across the real driver and monitor."""
    initial = await spec_miss_a_buffer_env.cycle()
    assert initial.sample.edge == 1
    await spec_miss_a_buffer_env.finish()
