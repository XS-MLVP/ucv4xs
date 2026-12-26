"""Scenario tests for the remaining active verification-spec scenarios.

Each test implements legal prefix stimulus, independent expected values from
the transaction ledger/FIFO model, real field/timing comparison through the
shared checker, and an explicit completion obligation.  Open contract items
(R-RESET-EDGE, R-RESET-DATA-OPEN, R-DOMAIN-LEGAL) stay open and are recorded as
observation/residual notes rather than being silently declared contract-passing.
"""

from __future__ import annotations

import random

import pytest

from transactions import InputOffer, LegalDomainError, Payload, Request


def make_payload(
    addr: int,
    vaddr: int,
    data: int,
    mask: int,
    wline: int,
) -> Payload:
    return Payload(addr=addr, vaddr=vaddr, data=data, mask=mask, wline=wline)


def req_payload(uid: int, *, tag: int = 0) -> Payload:
    """Deterministic distinct legal payload per UID with all five fields."""
    return make_payload(
        addr=(0x1000_0000_0000 + uid * 0x40 + tag) & ((1 << 48) - 1),
        vaddr=(0x2000_0000_0000 + uid * 0x80 + tag) & ((1 << 50) - 1),
        data=(
            0x0102_0304_0506_0708_090A_0B0C_0D0E_0F10
            ^ (uid * 0x1111_2222_3333_4444_5555_6666_7777_8889)
        )
        & ((1 << 128) - 1),
        mask=(0x1000 + uid * 0x0101 + tag) & 0xFFFF,
        wline=(uid & 1),
    )


def req(uid: int, *, credit: bool = True) -> Request:
    return Request(uid=uid, payload=req_payload(uid), credit=credit)


def random_payload(rng: random.Random) -> Payload:
    return Payload(
        addr=rng.getrandbits(48),
        vaddr=rng.getrandbits(50),
        data=rng.getrandbits(128),
        mask=rng.getrandbits(16),
        wline=rng.getrandbits(1),
    )


async def latest_snapshot(env):
    """Return the immutable pre-edge snapshot captured for the latest cycle."""
    transfer = await env.monitor.recv()
    return transfer.value


@pytest.mark.api
@pytest.mark.scenario("S-RESET-EDGE")
async def test_reset_edge_phase_observation(env):
    """Observation-only scenario S-RESET-EDGE (requirement R-RESET-EDGE, open).

    Legal stimulus:
      From two pre-states -- an idle queue and a queue holding one in-flight
      request -- assert and release reset through the environment driver,
      recording io_empty, io_fromDeqModule_0/1_ready, io_toSbuffer_req_0/1_valid
      and io_deqPtrMove_0/1 before, during and after each reset.

    Independent expected (open, observation only):
      Record all port values around reset and compare with the RTL-inferred
      asynchronous active-high behaviour; no phase is declared contract-passing
      until an independent reset contract is supplied.  The environment's
      public reset API aligns assertion/release at the falling-stable phase
      outside the rising edge; near-rising-edge phase drive, minimum contract
      hold cycles and post-release availability stay recorded gaps.

    Completion obligation:
      Observe both pre-states, record the effective edge observed, tested
      hold/release cycles and post-release new-UID completion, and keep
      R-RESET-EDGE open.
    """
    events = []

    # Pre-state 1: idle queue.
    await env.reset(cycles=1)
    await latest_snapshot(env)  # reset-high capture from the initial reset
    await env.cycle(None, ready=(0, 0))
    idle_before = await latest_snapshot(env)
    assert idle_before.reset == 0
    assert idle_before.empty == 1
    assert idle_before.out_valid == (0, 0)
    assert idle_before.in_ready == (1, 1)
    assert idle_before.deq_ptr_move == (0, 0)

    await env.reset(cycles=1)
    idle_during = await latest_snapshot(env)
    assert idle_during.reset == 1
    assert idle_during.empty == 1
    assert idle_during.out_valid == (0, 0)
    assert idle_during.in_ready == (1, 1)
    assert idle_during.deq_ptr_move == (0, 0)
    events.append(("idle", idle_before.tick, idle_during.tick))

    await env.cycle(None, ready=(0, 0))
    idle_after = await latest_snapshot(env)
    assert idle_after.reset == 0
    assert idle_after.empty == 1
    assert idle_after.out_valid == (0, 0)
    assert idle_after.in_ready == (1, 1)
    assert idle_after.deq_ptr_move == (0, 0)
    events[-1] = (*events[-1], idle_after.tick)

    # Idle pre-state, reset asserted/released near the rising edge (observation
    # only; R-RESET-EDGE remains open).
    await env.reset(cycles=1, phase="near_edge")
    idle_near_during = await latest_snapshot(env)
    assert idle_near_during.reset == 1
    assert idle_near_during.empty == 1
    assert idle_near_during.out_valid == (0, 0)
    assert idle_near_during.in_ready == (1, 1)
    assert idle_near_during.deq_ptr_move == (0, 0)
    await env.cycle(None, ready=(0, 0))
    idle_near_after = await latest_snapshot(env)
    assert idle_near_after.reset == 0
    assert idle_near_after.empty == 1
    events.append(("idle-near", idle_near_during.tick, idle_near_after.tick))

    # Pre-state 2: one in-flight request under output backpressure.
    await env.reset(cycles=1)
    await latest_snapshot(env)
    old = req(0, credit=False)
    await env.cycle(InputOffer(lane0=old), ready=(0, 0))
    await latest_snapshot(env)
    await env.cycle(None, ready=(0, 0))
    busy_before = await latest_snapshot(env)
    assert busy_before.reset == 0
    assert busy_before.empty == 0
    assert busy_before.out_valid == (1, 0)
    assert busy_before.out_payload[0] == old.payload
    assert busy_before.in_ready == (1, 0)
    assert busy_before.deq_ptr_move == (0, 0)
    assert env.queue_uids == (0,)

    await env.reset(cycles=1)
    busy_during = await latest_snapshot(env)
    assert busy_during.reset == 1
    assert busy_during.empty == 1
    assert busy_during.out_valid == (0, 0)
    assert busy_during.in_ready == (1, 1)
    assert busy_during.deq_ptr_move == (0, 0)
    assert env.queue_uids == ()
    assert env.cancelled_uids == (0,)
    assert env.completed == ()
    events.append(("in-flight", busy_before.tick, busy_during.tick))

    await env.cycle(None, ready=(0, 0))
    busy_after = await latest_snapshot(env)
    assert busy_after.reset == 0
    assert busy_after.empty == 1
    assert busy_after.out_valid == (0, 0)
    assert busy_after.in_ready == (1, 1)
    assert busy_after.deq_ptr_move == (0, 0)
    events[-1] = (*events[-1], busy_after.tick)

    # In-flight pre-state, reset asserted/released near the rising edge.
    await env.reset(cycles=1)
    await latest_snapshot(env)
    old_near = req(2, credit=True)
    await env.cycle(InputOffer(lane0=old_near), ready=(0, 0))
    await latest_snapshot(env)
    await env.cycle(None, ready=(0, 0))
    busy_near_before = await latest_snapshot(env)
    assert busy_near_before.out_valid == (1, 0)
    assert busy_near_before.out_payload[0] == old_near.payload
    assert env.queue_uids == (2,)
    await env.reset(cycles=1, phase="near_edge")
    busy_near_during = await latest_snapshot(env)
    assert busy_near_during.reset == 1
    assert busy_near_during.empty == 1
    assert busy_near_during.out_valid == (0, 0)
    assert busy_near_during.in_ready == (1, 1)
    assert busy_near_during.deq_ptr_move == (0, 0)
    assert env.queue_uids == ()
    assert env.cancelled_uids == (0, 2)
    assert env.completed == ()
    await env.cycle(None, ready=(0, 0))
    busy_near_after = await latest_snapshot(env)
    assert busy_near_after.reset == 0
    assert busy_near_after.empty == 1
    events.append(
        (
            "in-flight-near",
            busy_near_before.tick,
            busy_near_during.tick,
            busy_near_after.tick,
        )
    )

    # Post-release availability: a fresh UID accepted in the next cycle and
    # consumed exactly once with its saved credit.
    fresh = req(1, credit=True)
    result = await env.cycle(InputOffer(lane0=fresh), ready=(0, 0))
    assert result.accepted_lanes == (0,)
    await latest_snapshot(env)
    assert env.queue_uids == (1,)
    await env.cycle(None, ready=(1, 0))
    fire_snapshot = await latest_snapshot(env)
    assert fire_snapshot.out_valid == (1, 0)
    assert fire_snapshot.out_payload[0] == fresh.payload
    assert fire_snapshot.deq_ptr_move == (1, 0)
    assert [item.request.uid for item in env.completed] == [1]
    assert env.queue_uids == ()
    await env.cycle(None, ready=(0, 0))
    assert (await latest_snapshot(env)).empty == 1
    await env.finish()

    ledger = env.ledger()
    assert ledger["completed"] == 1
    assert ledger["cancelled"] == 2
    assert env.cancelled_uids == (0, 2)
    assert ledger["outstanding"] == 0
    print(
        "S-RESET-EDGE observation (R-RESET-EDGE open, not a contract PASS): "
        f"pre/during/post ticks={events}; reset assertion and release were "
        "driven through env.reset at both the falling-stable phase outside the "
        "rising edge and near the rising edge (assert just before a rising "
        "edge, release immediately after the held rising edge); cleared state "
        "was observed in both phases and new UIDs completed normally; contract "
        "minimum hold/release timing remains an open gap."
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESET-DATA")
async def test_reset_data_valid_lane_payload(env):
    """Scenario S-RESET-DATA (requirement R-RESET-DATA-OPEN, open).

    Legal stimulus:
      After reset release, observe invalid output lanes where
      io_toSbuffer_req_0/1_valid is 0 (empty queue and single-item queue),
      and the valid lane; then accept a new UID and consume it, comparing
      payload only on valid lanes.

    Independent expected:
      Valid-lane payload must match the independently saved input fields bit
      for bit; invalid-lane payload is not compared and remains open.

    Completion obligation:
      Compare every valid-lane payload and settle new UIDs; record the
      uncompared invalid-lane range as open.
    """
    await env.reset(cycles=1)
    await latest_snapshot(env)
    await env.cycle(None, ready=(0, 0))
    empty_snapshot = await latest_snapshot(env)
    assert empty_snapshot.out_valid == (0, 0)
    assert empty_snapshot.empty == 1
    invalid_empty = empty_snapshot.out_payload
    # Invalid lanes are intentionally not compared (R-RESET-DATA-OPEN).

    first = req(0, credit=True)
    result = await env.cycle(InputOffer(lane0=first), ready=(0, 0))
    assert result.accepted_lanes == (0,)
    await env.cycle(None, ready=(0, 0))
    one_snapshot = await latest_snapshot(env)
    assert one_snapshot.out_valid == (1, 0)
    # Valid lane payload must equal the independently saved input fields.
    assert one_snapshot.out_payload[0] == first.payload
    invalid_lane1 = one_snapshot.out_payload[1]

    await env.cycle(None, ready=(1, 0))
    fire_snapshot = await latest_snapshot(env)
    assert fire_snapshot.out_valid == (1, 0)
    assert fire_snapshot.out_payload[0] == first.payload
    assert fire_snapshot.deq_ptr_move == (1, 0)
    assert [item.request.uid for item in env.completed] == [0]
    assert env.queue_uids == ()

    await env.cycle(None, ready=(0, 0))
    drained_snapshot = await latest_snapshot(env)
    assert drained_snapshot.out_valid == (0, 0)
    assert drained_snapshot.empty == 1
    invalid_drained = drained_snapshot.out_payload

    second = req(1, credit=False)
    result2 = await env.cycle(InputOffer(lane0=second), ready=(0, 0))
    assert result2.accepted_lanes == (0,)
    await env.cycle(None, ready=(0, 0))
    second_hold = await latest_snapshot(env)
    assert second_hold.out_valid == (1, 0)
    assert second_hold.out_payload[0] == second.payload
    await env.cycle(None, ready=(1, 0))
    second_fire = await latest_snapshot(env)
    assert second_fire.out_valid == (1, 0)
    assert second_fire.out_payload[0] == second.payload
    assert second_fire.deq_ptr_move == (0, 0)
    assert [item.request.uid for item in env.completed] == [0, 1]
    assert env.queue_uids == ()
    await env.cycle(None, ready=(0, 0))
    assert (await latest_snapshot(env)).empty == 1
    await env.finish()

    ledger = env.ledger()
    assert ledger["completed"] == 2
    assert ledger["outstanding"] == 0
    assert ledger["checks"] == ledger["passed"]
    assert ledger["checks"] > 0
    print(
        "S-RESET-DATA valid-lane payload checks passed; open invalid-lane "
        f"payload observations (not compared): empty={invalid_empty}, "
        f"single-lane1={invalid_lane1}, drained={invalid_drained}; "
        "R-RESET-DATA-OPEN remains open."
    )


@pytest.mark.api
@pytest.mark.scenario("S-DOMAIN-STATIC")
async def test_static_legal_domain_rejection(env):
    """Scenario S-DOMAIN-STATIC (requirement R-DOMAIN-LEGAL, open).

    Legal stimulus:
      The adapter statically generates legal input-domain records and injects
      illegal samples: illegal valid prefix (lane1 valid without lane0),
      illegal ready prefix (ready1 without ready0), and over-wide payload
      fields.  Dynamic DUT execution uses only legal-prefix samples.

    Independent expected:
      Static self-checks reject every illegal sample and the dynamic record
      contains only legal prefixes; the ready-prefix contract source stays
      open until confirmed.

    Completion obligation:
      Confirm legal-domain generation and illegal-sample rejection; dynamic
      run uses only legal input; keep the ready-prefix contract gap recorded.
    """
    rejected: dict[str, str] = {}

    # Static illegal valid prefix: lane1 valid requires lane0 valid.
    with pytest.raises(LegalDomainError) as exc_valid:
        InputOffer(lane1=req(0, credit=True))
    assert "illegal input prefix" in str(exc_valid.value)
    rejected["illegal_valid_prefix"] = str(exc_valid.value)
    env.note_domain_event("illegal_valid_prefix_rejected")

    # Static lane1 credit contract and other offer-domain checks.
    with pytest.raises(LegalDomainError) as exc_credit:
        InputOffer(lane0=req(1), lane1=req(2, credit=False))
    assert "fixed true" in str(exc_credit.value)
    rejected["illegal_lane1_credit"] = str(exc_credit.value)
    with pytest.raises(LegalDomainError):
        InputOffer()
    with pytest.raises(LegalDomainError):
        InputOffer(lane0=req(3), lane1=req(3))

    # Static over-wide payload rejection for each of the five fields.
    overwide = {
        "addr": 1 << 48,
        "vaddr": 1 << 50,
        "data": 1 << 128,
        "mask": 1 << 16,
        "wline": 2,
    }
    base = {"addr": 0, "vaddr": 0, "data": 0, "mask": 0, "wline": 0}
    for field, bad in overwide.items():
        kwargs = dict(base)
        kwargs[field] = bad
        with pytest.raises(LegalDomainError) as exc_payload:
            Payload(**kwargs)
        assert field in str(exc_payload.value)
        rejected[f"overwide_{field}"] = str(exc_payload.value)
    with pytest.raises(LegalDomainError):
        Payload(addr=-1, vaddr=0, data=0, mask=0, wline=0)
    with pytest.raises(LegalDomainError):
        Payload(addr=True, vaddr=0, data=0, mask=0, wline=0)
    env.note_domain_event("overwide_payload_rejected")

    # Dynamic run record: every driven record is checked against the legal
    # domain before reaching the DUT; none of the static rejections above are
    # replayed as DUT functional probes.
    legal_records: list[tuple[object, tuple[int, int]]] = []

    def check_legal_record(offer, ready):
        if offer is not None:
            assert offer.lane1 is None or offer.lane0 is not None
            assert offer.lane1 is None or offer.lane1.credit is True
            uids = [request.uid for _, request in offer.lanes]
            assert len(uids) == len(set(uids))
        assert not (ready[1] and not ready[0])
        legal_records.append((offer, tuple(ready)))

    await env.reset(cycles=1)
    await latest_snapshot(env)

    # Illegal ready prefix is rejected statically before any pin write.
    with pytest.raises(LegalDomainError) as exc_ready:
        env.set_ready(0, 1)
    assert "io_toSbuffer_req_1_ready requires io_toSbuffer_req_0_ready" in str(
        exc_ready.value
    )
    rejected["illegal_ready_prefix"] = str(exc_ready.value)
    env.note_domain_event("illegal_ready_prefix_rejected")
    with pytest.raises(LegalDomainError) as exc_cycle:
        await env.cycle(None, ready=(0, 1))
    assert "io_toSbuffer_req_1_ready requires io_toSbuffer_req_0_ready" in str(
        exc_cycle.value
    )

    r0 = req(0, credit=False)
    r1 = req(1, credit=True)
    r2 = req(2, credit=True)

    offer0 = InputOffer(lane0=r0)
    check_legal_record(offer0, (0, 0))
    result0 = await env.cycle(offer0, ready=(0, 0))
    assert result0.accepted_lanes == (0,)
    await latest_snapshot(env)

    check_legal_record(None, (0, 0))
    await env.cycle(None, ready=(0, 0))
    hold0 = await latest_snapshot(env)
    assert hold0.in_ready == (1, 0)

    check_legal_record(None, (1, 0))
    await env.cycle(None, ready=(1, 0))
    fire0 = await latest_snapshot(env)
    assert fire0.deq_ptr_move == (0, 0)
    assert [item.request.uid for item in env.completed] == [0]
    assert env.queue_uids == ()

    offer1 = InputOffer(lane0=r1, lane1=r2)
    check_legal_record(offer1, (0, 0))
    result1 = await env.cycle(offer1, ready=(0, 0))
    assert result1.accepted_lanes == (0, 1)
    await latest_snapshot(env)

    check_legal_record(None, (0, 0))
    await env.cycle(None, ready=(0, 0))
    hold1 = await latest_snapshot(env)
    assert hold1.out_valid == (1, 1)

    check_legal_record(None, (1, 1))
    await env.cycle(None, ready=(1, 1))
    fire1 = await latest_snapshot(env)
    assert fire1.deq_ptr_move == (1, 1)
    assert [item.request.uid for item in env.completed] == [0, 1, 2]
    assert env.queue_uids == ()

    check_legal_record(None, (0, 0))
    await env.cycle(None, ready=(0, 0))
    assert (await latest_snapshot(env)).empty == 1
    await env.finish()

    ledger = env.ledger()
    assert ledger["accepted"] == 3
    assert ledger["completed"] == 3
    assert ledger["outstanding"] == 0
    assert ledger["checks"] == ledger["passed"]
    assert all(ready in ((0, 0), (1, 0), (1, 1)) for _, ready in legal_records)
    print(
        "S-DOMAIN-STATIC static rejections: "
        + ", ".join(sorted(rejected))
        + f"; dynamic legal records={len(legal_records)}; ready-prefix "
        "contract source has no Sbuffer contract in workspace "
        "(R-DOMAIN-LEGAL gap remains open)."
    )


@pytest.mark.api
@pytest.mark.scenario("S-CREDIT-SPLIT-SEPARATE")
async def test_credit_split_separate_cycles(env):
    """Scenario S-CREDIT-SPLIT-SEPARATE (requirement R-CREDIT-SPLIT).

    Legal stimulus:
      First accept a lane0 credit=false first-half request via
      io_fromDeqModule_0 and consume it, then in a later cycle accept the
      second-half request (credit fixed true) on lane1 together with a legal
      prefix companion on lane0, and consume it.  A second pair additionally
      consumes the second half after lane0 compaction so credit ownership is
      checked across separate cycles and compaction.

    Independent expected:
      First-half consume cycles have io_deqPtrMove_0=0; the second-half
      consume cycle has pulse matching its saved credit (lane1 pulse 1, or
      lane0 pulse 1 after compaction); each pair totals exactly one pulse.

    Completion obligation:
      Both halves really consumed; total pulses equal independent credit sum
      of 1 per pair; final io_empty=1.
    """
    await env.reset(cycles=1)
    await latest_snapshot(env)
    pulse_total = 0

    # Pair 1: first half uid=0 credit=false; second half uid=1 credit=true on
    # lane1; prefix companion uid=2 credit=false on lane0 keeps pair sum 1.
    half0 = req(0, credit=False)
    result0 = await env.cycle(InputOffer(lane0=half0), ready=(0, 0))
    assert result0.accepted_lanes == (0,)
    await latest_snapshot(env)
    await env.cycle(None, ready=(0, 0))
    held0 = await latest_snapshot(env)
    assert held0.out_valid == (1, 0)
    assert held0.out_payload[0] == half0.payload
    assert held0.deq_ptr_move == (0, 0)
    await env.cycle(None, ready=(1, 0))
    fire0 = await latest_snapshot(env)
    assert fire0.out_valid == (1, 0)
    assert fire0.out_payload[0] == half0.payload
    assert fire0.deq_ptr_move == (0, 0)
    pulse_total += sum(fire0.deq_ptr_move)
    assert [item.request.uid for item in env.completed] == [0]
    assert env.queue_uids == ()

    companion1 = req(2, credit=False)
    half1 = req(1, credit=True)
    result1 = await env.cycle(
        InputOffer(lane0=companion1, lane1=half1), ready=(0, 0)
    )
    assert result1.accepted_lanes == (0, 1)
    await latest_snapshot(env)
    assert env.queue_uids == (2, 1)
    await env.cycle(None, ready=(0, 0))
    held1 = await latest_snapshot(env)
    assert held1.out_valid == (1, 1)
    assert held1.out_payload == (companion1.payload, half1.payload)
    assert held1.deq_ptr_move == (0, 0)
    await env.cycle(None, ready=(1, 1))
    fire1 = await latest_snapshot(env)
    assert fire1.out_valid == (1, 1)
    assert fire1.out_ready == (1, 1)
    assert fire1.out_payload == (companion1.payload, half1.payload)
    assert fire1.deq_ptr_move == (0, 1)
    pulse_total += sum(fire1.deq_ptr_move)
    assert [item.request.uid for item in env.completed] == [0, 2, 1]
    assert env.queue_uids == ()
    assert pulse_total == 1

    # Pair 2: second half after separate lane0 consumption and compaction.
    half2 = req(3, credit=False)
    result2 = await env.cycle(InputOffer(lane0=half2), ready=(0, 0))
    assert result2.accepted_lanes == (0,)
    await latest_snapshot(env)
    await env.cycle(None, ready=(0, 0))
    held2 = await latest_snapshot(env)
    assert held2.out_payload[0] == half2.payload
    assert held2.deq_ptr_move == (0, 0)
    await env.cycle(None, ready=(1, 0))
    fire2 = await latest_snapshot(env)
    assert fire2.out_payload[0] == half2.payload
    assert fire2.deq_ptr_move == (0, 0)
    pulse_total += sum(fire2.deq_ptr_move)
    assert [item.request.uid for item in env.completed] == [0, 2, 1, 3]

    companion2 = req(5, credit=False)
    half3 = req(4, credit=True)
    result3 = await env.cycle(
        InputOffer(lane0=companion2, lane1=half3), ready=(0, 0)
    )
    assert result3.accepted_lanes == (0, 1)
    await latest_snapshot(env)
    assert env.queue_uids == (5, 4)
    await env.cycle(None, ready=(1, 0))
    fire3 = await latest_snapshot(env)
    assert fire3.out_valid == (1, 1)
    assert fire3.out_payload == (companion2.payload, half3.payload)
    assert fire3.deq_ptr_move == (0, 0)
    pulse_total += sum(fire3.deq_ptr_move)
    assert [item.request.uid for item in env.completed] == [0, 2, 1, 3, 5]
    assert env.queue_uids == (4,)

    await env.cycle(None, ready=(0, 0))
    compacted = await latest_snapshot(env)
    assert compacted.out_valid == (1, 0)
    assert compacted.out_payload[0] == half3.payload
    await env.cycle(None, ready=(1, 0))
    fire4 = await latest_snapshot(env)
    assert fire4.out_valid == (1, 0)
    assert fire4.out_payload[0] == half3.payload
    assert fire4.deq_ptr_move == (1, 0)
    pulse_total += sum(fire4.deq_ptr_move)
    assert [item.request.uid for item in env.completed] == [0, 2, 1, 3, 5, 4]
    assert env.queue_uids == ()
    assert pulse_total == 2

    await env.cycle(None, ready=(0, 0))
    assert (await latest_snapshot(env)).empty == 1
    await env.finish()
    ledger = env.ledger()
    assert ledger["accepted"] == 6
    assert ledger["completed"] == 6
    assert ledger["outstanding"] == 0
    assert ledger["checks"] == ledger["passed"]
    assert pulse_total == 2  # independent credit sum: uid 1 and uid 4 only


@pytest.mark.random
@pytest.mark.scenario("S-CONCURRENT-CONSERVE")
async def test_concurrent_random_uid_conservation(env, request, record_property):
    """Scenario S-CONCURRENT-CONSERVE (requirement R-CONCURRENT-CONSERVE).

    Legal stimulus:
      Use legal-prefix constrained-random traffic with the recorded native
      seed: each cycle upstream randomly generates 0/1/2 requests under the
      lane0 prefix rule with distinguishable payload/credit, rejected lane1 is
      re-presented on lane0 next cycle, and downstream randomly applies legal
      ready prefixes; after the window drain with ready=(1,1).

    Independent expected:
      Per cycle accepted UID ledger equals completed UIDs plus live UIDs,
      output order matches acceptance order, and all accepted UIDs complete
      exactly once with final io_empty=1.

    Completion obligation:
      Record the seed and per-cycle UID conservation until drained; every
      accepted UID consumed exactly once and final io_empty=1.
    """
    seed = int(request.config.getoption("--toffee-ut-seed"))
    record_property("scenario_seed", seed)
    rng = random.Random(seed)

    await env.reset(cycles=1)
    await latest_snapshot(env)

    next_uid = 0
    pending: list[Request] = []
    window_cycles = 64
    traffic_cycles = 0
    max_queue_seen = 0
    offer_choices = ("idle", "lane0", "dual")
    ready_choices = ((0, 0), (1, 0), (1, 1))

    def new_request(*, credit: bool | None = None) -> Request:
        nonlocal next_uid
        new_req = Request(
            uid=next_uid,
            payload=random_payload(rng),
            credit=rng.choice((False, True)) if credit is None else credit,
        )
        next_uid += 1
        return new_req

    for _ in range(window_cycles):
        if not pending:
            mode = rng.choice(offer_choices)
            if mode == "lane0":
                pending.append(new_request())
            elif mode == "dual":
                pending.append(new_request())
                # Lane 1 has no credit pin; its credit is fixed true.
                pending.append(new_request(credit=True))

        if pending:
            if len(pending) >= 2:
                offer = InputOffer(lane0=pending[0], lane1=pending[1])
            else:
                offer = InputOffer(lane0=pending[0])
        else:
            offer = None
        ready = rng.choice(ready_choices)
        before_len = len(env.queue_uids)

        result = await env.cycle(offer, ready=ready)
        snapshot = await latest_snapshot(env)

        expected_valid = (
            1 if before_len >= 1 else 0,
            1 if before_len >= 2 else 0,
        )
        assert snapshot.out_valid == expected_valid
        assert snapshot.empty == (1 if before_len == 0 else 0)
        d = sum(
            1
            for lane in (0, 1)
            if expected_valid[lane] and snapshot.out_ready[lane]
        )
        capacity = 2 - before_len + d
        assert snapshot.in_ready == (
            1 if capacity >= 1 else 0,
            1 if capacity >= 2 else 0,
        )
        accepted_now = len(result.accepted)
        assert accepted_now == sum(
            1
            for lane in (0, 1)
            if snapshot.in_valid[lane] and snapshot.in_ready[lane]
        )
        if accepted_now:
            traffic_cycles += 1
            # Accepted lanes are a prefix of the offered pending order; the
            # rejected tail stays pending and is re-presented as lane0 next.
            assert [r.uid for r in result.accepted] == [
                r.uid for r in pending[:accepted_now]
            ]
            del pending[:accepted_now]
        assert len(env.accepted_uids) == len(env.completed_uids) + len(
            env.queue_uids
        )
        assert (
            env.accepted_uids[: len(env.completed_uids)] == env.completed_uids
        )
        max_queue_seen = max(max_queue_seen, len(env.queue_uids))

    # Fair drain after the random window.
    drain_guard = 0
    while pending or env.queue_uids:
        if pending:
            if len(pending) >= 2:
                offer = InputOffer(lane0=pending[0], lane1=pending[1])
            else:
                offer = InputOffer(lane0=pending[0])
        else:
            offer = None
        before_len = len(env.queue_uids)
        result = await env.cycle(offer, ready=(1, 1))
        snapshot = await latest_snapshot(env)
        assert snapshot.out_valid == (
            1 if before_len >= 1 else 0,
            1 if before_len >= 2 else 0,
        )
        assert snapshot.empty == (1 if before_len == 0 else 0)
        if pending:
            assert result.accepted_lanes == (0, 1)[: len(result.accepted_lanes)]
            assert len(result.accepted) >= 1
            assert [r.uid for r in result.accepted] == [
                r.uid for r in pending[: len(result.accepted)]
            ]
            del pending[: len(result.accepted)]
        assert len(env.accepted_uids) == len(env.completed_uids) + len(
            env.queue_uids
        )
        assert (
            env.accepted_uids[: len(env.completed_uids)] == env.completed_uids
        )
        drain_guard += 1
        assert drain_guard <= 32

    await env.cycle(None, ready=(0, 0))
    final_snapshot = await latest_snapshot(env)
    assert final_snapshot.empty == 1
    assert final_snapshot.out_valid == (0, 0)
    assert final_snapshot.deq_ptr_move == (0, 0)
    await env.finish()

    ledger = env.ledger()
    assert ledger["offered"] == ledger["accepted"]
    assert ledger["accepted"] == ledger["completed"]
    assert ledger["cancelled"] == 0
    assert ledger["outstanding"] == 0
    assert ledger["checks"] == ledger["passed"]
    assert ledger["checks"] > 0
    assert ledger["accepted"] >= 10
    print(
        f"S-CONCURRENT-CONSERVE seed={seed} window={window_cycles} "
        f"traffic_cycles={traffic_cycles} accepted={ledger['accepted']} "
        f"completed={ledger['completed']} max_queue={max_queue_seen}"
    )


@pytest.mark.random
@pytest.mark.scenario("S-CONCURRENT-THROUGHPUT")
async def test_concurrent_sustained_throughput(env, request, record_property):
    """Scenario S-CONCURRENT-THROUGHPUT (requirement R-CONCURRENT-THROUGHPUT).

    Legal stimulus:
      Downstream continuously drives ready=(1,1); upstream presents legal
      prefix traffic (lane0+lane1) with fresh UIDs for a 12-cycle window and
      then drains.

    Independent expected:
      Each window cycle io_fromDeqModule_0/1_ready with input valid decides
      accepts, io_toSbuffer_req_0/1_valid with ready decides consumes; an
      independent count model checks per-cycle accept/consume/remainder
      conservation with no unjustified stalls; after the window all in-flight
      UIDs drain and io_empty=1.

    Completion obligation:
      Verify per-cycle window conservation with no unjustified stalls and
      final drain to io_empty=1.
    """
    seed = int(request.config.getoption("--toffee-ut-seed"))
    record_property("scenario_seed", seed)
    rng = random.Random(seed)

    await env.reset(cycles=1)
    await latest_snapshot(env)

    window = 12
    next_uid = 0
    accepted_total = 0
    completed_total = 0
    last_lane0_credit = False

    for cycle_index in range(window):
        before_len = len(env.queue_uids)
        last_lane0_credit = rng.choice((False, True))
        r0 = Request(
            uid=next_uid,
            payload=random_payload(rng),
            credit=last_lane0_credit,
        )
        r1 = Request(uid=next_uid + 1, payload=random_payload(rng), credit=True)
        next_uid += 2
        offer = InputOffer(lane0=r0, lane1=r1)

        result = await env.cycle(offer, ready=(1, 1))
        snapshot = await latest_snapshot(env)

        expected_valid = (
            1 if before_len >= 1 else 0,
            1 if before_len >= 2 else 0,
        )
        assert snapshot.out_ready == (1, 1)
        assert snapshot.out_valid == expected_valid
        assert snapshot.empty == (1 if before_len == 0 else 0)
        d = sum(
            1
            for lane in (0, 1)
            if expected_valid[lane] and snapshot.out_ready[lane]
        )
        capacity = 2 - before_len + d
        assert snapshot.in_ready == (
            1 if capacity >= 1 else 0,
            1 if capacity >= 2 else 0,
        )
        assert snapshot.in_valid == (1, 1)
        # Continuous ready and legal prefix traffic: no justification for a
        # stall, both inputs must be accepted every window cycle.
        assert result.accepted_lanes == (0, 1)
        accepted_now = len(result.accepted)
        completed_before = completed_total
        completed_total = len(env.completed)
        completed_now = completed_total - completed_before
        assert completed_now == d
        accepted_total += accepted_now
        assert accepted_now == 2
        assert accepted_total == completed_total + len(env.queue_uids)
        assert env.accepted_uids[: len(env.completed_uids)] == env.completed_uids
        if cycle_index >= 1:
            assert snapshot.out_valid == (1, 1)
            assert d == 2
            assert snapshot.in_ready == (1, 1)

    assert len(env.queue_uids) == 2
    assert completed_total == 2 * (window - 1)

    # Drain the two remaining in-flight UIDs after the continuous window.
    await env.cycle(None, ready=(1, 1))
    drain_snapshot = await latest_snapshot(env)
    assert drain_snapshot.out_valid == (1, 1)
    assert drain_snapshot.deq_ptr_move == (int(last_lane0_credit), 1)
    completed_total = len(env.completed)
    assert completed_total == 2 * window
    assert env.queue_uids == ()
    assert env.accepted_uids[: len(env.completed_uids)] == env.completed_uids

    await env.cycle(None, ready=(0, 0))
    final_snapshot = await latest_snapshot(env)
    assert final_snapshot.empty == 1
    assert final_snapshot.out_valid == (0, 0)
    assert final_snapshot.deq_ptr_move == (0, 0)
    await env.finish()

    ledger = env.ledger()
    assert ledger["offered"] == 2 * window
    assert ledger["accepted"] == 2 * window
    assert ledger["completed"] == 2 * window
    assert ledger["cancelled"] == 0
    assert ledger["outstanding"] == 0
    assert ledger["checks"] == ledger["passed"]
    assert ledger["checks"] > 0
    print(
        f"S-CONCURRENT-THROUGHPUT seed={seed} window={window} "
        f"accepted={accepted_total} completed={completed_total} stalls=0"
    )
