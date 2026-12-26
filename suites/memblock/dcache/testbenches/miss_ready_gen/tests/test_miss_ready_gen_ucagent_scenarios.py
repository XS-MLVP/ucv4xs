from copy import deepcopy

import pytest

from suites.memblock.dcache.testbenches.miss_ready_gen.env.ucagent import zero_stimulus
from suites.memblock.dcache.testbenches.miss_ready_gen.env.ucagent.bundle import channel_bits


@pytest.mark.scenario("SC-003")
@pytest.mark.asyncio
async def test_channel_independence(uca_miss_ready_gen_env):
    uca_miss_ready_gen_env.reset()
    base = zero_stimulus()
    base_actual = await uca_miss_ready_gen_env.evaluate(base, matrix_id="M-003")
    for ch in range(4):
        stimulus = deepcopy(base)
        stimulus[f"ch{ch}"]["in_valid"] = 1
        stimulus[f"ch{ch}"]["queryMQ_ready"] = 1
        stimulus[f"ch{ch}"]["in_bits"]["source"] = 1
        actual = await uca_miss_ready_gen_env.evaluate(stimulus, matrix_id="M-003")
        assert actual[f"ch{ch}"]["queryMQ_valid"] == 1
        assert actual[f"ch{ch}"]["in_ready"] == 1
        assert actual[f"ch{ch}"]["queryMQ_bits"]["source"] == 1
        for other in range(4):
            if other != ch:
                assert actual[f"ch{other}"] == base_actual[f"ch{other}"]

    multi = deepcopy(base)
    for ch in (0, 2):
        multi[f"ch{ch}"]["in_valid"] = 1
        multi[f"ch{ch}"]["in_bits"]["cmd"] = 0x1F
    multi["ch0"]["queryMQ_ready"] = 1
    await uca_miss_ready_gen_env.evaluate(multi, matrix_id="M-003")

    for ready in range(16):
        stimulus = zero_stimulus()
        for ch in range(4):
            stimulus[f"ch{ch}"]["in_valid"] = 1
            stimulus[f"ch{ch}"]["in_bits"]["source"] = ch + 1
            stimulus[f"ch{ch}"]["queryMQ_ready"] = (ready >> ch) & 1
        await uca_miss_ready_gen_env.evaluate(stimulus, matrix_id="M-003")
    uca_miss_ready_gen_env.finish()


def _channel_stimulus(channels, value_fn):
    stimulus = zero_stimulus()
    for ch in channels:
        widths = channel_bits(ch)
        for name, width in widths.items():
            stimulus[f"ch{ch}"]["in_bits"][name] = value_fn(width)
    return stimulus


@pytest.mark.scenario("SC-004")
@pytest.mark.asyncio
async def test_field_fidelity(uca_miss_ready_gen_env):
    uca_miss_ready_gen_env.reset()
    ch0_widths = channel_bits(0)
    max_ch0 = max(ch0_widths.values())

    await uca_miss_ready_gen_env.evaluate(_channel_stimulus((0,), lambda w: 0), matrix_id="M-004")
    await uca_miss_ready_gen_env.evaluate(
        _channel_stimulus((0,), lambda w: (1 << w) - 1), matrix_id="M-004"
    )
    await uca_miss_ready_gen_env.evaluate(
        _channel_stimulus((0,), lambda w: 5 if w >= 3 else (1 << w) - 1),
        matrix_id="M-004",
    )
    for bit in range(max_ch0):
        stimulus = _channel_stimulus(
            (0,), lambda w, bit=bit: (1 << bit) if bit < w else 0
        )
        await uca_miss_ready_gen_env.evaluate(stimulus, matrix_id="M-004")

    ch123_widths = channel_bits(1)
    max_ch123 = max(ch123_widths.values())
    await uca_miss_ready_gen_env.evaluate(_channel_stimulus((1, 2, 3), lambda w: 0), matrix_id="M-005")
    await uca_miss_ready_gen_env.evaluate(
        _channel_stimulus((1, 2, 3), lambda w: (1 << w) - 1), matrix_id="M-005"
    )
    await uca_miss_ready_gen_env.evaluate(
        _channel_stimulus((1, 2, 3), lambda w: 5 if w >= 3 else (1 << w) - 1),
        matrix_id="M-005",
    )
    for bit in range(max_ch123):
        stimulus = _channel_stimulus(
            (1, 2, 3), lambda w, bit=bit: (1 << bit) if bit < w else 0
        )
        await uca_miss_ready_gen_env.evaluate(stimulus, matrix_id="M-005")
    uca_miss_ready_gen_env.finish()


@pytest.mark.scenario("SC-005")
@pytest.mark.asyncio
async def test_zero_state_history(uca_miss_ready_gen_env):
    uca_miss_ready_gen_env.reset()
    first_input = zero_stimulus()
    for ch in range(4):
        first_input[f"ch{ch}"]["in_valid"] = 1
        first_input[f"ch{ch}"]["in_bits"]["source"] = ch + 1
        first_input[f"ch{ch}"]["queryMQ_ready"] = ch & 1
    second_input = deepcopy(first_input)
    second_input["ch0"]["in_bits"]["addr"] = 0x1234
    second_input["ch1"]["in_valid"] = 0
    second_input["ch2"]["queryMQ_ready"] = 1

    first = await uca_miss_ready_gen_env.evaluate(first_input, matrix_id="M-007")
    hold_one = await uca_miss_ready_gen_env.evaluate(first_input, matrix_id="M-006")
    hold_two = await uca_miss_ready_gen_env.evaluate(first_input, matrix_id="M-006")
    assert hold_one == first
    assert hold_two == first
    changed = await uca_miss_ready_gen_env.evaluate(second_input, matrix_id="M-007")
    assert changed["ch0"]["queryMQ_bits"]["addr"] == 0x1234
    assert changed["ch1"]["queryMQ_valid"] == 0
    replay = await uca_miss_ready_gen_env.evaluate(first_input, matrix_id="M-006")
    assert replay == first
    uca_miss_ready_gen_env.finish()
