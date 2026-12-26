"""Constrained-random scenario tests for LoadQueueReplay.

Each test derives its stimulus choices from the seed that the `native_dut`
fixture declares and passes to the Verilator constructor.  Every replay response
is compared against the independent transaction ledger's expected payload and
all accepted UIDs are settled before `finish(require_settled=True)`.
"""

from __future__ import annotations

import random
from dataclasses import replace

import pytest

from env.transactions import (
    CAUSE_BC,
    CAUSE_DM,
    CAUSE_DR,
    CAUSE_FF,
    CAUSE_NK,
    CAUSE_TM,
    CAUSE_UNCACHE,
    CAUSE_WF,
    LOAD_QUEUE_REPLAY_SIZE,
    REPLAY_PAYLOAD_FIELDS,
    RobPtr,
    SqPtr,
)
from _lqr_support import (
    assert_slots_never_selected,
    build_enq,
    collect_fires,
    complete_all,
    completion_request,
    drive_with_raw,
    expect_slot_fire,
    fill_slots,
    owner_alloc_seq,
    owner_alloc_values,
    pulse,
    pulse_redirect,
    redirect_ports,
    reset_env,
)

DIRECT_CAUSES = (CAUSE_DR, CAUSE_WF, CAUSE_BC, CAUSE_NK)


@pytest.fixture
def rng(request, native_dut):
    """Reproducible RNG bound to the seed declared by the native fixture."""
    properties = dict(request.node.user_properties)
    seed = properties.get("toffee_ut_seed")
    assert isinstance(seed, int), "native_dut fixture did not declare a seed"
    return random.Random(seed)


def _random_uop(rng):
    return {
        "exception_vec_23": rng.randrange(2),
        "exception_vec_19": rng.randrange(2),
        "exception_vec_15": rng.randrange(2),
        "exception_vec_7": rng.randrange(2),
        "exception_vec_6": rng.randrange(2),
        "is_rvc": rng.randrange(2),
        "ftq_ptr_flag": rng.randrange(2),
        "ftq_ptr_value": rng.randrange(64),
        "ftq_offset": rng.randrange(32),
        "fu_op_type": rng.randrange(1 << 12),
        "rf_wen": rng.randrange(2),
        "fp_wen": rng.randrange(2),
        "vec_wen": rng.randrange(2),
        "v0_wen": rng.randrange(2),
        "pdest": rng.randrange(256),
        "store_set_hit": rng.randrange(2),
        "wait_sq_idx": SqPtr(rng.randrange(2), rng.randrange(2), rng.randrange(64)),
        "load_wait_bit": rng.randrange(2),
        "load_wait_strict": rng.randrange(2),
        "sq_idx": SqPtr(rng.randrange(2), rng.randrange(2), rng.randrange(64)),
    }


def _random_payload(rng, *, isvec=None):
    vec = rng.randrange(2) if isvec is None else isvec
    return {
        "vaddr": rng.randrange(1 << 50),
        "mask": rng.randrange(1 << 16),
        "nc": rng.randrange(2),
        "isvec": vec,
        "aligned_type": rng.randrange(8),
        "mshr_id": rng.randrange(16),
        "handled_by_mshr": rng.randrange(2),
        "uop_overrides": _random_uop(rng),
    }


async def _enqueue_all_random(env, items, rng, *, ready=(0, 0, 0)):
    pending = list(items)
    outcomes = []
    while pending:
        batch = pending[:3]
        reqs = []
        for lane, (slot, alloc) in enumerate(batch):
            cause = rng.choice(DIRECT_CAUSES)
            payload = _random_payload(rng)
            # Keep the stored MSHR id unambiguous for slots that may be reused.
            payload["handled_by_mshr"] = 1
            reqs.append(
                build_enq(
                    slot, alloc.rob_idx, alloc.lq_idx, cause, lane=lane, **payload
                )
            )
        out = await env.drive_cycle(enqs=reqs, ready=ready)
        for lane in range(len(batch)):
            assert out.enq_events[lane].accepted, (
                f"enqueue rejected for slot {batch[lane][0]}"
            )
        outcomes.append(out)
        pending = pending[3:]
    return outcomes


def _need_flush(rob_flag, rob_value, rob_former, redirect):
    """Independent RobPtr.needFlush ring-suffix/former/level contract."""
    if not redirect:
        return False
    same = rob_flag == redirect["flag"] and rob_value == redirect["value"]
    after = bool(
        rob_flag ^ redirect["flag"] ^ (1 if rob_value > redirect["value"] else 0)
    )
    former_term = bool(same and not rob_former and redirect["is_former"])
    exact = bool(same and rob_former == redirect["is_former"])
    if redirect["level"]:
        return exact or after or former_term
    return after or former_term


@pytest.mark.random
@pytest.mark.scenario("SC-HOLD-BACKPRESSURE-STABLE")
async def test_random_hold_backpressure_payload(env, rng):
    await reset_env(env)
    items = await fill_slots(env, 6, uid_start=1, ready=(0, 0, 0))
    await _enqueue_all_random(env, items, rng, ready=(0, 0, 0))
    eligible = {slot for slot, _ in items}
    held = {}
    hold_age = {}
    awaiting_refeed = []
    stats = {"hold_cycles": 0, "fires": 0}

    def process(out, ready):
        sample = out.sample
        fired_lane = {}
        for response in out.responses:
            slot = response.replay_queue_idx
            assert slot in eligible, f"unexpected/duplicate replay for slot {slot}"
            assert response.lane == slot % 3
            env.check_replay(response, slot=slot)
            eligible.discard(slot)
            awaiting_refeed.append(slot)
            fired_lane[response.lane] = slot
            stats["fires"] += 1
        for lane in range(3):
            valid = sample.output(f"io_replay_{lane}_valid")
            idx = sample.output(f"io_replay_{lane}_bits_replayQueueIdx")
            if valid and not ready[lane]:
                snapshot = {
                    name: sample.output(f"io_replay_{lane}_bits_{name}")
                    for name in REPLAY_PAYLOAD_FIELDS
                }
                snapshot["replayQueueIdx"] = idx
                if lane in held:
                    prev_idx, prev_snapshot = held[lane]
                    assert prev_idx == idx, (
                        f"lane {lane} changed held slot under backpressure"
                    )
                    assert snapshot == prev_snapshot, (
                        f"lane {lane} payload changed under backpressure"
                    )
                    hold_age[lane] = hold_age.get(lane, 1) + 1
                else:
                    held[lane] = (idx, snapshot)
                    hold_age[lane] = 1
                stats["hold_cycles"] += 1
            elif valid and ready[lane]:
                assert fired_lane.get(lane) == idx, (
                    f"lane {lane} fired slot {fired_lane.get(lane)} but held {idx}"
                )
                if lane in held:
                    prev_idx, prev_snapshot = held[lane]
                    assert prev_idx == idx
                    snapshot = {
                        name: sample.output(f"io_replay_{lane}_bits_{name}")
                        for name in REPLAY_PAYLOAD_FIELDS
                    }
                    snapshot["replayQueueIdx"] = idx
                    assert snapshot == prev_snapshot, (
                        f"lane {lane} changed payload before fire"
                    )
                held.pop(lane, None)
                hold_age.pop(lane, None)
            else:
                assert lane not in held, (
                    f"lane {lane} dropped valid under backpressure"
                )
        for lane in fired_lane:
            held.pop(lane, None)
            hold_age.pop(lane, None)

    last_out = None
    for _ in range(45):
        enqs = []
        if awaiting_refeed and rng.random() < 0.55:
            slot = rng.choice(awaiting_refeed)
            awaiting_refeed.remove(slot)
            alloc = next(a for s, a in items if s == slot)
            payload = _random_payload(rng, isvec=0)
            req = build_enq(
                slot,
                alloc.rob_idx,
                alloc.lq_idx,
                rng.choice(DIRECT_CAUSES),
                lane=rng.randrange(3),
                is_load_replay=1,
                need_rep=1,
                **payload,
            )
            enqs.append(req)
        ready = []
        for lane in range(3):
            if lane in held and hold_age.get(lane, 0) >= 3:
                ready.append(1)
            else:
                ready.append(1 if rng.random() < 0.35 else 0)
        out = await env.drive_cycle(enqs=enqs, ready=tuple(ready))
        if enqs:
            assert out.enq_events[0].accepted
            assert out.enq_events[0].kind == "refeed"
            eligible.add(enqs[0].sched_index)
        process(out, tuple(ready))
        last_out = out
    assert last_out is not None
    assert stats["hold_cycles"] >= 4, "no multi-cycle backpressure hold observed"
    assert stats["fires"] >= 6, f"too few fires: {stats['fires']}"

    for _ in range(160):
        if not eligible:
            break
        out = await env.drive_cycle(ready=(1, 1, 1))
        process(out, (1, 1, 1))
    assert not eligible, f"slots still eligible after drain: {sorted(eligible)}"
    outstanding = set(env.ledger.outstanding_slots())
    assert set(env.ledger.scheduled_slots()) == outstanding, (
        "drain did not schedule every outstanding slot"
    )
    await complete_all(env, sorted(outstanding))
    assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("SC-BANK-PARALLEL-3LANE")
async def test_random_parallel_3lane_backpressure(env, rng):
    await reset_env(env)
    items = await fill_slots(env, 12, uid_start=1, ready=(0, 0, 0))
    groups = {0: [], 1: [], 2: []}
    for slot, alloc in items:
        groups[slot % 3].append((slot, alloc))
    for bank in range(3):
        assert groups[bank], f"no allocated slot in bank {bank}"
    await _enqueue_all_random(env, items, rng, ready=(0, 0, 0))
    eligible = {slot for slot, _ in items}
    awaiting_refeed = []
    lanes_fired = {0: 0, 1: 0, 2: 0}
    multi_fire_cycles = 0

    def process(out, ready):
        nonlocal multi_fire_cycles
        sample = out.sample
        fired = {}
        for response in out.responses:
            slot = response.replay_queue_idx
            assert slot in eligible, f"unexpected/duplicate replay for slot {slot}"
            assert response.lane == slot % 3
            assert ready[response.lane] == 1
            env.check_replay(response, slot=slot)
            eligible.discard(slot)
            awaiting_refeed.append(slot)
            fired[response.lane] = slot
            lanes_fired[response.lane] += 1
        if len(fired) >= 2:
            multi_fire_cycles += 1
        for lane in range(3):
            valid = sample.output(f"io_replay_{lane}_valid")
            if valid and not ready[lane]:
                idx = sample.output(f"io_replay_{lane}_bits_replayQueueIdx")
                assert idx in eligible, f"held slot {idx} not eligible on lane {lane}"
            if valid and ready[lane]:
                assert lane in fired, f"valid+ready on lane {lane} did not fire"
        return fired

    # Force one all-bank parallel selection/fire before random ready patterns.
    last_out = None
    for _ in range(8):
        last_out = await env.drive_cycle(ready=(0, 0, 0))
        if all(
            last_out.sample.output(f"io_replay_{lane}_valid") == 1
            for lane in range(3)
        ):
            break
    assert all(
        last_out.sample.output(f"io_replay_{lane}_valid") == 1 for lane in range(3)
    ), "all three banks did not present a valid candidate"
    out = await env.drive_cycle(ready=(1, 1, 1))
    fired = process(out, (1, 1, 1))
    assert set(fired) == {0, 1, 2}, f"parallel fire missing lanes: {fired}"

    for _ in range(60):
        enqs = []
        if awaiting_refeed and rng.random() < 0.6:
            slot = rng.choice(awaiting_refeed)
            awaiting_refeed.remove(slot)
            alloc = next(a for s, a in items if s == slot)
            payload = _random_payload(rng, isvec=0)
            req = build_enq(
                slot,
                alloc.rob_idx,
                alloc.lq_idx,
                rng.choice(DIRECT_CAUSES),
                lane=rng.randrange(3),
                is_load_replay=1,
                need_rep=1,
                **payload,
            )
            enqs.append(req)
        ready = tuple(1 if rng.random() < 0.55 else 0 for _ in range(3))
        out = await env.drive_cycle(enqs=enqs, ready=ready)
        if enqs:
            assert out.enq_events[0].accepted
            assert out.enq_events[0].kind == "refeed"
            eligible.add(enqs[0].sched_index)
        process(out, ready)

    for _ in range(200):
        if not eligible:
            break
        out = await env.drive_cycle(ready=(1, 1, 1))
        process(out, (1, 1, 1))
    assert not eligible, f"slots still eligible after drain: {sorted(eligible)}"
    assert all(lanes_fired[lane] > 0 for lane in range(3)), (
        f"not all lanes fired: {lanes_fired}"
    )
    assert multi_fire_cycles >= 1
    outstanding = set(env.ledger.outstanding_slots())
    assert set(env.ledger.scheduled_slots()) == outstanding
    await complete_all(env, sorted(outstanding))
    assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("SC-HOLD-SEND-AND-RELOAD")
async def test_random_hold_send_reload(env, rng):
    await reset_env(env)

    def _alloc(seq_i, lane):
        return owner_alloc_values(
            lane, rob_value=0x10 + seq_i, lq_value=0x40 + seq_i
        )

    items = await fill_slots(
        env, 9, uid_start=1, ready=(0, 0, 0), alloc_factory=_alloc
    )
    alloc_by_slot = {slot: alloc for slot, alloc in items}
    await _enqueue_all_random(env, items, rng, ready=(0, 0, 0))
    eligible = {slot for slot, _ in items}

    for _ in range(8):
        last = await env.drive_cycle(ready=(0, 0, 0))
        if all(
            last.sample.output(f"io_replay_{lane}_valid") == 1
            for lane in range(3)
        ):
            break
    assert all(
        last.sample.output(f"io_replay_{lane}_valid") == 1 for lane in range(3)
    ), "expected held s1 on all three lanes"

    for _ in range(55):
        held_lanes = [
            lane
            for lane in range(3)
            if last.sample.output(f"io_replay_{lane}_valid") == 1
        ]
        action = rng.random()
        if held_lanes and action < 0.25:
            lane = rng.choice(held_lanes)
            victim = last.sample.output(f"io_replay_{lane}_bits_replayQueueIdx")
            alloc = alloc_by_slot[victim]
            redirect = {
                "valid": 1,
                "level": 1,
                "flag": alloc.rob_idx.flag,
                "value": alloc.rob_idx.value,
                "is_former": rng.randrange(2),
            }
            before = set(env.ledger.outstanding_slots())
            expected_cancel = {
                s
                for s in before
                if _need_flush(
                    alloc_by_slot[s].rob_idx.flag,
                    alloc_by_slot[s].rob_idx.value,
                    alloc_by_slot[s].rob_idx.is_former,
                    redirect,
                )
            }
            assert victim in expected_cancel
            raw = redirect_ports(
                RobPtr(
                    flag=redirect["flag"],
                    value=redirect["value"],
                    is_former=redirect["is_former"],
                ),
                level=1,
            )
            out = await drive_with_raw(env, ready=(0, 0, 0), raw=raw)
            after = set(env.ledger.outstanding_slots())
            assert before - after == expected_cancel, (
                f"redirect cancel set {before - after} != {expected_cancel}"
            )
            eligible -= expected_cancel
            for check_lane in range(3):
                if last.sample.output(f"io_replay_{check_lane}_valid") == 1:
                    prev_slot = last.sample.output(
                        f"io_replay_{check_lane}_bits_replayQueueIdx"
                    )
                    if prev_slot in expected_cancel:
                        assert (
                            out.sample.output(f"io_replay_{check_lane}_valid") == 0
                        ), f"canceled slot {prev_slot} still valid"
                    else:
                        assert (
                            out.sample.output(f"io_replay_{check_lane}_valid") == 1
                        ), f"non-canceled held lane {check_lane} dropped valid"
                        assert (
                            out.sample.output(
                                f"io_replay_{check_lane}_bits_replayQueueIdx"
                            )
                            == prev_slot
                        )
            last = out
            continue
        if action < 0.40:
            nonmatch = RobPtr(flag=0, value=0x80, is_former=0)
            before = set(env.ledger.outstanding_slots())
            out = await drive_with_raw(
                env, ready=(0, 0, 0), raw=redirect_ports(nonmatch, level=1)
            )
            assert set(env.ledger.outstanding_slots()) == before, (
                "non-matching redirect canceled a live slot"
            )
            for check_lane in range(3):
                if last.sample.output(f"io_replay_{check_lane}_valid") == 1:
                    prev_slot = last.sample.output(
                        f"io_replay_{check_lane}_bits_replayQueueIdx"
                    )
                    assert (
                        out.sample.output(f"io_replay_{check_lane}_valid") == 1
                    ) and (
                        out.sample.output(
                            f"io_replay_{check_lane}_bits_replayQueueIdx"
                        )
                        == prev_slot
                    ), "non-matching redirect disturbed held s1"
            last = out
            continue
        ready = tuple(1 if rng.random() < 0.5 else 0 for _ in range(3))
        out = await env.drive_cycle(ready=ready)
        for response in out.responses:
            slot = response.replay_queue_idx
            assert slot in eligible, f"unexpected/duplicate fire slot {slot}"
            assert response.lane == slot % 3
            env.check_replay(response, slot=slot)
            eligible.discard(slot)
        for lane in range(3):
            valid = out.sample.output(f"io_replay_{lane}_valid")
            if valid and not ready[lane]:
                idx = out.sample.output(f"io_replay_{lane}_bits_replayQueueIdx")
                assert idx in eligible, f"held slot {idx} not eligible"
            if valid and ready[lane]:
                assert any(
                    r.lane == lane for r in out.responses
                ), f"valid+ready on lane {lane} did not fire"
        last = out

    for _ in range(160):
        if not eligible:
            break
        out = await env.drive_cycle(ready=(1, 1, 1))
        for response in out.responses:
            slot = response.replay_queue_idx
            assert slot in eligible, f"unexpected/duplicate fire slot {slot}"
            env.check_replay(response, slot=slot)
            eligible.discard(slot)
    assert not eligible, f"slots still eligible after drain: {sorted(eligible)}"
    outstanding = set(env.ledger.outstanding_slots())
    assert set(env.ledger.scheduled_slots()) == outstanding
    await complete_all(env, sorted(outstanding))
    assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("SC-ALLOC-SPARSE")
async def test_random_alloc_sparse(env, rng):
    await reset_env(env)
    allocated = 0
    window = min(6, LOAD_QUEUE_REPLAY_SIZE)
    seq = 1
    items = []
    while len(items) < LOAD_QUEUE_REPLAY_SIZE:
        if window == 0:
            out = await env.drive_cycle(ready=(0, 0, 0))
            count = len(env.ledger.slots)
            assert out.sample.output("io_lqFull") == (
                1 if count == LOAD_QUEUE_REPLAY_SIZE else 0
            )
            assert out.sample.output("io_replayAllocate") == (1 if count > 0 else 0)
            free_pre = LOAD_QUEUE_REPLAY_SIZE - allocated - window
            window += min(6 - window, 3, max(0, free_pre))
            continue
        remaining = LOAD_QUEUE_REPLAY_SIZE - len(items)
        max_k = min(3, window, remaining)
        if not items:
            mask = rng.choice([1, 2, 4])
        elif len(items) <= 3:
            mask = rng.choice([3, 5, 6])
        else:
            while True:
                mask = rng.randrange(1, 8)
                if bin(mask).count("1") <= max_k:
                    break
        if bin(mask).count("1") > max_k:
            mask = 1 << rng.randrange(3)
        reqs = []
        for lane in range(3):
            valid = (mask >> lane) & 1
            req = owner_alloc_seq(
                lane, seq + lane if valid else 5000 + seq + lane
            )
            reqs.append(replace(req, valid=valid))
        seq += 3
        pre_owned = set(env.ledger.slots)
        pre_count = len(pre_owned)
        out = await env.drive_cycle(allocs=reqs, ready=(0, 0, 0))
        assert out.sample.output("io_lqFull") == (
            1 if pre_count == LOAD_QUEUE_REPLAY_SIZE else 0
        )
        assert out.sample.output("io_replayAllocate") == (
            1 if pre_count > 0 else 0
        )
        accepted = []
        for lane in range(3):
            event = out.alloc_events[lane]
            if (mask >> lane) & 1:
                assert event.accepted, f"alloc lane {lane} rejected for mask {mask}"
                assert event.slot is not None
                assert 0 <= event.slot < LOAD_QUEUE_REPLAY_SIZE
                assert event.slot not in pre_owned
                accepted.append((event.slot, reqs[lane]))
            else:
                assert not event.accepted and event.slot is None
        assert len({slot for slot, _ in accepted}) == len(accepted)
        assert len(env.ledger.slots) == pre_count + len(accepted)
        items.extend(accepted)
        k = len(accepted)
        free_pre = LOAD_QUEUE_REPLAY_SIZE - allocated - window
        window = window - k + min(6 - window, 3, max(0, free_pre))
        allocated += k
    assert sorted(slot for slot, _ in items) == list(range(36))
    await _enqueue_all_random(env, items, rng, ready=(0, 0, 0))
    slots = [slot for slot, _ in items]
    await collect_fires(env, slots, ready=(1, 1, 1), max_cycles=240)
    await complete_all(env, slots)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("SC-ALLOC-CONTIG-REFILL")
async def test_random_alloc_contig_refill(env, rng):
    await reset_env(env)
    items = await fill_slots(env, 36, uid_start=1, ready=(0, 0, 0))
    slots = [slot for slot, _ in items]
    alloc_by_slot = {slot: alloc for slot, alloc in items}
    await _enqueue_all_random(env, items, rng, ready=(0, 0, 0))
    await collect_fires(env, slots, ready=(1, 1, 1), max_cycles=240)

    release_count = rng.randint(4, 10)
    release_slots = rng.sample(slots, release_count)
    for slot in release_slots:
        if slot not in env.ledger.slots:
            continue
        alloc = alloc_by_slot[slot]
        if rng.random() < 0.5:
            out = await env.drive_cycle(
                enqs=[completion_request(env, slot, lane=0)], ready=(0, 0, 0)
            )
            assert out.enq_events[0].accepted
        else:
            await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    for _ in range(6):
        await env.drive_cycle(ready=(0, 0, 0))
    released_now = LOAD_QUEUE_REPLAY_SIZE - len(env.ledger.slots)
    assert released_now >= 1

    allocated = len(env.ledger.slots)
    window = min(6, LOAD_QUEUE_REPLAY_SIZE - allocated)
    seq = 1000
    new_items = []
    while len(new_items) < released_now:
        if window == 0:
            out = await env.drive_cycle(ready=(0, 0, 0))
            count = len(env.ledger.slots)
            assert out.sample.output("io_lqFull") == (
                1 if count == LOAD_QUEUE_REPLAY_SIZE else 0
            )
            assert out.sample.output("io_replayAllocate") == (1 if count > 0 else 0)
            free_pre = LOAD_QUEUE_REPLAY_SIZE - allocated - window
            window += min(6 - window, 3, max(0, free_pre))
            continue
        k = min(3, window, released_now - len(new_items))
        reqs = [owner_alloc_seq(lane, seq + lane) for lane in range(k)]
        seq += k
        pre_owned = set(env.ledger.slots)
        pre_count = len(pre_owned)
        out = await env.alloc(*reqs)
        assert out.sample.output("io_lqFull") == (
            1 if pre_count == LOAD_QUEUE_REPLAY_SIZE else 0
        )
        assert out.sample.output("io_replayAllocate") == (
            1 if pre_count > 0 else 0
        )
        new_slots = []
        for req in reqs:
            slot = out.slot(req.lane)
            assert 0 <= slot < LOAD_QUEUE_REPLAY_SIZE
            assert slot not in pre_owned
            new_slots.append(slot)
        assert len(set(new_slots)) == len(new_slots)
        for slot, req in zip(new_slots, reqs):
            new_items.append((slot, req))
        free_pre = LOAD_QUEUE_REPLAY_SIZE - allocated - window
        window = window - k + min(6 - window, 3, max(0, free_pre))
        allocated += k

    await _enqueue_all_random(env, new_items, rng, ready=(0, 0, 0))
    new_slots = [slot for slot, _ in new_items]
    await collect_fires(env, new_slots, ready=(1, 1, 1), max_cycles=120)
    await complete_all(env, sorted(env.ledger.outstanding_slots()))
    assert env.ledger.outstanding_slots() == ()
    for _ in range(2):
        await env.drive_cycle(ready=(1, 1, 1))
    assert env.latest_sample.output("io_replayAllocate") == 0
    assert env.latest_sample.output("io_lqFull") == 0
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("SC-RECYCLE-MULTI-ROUND")
async def test_random_recycle_multi_round(env, rng):
    await reset_env(env)
    all_slots = list(range(36))
    for round_index in range(2):
        items = await fill_slots(
            env, 36, uid_start=100 + round_index * 1000, ready=(0, 0, 0)
        )
        assert sorted(slot for slot, _ in items) == all_slots
        await _enqueue_all_random(env, items, rng, ready=(0, 0, 0))
        responses = await collect_fires(
            env, all_slots, ready=(1, 1, 1), max_cycles=240
        )
        assert len(responses) == 36
        if round_index == 0:
            for slot, alloc in items:
                if slot not in env.ledger.slots:
                    continue
                if rng.random() < 0.5:
                    out = await env.drive_cycle(
                        enqs=[completion_request(env, slot, lane=0)],
                        ready=(0, 0, 0),
                    )
                    assert out.enq_events[0].accepted
                else:
                    await pulse_redirect(
                        env, alloc.rob_idx, level=1, ready=(0, 0, 0)
                    )
            while env.ledger.outstanding_slots():
                slot = env.ledger.outstanding_slots()[0]
                alloc = next(a for s, a in items if s == slot)
                await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
        else:
            await complete_all(env, all_slots)
        for _ in range(6):
            await env.drive_cycle(ready=(0, 0, 0))
        assert env.ledger.outstanding_slots() == ()
        assert env.latest_sample.output("io_replayAllocate") == 0
        assert env.latest_sample.output("io_lqFull") == 0
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("SC-REDIRECT-CANCEL-STATES")
async def test_random_redirect_cancel_states(env, rng):
    await reset_env(env)

    def _alloc(seq_i, lane):
        return owner_alloc_values(
            lane, rob_value=0x20 + seq_i, lq_value=0x30 + seq_i
        )

    items = await fill_slots(
        env, 6, uid_start=1, ready=(0, 0, 0), alloc_factory=_alloc
    )
    alloc_by_slot = {slot: alloc for slot, alloc in items}
    order = list(range(6))
    rng.shuffle(order)
    ready_slots = {items[i][0] for i in order[:2]}
    blocked_slots = {items[i][0] for i in order[2:4]}
    pending_slots = {items[i][0] for i in order[4:6]}
    tlb_ids = {}
    reqs = []
    for slot in sorted(ready_slots):
        alloc = alloc_by_slot[slot]
        payload = _random_payload(rng, isvec=0)
        reqs.append(
            build_enq(
                slot,
                alloc.rob_idx,
                alloc.lq_idx,
                rng.choice(DIRECT_CAUSES),
                lane=len(reqs) % 3,
                **payload,
            )
        )
    for slot in sorted(blocked_slots):
        alloc = alloc_by_slot[slot]
        tlb_id = rng.randrange(16)
        tlb_ids[slot] = tlb_id
        reqs.append(
            build_enq(
                slot,
                alloc.rob_idx,
                alloc.lq_idx,
                CAUSE_TM,
                lane=len(reqs) % 3,
                tlb_id=tlb_id,
            )
        )
    pending_reqs = reqs
    while pending_reqs:
        batch = pending_reqs[:3]
        out = await env.drive_cycle(enqs=batch, ready=(0, 0, 0))
        for lane in range(len(batch)):
            assert out.enq_events[lane].accepted
        pending_reqs = pending_reqs[3:]
    for _ in range(5):
        await env.drive_cycle(ready=(0, 0, 0))

    live = list(env.ledger.outstanding_slots())
    target_slot = rng.choice(live)
    target_alloc = alloc_by_slot[target_slot]
    redirect = {
        "valid": 1,
        "level": 1,
        "flag": target_alloc.rob_idx.flag,
        "value": target_alloc.rob_idx.value,
        "is_former": rng.randrange(2),
    }
    before = set(env.ledger.outstanding_slots())
    expected_cancel = {
        s
        for s in before
        if _need_flush(
            alloc_by_slot[s].rob_idx.flag,
            alloc_by_slot[s].rob_idx.value,
            alloc_by_slot[s].rob_idx.is_former,
            redirect,
        )
    }
    assert target_slot in expected_cancel
    raw = redirect_ports(
        RobPtr(
            flag=redirect["flag"],
            value=redirect["value"],
            is_former=redirect["is_former"],
        ),
        level=1,
    )
    out = await drive_with_raw(env, ready=(0, 0, 0), raw=raw)
    after = set(env.ledger.outstanding_slots())
    assert before - after == expected_cancel
    for lane in range(3):
        if out.sample.output(f"io_replay_{lane}_valid"):
            idx = out.sample.output(f"io_replay_{lane}_bits_replayQueueIdx")
            assert idx not in expected_cancel, (
                f"canceled slot {idx} still valid on redirect cycle"
            )

    for slot in sorted(blocked_slots - expected_cancel):
        await pulse(
            env,
            io_tlb_hint_resp_valid=1,
            io_tlb_hint_resp_bits_id=tlb_ids[slot],
            io_tlb_hint_resp_bits_replay_all=0,
        )
    survivors = (ready_slots | blocked_slots) - expected_cancel
    fired = set()
    for _ in range(120):
        if fired >= survivors:
            break
        out = await env.drive_cycle(ready=(1, 1, 1))
        for response in out.responses:
            slot = response.replay_queue_idx
            assert slot in survivors, f"unexpected fire slot {slot}"
            assert slot not in fired, f"duplicate fire slot {slot}"
            env.check_replay(response, slot=slot)
            fired.add(slot)
        for lane in range(3):
            if out.sample.output(f"io_replay_{lane}_valid"):
                idx = out.sample.output(f"io_replay_{lane}_bits_replayQueueIdx")
                assert idx not in pending_slots, f"pending slot {idx} selected"
                assert idx not in expected_cancel, f"canceled slot {idx} selected"
    assert fired == survivors, f"survivors did not fire: {sorted(survivors - fired)}"
    await complete_all(env, sorted(fired))
    assert set(env.ledger.outstanding_slots()) == pending_slots - expected_cancel
    while env.ledger.outstanding_slots():
        slot = env.ledger.outstanding_slots()[0]
        await pulse_redirect(
            env, alloc_by_slot[slot].rob_idx, level=1, ready=(0, 0, 0)
        )
    assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("SC-REDIRECT-RELEASE-OVERLAP")
async def test_random_redirect_release_overlap(env, rng):
    await reset_env(env)

    def _alloc(seq_i, lane):
        return owner_alloc_values(
            lane, rob_value=0x10 + seq_i, lq_value=0x50 + seq_i
        )

    items = await fill_slots(
        env, 6, uid_start=1, ready=(0, 0, 0), alloc_factory=_alloc
    )
    alloc_by_slot = {slot: alloc for slot, alloc in items}
    slots = [slot for slot, _ in items]
    await _enqueue_all_random(env, items, rng, ready=(0, 0, 0))
    await collect_fires(env, slots, ready=(1, 1, 1), max_cycles=120)

    overlap_count = rng.randint(1, 2)
    for _ in range(overlap_count):
        live = list(env.ledger.outstanding_slots())
        if not live:
            break
        victim = rng.choice(live)
        alloc = alloc_by_slot[victim]
        comp = completion_request(env, victim, lane=rng.randrange(3))
        before = set(env.ledger.outstanding_slots())
        comp_before = len(env.ledger.completions)
        cancel_before = len(env.ledger.cancellations)
        redirect = {
            "valid": 1,
            "level": 1,
            "flag": alloc.rob_idx.flag,
            "value": alloc.rob_idx.value,
            "is_former": alloc.rob_idx.is_former,
        }
        expected_cancel = {
            s
            for s in before
            if _need_flush(
                alloc_by_slot[s].rob_idx.flag,
                alloc_by_slot[s].rob_idx.value,
                alloc_by_slot[s].rob_idx.is_former,
                redirect,
            )
        }
        raw = redirect_ports(alloc.rob_idx, level=1)
        out = await drive_with_raw(
            env, enqs=[comp], ready=(0, 0, 0), raw=raw
        )
        assert not out.enq_events[0].accepted
        assert out.enq_events[0].reason == "cancelled"
        after = set(env.ledger.outstanding_slots())
        assert before - after == expected_cancel
        assert victim in expected_cancel
        assert len(env.ledger.completions) == comp_before
        assert len(env.ledger.cancellations) - cancel_before == len(
            expected_cancel
        )

    live = list(env.ledger.outstanding_slots())
    if live:
        batch_size = min(len(live), rng.randint(1, 3))
        batch = rng.sample(live, batch_size)
        reqs = [
            completion_request(env, slot, lane=lane)
            for lane, slot in enumerate(batch)
        ]
        nonmatch = RobPtr(
            flag=0, value=0x80 + rng.randrange(0x40), is_former=0
        )
        before = set(env.ledger.outstanding_slots())
        comp_before = len(env.ledger.completions)
        cancel_before = len(env.ledger.cancellations)
        out = await drive_with_raw(
            env, enqs=reqs, ready=(0, 0, 0), raw=redirect_ports(nonmatch, level=1)
        )
        for lane in range(batch_size):
            assert out.enq_events[lane].accepted
        assert set(env.ledger.outstanding_slots()) == before - set(batch)
        assert len(env.ledger.completions) - comp_before == batch_size
        assert len(env.ledger.cancellations) == cancel_before

    remaining = list(env.ledger.outstanding_slots())
    if remaining:
        await complete_all(env, remaining)
    assert env.ledger.outstanding_slots() == ()
    await assert_slots_never_selected(env, slots, 3, ready=(1, 1, 1))
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("SC-OWNER-LIFECYCLE")
async def test_random_owner_lifecycle(env, rng):
    await reset_env(env)
    items = await fill_slots(env, 4, uid_start=1, ready=(0, 0, 0))
    for slot, alloc in items:
        refeeds = rng.randint(0, 2)
        payload = _random_payload(rng, isvec=0)
        req = build_enq(
            slot,
            alloc.rob_idx,
            alloc.lq_idx,
            rng.choice(DIRECT_CAUSES),
            lane=rng.randrange(3),
            **payload,
        )
        out = await env.offer(req)
        assert out.single_event.accepted
        assert out.single_event.kind == "first_enqueue"
        resp = await expect_slot_fire(env, slot, timeout_cycles=12, ready=(1, 1, 1))
        env.check_replay(resp, slot=slot)
        assert slot in env.ledger.outstanding_slots()
        for _ in range(refeeds):
            refeed_payload = _random_payload(rng, isvec=0)
            refeed = build_enq(
                slot,
                alloc.rob_idx,
                alloc.lq_idx,
                rng.choice(DIRECT_CAUSES),
                lane=rng.randrange(3),
                is_load_replay=1,
                need_rep=1,
                **refeed_payload,
            )
            out = await env.offer(refeed)
            assert out.single_event.accepted
            assert out.single_event.kind == "refeed"
            resp = await expect_slot_fire(
                env, slot, timeout_cycles=12, ready=(1, 1, 1)
            )
            env.check_replay(resp, slot=slot)
        done = await env.complete(slot)
        assert done.single_event.accepted
        assert slot not in env.ledger.outstanding_slots()
        await assert_slots_never_selected(env, [slot], 2, ready=(1, 1, 1))
    assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("SC-PAYLOAD-SCALAR")
async def test_random_payload_scalar(env, rng):
    await reset_env(env)
    items = await fill_slots(env, 6, uid_start=1, ready=(0, 0, 0))
    for slot, alloc in items:
        payload = _random_payload(rng, isvec=0)
        req = build_enq(
            slot,
            alloc.rob_idx,
            alloc.lq_idx,
            rng.choice(DIRECT_CAUSES),
            lane=rng.randrange(3),
            **payload,
        )
        out = await env.offer(req)
        assert out.single_event.accepted
        resp = await expect_slot_fire(env, slot, timeout_cycles=12, ready=(1, 1, 1))
        env.check_replay(resp, slot=slot)
        assert (await env.complete(slot)).single_event.accepted
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("SC-PAYLOAD-VECTOR")
async def test_random_payload_vector(env, rng):
    await reset_env(env)
    items = await fill_slots(env, 6, uid_start=1, ready=(0, 0, 0))
    for slot, alloc in items:
        payload = _random_payload(rng, isvec=1)
        req = build_enq(
            slot,
            alloc.rob_idx,
            alloc.lq_idx,
            rng.choice(DIRECT_CAUSES),
            lane=rng.randrange(3),
            **payload,
        )
        out = await env.offer(req)
        assert out.single_event.accepted
        resp = await expect_slot_fire(env, slot, timeout_cycles=12, ready=(1, 1, 1))
        env.check_replay(resp, slot=slot)
        assert (await env.complete(slot)).single_event.accepted
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("SC-PAYLOAD-ENTRANCE-FLAGS")
async def test_random_payload_entrance_flags(env, rng):
    await reset_env(env)
    items = await fill_slots(env, 8, uid_start=1, ready=(0, 0, 0))
    cause_pool = [
        CAUSE_DM,
        CAUSE_UNCACHE,
        CAUSE_FF,
        CAUSE_DR,
        CAUSE_WF,
        CAUSE_BC,
        CAUSE_NK,
    ]
    rng.shuffle(cause_pool)
    causes = cause_pool + [CAUSE_UNCACHE]
    first_nc = None
    for index, ((slot, alloc), cause) in enumerate(zip(items, causes)):
        payload = _random_payload(rng, isvec=0)
        if cause == CAUSE_UNCACHE:
            if first_nc is None:
                first_nc = payload["nc"]
            else:
                payload["nc"] = 1 - first_nc
        if cause == CAUSE_DM:
            payload["handled_by_mshr"] = 1
            payload["mshr_id"] = rng.randrange(16)
        if cause == CAUSE_FF:
            sq = SqPtr(rng.randrange(2), rng.randrange(2), rng.randrange(64))
            payload["data_inv_sq_idx"] = sq
        req = build_enq(
            slot,
            alloc.rob_idx,
            alloc.lq_idx,
            cause,
            lane=rng.randrange(3),
            **payload,
        )
        if cause == CAUSE_DM:
            out = await env.offer(req)
            assert out.single_event.accepted
            wake_lane = rng.randrange(2)
            await pulse(
                env,
                **{
                    f"io_loadWakeup_{wake_lane}_valid": 1,
                    f"io_loadWakeup_{wake_lane}_bits_mshrId": payload["mshr_id"],
                },
            )
        elif cause == CAUSE_FF:
            sq = payload["data_inv_sq_idx"]
            raw = {
                "io_storeDataWrite_0_valid": 1,
                "io_storeDataWrite_0_bits_first_flag": sq.first_flag,
                "io_storeDataWrite_0_bits_second_flag": sq.second_flag,
                "io_storeDataWrite_0_bits_value": sq.value,
            }
            out = await drive_with_raw(
                env, enqs=[req], ready=(0, 0, 0), raw=raw
            )
            assert out.enq_events[0].accepted
        else:
            out = await env.offer(req)
            assert out.single_event.accepted
        if cause == CAUSE_UNCACHE:
            if payload["nc"]:
                await pulse(
                    env,
                    io_ncWakeup_valid=1,
                    io_ncWakeup_bits_flag=alloc.lq_idx.flag,
                    io_ncWakeup_bits_value=alloc.lq_idx.value,
                )
            else:
                await pulse(
                    env,
                    io_mmioWakeup_valid=1,
                    io_mmioWakeup_bits_flag=alloc.lq_idx.flag,
                    io_mmioWakeup_bits_value=alloc.lq_idx.value,
                )
        resp = await expect_slot_fire(env, slot, timeout_cycles=12, ready=(1, 1, 1))
        env.check_replay(resp, slot=slot)
        assert (await env.complete(slot)).single_event.accepted
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("SC-IDLE-NEGATIVE-ISOLATION")
async def test_random_idle_negative_isolation(env, rng):
    await reset_env(env)
    slot, alloc = (await fill_slots(env, 1, uid_start=1, ready=(0, 0, 0)))[0]
    tlb_id = rng.randrange(16)
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_TM, tlb_id=tlb_id)
    assert (await env.offer(req)).accepted(0)
    for _ in range(12):
        wrong_tlb = (tlb_id + 1 + rng.randrange(15)) % 16
        wrong_fast = (tlb_id + 1 + rng.randrange(15)) % 16
        raw = {
            "io_tlb_hint_resp_valid": 1,
            "io_tlb_hint_resp_bits_id": wrong_tlb,
            "io_tlb_hint_resp_bits_replay_all": 0,
            "io_fast_tlb_hint_valid": rng.randrange(2),
            "io_fast_tlb_hint_bits_id": wrong_fast,
            "io_loadWakeup_0_valid": rng.randrange(2),
            "io_loadWakeup_0_bits_mshrId": rng.randrange(16),
            "io_loadWakeup_1_valid": rng.randrange(2),
            "io_loadWakeup_1_bits_mshrId": rng.randrange(16),
            "io_l2_hint_0_valid": rng.randrange(2),
            "io_l2_hint_0_bits_sourceId": rng.randrange(16),
            "io_l2_hint_0_bits_isKeyword": rng.randrange(2),
            "io_storeAddrWakeup_0_valid": rng.randrange(2),
            "io_storeAddrWakeup_0_bits_sqIdx_first_flag": rng.randrange(2),
            "io_storeAddrWakeup_0_bits_sqIdx_second_flag": rng.randrange(2),
            "io_storeAddrWakeup_0_bits_sqIdx_value": rng.randrange(64),
            "io_storeDataWakeup_0_valid": rng.randrange(2),
            "io_storeDataWakeup_0_bits_sqIdx_first_flag": rng.randrange(2),
            "io_storeDataWakeup_0_bits_sqIdx_second_flag": rng.randrange(2),
            "io_storeDataWakeup_0_bits_sqIdx_value": rng.randrange(64),
            "io_storeDataWrite_0_valid": rng.randrange(2),
            "io_storeDataWrite_0_bits_first_flag": rng.randrange(2),
            "io_storeDataWrite_0_bits_second_flag": rng.randrange(2),
            "io_storeDataWrite_0_bits_value": rng.randrange(64),
            "io_mmioWakeup_valid": rng.randrange(2),
            "io_mmioWakeup_bits_flag": rng.randrange(2),
            "io_mmioWakeup_bits_value": rng.randrange(120),
            "io_ncWakeup_valid": rng.randrange(2),
            "io_ncWakeup_bits_flag": rng.randrange(2),
            "io_ncWakeup_bits_value": rng.randrange(120),
        }
        out = await drive_with_raw(env, ready=(1, 1, 1), raw=raw)
        assert not out.responses
        for lane in range(3):
            assert out.sample.output(f"io_replay_{lane}_valid") == 0
        assert out.sample.output("io_replayAllocate") == 1
        assert out.sample.output("io_lqFull") == 0
        assert env.ledger.outstanding_slots() == (slot,)
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=tlb_id,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    resp = await expect_slot_fire(env, slot, timeout_cycles=12, ready=(1, 1, 1))
    env.check_replay(resp, slot=slot)
    assert (await env.complete(slot)).accepted(0)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0
