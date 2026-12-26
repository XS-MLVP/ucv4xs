"""Real-DUT basic transaction API functional tests for InstrUncacheBuffer.

Every test drives the DUT only through the declared transaction API
(emit/offer/receive/finish) and the independent checker/scoreboard in the
environment; tests never write or poll physical pins directly and never
advance simulation outside the single Execution. Expected values come from
the accepted input ledger (plus the fixed exported constants param=0 and
corrupt=0), never from actual DUT output.
"""

import asyncio

import pytest


# ---------------------------------------------------------------------------
# Basic API: minimum legal transaction and phase distinction
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-A-ORDER", "S-D-ORDER")
async def test_api_minimal_a_and_d_transactions(env):
    """One minimal legal A request and D response round-trip."""
    await env.reset()

    a_task = env.emit_a(
        0x2A_BCDE_F012,
        user_memPageType_NC=1,
        user_memBackType_MM=0,
        uid=0,
    )
    d_task = env.emit_d(
        source=1,
        denied=0,
        data=0x0123_4567_89AB_CDEF,
        corrupt=1,
        did=0,
    )

    # Emission registers offered identities before any acceptance has happened.
    counts = env.counts()
    assert counts["a"]["offered"] == 1 and counts["a"]["accepted"] == 0
    assert counts["d"]["offered"] == 1 and counts["d"]["accepted"] == 0
    assert not a_task.done() and not d_task.done()

    # Awaiting the emission handles resolves only after the real acceptance edge.
    assert await a_task == 0
    assert await d_task == 0
    counts = env.counts()
    assert counts["a"]["accepted"] == 1 and counts["a"]["completed"] == 0
    assert counts["d"]["accepted"] == 1 and counts["d"]["completed"] == 0

    a = await env.receive_a(timeout_cycles=10)
    d = await env.receive_d(timeout_cycles=10)
    assert a.uid == 0 and a.address == 0x2A_BCDE_F012
    assert a.user_memPageType_NC == 1 and a.user_memBackType_MM == 0
    assert a.param == 0 and a.corrupt == 0
    assert a.latency_cycles >= 2 and a.wait_cycles == 0 and a.delivery_count == 1
    assert d.did == 0 and d.source == 1 and d.denied == 0
    assert d.data == 0x0123_4567_89AB_CDEF and d.corrupt == 1
    assert d.latency_cycles == 2 and d.delivery_count == 1

    summary = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert summary["counts"]["a"]["offered"] == 1
    assert summary["counts"]["a"]["completed"] == 1
    assert summary["counts"]["a"]["outstanding"] == 0
    assert summary["counts"]["d"]["offered"] == 1
    assert summary["counts"]["d"]["completed"] == 1
    assert summary["counts"]["d"]["outstanding"] == 0
    assert summary["a_scoreboard"]["checked"] == 1
    assert summary["a_scoreboard"]["failed"] == 0
    assert summary["d_scoreboard"]["checked"] == 1
    assert summary["d_scoreboard"]["failed"] == 0


# ---------------------------------------------------------------------------
# A channel: ordering, exported fields, pointer wrap and same-cycle edges
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario(
    "S-A-ORDER",
    "S-A-FIELDS-EXPORTED",
    "S-A-EDGE-WRAP",
    "S-A-EDGE-SIMUL",
)
async def test_api_a_order_fields_and_pointer_wrap(env):
    """Stream 8 distinguishable A requests with ready=1 through pointer wrap."""
    await env.reset()
    specs = [
        (0x0000_0000_0000, 0, 0),
        (0x0000_0000_0001, 0, 1),
        (0x0000_1234_5678, 1, 0),
        (0x0000_FFFF_FFFF, 1, 1),
        (0x0001_0000_0000, 0, 0),
        (0xCAFE_BABE_F00D, 0, 1),
        (0x7FFF_FFFF_FFFF, 1, 0),
        (0xFFFF_FFFF_FFFF, 1, 1),
    ]

    # Async emission tasks establish a continuous back-to-back stream: the
    # per-channel lock preserves offer order while accept every cycle and the
    # inferred 2-cycle latency produce same-cycle accept+deliver after warm-up.
    tasks = [
        env.emit_a(
            addr,
            user_memPageType_NC=nc,
            user_memBackType_MM=mm,
            uid=uid,
        )
        for uid, (addr, nc, mm) in enumerate(specs)
    ]
    accepted = await asyncio.gather(*tasks)
    assert accepted == list(range(len(specs)))

    deliveries = [await env.receive_a(timeout_cycles=30) for _ in specs]
    for uid, (addr, nc, mm), rec in zip(
        range(len(specs)), specs, deliveries
    ):
        assert rec.uid == uid
        assert rec.address == addr
        assert rec.user_memPageType_NC == nc
        assert rec.user_memBackType_MM == mm
        assert rec.param == 0 and rec.corrupt == 0
        assert rec.latency_cycles >= 2
        assert rec.wait_cycles == 0
        assert rec.delivery_count == uid + 1
    assert deliveries[-1].delivery_count > 4  # pointer wrap beyond one stage depth

    summary = await env.finish(timeout_cycles=30, observe_cycles=2)
    assert summary["counts"]["a"]["offered"] == len(specs)
    assert summary["counts"]["a"]["accepted"] == len(specs)
    assert summary["counts"]["a"]["completed"] == len(specs)
    assert summary["counts"]["a"]["cancelled"] == 0
    assert summary["counts"]["a"]["outstanding"] == 0
    assert summary["a_scoreboard"]["checked"] == len(specs)
    assert summary["a_scoreboard"]["failed"] == 0
    assert summary["sample_counts"]["a_delivery"] == len(specs)


# ---------------------------------------------------------------------------
# A channel: full-capacity backpressure boundary and output stability
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-A-BACKPRESSURE", "S-A-STABLE", "S-A-EDGE-EMPTY-FULL")
async def test_api_a_backpressure_full_boundary_and_stability(env):
    """Hold auto_out_a_ready=0 to reach capacity 4, reject a fifth offer, hold stable, then drain."""
    await env.reset()
    env.set_a_ready(0)
    specs = [
        (0x1000_0000_0001, 0, 0),
        (0x2000_0000_0002, 0, 1),
        (0x3000_0000_0003, 1, 0),
        (0x4000_0000_0004, 1, 1),
    ]
    for uid, (addr, nc, mm) in enumerate(specs):
        assert (
            await env.offer_a(
                addr,
                user_memPageType_NC=nc,
                user_memBackType_MM=mm,
                uid=uid,
            )
            == uid
        )
    counts = env.counts()["a"]
    assert counts["accepted"] == 4
    assert counts["outstanding"] == 4
    assert counts["pending_offers"] == 0

    # A fifth offer must stay pending while the inferred capacity 4 is full.
    fifth = asyncio.create_task(env.offer_a(0x5555, uid=4))
    for _ in range(20):
        if env.counts()["a"]["offered"] == 5:
            break
        await asyncio.sleep(0)
    assert env.counts()["a"]["offered"] == 5

    await env.wait_cycles(3)
    counts = env.counts()["a"]
    assert counts["accepted"] == 4
    assert counts["pending_offers"] == 1
    assert counts["outstanding"] == 5
    assert not fifth.done()

    fifth.cancel()
    await asyncio.gather(fifth, return_exceptions=True)
    counts = env.counts()["a"]
    assert counts["accepted"] == 4
    assert counts["cancelled"] == 1
    assert counts["pending_offers"] == 0
    assert counts["outstanding"] == 4

    # Keep ready=0 so the output valid/payload stability rule is checked on
    # several more edges before the consumer releases backpressure.
    await env.wait_cycles(2)
    env.set_a_ready(1)

    deliveries = [await env.receive_a(timeout_cycles=30) for _ in specs]
    for uid, (addr, nc, mm), rec in zip(
        range(len(specs)), specs, deliveries
    ):
        assert rec.uid == uid
        assert rec.address == addr
        assert rec.user_memPageType_NC == nc
        assert rec.user_memBackType_MM == mm
        assert rec.param == 0 and rec.corrupt == 0
        assert rec.latency_cycles >= 2
    assert deliveries[0].wait_cycles >= 2  # multi-cycle stable hold observed

    summary = await env.finish(timeout_cycles=30, observe_cycles=2)
    assert summary["counts"]["a"]["offered"] == 5
    assert summary["counts"]["a"]["accepted"] == 4
    assert summary["counts"]["a"]["completed"] == 4
    assert summary["counts"]["a"]["cancelled"] == 1
    assert summary["counts"]["a"]["outstanding"] == 0
    assert summary["a_scoreboard"]["checked"] == 4
    assert summary["a_scoreboard"]["failed"] == 0
    assert summary["sample_counts"]["a_delivery"] == 4


# ---------------------------------------------------------------------------
# D channel: ordering, fields, constant ready, back-to-back burst and wrap
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario(
    "S-D-ORDER",
    "S-D-FIELDS-EXPORTED",
    "S-D-READY",
    "S-D-EDGE",
)
async def test_api_d_order_fields_ready_and_pointer_wrap(env):
    """Stream 8 D responses covering all control combinations and 64-bit data classes."""
    await env.reset()
    specs = [
        dict(source=0, denied=0, data=0x0000_0000_0000_0000, corrupt=0),
        dict(source=1, denied=1, data=0x0000_0000_0000_0001, corrupt=0),
        dict(source=0, denied=1, data=0x0000_0000_FFFF_FFFF, corrupt=0),
        dict(source=1, denied=0, data=0x0000_0001_0000_0000, corrupt=0),
        dict(source=0, denied=0, data=0x0F0F_0F0F_0F0F_0F0F, corrupt=1),
        dict(source=1, denied=0, data=0xDEAD_BEEF_CAFE_1234, corrupt=1),
        dict(source=0, denied=1, data=0xFFFF_FFFF_FFFF_FFFF, corrupt=1),
        dict(source=1, denied=1, data=0x8000_0000_0000_0000, corrupt=1),
    ]
    tasks = [
        env.emit_d(
            did=did,
            opcode=did,
            param=did % 4,
            size=(did // 2) % 4,
            sink=did % 2,
            **spec,
        )
        for did, spec in enumerate(specs)
    ]
    accepted = await asyncio.gather(*tasks)
    assert accepted == list(range(len(specs)))

    deliveries = [await env.receive_d(timeout_cycles=30) for _ in specs]
    for did, spec, rec in zip(range(len(specs)), specs, deliveries):
        assert rec.did == did
        assert rec.source == spec["source"]
        assert rec.denied == spec["denied"]
        assert rec.data == spec["data"]
        assert rec.corrupt == spec["corrupt"]
        assert rec.latency_cycles == 2
        assert rec.delivery_count == did + 1
    assert max(rec.accept_run for rec in deliveries) >= 3  # back-to-back burst
    assert deliveries[-1].delivery_count > 2  # pointer wrap beyond stage depth

    summary = await env.finish(timeout_cycles=30, observe_cycles=2)
    assert summary["counts"]["d"]["offered"] == len(specs)
    assert summary["counts"]["d"]["accepted"] == len(specs)
    assert summary["counts"]["d"]["completed"] == len(specs)
    assert summary["counts"]["d"]["cancelled"] == 0
    assert summary["counts"]["d"]["outstanding"] == 0
    assert summary["d_scoreboard"]["checked"] == len(specs)
    assert summary["d_scoreboard"]["failed"] == 0
    assert summary["sample_counts"]["d_delivery"] == len(specs)


# ---------------------------------------------------------------------------
# Reset state with in-flight transactions and post-reset recovery
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-RESET-STATE")
async def test_api_reset_state_and_post_reset_recovery(env):
    """Assert async reset with non-empty A/D queues, then verify new transactions."""
    await env.reset()
    env.set_a_ready(0)
    await env.offer_a(
        0x1111, uid=0, user_memPageType_NC=1, user_memBackType_MM=0
    )
    await env.offer_a(
        0x2222, uid=1, user_memPageType_NC=0, user_memBackType_MM=1
    )
    await env.offer_d(source=0, denied=0, data=0xAAAA, corrupt=0, did=0)
    await env.offer_d(source=1, denied=1, data=0xBBBB, corrupt=1, did=1)

    counts_before = env.counts()
    assert counts_before["a"]["accepted"] == 2
    assert counts_before["d"]["accepted"] == 2

    await env.reset()
    counts = env.counts()
    assert counts["a"]["cancelled"] == 2
    assert counts["a"]["outstanding"] == 0
    assert counts["d"]["cancelled"] == 2
    assert counts["d"]["outstanding"] == 0

    env.set_a_ready(1)
    await env.offer_a(
        0xBEEF, uid=10, user_memPageType_NC=1, user_memBackType_MM=1
    )
    await env.offer_d(source=1, denied=0, data=0xCAFE, corrupt=0, did=10)
    a = await env.receive_a(timeout_cycles=20)
    d = await env.receive_d(timeout_cycles=20)
    assert (
        a.uid,
        a.address,
        a.user_memPageType_NC,
        a.user_memBackType_MM,
    ) == (10, 0xBEEF, 1, 1)
    assert a.param == 0 and a.corrupt == 0
    assert (d.did, d.source, d.denied, d.data, d.corrupt) == (
        10,
        1,
        0,
        0xCAFE,
        0,
    )

    summary = await env.finish(timeout_cycles=30, observe_cycles=2)
    assert summary["counts"]["a"]["offered"] == 3
    assert summary["counts"]["a"]["completed"] == 1
    assert summary["counts"]["a"]["cancelled"] == 2
    assert summary["counts"]["a"]["outstanding"] == 0
    assert summary["counts"]["d"]["offered"] == 3
    assert summary["counts"]["d"]["completed"] == 1
    assert summary["counts"]["d"]["cancelled"] == 2
    assert summary["counts"]["d"]["outstanding"] == 0
    assert summary["a_scoreboard"]["checked"] == 1
    assert summary["a_scoreboard"]["failed"] == 0
    assert summary["d_scoreboard"]["checked"] == 1
    assert summary["d_scoreboard"]["failed"] == 0
    assert summary["reset_asserted"] == 2
    assert summary["reset_released"] == 2
    assert summary["sample_counts"]["reset_state"] == 4
    assert summary["sample_counts"]["reset_recovery"] == 2


# ---------------------------------------------------------------------------
# Channel independence: both concurrent combinations
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-CHANNEL-INDEP")
async def test_api_channel_independence_modes(env):
    """A backpressure with D stream, then D burst concurrent with A stream."""
    await env.reset()

    # Mode 1: A held under backpressure while D streams and completes.
    env.set_a_ready(0)
    a_specs = [(0x111, 0, 0), (0x222, 1, 1)]
    for uid, (addr, nc, mm) in enumerate(a_specs):
        assert (
            await env.offer_a(
                addr,
                uid=uid,
                user_memPageType_NC=nc,
                user_memBackType_MM=mm,
            )
            == uid
        )

    d_specs_1 = [
        dict(source=0, denied=0, data=0x101, corrupt=0),
        dict(source=1, denied=1, data=0x202, corrupt=1),
        dict(source=0, denied=1, data=0x303, corrupt=0),
        dict(source=1, denied=0, data=0x404, corrupt=1),
    ]
    for did, spec in enumerate(d_specs_1):
        assert await env.offer_d(did=did, **spec) == did

    d_records = [await env.receive_d(timeout_cycles=30) for _ in d_specs_1]
    for did, spec, rec in zip(range(len(d_specs_1)), d_specs_1, d_records):
        assert rec.did == did
        assert (rec.source, rec.denied, rec.data, rec.corrupt) == (
            spec["source"],
            spec["denied"],
            spec["data"],
            spec["corrupt"],
        )
    assert env.counts()["a"]["completed"] == 0  # A still held back

    env.set_a_ready(1)
    a_records = [await env.receive_a(timeout_cycles=30) for _ in a_specs]
    for uid, (addr, nc, mm), rec in zip(
        range(len(a_specs)), a_specs, a_records
    ):
        assert rec.uid == uid
        assert rec.address == addr
        assert rec.user_memPageType_NC == nc
        assert rec.user_memBackType_MM == mm
    env.sample_channel_indep("a_backpressure_with_d_stream")

    summary_1 = await env.finish(timeout_cycles=30, observe_cycles=2)
    assert summary_1["counts"]["a"]["completed"] == 2
    assert summary_1["counts"]["d"]["completed"] == 4
    assert summary_1["counts"]["a"]["outstanding"] == 0
    assert summary_1["counts"]["d"]["outstanding"] == 0
    assert summary_1["sample_counts"]["channel_indep"] == 1

    # Mode 2: D burst concurrent with a continuous A stream (async emit API).
    a_specs_2 = [
        (0xA00 + i, i % 2, (i // 2) % 2) for i in range(4)
    ]
    d_specs_2 = [
        dict(
            source=i % 2,
            denied=(i // 2) % 2,
            data=0xD000 + i,
            corrupt=i % 2,
        )
        for i in range(4)
    ]
    a_tasks = [
        env.emit_a(
            addr,
            uid=10 + i,
            user_memPageType_NC=nc,
            user_memBackType_MM=mm,
        )
        for i, (addr, nc, mm) in enumerate(a_specs_2)
    ]
    d_tasks = [
        env.emit_d(did=10 + i, **spec)
        for i, spec in enumerate(d_specs_2)
    ]
    accepted = await asyncio.gather(*a_tasks, *d_tasks)
    assert accepted == list(range(10, 14)) + list(range(10, 14))

    a_records_2 = [await env.receive_a(timeout_cycles=30) for _ in a_specs_2]
    d_records_2 = [await env.receive_d(timeout_cycles=30) for _ in d_specs_2]
    for i, ((addr, nc, mm), rec) in enumerate(
        zip(a_specs_2, a_records_2)
    ):
        assert rec.uid == 10 + i
        assert rec.address == addr
        assert rec.user_memPageType_NC == nc
        assert rec.user_memBackType_MM == mm
    for i, (spec, rec) in enumerate(zip(d_specs_2, d_records_2)):
        assert rec.did == 10 + i
        assert (rec.source, rec.denied, rec.data, rec.corrupt) == (
            spec["source"],
            spec["denied"],
            spec["data"],
            spec["corrupt"],
        )
    env.sample_channel_indep("d_burst_with_a_stream")

    summary_2 = await env.finish(timeout_cycles=30, observe_cycles=2)
    assert summary_2["counts"]["a"]["offered"] == 6
    assert summary_2["counts"]["a"]["completed"] == 6
    assert summary_2["counts"]["d"]["offered"] == 8
    assert summary_2["counts"]["d"]["completed"] == 8
    assert summary_2["counts"]["a"]["outstanding"] == 0
    assert summary_2["counts"]["d"]["outstanding"] == 0
    assert summary_2["a_scoreboard"]["checked"] == 6
    assert summary_2["a_scoreboard"]["failed"] == 0
    assert summary_2["d_scoreboard"]["checked"] == 8
    assert summary_2["d_scoreboard"]["failed"] == 0
    assert summary_2["sample_counts"]["channel_indep"] == 2


# ---------------------------------------------------------------------------
# A channel: single-cycle hold (valid && !ready exactly one edge) then delivery
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-A-STABLE", "S-A-ORDER", "S-A-EDGE-EMPTY-FULL")
async def test_api_a_single_cycle_hold_then_delivery(env):
    """One legal A request waits one valid&&!ready edge, stays stable, then delivers."""
    await env.reset()
    env.set_a_ready(0)
    assert (
        await env.offer_a(
            0x0000_0000_5A5A,
            uid=0,
            user_memPageType_NC=1,
            user_memBackType_MM=0,
        )
        == 0
    )
    # The output valid first appears two edges after acceptance (inferred
    # minimum latency); keep ready=0 across exactly that one edge, then
    # release ready so the single hold edge is followed by a real delivery.
    await env.wait_cycles(2)
    env.set_a_ready(1)

    rec = await env.receive_a(timeout_cycles=20)
    assert rec.uid == 0
    assert rec.address == 0x0000_0000_5A5A
    assert rec.user_memPageType_NC == 1 and rec.user_memBackType_MM == 0
    assert rec.param == 0 and rec.corrupt == 0
    assert rec.wait_cycles == 1
    assert rec.latency_cycles == 3
    assert rec.delivery_count == 1

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["counts"]["a"]["offered"] == 1
    assert summary["counts"]["a"]["accepted"] == 1
    assert summary["counts"]["a"]["completed"] == 1
    assert summary["counts"]["a"]["outstanding"] == 0
    assert summary["a_scoreboard"]["checked"] == 1
    assert summary["a_scoreboard"]["failed"] == 0
    assert summary["sample_counts"]["a_delivery"] == 1


# ---------------------------------------------------------------------------
# Reset state with a full A queue (4 in-flight) and post-reset recovery
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-RESET-STATE", "S-A-BACKPRESSURE", "S-A-EDGE-EMPTY-FULL")
async def test_api_reset_with_full_a_queue_and_recovery(env):
    """Fill A to inferred capacity 4 under backpressure, assert async reset, then recover."""
    await env.reset()
    env.set_a_ready(0)
    a_specs = [
        (0x1000_0000_0000 | i, i % 2, (i // 2) % 2)
        for i in range(4)
    ]
    for uid, (addr, nc, mm) in enumerate(a_specs):
        assert (
            await env.offer_a(
                addr,
                uid=uid,
                user_memPageType_NC=nc,
                user_memBackType_MM=mm,
            )
            == uid
        )
    # Keep one D response in flight too so reset covers both channels occupied.
    await env.offer_d(source=1, denied=0, data=0xD00D, corrupt=0, did=0)

    counts_before = env.counts()
    assert counts_before["a"]["accepted"] == 4
    assert counts_before["a"]["outstanding"] == 4
    assert counts_before["a"]["pending_expected"] == 4
    assert counts_before["d"]["accepted"] == 1

    await env.reset()
    counts = env.counts()
    assert counts["a"]["cancelled"] == 4
    assert counts["a"]["outstanding"] == 0
    assert counts["a"]["pending_expected"] == 0
    assert counts["d"]["cancelled"] == 1
    assert counts["d"]["outstanding"] == 0

    env.set_a_ready(1)
    assert (
        await env.offer_a(
            0xFACE, uid=10, user_memPageType_NC=1, user_memBackType_MM=1
        )
        == 10
    )
    assert (
        await env.offer_d(source=0, denied=1, data=0xFEED, corrupt=1, did=10)
        == 10
    )
    a = await env.receive_a(timeout_cycles=20)
    d = await env.receive_d(timeout_cycles=20)
    assert (
        a.uid,
        a.address,
        a.user_memPageType_NC,
        a.user_memBackType_MM,
    ) == (10, 0xFACE, 1, 1)
    assert a.param == 0 and a.corrupt == 0
    assert (d.did, d.source, d.denied, d.data, d.corrupt) == (
        10,
        0,
        1,
        0xFEED,
        1,
    )

    summary = await env.finish(timeout_cycles=30, observe_cycles=2)
    assert summary["counts"]["a"]["offered"] == 5
    assert summary["counts"]["a"]["completed"] == 1
    assert summary["counts"]["a"]["cancelled"] == 4
    assert summary["counts"]["a"]["outstanding"] == 0
    assert summary["counts"]["d"]["offered"] == 2
    assert summary["counts"]["d"]["completed"] == 1
    assert summary["counts"]["d"]["cancelled"] == 1
    assert summary["counts"]["d"]["outstanding"] == 0
    assert summary["a_scoreboard"]["checked"] == 1
    assert summary["a_scoreboard"]["failed"] == 0
    assert summary["d_scoreboard"]["checked"] == 1
    assert summary["d_scoreboard"]["failed"] == 0
    assert summary["reset_asserted"] == 2
    assert summary["reset_released"] == 2
    assert summary["sample_counts"]["reset_state"] == 4
    assert summary["sample_counts"]["reset_recovery"] == 2
