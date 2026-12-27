"""Replay each bank's captured VBOP ingress through the registered GrantBuffer."""

from collections import deque

import pytest

from suites.cache.l2.testbenches.grant_buffer.env.parent_h_trace import check_hint_identity, load_h_competition, load_vbop_h_prefix
from suites.cache.l2.testbenches.grant_buffer.env.parent_multibank import load_h_hot8, load_h_multibank
from suites.cache.l2.testbenches.grant_buffer.transactions import CycleIntent, Opcode


def _check_notifications(expected, observed):
    assert observed == expected, f"H delivery edges: expected {expected}, got {observed}"


@pytest.mark.scenario("GB-H-FLOW")
@pytest.mark.parametrize("bank", range(4), ids=[f"bank-{bank}" for bank in range(4)])
async def test_vbop_h_parent_projection(grant_buffer_env, bank):
    replay = load_vbop_h_prefix()[bank]
    tasks = dict(replay.tasks)
    delivered = []
    accepted = []
    for tick, ready in replay.ready:
        task = tasks.get(tick)
        edge = await grant_buffer_env.cycle(CycleIntent(task=task, h_ready=ready, d_ready=True))
        if edge.ingress_accepted:
            accepted.append((tick, edge.ingress_uid))
        if edge.h_fire:
            delivered.append(tick)
        assert edge.d is None and not edge.e_fire, (bank, tick)
        assert not any(slot.valid for slot in edge.slots), (bank, tick)

    # One empty-path notification per accepted, legal HintAck. H carries no identity bits.
    assert accepted == [(tick, task.uid) for tick, task in replay.tasks]
    expected = list(tasks)
    _check_notifications(expected, delivered)
    await grant_buffer_env.finish(observe_cycles=3)
    print(f"VBOP bank={bank} accepted={accepted} H.fire={delivered} D/E=0 slots=0")

    # Mutate the sampled delivery history only. These are comparator controls.
    with pytest.raises(AssertionError, match="H delivery edges"):
        _check_notifications(expected, delivered[1:])
    with pytest.raises(AssertionError, match="H delivery edges"):
        _check_notifications(expected, delivered[:1] + delivered)


@pytest.mark.selftest
def test_vbop_parent_identity_controls():
    _, task = load_vbop_h_prefix()[0].tasks[0]
    tag, set_index, source = task.address.tag, task.address.set_index, task.req_source
    recorded = (tag, set_index, source)
    check_hint_identity(recorded, recorded)
    for wrong in ((tag, set_index ^ 1, source), (tag, set_index, 9)):
        with pytest.raises(AssertionError, match="parent HintAck identity"):
            check_hint_identity(recorded, wrong)


@pytest.mark.scenario("GB-H-FLOW")
@pytest.mark.parametrize("capture", ["burst3-bank3", "pressure1-bank2"])
async def test_h_competition_projection(grant_buffer_env, capture):
    """Check untagged leaf notifications against the qualified ingress history."""
    replay = load_h_competition()[capture]
    tasks = dict(replay.tasks)
    expected = []
    accepted = []
    delivered = []
    pending = 0
    peak = 0
    for tick, ready in replay.ready:
        task = tasks.get(tick)
        pending += int(task is not None)
        valid = pending > 0
        if valid and ready:
            expected.append(tick)
            pending -= 1
        peak = max(peak, pending)

        edge = await grant_buffer_env.cycle(CycleIntent(task=task, h_ready=ready, d_ready=True))
        assert edge.h_valid == valid, (capture, tick)
        if edge.ingress_accepted:
            accepted.append((tick, edge.ingress_uid))
        if edge.h_fire:
            delivered.append(tick)
        assert edge.d is None and not edge.e_fire, (capture, tick)
        assert not any(slot.valid for slot in edge.slots), (capture, tick)

    assert accepted == [(tick, task.uid) for tick, task in replay.tasks]
    assert len(accepted) == len(expected) == 4 and pending == 0
    assert peak == int(capture == "pressure1-bank2")
    _check_notifications(expected, delivered)
    await grant_buffer_env.finish(observe_cycles=3)
    print(f"{capture} accepted={accepted} H.fire={delivered} max_queued={peak} D/E=0 slots=0")

    with pytest.raises(AssertionError, match="H delivery edges"):
        _check_notifications(expected, delivered[1:])
    with pytest.raises(AssertionError, match="H delivery edges"):
        _check_notifications(expected, delivered[:1] + delivered)
    if capture == "pressure1-bank2":
        assert 67795 in delivered and 67794 not in delivered
        early = [67794 if tick == 67795 else tick for tick in delivered]
        with pytest.raises(AssertionError, match="H delivery edges"):
            _check_notifications(expected, early)


@pytest.mark.scenario("GB-H-FLOW")
@pytest.mark.parametrize("capture", ["many2", "many5"])
async def test_h_multibank_projection(grant_buffer_env, capture):
    """Compare isolated H flow with a balance from accepted ingress and H fires."""
    replay = load_h_multibank()[capture]
    expected, delivered, accepted = [], [], []
    pending = actual_pending = peak = 0
    for intent, row in zip(replay.intents, replay.parent_edges, strict=True):
        tick, _, q_before, _, hint, _, _, h_fire, _, q_after, *_ = row
        arrival = int(intent.task is not None)
        assert arrival == hint and pending == q_before, (capture, tick)
        valid = pending + arrival > 0
        fire = valid and intent.h_ready
        if fire:
            expected.append(tick)
        pending += arrival - int(fire)
        assert fire == h_fire and pending == q_after, (capture, tick)

        edge = await grant_buffer_env.cycle(intent)
        assert edge.h_valid == valid and edge.h_fire == fire, (capture, tick)
        assert actual_pending == q_before and edge.ingress_accepted == bool(arrival), (capture, tick)
        if edge.ingress_accepted:
            assert edge.ingress_uid == intent.task.uid
            accepted.append(edge.ingress_uid)
        if edge.h_fire:
            delivered.append(tick)
        actual_pending += int(edge.ingress_accepted) - int(edge.h_fire)
        assert actual_pending == q_after, (capture, tick)
        peak = max(peak, actual_pending)
        assert edge.feedback == (False, False, False, False), (capture, tick)
        assert edge.d is None and not edge.e_fire, (capture, tick)
        assert not any(slot.valid for slot in edge.slots), (capture, tick)

    assert len(accepted) == len(set(accepted)) == len(expected) == 11
    assert pending == actual_pending == 0
    assert peak == {"many2": 0, "many5": 5}[capture]
    _check_notifications(expected, delivered)
    await grant_buffer_env.finish(observe_cycles=3)
    print(f"{capture} bank=1 accepted={accepted} H.fire={delivered} max_queued={peak} D/E=0 slots=0")

    # Perturb one observed event at a time after the real DUT has finished.
    for wrong in (delivered[1:], delivered[:1] + delivered, [delivered[0] - 1, *delivered[1:]]):
        with pytest.raises(AssertionError, match="H delivery edges"):
            _check_notifications(expected, wrong)


@pytest.mark.scenario("GB-H-FLOW", "GB-D-FIRE", "GB-PIPE-CLASS")
async def test_h_hot8_parent_projection(grant_buffer_env):
    """Recheck mixed H and D settlement at the captured H=8 boundary."""
    replay = load_h_hot8()
    d_pending = deque()
    expected_h, observed_h, accepted, d_fires = [], [], [], []
    h_pending = 0
    anchor = None
    for intent, row in zip(replay.intents, replay.parent_edges, strict=True):
        (tick, _, q_before, _, hint, parent_h_valid, parent_h_ready, parent_h_fire, _,
         q_after, parent_a, parent_h, parent_d, parent_e, *_) = row
        pipe_bits = tuple(bit for pipe in intent.pipes for bit in (pipe.valid, pipe.channel))
        assert pipe_bits == row[17:], (tick, "four pipeline inputs")
        a = sum(pipe.valid and pipe.channel == 1 for pipe in intent.pipes)
        d_queued = sum(number == 0 for _, number, _ in d_pending)
        counts = (d_queued + a, a, h_pending + a)
        assert (a, *counts) == (parent_a, parent_d, parent_e, parent_h), (tick, counts)
        assert h_pending == q_before
        assert row[14:17] == (0, 0, 0)  # D/E/H stay strictly below both thresholds.

        task = intent.task
        h_arrival = bool(task and task.from_local_prefetch)
        h_valid = bool(h_pending + h_arrival)
        h_fire = h_valid and intent.h_ready
        assert (h_arrival, h_valid, intent.h_ready, h_fire) == (
            hint, parent_h_valid, parent_h_ready, parent_h_fire,
        ), (tick, "parent H conservation")
        if h_fire:
            expected_h.append(tick)

        edge = await grant_buffer_env.cycle(intent)
        assert (edge.h_valid, edge.h_fire) == (h_valid, h_fire), (tick, "managed H")
        assert (edge.h_ready, edge.d_ready) == (intent.h_ready, intent.d_ready)
        assert edge.feedback == (False,) * 4, (tick, counts, edge.feedback)
        assert not edge.e_fire and edge.ack_uid is None
        assert not any(slot.valid for slot in edge.slots)
        assert edge.ingress_accepted == (task is not None)
        if edge.ingress_accepted:
            assert edge.ingress_uid == task.uid
            accepted.append((tick, task.uid))

        assert (edge.d is not None) == bool(d_pending), (tick, "D presentation")
        if d_pending:
            uid, beat, fields = d_pending[0]
            assert (edge.d_uid, edge.d_beat) == (uid, beat), (tick, "D identity")
            # Sink has no E meaning on AccessAckData. The underlying checker
            # also compares denied, corrupt, opcode, param, source and keyword.
            assert (edge.d.opcode, edge.d.source, edge.d.param, edge.d.denied,
                    edge.d.keyword, edge.d.data, edge.d.corrupt) == fields, (tick, "D fields")
            if edge.d_fire:
                d_pending.popleft()
                d_fires.append((tick, uid, beat, edge.d.source, edge.d.data))
        if task is not None and not h_arrival:
            # Each already-released Get address was filled with two zero halves.
            assert task.response.opcode == Opcode.ACCESS_ACK_DATA and not task.tracks_e
            for number in range(2):
                fields = (Opcode.ACCESS_ACK_DATA, task.response.source, 0, False, False, 0, False)
                d_pending.append((task.uid, number, fields))

        if edge.h_fire:
            observed_h.append(tick)
        h_pending += int(edge.ingress_accepted and h_arrival) - int(edge.h_fire)
        assert h_pending == q_after, (tick, "H after fire accounting")
        if tick == 68684:
            assert (q_before, pipe_bits, counts, intent.h_ready, intent.d_ready,
                    edge.h_fire, h_pending) == (
                5, (1, 1, 1, 1, 0, 1, 1, 1), (3, 3, 8), True, True, True, 4,
            )
            anchor = (q_before, counts, h_pending)

    assert anchor == (5, (3, 3, 8), 4)
    assert len(accepted) == len({uid for _, uid in accepted}) == 16
    assert len(expected_h) == len(observed_h) == 12
    assert [(tick, source, beat, data) for tick, _, beat, source, data in d_fires] == [
        (68685 + 2 * index + beat, 144 + index, beat, 0)
        for index in range(4) for beat in range(2)
    ]
    assert not d_pending and h_pending == 0
    _check_notifications(expected_h, observed_h)
    await grant_buffer_env.finish(observe_cycles=3)

    # Shift the one observed handshake into the preceding blocked edge.
    assert 68683 not in observed_h
    early = [68683 if tick == 68684 else tick for tick in observed_h]
    with pytest.raises(AssertionError, match="H delivery edges"):
        _check_notifications(expected_h, early)
    print(f"hot8 edge 68684 Q/D,E,H/Qnext={anchor}, H.fire={observed_h}, "
          f"D.fire={d_fires}, E=0; 68683 wrong-edge control rejected")
