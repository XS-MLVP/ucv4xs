"""Seeded mixed-field samples for the two-state SinkA leaf contract."""

import os

from itertools import product
from random import Random

import pytest

from suites.cache.l2.testbenches.sink_a.transactions import APayload, Offer, PrefetchPayload, Window


TAIL = (Window(task_ready=True), Window())
NON_L2_PF_SOURCES = tuple(value for value in range(32) if value not in (8, 9))


@pytest.fixture
def stimulus_rng(sink_a_env, request):
    """Use the same seed as the native constructor and report its declaration."""
    requested = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    seed = 1 if requested is None else requested
    native_seeds = [
        value for key, value in request.node.user_properties if key == "toffee_ut_native_seed"
    ]
    if native_seeds != [seed]:
        pytest.fail(f"Stimulus seed {seed} disagrees with native fixture declaration {native_seeds}")
    reported_seeds = [
        value for key, value in request.node.user_properties if key == "toffee_ut_seed"
    ]
    if reported_seeds != [seed]:
        pytest.fail(f"Reported seed {reported_seeds} disagrees with requested seed {seed}")
    print(f"Python stimulus seed {seed}, native fixture declared seed {native_seeds[0]}")
    return Random(seed)


def _mixed_fragment(rng, width, high_bit):
    """Use opposite end bits and draw the interior within its slice width."""
    return (high_bit << (width - 1)) | (rng.getrandbits(width - 2) << 1) | (1 - high_bit)


def _inactive_prefetch(rng, source):
    return PrefetchPayload(
        tag=rng.getrandbits(32), set=rng.getrandbits(10), vaddr=rng.getrandbits(44),
        needT=rng.getrandbits(1), source=source, pfSource=rng.getrandbits(5),
        cdpPfDepth=rng.getrandbits(2),
    )


@pytest.mark.random
@pytest.mark.scenario("SC-A-TASK-MAP")
async def test_seeded_a_fields_ignore_inactive_prefetch(sink_a_env, stimulus_rng):
    """Compare mixed A slices with two unselected P payloads and both ready phases."""
    rng = stimulus_rng
    windows = []
    for index, (tag_high, set_high, off_high) in enumerate(product((0, 1), repeat=3)):
        tag = _mixed_fragment(rng, 30, tag_high)
        set_index = _mixed_fragment(rng, 10, set_high)
        offset = _mixed_fragment(rng, 6, off_high)
        a = Offer(f"seeded-a-{index}", APayload(
            opcode=rng.getrandbits(4), param=rng.getrandbits(3), size=rng.getrandbits(3),
            source=rng.getrandbits(8), address=(tag << 18) | (set_index << 8) | offset,
            user_reqSource=rng.getrandbits(5), user_alias=rng.getrandbits(2),
            user_vaddr=rng.getrandbits(44), user_needHint=rng.getrandbits(1),
            echo_isKeyword=rng.getrandbits(1), corrupt=rng.getrandbits(1),
        ))
        first_p = _inactive_prefetch(rng, a.payload.source ^ 0x40)
        second_p = _inactive_prefetch(rng, a.payload.source ^ 0x80)
        windows.extend((
            Window(a=a, inactive_prefetch=first_p),
            Window(a=a, inactive_prefetch=second_p),
            Window(a=a, inactive_prefetch=second_p, task_ready=True),
        ))

    # run compares the full registered history and settles its UID ledger
    # before coverage consumes the monitor's same-window observations.
    samples = await sink_a_env.run((*windows, *TAIL))
    for first, second, delivery in zip(
        samples[:-2:3], samples[1:-2:3], samples[2:-2:3], strict=True,
    ):
        assert first.prefetch.payload != second.prefetch.payload
        assert first.a == second.a
        assert first.task == second.task
        assert delivery.task.payload == second.task.payload
    print("A slice strata: 8, each with two inactive-P waiting windows and one A delivery")


@pytest.mark.random
@pytest.mark.scenario("SC-PF-TASK-MAP")
async def test_seeded_prefetch_fields_and_classification(sink_a_env, stimulus_rng):
    """Cross the tag/set bank, needT and pfSource class with both ready phases."""
    rng = stimulus_rng
    windows = []
    classes = []
    for bank, need_t, from_l2 in product(range(4), (0, 1), (0, 1)):
        tag = _mixed_fragment(rng, 30, rng.getrandbits(1))
        set_index = _mixed_fragment(rng, 8, rng.getrandbits(1))
        pf_source = 8 + (bank % 2) if from_l2 else rng.choice(NON_L2_PF_SOURCES)
        p = Offer(f"seeded-p-{bank}-{need_t}-{from_l2}", PrefetchPayload(
            tag=(tag << 2) | bank, set=(set_index << 2) | rng.getrandbits(2),
            vaddr=rng.getrandbits(44), needT=need_t, source=rng.getrandbits(8),
            pfSource=pf_source, cdpPfDepth=(bank + need_t + from_l2) % 4,
        ))
        windows.extend((Window(prefetch=p), Window(prefetch=p, task_ready=True)))
        classes.append(from_l2)

    samples = await sink_a_env.run((*windows, *TAIL))
    for candidate, delivery, from_l2 in zip(
        samples[:-2:2], samples[1:-2:2], classes, strict=True,
    ):
        assert candidate.prefetch.payload == delivery.prefetch.payload
        assert candidate.task.payload == delivery.task.payload
        assert candidate.task.payload.fromL2pft == from_l2
    print("Prefetch strata: 16 (bank × needT × pfSource class), each with a wait and delivery")
