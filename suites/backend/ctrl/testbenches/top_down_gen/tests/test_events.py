import pytest

from suites.backend.ctrl.testbenches.top_down_gen.transactions import Cycle, exercise


@pytest.mark.api
@pytest.mark.scenario("SC-EXEC")
async def test_empty_issue(top_down_gen_env):
    """One empty cycle at edge 4 must produce one pulse at edge 5."""
    env = top_down_gen_env
    samples = await exercise(env, [Cycle()])
    assert env.widths == (1, 5, 1, 1, 5, 1, 1, 1, 1, 1, 1) + (6,) * 6
    assert samples[5].values == (1, 0, 0, 0, 0, 0)
    assert samples[6].values == (0,) * 6


@pytest.mark.scenario("SC-EXEC")
async def test_exec(top_down_gen_env):
    """两域拆分总数3和4，另压测31+1，按 chisel.md 事件意图从输入历史查表，自然数总和分区，延迟为推断，四拍排空。"""
    env = top_down_gen_env
    await exercise(env, [Cycle(a, b) for a in range(32) for b in range(32)])


@pytest.mark.scenario("SC-LOAD")
async def test_load(top_down_gen_env):
    """零发射后切换重放，与一次发射对照，按 chisel.md 事件意图从输入历史查表，无发射历史与重放配对，延迟为推断，四拍排空。"""
    env = top_down_gen_env
    await exercise(env, [Cycle(), Cycle(replay=1), Cycle(1, replay=1),
                         Cycle(replay=1), Cycle(), Cycle(4, replay=1)])


@pytest.mark.scenario("SC-STORE")
async def test_store(top_down_gen_env):
    """交替 noStoreIssued 后一次发射，遍历两满位，按 chisel.md 事件意图从输入历史查表，按两拍前标记与满位集合判定，延迟为推断，四拍排空。"""
    env = top_down_gen_env
    stream = []
    for full in range(4):
        for previous in (0, 1):
            for now in (0, 1):
                stream.extend([Cycle(2, no_store=previous), Cycle(1, no_store=now),
                               Cycle(3 + now, full=full)])
    stream.extend([Cycle(), Cycle(1, no_store=0), Cycle(4, full=1)])
    await exercise(env, stream)


@pytest.mark.scenario("SC-L1")
async def test_l1(top_down_gen_env):
    """空发射后重放并开关一级，按 chisel.md 事件意图从输入历史查表，连续缺失深度至少1且发生加载阻塞，延迟为推断，四拍排空。"""
    env = top_down_gen_env
    stream = []
    for mask in range(8):
        stream.extend([Cycle(), Cycle(4, replay=1, misses=mask)])
    stream.extend([Cycle(), Cycle(4, misses=7)])
    observations = await exercise(env, stream)
    for mask in range(8):
        assert observations[6 + 2 * mask].values[3] == int(mask in [1,3,5,7])


@pytest.mark.scenario("SC-L2")
async def test_l2(top_down_gen_env):
    """重放下切换一级且二级置位，按 chisel.md 事件意图从输入历史查表，连续缺失深度至少2且发生加载阻塞，延迟为推断，四拍排空。"""
    env = top_down_gen_env
    stream = []
    for mask in range(8):
        stream.extend([Cycle(), Cycle(4, replay=1, misses=mask)])
    stream.extend([Cycle(), Cycle(4, misses=7)])
    observations = await exercise(env, stream)
    for mask in range(8):
        assert observations[6 + 2 * mask].values[4] == int(mask in [3,7])


@pytest.mark.scenario("SC-L3")
async def test_l3(top_down_gen_env):
    """重放下三级全置与缺二级对照，按 chisel.md 事件意图从输入历史查表，连续缺失深度为3且发生加载阻塞，延迟为推断，四拍排空。"""
    env = top_down_gen_env
    stream = []
    for mask in range(8):
        stream.extend([Cycle(), Cycle(4, replay=1, misses=mask)])
    stream.extend([Cycle(), Cycle(4, misses=7)])
    observations = await exercise(env, stream)
    for mask in range(8):
        assert observations[6 + 2 * mask].values[5] == int(mask in [7])
