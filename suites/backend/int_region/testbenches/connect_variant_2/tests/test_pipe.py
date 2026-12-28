import os
import pytest
from suites.backend.int_region.testbenches.connect_variant_2.env import WIDTHS
from suites.backend.int_region.testbenches.connect_variant_2.transactions import Beat

A = (1, 2, 1, 3, 4, 0, 5, 1, 6)
B = tuple(((1 << n) - 1) ^ x for n, x in zip(WIDTHS.values(), A))


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario("S-LOAD")
async def test_transfer(connect_variant_2_env):
    """One distinct word must survive exactly one transfer."""
    env = connect_variant_2_env
    assert env.widths() == (dict(WIDTHS, reset=1, fire=1, flush=1, valid=1),
                            dict(WIDTHS, valid=1))
    assert await env.transfer(A) == {0: "consumed"}


@pytest.mark.asyncio
@pytest.mark.scenario("S-RESET")
async def test_reset(connect_variant_2_env):
    """空或满时拉高reset并跨沿保持，账本预期高有效异步复位立即清空，排空后再检查一拍。"""
    env = connect_variant_2_env
    await env.run([Beat(reset=True), Beat(A), Beat(reset=True), Beat(), Beat(B), Beat(fire=True), Beat()], "RESET")


@pytest.mark.asyncio
@pytest.mark.scenario("S-HOLD")
async def test_hold(connect_variant_2_env):
    """无输入无消费无冲刷且扰动输入数据，账本预期空态保持空或满态保持原事务，排空后再检查一拍。"""
    env = connect_variant_2_env
    await env.run([Beat(), Beat(A), Beat(noise=B), Beat(noise=B), Beat(fire=True), Beat()], "HOLD")


@pytest.mark.asyncio
@pytest.mark.scenario("S-POP")
async def test_pop(connect_variant_2_env):
    """满态仅rightOutFire，账本预期消费后清空且不重复交付，排空后再检查一拍。"""
    env = connect_variant_2_env
    await env.run([Beat(A), Beat(fire=True), Beat()], "POP")


@pytest.mark.asyncio
@pytest.mark.scenario("S-SWAP")
async def test_swap(connect_variant_2_env):
    """满态消费与输入并发无冲刷，账本预期消费旧项并登记不同新项，排空后再检查一拍。"""
    env = connect_variant_2_env
    await env.run([Beat(A), Beat(B, fire=True), Beat(A, fire=True), Beat(fire=True), Beat()], "SWAP")


@pytest.mark.asyncio
@pytest.mark.scenario("S-FLUSH")
async def test_flush(connect_variant_2_env):
    """空满冲刷并交叉输入和合法消费，账本预期丢弃存量及同拍输入且恢复后不重现，排空后再检查一拍。"""
    env = connect_variant_2_env
    beats = []
    for full, fire in [(False, False), (True, False), (True, True)]:
        for word in (None, B):
            if full:
                beats.append(Beat(A))
            beats.extend([Beat(word, fire=fire, flush=True), Beat()])
    beats.extend([Beat(B), Beat(fire=True), Beat()])
    await env.run(beats, "FLUSH")


@pytest.mark.asyncio
@pytest.mark.scenario("S-OVER")
async def test_over(connect_variant_2_env):
    """满槽仅输入的端口压力，账本预期满槽未消费时新输入覆盖旧值，排空后再检查一拍。"""
    env = connect_variant_2_env
    await env.run([Beat(A), Beat(B), Beat(fire=True), Beat()], "OVER")


def histories(seed, target):
    from random import Random
    rng = Random(seed)

    def word():
        return tuple(rng.getrandbits(n) for n in WIDTHS.values())

    for i in range(24):
        yield Beat(word())
        for _ in range(rng.randrange(1, 6)):
            yield Beat(noise=word())
        if target == "RESET":
            yield Beat(reset=True)
        elif target == "FLUSH":
            yield Beat(word() if i & 1 else None, fire=bool(i & 2), flush=True)
        else:
            if target in ("SWAP", "OVER"):
                yield Beat(word(), fire=target == "SWAP")
            yield Beat(fire=True)
        yield Beat()


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-RESET")
async def test_random_reset(connect_variant_2_env, request):
    """Recheck RESET after seeded multi-cycle retention and noise."""
    env = connect_variant_2_env
    seed = int(os.environ.get("UCV_SEED", "1"))
    await env.run(histories(seed, "RESET"), "RESET")


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-LOAD")
async def test_random_load(connect_variant_2_env, request):
    """Recheck LOAD after seeded multi-cycle retention and noise."""
    env = connect_variant_2_env
    seed = int(os.environ.get("UCV_SEED", "1"))
    await env.run(histories(seed, "LOAD"), "LOAD")


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-HOLD")
async def test_random_hold(connect_variant_2_env, request):
    """Recheck HOLD after seeded multi-cycle retention and noise."""
    env = connect_variant_2_env
    seed = int(os.environ.get("UCV_SEED", "1"))
    await env.run(histories(seed, "HOLD"), "HOLD")


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-POP")
async def test_random_pop(connect_variant_2_env, request):
    """Recheck POP after seeded multi-cycle retention and noise."""
    env = connect_variant_2_env
    seed = int(os.environ.get("UCV_SEED", "1"))
    await env.run(histories(seed, "POP"), "POP")


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-SWAP")
async def test_random_swap(connect_variant_2_env, request):
    """Recheck SWAP after seeded multi-cycle retention and noise."""
    env = connect_variant_2_env
    seed = int(os.environ.get("UCV_SEED", "1"))
    await env.run(histories(seed, "SWAP"), "SWAP")


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-FLUSH")
async def test_random_flush(connect_variant_2_env, request):
    """Recheck FLUSH after seeded multi-cycle retention and noise."""
    env = connect_variant_2_env
    seed = int(os.environ.get("UCV_SEED", "1"))
    await env.run(histories(seed, "FLUSH"), "FLUSH")


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-OVER")
async def test_random_over(connect_variant_2_env, request):
    """Recheck OVER after seeded multi-cycle retention and noise."""
    env = connect_variant_2_env
    seed = int(os.environ.get("UCV_SEED", "1"))
    await env.run(histories(seed, "OVER"), "OVER")
