import os
import pytest
from suites.backend.int_region.testbenches.connect_variant_6.transactions import Cycle, transfer, drain

A = (1, 2, 1, 0, 3, 4, 5, 6, 1, 7, 1, 8, 9)
BITS = (32, 12, 1, 1, 64, 64, 8, 64, 1, 8, 1, 8, 5)
B = tuple(x ^ ((1 << n) - 1) for x, n in zip(A, BITS))


@pytest.mark.api
@pytest.mark.scenario("S-LOAD")
async def test_load(connect_variant_6_env, connect_variant_6_check):
    """First post-edge response equals the offered item. Drain once and check silence."""
    env = connect_variant_6_env
    ut_check = connect_variant_6_check
    trace = await env.run([transfer(A), *drain()])
    valid, data = trace[0][2]
    ut_check("M-LOAD-0", expected=1, actual=valid)
    ut_check("M-LOAD-1", expected=A, actual=data)
    assert env.data_widths == BITS


@pytest.mark.scenario("S-RESET")
async def test_reset(connect_variant_6_env, connect_variant_6_check):
    """空或满时 reset 拉高。在两沿间置位并跨沿保持，同时送B 立即为空，释放后空两拍。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。"""
    env = connect_variant_6_env
    ut_check = connect_variant_6_check
    for first in (Cycle(), transfer(A)):
        trace = await env.run([first, Cycle(B, reset=1), Cycle(), Cycle()], cold_start=True)
        ut_check("M-RESET-0", expected=(0, ()), actual=trace[1][1])
        for _, _, post in trace[1:]:
            ut_check("M-RESET-1", expected=(0, ()), actual=post)


@pytest.mark.scenario("S-HOLD")
async def test_hold(connect_variant_6_env, connect_variant_6_check):
    """无输入无消费，输入数据可扰动，无复位和冲刷。连续三拍扰动无效输入 逐拍与扰动前占用及有效快照相同。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。"""
    env = connect_variant_6_env
    ut_check = connect_variant_6_check
    trace = await env.run([Cycle(), transfer(A), *[Cycle(noise=B)] * 3, *drain()])
    for i in (0, 2, 3, 4):
        valid, data = trace[i][2]
        ut_check("M-HOLD-0", expected=int(i != 0), actual=valid)
        if i:
            ut_check("M-HOLD-1", expected=A, actual=data)


@pytest.mark.scenario("S-POP")
async def test_pop(connect_variant_6_env, connect_variant_6_check):
    """满槽 rightOutFire 且无输入，无复位和冲刷。先装A再单拍消费 沿前为A，沿后立即为空。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。"""
    env = connect_variant_6_env
    ut_check = connect_variant_6_check
    trace = await env.run([transfer(A), *drain()])
    ut_check("M-POP-0", expected=(1, A), actual=trace[1][1])
    for _, _, post in trace[1:]:
        ut_check("M-POP-1", expected=(0, ()), actual=post)


@pytest.mark.scenario("S-SWAP")
async def test_swap(connect_variant_6_env, connect_variant_6_check):
    """满槽消费同时有效输入，无复位和冲刷。先装A再送互补B 沿前A沿后B，均按输入快照逐字段核对。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。"""
    env = connect_variant_6_env
    ut_check = connect_variant_6_check
    trace = await env.run([transfer(A), transfer(B, replace=True), *drain()])
    ut_check("M-SWAP-0", expected=(1, A), actual=trace[1][1])
    ut_check("M-SWAP-1", expected=(1, B), actual=trace[1][2])


@pytest.mark.scenario("S-FLUSH")
async def test_flush(connect_variant_6_env, connect_variant_6_check):
    """非复位时 isFlush，可并发消费或输入。分别空槽及装A后冲刷并送B 本沿后为空，后续空拍无A或B。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。"""
    env = connect_variant_6_env
    ut_check = connect_variant_6_check
    for first, fire, payload in [
        (Cycle(), 0, B), (transfer(A), 0, B), (transfer(A), 1, B),
        (transfer(A), 0, ()), (transfer(A), 1, ()),
    ]:
        trace = await env.run([first, Cycle(payload, fire=fire, flush=1), Cycle(), Cycle()])
        ut_check("M-FLUSH-0", expected=(0, ()), actual=trace[1][2])
        for _, _, post in trace[2:]:
            ut_check("M-FLUSH-1", expected=(0, ()), actual=post)


@pytest.mark.random
@pytest.mark.scenario("S-RESET")
@pytest.mark.scenario("S-LOAD")
@pytest.mark.scenario("S-HOLD")
@pytest.mark.scenario("S-POP")
@pytest.mark.scenario("S-SWAP")
@pytest.mark.scenario("S-FLUSH")
async def test_history(connect_variant_6_env, request):
    """Replay variable stalls and replacement chains with explicit terminal events."""
    env = connect_variant_6_env
    import random
    rng = random.Random(int(os.environ.get("UCV_SEED", "1")))

    def word():
        return tuple(rng.getrandbits(n) for n in BITS)

    beats = []
    for i in range(36):
        beats.append(transfer(word()))
        for _ in range(rng.randint(1, 5)):
            beats.extend(Cycle(noise=word()) for _ in range(rng.randrange(6)))
            beats.append(transfer(word(), replace=True))
        if i % 3 == 0:
            beats.extend(drain())
        else:
            beats.extend([Cycle(word(), reset=int(i % 3 == 1), flush=int(i % 3 == 2)),
                          Cycle(), Cycle()])
    history = await env.run(beats)
    assert len(history) == len(beats)
