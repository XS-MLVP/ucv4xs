"""Directed GrantBuffer leaf transactions and bounded completion checks.

Candidate mappings and port pressure characterize only the exercised leaf
histories. Producer permissions and integration gaps remain in the contract.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.grant_buffer.transactions import Address, CycleIntent, DFields, MainPipeTask, Opcode, PipeStage, ResponseFields


def _task(uid, *, opcode=Opcode.GRANT, source=None, param=0, keyword=False,
          line=0, denied=False, corrupt=False, from_local_prefetch=False,
          merge=None, address=None):
    """Build a distinct legal MainPipe history from fixed input-side values."""
    return MainPipeTask(
        uid=uid,
        address=address or Address(uid % 1024, (0x1200 + uid) % (1 << 30)),
        response=ResponseFields(opcode, uid % 256 if source is None else source, param, keyword),
        line=line,
        denied=denied,
        corrupt=corrupt,
        from_local_prefetch=from_local_prefetch,
        merge=merge,
    )


@pytest.mark.scenario("GB-INGRESS-PATHS")
async def test_ingress_paths(grant_buffer_env):
    """Compare independent MainPipe Grant and local prefetch ingress paths."""
    grant = _task(171, source=0xA9, address=Address(0x71, 0x123456))
    ingress = await grant_buffer_env.cycle(CycleIntent(task=grant))
    assert ingress.ingress_accepted and ingress.ingress_uid == grant.uid
    delivery = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert delivery.d_fire and delivery.d_uid == grant.uid
    assert delivery.d.opcode == int(Opcode.GRANT)
    await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(grant.uid)))

    prefetch = _task(172, opcode=Opcode.HINT_ACK, from_local_prefetch=True)
    accepted = await grant_buffer_env.cycle(CycleIntent(task=prefetch, h_ready=True))
    assert accepted.ingress_accepted and accepted.ingress_uid == prefetch.uid
    assert accepted.h_valid and accepted.h_fire
    assert accepted.d is None and not accepted.e_fire
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-D-MERGE-FIELDS")
async def test_merge_field_selection(grant_buffer_env):
    """Compare distinguishable base and merge field values using input history."""
    base = _task(11, source=0x19, param=1)
    merged = ResponseFields(Opcode.GRANT, source=0xA6, param=2, keyword=False)
    task = _task(12, source=0x31, param=0, merge=merged)

    for item, expected_source, expected_param in ((base, 0x19, 1), (task, 0xA6, 2)):
        ingress = await grant_buffer_env.cycle(CycleIntent(task=item))
        assert ingress.ingress_accepted and ingress.ingress_uid == item.uid
        delivery = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
        assert delivery.d_fire and delivery.d_uid == item.uid
        assert (delivery.d.source, delivery.d.param) == (expected_source, expected_param)
        await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(item.uid)))
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-D-ERROR-BITS")
async def test_d_error_bit_mapping(grant_buffer_env):
    """Check error-bit mapping for producer-authorized response classes.

    Stimulus: submit only licensed denied/corrupt combinations, including a
    legal two-beat case with D backpressure when available.
    Expected: calculate the candidate mapping from the fixed input error
    category, while limiting comparisons to message-valid fields and retaining
    the contract's inferred status.
    Completion: compare each valid waiting and accepted beat, then settle its
    planned D/E obligations and check for extra responses. Unknown permissions
    remain in GB-LEGAL-DOMAIN.
    """
    for uid, denied, corrupt, expected_corrupt in (
        (21, False, False, False),
        (22, False, True, True),
        (23, True, False, True),
    ):
        task = _task(uid, opcode=Opcode.ACCESS_ACK, source=0x40 + uid,
                     denied=denied, corrupt=corrupt)
        ingress = await grant_buffer_env.cycle(CycleIntent(task=task))
        assert ingress.ingress_accepted and ingress.ingress_uid == uid
        delivery = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
        assert delivery.d_fire and delivery.d_uid == uid
        assert delivery.d.denied is denied
        assert delivery.d.corrupt is expected_corrupt
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-D-FIFO")
async def test_d_fifo_order_and_wraparound(grant_buffer_env):
    """Exercise leaf FIFO wrap and slot reuse under controlled backpressure.

    The raw Grant data checks below record a bus pattern only. Payload
    ordering is checked on GrantData in the stalled multi-UID history.
    """
    expected = []
    for uid in range(61, 77):
        task = _task(uid, source=(0x20 + uid) % 256,
                     line=(uid << 256) | (uid + 1))
        ingress = await grant_buffer_env.cycle(CycleIntent(task=task))
        assert ingress.ingress_accepted and ingress.ingress_uid == uid
        expected.append((uid, task.line & ((1 << 256) - 1)))

    uid, low_half = expected[0]
    first = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert first.d_fire and (first.d_uid, first.d.data) == (uid, low_half)
    await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(uid)))

    task = _task(77, source=0x71, line=(0x771 << 256) | 0x772)
    ingress = await grant_buffer_env.cycle(CycleIntent(task=task, d_ready=True))
    assert ingress.ingress_accepted and ingress.ingress_uid == task.uid
    assert ingress.d_fire and ingress.d_uid == expected[1][0]
    assert ingress.d.data == expected[1][1]
    await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(expected[1][0])))
    expected.append((task.uid, task.line & ((1 << 256) - 1)))

    for uid, low_half in expected[2:]:
        delivery = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
        assert delivery.d_fire and delivery.d_uid == uid
        assert delivery.d.data == low_half
        await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(uid)))
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-D-WAIT")
async def test_d_waiting_head_stability(grant_buffer_env):
    """Check the presented FIFO head while D is backpressured.

    Stimulus: establish idle, enqueue two distinguishable legal tasks, hold D
    not-ready across multiple valid edges, vary only uncommitted input intent,
    and enqueue a successor when budget permits.
    Expected: derive the first head fields from the accepted input history.
    Compare D valid and every valid field on each waiting edge with zero D.fire.
    Completion: release ready, settle each UID in order with its applicable E,
    then observe the empty tail window.
    """
    tasks = (_task(41, source=0x52), _task(42, source=0x63))
    for task in tasks:
        ingress = await grant_buffer_env.cycle(CycleIntent(task=task))
        assert ingress.ingress_accepted and ingress.ingress_uid == task.uid

    waiting = await grant_buffer_env.cycle(CycleIntent(d_ready=False))
    assert waiting.d is not None and waiting.d_uid == tasks[0].uid
    stable = await grant_buffer_env.cycle(CycleIntent(d_ready=False))
    assert stable.d == waiting.d and stable.d_uid == tasks[0].uid
    delivered = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert delivered.d_fire and delivered.d_uid == tasks[0].uid
    await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(tasks[0].uid)))
    second = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert second.d_fire and second.d_uid == tasks[1].uid
    await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(tasks[1].uid)))
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-D-WAIT", "GB-D-FIFO", "GB-D-FIRE", "GB-E-AFTER-D")
async def test_stalled_head_and_reverse_grant_acks(grant_buffer_env):
    """Check two live grants with distinct data and reverse acknowledgement order."""
    older = _task(43, opcode=Opcode.GRANT_DATA, source=1, param=1,
                  line=(0xA3 << 256) | 0x43)
    newer = _task(44, opcode=Opcode.GRANT_DATA, source=2, param=1,
                  line=(0xB4 << 256) | 0x54)
    start = await grant_buffer_env.cycle(CycleIntent(task=older))
    assert start.ingress_accepted and start.ingress_uid == older.uid
    assert start.d is None
    queued = await grant_buffer_env.cycle(CycleIntent(task=newer, d_ready=False))
    assert queued.ingress_accepted and queued.ingress_uid == newer.uid
    waiting = await grant_buffer_env.cycle(CycleIntent(d_ready=False))
    for sample in (queued, waiting):
        assert not sample.d_fire and not sample.e_fire
        assert (sample.d_uid, sample.d_beat) == (older.uid, 0)
        assert sample.d == queued.d and sample.d.data == 0x43
        assert sample.d.source == 1
    with pytest.raises(ValueError, match="no eligible first accepted D grant"):
        grant_buffer_env.grant_ack(older.uid, permit_early_candidate=True)

    # Expected order and bytes are from the ingress plan. Only the E route
    # uses the sink obtained at the first actual transfer of each UID.
    routes = {}
    for task, halves in ((older, (0x43, 0xA3)), (newer, (0x54, 0xB4))):
        for index, data in enumerate(halves):
            edge = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
            assert edge.d_fire and not edge.e_fire
            assert (edge.d_uid, edge.d_beat) == (task.uid, index)
            assert (edge.d.source, edge.d.data) == (task.response.source, data)
            if index == 0:
                routes[task.uid] = (edge.d.sink, edge.cycle)
            else:
                assert edge.d.sink == routes[task.uid][0]
    assert routes[older.uid][0] != routes[newer.uid][0]

    for target in (newer, older):
        sink, first_cycle = routes[target.uid]
        ack = grant_buffer_env.grant_ack(target.uid)
        assert (ack.token.sink, ack.token.cycle) == (sink, first_cycle)
        sent = await grant_buffer_env.cycle(CycleIntent(ack=ack, query=target.address))
        assert sent.e_fire and sent.cycle > first_cycle and sent.d is None
        assert (sent.ack_uid, sent.e_sink) == (target.uid, sink)
        assert sent.feedback[1]
        cleared = await grant_buffer_env.cycle(CycleIntent(query=target.address))
        assert not cleared.feedback[1] and not cleared.slots[sink].valid
        if target is newer:
            live = await grant_buffer_env.cycle(CycleIntent(query=older.address))
            assert live.feedback[1] and live.slots[routes[older.uid][0]].valid
    await grant_buffer_env.finish(observe_cycles=3)


async def _check_first_beat_ack(grant_buffer_env, task, first_data, second_data, *, successor=None):
    ingress = await grant_buffer_env.cycle(CycleIntent(task=task))
    assert ingress.ingress_accepted and ingress.ingress_uid == task.uid

    waiting_first = await grant_buffer_env.cycle(CycleIntent(d_ready=False))
    assert (waiting_first.d_uid, waiting_first.d_beat) == (task.uid, 0)
    assert waiting_first.d is not None and not waiting_first.d_fire and not waiting_first.e_fire
    with pytest.raises(ValueError, match="no eligible first accepted D grant"):
        grant_buffer_env.grant_ack(task.uid, permit_early_candidate=True)

    first = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert first.d_fire and (first.d_uid, first.d_beat) == (task.uid, 0)
    first_expected = DFields(
        opcode=int(Opcode.GRANT_DATA), param=task.response.param, source=task.response.source,
        sink=first.d.sink, denied=False, keyword=task.response.keyword, data=first_data,
        corrupt=False,
    )
    assert first.d == waiting_first.d == first_expected
    ack = grant_buffer_env.grant_ack(task.uid, permit_early_candidate=True)
    assert (ack.token.uid, ack.token.sink, ack.token.cycle) == (
        task.uid, first.d.sink, first.cycle,
    )

    second_expected = replace(first_expected, data=second_data)
    held = await grant_buffer_env.cycle(CycleIntent(d_ready=False, task=successor, query=task.address))
    assert held.feedback[1]
    if successor is not None:
        assert held.ingress_accepted and held.ingress_uid == successor.uid
    accepted_e = await grant_buffer_env.cycle(CycleIntent(d_ready=False, ack=ack, query=task.address))
    assert accepted_e.e_fire and accepted_e.ack_uid == task.uid
    assert accepted_e.e_sink == ack.token.sink and accepted_e.cycle > ack.token.cycle
    # Reusing the consumed token must be rejected before another E is driven.
    with pytest.raises(ValueError, match="recorded D.fire history"):
        await grant_buffer_env.cycle(CycleIntent(d_ready=False, ack=ack))
    still_held = await grant_buffer_env.cycle(CycleIntent(d_ready=False, query=task.address))
    assert not still_held.feedback[1]
    for sample in (held, accepted_e, still_held):
        assert not sample.d_fire and (sample.d_uid, sample.d_beat) == (task.uid, 1)
        assert sample.d == second_expected
    assert not still_held.slots[ack.token.sink].valid

    second = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert second.d_fire and (second.d_uid, second.d_beat) == (task.uid, 1)
    assert second.d == second_expected
    samples = (ingress, waiting_first, first, held, accepted_e, still_held, second)
    assert [(sample.d_uid, sample.d_beat) for sample in samples if sample.d_fire] == [
        (task.uid, 0), (task.uid, 1),
    ]
    assert [(sample.ack_uid, sample.e_sink) for sample in samples if sample.e_fire] == [
        (task.uid, ack.token.sink),
    ]

    if successor is not None:
        next_d = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
        assert next_d.d_fire and next_d.d_uid == successor.uid
        next_e = await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(successor.uid)))
        assert next_e.e_fire and next_e.ack_uid == successor.uid
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-E-FIRST")
async def test_e_after_first_accepted_d_beat(grant_buffer_env):
    """Use the bound MissQueue first-beat timing for an isolated GrantData."""
    task = _task(151, opcode=Opcode.GRANT_DATA, source=0xD7, keyword=False,
                 line=(0xE7 << 256) | 0xD7)
    await _check_first_beat_ack(grant_buffer_env, task, 0xD7, 0xE7)


@pytest.mark.scenario("GB-D-HELD-BASE")
async def test_grant_data_held_beat_baseline(grant_buffer_env):
    """Check both independently specified half orders and recovery."""
    for uid, keyword, low_half, high_half in (
        (81, False, 0xA1, 0xD2),
        (82, True, 0xB3, 0xE4),
    ):
        first_half, second_half = (high_half, low_half) if keyword else (low_half, high_half)
        task = _task(uid, opcode=Opcode.GRANT_DATA, source=uid,
                     keyword=keyword, line=(high_half << 256) | low_half)
        ingress = await grant_buffer_env.cycle(CycleIntent(task=task))
        assert ingress.ingress_accepted and ingress.ingress_uid == uid
        first = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
        assert first.d_fire and first.d_uid == uid and first.d.data == first_half
        held = await grant_buffer_env.cycle(CycleIntent(d_ready=False))
        assert not held.d_fire and held.d_uid == uid and held.d.data == second_half
        repeated = await grant_buffer_env.cycle(CycleIntent(d_ready=False))
        assert repeated.d == held.d and repeated.d_uid == uid
        resumed = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
        assert resumed.d_fire and resumed.d_uid == uid and resumed.d.data == second_half
        await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(uid)))
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-D-HELD-E-SAME")
@pytest.mark.parametrize("keyword", [False, True], ids=["low_high", "high_low"])
async def test_same_uid_e_during_held_beat(grant_buffer_env, keyword):
    """Check both half orders across same-UID GrantAck with a queued successor."""
    task = _task(91, opcode=Opcode.GRANT_DATA, source=0x91, keyword=keyword,
                 line=(0xD9 << 256) | 0xA9)
    first_data, second_data = (0xD9, 0xA9) if keyword else (0xA9, 0xD9)
    successor = _task(92, source=0x92)
    await _check_first_beat_ack(grant_buffer_env, task, first_data, second_data, successor=successor)


@pytest.mark.scenario("GB-D-HELD-E-NONE")
@pytest.mark.parametrize("keyword", [False, True], ids=["low_high", "high_low"])
async def test_no_e_during_held_beat(grant_buffer_env, keyword):
    """Keep A protected through a held beat until A's own E, for both half orders."""
    address_a = Address(0x2A, 0x12345)
    miss = Address(address_a.set_index ^ 1, address_a.tag ^ 1)
    task = _task(101, opcode=Opcode.GRANT_DATA, source=0xA1, keyword=keyword,
                 line=(0xEA << 256) | 0xBA, address=address_a)
    first_data, second_data = ((0xEA, 0xBA) if keyword else (0xBA, 0xEA))
    ingress = await grant_buffer_env.cycle(CycleIntent(task=task, query=miss))
    assert ingress.ingress_accepted and ingress.ingress_uid == task.uid
    first = await grant_buffer_env.cycle(CycleIntent(d_ready=True, query=address_a))
    assert first.d_fire and first.d_uid == task.uid and first.d.data == first_data
    assert first.feedback[1]
    held = await grant_buffer_env.cycle(CycleIntent(d_ready=False, query=address_a))
    assert not held.d_fire and held.d.data == second_data and held.feedback[1]
    miss_held = await grant_buffer_env.cycle(CycleIntent(d_ready=False, query=miss))
    assert not miss_held.d_fire and miss_held.d == held.d and not miss_held.feedback[1]
    successor = _task(102, source=0xA2, address=Address(0x2B, 0x12346))
    queued = await grant_buffer_env.cycle(CycleIntent(task=successor, d_ready=False, query=address_a))
    assert queued.ingress_accepted and queued.ingress_uid == successor.uid
    assert queued.feedback[1]
    repeated = await grant_buffer_env.cycle(CycleIntent(d_ready=False, query=address_a))
    assert not repeated.d_fire and repeated.d == held.d and not repeated.e_fire and repeated.feedback[1]
    resumed = await grant_buffer_env.cycle(CycleIntent(d_ready=True, query=address_a))
    assert resumed.d_fire and resumed.d_uid == task.uid and resumed.d.data == second_data
    assert resumed.feedback[1]
    after_d2 = await grant_buffer_env.cycle(CycleIntent(d_ready=False, query=address_a))
    assert after_d2.feedback[1]
    own_e = await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(task.uid), query=address_a))
    assert own_e.e_fire and own_e.ack_uid == task.uid
    released = await grant_buffer_env.cycle(CycleIntent(d_ready=False, query=address_a))
    assert not released.feedback[1]
    assert not (await grant_buffer_env.cycle(CycleIntent(d_ready=False, query=miss))).feedback[1]
    successor_d = await grant_buffer_env.cycle(CycleIntent(d_ready=True, query=miss))
    assert successor_d.d_fire and successor_d.d_uid == successor.uid
    await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(successor.uid), query=miss))
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-D-HELD-E-OTHER")
@pytest.mark.parametrize("keyword", [False, True], ids=["low_high", "high_low"])
async def test_other_uid_e_during_held_beat(grant_buffer_env, keyword):
    """B's E clears only B while A remains protected through its own E."""
    address_b = Address(0x31, 0x23456)
    address_a = Address(0x32, 0x23457)
    miss = Address(address_a.set_index ^ 1, address_a.tag ^ 1)
    other = _task(111, source=0xB1, address=address_b)
    ingress = await grant_buffer_env.cycle(CycleIntent(task=other, query=miss))
    assert ingress.ingress_accepted and ingress.ingress_uid == other.uid
    other_d = await grant_buffer_env.cycle(CycleIntent(d_ready=True, query=address_b))
    assert other_d.d_fire and other_d.d_uid == other.uid and other_d.feedback[1]
    held_task = _task(112, opcode=Opcode.GRANT_DATA, source=0xB2, keyword=keyword,
                      line=(0xF2 << 256) | 0xC2, address=address_a)
    first_data, second_data = ((0xF2, 0xC2) if keyword else (0xC2, 0xF2))
    ingress = await grant_buffer_env.cycle(CycleIntent(task=held_task, query=address_b))
    assert ingress.ingress_accepted and ingress.ingress_uid == held_task.uid
    first = await grant_buffer_env.cycle(CycleIntent(d_ready=True, query=address_a))
    assert first.d_fire and first.d_uid == held_task.uid and first.d.data == first_data
    held = await grant_buffer_env.cycle(CycleIntent(d_ready=False, query=address_a))
    assert not held.d_fire and held.d.data == second_data and held.feedback[1]
    ack_other = grant_buffer_env.grant_ack(other.uid)
    successor = _task(113, source=0xB3, address=Address(0x33, 0x23458))
    ack_edge = await grant_buffer_env.cycle(CycleIntent(d_ready=False, ack=ack_other, task=successor, query=address_b))
    assert ack_edge.e_fire and ack_edge.ack_uid == other.uid and ack_edge.feedback[1]
    assert ack_edge.ingress_accepted and ack_edge.ingress_uid == successor.uid
    b_released = await grant_buffer_env.cycle(CycleIntent(d_ready=False, query=address_b))
    assert not b_released.feedback[1]
    a_still_held = await grant_buffer_env.cycle(CycleIntent(d_ready=False, query=address_a))
    assert a_still_held.d == held.d and not a_still_held.d_fire and a_still_held.feedback[1]
    assert not (await grant_buffer_env.cycle(CycleIntent(d_ready=False, query=miss))).feedback[1]
    resumed = await grant_buffer_env.cycle(CycleIntent(d_ready=True, query=address_a))
    assert resumed.d_fire and resumed.d_uid == held_task.uid and resumed.d.data == second_data
    assert resumed.feedback[1]
    after_d2 = await grant_buffer_env.cycle(CycleIntent(d_ready=False, query=address_a))
    assert after_d2.feedback[1]
    own_e = await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(held_task.uid), query=address_a))
    assert own_e.e_fire and own_e.ack_uid == held_task.uid
    a_released = await grant_buffer_env.cycle(CycleIntent(d_ready=False, query=address_a))
    assert not a_released.feedback[1]
    successor_d = await grant_buffer_env.cycle(CycleIntent(d_ready=True, query=miss))
    assert successor_d.d_fire and successor_d.d_uid == successor.uid
    await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(successor.uid), query=miss))
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-E-TRACK")
async def test_e_slot_allocation_and_reuse(grant_buffer_env):
    """Characterize the leaf allocation map through legal single-grant history."""
    task_a = _task(121, source=0xC1, address=Address(0x12, 0x34567))
    ingress = await grant_buffer_env.cycle(CycleIntent(task=task_a))
    assert ingress.ingress_accepted and ingress.ingress_uid == task_a.uid
    first = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert first.d_fire and first.d_uid == task_a.uid
    assert first.d.sink == 0  # Inferred lowest-free allocation characterization.
    await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(task_a.uid)))

    task_b = _task(122, source=0xC2, address=Address(0x23, 0x45678))
    ingress = await grant_buffer_env.cycle(CycleIntent(task=task_b))
    assert ingress.ingress_accepted and ingress.ingress_uid == task_b.uid
    second = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert second.d_fire and second.d_uid == task_b.uid
    assert second.d.sink == 0  # The freed lowest slot is reused in this candidate history.
    await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(task_b.uid)))
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-B-QUERY")
async def test_block_query_full_address_match(grant_buffer_env):
    """Compare exact, set-only, tag-only and absent independent addresses."""
    address = Address(0x155, 0x2345678)
    task = _task(131, source=0xD1, address=address)
    ingress = await grant_buffer_env.cycle(CycleIntent(task=task))
    assert ingress.ingress_accepted and ingress.ingress_uid == task.uid
    delivery = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert delivery.d_fire and delivery.d_uid == task.uid

    for query, blocked in (
        (address, True),
        (Address(address.set_index, address.tag ^ 1), False),
        (Address(address.set_index ^ 1, address.tag), False),
        (Address(address.set_index ^ 1, address.tag ^ 1), False),
    ):
        observation = await grant_buffer_env.cycle(CycleIntent(query=query))
        assert observation.feedback[1] is blocked

    await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(task.uid)))
    released = await grant_buffer_env.cycle(CycleIntent(query=address))
    assert released.feedback[1] is False
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-H-FLOW")
async def test_prefetch_h_event_flow(grant_buffer_env):
    """Count legal local HintAck events across pass-through and parking."""
    empty = await grant_buffer_env.cycle()
    assert not empty.h_valid and not empty.d_fire and not empty.e_fire
    pass_through = _task(161, opcode=Opcode.HINT_ACK, from_local_prefetch=True)
    accepted = await grant_buffer_env.cycle(CycleIntent(task=pass_through, h_ready=True))
    assert accepted.ingress_accepted and accepted.ingress_uid == pass_through.uid
    assert accepted.h_valid and accepted.h_fire
    assert accepted.d is None and not accepted.e_fire

    parked = _task(162, opcode=Opcode.HINT_ACK, from_local_prefetch=True)
    waiting = await grant_buffer_env.cycle(CycleIntent(task=parked, h_ready=False))
    assert waiting.ingress_accepted and waiting.h_valid and not waiting.h_fire
    exchange = _task(163, opcode=Opcode.HINT_ACK, from_local_prefetch=True)
    still_waiting = await grant_buffer_env.cycle(CycleIntent(task=exchange, h_ready=True))
    assert still_waiting.ingress_accepted and still_waiting.ingress_uid == exchange.uid
    assert still_waiting.h_valid and still_waiting.h_fire
    drained = await grant_buffer_env.cycle(CycleIntent(h_ready=True))
    assert drained.h_valid and drained.h_fire
    assert drained.d is None and not drained.e_fire
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-H-FLOW")
async def test_local_hintack_after_idle_reset(grant_buffer_env):
    """Deliver one fresh local HintAck after an isolated idle reset."""
    await grant_buffer_env.reset()
    task = _task(164, opcode=Opcode.HINT_ACK, source=0xA4,
                 address=Address(0x164, 0x164A04), from_local_prefetch=True)
    event = await grant_buffer_env.cycle(CycleIntent(task=task, h_ready=True))
    assert event.ingress_accepted and event.ingress_uid == task.uid
    assert event.h_valid and event.h_fire
    assert event.d is None and not event.e_fire
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-CAPACITY")
@pytest.mark.uncertain(
    reason="A legal leaf FIFO occupancy trace runs, but threshold feedback has no independent producer or equality oracle.",
    reference="OPEN-PARENT-ADMISSION and OPEN-CAPACITY in the verification contract.",
)
async def test_capacity_feedback_by_occupancy_class(grant_buffer_env):
    """Record a legal D occupancy trace while keeping threshold claims OPEN."""
    tasks = tuple(
        _task(uid, opcode=Opcode.ACCESS_ACK, source=(0x50 + uid) % 256,
              address=Address(uid, 0x5000 + uid))
        for uid in range(141, 156)
    )
    accepted = []
    for task in tasks:
        observation = await grant_buffer_env.cycle(CycleIntent(task=task))
        assert observation.ingress_accepted and observation.ingress_uid == task.uid
        accepted.append(task.uid)

    feedback_trace = []
    for uid in accepted:
        observation = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
        assert observation.d_fire and observation.d_uid == uid
        assert len(observation.feedback) == 4
        assert all(type(value) is bool for value in observation.feedback)
        feedback_trace.append(observation.feedback)

    assert len(feedback_trace) == len(tasks)
    await grant_buffer_env.finish(observe_cycles=3)


@pytest.mark.scenario("GB-PIPE-CLASS")
async def test_pipe_channel_class_contributions(grant_buffer_env):
    """Replay a witnessed A refill and C Release through the qualified s2/s3 inputs."""
    block = Address(0x123, 0x45678)
    source = 0x02
    acquire_uid = 201
    release_uid = 202
    acquire = _task(
        acquire_uid, opcode=Opcode.GRANT_DATA, source=source, address=block,
        keyword=False, line=(0xB2 << 256) | 0xA1,
    )

    observations = []

    def check_open_feedback(observation):
        # The Slice witness records A/C/MSHR=000 for each isolated s2/s3 edge.
        assert (observation.feedback[0], observation.feedback[2],
                observation.feedback[3]) == (False, False, False)

    # RESULT.md binds the accepted NtoB request and its refill to A=001 at s2,
    # then s3. The leaf task ledger owns this GrantData UID and its two D beats.
    acquire_s2 = await grant_buffer_env.cycle(CycleIntent(
        task=acquire, pipes=(PipeStage(True, 0b001), PipeStage(), PipeStage(), PipeStage()),
    ))
    observations.append(acquire_s2)
    assert acquire_s2.ingress_accepted and acquire_s2.ingress_uid == acquire_uid
    check_open_feedback(acquire_s2)

    acquire_s3 = await grant_buffer_env.cycle(CycleIntent(
        pipes=(PipeStage(), PipeStage(True, 0b001), PipeStage(), PipeStage()),
    ))
    observations.append(acquire_s3)
    check_open_feedback(acquire_s3)

    first = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    observations.append(first)
    assert first.d_fire and first.d_uid == acquire_uid and first.d_beat == 0
    assert first.d.opcode == int(Opcode.GRANT_DATA)
    assert first.d.source == source and first.d.sink == 0x00
    assert first.d.data == 0xA1 and not first.d.denied and not first.d.corrupt

    second = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    observations.append(second)
    assert second.d_fire and second.d_uid == acquire_uid and second.d_beat == 1
    assert (second.d.opcode, second.d.source, second.d.sink, second.d.data) == (
        int(Opcode.GRANT_DATA), source, first.d.sink, 0xB2,
    )
    assert not second.d.denied and not second.d.corrupt

    grant_ack = grant_buffer_env.grant_ack(acquire_uid)
    ack = await grant_buffer_env.cycle(CycleIntent(ack=grant_ack))
    observations.append(ack)
    assert ack.e_fire and ack.ack_uid == acquire_uid
    assert ack.e_sink == first.d.sink

    # The same-source, same-block BtoN Release is represented at this leaf by
    # its one ReleaseAck response task. RESULT.md independently records its C
    # acceptance after the matched E and the exact single ReleaseAck.
    release = _task(
        release_uid, opcode=Opcode.RELEASE_ACK, source=source, address=block,
    )
    release_s2 = await grant_buffer_env.cycle(CycleIntent(
        task=release, pipes=(PipeStage(True, 0b100), PipeStage(), PipeStage(), PipeStage()),
    ))
    observations.append(release_s2)
    assert release_s2.ingress_accepted and release_s2.ingress_uid == release_uid
    check_open_feedback(release_s2)

    release_s3 = await grant_buffer_env.cycle(CycleIntent(
        pipes=(PipeStage(), PipeStage(True, 0b100), PipeStage(), PipeStage()),
    ))
    observations.append(release_s3)
    check_open_feedback(release_s3)

    release_ack = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    observations.append(release_ack)
    assert release_ack.d_fire and release_ack.d_uid == release_uid
    assert release_ack.d.opcode == int(Opcode.RELEASE_ACK)
    assert release_ack.d.source == source

    d_fires = [item for item in observations if item.d_fire]
    e_fires = [item for item in observations if item.e_fire]
    assert [(item.d_uid, item.d.opcode) for item in d_fires] == [
        (acquire_uid, int(Opcode.GRANT_DATA)),
        (acquire_uid, int(Opcode.GRANT_DATA)),
        (release_uid, int(Opcode.RELEASE_ACK)),
    ]
    assert [(item.ack_uid, item.e_sink) for item in e_fires] == [
        (acquire_uid, first.d.sink),
    ]
    assert all(not item.h_valid for item in observations)

    # Preserve the existing valid=0 qualification controls for stages 1, 2 and 4.
    # Stage 3's channel 101 has no single-class bin in the existing definition.
    invalid_cases = (
        (PipeStage(False, 0b001), PipeStage(), PipeStage(), PipeStage()),
        (PipeStage(), PipeStage(False, 0b100), PipeStage(), PipeStage()),
        (PipeStage(), PipeStage(), PipeStage(False, 0b101), PipeStage()),
        (PipeStage(), PipeStage(), PipeStage(), PipeStage(False, 0b001)),
    )
    for pipes in invalid_cases:
        observation = await grant_buffer_env.cycle(CycleIntent(pipes=pipes))
        observations.append(observation)
        check_open_feedback(observation)

    # The checker rejects unsolicited events and leaves no D, E or H obligations
    # outstanding through the full bounded quiet tail.
    await grant_buffer_env.finish(observe_cycles=10)



@pytest.mark.scenario("GB-PIPE-CLASS")
async def test_hot_acquire_isolated_late_a_stages(grant_buffer_env):
    """Replay a released line's hot NtoB grant through isolated s4 and s5 A."""
    block = Address(0x12C, 0x88012)
    source = 0x02
    original = _task(
        211, opcode=Opcode.GRANT_DATA, source=source, address=block,
        line=(0xE1037B46 << 256) | 0x24F8C59A,
    )
    ingress = await grant_buffer_env.cycle(CycleIntent(task=original))
    assert ingress.ingress_accepted and ingress.ingress_uid == original.uid
    original_low = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert original_low.d_fire and original_low.d_uid == original.uid
    assert original_low.d.data == 0x24F8C59A
    original_high = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert original_high.d_fire and original_high.d_uid == original.uid
    assert original_high.d.data == 0xE1037B46
    original_ack = await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(original.uid)))
    assert original_ack.e_fire and original_ack.ack_uid == original.uid
    assert original_ack.e_sink == original_low.d.sink

    release = _task(212, opcode=Opcode.RELEASE_ACK, source=source, address=block)
    release_s2 = await grant_buffer_env.cycle(CycleIntent(
        task=release, pipes=(PipeStage(True, 0b100), PipeStage(), PipeStage(), PipeStage()),
    ))
    assert release_s2.ingress_accepted and release_s2.ingress_uid == release.uid
    assert release_s2.feedback[0] is False and release_s2.feedback[2] is False
    assert release_s2.feedback[3] is False
    release_s3 = await grant_buffer_env.cycle(CycleIntent(
        pipes=(PipeStage(), PipeStage(True, 0b100), PipeStage(), PipeStage()),
    ))
    assert release_s3.feedback[0] is False and release_s3.feedback[2] is False
    assert release_s3.feedback[3] is False
    release_d = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert release_d.d_fire and release_d.d_uid == release.uid
    assert release_d.d.opcode == int(Opcode.RELEASE_ACK)
    assert release_d.d.source == source

    hot = _task(
        213, opcode=Opcode.GRANT_DATA, source=source, address=block,
        line=(0xE1037B46 << 256) | 0x24F8C59A,
    )
    hot_ingress = await grant_buffer_env.cycle(CycleIntent(task=hot))
    assert hot_ingress.ingress_accepted and hot_ingress.ingress_uid == hot.uid

    stage3_a = await grant_buffer_env.cycle(CycleIntent(
        d_ready=False,
        pipes=(PipeStage(), PipeStage(), PipeStage(True, 0b001), PipeStage()),
    ))
    assert not stage3_a.d_fire and stage3_a.d_uid == hot.uid
    assert stage3_a.d.data == 0x24F8C59A
    assert stage3_a.feedback[0] is False and stage3_a.feedback[2] is False
    assert stage3_a.feedback[3] is False

    stage4_a = await grant_buffer_env.cycle(CycleIntent(
        d_ready=False,
        pipes=(PipeStage(), PipeStage(), PipeStage(), PipeStage(True, 0b001)),
    ))
    assert not stage4_a.d_fire and stage4_a.d == stage3_a.d
    assert stage4_a.d_uid == hot.uid
    assert stage4_a.feedback[0] is False and stage4_a.feedback[2] is False
    assert stage4_a.feedback[3] is False

    hot_low = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert hot_low.d_fire and hot_low.d_uid == hot.uid and hot_low.d_beat == 0
    assert (hot_low.d.opcode, hot_low.d.source, hot_low.d.sink, hot_low.d.data) == (
        int(Opcode.GRANT_DATA), source, original_low.d.sink, 0x24F8C59A,
    )
    assert not hot_low.d.denied and not hot_low.d.corrupt
    hot_high = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert hot_high.d_fire and hot_high.d_uid == hot.uid and hot_high.d_beat == 1
    assert (hot_high.d.opcode, hot_high.d.source, hot_high.d.sink, hot_high.d.data) == (
        int(Opcode.GRANT_DATA), source, hot_low.d.sink, 0xE1037B46,
    )
    assert not hot_high.d.denied and not hot_high.d.corrupt
    hot_ack = await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(hot.uid)))
    assert hot_ack.e_fire and hot_ack.ack_uid == hot.uid
    assert hot_ack.e_sink == hot_low.d.sink
    await grant_buffer_env.finish(observe_cycles=10)


@pytest.mark.scenario("GB-PIPE-CLASS")
async def test_pipe_stage4_c_bit2_isolated_after_two_hot_gets(grant_buffer_env):
    """Check the witnessed isolated s5 C class after two hot Gets."""
    blocks = (Address(0x130, 0x88210), Address(0x131, 0x88211))
    sources = (1, 2)
    lines = ((0xB2 << 256) | 0xA1, (0xD4 << 256) | 0xC3)

    # Establish two independently tracked, client-held lines and settle their
    # original GrantData/E obligations before issuing hot cached Gets.
    for uid, source, block, line in zip((230, 231), sources, blocks, lines):
        grant = _task(uid, opcode=Opcode.GRANT_DATA, source=source,
                      address=block, line=line)
        accepted = await grant_buffer_env.cycle(CycleIntent(task=grant))
        assert accepted.ingress_accepted and accepted.ingress_uid == uid
        low = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
        high = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
        assert low.d_fire and low.d_uid == uid and low.d_beat == 0
        assert high.d_fire and high.d_uid == uid and high.d_beat == 1
        assert (low.d.opcode, low.d.source, low.d.data) == (
            int(Opcode.GRANT_DATA), source, line & ((1 << 256) - 1),
        )
        assert (high.d.opcode, high.d.source, high.d.data) == (
            int(Opcode.GRANT_DATA), source, line >> 256,
        )
        ack = await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(uid)))
        assert ack.e_fire and ack.ack_uid == uid
        assert ack.e_sink == low.d.sink

    tasks = (
        _task(232, opcode=Opcode.ACCESS_ACK_DATA, source=1, address=blocks[0],
              line=(0xB2 << 256) | 0xA1),
        _task(233, opcode=Opcode.ACCESS_ACK_DATA, source=2, address=blocks[1],
              line=(0xD4 << 256) | 0xC3),
        _task(234, opcode=Opcode.RELEASE_ACK, source=4, address=blocks[0]),
        _task(235, opcode=Opcode.RELEASE_ACK, source=5, address=blocks[1]),
    )
    for task in tasks:
        accepted = await grant_buffer_env.cycle(CycleIntent(task=task, d_ready=False))
        assert accepted.ingress_accepted and accepted.ingress_uid == task.uid

    # Replay the witnessed overlap, then the s4+s5 C window, then isolated s5 C.
    windows = (
        (PipeStage(), PipeStage(True, 0b100), PipeStage(True, 0b100),
         PipeStage(True, 0b001)),
        (PipeStage(), PipeStage(), PipeStage(True, 0b100), PipeStage(True, 0b100)),
        (PipeStage(), PipeStage(), PipeStage(), PipeStage(True, 0b100)),
    )
    expected_masks = (0b1110, 0b1100, 0b1000)
    window_observations = []
    for pipes, expected_mask in zip(windows, expected_masks):
        observation = await grant_buffer_env.cycle(CycleIntent(d_ready=False, pipes=pipes))
        window_observations.append(observation)
        assert not observation.d_fire
        assert sum(int(stage.valid) << index for index, stage in enumerate(pipes)) == expected_mask
        assert (observation.feedback[0], observation.feedback[2],
                observation.feedback[3]) == (False, False, False)
    isolated = window_observations[-1]
    assert isolated.d_uid == tasks[0].uid
    assert isolated.d.opcode == int(Opcode.ACCESS_ACK_DATA)

    delivered = []
    expected_deliveries = (
        (tasks[0], Opcode.ACCESS_ACK_DATA, 1, 0xA1),
        (tasks[0], Opcode.ACCESS_ACK_DATA, 1, 0xB2),
        (tasks[1], Opcode.ACCESS_ACK_DATA, 2, 0xC3),
        (tasks[1], Opcode.ACCESS_ACK_DATA, 2, 0xD4),
        (tasks[2], Opcode.RELEASE_ACK, 4, None),
        (tasks[3], Opcode.RELEASE_ACK, 5, None),
    )
    for task, opcode, source, data in expected_deliveries:
        observation = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
        delivered.append(observation)
        assert observation.d_fire and observation.d_uid == task.uid
        assert (observation.d.opcode, observation.d.source) == (int(opcode), source)
        if data is not None:
            assert (observation.d.param, observation.d.data,
                    observation.d.keyword, observation.d.denied,
                    observation.d.corrupt) == (0, data, False, False, False)
            assert not observation.e_fire

    assert [item.d_uid for item in delivered] == [232, 232, 233, 233, 234, 235]
    assert sum(item.d_fire and item.d_uid == 232 for item in delivered) == 2
    assert sum(item.d_fire and item.d_uid == 233 for item in delivered) == 2
    assert sum(item.d_fire and item.d_uid == 234 for item in delivered) == 1
    assert sum(item.d_fire and item.d_uid == 235 for item in delivered) == 1
    assert all(not item.e_fire and not item.h_valid for item in delivered)
    await grant_buffer_env.finish(observe_cycles=10)


@pytest.mark.scenario("GB-PIPE-CLASS")
async def test_late_c_after_overlapping_hot_a_history(grant_buffer_env):
    """Check isolated C at s4 after the witnessed A-at-s5 overlap history."""
    block_a = Address(0x12C, 0x88012)
    block_b = Address(0x12D, 0x88013)
    block_c = Address(0x12E, 0x88014)
    first_a = _task(
        221, opcode=Opcode.GRANT_DATA, source=1, address=block_a,
        line=(0xB2 << 256) | 0xA1,
    )
    second_a = _task(
        222, opcode=Opcode.GRANT_DATA, source=2, address=block_b,
        line=(0xD4 << 256) | 0xC3,
    )
    third_c = _task(223, opcode=Opcode.RELEASE_ACK, source=3, address=block_c)

    for task in (first_a, second_a, third_c):
        ingress = await grant_buffer_env.cycle(CycleIntent(task=task, d_ready=False))
        assert ingress.ingress_accepted and ingress.ingress_uid == task.uid

    overlap = await grant_buffer_env.cycle(CycleIntent(
        d_ready=False,
        pipes=(PipeStage(), PipeStage(True, 0b100), PipeStage(), PipeStage(True, 0b001)),
    ))
    assert not overlap.d_fire and overlap.d_uid == first_a.uid
    assert overlap.d.data == 0xA1
    assert overlap.feedback[0] is False and overlap.feedback[2] is False
    assert overlap.feedback[3] is False

    isolated_c_s4 = await grant_buffer_env.cycle(CycleIntent(
        d_ready=False,
        pipes=(PipeStage(), PipeStage(), PipeStage(True, 0b100), PipeStage()),
    ))
    assert not isolated_c_s4.d_fire and isolated_c_s4.d == overlap.d
    assert isolated_c_s4.d_uid == first_a.uid
    assert isolated_c_s4.d.data == 0xA1
    assert isolated_c_s4.feedback[0] is False and isolated_c_s4.feedback[2] is False
    assert isolated_c_s4.feedback[3] is False

    invalid_c_s4 = await grant_buffer_env.cycle(CycleIntent(
        d_ready=False,
        pipes=(PipeStage(), PipeStage(), PipeStage(False, 0b100), PipeStage()),
    ))
    assert not invalid_c_s4.d_fire and invalid_c_s4.d == isolated_c_s4.d
    assert invalid_c_s4.d_uid == first_a.uid
    assert invalid_c_s4.d.data == 0xA1
    assert invalid_c_s4.feedback[0] is False and invalid_c_s4.feedback[2] is False
    assert invalid_c_s4.feedback[3] is False

    first_a_low = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert first_a_low.d_fire and first_a_low.d_uid == first_a.uid
    assert (first_a_low.d.opcode, first_a_low.d.source, first_a_low.d.data) == (
        int(Opcode.GRANT_DATA), 1, 0xA1,
    )
    first_a_high = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert first_a_high.d_fire and first_a_high.d_uid == first_a.uid
    assert (first_a_high.d.opcode, first_a_high.d.source, first_a_high.d.sink,
            first_a_high.d.data) == (
        int(Opcode.GRANT_DATA), 1, first_a_low.d.sink, 0xB2,
    )
    first_a_ack = await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(first_a.uid)))
    assert first_a_ack.e_fire and first_a_ack.ack_uid == first_a.uid
    assert first_a_ack.e_sink == first_a_low.d.sink

    second_a_low = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert second_a_low.d_fire and second_a_low.d_uid == second_a.uid
    assert (second_a_low.d.opcode, second_a_low.d.source, second_a_low.d.data) == (
        int(Opcode.GRANT_DATA), 2, 0xC3,
    )
    second_a_high = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert second_a_high.d_fire and second_a_high.d_uid == second_a.uid
    assert (second_a_high.d.opcode, second_a_high.d.source, second_a_high.d.sink,
            second_a_high.d.data) == (
        int(Opcode.GRANT_DATA), 2, second_a_low.d.sink, 0xD4,
    )
    second_a_ack = await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(second_a.uid)))
    assert second_a_ack.e_fire and second_a_ack.ack_uid == second_a.uid
    assert second_a_ack.e_sink == second_a_low.d.sink

    release_ack = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert release_ack.d_fire and release_ack.d_uid == third_c.uid
    assert (release_ack.d.opcode, release_ack.d.source) == (
        int(Opcode.RELEASE_ACK), 3,
    )
    assert not release_ack.h_valid
    await grant_buffer_env.finish(observe_cycles=10)


@pytest.mark.scenario("GB-RESET")
async def test_reset_cancels_old_epoch_and_allows_new_uid(grant_buffer_env):
    """Check idle reset, then characterize cancellation and new-epoch delivery."""
    await grant_buffer_env.reset()

    old = _task(181, opcode=Opcode.GRANT_DATA, source=0xB5, keyword=False,
                line=(0xF5 << 256) | 0xB5)
    ingress = await grant_buffer_env.cycle(CycleIntent(task=old))
    assert ingress.ingress_accepted and ingress.ingress_uid == old.uid
    first = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert first.d_fire and first.d_uid == old.uid and first.d.data == 0xB5
    held = await grant_buffer_env.cycle(CycleIntent(d_ready=False))
    assert not held.d_fire and held.d_uid == old.uid and held.d.data == 0xF5

    await grant_buffer_env.reset()
    new = _task(182, source=0xB6)
    ingress = await grant_buffer_env.cycle(CycleIntent(task=new))
    assert ingress.ingress_accepted and ingress.ingress_uid == new.uid
    delivered = await grant_buffer_env.cycle(CycleIntent(d_ready=True))
    assert delivered.d_fire and delivered.d_uid == new.uid
    await grant_buffer_env.cycle(CycleIntent(ack=grant_buffer_env.grant_ack(new.uid)))
    await grant_buffer_env.finish(observe_cycles=3)
