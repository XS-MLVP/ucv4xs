"""Environment fixture lifecycle check (expanded in stage 8.7)."""

import pytest


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_lifecycle(env, driver, monitor):
    assert driver is env.driver
    assert monitor is env.monitor
    sample = env.reset()
    assert sample.out_valid == 0
    env.finish()
