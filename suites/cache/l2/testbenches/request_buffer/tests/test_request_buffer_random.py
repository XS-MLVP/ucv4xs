"""Bounded native histories for ordinary SinkA Get transactions."""

import os
from dataclasses import replace
from random import Random

import pytest

from suites.cache.l2.testbenches.request_buffer.transactions import Expect, Request, Response, Window


# Same five whole-block Get tuples as the directed capacity scenario.
# Keep the producer fields fixed while assigning the tuples to different roles.
_GETS = tuple(Request(16 + i, 0x2001 + i, 144 + i, reqSource=1) for i in range(5))


def _random():
    """Use the managed runner's seed, as does the native DUT fixture."""
    return Random(int(os.environ.get("TOFFEE_SEED", os.environ.get("UCV_SEED", "1"))))


async def _direct(request_buffer_env, request, uid):
    task = request.task(uid)
    assert request_buffer_env.first_response(uid) is None
    edge = await request_buffer_env.cycle(Window(request), Expect(accept=True, output=True, target=uid))
    assert edge.offered == edge.accepted == edge.target == edge.transferred == task
    assert edge.after.occupancy == 0
    assert request_buffer_env.first_response(uid) == Response(uid, edge.cycle, request, transferred=True)


async def _hold_single(request_buffer_env, request, uid, hold_cycles):
    """Accept once and keep the target stalled through its first presentation."""
    task = request.task(uid)
    assert request_buffer_env.first_response(uid) is None
    accepted = await request_buffer_env.cycle(Window(request, ready=False), Expect(accept=True))
    assert accepted.offered == accepted.accepted == task
    assert accepted.after.occupancy == 1

    windows = [accepted]
    for _ in range(hold_cycles):
        idle = await request_buffer_env.cycle(Window(ready=False), Expect(accept=False))
        assert idle.offered is None and idle.accepted is None
        assert idle.after.occupancy == 1
        windows.append(idle)
    assert all(edge.transferred is None and not edge.merge_valid for edge in windows)
    first = next((edge for edge in windows if edge.target is not None), None)
    assert first is not None, f"no ordinary presentation under held service for {uid}"
    # Direct presentation can precede the registered candidate under backpressure.
    assert all(edge.target in (None, task) for edge in windows)
    last = windows[-1]
    assert last.target == task and last.before.candidate >= 0
    assert last.before.slots[last.before.candidate].task == task
    expected = Response(uid, first.cycle, request, transferred=False)
    assert request_buffer_env.first_response(uid) == expected
    return expected


async def _service_saved(request_buffer_env, request, uid):
    """Give a single live task service and check its first and only transfer."""
    task = request.task(uid)
    assert request_buffer_env.first_response(uid) is None
    for _ in range(8):
        edge = await request_buffer_env.cycle(Window(), Expect(accept=False))
        if edge.transferred is not None:
            assert edge.target == edge.transferred == task
            assert edge.after.occupancy == 0
            assert request_buffer_env.first_response(uid) == Response(uid, edge.cycle, request, transferred=True)
            return
        assert edge.target is None and edge.after.occupancy == 1
    pytest.fail(f"saved Get {uid} did not transfer in eight permitted windows")


@pytest.mark.random
@pytest.mark.scenario("S-FLOW", "S-STORE", "S-BYPASS", "S-TARGET", "S-RELEASE")
async def test_seeded_get_service_and_handoff(request_buffer_env):
    """Permute Get identities across direct and stalled handoffs and both ingress valid values."""
    rng = _random()
    direct, *handoffs = rng.sample(_GETS, len(_GETS))
    hold_lengths = rng.sample(range(2, 8), 2)
    valid_values = rng.sample((False, True), 2)

    await _direct(request_buffer_env, direct, (0, direct.sourceId, 0))
    accepted = 1
    await request_buffer_env.finish(minimum=accepted, observe_cycles=2)
    for old, incoming, hold, valid in zip(
        handoffs[::2], handoffs[1::2], hold_lengths, valid_values, strict=True,
    ):
        old_uid = (0, old.sourceId, 0)
        incoming_uid = (0, incoming.sourceId, 0)
        first = await _hold_single(request_buffer_env, old, old_uid, hold)
        accepted += 1
        handoff = await request_buffer_env.cycle(
            Window(request=incoming if valid else None, idle_payload=None if valid else incoming),
            Expect(accept=valid, output=True, target=old_uid),
        )
        assert handoff.transferred == old.task(old_uid)
        assert handoff.mirror_address == (incoming.set, incoming.tag)
        assert not handoff.merge_valid
        assert handoff.before.occupancy == 1 and handoff.after.occupancy == int(valid)
        assert request_buffer_env.first_response(old_uid) == first
        assert request_buffer_env.first_response(incoming_uid) is None

        if valid:
            task = incoming.task(incoming_uid)
            assert handoff.offered == handoff.accepted == task
            assert {slot.task for slot in handoff.after.slots if slot.task is not None} == {task}
            await _service_saved(request_buffer_env, incoming, incoming_uid)
            accepted += 1
        else:
            assert handoff.offered is None and handoff.accepted is None

        await request_buffer_env.finish(minimum=accepted, observe_cycles=3)
        if not valid:
            assert request_buffer_env.first_response(incoming_uid) is None


@pytest.mark.random
@pytest.mark.scenario("S-RESET", "S-TARGET")
async def test_seeded_get_reuse_across_isolated_reset(request_buffer_env):
    """Retire one identity, cancel another, then reuse its source in a new epoch."""
    rng = _random()
    retired, old, different_block = rng.sample(_GETS, 3)
    reused = replace(different_block, sourceId=old.sourceId)
    old_uid = (0, old.sourceId, 0)
    new_uid = (1, old.sourceId, 0)
    await _direct(request_buffer_env, retired, (0, retired.sourceId, 0))
    await request_buffer_env.finish(minimum=1, observe_cycles=2)
    first = await _hold_single(request_buffer_env, old, old_uid, rng.randint(2, 7))

    # Quiesce both ends during the asynchronous assertion and clocked reset.
    for _ in range(rng.randint(1, 3)):
        reset = await request_buffer_env.cycle(Window(reset=True, ready=False))
        assert reset.epoch == new_uid[0] and reset.accepted is None
        assert reset.before.occupancy == reset.after.occupancy == 0
        assert reset.before.candidate == reset.after.candidate == -1
    for _ in range(rng.randint(1, 4)):
        await request_buffer_env.cycle(Window(), Expect(accept=False, output=False))

    await _direct(request_buffer_env, reused, new_uid)
    assert request_buffer_env.first_response(old_uid) == first
    await request_buffer_env.finish(minimum=3, observe_cycles=3)
