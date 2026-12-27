"""Characterize the native leaf against the candidates in the verification spec."""

from dataclasses import replace
from itertools import pairwise

import pytest

from suites.cache.l2.testbenches.prefetch_receiver.model import CONCURRENT_WINDOWS, QUALIFICATION_WINDOWS, expected_window
from suites.cache.l2.testbenches.prefetch_receiver.transactions import WindowInputs


_CONTROL_PAIRS = ((0, 0), (0, 1), (1, 0), (1, 1))
_PAYLOAD_FIELDS = ("tag", "set_index", "source")


async def _compare_window(prefetch_receiver_env, index, request, expected):
    """Discharge one public API obligation and keep its checked snapshot."""
    snapshot = await prefetch_receiver_env.check_window(request, expected=expected)
    assert snapshot.index == index
    assert snapshot.inputs == request
    assert snapshot.observed == expected
    return snapshot


@pytest.mark.scenario("CASE-VALID")
async def test_qualification_truth_table_and_payload_independence(prefetch_receiver_env):
    """Keep one nonzero payload across the truth table and vary all fields in each cell."""
    alternate_windows = CONCURRENT_WINDOWS[1:]
    snapshots = []
    for cell, (fixed_request, fixed_expected) in enumerate(QUALIFICATION_WINDOWS):
        # The fixed A payload isolates control. Two further payloads in each
        # cell vary tag, set and source together while control stays fixed.
        variants = [(fixed_request, fixed_expected)]
        for offset in (0, 1):
            sample, candidate = alternate_windows[(cell + offset) % len(alternate_windows)]
            variants.append((
                replace(fixed_request, address=sample.address, source=sample.source),
                candidate._replace(valid=fixed_expected.valid),
            ))

        first_index = len(snapshots)
        for request, expected in variants:
            snapshots.append(await _compare_window(prefetch_receiver_env, len(snapshots), request, expected))

        observed = [window.observed for window in snapshots[first_index:]]
        assert all(output.valid == fixed_expected.valid for output in observed)
        for field in _PAYLOAD_FIELDS:
            assert len({getattr(output, field) for output in observed}) == 3, field

    assert len(snapshots) == 12
    fixed_outputs = [window.observed for window in snapshots[::3]]
    assert [output.valid for output in fixed_outputs] == [0, 0, 0, 1]
    assert all(output[1:] == fixed_outputs[0][1:] for output in fixed_outputs)


@pytest.mark.scenario("CASE-ADDRESS")
async def test_address_fields_and_ignored_bits(prefetch_receiver_env):
    """Check 66 addresses in each cell and pair ignored bits on a nonzero background."""
    addresses = (0, (1 << 64) - 1, *(1 << bit for bit in range(64)))
    background = 0x0000800000010040  # Nonzero tag and set, ignored bits clear.
    ignored_masks = (0xFFFF000000000000, 0x3F)
    ignored_bits = (*range(6), *range(48, 64))
    snapshots = []
    for enable, recv_valid in _CONTROL_PAIRS:
        base = {}
        for address in addresses:
            request = WindowInputs(enable, recv_valid, address, 0x15)
            expected = expected_window(request)
            snapshot = await _compare_window(prefetch_receiver_env, len(snapshots), request, expected)
            snapshots.append(snapshot)
            base[address] = snapshot

        assert len(base) == 66
        for bit in ignored_bits:
            assert base[1 << bit].observed == base[0].observed, f"ignored address bit {bit}"

        background_request = WindowInputs(enable, recv_valid, background, 0x15)
        expected = expected_window(background_request)
        reference = await _compare_window(prefetch_receiver_env, len(snapshots), background_request, expected)
        snapshots.append(reference)
        for mask in ignored_masks:
            request = replace(background_request, address=background ^ mask)
            expected = expected_window(request)
            snapshot = await _compare_window(prefetch_receiver_env, len(snapshots), request, expected)
            snapshots.append(snapshot)
            assert snapshot.observed == reference.observed, f"ignored address mask {mask:#018x}"

    assert len(snapshots) == 264 + 12


@pytest.mark.scenario("CASE-SOURCE")
async def test_source_passthrough_for_all_encodings(prefetch_receiver_env):
    """Check all 32 source codes and their effect on the other fields in each cell."""
    address = CONCURRENT_WINDOWS[0][0].address
    snapshots = []
    for enable, recv_valid in _CONTROL_PAIRS:
        first_index = len(snapshots)
        for source in range(32):
            request = WindowInputs(enable, recv_valid, address, source)
            expected = expected_window(request)
            snapshots.append(await _compare_window(prefetch_receiver_env, len(snapshots), request, expected))

        observed = [window.observed for window in snapshots[first_index:]]
        assert [output.source for output in observed] == list(range(32))
        assert all(output[:-1] == observed[0][:-1] for output in observed)
        # These two otherwise identical windows isolate the high source bit.
        assert observed[0].source ^ observed[16].source == 0x10

    assert len(snapshots) == 128


@pytest.mark.scenario("CASE-CONCURRENT")
async def test_concurrent_five_windows_and_four_transitions(prefetch_receiver_env):
    """Compare both ends of each transition and probe all stale payload fields."""
    snapshots = []
    for index, (request, expected) in enumerate(CONCURRENT_WINDOWS):
        snapshots.append(await _compare_window(prefetch_receiver_env, index, request, expected))

    assert len(snapshots) == 5
    assert [(window.enable, window.recv_valid) for window in snapshots] == [
        (1, 1), (0, 1), (1, 1), (1, 0), (1, 1)
    ]
    assert [window.observed.valid for window in snapshots] == [1, 0, 1, 0, 1]
    transitions = tuple(pairwise(snapshots))
    assert len(transitions) == 4
    for before, after in transitions:
        assert after.index == before.index + 1
        for field in _PAYLOAD_FIELDS:
            assert getattr(before.observed, field) != getattr(after.observed, field), (
                f"Window {after.index} output {field} must distinguish the previous window"
            )

    # The five unmodified DUT comparisons above must pass before any probe.
    # Replay a current request with only one deliberately stale expectation.
    # Use the fixed candidate values for both sides, and require the exact
    # field diagnosis so a failure elsewhere cannot satisfy a probe.
    probe_index = len(snapshots)
    for (_, previous), (request, expected) in pairwise(CONCURRENT_WINDOWS):
        for field in _PAYLOAD_FIELDS:
            stale = getattr(previous, field)
            wrong = expected._replace(**{field: stale})
            with pytest.raises(AssertionError) as failure:
                await prefetch_receiver_env.check_window(request, expected=wrong)

            actual = getattr(expected, field)
            assert str(failure.value) == (
                f"Window {probe_index} output {field}: expected {stale:#x}, got {actual!r}"
            )
            probe_index += 1

    assert probe_index == 5 + 12
