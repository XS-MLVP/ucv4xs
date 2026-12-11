"""Smoke the public MMIO transaction fixture's checked idle and completion path."""

from ..transactions import EdgeExpectation, Outputs, Stimulus


async def test_smoke(mmio_env):
    idle = Outputs(request_ready=True)
    observed = await mmio_env.cycle(Stimulus(), EdgeExpectation(idle, idle))
    assert observed == idle
    await mmio_env.finish()
