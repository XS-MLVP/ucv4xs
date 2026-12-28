import os
import pytest

from suites.backend.ctrl.testbenches.h_perf_counter.transactions import Event, Response, configure


@pytest.mark.api
@pytest.mark.scenario("S-SEL")
async def test_first(h_perf_counter_env):
    """All-OR with a single nonzero input is identity at edge four."""
    env = h_perf_counter_env
    event = configure((1, 0, 0, 0), (0, 0, 0), (37,) + (0,) * 25)
    assert await env.run([event], "M-SEL") == [Response(1, 4, 37, 6)]


@pytest.mark.scenario("S-SEL")
async def test_sel(h_perf_counter_env):
    """逐槽扫描标签和重复项，按透传编号在 n+3 比较并排空。"""
    env = h_perf_counter_env
    labels = tuple(range(1, 27))
    events = [Event(i << shift, labels) for shift in (0, 10, 20, 30)
              for i in range(27)]
    events.append(configure((26,) * 4, (0,) * 3, labels))
    out = await env.run(events, "M-SEL")
    assert [r.value for r in out] == list(range(27)) * 4 + [26]


@pytest.mark.scenario("S-MASK")
async def test_mask(h_perf_counter_env):
    """仅翻转选择高位，按标签26在 n+3 比较并排空。"""
    env = h_perf_counter_env
    words = [26] + [26 | (1 << (base + bit)) for base in (0, 10, 20, 30)
                    for bit in range(5, 10)]
    out = await env.run([Event(w, tuple(range(1, 27))) for w in words], "M-MASK")
    assert all(r.value == 26 for r in out)


@pytest.mark.scenario("S-OPS")
async def test_ops(h_perf_counter_env):
    """遍历三节点编码，按集合运算在 n+3 比较并排空。"""
    env = h_perf_counter_env
    from itertools import product
    events = [configure((1, 2, 3, 4), codes, data + (0,) * 22)
              for codes in product((0, 1, 2, 4), repeat=3)
              for data in ((3, 5, 27, 41), (5, 3, 41, 27), (21, 42, 63, 0))]
    await env.run(events, "M-OPS")


@pytest.mark.scenario("S-WRAP")
async def test_wrap(h_perf_counter_env):
    """隔离各加法节点，按63或回绕零在 n+3 比较并排空。"""
    env = h_perf_counter_env
    events = []
    for slots, codes in [((1, 2, 0, 0), (4, 0, 0)),
                         ((0, 0, 1, 2), (0, 4, 0)),
                         ((1, 0, 2, 0), (0, 0, 4))]:
        for pair in ((62, 1), (1, 62), (63, 1), (1, 63)):
            events.append(configure(slots, codes, pair + (0,) * 24))
    out = await env.run(events, "M-WRAP")
    assert [r.value for r in out] == [63, 63, 0, 0] * 3


@pytest.mark.scenario("S-PRIO")
async def test_prio(h_perf_counter_env):
    """多热和保留位压力，按单热手算值在 n+3 比较并排空。"""
    env = h_perf_counter_env
    events, answers = [], []
    for slots, shift in [((1, 2, 0, 0), 40), ((0, 0, 1, 2), 45),
                         ((1, 0, 2, 0), 50)]:
        base = configure(slots, (0,) * 3, (3, 5) + (0,) * 24)
        for code in range(32):
            events.append(Event(base.word | code << shift, base.values))
            answers.append((7, 1, 6, 1, 8, 1, 6, 1)[code % 8])
    for bit in range(55, 64):
        events.append(Event(base.word | 1 << bit, base.values))
        answers.append(7)
    out = await env.run(events, "M-PRIO")
    assert [r.value for r in out] == answers


@pytest.mark.scenario("S-FLOW")
async def test_flow(h_perf_counter_env):
    """连续变更配置，按手算顺序在 n+3 比较并排空。"""
    env = h_perf_counter_env
    values = (3, 5, 26) + (0,) * 23
    events = [configure((a, b, 0, 0), (c, 0, 0), values)
              for a, b, c in [(1, 2, 1), (3, 0, 0), (1, 2, 4), (2, 1, 2)]]
    out = await env.run(events * 8, "M-FLOW")
    assert [r.value for r in out] == [1, 26, 8, 6] * 8


@pytest.mark.random
@pytest.mark.scenario("S-OPS", "S-FLOW", "S-SEL")
async def test_stream(h_perf_counter_env, request):
    """Vary all channels together and check each accepted word three edges later."""
    env = h_perf_counter_env
    from random import Random

    rng = Random(int(os.environ.get("UCV_SEED", "1")))
    events = [
        configure(tuple(rng.randrange(27) for _ in range(4)),
                  tuple(rng.choice((0, 1, 2, 4)) for _ in range(3)),
                  tuple(rng.randrange(64) for _ in range(26)))
        for _ in range(512)
    ]
    responses = await env.run(events, "M-OPS")
    assert [r.observed_edge for r in responses] == list(range(4, 516))
