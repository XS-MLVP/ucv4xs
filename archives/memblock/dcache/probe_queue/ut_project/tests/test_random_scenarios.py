"""Constrained-random real-DUT scenarios for ProbeQueue (@pytest.mark.random).

Each random test drives the native ProbeQueue only through ProbeQueueEnv's
transaction API and public same-edge snapshots.  Stimulus randomization is
seeded from the requested run seed (pytest option toffee_ut_seed) so targeted
and full runs with the same seed reproduce the same legal input history.
Independent expected values come from the offered input snapshot and the
declared contract formulas; every accepted obligation is settled through the
real response / evict-done path before a bounded env.finish().

Random is used only where it adds input, history or combination space; the
simple exhaustible or out-of-domain scenarios are recorded as not-applicable
in docs/reviews/ProbeQueue-stage-evidence.md.
"""

import asyncio
import random

import pytest


def _rng_for(request, salt):
    seed = int(request.config.getoption("toffee_ut_seed"))
    return random.Random(seed ^ salt)


def _expected_probe_pipe(*, slot, param, address, data):
    """Independent probe request expectation from the offered input fields."""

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
    """Independent tag/data evict request expectation from the input fields."""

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
    if (
        snapshot is not None
        and snapshot.tick > after_tick
        and _is_pipe_handshake(snapshot)
    ):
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


def _assert_perf_region(snapshot, count, *, context):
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


def _unique_block_address(rng, used_blocks):
    while True:
        address = rng.getrandbits(48)
        block = address >> 6
        if block not in used_blocks:
            used_blocks.add(block)
            return address


@pytest.mark.random
@pytest.mark.scenario("PQ-SCN-PROBE-VADDR")
@pytest.mark.scenario("PQ-SCN-EVICT-REQ")
@pytest.mark.asyncio
async def test_random_probe_and_evict_field_space(env, request):
    """Random full-width legal probe/evict fields vs independent field model."""

    rng = _rng_for(request, 0xF13D5)
    await env.pipe_ready(1)

    for index in range(10):
        param = rng.randrange(3)
        address = rng.getrandbits(48)
        data = rng.getrandbits(256)
        if index < 4:
            # Guarantee each data[2:1] alias value appears in the random batch.
            data = (data & ~0x6) | (index << 1)
        handle = await env.submit_probe(
            param=param, address=address, data=data, uid=f"rnd-field-probe-{index}"
        )
        record = await handle.wait_accepted()
        assert record.accepted and record.slot == 0
        expected = _expected_probe_pipe(
            slot=0, param=param, address=address, data=data
        )
        assert expected["vaddr"] == (((data >> 1) & 0x3) << 12) | (address & 0xFFF)
        after_accept = env.latest_snapshot().tick
        handshake = await _first_pipe_handshake(
            env,
            after_tick=after_accept,
            context=f"random probe field {index}",
        )
        _assert_pipe_fields(handshake, expected, context=f"random probe field {index}")
        bits = handshake.pipe_bits()
        assert (bits.vaddr >> 14) == 0, "probe vaddr high 36 bits must be zero"
        await env.respond(0, 0)
        assert (await handle.wait_completed(timeout_cycles=10)).completed

    for index in range(8):
        kind = "tag" if index % 2 == 0 else "data"
        addr = rng.getrandbits(48)
        vaddr = rng.getrandbits(50)
        if index < 4:
            addr = (addr & ~0x3F) | rng.randrange(1, 64)
            vaddr = (vaddr & ~0x3F) | rng.randrange(1, 64)
        else:
            addr = addr & ~0x3F
            vaddr = vaddr & ~0x3F
        way_en = rng.randrange(16)
        clean_only = rng.randrange(2)
        probe_id = rng.randrange(8)
        handle = await env.submit_evict(
            kind,
            addr=addr,
            vaddr=vaddr,
            way_en=way_en,
            clean_only=clean_only,
            probe=0,
            probe_id=probe_id,
            uid=f"rnd-field-evict-{index}",
        )
        record = await handle.wait_accepted()
        assert record.accepted
        expected = _expected_evict_pipe(
            kind=kind,
            addr=addr,
            vaddr=vaddr,
            way_en=way_en,
            clean_only=clean_only,
            probe_id=probe_id,
        )
        after_accept = env.latest_snapshot().tick
        handshake = await _first_pipe_handshake(
            env,
            after_tick=after_accept,
            context=f"random evict field {index}",
        )
        _assert_pipe_fields(handshake, expected, context=f"random evict field {index}")
        bits = handshake.pipe_bits()
        assert (bits.addr & 0x3F) == 0 and (bits.vaddr & 0x3F) == 0
        await env.evict_done(1 if kind == "tag" else 0)
        assert (await handle.wait_completed(timeout_cycles=10)).completed

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 18 and final.accepted == 18
    assert final.completed == 18 and final.cancelled == 0
    assert final.retried == 0
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.random
@pytest.mark.scenario("PQ-SCN-ARB-ORDER-HOLD")
@pytest.mark.scenario("PQ-SCN-RESP-COMPLETE")
@pytest.mark.scenario("PQ-SCN-PERF-EVENTS")
@pytest.mark.asyncio
async def test_random_concurrent_arb_backpressure_occupancy_and_responses(env, request):
    """Random concurrent sources, backpressure, response order and occupancy."""

    rng = _rng_for(request, 0xA5BC0DE)
    await env.pipe_ready(0)

    # Early response before any entry waits must have no effect.
    await env.respond(rng.randrange(8), rng.randrange(2))
    early_snapshot = env.latest_snapshot()
    assert early_snapshot.pipe_valid == 0
    assert env.ledger_status().offered == 0

    n_probes = rng.randint(2, 8)
    used_blocks = set()
    probes = {}
    for index in range(n_probes):
        address = _unique_block_address(rng, used_blocks)
        param = rng.randrange(3)
        data = rng.getrandbits(256)
        handle = await env.submit_probe(
            param=param,
            address=address,
            data=data,
            uid=f"rnd-arb-probe-{index}",
        )
        record = await handle.wait_accepted()
        assert record.accepted and record.slot == index
        probes[index] = (
            handle,
            _expected_probe_pipe(slot=index, param=param, address=address, data=data),
        )

    evict_handles = {}
    evict_expected = {}
    for kind in ("tag", "data"):
        addr = rng.getrandbits(48)
        vaddr = rng.getrandbits(50)
        way_en = rng.randrange(16)
        clean_only = rng.randrange(2)
        probe_id = rng.randrange(8)
        handle = await env.submit_evict(
            kind,
            addr=addr,
            vaddr=vaddr,
            way_en=way_en,
            clean_only=clean_only,
            probe=0,
            probe_id=probe_id,
            uid=f"rnd-arb-{kind}",
        )
        record = await handle.wait_accepted()
        assert record.accepted
        evict_handles[kind] = handle
        evict_expected[kind] = _expected_evict_pipe(
            kind=kind,
            addr=addr,
            vaddr=vaddr,
            way_en=way_en,
            clean_only=clean_only,
            probe_id=probe_id,
        )

    await env.wait_cycles(4)
    snapshot = env.latest_snapshot()
    assert snapshot.pipe_valid == 1
    assert snapshot.get("io_perf_0_value") == 0
    _assert_perf_region(
        snapshot,
        n_probes,
        context=f"random occupancy {n_probes} with evicts excluded",
    )

    expected_total = n_probes + 2
    seen = set()
    last_tick = env.latest_snapshot().tick
    rounds = 0
    while len(seen) < expected_total and rounds < 240:
        rounds += 1
        ready_value = 1 if rng.random() < 0.65 else 0
        await env.pipe_ready(ready_value, cycles=1)
        snapshot = env.latest_snapshot()
        if snapshot is None or snapshot.tick <= last_tick:
            continue
        last_tick = snapshot.tick
        if not _is_pipe_handshake(snapshot):
            continue
        bits = snapshot.pipe_bits()
        if bits.local_evict == 0:
            slot = bits.id & 0x7
            assert slot in probes, f"unexpected probe slot {slot}"
            assert ("probe", slot) not in seen, (
                f"duplicate probe handshake for slot {slot}"
            )
            _assert_pipe_fields(
                snapshot, probes[slot][1], context=f"random arb probe {slot}"
            )
            seen.add(("probe", slot))
        elif bits.local_evict_tag == 1:
            assert ("evict", "tag") not in seen, "duplicate tag evict handshake"
            _assert_pipe_fields(
                snapshot, evict_expected["tag"], context="random arb tag evict"
            )
            seen.add(("evict", "tag"))
        else:
            assert ("evict", "data") not in seen, "duplicate data evict handshake"
            _assert_pipe_fields(
                snapshot, evict_expected["data"], context="random arb data evict"
            )
            seen.add(("evict", "data"))
    assert len(seen) == expected_total, (
        f"random arb saw {len(seen)} of {expected_total} handshakes "
        f"after {rounds} backpressure rounds"
    )

    response_order = list(range(n_probes))
    rng.shuffle(response_order)
    remaining = n_probes
    for slot in response_order:
        if n_probes < 8 and rng.random() < 0.5:
            await env.respond(rng.randrange(n_probes, 8), rng.choice([0, 1]))
            assert not probes[slot][0].completed
        await env.respond(slot, 0)
        assert (await probes[slot][0].wait_completed(timeout_cycles=10)).completed
        remaining -= 1
        await env.wait_cycles(4)
        snapshot = env.latest_snapshot()
        assert snapshot.get("io_perf_0_value") == 0
        _assert_perf_region(
            snapshot,
            remaining,
            context=f"random perf after release to {remaining}",
        )
        if rng.random() < 0.5:
            await env.respond(slot, 0)
            await env.wait_cycles(1)
            assert env.latest_snapshot().pipe_valid == 0

    evict_order = ["tag", "data"]
    rng.shuffle(evict_order)
    for kind in evict_order:
        await env.evict_done(1 if kind == "tag" else 0)
        assert (await evict_handles[kind].wait_completed(timeout_cycles=10)).completed
    await env.wait_cycles(4)
    _assert_perf_region(env.latest_snapshot(), 0, context="random perf after all releases")

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == expected_total and final.accepted == expected_total
    assert final.completed == expected_total and final.cancelled == 0
    assert final.retried == 0
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.random
@pytest.mark.scenario("PQ-SCN-RESVSET-BLOCK")
@pytest.mark.scenario("PQ-SCN-LRSC-BLOCK")
@pytest.mark.asyncio
async def test_random_block_timing_and_recovery(env, request):
    """Random update_resv_set / LRSC block durations, blocks and recovery."""

    rng = _rng_for(request, 0x0B10C)
    for iteration in range(3):
        await env.pipe_ready(0)
        param = rng.randrange(3)
        address = rng.getrandbits(48)
        data = rng.getrandbits(256)
        handle = await env.submit_probe(
            param=param,
            address=address,
            data=data,
            uid=f"rnd-block-probe-{iteration}",
        )
        record = await handle.wait_accepted()
        assert record.accepted and record.slot == 0
        expected = _expected_probe_pipe(
            slot=0, param=param, address=address, data=data
        )
        snapshot = await _wait_pipe_valid(
            env, expected_valid=1, context=f"random block pending {iteration}"
        )
        _assert_pipe_fields(
            snapshot, expected, context=f"random block pending {iteration}"
        )

        mode = rng.choice(["resvset", "lrsc_same", "lrsc_other"])
        cycles = rng.randint(1, 3)
        if mode == "resvset":
            await env.update_resv_set(1, cycles=cycles)
            snapshot = env.latest_snapshot()
            assert snapshot.update_resv_set == 1
            if cycles >= 2:
                assert snapshot.pipe_valid == 0
            await env.wait_cycles(1)
            snapshot = env.latest_snapshot()
            assert snapshot.update_resv_set == 0 and snapshot.pipe_valid == 0, (
                f"iteration {iteration}: update_resv_set must block the next cycle"
            )
            await env.wait_cycles(1)
            snapshot = env.latest_snapshot()
            assert snapshot.pipe_valid == 1
            _assert_pipe_fields(
                snapshot, expected, context=f"random resvset recovery {iteration}"
            )
        elif mode == "lrsc_same":
            block = (address & ~0x3F) | rng.randrange(64)
            await env.set_lrsc(valid=1, block=block, cycles=cycles)
            snapshot = env.latest_snapshot()
            assert snapshot.lrsc_valid == 1
            if cycles >= 2:
                assert snapshot.pipe_valid == 0
            await env.wait_cycles(1)
            snapshot = env.latest_snapshot()
            assert snapshot.lrsc_valid == 0 and snapshot.pipe_valid == 0, (
                f"iteration {iteration}: matching lrsc must block the next cycle"
            )
            await env.wait_cycles(1)
            snapshot = env.latest_snapshot()
            assert snapshot.pipe_valid == 1
            _assert_pipe_fields(
                snapshot, expected, context=f"random lrsc recovery {iteration}"
            )
        else:
            other_block = ((address >> 6) ^ rng.randrange(1, 1 << 20)) << 6
            other_block |= rng.randrange(64)
            await env.set_lrsc(valid=1, block=other_block, cycles=cycles)
            snapshot = env.latest_snapshot()
            assert snapshot.lrsc_valid == 1 and snapshot.pipe_valid == 1
            _assert_pipe_fields(
                snapshot,
                expected,
                context=f"random non-matching lrsc hold {iteration}",
            )
            while env.latest_snapshot().lrsc_valid == 1:
                await env.wait_cycles(1)
            snapshot = env.latest_snapshot()
            assert snapshot.pipe_valid == 1
            _assert_pipe_fields(
                snapshot,
                expected,
                context=f"random non-matching lrsc after {iteration}",
            )

        before_release = env.latest_snapshot().tick
        await env.pipe_ready(1)
        handshake = await _first_pipe_handshake(
            env,
            after_tick=before_release,
            context=f"random block handshake {iteration}",
        )
        _assert_pipe_fields(
            handshake, expected, context=f"random block handshake {iteration}"
        )
        await env.respond(0, 0)
        assert (await handle.wait_completed(timeout_cycles=10)).completed

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 3 and final.accepted == 3
    assert final.completed == 3 and final.cancelled == 0
    assert final.retried == 0
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.random
@pytest.mark.scenario("PQ-SCN-RESP-REPLAY")
@pytest.mark.asyncio
async def test_random_replay_count_and_retry_ready_delay(env, request):
    """Random replay count and retry_ready suppression intervals."""

    rng = _rng_for(request, 0x5E7A7)
    await env.pipe_ready(1)
    param = rng.randrange(3)
    address = rng.getrandbits(48)
    data = rng.getrandbits(256)
    probe = await env.submit_probe(
        param=param, address=address, data=data, uid="rnd-replay-probe"
    )
    record = await probe.wait_accepted()
    assert record.accepted and record.slot == 0
    expected = _expected_probe_pipe(slot=0, param=param, address=address, data=data)
    after_accept = env.latest_snapshot().tick
    first = await _first_pipe_handshake(
        env, after_tick=after_accept, context="random replay first request"
    )
    _assert_pipe_fields(first, expected, context="random replay first request")

    n_replays = rng.randint(1, 3)
    evict_count = 0
    retried = 0
    for rep in range(n_replays):
        if rng.random() < 0.7:
            kind = rng.choice(["tag", "data"])
            ev_addr = rng.getrandbits(48)
            ev_vaddr = rng.getrandbits(50)
            way_en = rng.randrange(16)
            clean_only = rng.randrange(2)
            probe_id = rng.randrange(8)
            ev = await env.submit_evict(
                kind,
                addr=ev_addr,
                vaddr=ev_vaddr,
                way_en=way_en,
                clean_only=clean_only,
                probe=0,
                probe_id=probe_id,
                uid=f"rnd-replay-evict-{rep}",
            )
            assert (await ev.wait_accepted()).accepted
            evict_count += 1
            ev_tick = env.latest_snapshot().tick
            ev_handshake = await _first_pipe_handshake(
                env, after_tick=ev_tick, context=f"random replay evict {rep}"
            )
            _assert_pipe_fields(
                ev_handshake,
                _expected_evict_pipe(
                    kind=kind,
                    addr=ev_addr,
                    vaddr=ev_vaddr,
                    way_en=way_en,
                    clean_only=clean_only,
                    probe_id=probe_id,
                ),
                context=f"random replay evict {rep}",
            )
            await env.respond(0, 1)
            retried += 1
            assert probe.retried == retried and not probe.completed
            hold = rng.randint(1, 3)
            for _ in range(hold):
                await env.wait_cycles(1)
                snapshot = env.latest_snapshot()
                assert snapshot.pipe_valid == 0, (
                    f"retry_ready=0 must suppress resend in replay {rep}"
                )
                assert not _is_pipe_handshake(snapshot)
            await env.evict_done(1 if kind == "tag" else 0)
            assert (await ev.wait_completed(timeout_cycles=10)).completed
            after_release = env.latest_snapshot().tick
            resend = await _first_pipe_handshake(
                env,
                after_tick=after_release,
                context=f"random replay delayed resend {rep}",
                max_cycles=16,
            )
            _assert_pipe_fields(
                resend, expected, context=f"random replay delayed resend {rep}"
            )
        else:
            after_resp = env.latest_snapshot().tick
            await env.respond(0, 1)
            retried += 1
            assert probe.retried == retried and not probe.completed
            resend = await _first_pipe_handshake(
                env,
                after_tick=after_resp,
                context=f"random replay immediate resend {rep}",
                max_cycles=12,
            )
            _assert_pipe_fields(
                resend, expected, context=f"random replay immediate resend {rep}"
            )
        assert probe.retried == retried and not probe.completed

    await env.respond(0, 0)
    status = await probe.wait_completed(timeout_cycles=10)
    assert status.completed and status.retried == n_replays
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 1 + evict_count and final.accepted == 1 + evict_count
    assert final.completed == 1 + evict_count and final.cancelled == 0
    assert final.retried == n_replays
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.random
@pytest.mark.scenario("PQ-SCN-EVICT-DONE")
@pytest.mark.asyncio
async def test_random_evict_done_merge_priority_and_forced_replay(env, request):
    """Random evict fields/probe ids, done merge priority and forced replays."""

    rng = _rng_for(request, 0xE71C7)
    await env.pipe_ready(1)
    expected_probes = 0
    expected_evicts = 0
    expected_retried = 0

    # Phase 1: one probe=0 and one probe=1 evict; probe=1 done_resp merges
    # after an external probe_resp and forces replay=1 on a waiting probe.
    for iteration in range(2):
        probes = {}
        used_blocks = set()
        for slot in range(3):
            address = _unique_block_address(rng, used_blocks)
            param = rng.randrange(3)
            data = rng.getrandbits(256)
            handle = await env.submit_probe(
                param=param,
                address=address,
                data=data,
                uid=f"rnd-evict-p1-{iteration}-probe-{slot}",
            )
            record = await handle.wait_accepted()
            assert record.accepted and record.slot == slot
            expected = _expected_probe_pipe(
                slot=slot, param=param, address=address, data=data
            )
            after_accept = env.latest_snapshot().tick
            handshake = await _first_pipe_handshake(
                env,
                after_tick=after_accept,
                context=f"random evict p1 {iteration} probe {slot}",
            )
            _assert_pipe_fields(
                handshake,
                expected,
                context=f"random evict p1 {iteration} probe {slot}",
            )
            probes[slot] = (handle, expected)
            expected_probes += 1

        tag_probe = rng.randrange(2)
        data_probe = 1 - tag_probe
        evicts = {}
        for kind, probe_bit in (("tag", tag_probe), ("data", data_probe)):
            addr = rng.getrandbits(48)
            vaddr = rng.getrandbits(50)
            way_en = rng.randrange(16)
            clean_only = rng.randrange(2)
            probe_id = rng.randrange(3)
            handle = await env.submit_evict(
                kind,
                addr=addr,
                vaddr=vaddr,
                way_en=way_en,
                clean_only=clean_only,
                probe=probe_bit,
                probe_id=probe_id,
                uid=f"rnd-evict-p1-{iteration}-{kind}",
            )
            record = await handle.wait_accepted()
            assert record.accepted
            expected = _expected_evict_pipe(
                kind=kind,
                addr=addr,
                vaddr=vaddr,
                way_en=way_en,
                clean_only=clean_only,
                probe_id=probe_id,
            )
            after_accept = env.latest_snapshot().tick
            handshake = await _first_pipe_handshake(
                env,
                after_tick=after_accept,
                context=f"random evict p1 {iteration} {kind}",
            )
            _assert_pipe_fields(
                handshake,
                expected,
                context=f"random evict p1 {iteration} {kind}",
            )
            evicts[kind] = (handle, expected, probe_bit, probe_id)
            expected_evicts += 1

        zero_kind = "tag" if tag_probe == 0 else "data"
        one_kind = "data" if zero_kind == "tag" else "tag"
        await env.evict_done(1 if zero_kind == "tag" else 0)
        assert (await evicts[zero_kind][0].wait_completed(timeout_cycles=10)).completed
        assert not evicts[one_kind][0].completed

        one_probe_id = evicts[one_kind][3]
        ext_slot = rng.choice([s for s in probes if s != one_probe_id])
        one_bits = 1 if one_kind == "tag" else 0
        await asyncio.gather(env.evict_done(one_bits), env.respond(ext_slot, 0))
        assert probes[ext_slot][0].completed
        assert not evicts[one_kind][0].completed
        await env.wait_cycles(1)
        assert evicts[one_kind][0].completed
        assert probes[one_probe_id][0].retried == 1
        assert not probes[one_probe_id][0].completed
        expected_retried += 1
        after_merge = env.latest_snapshot().tick
        resend = await _first_pipe_handshake(
            env,
            after_tick=after_merge,
            context=f"random evict p1 {iteration} forced replay resend",
            max_cycles=16,
        )
        _assert_pipe_fields(
            resend,
            probes[one_probe_id][1],
            context=f"random evict p1 {iteration} forced replay resend",
        )

        for slot in rng.sample(list(probes), len(probes)):
            if not probes[slot][0].completed:
                await env.respond(slot, 0)
                assert (await probes[slot][0].wait_completed(timeout_cycles=10)).completed

    # Phase 2: both evicts use probe=1; an external probe_resp suppresses the
    # tag merge while data done arrives; tag then wins priority over data.
    probes = {}
    used_blocks = set()
    for slot in range(4):
        address = _unique_block_address(rng, used_blocks)
        param = rng.randrange(3)
        data = rng.getrandbits(256)
        handle = await env.submit_probe(
            param=param,
            address=address,
            data=data,
            uid=f"rnd-evict-p2-probe-{slot}",
        )
        record = await handle.wait_accepted()
        assert record.accepted and record.slot == slot
        expected = _expected_probe_pipe(
            slot=slot, param=param, address=address, data=data
        )
        after_accept = env.latest_snapshot().tick
        handshake = await _first_pipe_handshake(
            env, after_tick=after_accept, context=f"random evict p2 probe {slot}"
        )
        _assert_pipe_fields(
            handshake, expected, context=f"random evict p2 probe {slot}"
        )
        probes[slot] = (handle, expected)
        expected_probes += 1

    tag_id, data_id = rng.sample(range(4), 2)
    ext_pool = [s for s in range(4) if s not in (tag_id, data_id)]
    rng.shuffle(ext_pool)
    ext1, ext2 = ext_pool
    evict_handles = {}
    for kind, probe_id in (("tag", tag_id), ("data", data_id)):
        addr = rng.getrandbits(48)
        vaddr = rng.getrandbits(50)
        way_en = rng.randrange(16)
        clean_only = rng.randrange(2)
        handle = await env.submit_evict(
            kind,
            addr=addr,
            vaddr=vaddr,
            way_en=way_en,
            clean_only=clean_only,
            probe=1,
            probe_id=probe_id,
            uid=f"rnd-evict-p2-{kind}",
        )
        record = await handle.wait_accepted()
        assert record.accepted
        expected = _expected_evict_pipe(
            kind=kind,
            addr=addr,
            vaddr=vaddr,
            way_en=way_en,
            clean_only=clean_only,
            probe_id=probe_id,
        )
        after_accept = env.latest_snapshot().tick
        handshake = await _first_pipe_handshake(
            env, after_tick=after_accept, context=f"random evict p2 {kind}"
        )
        _assert_pipe_fields(handshake, expected, context=f"random evict p2 {kind}")
        evict_handles[kind] = handle
        expected_evicts += 1

    await asyncio.gather(env.evict_done(1), env.respond(ext1, 0))
    assert probes[ext1][0].completed
    assert not evict_handles["tag"].completed and not evict_handles["data"].completed
    await asyncio.gather(env.evict_done(0), env.respond(ext2, 0))
    assert probes[ext2][0].completed
    assert not evict_handles["tag"].completed and not evict_handles["data"].completed
    assert probes[tag_id][0].retried == 0 and probes[data_id][0].retried == 0
    await env.wait_cycles(1)
    assert evict_handles["tag"].completed and not evict_handles["data"].completed
    assert probes[tag_id][0].retried == 1 and probes[data_id][0].retried == 0
    await env.wait_cycles(1)
    assert evict_handles["data"].completed
    assert probes[data_id][0].retried == 1 and not probes[data_id][0].completed
    expected_retried += 2
    after_merge = env.latest_snapshot().tick
    resends = await _collect_pipe_handshakes(
        env,
        after_tick=after_merge,
        count=2,
        max_cycles=20,
        context="random evict p2 forced replay resends",
    )
    resend_slots = []
    for handshake in resends:
        bits = handshake.pipe_bits()
        assert bits.local_evict == 0
        slot = bits.id & 0x7
        resend_slots.append(slot)
        _assert_pipe_fields(
            handshake, probes[slot][1], context=f"random evict p2 resend {slot}"
        )
    assert sorted(resend_slots) == sorted([tag_id, data_id])
    for slot in rng.sample([tag_id, data_id], 2):
        await env.respond(slot, 0)
        assert (await probes[slot][0].wait_completed(timeout_cycles=10)).completed

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    expected_total = expected_probes + expected_evicts
    assert final.settled
    assert final.offered == expected_total and final.accepted == expected_total
    assert final.completed == expected_total and final.cancelled == 0
    assert final.retried == expected_retried
    assert final.outstanding == 0 and final.pending_offer == 0
