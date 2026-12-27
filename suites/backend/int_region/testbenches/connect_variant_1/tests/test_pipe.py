import pytest

from suites.backend.int_region.testbenches.connect_variant_1.transactions import Beat, WIDTHS


A = tuple((i * 13 + 5) % (1 << w) for i, w in enumerate(WIDTHS))
B = tuple(v ^ ((1 << w) - 1) for v, w in zip(A, WIDTHS))
POP = Beat(fire=True)


@pytest.mark.api
@pytest.mark.scenario("S-LOAD")
async def test_load(connect_variant_1_env):
    """Input copy visible immediately after acceptance, gone after retirement."""
    env = connect_variant_1_env
    got, empty = await env.run("LOAD", [Beat.offer(A), POP])
    assert got.widths == WIDTHS
    assert got.data == A and got.valid == 1
    assert empty.valid == 0


@pytest.mark.scenario("S-RESET")
async def test_reset(connect_variant_1_env):
    """写 A 后在两沿间拉高复位，跨沿再释放。注销全部身份并检查释放空拍。当拍不符即失败，剩余项下一拍消费，再查两空拍。父级许可待证"""
    env = connect_variant_1_env
    await env.run("RESET", [Beat.offer(A), Beat(reset=True), Beat(), Beat.offer(B), POP], start_low=True)


@pytest.mark.scenario("S-HOLD")
async def test_hold(connect_variant_1_env):
    """空槽等待再装 A，输入无效改变数据并停顿三拍。每拍对照未出队快照或空队。当拍不符即失败，剩余项下一拍消费，再查两空拍。父级许可待证"""
    env = connect_variant_1_env
    await env.run("HOLD", [Beat(), Beat.offer(A), Beat(B), Beat(), Beat(B), POP])


@pytest.mark.scenario("S-POP")
async def test_pop(connect_variant_1_env):
    """写 A 后只给一次 rightOutFire。移除 A 后确认无第二次有效。当拍不符即失败，剩余项下一拍消费，再查两空拍。父级许可待证"""
    env = connect_variant_1_env
    await env.run("POP", [Beat.offer(A), POP, Beat(), Beat.offer(B), POP])


@pytest.mark.scenario("S-SWAP")
async def test_swap(connect_variant_1_env):
    """写 A 后同时消费并送不同 B。先核对旧队首 A 再出队入 B，比对 B 全字段。当拍不符即失败，剩余项下一拍消费，再查两空拍。父级许可待证"""
    env = connect_variant_1_env
    await env.run("SWAP", [Beat.offer(A), Beat.offer(B, retire=True), Beat.offer(A, retire=True), POP])


@pytest.mark.scenario("S-FLUSH")
async def test_flush(connect_variant_1_env):
    """驻留 A 时冲刷，另测冲刷与消费及写 B 重合。撤销全部候选项，后续仅允许新发射。当拍不符即失败，剩余项下一拍消费，再查两空拍。父级许可待证"""
    env = connect_variant_1_env
    await env.run("FLUSH", [Beat.offer(A), Beat(flush=True), Beat(), Beat.offer(A),
                            Beat.offer(B, retire=True, cancel=True), Beat(), Beat.offer(B), POP])


@pytest.mark.scenario("S-LOAD")
async def test_patterns(connect_variant_1_env):
    """Transport-only boundary vectors, separated by explicit retirement."""
    env = connect_variant_1_env
    zero = (0,) * len(WIDTHS)
    ones = tuple((1 << w) - 1 for w in WIDTHS)
    vectors = [zero, ones]
    for index, width in enumerate(WIDTHS):
        words = list(zero)
        words[index] = 1 << (width - 1)
        vectors.append(tuple(words))
    responses = await env.run("LOAD", [beat for v in vectors for beat in (Beat.offer(v), POP)])
    assert [r.data for r in responses if r.valid] == vectors
