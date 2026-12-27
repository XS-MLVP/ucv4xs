"""Leaf-level histories for slot reuse and the observed Slice pipeline overlap."""

import pytest

from suites.cache.l2.testbenches.grant_buffer.transactions import Address, CycleIntent, MainPipeTask, Opcode, PipeStage, ResponseFields


def _response(uid, source, block, opcode, *, line=0, param=0):
    return MainPipeTask(uid, block, ResponseFields(opcode, source, param, False), line)


@pytest.mark.scenario("GB-E-TRACK")
async def test_reuse_middle_slot_on_unrelated_ack(grant_buffer_env):
    """Characterize lowest-free selection with live neighbors and a retiring slot."""
    grants = [
        _response(300 + i, i + 1, Address(0x140 + i, 0x2310 + i), Opcode.GRANT)
        for i in range(4)
    ]
    for slot, task in enumerate(grants[:3]):
        start = await grant_buffer_env.cycle(CycleIntent(task=task))
        assert start.ingress_accepted and start.ingress_uid == task.uid
        d = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
        assert d.d_fire and d.d_uid == task.uid and d.d.sink == slot

    middle = await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(301)))
    assert middle.e_fire and (middle.ack_uid, middle.e_sink) == (301, 1)
    # Slot 1 is already free. Slot 0 is still live in the allocation snapshot.
    concurrent = await grant_buffer_env.cycle(CycleIntent(
        task=grants[3], ack=grant_buffer_env.grant_ack(300), query=grants[1].address,
    ))
    assert not concurrent.feedback[1]
    assert [s.valid for s in concurrent.slots[:3]] == [True, False, True]
    assert concurrent.ingress_accepted and concurrent.ingress_uid == 303
    assert concurrent.e_fire and (concurrent.ack_uid, concurrent.e_sink) == (300, 0)
    reused = await grant_buffer_env.cycle(CycleIntent(d_ready=True, query=grants[2].address))
    assert reused.d_fire and (reused.d_uid, reused.d.sink) == (303, 1)
    assert reused.feedback[1]
    assert [s.valid for s in reused.slots[:3]] == [False, True, True]
    for uid, sink in ((303, 1), (302, 2)):
        released = await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(uid)))
        assert released.e_fire and (released.ack_uid, released.e_sink) == (uid, sink)
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-PIPE-CLASS")
async def test_slice_get_release_overlap(grant_buffer_env):
    """Replay the measured ingress and D.fire edges of the isolated s5 C trace."""
    # operator_inputs/slice-grant-buffer-probe/isolated-s5/leaf-ingress-probe.sv
    # lines 13-15, 125-149, 219-230 and 269-295. Recreate the response ledger
    # before the hot phase. The leaf has no CHI or client permission interface.
    low = int("24f8c59a" * 8, 16)
    high = int("e1037b46" * 8, 16)
    line = (high << 256) | low
    blocks = {}
    for source, offset in ((1, 0), (2, 1), (3, 2), (4, 4), (5, 3)):
        address = 0x88012C00 + offset * 256
        block = Address((address >> 8) & 0x3FF, address >> 18)
        blocks[source] = block
        grant = _response(310 + source, source, block, Opcode.GRANT_DATA, line=line, param=1)
        start = await grant_buffer_env.cycle(CycleIntent(task=grant))
        assert start.ingress_accepted and start.ingress_uid == grant.uid
        first = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
        last = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
        assert first.d_fire and last.d_fire
        assert (first.d_uid, last.d_uid) == (grant.uid, grant.uid)
        assert (first.d.data, last.d.data) == (low, high)
        assert first.d.sink == last.d.sink
        ack = await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(grant.uid)))
        assert ack.e_fire and (ack.ack_uid, ack.e_sink) == (grant.uid, first.d.sink)
        if source <= 3:
            release = _response(320 + source, source, block, Opcode.RELEASE_ACK)
            sent = await grant_buffer_env.cycle(CycleIntent(task=release))
            assert sent.ingress_accepted and sent.ingress_uid == release.uid
            done = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
            assert done.d_fire and (done.d_uid, done.d.source) == (release.uid, source)
            assert done.d.opcode == Opcode.RELEASE_ACK

    # two-get-a1-c1-leaf-ingress.log lines 1-31. Tuples are ordered s2..s5.
    # Only valid channel values were logged. Invalid lanes drive zero here.
    ingress = {
        1393: _response(331, 1, blocks[1], Opcode.ACCESS_ACK_DATA, line=line),
        1394: _response(332, 2, blocks[2], Opcode.ACCESS_ACK_DATA, line=line),
        1395: _response(334, 4, blocks[4], Opcode.RELEASE_ACK),
        1396: _response(335, 5, blocks[5], Opcode.RELEASE_ACK),
    }
    channels = {
        1390: (1, 0, 0, 0),
        1391: (1, 1, 0, 0),
        1392: (4, 1, 1, 0),
        1393: (4, 4, 1, 1),
        1394: (0, 4, 4, 1),
        1395: (0, 0, 4, 4),
        1396: (0, 0, 0, 4),
    }
    deliveries = {
        1394: (331, 1, 0, low),
        1395: (331, 1, 1, high),
        1396: (332, 2, 0, low),
        1397: (332, 2, 1, high),
        1398: (334, 4, 0, None),
        1399: (335, 5, 0, None),
    }
    for cycle in range(1390, 1400):
        task = ingress.get(cycle)
        pipes = tuple(PipeStage(bool(ch), ch) for ch in channels.get(cycle, (0,) * 4))
        # check_inputs also compares every driven valid/channel with its sample.
        edge = await grant_buffer_env.cycle(CycleIntent(task=task, d_ready=True, pipes=pipes))
        assert edge.ingress_accepted == (task is not None)
        assert edge.ingress_uid == (task.uid if task else None)
        assert not edge.e_fire and not edge.h_valid
        assert (edge.feedback[0], edge.feedback[2], edge.feedback[3]) == (False,) * 3
        if cycle not in deliveries:
            assert edge.d is None
            continue
        uid, source, beat, data = deliveries[cycle]
        assert edge.d_fire and (edge.d_uid, edge.d.source, edge.d_beat) == (uid, source, beat)
        assert not edge.d.denied and not edge.d.corrupt
        if data is None:
            assert edge.d.opcode == Opcode.RELEASE_ACK
        else:
            assert (edge.d.opcode, edge.d.param, edge.d.data) == (Opcode.ACCESS_ACK_DATA, 0, data)
    await grant_buffer_env.finish(observe_cycles=10)


async def _seed_shared_blocks(grant_buffer_env, *, count=17, uid_base=400):
    """Recreate the probe's completed refills at the leaf before D pressure."""
    low, high = (int(word * 8, 16) for word in ("24f8c59a", "e1037b46"))
    blocks = []
    for index in range(count):
        address = 0x88012C00 + 256 * index
        block = Address((address >> 8) & 0x3FF, address >> 18)
        grant = _response(uid_base + index, index, block, Opcode.GRANT_DATA,
                          param=1, line=(high << 256) | low)
        sent = await grant_buffer_env.cycle(CycleIntent(task=grant, d_ready=True, h_ready=True))
        assert sent.ingress_accepted and sent.ingress_uid == grant.uid
        first = await grant_buffer_env.cycle(CycleIntent(d_ready=True, h_ready=True))
        last = await grant_buffer_env.cycle(CycleIntent(d_ready=True, h_ready=True))
        for beat, data in ((first, low), (last, high)):
            assert beat.d_fire and beat.d_uid == grant.uid
            assert (beat.d.opcode, beat.d.param, beat.d.source) == (Opcode.GRANT_DATA, 1, index)
            assert beat.d.data == data and not beat.d.denied and not beat.d.corrupt
        assert first.d.sink == last.d.sink
        ack = await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(grant.uid), h_ready=True))
        assert ack.e_fire and (ack.ack_uid, ack.e_sink) == (grant.uid, first.d.sink)
        blocks.append(block)
    return blocks


@pytest.mark.scenario("GB-CAPACITY")
async def test_release_ack_d_boundary(grant_buffer_env):
    """Check FIFO conservation under the D-BOUNDARY-20261214 Slice workload."""
    blocks = await _seed_shared_blocks(grant_buffer_env)
    # run.log gives total increases, not ordered task sources. Use a constructed
    # bijection over the 17 clean BtoN releases. Only leaf acceptance defines order.
    releases = [
        _response(500 + i, 32 + i, block, Opcode.RELEASE_ACK)
        for i, block in enumerate(blocks)
    ]
    # Each increase under stall puts one C in s2. For isolated clean releases
    # RESULT.md 1240-1242 supports s3 delivery into the FIFO one edge later.
    # After ready returns, one retirement offsets the last s2 entry at 1770.
    s2_cycles = (
        1670, 1671, 1673, 1674, 1676, 1677, 1679, 1682, 1683,
        1686, 1687, 1689, 1690, 1692, 1693, 1695, 1770,
    )
    entering = dict(zip(s2_cycles, releases, strict=True))
    anchors = {
        1668: (0, 0), 1670: (0, 1), 1671: (0, 2), 1673: (2, 3),
        1674: (2, 4), 1676: (4, 5), 1677: (4, 6), 1679: (6, 7),
        1682: (7, 8), 1683: (7, 9), 1686: (9, 10), 1687: (9, 11),
        1689: (11, 12), 1690: (11, 13), 1692: (13, 14), 1693: (13, 15),
        1695: (15, 16), 1769: (15, 15), 1771: (13, 14), 1772: (13, 13),
        1773: (12, 12), 1774: (11, 11), 1775: (10, 10), 1776: (9, 9),
        1777: (8, 8), 1778: (7, 7), 1779: (6, 6), 1780: (5, 5),
        1781: (4, 4), 1782: (3, 3), 1783: (2, 2), 1784: (1, 1),
        1785: (0, 0),
    }
    pending = []
    accepted, retired = set(), set()
    peak = 0
    for cycle in range(1668, 1786):
        ready = cycle >= 1768  # 100 held edges, starting with 1668
        task = entering.get(cycle - 1)
        pipes = tuple(PipeStage(True, 4) if present else PipeStage()
                      for present in (cycle in entering, task is not None, False, False))
        edge = await grant_buffer_env.cycle(CycleIntent(task=task, pipes=pipes, d_ready=ready, h_ready=True))
        assert not edge.e_valid and not edge.h_valid and not any(slot.valid for slot in edge.slots)
        assert not edge.feedback[1]
        # The checker has compared all four sampled stages to this intent.
        q = len(pending)
        total = q + sum(stage.valid for stage in pipes)
        assert q == len(accepted) - len(retired)
        peak = max(peak, total)
        if cycle in anchors:
            assert (q, total) == anchors[cycle], cycle
        if cycle == 1768:
            assert (len(accepted), len(retired), q, peak) == (16, 0, 16, 16)
        a, _, c, mshr = edge.feedback
        if total < 16:
            assert not a and not c
        if total < 15:
            assert not mshr
        elif total == 16:
            # D alone exceeds the MSHR limit under both comparator readings.
            assert mshr, (cycle, q, total, edge.feedback)
        if cycle in (1692, 1693, 1695, 1768, 1771, 1785):
            # Equality is diagnostic only, pending OPEN-CAPACITY.
            print(f"leaf {cycle} q={q} total={total} A/C/MSHR={int(a)}{int(c)}{int(mshr)}")
        assert (edge.d is not None) == bool(pending)
        assert edge.d_fire == (ready and bool(pending))
        if pending:
            uid, source = pending[0]
            assert (edge.d_uid, edge.d_beat) == (uid, 0)
            assert (edge.d.opcode, edge.d.source) == (Opcode.RELEASE_ACK, source)
            assert not edge.d.denied and not edge.d.corrupt
            if edge.d_fire:
                assert source not in retired
                retired.add(source)
                pending.pop(0)
        assert edge.ingress_accepted == (task is not None)
        if edge.ingress_accepted:
            assert edge.ingress_uid == task.uid and task.fields.source not in accepted
            accepted.add(task.fields.source)
            pending.append((edge.ingress_uid, task.fields.source))

    assert not pending and peak == 16
    assert accepted == retired == set(range(32, 49))
    await grant_buffer_env.finish(observe_cycles=12)


@pytest.mark.scenario("GB-CAPACITY")
async def test_two_pending_acks_isolate_e_pressure(grant_buffer_env):
    """Hold D at 14 while two known Grant sinks retire on consecutive E edges."""
    await _pending_acks(grant_buffer_env, _grant_batch(600))
    await grant_buffer_env.finish(observe_cycles=3)


def _grant_batch(base):
    return [
        _response(base + i, 0x5D + i, Address(61 + i, 0x123D + i), Opcode.GRANT)
        for i in range(16)
    ]


@pytest.mark.scenario("GB-CAPACITY", "GB-B-QUERY")
async def test_b_query_independent_of_e_pressure(grant_buffer_env):
    """Vary only B on matched D14/E16,15,14 histories, including both E fires."""
    # Fresh bookkeeping UIDs for each drained replay. Sources and addresses repeat.
    reference = None
    for base, case in ((700, "retired"), (720, "live"), (740, "split")):
        grants = _grant_batch(base)
        a, b, c, d = (grant.address for grant in grants[:4])

        # Each split takes its fields from two still-live, different slots.
        queries = {
            "retired": (Address(0, 0), a, b),
            "live": (a, b, c),
            "split": tuple(Address(x.set_index, y.tag) for x, y in ((a, b), (b, c), (c, d))),
        }[case]
        window = await _pending_acks(grant_buffer_env, grants, queries)
        assert tuple(edge.feedback[1] for edge in window) == (case == "live",) * 3
        # Compare even the two ambiguous bits across queries, without choosing
        # a threshold convention. Ignore payloads in invalid slots.
        snapshots = []
        for edge, query in zip(window, queries, strict=True):
            if case == "split":
                assert all(query != grant.address for grant in grants)
                assert any(s.valid and s.set_index == query.set_index for s in edge.slots)
                assert any(s.valid and s.tag == query.tag for s in edge.slots)
            a_block, _, c_block, mshr = edge.feedback
            valid = tuple((i, s.set_index, s.tag) for i, s in enumerate(edge.slots) if s.valid)
            snapshots.append((edge.d, edge.e_fire, edge.e_sink if edge.e_fire else None,
                              valid, a_block, c_block, mshr))
        if reference is None:
            reference = snapshots
        else:
            assert snapshots == reference, case
    await grant_buffer_env.finish(observe_cycles=3)


async def _pending_acks(grant_buffer_env, grants, queries=None, *, first_e_delay=None):
    """Share the Grant ledger between the E16 and paired E14 histories."""
    miss = Address(0, 0)
    assert all(grant.address != miss for grant in grants)
    accepted, delivered, acknowledged = [], {}, set()

    async def step(*, task=None, take=False, ack_uid=None, query=miss, balance=None):
        ack = grant_buffer_env.grant_ack(ack_uid) if ack_uid is not None else None
        edge = await grant_buffer_env.cycle(CycleIntent(task=task, d_ready=take, h_ready=True, ack=ack, query=query))
        assert not edge.h_valid
        assert edge.ingress_accepted == (task is not None)
        assert edge.ingress_uid == (task.uid if task else None)

        # Compare the stable snapshot before accounting for this edge's fires.
        d_count = len(accepted) - len(delivered)
        e_count = len(accepted) - len(acknowledged)
        if balance is not None:
            assert (d_count, e_count) == balance, edge.cycle
        if max(d_count, e_count) < 15:
            assert not any(edge.feedback[i] for i in (0, 2, 3))
        live = {(g.address.set_index, g.address.tag) for g in accepted if g.uid not in acknowledged}
        slots = [(slot.set_index, slot.tag) for slot in edge.slots if slot.valid]
        assert len(slots) == e_count and set(slots) == live
        if query == miss:
            assert not edge.feedback[1]
        assert edge.feedback[1] == ((query.set_index, query.tag) in live)
        assert (edge.d is not None) == bool(d_count)
        assert edge.d_fire == take
        assert edge.e_fire == (ack is not None)
        assert edge.ack_uid == ack_uid
        if d_count:
            head = accepted[len(delivered)]
            assert (edge.d_uid, edge.d_beat) == (head.uid, 0)
            assert (edge.d.opcode, edge.d.source) == (Opcode.GRANT, head.fields.source)
            assert not edge.d.denied and not edge.d.corrupt
            owner = edge.slots[edge.d.sink]
            assert owner.valid and (owner.set_index, owner.tag) == (head.address.set_index, head.address.tag)
        if d_count == 14:
            a, _, c, mshr = edge.feedback
            assert not c
            if e_count < 16:
                assert not a
            if e_count != 15:
                assert mshr == (e_count > 15)
            print(f"edge={edge.cycle} D=14 E={e_count} H=0 A/C/MSHR={int(a)}{int(c)}{int(mshr)}")
        if edge.d_fire:
            assert head.uid not in delivered and edge.d.sink not in delivered.values()
            delivered[head.uid] = edge.d.sink
        if edge.e_fire:
            assert ack_uid not in acknowledged and edge.e_sink == delivered[ack_uid]
            acknowledged.add(ack_uid)
        if task is not None:
            accepted.append(task)
        return edge

    for grant in grants:
        await step(task=grant)
    if first_e_delay is None:
        window = await _e16_window(step, grants, queries, miss, acknowledged)
        assert len(accepted) == 16 and len(delivered) == len(acknowledged) == 2
    else:
        assert len(accepted) == 14 and queries is None
        window = await _paired_ack_window(grant_buffer_env, step, grants, first_e_delay)
        assert list(delivered) == [g.uid for g in grants[:2]]
        assert acknowledged == set(delivered)
    for grant in grants[2:]:
        await step(take=True)
        await step(ack_uid=grant.uid)
    assert list(delivered) == [g.uid for g in grants]
    assert acknowledged == set(delivered)
    return window


async def _e16_window(step, grants, queries, miss, acknowledged):
    # The first E is deferred one extra edge. Both sinks come from actual D.fire.
    first = await step(take=True)
    second = await step(take=True)
    assert second.cycle == first.cycle + 1
    window = []
    for i, grant in enumerate(grants[:2]):
        returned = await step(ack_uid=grant.uid, query=queries[i] if queries else miss)
        assert returned.cycle == second.cycle + len(acknowledged)
        window.append(returned)
    if queries:
        window.append(await step(query=queries[2]))
        for i, (edge, query) in enumerate(zip(window, queries, strict=True)):
            assert edge.cycle == second.cycle + 1 + i
            assert sum(slot.valid for slot in edge.slots) == 16 - i
            assert not edge.d_fire and edge.d_uid == grants[2].uid
            assert not edge.ingress_accepted and edge.e_fire == (i < 2)
            print(f"edge={edge.cycle} query={query} B={int(edge.feedback[1])} "
                  f"D={edge.d_uid} ack={edge.ack_uid} sink={edge.e_sink if edge.e_fire else None}")
        assert window[0].d == window[1].d == window[2].d
        a, _, c, mshr = window[2].feedback
        assert not (a or c or mshr)
    return window


def _local_reply(uid, block):
    return MainPipeTask(uid, block, ResponseFields(Opcode.HINT_ACK, 0, 0, False),
                        0, from_local_prefetch=True)


async def _park_one_reply(grant_buffer_env):
    """GB-H-FLOW parking at the leaf, independent of the D receiver."""
    head = _response(501, 1, Address(31, 91), Opcode.GRANT_DATA,
                     line=(0xA2 << 256) | 0xA1)
    tail = _response(502, 2, Address(32, 92), Opcode.RELEASE_ACK)
    reply = _local_reply(503, Address(33, 93))
    start = await grant_buffer_env.cycle(CycleIntent(task=head, h_ready=True))
    assert start.ingress_accepted and start.ingress_uid == head.uid
    assert start.d is None and not start.h_valid
    first = await grant_buffer_env.cycle(CycleIntent(task=tail, d_ready=True, h_ready=True))
    assert first.ingress_accepted and first.ingress_uid == tail.uid
    assert first.d_fire and (first.d_uid, first.d.source, first.d.data) == (501, 1, 0xA1)
    assert not first.h_valid and not first.e_fire
    old = grant_buffer_env.grant_ack(head.uid)
    assert old.token.sink == first.d.sink
    parked = await grant_buffer_env.cycle(CycleIntent(task=reply, query=head.address))
    assert parked.ingress_accepted and parked.ingress_uid == reply.uid
    assert (parked.d_uid, parked.d.data) == (501, 0xA2)
    # Remove the input. A high H now cannot be a bypass of this edge.
    waiting = await grant_buffer_env.cycle(CycleIntent(query=head.address))
    assert not waiting.ingress_accepted and waiting.d == parked.d
    for edge in (parked, waiting):
        assert edge.h_valid and not (edge.d_fire or edge.h_fire or edge.e_fire)
        assert edge.feedback == (False, True, False, False)
        assert [i for i, s in enumerate(edge.slots) if s.valid] == [first.d.sink]
    return head.address, old, waiting


@pytest.mark.scenario("GB-H-FLOW")
async def test_parked_reply_normal_drain(grant_buffer_env):
    """Control for the exact prefix used by the isolated busy reset."""
    block, old, waiting = await _park_one_reply(grant_buffer_env)
    reply = await grant_buffer_env.cycle(CycleIntent(h_ready=True, query=block))
    assert reply.h_fire and not reply.d_fire and reply.d == waiting.d
    second = await grant_buffer_env.cycle(CycleIntent(d_ready=True, h_ready=True))
    assert second.d_fire and second.d == waiting.d and not second.h_valid
    tail = await grant_buffer_env.cycle(CycleIntent(d_ready=True, h_ready=True, ack=old))
    assert tail.d_fire and (tail.d_uid, tail.d.source, tail.d.opcode) == (502, 2, Opcode.RELEASE_ACK)
    assert tail.e_fire and (tail.ack_uid, tail.e_sink) == (501, old.token.sink)
    assert not tail.h_valid
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-RESET")
async def test_isolated_busy_reset_and_sink_reuse(grant_buffer_env):
    """Cancel only leaf obligations after isolating task, E and all stages."""
    block, old, waiting = await _park_one_reply(grant_buffer_env)
    before, cleared = await grant_buffer_env.reset(query=block)
    assert before.d == waiting.d and before.h_valid and before.feedback[1]
    assert before.slots == waiting.slots and not before.e_valid
    assert cleared.cycle == before.cycle == waiting.cycle + 1
    assert cleared.d is None and not cleared.h_valid and not any(cleared.feedback)
    assert len(cleared.slots) == 16 and not any(s.valid for s in cleared.slots)

    fresh = _response(504, 4, Address(34, 94), Opcode.GRANT_DATA,
                      line=(0xB2 << 256) | 0xB1)
    entry = await grant_buffer_env.cycle(CycleIntent(task=fresh, query=block, d_ready=True, h_ready=True))
    assert entry.ingress_accepted and entry.ingress_uid == fresh.uid
    assert entry.d is None and not entry.h_valid and not any(entry.feedback)
    first = await grant_buffer_env.cycle(CycleIntent(d_ready=True, h_ready=True, query=fresh.address))
    assert first.feedback[1] and first.d_fire and not first.h_valid
    assert (first.d_uid, first.d.source, first.d.data) == (504, 4, 0xB1)
    new = grant_buffer_env.grant_ack(fresh.uid)
    assert new.token.epoch == old.token.epoch + 1
    assert new.token.sink == first.d.sink == old.token.sink
    second = await grant_buffer_env.cycle(CycleIntent(d_ready=True, h_ready=True, query=block))
    assert not second.feedback[1] and second.d_fire and not second.h_valid
    assert (second.d_uid, second.d.source, second.d.data) == (504, 4, 0xB2)
    # Same full sink. Reject the stale route before any pin write or work edge.
    with pytest.raises(ValueError, match="UID 501 needs its recorded D.fire history"):
        await grant_buffer_env.cycle(CycleIntent(ack=old))
    ack = await grant_buffer_env.cycle(CycleIntent(ack=new, query=fresh.address, h_ready=True))
    assert ack.cycle == second.cycle + 1 and ack.feedback[1]
    assert ack.e_fire and (ack.ack_uid, ack.e_sink) == (504, new.token.sink)
    assert ack.d is None and not ack.h_valid
    reply = _local_reply(505, Address(35, 95))
    event = await grant_buffer_env.cycle(CycleIntent(task=reply, h_ready=True, query=fresh.address))
    assert event.ingress_accepted and event.ingress_uid == reply.uid and event.h_fire
    assert event.d is None and not event.e_fire and not any(event.feedback)
    assert not any(s.valid for s in event.slots)
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-H-FLOW")
@pytest.mark.parametrize("accept_d", [True, False], ids=["d_runs", "d_waits"])
async def test_reply_exchange_across_grant_ack(grant_buffer_env, accept_d):
    """Keep H and E timing fixed while changing only D acceptance at the leaf."""
    block, old, waiting = await _park_one_reply(grant_buffer_env)
    incoming = _local_reply(506, Address(36, 96))
    ack = grant_buffer_env.grant_ack(501, permit_early_candidate=True)
    assert ack.token == old.token
    exchange = await grant_buffer_env.cycle(CycleIntent(
        task=incoming, h_ready=True, d_ready=accept_d, query=block,
    ))
    assert exchange.ingress_accepted and exchange.ingress_uid == incoming.uid
    assert exchange.d == waiting.d and exchange.d_fire == accept_d
    assert exchange.h_fire and not exchange.e_fire
    drain = await grant_buffer_env.cycle(CycleIntent(
        ack=ack, h_ready=True, d_ready=accept_d, query=block,
    ))
    assert not drain.ingress_accepted and drain.h_fire and drain.e_fire
    assert (drain.ack_uid, drain.e_sink) == (501, old.token.sink)
    assert drain.d_fire == accept_d
    for edge in (exchange, drain):
        assert edge.feedback == (False, True, False, False)
        assert [i for i, slot in enumerate(edge.slots) if slot.valid] == [old.token.sink]

    # 503 was parked. One fresh notification replaces it, then no more enter.
    # H exposes a count of deliveries, not an observable reply UID.
    debt = 1
    for edge, remaining in ((exchange, 1), (drain, 0)):
        debt += int(edge.ingress_accepted) - int(edge.h_fire)
        assert debt == remaining

    resume = CycleIntent(d_ready=True, h_ready=True, query=block)
    if accept_d:
        second, tail = exchange, drain
    else:
        assert drain.d == waiting.d
        second = await grant_buffer_env.cycle(resume)
        tail = await grant_buffer_env.cycle(resume)
    assert second.d_fire and second.d == waiting.d
    assert (second.d_uid, second.d_beat, second.d.data) == (501, 1, 0xA2)
    assert tail.d_fire and (tail.d_uid, tail.d.source, tail.d.opcode) == (
        502, 2, Opcode.RELEASE_ACK,
    )
    quiet = await grant_buffer_env.cycle(resume)
    assert quiet.d is None
    for edge in (quiet,) if accept_d else (second, tail, quiet):
        assert not any(slot.valid for slot in edge.slots)
        assert not any(edge.feedback)
        assert not (edge.ingress_accepted or edge.e_fire or edge.h_valid)
    await grant_buffer_env.finish(observe_cycles=3)


async def _tail_window(grant_buffer_env, depth, *, base, resume):
    """Hold the first Get response behind D backpressure, then vary only D2 timing."""
    assert depth in (14, 15) and resume in (1, 4)
    blocks = await _seed_shared_blocks(grant_buffer_env, count=depth + 1, uid_base=base)
    # As in the hot Get probe, first relinquish the client's shared copy.
    release = _response(base + 16, 32, blocks[0], Opcode.RELEASE_ACK)
    sent = await grant_buffer_env.cycle(CycleIntent(task=release, h_ready=True))
    done = await grant_buffer_env.cycle(CycleIntent(d_ready=True, h_ready=True))
    assert sent.ingress_accepted and sent.ingress_uid == release.uid
    assert done.d_fire and (done.d_uid, done.d.opcode, done.d.source) == (
        release.uid, Opcode.RELEASE_ACK, 32,
    )

    low, high = (int(word * 8, 16) for word in ("24f8c59a", "e1037b46"))
    get = _response(base + 17, 1, blocks[0], Opcode.ACCESS_ACK_DATA, line=(high << 256) | low)
    followers = [
        _response(base + 17 + i, 32 + i, block, Opcode.RELEASE_ACK)
        for i, block in enumerate(blocks[1:], 1)
    ]
    accepted, first_fires, transfers = [], [], []

    async def step(*, task=None, ready=False):
        # Valid-only ingress. No reservations, E or H during the isolated history.
        balance = len(accepted) - len(first_fires)
        if task is not None:
            assert balance < 16
        edge = await grant_buffer_env.cycle(CycleIntent(task=task, d_ready=ready, h_ready=True))
        assert not (edge.e_fire or edge.h_valid or edge.feedback[1])
        assert not any(slot.valid for slot in edge.slots)
        assert edge.ingress_accepted == (task is not None)
        assert edge.ingress_uid == (task.uid if task else None)
        assert edge.d_fire == ready
        assert (edge.d is not None) == bool(balance or len(transfers) == 1)
        if edge.d is not None:
            # Derive the next UID and beat from the accepted prefix, independently
            # of the agent's beat labels. Only the first response has two beats.
            index = len(transfers)
            head = accepted[max(0, index - 1)]
            beat = int(index == 1)
            assert (edge.d_uid, edge.d_beat) == (head.uid, beat)
            assert (edge.d.source, edge.d.opcode) == (head.fields.source, head.fields.opcode)
            assert not (edge.d.denied or edge.d.corrupt or edge.d.keyword or edge.d.param)
            if head is get:
                assert edge.d.data == (low, high)[beat]
            if edge.d_fire:
                transfers.append((head.uid, beat))
                if beat == 0:
                    first_fires.append(head.uid)
        if edge.ingress_accepted:
            accepted.append(task)
        return edge, balance

    for task in (get, *followers):
        await step(task=task)
    first, count = await step(ready=True)
    assert count == depth + 1 and first_fires == [get.uid]
    window = []
    for offset in range(1, 7):
        edge, count = await step(ready=offset in (resume, 6))
        assert edge.cycle == first.cycle + offset and count == depth
        assert edge.d_uid == (get.uid if offset <= resume else followers[0].uid)
        window.append(edge)
    assert transfers == [(get.uid, 0), (get.uid, 1), (followers[0].uid, 0)]
    for remaining in range(depth - 1, 0, -1):
        _, count = await step(ready=True)
        assert count == remaining
    quiet, count = await step()
    assert count == 0 and quiet.d is None
    assert first_fires == [get.uid, *(task.uid for task in followers)]
    assert len(transfers) == depth + 2
    print(f"FIFO={depth} D1={first.cycle} D2={first.cycle + resume} "
          f"next={window[-1].cycle} first_fires={first_fires} "
          f"A/C/MSHR={[''.join(str(int(e.feedback[i])) for i in (0, 2, 3)) for e in window]}")
    return window


def _check_tail_capacity(depth, early, delayed):
    """CK-CAPACITY. At 15, compare MSHR only across equal FIFO balances."""
    assert len(early) == len(delayed) == 6
    for edge in (*early, *delayed):
        a, _, c, mshr = edge.feedback
        assert not a, f"A blocked at {edge.cycle}"
        assert not c, f"C blocked at {edge.cycle}"
        if depth == 14:
            assert not mshr, f"MSHR blocked at {edge.cycle}"
        else:
            assert depth == 15
            assert mshr == early[-1].feedback[3], f"MSHR changed at {edge.cycle}"


async def _tail_pair(grant_buffer_env, depth):
    early = await _tail_window(grant_buffer_env, depth, base=800, resume=1)
    delayed = await _tail_window(grant_buffer_env, depth, base=900, resume=4)
    # At offsets 2 and 3 both consumers stall. Only delayed still presents D2.
    for offset in (2, 3):
        free, held = early[offset - 1], delayed[offset - 1]
        assert not free.d_ready and not held.d_ready
        assert (free.d.opcode, held.d.opcode) == (Opcode.RELEASE_ACK, Opcode.ACCESS_ACK_DATA)
    _check_tail_capacity(depth, early, delayed)
    await grant_buffer_env.finish(observe_cycles=3)
    return early, delayed


@pytest.mark.scenario("GB-CAPACITY")
@pytest.mark.parametrize("depth", [14, 15])
async def test_held_tail_fifo_balance(grant_buffer_env, depth):
    """D2 can change the next payload, never the remaining FIFO balance."""
    await _tail_pair(grant_buffer_env, depth)


async def _reuse_across_tail(grant_buffer_env, keyword, before_tail):
    """Move just the new allocation across D2.fire, keeping D/E ready timing fixed."""
    low, high = int("36a5" * 16, 16), int("c971" * 16, 16)
    first, last = (high, low) if keyword else (low, high)
    a = MainPipeTask(1000, Address(60, 0x123C),
                     ResponseFields(Opcode.GRANT_DATA, 0x5C, 1, keyword), high << 256 | low)
    followers = _grant_batch(1001)[:13]
    new = _response(1014, 0x6A, Address(74, 0x124A), Opcode.GRANT)
    sequence = [a, *followers, new]
    accepted, first_fires, returns = [], {}, []
    owners = {}
    tail_pending = False

    async def step(query, *, task=None, take=False, ack=None):
        nonlocal tail_pending
        obs = await grant_buffer_env.cycle(CycleIntent(task=task, d_ready=take, h_ready=True,
                                          ack=ack, query=query))
        # Actual addresses identify slots independently of lowest-free selection.
        live = {g.address: g.uid for g in accepted if g.uid not in returns}
        slots = {Address(s.set_index, s.tag): i for i, s in enumerate(obs.slots) if s.valid}
        assert sum(s.valid for s in obs.slots) == len(slots) == len(live)
        assert slots.keys() == live.keys()
        for address, uid in live.items():
            owners.setdefault(uid, slots[address])
            assert owners[uid] == slots[address]
        d_count = len(accepted) - len(first_fires)
        assert 0 <= d_count <= 14 and len(live) <= 14 and not obs.h_valid
        assert obs.feedback == (False, query in live, False, False)
        assert obs.ingress_accepted == (task is not None)
        assert obs.ingress_uid == (task.uid if task else None)
        assert obs.e_fire == (ack is not None) and obs.d_fire == take
        assert (obs.d is not None) == (tail_pending or d_count > 0)
        if obs.d is not None:
            head = a if tail_pending else accepted[len(first_fires)]
            fields = head.response
            assert (obs.d_uid, obs.d_beat) == (head.uid, int(tail_pending))
            assert (obs.d.opcode, obs.d.source, obs.d.param, obs.d.keyword, obs.d.sink) == (
                fields.opcode, fields.source, fields.param, fields.keyword, owners[head.uid],
            )
            assert not obs.d.denied and not obs.d.corrupt
            if head is a:
                assert obs.d.data == (last if tail_pending else first)
            if obs.d_fire:
                if tail_pending:
                    tail_pending = False
                else:
                    assert head.uid not in first_fires
                    first_fires[head.uid] = obs
                    tail_pending = head is a
        if obs.e_fire:
            uid = ack.token.uid
            beat = first_fires[uid]
            assert beat.cycle < obs.cycle and uid not in returns
            assert (obs.ack_uid, obs.e_sink) == (uid, beat.d.sink)
            returns.append(uid)
        if obs.ingress_accepted:
            accepted.append(task)
        return obs

    await step(a.address, task=a)
    for grant in followers[:-1]:
        await step(a.address, task=grant)
    d1 = await step(a.address, take=True)
    old = grant_buffer_env.grant_ack(a.uid, permit_early_candidate=True)
    assert (old.token.uid, old.token.sink, old.token.cycle) == (a.uid, d1.d.sink, d1.cycle)
    held = await step(a.address, task=followers[-1])
    release = await step(a.address, ack=old)
    assert release.cycle == d1.cycle + 2 and release.feedback[1]
    assert (len(accepted) - len(first_fires), len(accepted) - len(returns)) == (13, 13)
    free = await step(a.address)
    assert not free.feedback[1] and not free.slots[d1.d.sink].valid

    early = await step(new.address, task=new if before_tail else None)
    assert not early.feedback[1]
    await step(a.address)
    waiting = await step(new.address)
    with pytest.raises(ValueError, match="no eligible first accepted D grant"):
        grant_buffer_env.grant_ack(new.uid)
    d2 = await step(new.address, take=True)
    assert d2.d == held.d and not tail_pending
    after = await step(new.address)
    for edge in (waiting, d2, after):
        assert edge.feedback[1] == edge.slots[d1.d.sink].valid == before_tail
    late = await step(new.address, task=None if before_tail else new)
    assigned = early if before_tail else late
    assert assigned.ingress_accepted and (assigned.cycle < d2.cycle) == before_tail
    assert (len(accepted) - len(first_fires), len(accepted) - len(returns)) == (14, 14)
    live_new = await step(new.address)
    retired = await step(a.address)
    assert live_new.feedback[1] and not retired.feedback[1]
    assert owners[new.uid] == d1.d.sink

    for grant in [*followers, new]:
        # A's D2, and even a presented but stalled N, cannot authorize N's E.
        with pytest.raises(ValueError, match="no eligible first accepted D grant"):
            grant_buffer_env.grant_ack(new.uid)
        beat = await step(new.address, take=True)
        assert beat.d_uid == grant.uid and beat.feedback[1]
        ack = grant_buffer_env.grant_ack(grant.uid)
        assert (ack.token.uid, ack.token.sink, ack.token.cycle) == (
            grant.uid, beat.d.sink, beat.cycle,
        )
        assert ack.token.epoch == old.token.epoch
        if grant is new:
            assert ack.token.sink == old.token.sink
            assert ack.token.allocation == old.token.allocation + 1
        cleared = await step(new.address, ack=ack)
        assert cleared.feedback[1]
    empty = await step(new.address)
    assert not empty.feedback[1]
    assert accepted == sequence and list(first_fires) == returns == [g.uid for g in sequence]
    await grant_buffer_env.finish(observe_cycles=3)
    print(f"keyword={keyword} A.D1/E={d1.cycle}/{release.cycle} N.in={assigned.cycle} "
          f"A.D2={d2.cycle} N.B={tuple(int(e.feedback[1]) for e in (waiting, d2, after))} "
          f"N.D/E={beat.cycle}/{cleared.cycle} sink={beat.d.sink} epoch={ack.token.epoch} "
          f"generation={old.token.allocation}->{ack.token.allocation} "
          f"first={len(first_fires)} E={len(returns)}")


@pytest.mark.scenario("GB-D-HELD-E-SAME", "GB-E-TRACK", "GB-B-QUERY", "GB-CAPACITY")
@pytest.mark.parametrize("keyword", [False, True], ids=["low_high", "high_low"])
@pytest.mark.parametrize("before_tail", [True, False], ids=["during", "after"])
async def test_reuse_across_grant_data_tail(grant_buffer_env, keyword, before_tail):
    """Check the old D payload and the new slot owner on both sides of D2.fire."""
    await _reuse_across_tail(grant_buffer_env, keyword, before_tail)


async def _paired_ack_window(grant_buffer_env, step, grants, delay):
    """Only A's E moves. B's first D and E stay on the same respective edges."""
    assert delay in (1, 2)
    a, b, follower = grants[:3]
    first = await step(take=True, query=b.address, balance=(14, 14))
    assert first.d_uid == a.uid
    # The next UID has no eligible sink when preparing its own first D edge.
    with pytest.raises(ValueError, match="no eligible first accepted D grant"):
        grant_buffer_env.grant_ack(b.uid)
    second = await step(take=True, query=a.address, balance=(13, 14),
                        ack_uid=a.uid if delay == 1 else None)
    assert second.cycle == first.cycle + 1 and second.d_uid == b.uid
    assert first.d.sink != second.d.sink
    token = grant_buffer_env.grant_ack(b.uid).token
    assert (token.uid, token.sink, token.cycle) == (b.uid, second.d.sink, second.cycle)

    # This snapshot includes both D fires but excludes its own E, if present.
    target = await step(query=a.address, balance=(12, 12 + delay),
                        ack_uid=a.uid if delay == 2 else None)
    a_return = second if delay == 1 else target
    assert (a_return.cycle, a_return.ack_uid, a_return.e_sink) == (
        first.cycle + delay, a.uid, first.d.sink,
    )
    assert target.slots[first.d.sink].valid == (delay == 2)
    assert target.slots[second.d.sink].valid
    with pytest.raises(ValueError, match="no eligible first accepted D grant"):
        grant_buffer_env.grant_ack(a.uid)
    b_return = await step(query=b.address, ack_uid=b.uid, balance=(12, 13))
    assert (b_return.ack_uid, b_return.e_sink) == (b.uid, second.d.sink)
    assert not b_return.slots[first.d.sink].valid and b_return.slots[second.d.sink].valid
    b_clear = await step(query=b.address, balance=(12, 12))
    a_clear = await step(query=a.address, balance=(12, 12))
    window = (first, second, target, b_return, b_clear, a_clear)
    assert tuple(e.cycle for e in window) == tuple(range(first.cycle, first.cycle + 6))
    blocked = tuple(int(e.feedback[1]) for e in window)
    assert blocked == (1, 1, int(delay == 2), 1, 0, 0)
    for edge in window[2:]:
        assert edge.d_uid == follower.uid and not edge.d_fire
        # The checker compares every valid field. Single-beat Grant has no data.
        assert (edge.d.source, edge.d.sink) == (follower.fields.source, target.d.sink)
    print(f"UIDs={a.uid},{b.uid} D={first.cycle},{second.cycle} "
          f"sinks={first.d.sink},{second.d.sink} E={a_return.cycle},{b_return.cycle} "
          f"pre[{target.cycle}] Q/L=12/{sum(s.valid for s in target.slots)} "
          f"B(BAABBA)={blocked} feedback={target.feedback}")
    return window


@pytest.mark.scenario("GB-CAPACITY", "GB-B-QUERY")
@pytest.mark.parametrize("delay", [1, 2], ids=["same", "next"])
async def test_first_ack_across_second_grant(grant_buffer_env, delay):
    """Contrast the two pre-edge ledgers without assuming parent admission."""
    await _pending_acks(grant_buffer_env, _grant_batch(1100)[:14], first_e_delay=delay)
    await grant_buffer_env.finish(observe_cycles=3)
