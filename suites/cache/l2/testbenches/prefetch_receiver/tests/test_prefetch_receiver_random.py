"""Seeded two-state characterization of the native combinational leaf."""

from itertools import product
from random import Random

import pytest

from suites.cache.l2.testbenches.prefetch_receiver.model import expected_window
from suites.cache.l2.testbenches.prefetch_receiver.transactions import WindowInputs


@pytest.mark.random
@pytest.mark.scenario("CASE-ADDRESS")
async def test_mixed_address_fields_and_combined_ignored_masks(prefetch_receiver_env, prefetch_receiver_requested_seed):
    """Compare four matched vectors on each mixed tag/set background."""
    rng = Random(prefetch_receiver_requested_seed)
    index = 0
    for enable, recv_valid in product((0, 1), repeat=2):
        tags = rng.sample(range(1, (1 << 32) - 1), 8)
        sets = rng.sample(range(1, (1 << 10) - 1), 8)
        for tag, set_index in zip(tags, sets, strict=True):
            address = (
                (rng.getrandbits(16) << 48)
                | (tag << 16)
                | (set_index << 6)
                | rng.getrandbits(6)
            )
            upper_mask = rng.randrange(1, 0xFFFF) << 48
            lower_mask = rng.randrange(1, 0x3F)
            observed = []
            for mask in (0, upper_mask, lower_mask, upper_mask | lower_mask):
                request = WindowInputs(enable, recv_valid, address ^ mask, 0x15)
                expected = expected_window(request)
                assert (expected.tag, expected.set_index) == (tag, set_index)
                snapshot = await prefetch_receiver_env.check_window(request, expected=expected)
                assert (snapshot.index, snapshot.inputs) == (index, request)
                assert snapshot.observed == expected
                observed.append(snapshot.observed)
                index += 1
            assert observed == [observed[0]] * 4, (
                f"ignored address masks at windows {index - 4}–{index - 1}"
            )

    assert index == 128
    print(f"seed={prefetch_receiver_requested_seed}: compared {index} stable windows on 32 mixed address backgrounds")


@pytest.mark.random
@pytest.mark.scenario("CASE-CONCURRENT")
async def test_both_controls_withdrawn_then_reopen(prefetch_receiver_env, prefetch_receiver_requested_seed):
    """Change every payload through sustained 00 and three ways to reopen."""
    rng = Random(prefetch_receiver_requested_seed)
    index = 0
    hold_lengths = []
    for intermediate in ((), ((0, 1),), ((1, 0),)):
        hold = rng.randint(2, 5)
        hold_lengths.append(hold)
        controls = ((1, 1),) + ((0, 0),) * hold + intermediate + ((1, 1),)
        count = len(controls)
        # No field can alias an earlier value within this history, including
        # the payload at entry to 00, its last window, and the last open window.
        tags = rng.sample(range(1, 1 << 32), count)
        sets = rng.sample(range(1, 1 << 10), count)
        sources = rng.sample(range(1, 1 << 5), count)
        observed = []
        for (enable, recv_valid), tag, set_index, source in zip(
            controls, tags, sets, sources, strict=True
        ):
            address = (
                (rng.getrandbits(16) << 48)
                | (tag << 16)
                | (set_index << 6)
                | rng.getrandbits(6)
            )
            request = WindowInputs(enable, recv_valid, address, source)
            expected = expected_window(request)
            snapshot = await prefetch_receiver_env.check_window(request, expected=expected)
            assert (snapshot.index, snapshot.inputs) == (index, request)
            assert snapshot.observed == expected
            observed.append(snapshot.observed)
            index += 1
        assert [window.valid for window in observed] == [1] + [0] * (count - 2) + [1]

    assert index == sum(hold_lengths) + 8
    print(f"seed={prefetch_receiver_requested_seed}: compared {index} stable windows; 00 hold lengths={hold_lengths}")
