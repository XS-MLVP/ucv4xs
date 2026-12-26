"""Minimal fixture lifecycle smoke test (expanded in stage 8.7)."""

import pytest


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_fixture_binds_and_idles(env):
    assert env.applied_samples == 1  # fixture reset baseline
    sample = env.reset()
    assert sample.out_valid == 0
    env.finish()
