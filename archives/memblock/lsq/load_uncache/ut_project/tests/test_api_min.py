import pytest

async def test_min_plain_env(env):
    await env.reset()
    await env.finish(timeout_cycles=5)
