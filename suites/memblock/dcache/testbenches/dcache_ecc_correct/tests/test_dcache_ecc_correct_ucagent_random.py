
import random

import pytest


def _task_seed(request):
    return request.config.getoption("toffee_ut_seed")


@pytest.mark.random
@pytest.mark.api
@pytest.mark.scenario("S-DATA-XOR")
@pytest.mark.asyncio
async def test_random_data_xor(uca_dcache_ecc_correct_env, request):
    rng = random.Random(_task_seed(request))
    await uca_dcache_ecc_correct_env.reset()
    for _ in range(8):
        data = [rng.randrange(1 << 16) for _ in range(32)]
        masks = [rng.randrange(1 << 16) for _ in range(32)]
        reset = rng.randrange(2)
        tag_enable = rng.randrange(2)
        matrix_id = (
            "M-DATA-CTRL-INDEPENDENT"
            if reset or tag_enable
            else "M-DATA-ALL-LANES"
        )
        await uca_dcache_ecc_correct_env.check_data_xor(
            matrix_id, data, masks, reset=reset, tag_enable=tag_enable
        )


@pytest.mark.random
@pytest.mark.api
@pytest.mark.scenario("S-TAG-CAPTURE")
@pytest.mark.asyncio
async def test_random_tag_capture(uca_dcache_ecc_correct_env, request):
    rng = random.Random(_task_seed(request) + 1)
    await uca_dcache_ecc_correct_env.reset()
    for trial in range(4):
        tags = [rng.randrange(1 << 36) for _ in range(4)]
        masks = [rng.randrange(1 << 36) for _ in range(4)]
        if trial == 0:
            matrix_id = "M-TAG-CAPTURE"
            phase = "first_capture"
        else:
            matrix_id = "M-TAG-UPDATE"
            phase = "update_capture"
        await uca_dcache_ecc_correct_env.check_tag_capture(
            matrix_id, tags, masks, phase=phase
        )


@pytest.mark.random
@pytest.mark.api
@pytest.mark.scenario("S-TAG-HOLD")
@pytest.mark.asyncio
async def test_random_tag_hold(uca_dcache_ecc_correct_env, request):
    rng = random.Random(_task_seed(request) + 2)
    await uca_dcache_ecc_correct_env.reset()
    cap_tags = [rng.randrange(1 << 36) for _ in range(4)]
    cap_masks = [rng.randrange(1 << 36) for _ in range(4)]
    await uca_dcache_ecc_correct_env.capture_only(cap_tags, cap_masks)
    for _ in range(4):
        new_tags = [rng.randrange(1 << 36) for _ in range(4)]
        new_masks = [rng.randrange(1 << 36) for _ in range(4)]
        edges = rng.randint(1, 4)
        input_changed = bool(rng.randrange(2))
        await uca_dcache_ecc_correct_env.check_tag_hold(
            "M-TAG-HOLD",
            new_tags,
            new_masks,
            edges=edges,
            input_changed=input_changed,
        )


@pytest.mark.random
@pytest.mark.api
@pytest.mark.scenario("S-TAG-RESET")
@pytest.mark.asyncio
async def test_random_tag_reset(uca_dcache_ecc_correct_env, request):
    rng = random.Random(_task_seed(request) + 3)
    await uca_dcache_ecc_correct_env.reset()
    cap_tags = [rng.randrange(1 << 36) for _ in range(4)]
    cap_masks = [rng.randrange(1 << 36) for _ in range(4)]
    await uca_dcache_ecc_correct_env.capture_only(cap_tags, cap_masks)
    for _ in range(3):
        new_tags = [rng.randrange(1 << 36) for _ in range(4)]
        new_masks = [rng.randrange(1 << 36) for _ in range(4)]
        await uca_dcache_ecc_correct_env.check_tag_reset_sequence(
            "M-TAG-RESET-ASYNC",
            "M-TAG-RESET-DEASSERT",
            "M-TAG-RESET-RECOVER",
            new_tags,
            new_masks,
        )
