from random import Random

import pytest

from suites.memblock.dcache.testbenches.miss_ready_gen.env.ucagent import zero_stimulus
from suites.memblock.dcache.testbenches.miss_ready_gen.env.ucagent.bundle import channel_bits


def _random_stimulus(rng, channels=(0, 1, 2, 3), valid_mask=None):
    stimulus = zero_stimulus()
    for index, ch in enumerate(channels):
        if valid_mask is not None and ch < 4:
            stimulus[f"ch{ch}"]["in_valid"] = (valid_mask >> ch) & 1
        else:
            stimulus[f"ch{ch}"]["in_valid"] = rng.randrange(2)
        stimulus[f"ch{ch}"]["queryMQ_ready"] = rng.randrange(2)
        for name, width in channel_bits(ch).items():
            stimulus[f"ch{ch}"]["in_bits"][name] = rng.randrange(1 << width)
    return stimulus


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("SC-001")
async def test_random_request_vectors(uca_miss_ready_gen_env, request):
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    uca_miss_ready_gen_env.reset()
    for _ in range(16):
        stimulus = _random_stimulus(rng)
        await uca_miss_ready_gen_env.evaluate(stimulus, matrix_id="M-001")
    uca_miss_ready_gen_env.finish()


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("SC-003")
async def test_random_channel_isolation(uca_miss_ready_gen_env, request):
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    uca_miss_ready_gen_env.reset()
    for _ in range(12):
        valid_mask = rng.randrange(1, 16)
        stimulus = _random_stimulus(rng, valid_mask=valid_mask)
        await uca_miss_ready_gen_env.evaluate(stimulus, matrix_id="M-003")
    uca_miss_ready_gen_env.finish()


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("SC-004")
async def test_random_field_values(uca_miss_ready_gen_env, request):
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    uca_miss_ready_gen_env.reset()
    for _ in range(8):
        await uca_miss_ready_gen_env.evaluate(_random_stimulus(rng, channels=(0,)), matrix_id="M-004")
        await uca_miss_ready_gen_env.evaluate(_random_stimulus(rng, channels=(1, 2, 3)), matrix_id="M-005")
    uca_miss_ready_gen_env.finish()


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("SC-005")
async def test_random_history_replay(uca_miss_ready_gen_env, request):
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    uca_miss_ready_gen_env.reset()
    for _ in range(3):
        target = _random_stimulus(rng)
        other = _random_stimulus(rng)
        while other == target:
            other = _random_stimulus(rng)
        first = await uca_miss_ready_gen_env.evaluate(target, matrix_id="M-007")
        hold = await uca_miss_ready_gen_env.evaluate(target, matrix_id="M-006")
        assert hold == first
        await uca_miss_ready_gen_env.evaluate(other, matrix_id="M-007")
        replay = await uca_miss_ready_gen_env.evaluate(target, matrix_id="M-006")
        assert replay == first
    uca_miss_ready_gen_env.finish()
