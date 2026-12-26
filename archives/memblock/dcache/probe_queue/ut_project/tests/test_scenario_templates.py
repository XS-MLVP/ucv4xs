"""Real-DUT scenario tests for active ProbeQueue scenarios.

Each test below implements one active scenario from
docs/spec/verification/ProbeQueue.md using only the ProbeQueueEnv
transaction API.  Every test drives legal hardware transactions, compares
observed io_pipe_req handshake payloads against an independent expected
value derived from the offered inputs, and settles every accepted
obligation through the real response / evict-done / reset path before a
bounded env.finish().  Cycle-accurate continuous checking is performed by
the environment checker/model on the same-edge public snapshots.

The tests keep the declared inferred/open boundaries (OPEN-001..005):
no illegal probe is offered and no DUT internal state is read.
"""

import asyncio
from pathlib import Path

import pytest


def _expected_probe_pipe(*, slot, param, address, data):
    return {
        "local_evict": 0,
        "local_evict_tag": 0,
        "local_evict_clean_only": 0,
        "local_evict_way_en": 0,
        "probe_param": param,
        "probe_need_data": data & 1,
        "cmd": 0,
        "addr": address,
        "vaddr": (((data >> 1) & 0x3) << 12) | (address & 0xFFF),
        "id": slot & 0x7,
    }


def _expected_evict_pipe(*, kind, addr, vaddr, way_en, clean_only, probe_id):
    return {
        "local_evict": 1,
        "local_evict_tag": 1 if kind == "tag" else 0,
        "local_evict_clean_only": clean_only,
        "local_evict_way_en": way_en,
        "probe_param": 2,
        "probe_need_data": 1,
        "cmd": 0x10,
        "addr": (addr >> 6) << 6,
        "vaddr": (vaddr >> 6) << 6,
        "id": probe_id & 0x7,
    }


def _assert_pipe_fields(snapshot, expected, *, context):
    actual = snapshot.pipe_bits().as_dict()
    assert set(actual) == set(expected), f"{context}: field set mismatch"
    for field, exp in expected.items():
        assert actual[field] == exp, (
            f"{context}: io_pipe_req_bits_{field} expected {exp:#x} "
            f"actual {actual[field]:#x}"
        )


def _is_pipe_handshake(snapshot):
    return bool(
        snapshot is not None
        and not snapshot.reset
        and snapshot.pipe_valid
        and snapshot.pipe_ready
    )


async def _collect_pipe_handshakes(
    env, *, after_tick, count, max_cycles=40, context=""
):
    found = []
    seen_ticks = set()
    snapshot = env.latest_snapshot()
    if snapshot is not None and snapshot.tick > after_tick and _is_pipe_handshake(snapshot):
        found.append(snapshot)
        seen_ticks.add(snapshot.tick)
    cycles = 0
    while len(found) < count and cycles < max_cycles:
        await env.wait_cycles(1)
        cycles += 1
        snapshot = env.latest_snapshot()
        if (
            snapshot is not None
            and snapshot.tick > after_tick
            and snapshot.tick not in seen_ticks
            and _is_pipe_handshake(snapshot)
        ):
            found.append(snapshot)
            seen_ticks.add(snapshot.tick)
    assert len(found) == count, (
        f"{context}: expected {count} io_pipe_req handshakes within "
        f"{max_cycles} cycles after tick {after_tick}, observed "
        f"{len(found)} at ticks {[item.tick for item in found]}"
    )
    return found


async def _first_pipe_handshake(env, *, after_tick, context, max_cycles=16):
    handshakes = await _collect_pipe_handshakes(
        env,
        after_tick=after_tick,
        count=1,
        max_cycles=max_cycles,
        context=context,
    )
    return handshakes[0]


async def _wait_pipe_valid(env, *, expected_valid, max_cycles=8, context=""):
    snapshot = env.latest_snapshot()
    cycles = 0
    while cycles <= max_cycles:
        if snapshot is not None and snapshot.pipe_valid == expected_valid:
            return snapshot
        await env.wait_cycles(1)
        cycles += 1
        snapshot = env.latest_snapshot()
    raise AssertionError(
        f"{context}: pipe_valid did not reach {expected_valid} within "
        f"{max_cycles} cycles; latest tick {None if snapshot is None else snapshot.tick}"
    )


async def _start_level_and_wait(env, coro_factory, check, *, context, max_cycles=6):
    task = asyncio.create_task(coro_factory())
    for _ in range(4):
        await asyncio.sleep(0)
    for _ in range(max_cycles):
        snapshot = env.latest_snapshot()
        if snapshot is not None and check(snapshot):
            return task
        await env.wait_cycles(1)
    raise AssertionError(f"{context}: level condition not observed in time")


@pytest.mark.scenario("PQ-SCN-LRSC-BLOCK")
@pytest.mark.asyncio
async def test_lrsc_block_same_adjacent_other_and_evict(env):
    """PQ-REQ-004: [47:6] LRSC block, low-6 insensitivity and recovery."""

    # --- Phase 1: probe same block with different low 6 bits is blocked. ---
    await env.pipe_ready(0)
    lrsc_task = await _start_level_and_wait(
        env,
        lambda: env.set_lrsc(valid=1, block=0x115, cycles=20),
        lambda snap: snap.lrsc_valid == 1,
        context="probe same-block lrsc",
    )
    handle = await env.submit_probe(
        param=1, address=0x100, data=0b110, uid="lrsc-probe-same"
    )
    record = await handle.wait_accepted()
    assert record.accepted and record.slot == 0
    expected_same = _expected_probe_pipe(
        slot=0, param=1, address=0x100, data=0b110
    )
    while env.latest_snapshot().lrsc_valid == 1:
        await env.wait_cycles(1)
        snapshot = env.latest_snapshot()
        if snapshot.lrsc_valid == 1:
            assert snapshot.pipe_valid == 0, (
                "probe with matching [47:6] block must be suppressed while "
                "lrsc valid stays high"
            )
    await lrsc_task
    recovered = await _wait_pipe_valid(
        env, expected_valid=1, max_cycles=8, context="lrsc probe recovery"
    )
    _assert_pipe_fields(recovered, expected_same, context="lrsc blocked probe recovered")
    before_release = env.latest_snapshot().tick
    await env.pipe_ready(1)
    handshake = await _first_pipe_handshake(
        env, after_tick=before_release, context="lrsc blocked probe handshake"
    )
    _assert_pipe_fields(handshake, expected_same, context="lrsc blocked probe handshake")
    await env.respond(0, 0)
    status = await handle.wait_completed(timeout_cycles=10)
    assert status.completed and not status.outstanding

    # --- Phase 2: adjacent block is allowed while lrsc is active. --------
    lrsc_task = await _start_level_and_wait(
        env,
        lambda: env.set_lrsc(valid=1, block=0x140, cycles=20),
        lambda snap: snap.lrsc_valid == 1,
        context="probe adjacent-block lrsc",
    )
    adjacent = await env.submit_probe(
        param=2, address=0x100, data=0b011, uid="lrsc-probe-adjacent"
    )
    record = await adjacent.wait_accepted()
    assert record.accepted and record.slot == 0
    expected_adjacent = _expected_probe_pipe(
        slot=0, param=2, address=0x100, data=0b011
    )
    handshake = await _first_pipe_handshake(
        env,
        after_tick=record.accepted_tick - 1 if record.accepted_tick is not None else 0,
        context="lrsc adjacent allowed",
        max_cycles=10,
    )
    _assert_pipe_fields(handshake, expected_adjacent, context="lrsc adjacent allowed")
    await lrsc_task
    await env.respond(0, 0)
    status = await adjacent.wait_completed(timeout_cycles=10)
    assert status.completed and not status.outstanding

    # --- Phase 3: other non-adjacent block is allowed. -------------------
    lrsc_task = await _start_level_and_wait(
        env,
        lambda: env.set_lrsc(valid=1, block=0x1000, cycles=20),
        lambda snap: snap.lrsc_valid == 1,
        context="probe other-block lrsc",
    )
    other = await env.submit_probe(
        param=0, address=0x300, data=0b110, uid="lrsc-probe-other"
    )
    record = await other.wait_accepted()
    assert record.accepted and record.slot == 0
    expected_other = _expected_probe_pipe(
        slot=0, param=0, address=0x300, data=0b110
    )
    handshake = await _first_pipe_handshake(
        env,
        after_tick=record.accepted_tick - 1 if record.accepted_tick is not None else 0,
        context="lrsc other-block allowed",
        max_cycles=10,
    )
    _assert_pipe_fields(handshake, expected_other, context="lrsc other-block allowed")
    await lrsc_task
    await env.respond(0, 0)
    status = await other.wait_completed(timeout_cycles=10)
    assert status.completed and not status.outstanding

    # --- Phase 4: tag evict output-level block with same block/low 6 -----
    await env.pipe_ready(0)
    lrsc_task = await _start_level_and_wait(
        env,
        lambda: env.set_lrsc(valid=1, block=0x280, cycles=20),
        lambda snap: snap.lrsc_valid == 1,
        context="evict same-block lrsc",
    )
    tag = await env.submit_evict(
        "tag",
        addr=0x283,
        vaddr=0x303,
        way_en=0xF,
        clean_only=1,
        probe=0,
        probe_id=3,
        uid="lrsc-evict-tag",
    )
    tag_record = await tag.wait_accepted()
    assert tag_record.accepted
    expected_tag = _expected_evict_pipe(
        kind="tag",
        addr=0x283,
        vaddr=0x303,
        way_en=0xF,
        clean_only=1,
        probe_id=3,
    )
    while env.latest_snapshot().lrsc_valid == 1:
        await env.wait_cycles(1)
        assert env.latest_snapshot().pipe_valid == 0, (
            "evict whose aligned block matches lrsc must be suppressed at output"
        )
    await lrsc_task
    recovered = await _wait_pipe_valid(
        env, expected_valid=1, max_cycles=8, context="lrsc evict recovery"
    )
    _assert_pipe_fields(recovered, expected_tag, context="lrsc blocked evict recovered")
    before_release = env.latest_snapshot().tick
    await env.pipe_ready(1)
    handshake = await _first_pipe_handshake(
        env, after_tick=before_release, context="lrsc blocked evict handshake"
    )
    _assert_pipe_fields(handshake, expected_tag, context="lrsc blocked evict handshake")
    await env.evict_done(1)
    status = await tag.wait_completed(timeout_cycles=10)
    assert status.completed and not status.outstanding

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 4 and final.accepted == 4
    assert final.completed == 4 and final.cancelled == 0
    assert final.retried == 0
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.scenario("PQ-SCN-RESVSET-BLOCK")
@pytest.mark.asyncio
async def test_resvset_block_single_sustained_preload_and_backpressure(env):
    """PQ-REQ-005: update_resv_set next-cycle blocking and release recovery."""

    # --- Phase 1: single-cycle pulse with a pending selected request. ----
    await env.pipe_ready(0)
    p1 = await env.submit_probe(
        param=1, address=0x100, data=0b110, uid="resvset-single-probe"
    )
    rec1 = await p1.wait_accepted()
    assert rec1.accepted and rec1.slot == 0
    expected1 = _expected_probe_pipe(slot=0, param=1, address=0x100, data=0b110)
    await _wait_pipe_valid(env, expected_valid=1, context="resvset pending selected")
    await env.update_resv_set(1, cycles=1)
    snap = env.latest_snapshot()
    assert snap.update_resv_set == 1
    assert snap.pipe_valid == 1, "same-edge update must not block combinationally"
    await env.wait_cycles(1)
    snap = env.latest_snapshot()
    assert snap.update_resv_set == 0
    assert snap.pipe_valid == 0, "next cycle after update must suppress valid"
    await env.wait_cycles(1)
    snap = env.latest_snapshot()
    assert snap.pipe_valid == 1, "single-cycle update must release after one cycle"
    before_release = snap.tick
    await env.pipe_ready(1)
    handshake = await _first_pipe_handshake(
        env, after_tick=before_release, context="resvset single recovered"
    )
    _assert_pipe_fields(handshake, expected1, context="resvset single recovered")
    await env.respond(0, 0)
    status = await p1.wait_completed(timeout_cycles=10)
    assert status.completed

    # --- Phase 2: sustained update with empty selected buffer preload ----
    await env.pipe_ready(1)
    update_task = await _start_level_and_wait(
        env,
        lambda: env.update_resv_set(1, cycles=16),
        lambda snap: snap.update_resv_set == 1,
        context="resvset sustained empty buffer",
    )
    empty_snap = env.latest_snapshot()
    assert empty_snap.pipe_valid == 0
    p2 = await env.submit_probe(
        param=2, address=0x200, data=0b101, uid="resvset-sustained-probe"
    )
    rec2 = await p2.wait_accepted()
    assert rec2.accepted and rec2.slot == 0
    expected2 = _expected_probe_pipe(slot=0, param=2, address=0x200, data=0b101)
    async_after = env.latest_snapshot().tick
    while env.latest_snapshot().update_resv_set == 1:
        snap = env.latest_snapshot()
        assert snap.pipe_valid == 0, "sustained update must keep output suppressed"
        await env.wait_cycles(1)
    await update_task
    handshake = await _first_pipe_handshake(
        env, after_tick=async_after, context="resvset sustained recovered", max_cycles=12
    )
    _assert_pipe_fields(handshake, expected2, context="resvset sustained recovered")
    await env.respond(0, 0)
    status = await p2.wait_completed(timeout_cycles=10)
    assert status.completed

    # --- Phase 3: sustained update under backpressure, full buffer -------
    await env.pipe_ready(0)
    p3 = await env.submit_probe(
        param=0, address=0x400, data=0b010, uid="resvset-bp-first"
    )
    rec3 = await p3.wait_accepted()
    assert rec3.accepted and rec3.slot == 0
    p4 = await env.submit_probe(
        param=1, address=0x440, data=0b001, uid="resvset-bp-second"
    )
    rec4 = await p4.wait_accepted()
    assert rec4.accepted and rec4.slot == 1
    expected3 = _expected_probe_pipe(slot=0, param=0, address=0x400, data=0b010)
    expected4 = _expected_probe_pipe(slot=1, param=1, address=0x440, data=0b001)
    await _wait_pipe_valid(env, expected_valid=1, context="resvset bp pending")
    await env.update_resv_set(1, cycles=3)
    snap = env.latest_snapshot()
    assert snap.update_resv_set == 1 and snap.pipe_valid == 0
    await env.wait_cycles(1)
    snap = env.latest_snapshot()
    assert snap.update_resv_set == 0 and snap.pipe_valid == 0
    await env.wait_cycles(1)
    snap = env.latest_snapshot()
    assert snap.pipe_valid == 1
    _assert_pipe_fields(snap, expected3, context="resvset bp held first payload")
    before_release = snap.tick
    await env.pipe_ready(1)
    handshakes = await _collect_pipe_handshakes(
        env,
        after_tick=before_release,
        count=2,
        max_cycles=12,
        context="resvset bp release",
    )
    _assert_pipe_fields(handshakes[0], expected3, context="resvset bp first")
    _assert_pipe_fields(handshakes[1], expected4, context="resvset bp second")
    await env.respond(0, 0)
    await env.respond(1, 0)
    for handle in (p3, p4):
        status = await handle.wait_completed(timeout_cycles=10)
        assert status.completed

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 4 and final.accepted == 4
    assert final.completed == 4 and final.cancelled == 0
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.scenario("PQ-SCN-RESP-REPLAY")
@pytest.mark.asyncio
async def test_resp_replay_retry_ready_delays_and_repeats_resend(env):
    """PQ-REQ-006: replay=1, retry_ready suppression and field-preserving resend."""

    await env.pipe_ready(1)
    probe = await env.submit_probe(
        param=2, address=0x80, data=0b101, uid="replay-probe"
    )
    rec = await probe.wait_accepted()
    assert rec.accepted and rec.slot == 0
    expected_probe = _expected_probe_pipe(
        slot=0, param=2, address=0x80, data=0b101
    )
    after_accept = env.latest_snapshot().tick
    first = await _first_pipe_handshake(
        env, after_tick=after_accept, context="replay first request"
    )
    _assert_pipe_fields(first, expected_probe, context="replay first request")

    tag = await env.submit_evict(
        "tag",
        addr=0x183,
        vaddr=0x203,
        way_en=0xF,
        clean_only=1,
        probe=0,
        probe_id=5,
        uid="replay-tag",
    )
    tag_rec = await tag.wait_accepted()
    assert tag_rec.accepted
    tag_after = env.latest_snapshot().tick
    tag_handshake = await _first_pipe_handshake(
        env, after_tick=tag_after, context="replay tag evict"
    )
    _assert_pipe_fields(
        tag_handshake,
        _expected_evict_pipe(
            kind="tag",
            addr=0x183,
            vaddr=0x203,
            way_en=0xF,
            clean_only=1,
            probe_id=5,
        ),
        context="replay tag evict",
    )
    data = await env.submit_evict(
        "data",
        addr=0x203,
        vaddr=0x303,
        way_en=0x3,
        clean_only=0,
        probe=0,
        probe_id=6,
        uid="replay-data",
    )
    data_rec = await data.wait_accepted()
    assert data_rec.accepted
    data_after = env.latest_snapshot().tick
    data_handshake = await _first_pipe_handshake(
        env, after_tick=data_after, context="replay data evict"
    )
    _assert_pipe_fields(
        data_handshake,
        _expected_evict_pipe(
            kind="data",
            addr=0x203,
            vaddr=0x303,
            way_en=0x3,
            clean_only=0,
            probe_id=6,
        ),
        context="replay data evict",
    )
    assert not tag.completed and not data.completed

    await env.respond(0, 1)
    assert not probe.completed
    assert probe.retried == 1
    for _ in range(3):
        await env.wait_cycles(1)
        snap = env.latest_snapshot()
        assert not _is_pipe_handshake(snap), "retry_ready=0 must suppress resend"
        assert snap.pipe_valid == 0

    await env.evict_done(1)
    assert tag.completed
    await env.wait_cycles(1)
    snap = env.latest_snapshot()
    assert snap.pipe_valid == 0 and not probe.completed

    await env.evict_done(0)
    assert data.completed
    after_data_done = env.latest_snapshot().tick
    resend = await _first_pipe_handshake(
        env,
        after_tick=after_data_done,
        context="replay delayed resend",
        max_cycles=12,
    )
    _assert_pipe_fields(resend, expected_probe, context="replay delayed resend")
    assert probe.retried == 1 and not probe.completed

    after_second = env.latest_snapshot().tick
    await env.respond(0, 1)
    assert probe.retried == 2 and not probe.completed
    resend2 = await _first_pipe_handshake(
        env,
        after_tick=after_second,
        context="replay immediate resend",
        max_cycles=12,
    )
    _assert_pipe_fields(resend2, expected_probe, context="replay immediate resend")

    await env.respond(0, 0)
    status = await probe.wait_completed(timeout_cycles=10)
    assert status.completed and not status.outstanding
    assert status.retried == 2
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 3 and final.accepted == 3
    assert final.completed == 3 and final.retried == 2
    assert final.cancelled == 0
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.scenario("PQ-SCN-ARB-ORDER-HOLD")
@pytest.mark.asyncio
async def test_arb_rr_order_backpressure_hold_block_and_post_reset(env):
    """PQ-REQ-008: 10-way RR order, backpressure hold, block and post-reset start."""

    await env.pipe_ready(0)
    probe_handles = []
    probe_expected = {}
    for index in range(8):
        param = index % 3
        address = (index + 1) * 0x40
        data = (((index + 1) & 0x3) << 1) | (index & 1)
        handle = await env.submit_probe(
            param=param, address=address, data=data, uid=f"arb-probe-{index}"
        )
        record = await handle.wait_accepted()
        assert record.accepted and record.slot == index
        probe_handles.append(handle)
        probe_expected[index] = _expected_probe_pipe(
            slot=index, param=param, address=address, data=data
        )
    tag = await env.submit_evict(
        "tag",
        addr=0x703,
        vaddr=0x803,
        way_en=0xF,
        clean_only=1,
        probe=0,
        probe_id=2,
        uid="arb-tag",
    )
    assert (await tag.wait_accepted()).accepted
    data_evict = await env.submit_evict(
        "data",
        addr=0x983,
        vaddr=0xA03,
        way_en=0x3,
        clean_only=0,
        probe=0,
        probe_id=4,
        uid="arb-data",
    )
    assert (await data_evict.wait_accepted()).accepted
    expected_tag = _expected_evict_pipe(
        kind="tag", addr=0x703, vaddr=0x803, way_en=0xF, clean_only=1, probe_id=2
    )
    expected_data = _expected_evict_pipe(
        kind="data", addr=0x983, vaddr=0xA03, way_en=0x3, clean_only=0, probe_id=4
    )

    snap = await _wait_pipe_valid(env, expected_valid=1, context="arb stalled selected")
    _assert_pipe_fields(snap, probe_expected[0], context="arb stalled selected")
    await env.wait_cycles(1)
    snap2 = env.latest_snapshot()
    _assert_pipe_fields(snap2, probe_expected[0], context="arb hold stable")
    assert snap2.pipe_bits().as_dict() == snap.pipe_bits().as_dict()

    await env.update_resv_set(1, cycles=1)
    snap = env.latest_snapshot()
    assert snap.update_resv_set == 1 and snap.pipe_valid == 1
    await env.wait_cycles(1)
    snap = env.latest_snapshot()
    assert snap.update_resv_set == 0 and snap.pipe_valid == 0
    await env.wait_cycles(1)
    snap = env.latest_snapshot()
    assert snap.pipe_valid == 1
    _assert_pipe_fields(snap, probe_expected[0], context="arb resvset recovered")

    before_release = env.latest_snapshot().tick
    await env.pipe_ready(1)
    handshakes = await _collect_pipe_handshakes(
        env,
        after_tick=before_release,
        count=10,
        max_cycles=30,
        context="arb RR release",
    )
    order = []
    for handshake in handshakes:
        bits = handshake.pipe_bits()
        if bits.local_evict == 0:
            slot = bits.id & 0x7
            order.append(("probe", slot))
            _assert_pipe_fields(handshake, probe_expected[slot], context=f"arb probe {slot}")
        elif bits.local_evict_tag == 1:
            order.append(("evict", "tag"))
            _assert_pipe_fields(handshake, expected_tag, context="arb tag evict")
        else:
            order.append(("evict", "data"))
            _assert_pipe_fields(handshake, expected_data, context="arb data evict")
    expected_order = [("probe", i) for i in range(8)] + [
        ("evict", "tag"),
        ("evict", "data"),
    ]
    assert order == expected_order, f"RR order mismatch: {order}"
    for slot in range(8):
        await env.respond(slot, 0)
    await env.evict_done(1)
    await env.evict_done(0)
    for handle in probe_handles:
        assert (await handle.wait_completed(timeout_cycles=10)).completed
    assert (await tag.wait_completed(timeout_cycles=10)).completed
    assert (await data_evict.wait_completed(timeout_cycles=10)).completed
    assert env.ledger_status().settled

    await env.reset(cycles=3, release_settle=2)
    await env.pipe_ready(0)
    wave2 = []
    wave2_expected = {}
    for index in range(3):
        address = (index + 10) * 0x40
        handle = await env.submit_probe(
            param=index % 3,
            address=address,
            data=0b110,
            uid=f"arb-postreset-{index}",
        )
        record = await handle.wait_accepted()
        assert record.accepted and record.slot == index
        wave2.append(handle)
        wave2_expected[index] = _expected_probe_pipe(
            slot=index, param=index % 3, address=address, data=0b110
        )
    before_release2 = env.latest_snapshot().tick
    await env.pipe_ready(1)
    wave2_handshakes = await _collect_pipe_handshakes(
        env,
        after_tick=before_release2,
        count=3,
        max_cycles=20,
        context="arb post-reset order",
    )
    observed_ids = [item.pipe_bits().id & 0x7 for item in wave2_handshakes]
    assert set(observed_ids) == {0, 1, 2}
    remaining = [0, 1, 2]
    first_id = observed_ids[0]
    remaining.remove(first_id)
    predicted = [first_id]
    current = first_id
    while remaining:
        later = [item for item in remaining if item > current]
        nxt = min(later) if later else min(remaining)
        predicted.append(nxt)
        remaining.remove(nxt)
        current = nxt
    assert observed_ids == predicted, (
        f"post-reset RR sequence {observed_ids} differs from predicted {predicted}"
    )
    for handshake in wave2_handshakes:
        slot = handshake.pipe_bits().id & 0x7
        _assert_pipe_fields(handshake, wave2_expected[slot], context=f"arb postreset {slot}")
    for slot in range(3):
        await env.respond(slot, 0)
    for handle in wave2:
        assert (await handle.wait_completed(timeout_cycles=10)).completed

    await env.pipe_ready(0)
    lrsc_probe = await env.submit_probe(
        param=1, address=0x700, data=0b010, uid="arb-lrsc-probe"
    )
    lrsc_rec = await lrsc_probe.wait_accepted()
    assert lrsc_rec.accepted and lrsc_rec.slot == 0
    expected_lrsc = _expected_probe_pipe(
        slot=0, param=1, address=0x700, data=0b010
    )
    await _wait_pipe_valid(env, expected_valid=1, context="arb lrsc pending")
    await env.set_lrsc(valid=1, block=0x715, cycles=2)
    assert env.latest_snapshot().pipe_valid == 0
    snap = await _wait_pipe_valid(env, expected_valid=1, context="arb lrsc recovered")
    _assert_pipe_fields(snap, expected_lrsc, context="arb lrsc recovered")
    before_release3 = env.latest_snapshot().tick
    await env.pipe_ready(1)
    lrsc_handshake = await _first_pipe_handshake(
        env, after_tick=before_release3, context="arb lrsc handshake"
    )
    _assert_pipe_fields(lrsc_handshake, expected_lrsc, context="arb lrsc handshake")
    await env.respond(0, 0)
    assert (await lrsc_probe.wait_completed(timeout_cycles=10)).completed

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 14 and final.accepted == 14
    assert final.completed == 14 and final.cancelled == 0
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.scenario("PQ-SCN-PERF-EVENTS")
@pytest.mark.asyncio
async def test_perf_threshold_regions_latency_and_evict_exclusion(env):
    """PQ-REQ-009: probe-only occupancy regions, count=2, latency and exclusion."""

    def assert_region(snapshot, count, context):
        values = [snapshot.get(f"io_perf_{i}_value") for i in range(5)]
        assert all(value in (0, 1) for value in values), (
            f"{context}: io_perf outputs must be 1-bit zero-extended, got {values}"
        )
        expected = [0, 0, 0, 0, 0]
        if count <= 1:
            expected[1] = 1
        elif count == 2:
            pass
        elif count <= 4:
            expected[2] = 1
        elif count <= 6:
            expected[3] = 1
        else:
            expected[4] = 1
        assert values[1:] == expected[1:], (
            f"{context}: probe count {count} expected perf_1..4 {expected[1:]} "
            f"actual {values[1:]}"
        )

    await env.pipe_ready(1)
    await env.wait_cycles(4)
    assert_region(env.latest_snapshot(), 0, "perf baseline idle")

    await env.pipe_ready(0)
    evict_tag = await env.submit_evict(
        "tag",
        addr=0x103,
        vaddr=0x203,
        way_en=0xF,
        clean_only=1,
        probe=0,
        probe_id=1,
        uid="perf-evict-tag",
    )
    assert (await evict_tag.wait_accepted()).accepted
    evict_data = await env.submit_evict(
        "data",
        addr=0x143,
        vaddr=0x243,
        way_en=0x3,
        clean_only=0,
        probe=0,
        probe_id=2,
        uid="perf-evict-data",
    )
    assert (await evict_data.wait_accepted()).accepted
    await env.wait_cycles(4)
    assert_region(env.latest_snapshot(), 0, "perf evicts excluded")
    before_evict_release = env.latest_snapshot().tick
    await env.pipe_ready(1)
    evict_handshakes = await _collect_pipe_handshakes(
        env,
        after_tick=before_evict_release,
        count=2,
        max_cycles=16,
        context="perf evict release",
    )
    for handshake in evict_handshakes:
        assert handshake.pipe_bits().local_evict == 1
    await env.evict_done(1)
    await env.evict_done(0)
    assert (await evict_tag.wait_completed(timeout_cycles=10)).completed
    assert (await evict_data.wait_completed(timeout_cycles=10)).completed

    handles = {}
    for count in range(1, 9):
        address = (count + 20) * 0x40
        param = (count - 1) % 3
        data = (((count & 0x3) << 1) | (count & 1)) & 0x7
        handle = await env.submit_probe(
            param=param, address=address, data=data, uid=f"perf-fill-{count}"
        )
        record = await handle.wait_accepted()
        assert record.accepted and record.slot == count - 1
        handles[count - 1] = handle
        await env.wait_cycles(4)
        assert_region(env.latest_snapshot(), count, f"perf count {count}")

    for remaining in range(7, -1, -1):
        await env.respond(remaining, 0)
        await env.wait_cycles(4)
        assert_region(env.latest_snapshot(), remaining, f"perf release to {remaining}")
    for handle in handles.values():
        assert (await handle.wait_completed(timeout_cycles=10)).completed

    await env.wait_cycles(4)
    assert env.latest_snapshot().get("io_perf_0_value") == 0
    await env.pipe_ready(0)
    latency_probe = await env.submit_probe(
        param=0, address=0x900, data=0b110, uid="perf-latency-probe"
    )
    latency_rec = await latency_probe.wait_accepted()
    assert latency_rec.accepted and latency_rec.slot == 0
    await _wait_pipe_valid(env, expected_valid=1, context="perf latency pending")
    assert env.latest_snapshot().get("io_perf_0_value") == 0
    await env.pipe_ready(1)
    fire_snap = env.latest_snapshot()
    assert _is_pipe_handshake(fire_snap)
    assert fire_snap.get("io_perf_0_value") == 0, "fire edge must not show perf_0 yet"
    await env.wait_cycles(1)
    assert env.latest_snapshot().get("io_perf_0_value") == 0
    await env.wait_cycles(1)
    assert env.latest_snapshot().get("io_perf_0_value") == 1, (
        "perf_0 must pulse 2 cycles after fire"
    )
    await env.wait_cycles(1)
    assert env.latest_snapshot().get("io_perf_0_value") == 0
    await env.respond(0, 0)
    assert (await latency_probe.wait_completed(timeout_cycles=10)).completed

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 11 and final.accepted == 11
    assert final.completed == 11 and final.cancelled == 0
    assert final.outstanding == 0 and final.pending_offer == 0


async def _reset_observing(env, *, cycles, release_settle):
    task = asyncio.create_task(
        env.reset(cycles=cycles, release_settle=release_settle)
    )
    for _ in range(6):
        await asyncio.sleep(0)
    observed = []
    while not task.done():
        await env.wait_cycles(1)
        snapshot = env.latest_snapshot()
        if snapshot is not None:
            observed.append(snapshot)
    await task
    return observed


@pytest.mark.scenario("PQ-SCN-RESET")
@pytest.mark.asyncio
async def test_reset_no_inflight_inflight_and_selected(env):
    """PQ-REQ-010: async reset clears observable candidates and recovers ready."""

    # --- Phase 1: reset with no in-flight entries -------------------------
    observed = await _reset_observing(env, cycles=4, release_settle=2)
    assert observed, "reset observation window was empty"
    for snapshot in observed:
        if snapshot.reset == 1:
            assert snapshot.pipe_valid == 0, "reset must clear selected request valid"
            assert snapshot.mem_probe_ready == 1
            assert snapshot.tag_ready == 1 and snapshot.data_ready == 1
    latest = env.latest_snapshot()
    assert latest.reset == 0
    assert latest.mem_probe_ready == 1
    assert latest.tag_ready == 1 and latest.data_ready == 1
    assert latest.pipe_valid == 0

    await env.pipe_ready(1)
    probe = await env.submit_probe(
        param=1, address=0x100, data=0b110, uid="reset-after-probe"
    )
    probe_rec = await probe.wait_accepted()
    assert probe_rec.accepted and probe_rec.slot == 0
    expected_probe = _expected_probe_pipe(
        slot=0, param=1, address=0x100, data=0b110
    )
    after_probe = env.latest_snapshot().tick
    handshake = await _first_pipe_handshake(
        env, after_tick=after_probe, context="reset after-release probe"
    )
    _assert_pipe_fields(handshake, expected_probe, context="reset after-release probe")
    tag = await env.submit_evict(
        "tag",
        addr=0x203,
        vaddr=0x303,
        way_en=0xF,
        clean_only=1,
        probe=0,
        probe_id=3,
        uid="reset-after-tag",
    )
    tag_rec = await tag.wait_accepted()
    assert tag_rec.accepted
    tag_after = env.latest_snapshot().tick
    tag_handshake = await _first_pipe_handshake(
        env, after_tick=tag_after, context="reset after-release tag"
    )
    _assert_pipe_fields(
        tag_handshake,
        _expected_evict_pipe(
            kind="tag",
            addr=0x203,
            vaddr=0x303,
            way_en=0xF,
            clean_only=1,
            probe_id=3,
        ),
        context="reset after-release tag",
    )
    await env.respond(0, 0)
    await env.evict_done(1)
    assert (await probe.wait_completed(timeout_cycles=10)).completed
    assert (await tag.wait_completed(timeout_cycles=10)).completed

    # --- Phase 2: reset with accepted evict entries but no selected req ---
    await env.pipe_ready(0)
    tag2 = await env.submit_evict(
        "tag",
        addr=0x303,
        vaddr=0x403,
        way_en=0x3,
        clean_only=0,
        probe=0,
        probe_id=1,
        uid="reset-inflight-tag",
    )
    data2 = await env.submit_evict(
        "data",
        addr=0x383,
        vaddr=0x483,
        way_en=0x3,
        clean_only=0,
        probe=0,
        probe_id=2,
        uid="reset-inflight-data",
    )
    await asyncio.gather(tag2.wait_accepted(), data2.wait_accepted())
    assert tag2.accepted and data2.accepted
    observed = await _reset_observing(env, cycles=4, release_settle=2)
    for snapshot in observed:
        if snapshot.reset == 1:
            assert snapshot.pipe_valid == 0
    assert tag2.cancelled and data2.cancelled
    assert not tag2.completed and not data2.completed
    latest = env.latest_snapshot()
    assert latest.reset == 0 and latest.pipe_valid == 0
    assert latest.mem_probe_ready == 1
    assert latest.tag_ready == 1 and latest.data_ready == 1

    # --- Phase 3: reset with an accepted/selected probe request -----------
    await env.pipe_ready(0)
    probe3 = await env.submit_probe(
        param=2, address=0x500, data=0b101, uid="reset-selected-probe"
    )
    rec3 = await probe3.wait_accepted()
    assert rec3.accepted and rec3.slot == 0
    await _wait_pipe_valid(env, expected_valid=1, context="reset selected pending")
    observed = await _reset_observing(env, cycles=4, release_settle=2)
    for snapshot in observed:
        if snapshot.reset == 1:
            assert snapshot.pipe_valid == 0, "selected request valid must clear in reset"
            assert snapshot.mem_probe_ready == 1
            assert snapshot.tag_ready == 1 and snapshot.data_ready == 1
    assert probe3.cancelled and not probe3.completed
    latest = env.latest_snapshot()
    assert latest.reset == 0 and latest.pipe_valid == 0

    await env.pipe_ready(1)
    after_reset = await env.submit_probe(
        param=0, address=0x600, data=0b010, uid="reset-post-probe"
    )
    rec4 = await after_reset.wait_accepted()
    assert rec4.accepted and rec4.slot == 0
    expected4 = _expected_probe_pipe(slot=0, param=0, address=0x600, data=0b010)
    after_reset_tick = env.latest_snapshot().tick
    handshake = await _first_pipe_handshake(
        env, after_tick=after_reset_tick, context="reset post-release new probe"
    )
    _assert_pipe_fields(handshake, expected4, context="reset post-release new probe")
    await env.respond(0, 0)
    assert (await after_reset.wait_completed(timeout_cycles=10)).completed

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 6 and final.accepted == 6
    assert final.completed == 3 and final.cancelled == 3
    assert final.retried == 0
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.scenario("PQ-SCN-LEGAL-DOMAIN")
@pytest.mark.asyncio
async def test_legal_domain_static_assert_clip_and_legal_full_width(env):
    """PQ-REQ-011: static assertion clipping plus legal-domain dynamic behavior."""

    from env.bundle import PORTS

    root = Path(__file__).resolve().parents[2]
    scala_lines = (root / "ProbeQueue" / "Probe.scala").read_text(
        encoding="utf-8"
    ).splitlines()
    assertion_region = "\n".join(scala_lines[307:315])
    assert "assert" in assertion_region
    assert "probe_conflict" in assertion_region
    assert "opcode" in assertion_region

    rtl_text = (root / "ProbeQueue" / "ProbeQueue.sv").read_text(encoding="utf-8")
    assert "assert (" not in rtl_text
    assert "probe_conflict" not in rtl_text
    assert "io_mem_probe_bits_param" in rtl_text
    assert "io_mem_probe_bits_address" in rtl_text
    assert "io_mem_probe_bits_data" in rtl_text

    port_names = set(PORTS)
    assert "io_mem_probe_bits_param" in port_names
    assert "io_mem_probe_bits_address" in port_names
    assert "io_mem_probe_bits_data" in port_names
    for forbidden in ("source", "opcode", "error", "reject", "conflict"):
        assert not any(forbidden in name for name in port_names), (
            f"unexpected reject/error port containing {forbidden!r}"
        )

    await env.pipe_ready(1)
    address = 0x123456789ABC
    data = (1 << 255) | 0b110
    probe = await env.submit_probe(
        param=2, address=address, data=data, uid="legal-domain-probe"
    )
    rec = await probe.wait_accepted()
    assert rec.accepted and rec.slot == 0
    expected_probe = _expected_probe_pipe(
        slot=0, param=2, address=address, data=data
    )
    assert expected_probe["vaddr"] == (3 << 12) | (address & 0xFFF)
    assert (expected_probe["vaddr"] >> 14) == 0
    after_accept = env.latest_snapshot().tick
    handshake = await _first_pipe_handshake(
        env, after_tick=after_accept, context="legal-domain probe"
    )
    _assert_pipe_fields(handshake, expected_probe, context="legal-domain probe")
    await env.respond(0, 0)
    assert (await probe.wait_completed(timeout_cycles=10)).completed

    tag = await env.submit_evict(
        "tag",
        addr=(1 << 48) - 1,
        vaddr=(1 << 50) - 1,
        way_en=0xF,
        clean_only=1,
        probe=0,
        probe_id=7,
        uid="legal-domain-tag",
    )
    tag_rec = await tag.wait_accepted()
    assert tag_rec.accepted
    tag_expected = _expected_evict_pipe(
        kind="tag",
        addr=(1 << 48) - 1,
        vaddr=(1 << 50) - 1,
        way_en=0xF,
        clean_only=1,
        probe_id=7,
    )
    tag_tick = env.latest_snapshot().tick
    tag_handshake = await _first_pipe_handshake(
        env, after_tick=tag_tick, context="legal-domain tag evict"
    )
    _assert_pipe_fields(tag_handshake, tag_expected, context="legal-domain tag evict")
    await env.evict_done(1)
    assert (await tag.wait_completed(timeout_cycles=10)).completed

    data_evict = await env.submit_evict(
        "data",
        addr=0x543,
        vaddr=0x643,
        way_en=0x5,
        clean_only=0,
        probe=0,
        probe_id=4,
        uid="legal-domain-data",
    )
    data_rec = await data_evict.wait_accepted()
    assert data_rec.accepted
    data_expected = _expected_evict_pipe(
        kind="data", addr=0x543, vaddr=0x643, way_en=0x5, clean_only=0, probe_id=4
    )
    data_tick = env.latest_snapshot().tick
    data_handshake = await _first_pipe_handshake(
        env, after_tick=data_tick, context="legal-domain data evict"
    )
    _assert_pipe_fields(data_handshake, data_expected, context="legal-domain data evict")
    await env.evict_done(0)
    assert (await data_evict.wait_completed(timeout_cycles=10)).completed

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 3 and final.accepted == 3
    assert final.completed == 3 and final.cancelled == 0
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.scenario("PQ-SCN-ARB-ORDER-HOLD")
@pytest.mark.asyncio
async def test_arb_concurrent_lrsc_and_update_resv_set_block(env):
    """PQ-REQ-004/005/008: concurrent LRSC match and update_resv_set blocking."""

    await env.pipe_ready(0)
    probe = await env.submit_probe(
        param=1, address=0x700, data=0b110, uid="arb-both-probe"
    )
    record = await probe.wait_accepted()
    assert record.accepted and record.slot == 0
    expected = _expected_probe_pipe(
        slot=0, param=1, address=0x700, data=0b110
    )
    await _wait_pipe_valid(env, expected_valid=1, context="arb both pending")

    # Assert a matching LRSC block and update_resv_set on the same edge so the
    # registered resvsetProbeBlock cause carries both sources.
    await asyncio.gather(
        env.update_resv_set(1, cycles=1),
        env.set_lrsc(valid=1, block=0x73F, cycles=1),
    )
    await env.wait_cycles(1)
    snap = env.latest_snapshot()
    assert snap.pipe_valid == 0, (
        "concurrent LRSC+update_resv_set must suppress selected output next cycle"
    )
    await env.wait_cycles(1)
    snap = env.latest_snapshot()
    assert snap.pipe_valid == 1, "block must release when both sources withdraw"
    _assert_pipe_fields(snap, expected, context="arb both recovered payload")

    before_release = snap.tick
    await env.pipe_ready(1)
    handshake = await _first_pipe_handshake(
        env, after_tick=before_release, context="arb both recovered handshake"
    )
    _assert_pipe_fields(handshake, expected, context="arb both recovered handshake")
    await env.respond(0, 0)
    status = await probe.wait_completed(timeout_cycles=10)
    assert status.completed and not status.outstanding

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 1 and final.accepted == 1
    assert final.completed == 1 and final.cancelled == 0
    assert final.retried == 0
    assert final.outstanding == 0 and final.pending_offer == 0
