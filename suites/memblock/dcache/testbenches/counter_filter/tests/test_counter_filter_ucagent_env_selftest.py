import pytest
from toffee import ScoreboardMismatch


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reset_enqueue_query_selftest(uca_counter_filter_env):
    await uca_counter_filter_env.reset()
    first = await uca_counter_filter_env.step(
        loads=[(0x5A, 2)],
        queries=[(0x5A, 2, True), None, None],
        context="selftest enqueue cycle",
    )
    assert first.hits == (0, 0, 0)
    assert first.expected == (0, 0, 0)
    second = await uca_counter_filter_env.step(
        queries=[(0x5A, 2, True), (0x5A, 3, True), (0x5A, 2, False)],
        context="selftest visible cycle",
    )
    assert second.hits == (1, 0, 0)
    assert second.expected == (1, 0, 0)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_checker_negative_control(ut_check):
    ut_check("M-QUERY-INDEPENDENT", expected=(1, 0, 0), actual=(1, 0, 0))
    with pytest.raises(ScoreboardMismatch, match="M-QUERY-INDEPENDENT"):
        ut_check("M-QUERY-INDEPENDENT", expected=(1, 0, 0), actual=(0, 0, 0))
