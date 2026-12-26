"""Constrained-random scenario tests for DCacheEccCorrect on the real DUT.

Each test derives its stimulus from the same seed the native fixture declares
and forwards to the native constructor (`toffee_ut_seed`), then compares every
exported correctedTag/correctedData bit against the independent input-history
oracle in `env`.  Marked `random` and bound to one verification-specification
scenario; these tests supplement, never replace, the directed API scenarios.
"""

import random

import pytest

from env import (
    ControlRequest,
    DataRequest,
    ResetRequest,
    TagRequest,
)

TAG_BITS = 36
DATA_BITS = 16
N_WAYS = 4
N_BANKS = 32


def xor_tags(tags, masks):
    return tuple(tag ^ mask for tag, mask in zip(tags, masks))


def xor_data(data, masks):
    return tuple(value ^ mask for value, mask in zip(data, masks))


def tag_request(tags, masks, *, enable=1, reset=0):
    return TagRequest.from_mapping(
        {"tags": tags, "masks": masks, "enable": enable, "reset": reset}
    )


def data_request(data, masks, **optional):
    fields = {"data": data, "masks": masks}
    fields.update(optional)
    return DataRequest.from_mapping(fields)


def scenario_rng(request, scenario):
    """Return a reproducible RNG tied to the fixture-declared seed."""
    seed = int(request.config.getoption("toffee_ut_seed"))
    declared = [
        value
        for key, value in request.node.user_properties
        if key == "toffee_ut_seed"
    ]
    assert declared == [seed], (declared, seed)
    print(f"random scenario={scenario} seed={seed}")
    return random.Random(f"{seed}:{scenario}")


def single_or_zero_mask(rng, width):
    if rng.random() < 0.25:
        return 0
    return 1 << rng.randrange(width)


def multi_bit_mask(rng, width):
    while True:
        value = rng.getrandbits(width)
        if value.bit_count() >= 2:
            return value


def random_tags(rng):
    return tuple(rng.getrandbits(TAG_BITS) for _ in range(N_WAYS))


def random_data(rng):
    return tuple(rng.getrandbits(DATA_BITS) for _ in range(N_BANKS))


async def reset_idle(env):
    outcome = await env.submit_reset(ResetRequest.from_mapping({"tag_enable": 0}))
    assert outcome.emitted is True and outcome.accepted is True
    assert outcome.acceptance == "async_reset_asserted_then_released_idle"
    env.check_outcome(outcome)
    return outcome


@pytest.mark.random
@pytest.mark.scenario("S-TAG-ENABLE-BASIC")
async def test_random_tag_enable_basic_capture_and_xor(env, request):
    rng = scenario_rng(request, "S-TAG-ENABLE-BASIC")
    await reset_idle(env)
    for _ in range(16):
        tags = random_tags(rng)
        masks = tuple(single_or_zero_mask(rng, TAG_BITS) for _ in range(N_WAYS))
        outcome = await env.submit_tag(tag_request(tags, masks))
        assert outcome.accepted is True
        assert outcome.acceptance == "enabled_edge"
        expected = xor_tags(tags, masks)
        assert outcome.expected_tags == expected
        assert outcome.response.corrected_tags == expected
        env.check_outcome(outcome)
    env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-TAG-HOLD")
async def test_random_tag_hold_history_keeps_last_capture(env, request):
    rng = scenario_rng(request, "S-TAG-HOLD")
    await reset_idle(env)
    tags = random_tags(rng)
    masks = tuple(single_or_zero_mask(rng, TAG_BITS) for _ in range(N_WAYS))
    captured = await env.submit_tag(tag_request(tags, masks))
    assert captured.accepted is True and captured.acceptance == "enabled_edge"
    held = xor_tags(tags, masks)
    assert captured.response.corrected_tags == held
    env.check_outcome(captured)

    for _ in range(rng.randint(2, 6)):
        new_tags = random_tags(rng)
        new_masks = tuple(single_or_zero_mask(rng, TAG_BITS) for _ in range(N_WAYS))
        outcome = await env.submit_tag(tag_request(new_tags, new_masks, enable=0))
        assert outcome.accepted is False
        assert outcome.acceptance == "hold_disabled"
        assert outcome.response.corrected_tags == held
        env.check_outcome(outcome)
    env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-TAG-HOLD-REENABLE")
async def test_random_tag_reenable_history_sequence(env, request):
    rng = scenario_rng(request, "S-TAG-HOLD-REENABLE")
    await reset_idle(env)
    expected = (0, 0, 0, 0)
    for step in range(12):
        tags = random_tags(rng)
        masks = tuple(single_or_zero_mask(rng, TAG_BITS) for _ in range(N_WAYS))
        if step == 0:
            enable = 1
        elif step == 1:
            enable = 0
        elif step == 2:
            enable = 1
        else:
            enable = 1 if rng.random() < 0.5 else 0
        outcome = await env.submit_tag(tag_request(tags, masks, enable=enable))
        if enable:
            expected = xor_tags(tags, masks)
            assert outcome.accepted is True
            assert outcome.acceptance == "enabled_edge"
        else:
            assert outcome.accepted is False
            assert outcome.acceptance == "hold_disabled"
        assert outcome.response.corrected_tags == expected
        env.check_outcome(outcome)
    env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-RESET-DATA-PATH")
async def test_random_reset_phases_with_random_data_inputs(env, request):
    rng = scenario_rng(request, "S-RESET-DATA-PATH")
    await reset_idle(env)
    tags = random_tags(rng)
    masks = tuple(single_or_zero_mask(rng, TAG_BITS) for _ in range(N_WAYS))
    captured = await env.submit_tag(tag_request(tags, masks))
    assert captured.accepted is True
    env.check_outcome(captured)

    for index in range(10):
        data = random_data(rng)
        data_masks = tuple(single_or_zero_mask(rng, DATA_BITS) for _ in range(N_BANKS))
        reset = 1 if index % 2 == 0 else 0
        tag_enable = rng.randint(0, 1)
        data_outcome = await env.submit_data(
            data_request(data, data_masks, reset=reset, tag_enable=tag_enable)
        )
        assert data_outcome.accepted is None
        assert data_outcome.acceptance == "combinational_settled"
        assert data_outcome.response.corrected_data == xor_data(data, data_masks)
        env.check_outcome(data_outcome)
        control_outcome = await env.submit_control(
            ControlRequest.from_mapping({"reset": reset, "tag_enable": tag_enable})
        )
        env.check_outcome(control_outcome)

    final_reset = await env.submit_reset(
        ResetRequest.from_mapping({"tag_enable": rng.randint(0, 1)})
    )
    env.check_outcome(final_reset)
    env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-DATA-XOR-BASIC")
async def test_random_data_xor_all_banks_and_bit_positions(env, request):
    rng = scenario_rng(request, "S-DATA-XOR-BASIC")
    await reset_idle(env)
    for _ in range(24):
        data = random_data(rng)
        masks = tuple(single_or_zero_mask(rng, DATA_BITS) for _ in range(N_BANKS))
        outcome = await env.submit_data(data_request(data, masks))
        assert outcome.emitted is True
        assert outcome.accepted is None
        assert outcome.acceptance == "combinational_settled"
        expected = xor_data(data, masks)
        assert outcome.expected_data == expected
        assert outcome.response.corrected_data == expected
        env.check_outcome(outcome)
    env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-MASK-APPLY-TAG")
async def test_random_tag_mask_domains_including_port_stress(env, request):
    rng = scenario_rng(request, "S-MASK-APPLY-TAG")
    await reset_idle(env)
    for domain in ("zero", "single_bit", "multi_bit"):
        for _ in range(6):
            tags = random_tags(rng)
            if domain == "zero":
                masks = (0,) * N_WAYS
            elif domain == "single_bit":
                masks = tuple(1 << rng.randrange(TAG_BITS) for _ in range(N_WAYS))
            else:
                masks = tuple(multi_bit_mask(rng, TAG_BITS) for _ in range(N_WAYS))
            outcome = await env.submit_tag(tag_request(tags, masks))
            assert outcome.accepted is True
            assert outcome.acceptance == "enabled_edge"
            assert outcome.mask_domains == (domain,) * N_WAYS
            assert outcome.response.corrected_tags == xor_tags(tags, masks)
            env.check_outcome(outcome)
    env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-MASK-APPLY-DATA")
async def test_random_data_mask_domains_including_port_stress(env, request):
    rng = scenario_rng(request, "S-MASK-APPLY-DATA")
    await reset_idle(env)
    for domain in ("zero", "single_bit", "multi_bit"):
        for _ in range(6):
            data = random_data(rng)
            if domain == "zero":
                masks = (0,) * N_BANKS
            elif domain == "single_bit":
                masks = tuple(1 << rng.randrange(DATA_BITS) for _ in range(N_BANKS))
            else:
                masks = tuple(multi_bit_mask(rng, DATA_BITS) for _ in range(N_BANKS))
            outcome = await env.submit_data(data_request(data, masks))
            assert outcome.emitted is True
            assert outcome.accepted is None
            assert outcome.acceptance == "combinational_settled"
            assert outcome.mask_domains == (domain,) * N_BANKS
            assert outcome.response.corrected_data == xor_data(data, masks)
            env.check_outcome(outcome)
    env.finish()
