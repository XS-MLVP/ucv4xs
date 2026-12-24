"""Constrained-random legal histories for the real WbFuBusyTable DUT.

Stimulus values are drawn from the requested run seed that the root fixture
forwards to the native simulator (``XSeed`` before ``DUTWbFuBusyTable`` is
constructed), so targeted and full runs are reproducible from ``RunToffee``'s
recorded seed.  Randomness only enlarges legal input/history combinations that
the directed scenarios do not enumerate; every accepted edge is still compared
by the independent ``checker.WindowReferenceModel`` and the same completion
ledger is settled as for the directed cases.
"""

import random

import pytest


def _rng(native_seed, salt):
    assert native_seed is not None
    return random.Random(int(native_seed) * 2 + salt)


def _random_bits(rng):
    if rng.random() < 0.25:
        return rng.choice((12, 13, 14, 15))
    return rng.randrange(12)


def _random_channel(rng, active=0.5):
    if rng.random() < active:
        return (1, _random_bits(rng))
    return (0, rng.randrange(16))


async def _settle(env):
    result = await env.finish()
    assert result["outstanding_edges"] == 0
    assert result["captured_edges"] == result["checked_edges"]
    assert result["release_pending"] is False
    return result


@pytest.mark.random
@pytest.mark.scenario(
    "SC-SHIFT-MID",
    "SC-SET-INRANGE",
    "SC-SET-OOB",
    "SC-SET-DUP",
    "SC-CH-DIFF",
    "SC-CH-SAME",
    "SC-CH-SINGLE",
    "SC-INPUT-ACCEPT",
)
async def test_constrained_random_history_matches_reference(wb_fu_busy_table__env, wb_fu_busy_table__native_seed):
    env = wb_fu_busy_table__env
    native_seed = wb_fu_busy_table__native_seed
    rng = _rng(native_seed, 1)
    await env.reset()

    interior = rng.randint(1, 10)
    first = await env.step(ch3=(1, interior), ch4=(0, 0))
    assert first.busy3 == (1 << interior)
    assert first.busy4 == 0x000
    visible = [first.busy3]
    for _ in range(interior + 1):
        edge = await env.tick()
        visible.append(edge.busy3)
        assert edge.busy4 == 0x000
    assert all(value != 0 for value in visible[: interior + 1])
    assert visible[interior + 1] == 0

    edges = []

    def add(ch3, ch4):
        edges.append((ch3, ch4))

    add((1, rng.choice((12, 13, 14, 15))), (0, rng.randrange(16)))
    add((0, rng.randrange(16)), (1, rng.choice((12, 13, 14, 15))))

    duplicate = rng.randrange(12)
    add((1, duplicate), (0, 0))
    add((1, duplicate), (0, 0))

    overlap = rng.randint(1, 11)
    add((1, overlap), (0, 0))
    add((1, overlap - 1), (0, 0))

    same = rng.randrange(12)
    add((1, same), (1, same))

    different3 = rng.randrange(12)
    different4 = rng.choice([index for index in range(12) if index != different3])
    add((1, different3), (1, different4))

    single_bits = rng.randrange(12)
    if rng.random() < 0.5:
        add((1, single_bits), (0, rng.randrange(16)))
    else:
        add((0, rng.randrange(16)), (1, single_bits))

    while len(edges) < 40:
        add(_random_channel(rng), _random_channel(rng))

    for ch3, ch4 in edges:
        await env.step(ch3=ch3, ch4=ch4)

    tail = await env.idle(12)
    assert tail.busy3 == 0x000
    assert tail.busy4 == 0x000
    await _settle(env)


@pytest.mark.random
@pytest.mark.scenario("SC-RESET-NONZERO", "SC-RESET-IDLE")
async def test_constrained_random_reset_histories(wb_fu_busy_table__env, wb_fu_busy_table__native_seed):
    env = wb_fu_busy_table__env
    native_seed = wb_fu_busy_table__native_seed
    rng = _rng(native_seed, 2)
    await env.reset()
    assert env.reset_assert_prior["busy3"] == 0x000
    assert env.reset_assert_prior["busy4"] == 0x000
    assert env.reset_assert_sample["busy3"] == 0x000
    assert env.reset_assert_sample["busy4"] == 0x000
    idle_phases = 1
    nonzero_phases = 0

    for _ in range(3):
        set_index = rng.randint(6, 11)
        await env.step(ch3=(1, set_index), ch4=(1, rng.randrange(12)))
        for _ in range(rng.randint(0, 2)):
            await env.step(_random_channel(rng), _random_channel(rng))

        await env.reset(hold_bits=rng.randrange(16))
        assert (
            env.reset_assert_prior["busy3"] != 0
            or env.reset_assert_prior["busy4"] != 0
        )
        assert env.reset_assert_sample["busy3"] == 0x000
        assert env.reset_assert_sample["busy4"] == 0x000
        nonzero_phases += 1

        await env.reset(hold_bits=rng.randrange(16))
        assert env.reset_assert_prior["busy3"] == 0x000
        assert env.reset_assert_prior["busy4"] == 0x000
        assert env.reset_assert_sample["busy3"] == 0x000
        assert env.reset_assert_sample["busy4"] == 0x000
        idle_phases += 1

    assert nonzero_phases > 0
    assert idle_phases > 0

    tail = await env.idle(12)
    assert tail.busy3 == 0x000
    assert tail.busy4 == 0x000
    await _settle(env)
