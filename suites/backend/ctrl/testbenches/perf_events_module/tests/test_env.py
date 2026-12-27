import pytest
from toffee import ScoreboardMismatch


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_capture(perf_events_module_env, monkeypatch):
    env = perf_events_module_env
    assert await env.cycle(0, 1, 9, 9) == 9
    completed = env.count
    sample = env.observe
    monkeypatch.setattr(env, "observe", lambda: sample() ^ 1)
    with pytest.raises(ScoreboardMismatch):
        await env.cycle(0, 1, 9, 9)
    assert env.count == completed
