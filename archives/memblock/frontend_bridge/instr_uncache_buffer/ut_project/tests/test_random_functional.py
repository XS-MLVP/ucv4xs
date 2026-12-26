"""Constrained-random real-DUT functional tests for InstrUncacheBuffer.

Every test derives its random stream from the requested native seed
(`--toffee-ut-seed`, the same value the root `native_dut` fixture wires into
the real DUT constructor), drives the DUT only through the declared transaction
API (emit/offer/receive/finish), and relies on the independent checker
FIFOs/scoreboards for expected values.  Randomization only expands legal input,
history and timing combinations; it never weakens expected values or replaces
the directed boundary tests.
"""

import asyncio
import random

import pytest


def _requested_seed(request):
    """Return the native seed requested through the ToffeeUT pytest option."""
    seed = request.config.getoption("toffee_ut_seed")
    if seed is None:
        return 1
    if type(seed) is not int or seed < 1:
        raise ValueError(f"requested native seed must be a positive integer: {seed!r}")
    return seed


@pytest.fixture
def rng(request):
    """Deterministic random stream for the requested native seed."""
    return random.Random(_requested_seed(request))


def _rand_address(rng):
    """Legal 48-bit A address with occasional boundary classes."""
    if rng.random() < 0.2:
        return rng.choice((0, 0xFFFF_FFFF, 0x1_0000_0000, 0xFFFF_FFFF_FFFF))
    return rng.getrandbits(48)


def _rand_data(rng):
    """Legal 64-bit D data with occasional boundary classes."""
    if rng.random() < 0.2:
        return rng.choice(
            (0, 0xFFFF_FFFF, 0x1_0000_0000, 0xFFFF_FFFF_FFFF_FFFF)
        )
    return rng.getrandbits(64)


def _rand_a_spec(rng):
    return (_rand_address(rng), rng.getrandbits(1), rng.getrandbits(1))


def _rand_d_spec(rng):
    return {
        "source": rng.getrandbits(1),
        "denied": rng.getrandbits(1),
        "data": _rand_data(rng),
        "corrupt": rng.getrandbits(1),
        "opcode": rng.getrandbits(4),
        "param": rng.getrandbits(2),
        "size": rng.getrandbits(2),
        "sink": rng.getrandbits(1),
    }


def _check_a_record(rec, uid, spec):
    addr, nc, mm = spec
    assert rec.uid == uid
    assert rec.address == addr
    assert rec.user_memPageType_NC == nc
    assert rec.user_memBackType_MM == mm
    assert rec.param == 0 and rec.corrupt == 0
    assert rec.latency_cycles >= 2


def _check_d_record(rec, did, spec):
    assert rec.did == did
    assert rec.source == spec["source"]
    assert rec.denied == spec["denied"]
    assert rec.data == spec["data"]
    assert rec.corrupt == spec["corrupt"]
    assert rec.latency_cycles == 2


# ---------------------------------------------------------------------------
# A channel: constrained random stream, backpressure, full boundary and wrap
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario(
    "S-A-ORDER",
    "S-A-FIELDS-EXPORTED",
    "S-A-BACKPRESSURE",
    "S-A-STABLE",
    "S-A-EDGE-EMPTY-FULL",
    "S-A-EDGE-SIMUL",
    "S-A-EDGE-WRAP",
)
async def test_random_a_constrained_stream_backpressure_and_boundaries(env, rng):
    """Random legal A payloads with random gaps/ready, burst wrap and full hold."""
    await env.reset()
    all_specs = []
    next_uid = 0

    # 1) Constrained stream with random idle gaps and random output ready.
    n_gapped = rng.randint(3, 6)
    gapped_specs = [_rand_a_spec(rng) for _ in range(n_gapped)]
    gapped_tasks = []
    for i, (addr, nc, mm) in enumerate(gapped_specs):
        if rng.random() < 0.5:
            env.set_a_ready(rng.getrandbits(1))
            await env.wait_cycles(rng.randint(1, 3))
        gapped_tasks.append(
            env.emit_a(
                addr,
                user_memPageType_NC=nc,
                user_memBackType_MM=mm,
                uid=next_uid + i,
            )
        )
        if rng.random() < 0.4:
            env.set_a_ready(rng.getrandbits(1))
            await env.wait_cycles(rng.randint(1, 2))
    env.set_a_ready(1)
    assert await asyncio.gather(*gapped_tasks) == list(
        range(next_uid, next_uid + n_gapped)
    )
    all_specs.extend(gapped_specs)
    next_uid += n_gapped
    records = [await env.receive_a(timeout_cycles=60) for _ in gapped_specs]
    for uid, (spec, rec) in enumerate(zip(gapped_specs, records)):
        _check_a_record(rec, uid, spec)

    # 2) Random-length contiguous burst with ready=1: same-cycle enq/deq and
    # pointer wrap beyond the two 2-deep stages.
    n_burst = rng.randint(5, 8)
    burst_specs = [_rand_a_spec(rng) for _ in range(n_burst)]
    burst_tasks = [
        env.emit_a(
            addr,
            user_memPageType_NC=nc,
            user_memBackType_MM=mm,
            uid=next_uid + i,
        )
        for i, (addr, nc, mm) in enumerate(burst_specs)
    ]
    assert await asyncio.gather(*burst_tasks) == list(
        range(next_uid, next_uid + n_burst)
    )
    all_specs.extend(burst_specs)
    next_uid += n_burst
    records.extend(
        [await env.receive_a(timeout_cycles=60) for _ in burst_specs]
    )
    for uid, (spec, rec) in enumerate(zip(all_specs, records)):
        _check_a_record(rec, uid, spec)
    assert records[-1].delivery_count == len(all_specs)
    assert records[-1].delivery_count > 4  # pointers wrapped past stage depth

    # 3) Full-capacity backpressure boundary with random payloads and hold.
    env.set_a_ready(0)
    full_specs = [_rand_a_spec(rng) for _ in range(4)]
    for i, (addr, nc, mm) in enumerate(full_specs):
        assert (
            await env.offer_a(
                addr,
                user_memPageType_NC=nc,
                user_memBackType_MM=mm,
                uid=next_uid + i,
            )
            == next_uid + i
        )
    counts = env.counts()["a"]
    assert counts["accepted"] == len(all_specs) + 4
    assert counts["pending_expected"] == 4
    assert counts["pending_offers"] == 0

    fifth_spec = _rand_a_spec(rng)
    fifth_uid = next_uid + 4
    fifth = asyncio.create_task(
        env.offer_a(
            fifth_spec[0],
            user_memPageType_NC=fifth_spec[1],
            user_memBackType_MM=fifth_spec[2],
            uid=fifth_uid,
        )
    )
    for _ in range(20):
        if env.counts()["a"]["offered"] == len(all_specs) + 5:
            break
        await asyncio.sleep(0)
    assert env.counts()["a"]["offered"] == len(all_specs) + 5

    hold_cycles = rng.randint(2, 4)
    await env.wait_cycles(hold_cycles)
    counts = env.counts()["a"]
    assert counts["accepted"] == len(all_specs) + 4  # fifth not accepted
    assert counts["pending_offers"] == 1
    assert not fifth.done()
    fifth.cancel()
    await asyncio.gather(fifth, return_exceptions=True)
    counts = env.counts()["a"]
    assert counts["cancelled"] == 1
    assert counts["pending_offers"] == 0

    env.set_a_ready(1)
    full_records = [await env.receive_a(timeout_cycles=60) for _ in full_specs]
    all_specs.extend(full_specs)
    next_uid += 4
    records.extend(full_records)
    for uid, (spec, rec) in enumerate(zip(all_specs, records)):
        _check_a_record(rec, uid, spec)
    assert full_records[0].wait_cycles >= 1  # valid&&!ready hold observed

    summary = await env.finish(timeout_cycles=60, observe_cycles=2)
    assert summary["counts"]["a"]["offered"] == len(all_specs) + 1
    assert summary["counts"]["a"]["accepted"] == len(all_specs)
    assert summary["counts"]["a"]["completed"] == len(all_specs)
    assert summary["counts"]["a"]["cancelled"] == 1
    assert summary["counts"]["a"]["outstanding"] == 0
    assert summary["a_scoreboard"]["checked"] == len(all_specs)
    assert summary["a_scoreboard"]["failed"] == 0
    assert summary["sample_counts"]["a_delivery"] == len(all_specs)


# ---------------------------------------------------------------------------
# D channel: constrained random burst/intermittent stream and pointer wrap
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario(
    "S-D-ORDER",
    "S-D-FIELDS-EXPORTED",
    "S-D-READY",
    "S-D-EDGE",
)
async def test_random_d_constrained_stream_ready_and_pointer_wrap(env, rng):
    """Random legal D responses with a burst plus intermittent gaps."""
    await env.reset()
    burst_len = rng.randint(3, 5)
    intermittent = rng.randint(4, 8)
    n_items = burst_len + intermittent
    specs = [_rand_d_spec(rng) for _ in range(n_items)]

    tasks = []
    for did, spec in enumerate(specs):
        if did >= burst_len and rng.random() < 0.5:
            await env.wait_cycles(rng.randint(1, 3))
        tasks.append(env.emit_d(did=did, **spec))
    assert await asyncio.gather(*tasks) == list(range(n_items))

    records = [await env.receive_d(timeout_cycles=60) for _ in specs]
    for did, (spec, rec) in enumerate(zip(specs, records)):
        _check_d_record(rec, did, spec)
        assert rec.delivery_count == did + 1
    assert max(rec.accept_run for rec in records) >= 3  # contiguous burst
    assert records[-1].delivery_count > 2  # pointer wrap past stage depth

    summary = await env.finish(timeout_cycles=60, observe_cycles=2)
    assert summary["counts"]["d"]["offered"] == n_items
    assert summary["counts"]["d"]["accepted"] == n_items
    assert summary["counts"]["d"]["completed"] == n_items
    assert summary["counts"]["d"]["cancelled"] == 0
    assert summary["counts"]["d"]["outstanding"] == 0
    assert summary["d_scoreboard"]["checked"] == n_items
    assert summary["d_scoreboard"]["failed"] == 0
    assert summary["sample_counts"]["d_delivery"] == n_items


# ---------------------------------------------------------------------------
# Reset with random in-flight occupancy and post-reset recovery
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-RESET-STATE")
async def test_random_reset_with_varied_inflight_occupancy_and_recovery(env, rng):
    """Random partial and full in-flight states across two async resets."""
    await env.reset()
    env.set_a_ready(0)
    a_uid = 0
    d_did = 0

    # Phase 1: random partial A occupancy and D responses in flight.
    n_a1 = rng.randint(1, 3)
    n_d1 = rng.randint(1, 2)
    a_specs1 = [_rand_a_spec(rng) for _ in range(n_a1)]
    d_specs1 = [_rand_d_spec(rng) for _ in range(n_d1)]
    for i, (addr, nc, mm) in enumerate(a_specs1):
        assert (
            await env.offer_a(
                addr,
                user_memPageType_NC=nc,
                user_memBackType_MM=mm,
                uid=a_uid + i,
            )
            == a_uid + i
        )
    for i, spec in enumerate(d_specs1):
        assert await env.offer_d(did=d_did + i, **spec) == d_did + i
    a_uid += n_a1
    d_did += n_d1
    counts = env.counts()
    assert counts["a"]["accepted"] == n_a1
    assert counts["d"]["accepted"] == n_d1

    await env.reset(cycles=rng.randint(1, 3))
    counts = env.counts()
    assert counts["a"]["offered"] == n_a1
    assert counts["a"]["cancelled"] == n_a1
    assert counts["a"]["outstanding"] == 0
    assert counts["d"]["offered"] == n_d1
    assert counts["d"]["cancelled"] == n_d1
    assert counts["d"]["outstanding"] == 0

    # Post-reset recovery traffic after phase 1.
    env.set_a_ready(1)
    n_a2 = rng.randint(1, 3)
    n_d2 = rng.randint(1, 3)
    a_specs2 = [_rand_a_spec(rng) for _ in range(n_a2)]
    d_specs2 = [_rand_d_spec(rng) for _ in range(n_d2)]
    a_tasks = [
        env.emit_a(
            addr,
            user_memPageType_NC=nc,
            user_memBackType_MM=mm,
            uid=a_uid + i,
        )
        for i, (addr, nc, mm) in enumerate(a_specs2)
    ]
    d_tasks = [
        env.emit_d(did=d_did + i, **spec)
        for i, spec in enumerate(d_specs2)
    ]
    assert await asyncio.gather(*a_tasks, *d_tasks) == list(
        range(a_uid, a_uid + n_a2)
    ) + list(range(d_did, d_did + n_d2))
    a_records2 = [await env.receive_a(timeout_cycles=60) for _ in a_specs2]
    d_records2 = [await env.receive_d(timeout_cycles=60) for _ in d_specs2]
    for i, (spec, rec) in enumerate(zip(a_specs2, a_records2)):
        _check_a_record(rec, a_uid + i, spec)
    for i, (spec, rec) in enumerate(zip(d_specs2, d_records2)):
        _check_d_record(rec, d_did + i, spec)
    a_uid += n_a2
    d_did += n_d2

    # Phase 2: full A queue (4) plus random D in-flight at reset.
    env.set_a_ready(0)
    n_a3 = 4
    a_specs3 = [_rand_a_spec(rng) for _ in range(n_a3)]
    for i, (addr, nc, mm) in enumerate(a_specs3):
        assert (
            await env.offer_a(
                addr,
                user_memPageType_NC=nc,
                user_memBackType_MM=mm,
                uid=a_uid + i,
            )
            == a_uid + i
        )
    n_d3 = rng.randint(1, 2)
    d_specs3 = [_rand_d_spec(rng) for _ in range(n_d3)]
    for i, spec in enumerate(d_specs3):
        assert await env.offer_d(did=d_did + i, **spec) == d_did + i
    counts = env.counts()
    assert counts["a"]["pending_expected"] == 4
    await env.reset(cycles=rng.randint(1, 3))
    counts = env.counts()
    assert counts["a"]["cancelled"] == n_a1 + n_a3
    assert counts["d"]["cancelled"] == n_d1 + n_d3
    assert counts["a"]["outstanding"] == 0
    assert counts["d"]["outstanding"] == 0
    a_uid += n_a3
    d_did += n_d3

    # Post-reset recovery traffic after the full-queue reset.
    env.set_a_ready(1)
    n_a4 = rng.randint(1, 2)
    n_d4 = rng.randint(1, 2)
    a_specs4 = [_rand_a_spec(rng) for _ in range(n_a4)]
    d_specs4 = [_rand_d_spec(rng) for _ in range(n_d4)]
    a_tasks4 = [
        env.emit_a(
            addr,
            user_memPageType_NC=nc,
            user_memBackType_MM=mm,
            uid=a_uid + i,
        )
        for i, (addr, nc, mm) in enumerate(a_specs4)
    ]
    d_tasks4 = [
        env.emit_d(did=d_did + i, **spec)
        for i, spec in enumerate(d_specs4)
    ]
    assert await asyncio.gather(*a_tasks4, *d_tasks4) == list(
        range(a_uid, a_uid + n_a4)
    ) + list(range(d_did, d_did + n_d4))
    a_records4 = [await env.receive_a(timeout_cycles=60) for _ in a_specs4]
    d_records4 = [await env.receive_d(timeout_cycles=60) for _ in d_specs4]
    for i, (spec, rec) in enumerate(zip(a_specs4, a_records4)):
        _check_a_record(rec, a_uid + i, spec)
    for i, (spec, rec) in enumerate(zip(d_specs4, d_records4)):
        _check_d_record(rec, d_did + i, spec)
    a_uid += n_a4
    d_did += n_d4

    summary = await env.finish(timeout_cycles=60, observe_cycles=2)
    assert summary["counts"]["a"]["offered"] == a_uid
    assert summary["counts"]["a"]["accepted"] == a_uid
    assert summary["counts"]["a"]["completed"] == n_a2 + n_a4
    assert summary["counts"]["a"]["cancelled"] == n_a1 + n_a3
    assert summary["counts"]["a"]["outstanding"] == 0
    assert summary["counts"]["d"]["offered"] == d_did
    assert summary["counts"]["d"]["accepted"] == d_did
    assert summary["counts"]["d"]["completed"] == n_d2 + n_d4
    assert summary["counts"]["d"]["cancelled"] == n_d1 + n_d3
    assert summary["counts"]["d"]["outstanding"] == 0
    assert summary["a_scoreboard"]["checked"] == n_a2 + n_a4
    assert summary["a_scoreboard"]["failed"] == 0
    assert summary["d_scoreboard"]["checked"] == n_d2 + n_d4
    assert summary["d_scoreboard"]["failed"] == 0
    assert summary["reset_asserted"] == 3
    assert summary["reset_released"] == 3
    assert summary["sample_counts"]["reset_state"] == 6
    assert summary["sample_counts"]["reset_recovery"] >= 4


# ---------------------------------------------------------------------------
# Channel independence: random concurrent modes
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-CHANNEL-INDEP")
async def test_random_channel_independence_concurrent_random_modes(env, rng):
    """A random backpressure with D stream, then random D burst with A stream."""
    await env.reset()
    a_uid = 0
    d_did = 0

    # Mode 1: random A occupancy held under backpressure while D streams.
    env.set_a_ready(0)
    n_a1 = rng.randint(1, 4)
    a_specs1 = [_rand_a_spec(rng) for _ in range(n_a1)]
    for i, (addr, nc, mm) in enumerate(a_specs1):
        assert (
            await env.offer_a(
                addr,
                user_memPageType_NC=nc,
                user_memBackType_MM=mm,
                uid=a_uid + i,
            )
            == a_uid + i
        )
    a_uid += n_a1

    n_d1 = rng.randint(3, 8)
    d_specs1 = [_rand_d_spec(rng) for _ in range(n_d1)]
    for i, spec in enumerate(d_specs1):
        if i and rng.random() < 0.4:
            await env.wait_cycles(rng.randint(1, 2))
        assert await env.offer_d(did=d_did + i, **spec) == d_did + i
    d_records1 = [await env.receive_d(timeout_cycles=60) for _ in d_specs1]
    for i, (spec, rec) in enumerate(zip(d_specs1, d_records1)):
        _check_d_record(rec, d_did + i, spec)
    assert env.counts()["a"]["completed"] == 0  # A still blocked
    d_did += n_d1

    env.set_a_ready(1)
    a_records1 = [await env.receive_a(timeout_cycles=60) for _ in a_specs1]
    for i, (spec, rec) in enumerate(zip(a_specs1, a_records1)):
        _check_a_record(rec, i, spec)
    env.sample_channel_indep("a_backpressure_with_d_stream")
    summary1 = await env.finish(timeout_cycles=60, observe_cycles=1)
    assert summary1["counts"]["a"]["completed"] == n_a1
    assert summary1["counts"]["d"]["completed"] == n_d1
    assert summary1["counts"]["a"]["outstanding"] == 0
    assert summary1["counts"]["d"]["outstanding"] == 0

    # Mode 2: random D burst concurrent with a continuous random A stream.
    n_a2 = rng.randint(4, 8)
    n_d2 = rng.randint(4, 8)
    a_specs2 = [_rand_a_spec(rng) for _ in range(n_a2)]
    d_specs2 = [_rand_d_spec(rng) for _ in range(n_d2)]
    submissions = []
    for i in range(max(n_a2, n_d2)):
        if i < n_a2:
            addr, nc, mm = a_specs2[i]
            submissions.append(
                (
                    a_uid + i,
                    env.emit_a(
                        addr,
                        user_memPageType_NC=nc,
                        user_memBackType_MM=mm,
                        uid=a_uid + i,
                    ),
                )
            )
        if i < n_d2:
            submissions.append(
                (d_did + i, env.emit_d(did=d_did + i, **d_specs2[i]))
            )
    accepted = await asyncio.gather(*[task for _, task in submissions])
    assert accepted == [expected for expected, _ in submissions]

    a_records2 = [await env.receive_a(timeout_cycles=60) for _ in a_specs2]
    d_records2 = [await env.receive_d(timeout_cycles=60) for _ in d_specs2]
    for i, (spec, rec) in enumerate(zip(a_specs2, a_records2)):
        _check_a_record(rec, a_uid + i, spec)
    for i, (spec, rec) in enumerate(zip(d_specs2, d_records2)):
        _check_d_record(rec, d_did + i, spec)
    env.sample_channel_indep("d_burst_with_a_stream")
    a_uid += n_a2
    d_did += n_d2

    summary2 = await env.finish(timeout_cycles=60, observe_cycles=2)
    assert summary2["counts"]["a"]["offered"] == a_uid
    assert summary2["counts"]["a"]["completed"] == a_uid
    assert summary2["counts"]["a"]["cancelled"] == 0
    assert summary2["counts"]["a"]["outstanding"] == 0
    assert summary2["counts"]["d"]["offered"] == d_did
    assert summary2["counts"]["d"]["completed"] == d_did
    assert summary2["counts"]["d"]["cancelled"] == 0
    assert summary2["counts"]["d"]["outstanding"] == 0
    assert summary2["a_scoreboard"]["checked"] == a_uid
    assert summary2["a_scoreboard"]["failed"] == 0
    assert summary2["d_scoreboard"]["checked"] == d_did
    assert summary2["d_scoreboard"]["failed"] == 0
    assert summary2["sample_counts"]["channel_indep"] == 2
