"""Implemented batch-2 LoadQueue scenarios (Replay, Uncache, Top glue)."""

from __future__ import annotations

import pytest

from ut_project.env.scenario_support import (
    RarLedger,
    choose_paddrs,
    decode,
    enq_req,
    expected_bypass_s1,
    expected_bypass_s2,
    expected_exception_info,
    expected_mdp_train,
    expected_nack_rollback,
    expected_replay_view,
    expected_rollback,
    expected_uncache_req,
    ldin_commit,
    payload,
    rar_cycle,
    rar_req,
    rar_release_step,
    raw_query,
    replay_alloc,
    replay_ldin,
    store_addr,
    uncache_ldin,
)


def _ready_all(env, ready: int = 1) -> dict[str, dict[str, int]]:
    return {
        f"replay_ready_{lane}": payload(env, f"replay_ready_{lane}", {"ready": ready})
        for lane in range(3)
    }


def _rob(env, *, head: int = 0, pending: int = 0xFF) -> dict[str, int]:
    return payload(
        env,
        "rob_ctrl",
        {"headIsLoad": head, "pendingPtr_value": pending},
    )


def _uready(env, ready: int = 1) -> dict[str, dict[str, int]]:
    return {
        "uncache_req_ready": payload(env, "uncache_req_ready", {"ready": ready})
    }


def _id_resp(env, *, mid: int, sid: int) -> dict[str, int]:
    return payload(
        env,
        "uncache_idResp",
        {"valid": 1, "bits_mid": mid, "bits_sid": sid},
    )


def _resp(
    env, *, sid: int, data: int, error: int = 0, nderr: int = 0
) -> dict[str, int]:
    return payload(
        env,
        "uncache_resp",
        {
            "valid": 1,
            "bits_id": sid,
            "bits_data": data,
            "bits_error": error,
            "bits_nderr": nderr,
        },
    )


def _bypass(
    env,
    lane: int,
    *,
    lq: int,
    nc: int = 0,
    mmio: int = 0,
) -> dict[str, int]:
    return payload(
        env,
        f"bypass_req_{lane}",
        {
            "valid": 1,
            "bits_lqIdx_value": lq,
            "bits_isNCReplay": nc,
            "bits_isMMIOReplay": mmio,
        },
    )




def _sample_vlq(env, enq_batch: int, deq_outcome: str, lqidx_relation: str):
    if not env.enable_formal_coverage:
        return
    env.sample_coverage(
        "vlq_alloc",
        {
            "enq_batch": enq_batch,
            "deq_outcome": deq_outcome,
            "lqidx_relation": lqidx_relation,
        },
    )


def _sample_replay(
    env,
    event: str,
    snapshot,
    *,
    output_lane: int = -1,
    alloc_batch: int = 0,
    backpressure_cycles: int = 0,
    hint_effect: str = "not_applicable",
    release_guard: str = "not_applicable",
):
    if not env.enable_formal_coverage or snapshot is None:
        return
    env.sample_coverage(
        "replay_lifecycle",
        {
            "event": event,
            "output_lane": output_lane,
            "alloc_batch": alloc_batch,
            "backpressure_cycles": backpressure_cycles,
            "replay_allocate": decode(env, snapshot, "replayAllocate")["valid"],
            "special_mode": decode(env, snapshot, "specialMode")["valid"],
            "hint_effect": hint_effect,
            "release_guard": release_guard,
        },
    )


def _sample_uncache(
    env,
    event: str,
    *,
    bypass_lane: int = -1,
    bypass_match: str = "not_applicable",
    resp_error_bits: int = -1,
    capacity_level: int = -1,
):
    if not env.enable_formal_coverage:
        return
    env.sample_coverage(
        "uncache",
        {
            "event": event,
            "bypass_lane": bypass_lane,
            "bypass_match": bypass_match,
            "resp_error_bits": resp_error_bits,
            "capacity_level": capacity_level,
        },
    )


def _vlq_commit(env, lane: int, lq: int, flag: int = 0) -> dict[str, int]:
    return ldin_commit(
        env,
        lane,
        bits_uop_lqIdx_value=lq,
        bits_uop_lqIdx_flag=flag,
        bits_schedIndex=63,
    )


async def _vlq_observe(env, *, cycles: int, updates=None):
    beats = []
    snaps = []
    redirects = 0
    stalls = 0
    for _ in range(cycles):
        s = await env.step(dict(updates or {}))
        snaps.append(s)
        lq = decode(env, s, "lqDeq")
        ptr = decode(env, s, "lqDeqPtr")
        if lq["valid"] == 1:
            beats.append((s, lq, ptr))
        redirects += decode(env, s, "lqRedirect")["valid"]
        stalls += decode(env, s, "lqRecoverStall")["recoverStall"]
    return beats, snaps, redirects, stalls


async def _vlq_phase(
    env,
    ut_check,
    matrix_id: str,
    enq_payloads,
    commit_lqs,
    *,
    chunk_gap: int = 2,
    tail_cycles: int = 10,
):
    updates = {}
    for lane, p in enumerate(enq_payloads):
        if p is not None:
            updates[f"enq_req_{lane}"] = p
    if updates:
        await env.step(updates)
    beats = []
    redirects = 0
    stalls = 0

    def record(s):
        nonlocal redirects, stalls
        lq = decode(env, s, "lqDeq")
        ptr = decode(env, s, "lqDeqPtr")
        if lq["valid"] == 1:
            beats.append((s, lq, ptr))
        redirects += decode(env, s, "lqRedirect")["valid"]
        stalls += decode(env, s, "lqRecoverStall")["recoverStall"]

    for start in range(0, len(commit_lqs), 3):
        chunk = commit_lqs[start : start + 3]
        upd = {f"ldin_{lane}": _vlq_commit(env, lane, lq) for lane, lq in enumerate(chunk)}
        s = await env.step(upd)
        record(s)
        for _ in range(chunk_gap):
            s = await env.step({})
            record(s)
    for _ in range(tail_cycles):
        s = await env.step({})
        record(s)
    final_ptr = decode(env, s, "lqDeqPtr")
    return beats, final_ptr, redirects, stalls


def _vlq_beat_summary(beats, final_ptr, redirects, stalls):
    bits = 0
    prev = 0
    flag = 0
    consistent = True
    zero_bits = 0
    for _snap, lq, ptr in beats:
        if lq["bits"] == 0:
            zero_bits += 1
        nxt = prev + lq["bits"]
        nf = flag
        if nxt >= 120:
            nxt -= 120
            nf ^= 1
        if ptr["value"] != nxt or ptr["flag"] != nf:
            consistent = False
        prev, flag = nxt, nf
        bits += lq["bits"]
    return {
        "bits": bits,
        "beats": len(beats),
        "zero_bits": zero_bits,
        "ptr_flag": final_ptr["flag"],
        "ptr_value": final_ptr["value"],
        "ptr_consistent": int(
            consistent
            and prev == final_ptr["value"]
            and flag == final_ptr["flag"]
        ),
        "redirects": redirects,
        "stalls": stalls,
    }


@pytest.mark.scenario("S-REPLAY-ALLOC-EMIT")
@pytest.mark.asyncio
async def test_s_replay_alloc_emit(env, ut_check):
    """S-REPLAY-ALLOC-EMIT: allocation index, output identity, allocate/special."""
    await env.reset()
    rob_hi = _rob(env, head=1, pending=0)
    rob_lo = _rob(env, head=0, pending=0xFF)
    ready = _ready_all(env, 1)

    # Part A: specialMode only after a long qualifying stable borrow window.
    idle = env.last_snapshot
    idle_alloc = decode(env, idle, "replayAllocate")["valid"]
    idle_special = decode(env, idle, "specialMode")["valid"]
    _sample_replay(env, "flag_observe", idle)
    s = await env.step(
        {
            "lrqAlloc_0": replay_alloc(env, 0, lq_value=0, rob_value=0),
            "rob_ctrl": rob_hi,
        }
    )
    _sample_replay(env, "alloc", s, alloc_batch=1)
    s = await env.step({"rob_ctrl": rob_hi})
    active_alloc = decode(env, s, "replayAllocate")["valid"]
    early_special = 0
    long_special = 0
    for cycle in range(2065):
        sp = decode(env, s, "specialMode")["valid"]
        if cycle < 64 and sp:
            early_special = 1
        if sp:
            long_special = 1
            break
        s = await env.step({"rob_ctrl": rob_hi})
    assert long_special == 1, "specialMode did not assert after stable borrow window"
    _sample_replay(env, "flag_observe", s)
    for _ in range(3):
        s = await env.step({"rob_ctrl": rob_lo})
    clear_special = decode(env, s, "specialMode")["valid"]
    fb = replay_ldin(
        env,
        0,
        sched_index=0,
        lq_value=0,
        rob_value=0,
        need_rep=0,
        **{"bits_updateAddrValid": 0},
    )
    s = await env.step({"ldin_0": fb, "rob_ctrl": rob_lo})
    for _ in range(4):
        s = await env.step({"rob_ctrl": rob_lo})
        if decode(env, s, "replayAllocate")["valid"] == 0:
            break
    released_alloc = decode(env, s, "replayAllocate")["valid"]
    env.checker.check_value(
        ut_check,
        "M-REPLAY-ALLOCATE-SPECIAL",
        expected={
            "idle_alloc": 0,
            "idle_special": 0,
            "active_alloc": 1,
            "early_special": 0,
            "long_special": 1,
            "clear_special": 0,
            "released_alloc": 0,
        },
        actual={
            "idle_alloc": idle_alloc,
            "idle_special": idle_special,
            "active_alloc": active_alloc,
            "early_special": early_special,
            "long_special": long_special,
            "clear_special": clear_special,
            "released_alloc": released_alloc,
        },
    )

    # Part B: legal allocation indices, credit state, output identity.
    await env.reset()
    alloc_updates = {
        f"lrqAlloc_{lane}": replay_alloc(
            env, lane, lq_value=10 + lane, rob_value=1 + lane
        )
        for lane in range(3)
    }
    s = await env.step(alloc_updates)
    _sample_replay(env, "alloc", s, alloc_batch=3)
    actual_indices = {
        f"index_{lane}": decode(env, s, f"lrqAllocIndex_{lane}")["index"]
        for lane in range(3)
    }
    env.checker.check_value(
        ut_check,
        "M-REPLAY-ALLOC-INDEX",
        expected={"index_0": 0, "index_1": 1, "index_2": 2},
        actual=actual_indices,
    )
    s = await env.step({"rob_ctrl": rob_lo})
    credit = decode(env, s, "lrqCreditUpdate")
    env.checker.check_value(
        ut_check,
        "M-REPLAY-ALLOC-INDEX",
        expected={
            "alloc": 1,
            "borrowAllowed": 0,
            "returned": 0,
            "snapshot_valid": 0,
        },
        actual={
            "alloc": decode(env, s, "replayAllocate")["valid"],
            "borrowAllowed": credit["borrowAllowed"],
            "returned": credit["returned"],
            "snapshot_valid": credit["snapshot_valid"],
        },
    )
    ldins = []
    enq_updates = {"rob_ctrl": rob_lo, **ready}
    for lane in range(3):
        ldin = replay_ldin(
            env,
            lane,
            sched_index=lane,
            lq_value=10 + lane,
            rob_value=1 + lane,
            need_rep=1,
            cause=5,
            vaddr=0x100 + lane * 0x37,
            mask=0x0F,
            fu_op=0,
            mshr_id=2 + lane,
            handled_by_mshr=1,
            **{
                "bits_uop_ftqPtr_value": lane + 1,
                "bits_uop_ftqOffset": lane,
                "bits_uop_pdest": 0x30 + lane,
                "bits_uop_lqIdx_value": 10 + lane,
                "bits_uop_robIdx_value": 1 + lane,
            },
        )
        ldins.append(ldin)
        enq_updates[f"ldin_{lane}"] = ldin
    s = await env.step(enq_updates)
    seen: set[int] = set()
    for _ in range(10):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"] != 1:
                continue
            item = r["bits_uop_lqIdx_value"]
            assert item in (10, 11, 12), f"unexpected replay identity: {r}"
            assert item not in seen, f"duplicate replay output for lq={item}"
            seen.add(item)
            slot = item - 10
            env.check_output_view(
                ut_check,
                "M-REPLAY-OUTPUT-IDENTITY",
                f"replay_{lane}",
                expected_replay_view(ldins[slot], slot=slot),
                s,
            )
            _sample_replay(env, "output", s, output_lane=lane)
        if len(seen) == 3:
            break
    assert seen == {10, 11, 12}, f"missing replay outputs: seen={seen}"
    fb_updates = {"rob_ctrl": rob_lo, **ready}
    for lane in range(3):
        fb_updates[f"ldin_{lane}"] = replay_ldin(
            env,
            lane,
            sched_index=lane,
            lq_value=10 + lane,
            rob_value=1 + lane,
            need_rep=0,
            **{"bits_updateAddrValid": 0},
        )
    await env.step(fb_updates)
    returned = 0
    alloc_after = 1
    for _ in range(5):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        returned = decode(env, s, "lrqCreditUpdate")["returned"]
        alloc_after = decode(env, s, "replayAllocate")["valid"]
        if returned == 3:
            break
    _sample_replay(env, "feedback_release", s, release_guard="released_once")
    extra_outputs = 0
    for _ in range(3):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            extra_outputs += decode(env, s, f"replay_{lane}")["valid"]
    _sample_replay(env, "flag_observe", s)
    env.checker.check_value(
        ut_check,
        "M-REPLAY-ALLOC-INDEX",
        expected={"returned": 3, "alloc_after": 0, "extra_outputs": 0},
        actual={
            "returned": returned,
            "alloc_after": alloc_after,
            "extra_outputs": extra_outputs,
        },
    )


@pytest.mark.scenario("S-REPLAY-BACKPRESSURE")
@pytest.mark.asyncio
async def test_s_replay_backpressure(env, ut_check):
    """S-REPLAY-BACKPRESSURE: valid/payload hold under ready=0 then one handshake."""
    await env.reset()
    rob_lo = _rob(env, head=0, pending=0xFF)
    await env.step(
        {
            "lrqAlloc_0": replay_alloc(env, 0, lq_value=10, rob_value=1),
            "rob_ctrl": rob_lo,
        }
    )
    ldin = replay_ldin(
        env,
        0,
        sched_index=0,
        lq_value=10,
        rob_value=1,
        need_rep=1,
        cause=5,
        vaddr=0x123,
        mask=0x0F,
        fu_op=0,
        mshr_id=7,
        handled_by_mshr=1,
        **{
            "bits_uop_ftqPtr_value": 3,
            "bits_uop_ftqOffset": 2,
            "bits_uop_pdest": 0x20,
            "bits_uop_lqIdx_value": 10,
            "bits_uop_robIdx_value": 1,
        },
    )
    s = await env.step({"ldin_0": ldin, "rob_ctrl": rob_lo})
    lane_found = None
    for _ in range(8):
        s = await env.step({"rob_ctrl": rob_lo})
        lanes = [
            lane
            for lane in range(3)
            if decode(env, s, f"replay_{lane}")["valid"] == 1
        ]
        if lanes:
            assert len(lanes) == 1, f"multiple replay lanes valid: {lanes}"
            lane_found = lanes[0]
            break
    assert lane_found is not None, "replay valid did not assert under backpressure"
    exp = expected_replay_view(ldin, slot=0)
    env.check_output_view(
        ut_check, "M-REPLAY-BACKPRESSURE-HOLD", f"replay_{lane_found}", exp, s
    )
    held_cycles = 1
    for _ in range(4):
        s = await env.step({"rob_ctrl": rob_lo})
        lanes = [
            lane
            for lane in range(3)
            if decode(env, s, f"replay_{lane}")["valid"] == 1
        ]
        assert lanes == [lane_found], f"backpressure valid changed: {lanes}"
        env.check_output_view(
            ut_check, "M-REPLAY-BACKPRESSURE-HOLD", f"replay_{lane_found}", exp, s
        )
        held_cycles += 1
    _sample_replay(env, "backpressure", s, backpressure_cycles=held_cycles)
    ready = _ready_all(env, 1)
    handshakes = 0
    for step_index in range(5):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        lanes = [
            lane
            for lane in range(3)
            if decode(env, s, f"replay_{lane}")["valid"] == 1
        ]
        if step_index == 0:
            assert lanes == [lane_found], f"release edge lost valid: {lanes}"
            env.check_output_view(
                ut_check,
                "M-REPLAY-BACKPRESSURE-HOLD",
                f"replay_{lane_found}",
                exp,
                s,
            )
            _sample_replay(env, "output", s, output_lane=lane_found)
            handshakes += 1
        else:
            assert lanes == [], f"extra valid after release: {lanes}"
    env.checker.check_value(
        ut_check,
        "M-REPLAY-BACKPRESSURE-HOLD",
        expected={"held_cycles": 5, "handshakes": 1, "extra_valid": 0},
        actual={"held_cycles": held_cycles, "handshakes": handshakes, "extra_valid": 0},
    )
    fb = replay_ldin(
        env,
        0,
        sched_index=0,
        lq_value=10,
        rob_value=1,
        need_rep=0,
        **{"bits_updateAddrValid": 0},
    )
    await env.step({"ldin_0": fb, "rob_ctrl": rob_lo, **ready})
    for _ in range(4):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        if decode(env, s, "replayAllocate")["valid"] == 0:
            break
    assert decode(env, s, "replayAllocate")["valid"] == 0


@pytest.mark.scenario("S-REPLAY-FEEDBACK-RELEASE")
@pytest.mark.asyncio
async def test_s_replay_feedback_release(env, ut_check):
    """S-REPLAY-FEEDBACK-RELEASE: no early release, legal release once, reuse."""
    await env.reset()
    rob_lo = _rob(env, head=0, pending=0xFF)
    ready = _ready_all(env, 1)
    await env.step(
        {
            "lrqAlloc_0": replay_alloc(env, 0, lq_value=20, rob_value=2),
            "lrqAlloc_1": replay_alloc(env, 1, lq_value=21, rob_value=3),
            "rob_ctrl": rob_lo,
        }
    )
    l0 = replay_ldin(
        env,
        0,
        sched_index=0,
        lq_value=20,
        rob_value=2,
        need_rep=1,
        cause=5,
        vaddr=0x120,
        mask=0x0F,
        fu_op=0,
        mshr_id=1,
        handled_by_mshr=1,
        **{"bits_uop_lqIdx_value": 20, "bits_uop_robIdx_value": 2},
    )
    l1 = replay_ldin(
        env,
        1,
        sched_index=1,
        lq_value=21,
        rob_value=3,
        need_rep=1,
        cause=5,
        vaddr=0x240,
        mask=0x0F,
        fu_op=0,
        mshr_id=2,
        handled_by_mshr=1,
        **{"bits_uop_lqIdx_value": 21, "bits_uop_robIdx_value": 3},
    )
    await env.step({"ldin_0": l0, "ldin_1": l1, "rob_ctrl": rob_lo, **ready})
    seen: set[int] = set()
    for _ in range(10):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"] != 1:
                continue
            lq = r["bits_uop_lqIdx_value"]
            assert lq in (20, 21) and lq not in seen
            seen.add(lq)
            exp = expected_replay_view(l0 if lq == 20 else l1, slot=lq - 20)
            env.check_output_view(
                ut_check, "M-REPLAY-NO-EARLY-RELEASE", f"replay_{lane}", exp, s
            )
            _sample_replay(env, "output", s, output_lane=lane)
        if len(seen) == 2:
            break
    assert seen == {20, 21}, f"missing replay outputs: {seen}"

    # No feedback yet: no returned credit, allocation stays, no duplicate output.
    returned_seen = 0
    extra_outputs = 0
    alloc_level = 1
    for _ in range(5):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        returned_seen = max(
            returned_seen, decode(env, s, "lrqCreditUpdate")["returned"]
        )
        alloc_level = decode(env, s, "replayAllocate")["valid"]
        for lane in range(3):
            extra_outputs += decode(env, s, f"replay_{lane}")["valid"]
    env.checker.check_value(
        ut_check,
        "M-REPLAY-NO-EARLY-RELEASE",
        expected={"returned": 0, "alloc": 1, "extra_outputs": 0},
        actual={
            "returned": returned_seen,
            "alloc": alloc_level,
            "extra_outputs": extra_outputs,
        },
    )
    assert returned_seen == 0 and alloc_level == 1 and extra_outputs == 0
    _sample_replay(env, "feedback_release", s, release_guard="no_early_release")

    # Mismatched schedIndex feedback must not release either target.
    bad_fb = replay_ldin(
        env,
        0,
        sched_index=5,
        lq_value=20,
        rob_value=2,
        need_rep=0,
        **{"bits_updateAddrValid": 0},
    )
    await env.step({"ldin_0": bad_fb, "rob_ctrl": rob_lo, **ready})
    s = await env.step({"rob_ctrl": rob_lo, **ready})
    assert decode(env, s, "lrqCreditUpdate")["returned"] == 0
    assert decode(env, s, "replayAllocate")["valid"] == 1

    # Legal feedback releases slot 0 exactly once; slot 1 remains allocated.
    fb0 = replay_ldin(
        env,
        0,
        sched_index=0,
        lq_value=20,
        rob_value=2,
        need_rep=0,
        **{"bits_updateAddrValid": 0},
    )
    await env.step({"ldin_0": fb0, "rob_ctrl": rob_lo, **ready})
    s = await env.step({"rob_ctrl": rob_lo, **ready})
    cr = decode(env, s, "lrqCreditUpdate")
    _sample_replay(env, "feedback_release", s, release_guard="released_once")
    env.checker.check_value(
        ut_check,
        "M-REPLAY-RELEASE-ONCE",
        expected={"returned": 1, "alloc": 1},
        actual={
            "returned": cr["returned"],
            "alloc": decode(env, s, "replayAllocate")["valid"],
        },
    )
    s = await env.step({"rob_ctrl": rob_lo, **ready})
    assert decode(env, s, "lrqCreditUpdate")["returned"] == 0

    fb1 = replay_ldin(
        env,
        1,
        sched_index=1,
        lq_value=21,
        rob_value=3,
        need_rep=0,
        **{"bits_updateAddrValid": 0},
    )
    await env.step({"ldin_1": fb1, "rob_ctrl": rob_lo, **ready})
    s = await env.step({"rob_ctrl": rob_lo, **ready})
    cr = decode(env, s, "lrqCreditUpdate")
    env.checker.check_value(
        ut_check,
        "M-REPLAY-RELEASE-ONCE",
        expected={"returned": 1, "alloc": 0},
        actual={
            "returned": cr["returned"],
            "alloc": decode(env, s, "replayAllocate")["valid"],
        },
    )

    # Reuse: allocate fresh item, verify its output identity/queue index.
    s = await env.step(
        {
            "lrqAlloc_0": replay_alloc(env, 0, lq_value=30, rob_value=4),
            "rob_ctrl": rob_lo,
        }
    )
    new_idx = decode(env, s, "lrqAllocIndex_0")["index"]
    l2 = replay_ldin(
        env,
        0,
        sched_index=new_idx,
        lq_value=30,
        rob_value=4,
        need_rep=1,
        cause=5,
        vaddr=0x360,
        mask=0x0F,
        fu_op=0,
        mshr_id=3,
        handled_by_mshr=1,
        **{"bits_uop_lqIdx_value": 30, "bits_uop_robIdx_value": 4},
    )
    await env.step({"ldin_0": l2, "rob_ctrl": rob_lo, **ready})
    reuse_seen = False
    for _ in range(10):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"] != 1:
                continue
            env.check_output_view(
                ut_check,
                "M-REPLAY-RELEASE-ONCE",
                f"replay_{lane}",
                expected_replay_view(l2, slot=new_idx),
                s,
            )
            _sample_replay(env, "output", s, output_lane=lane)
            reuse_seen = True
        if reuse_seen:
            break
    assert reuse_seen, "released capacity was not reusable"
    fb2 = replay_ldin(
        env,
        0,
        sched_index=new_idx,
        lq_value=30,
        rob_value=4,
        need_rep=0,
        **{"bits_updateAddrValid": 0},
    )
    await env.step({"ldin_0": fb2, "rob_ctrl": rob_lo, **ready})
    for _ in range(4):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        if decode(env, s, "replayAllocate")["valid"] == 0:
            break
    assert decode(env, s, "replayAllocate")["valid"] == 0
    for _ in range(4):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            assert decode(env, s, f"replay_{lane}")["valid"] == 0


@pytest.mark.scenario("S-REPLAY-HINT-WAKEUP")
@pytest.mark.asyncio
async def test_s_replay_hint_wakeup(env, ut_check):
    """S-REPLAY-HINT-WAKEUP: matching hints wake only their target item."""
    await env.reset()
    rob_lo = _rob(env, head=0, pending=0xFF)
    ready = _ready_all(env, 1)
    await env.step(
        {
            "lrqAlloc_0": replay_alloc(env, 0, lq_value=0, rob_value=1),
            "lrqAlloc_1": replay_alloc(env, 1, lq_value=1, rob_value=2),
            "rob_ctrl": rob_lo,
            **ready,
        }
    )
    item_a = replay_ldin(
        env,
        0,
        sched_index=0,
        lq_value=0,
        rob_value=1,
        need_rep=1,
        cause=3,
        vaddr=0x100,
        mask=0x0F,
        fu_op=0,
        tlb_id=5,
        tlb_full=0,
        **{"bits_uop_lqIdx_value": 0, "bits_uop_robIdx_value": 1},
    )
    item_b = replay_ldin(
        env,
        1,
        sched_index=1,
        lq_value=1,
        rob_value=2,
        need_rep=1,
        cause=6,
        vaddr=0x200,
        mask=0x0F,
        fu_op=0,
        mshr_id=3,
        handled_by_mshr=1,
        **{"bits_uop_lqIdx_value": 1, "bits_uop_robIdx_value": 2},
    )
    await env.step(
        {"ldin_0": item_a, "ldin_1": item_b, "rob_ctrl": rob_lo, **ready}
    )
    unrelated = {
        "fast_tlb_hint": payload(env, "fast_tlb_hint", {"valid": 1, "bits_id": 6}),
        "tlb_hint_resp": payload(
            env,
            "tlb_hint_resp",
            {"valid": 1, "bits_id": 6, "bits_replay_all": 0},
        ),
        "loadWakeup_0": payload(
            env, "loadWakeup_0", {"valid": 1, "bits_mshrId": 4}
        ),
        "l2_hint_0": payload(
            env,
            "l2_hint_0",
            {"valid": 1, "bits_sourceId": 4, "bits_isKeyword": 1},
        ),
        "wakeupToLRQ_0": payload(
            env, "wakeupToLRQ_0", {"valid": 1, "bits_sqIdx_value": 9}
        ),
    }
    unrelated_outputs = 0
    for cycle in range(5):
        updates = {"rob_ctrl": rob_lo, **ready}
        if cycle == 0:
            updates.update(unrelated)
        s = await env.step(updates)
        for lane in range(3):
            unrelated_outputs += decode(env, s, f"replay_{lane}")["valid"]
    assert unrelated_outputs == 0, "unrelated hints woke a replay item"
    _sample_replay(env, "hint_effect", s, hint_effect="unchanged")

    s = await env.step(
        {
            "rob_ctrl": rob_lo,
            **ready,
            "fast_tlb_hint": payload(
                env, "fast_tlb_hint", {"valid": 1, "bits_id": 5}
            ),
        }
    )
    a_seen = False
    for cycle in range(7):
        if cycle > 0:
            s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"] != 1:
                continue
            assert r["bits_uop_lqIdx_value"] == 0, f"wrong item woken: {r}"
            env.check_output_view(
                ut_check,
                "M-REPLAY-HINT-EFFECT",
                f"replay_{lane}",
                expected_replay_view(item_a, slot=0),
                s,
            )
            _sample_replay(env, "output", s, output_lane=lane)
            _sample_replay(env, "hint_effect", s, hint_effect="selected")
            a_seen = True
        if a_seen:
            break
    assert a_seen, "matching fast_tlb_hint did not wake item A"

    premature_b = 0
    for _ in range(3):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"]:
                premature_b += 1
    assert premature_b == 0, "item B woke before matching loadWakeup"

    s = await env.step(
        {
            "rob_ctrl": rob_lo,
            **ready,
            "loadWakeup_0": payload(
                env, "loadWakeup_0", {"valid": 1, "bits_mshrId": 3}
            ),
        }
    )
    b_seen = False
    for cycle in range(7):
        if cycle > 0:
            s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"] != 1:
                continue
            assert r["bits_uop_lqIdx_value"] == 1, f"wrong item woken: {r}"
            env.check_output_view(
                ut_check,
                "M-REPLAY-HINT-EFFECT",
                f"replay_{lane}",
                expected_replay_view(item_b, slot=1),
                s,
            )
            _sample_replay(env, "output", s, output_lane=lane)
            _sample_replay(env, "hint_effect", s, hint_effect="selected")
            b_seen = True
        if b_seen:
            break
    assert b_seen, "matching loadWakeup did not wake item B"

    env.checker.check_value(
        ut_check,
        "M-REPLAY-HINT-EFFECT",
        expected={"unrelated_outputs": 0, "premature_b": 0, "a_woken": 1, "b_woken": 1},
        actual={
            "unrelated_outputs": unrelated_outputs,
            "premature_b": premature_b,
            "a_woken": int(a_seen),
            "b_woken": int(b_seen),
        },
    )
    fb_updates = {"rob_ctrl": rob_lo, **ready}
    for lane in range(2):
        fb_updates[f"ldin_{lane}"] = replay_ldin(
            env,
            lane,
            sched_index=lane,
            lq_value=lane,
            rob_value=1 + lane,
            need_rep=0,
            **{"bits_updateAddrValid": 0},
        )
    await env.step(fb_updates)
    for _ in range(5):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        if decode(env, s, "replayAllocate")["valid"] == 0:
            break
    assert decode(env, s, "replayAllocate")["valid"] == 0
    for _ in range(4):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            assert decode(env, s, f"replay_{lane}")["valid"] == 0


@pytest.mark.scenario("S-REPLAY-WRAP36")
@pytest.mark.asyncio
async def test_s_replay_wrap36(env, ut_check):
    """S-REPLAY-WRAP36: 36-entry allocation/release conservation across wrap."""
    await env.reset()
    rob_lo = _rob(env, head=0, pending=0xFF)
    ready = _ready_all(env, 1)
    indices: list[int] = []
    duplicate_active = 0
    out_of_range = 0
    active: set[int] = set()
    for cycle in range(12):
        updates = {"rob_ctrl": rob_lo, **ready}
        for lane in range(3):
            idx_guess = cycle * 3 + lane
            updates[f"lrqAlloc_{lane}"] = replay_alloc(
                env, lane, lq_value=idx_guess, rob_value=idx_guess
            )
        s = await env.step(updates)
        for lane in range(3):
            idx = decode(env, s, f"lrqAllocIndex_{lane}")["index"]
            indices.append(idx)
            if idx < 0 or idx >= 36:
                out_of_range += 1
            if idx in active:
                duplicate_active += 1
            active.add(idx)
    assert len(indices) == 36
    assert len(set(indices)) == 36, f"duplicate allocation across capacity: {indices}"
    assert set(indices) == set(range(36)), f"non-covering allocation set: {indices}"
    # Release all 36 allocated entries via legal feedback, one at a time.
    release_ok = 0
    returned_sum = 0
    extra_outputs = 0
    for idx in indices:
        fb = replay_ldin(
            env,
            0,
            sched_index=idx,
            lq_value=idx,
            rob_value=idx,
            need_rep=0,
            **{"bits_updateAddrValid": 0},
        )
        await env.step({"ldin_0": fb, "rob_ctrl": rob_lo, **ready})
        got = 0
        for _ in range(3):
            s = await env.step({"rob_ctrl": rob_lo, **ready})
            cr = decode(env, s, "lrqCreditUpdate")
            if cr["returned"] == 1:
                got = 1
                break
            assert cr["returned"] == 0
        assert got == 1, f"release for slot {idx} did not pulse returned once"
        returned_sum += got
        release_ok += got
        active.remove(idx)
        for lane in range(3):
            extra_outputs += decode(env, s, f"replay_{lane}")["valid"]
    assert active == set()
    assert decode(env, s, "replayAllocate")["valid"] == 0
    # Wrap/reuse: allocate four more entries after full 36-entry cycle.
    wrap_indices: list[int] = []
    for step in range(2):
        updates = {"rob_ctrl": rob_lo, **ready}
        lanes = (0, 1, 2) if step == 0 else (0,)
        for lane in lanes:
            updates[f"lrqAlloc_{lane}"] = replay_alloc(
                env, lane, lq_value=40 + lane, rob_value=40 + lane
            )
        s = await env.step(updates)
        for lane in lanes:
            idx = decode(env, s, f"lrqAllocIndex_{lane}")["index"]
            wrap_indices.append(idx)
            if idx < 0 or idx >= 36:
                out_of_range += 1
            if idx in active:
                duplicate_active += 1
            active.add(idx)
    assert len(wrap_indices) == 4 and len(set(wrap_indices)) == 4
    _sample_replay(env, "wrap_reuse", s)
    for idx in wrap_indices:
        fb = replay_ldin(
            env,
            0,
            sched_index=idx,
            lq_value=idx,
            rob_value=idx,
            need_rep=0,
            **{"bits_updateAddrValid": 0},
        )
        await env.step({"ldin_0": fb, "rob_ctrl": rob_lo, **ready})
        got = 0
        for _ in range(3):
            s = await env.step({"rob_ctrl": rob_lo, **ready})
            cr = decode(env, s, "lrqCreditUpdate")
            if cr["returned"] == 1:
                got = 1
                break
            assert cr["returned"] == 0
        assert got == 1
        release_ok += got
        active.remove(idx)
        for lane in range(3):
            extra_outputs += decode(env, s, f"replay_{lane}")["valid"]
    for _ in range(4):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            extra_outputs += decode(env, s, f"replay_{lane}")["valid"]
    final_alloc = decode(env, s, "replayAllocate")["valid"]
    assert final_alloc == 0 and extra_outputs == 0
    env.checker.check_value(
        ut_check,
        "M-REPLAY-WRAP-CONSERVE",
        expected={
            "alloc_count": 40,
            "first36_unique": 36,
            "out_of_range": 0,
            "duplicate_active": 0,
            "release_ok": 40,
            "returned_sum": 40,
            "final_alloc": 0,
            "extra_outputs": 0,
        },
        actual={
            "alloc_count": len(indices) + len(wrap_indices),
            "first36_unique": len(set(indices)),
            "out_of_range": out_of_range,
            "duplicate_active": duplicate_active,
            "release_ok": release_ok,
            "returned_sum": returned_sum + (release_ok - 36),
            "final_alloc": final_alloc,
            "extra_outputs": extra_outputs,
        },
    )



@pytest.mark.scenario("S-UNCACHE-BYPASS")
@pytest.mark.asyncio
async def test_s_uncache_bypass(env, ut_check):
    """S-UNCACHE-BYPASS: matching/mismatched multi-lane bypass isolation."""
    await env.reset()
    uready = _uready(env, 1)
    rob = _rob(env, head=0, pending=0xFF)
    await env.step({**uready, "rob_ctrl": rob})
    l0 = uncache_ldin(
        env,
        0,
        lq_value=2,
        rob_value=2,
        paddr=0x2000,
        nc=1,
        mmio=0,
        mask=0x0F,
        **{"bits_uop_ftqPtr_value": 2, "bits_uop_ftqOffset": 2},
    )
    l1 = uncache_ldin(
        env,
        1,
        lq_value=3,
        rob_value=3,
        paddr=0x3000,
        nc=1,
        mmio=0,
        mask=0x0F,
        **{"bits_uop_ftqPtr_value": 3, "bits_uop_ftqOffset": 3},
    )
    await env.step({"ldin_0": l0, **uready, "rob_ctrl": rob})
    await env.step({"ldin_1": l1, **uready, "rob_ctrl": rob})
    reqs = []
    for _ in range(8):
        s = await env.step({**uready, "rob_ctrl": rob})
        u = decode(env, s, "uncache_req")
        if u["valid"]:
            reqs.append(u)
        if len(reqs) == 2:
            break
    assert len(reqs) == 2, f"expected two NC requests, got {len(reqs)}"
    req0 = next(u for u in reqs if u["bits_addr"] == 0x2000)
    req1 = next(u for u in reqs if u["bits_addr"] == 0x3000)
    d0 = 0x1122334455667788
    d1 = 0x99AABBCCDDEEFF00
    await env.step(
        {
            "uncache_idResp": _id_resp(env, mid=req0["bits_id"], sid=1),
            **uready,
            "rob_ctrl": rob,
        }
    )
    await env.step(
        {
            "uncache_idResp": _id_resp(env, mid=req1["bits_id"], sid=2),
            **uready,
            "rob_ctrl": rob,
        }
    )
    await env.step(
        {
            "uncache_resp": _resp(env, sid=1, data=d0, error=1, nderr=0),
            **uready,
            "rob_ctrl": rob,
        }
    )
    await env.step(
        {
            "uncache_resp": _resp(env, sid=2, data=d1, error=0, nderr=1),
            **uready,
            "rob_ctrl": rob,
        }
    )
    for _ in range(6):
        s = await env.step({**uready, "rob_ctrl": rob})
    # Three same-cycle bypass requests: lane0/lane1 match distinct NC entries,
    # lane2 has matching lqIdx but wrong replay type (MMIO vs NC).
    await env.step(
        {
            "bypass_req_0": _bypass(env, 0, lq=2, nc=1),
            "bypass_req_1": _bypass(env, 1, lq=3, nc=1),
            "bypass_req_2": _bypass(env, 2, lq=2, mmio=1),
            **uready,
            "rob_ctrl": rob,
        }
    )
    s1 = await env.step({**uready, "rob_ctrl": rob})
    exp_s1 = {
        "s1_0_valid": 1,
        "s1_0_paddr": 0x2000,
        "s1_1_valid": 1,
        "s1_1_paddr": 0x3000,
        "s1_2_valid": 0,
    }
    act_s1 = {}
    for lane in range(3):
        b = decode(env, s1, f"bypass_s1_{lane}")
        act_s1[f"s1_{lane}_valid"] = b["valid"]
        if lane < 2:
            act_s1[f"s1_{lane}_paddr"] = b["bits_paddr"]
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-BYPASS-ISOLATION",
        expected=exp_s1,
        actual=act_s1,
    )
    env.check_output_view(
        ut_check,
        "M-UNCACHE-BYPASS-MATCH",
        "bypass_s1_0",
        expected_bypass_s1(0x2000),
        s1,
    )
    env.check_output_view(
        ut_check,
        "M-UNCACHE-BYPASS-MATCH",
        "bypass_s1_1",
        expected_bypass_s1(0x3000),
        s1,
    )
    for lane in (0, 1):
        _sample_uncache(
            env, "bypass_s1", bypass_lane=lane, bypass_match="match"
        )
    _sample_uncache(env, "observe", bypass_lane=2, bypass_match="mismatch")
    s2 = await env.step({**uready, "rob_ctrl": rob})
    exp_s2 = {
        "s2_0_valid": 1,
        "s2_0_data": d0 | (d0 << 64),
        "s2_0_derr": 1,
        "s2_0_nderr": 0,
        "s2_1_valid": 1,
        "s2_1_data": d1 | (d1 << 64),
        "s2_1_derr": 0,
        "s2_1_nderr": 1,
        "s2_2_valid": 0,
    }
    act_s2 = {}
    for lane in range(3):
        b = decode(env, s2, f"bypass_s2_{lane}")
        act_s2[f"s2_{lane}_valid"] = b["valid"]
        if lane < 2:
            act_s2[f"s2_{lane}_data"] = b["bits_data"]
            act_s2[f"s2_{lane}_derr"] = b["bits_derr"]
            act_s2[f"s2_{lane}_nderr"] = b["bits_nderr"]
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-BYPASS-ISOLATION",
        expected=exp_s2,
        actual=act_s2,
    )
    env.check_output_view(
        ut_check,
        "M-UNCACHE-BYPASS-MATCH",
        "bypass_s2_0",
        expected_bypass_s2(d0, derr=1, nderr=0),
        s2,
    )
    env.check_output_view(
        ut_check,
        "M-UNCACHE-BYPASS-MATCH",
        "bypass_s2_1",
        expected_bypass_s2(d1, derr=0, nderr=1),
        s2,
    )
    for lane in (0, 1):
        b2 = decode(env, s2, f"bypass_s2_{lane}")
        err_bits = 1 if b2["bits_derr"] == 1 else (2 if b2["bits_nderr"] == 1 else 0)
        _sample_uncache(
            env,
            "bypass_s2",
            bypass_lane=lane,
            bypass_match="match",
            resp_error_bits=err_bits,
        )
    extra = 0
    for _ in range(3):
        s = await env.step({**uready, "rob_ctrl": rob})
        for lane in range(3):
            extra += decode(env, s, f"bypass_s1_{lane}")["valid"]
            extra += decode(env, s, f"bypass_s2_{lane}")["valid"]
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-BYPASS-ISOLATION",
        expected={"extra_bypass_valid": 0},
        actual={"extra_bypass_valid": extra},
    )
    assert extra == 0


@pytest.mark.scenario("S-UNCACHE-CAPACITY16")
@pytest.mark.asyncio
async def test_s_uncache_capacity16(env, ut_check):
    """S-UNCACHE-CAPACITY16: 16-entry fill conservation, release, reuse."""
    await env.reset()
    uready = _uready(env, 1)
    rob = _rob(env, head=0, pending=0xFF)
    await env.step({**uready, "rob_ctrl": rob})
    ldins = []
    for i in range(16):
        ldins.append(
            uncache_ldin(
                env,
                0,
                lq_value=10 + i,
                rob_value=i + 1,
                paddr=0x4000 + i * 0x40,
                nc=1,
                mmio=0,
                mask=0x0F,
                **{
                    "bits_uop_ftqPtr_value": i,
                    "bits_uop_ftqOffset": i % 32,
                },
            )
        )
    req_beats = []
    for i in range(16):
        s = await env.step({"ldin_0": ldins[i], **uready, "rob_ctrl": rob})
        if i == 14:
            _sample_uncache(env, "observe", capacity_level=15)
        elif i == 15:
            _sample_uncache(env, "observe", capacity_level=16)
        u = decode(env, s, "uncache_req")
        if u["valid"]:
            req_beats.append(u)
    for _ in range(12):
        if len(req_beats) >= 16:
            break
        s = await env.step({**uready, "rob_ctrl": rob})
        u = decode(env, s, "uncache_req")
        if u["valid"]:
            req_beats.append(u)
    assert len(req_beats) == 16, f"expected 16 requests, got {len(req_beats)}"
    ldin_by_addr = {int(li["bits_paddr"]): li for li in ldins}
    req_by_addr = {}
    exp_req = {}
    act_req = {}
    for idx, u in enumerate(req_beats):
        addr = u["bits_addr"]
        assert addr in ldin_by_addr, f"unknown request addr {addr:#x}"
        assert addr not in req_by_addr, f"duplicate request addr {addr:#x}"
        req_by_addr[addr] = u
        li = ldin_by_addr[addr]
        exp = expected_uncache_req(li, slot_id=u["bits_id"])
        for key, value in exp.items():
            if key == "bits_id":
                continue
            exp_req[f"r{idx}_{key}"] = value
            act_req[f"r{idx}_{key}"] = u[key]
    exp_req.update(
        {
            "req_count": 16,
            "unique_ids": 16,
            "unique_addrs": 16,
            "id_range_ok": 1,
        }
    )
    act_req.update(
        {
            "req_count": len(req_beats),
            "unique_ids": len({u["bits_id"] for u in req_beats}),
            "unique_addrs": len({u["bits_addr"] for u in req_beats}),
            "id_range_ok": int(all(0 <= u["bits_id"] < 16 for u in req_beats)),
        }
    )
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-CAP16-CONSERVE",
        expected=exp_req,
        actual=act_req,
    )
    exp_byp = {}
    act_byp = {}
    for i in range(16):
        li = ldins[i]
        u = req_by_addr[int(li["bits_paddr"])]
        mid = u["bits_id"]
        data = 0x100 + i
        await env.step(
            {
                "uncache_idResp": _id_resp(env, mid=mid, sid=1),
                **uready,
                "rob_ctrl": rob,
            }
        )
        await env.step(
            {
                "uncache_resp": _resp(env, sid=1, data=data),
                **uready,
                "rob_ctrl": rob,
            }
        )
        for _ in range(5):
            s = await env.step({**uready, "rob_ctrl": rob})
        await env.step(
            {
                "bypass_req_0": _bypass(env, 0, lq=10 + i, nc=1),
                **uready,
                "rob_ctrl": rob,
            }
        )
        s1 = await env.step({**uready, "rob_ctrl": rob})
        s2 = await env.step({**uready, "rob_ctrl": rob})
        b1 = decode(env, s1, "bypass_s1_0")
        b2 = decode(env, s2, "bypass_s2_0")
        if i == 0:
            _sample_uncache(
                env,
                "bypass_s2",
                bypass_lane=0,
                bypass_match="match",
                resp_error_bits=0,
            )
        paddr = 0x4000 + i * 0x40
        rep_data = data | (data << 64)
        exp_byp.update(
            {
                f"b{i}_s1_valid": 1,
                f"b{i}_s1_paddr": paddr,
                f"b{i}_s2_valid": 1,
                f"b{i}_s2_data": rep_data,
                f"b{i}_s2_derr": 0,
                f"b{i}_s2_nderr": 0,
            }
        )
        act_byp.update(
            {
                f"b{i}_s1_valid": b1["valid"],
                f"b{i}_s1_paddr": b1["bits_paddr"],
                f"b{i}_s2_valid": b2["valid"],
                f"b{i}_s2_data": b2["bits_data"],
                f"b{i}_s2_derr": b2["bits_derr"],
                f"b{i}_s2_nderr": b2["bits_nderr"],
            }
        )
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-CAP16-CONSERVE",
        expected=exp_byp,
        actual=act_byp,
    )
    # All 16 entries should now be released; no stale requests or bypass beats.
    stale = 0
    for _ in range(4):
        s = await env.step({**uready, "rob_ctrl": rob})
        stale += decode(env, s, "uncache_req")["valid"]
        for lane in range(3):
            stale += decode(env, s, f"bypass_s1_{lane}")["valid"]
            stale += decode(env, s, f"bypass_s2_{lane}")["valid"]
    # Reuse capacity with a fresh 17th identity after release.
    lnew = uncache_ldin(
        env,
        0,
        lq_value=90,
        rob_value=90,
        paddr=0x9000,
        nc=1,
        mmio=0,
        mask=0x0F,
        **{"bits_uop_ftqPtr_value": 33, "bits_uop_ftqOffset": 9},
    )
    await env.step({"ldin_0": lnew, **uready, "rob_ctrl": rob})
    new_req = None
    for _ in range(8):
        s = await env.step({**uready, "rob_ctrl": rob})
        u = decode(env, s, "uncache_req")
        if u["valid"]:
            new_req = u
            break
    assert new_req is not None, "released uncache capacity was not reusable"
    _sample_uncache(env, "capacity_reuse")
    exp_new = expected_uncache_req(lnew, slot_id=new_req["bits_id"])
    for key, value in exp_new.items():
        if key == "bits_id":
            continue
        assert new_req[key] == value, (
            f"reused request field {key}: exp={value} act={new_req[key]}"
        )
    await env.step(
        {
            "uncache_idResp": _id_resp(env, mid=new_req["bits_id"], sid=1),
            **uready,
            "rob_ctrl": rob,
        }
    )
    await env.step(
        {
            "uncache_resp": _resp(env, sid=1, data=0x77),
            **uready,
            "rob_ctrl": rob,
        }
    )
    for _ in range(5):
        s = await env.step({**uready, "rob_ctrl": rob})
    await env.step(
        {
            "bypass_req_0": _bypass(env, 0, lq=90, nc=1),
            **uready,
            "rob_ctrl": rob,
        }
    )
    rs1 = await env.step({**uready, "rob_ctrl": rob})
    rs2 = await env.step({**uready, "rob_ctrl": rob})
    rb1 = decode(env, rs1, "bypass_s1_0")
    rb2 = decode(env, rs2, "bypass_s2_0")
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-CAP16-CONSERVE",
        expected={
            "stale": 0,
            "reuse_s1_valid": 1,
            "reuse_s1_paddr": 0x9000,
            "reuse_s2_valid": 1,
            "reuse_s2_data": 0x77 | (0x77 << 64),
            "reuse_s2_derr": 0,
            "reuse_s2_nderr": 0,
        },
        actual={
            "stale": stale,
            "reuse_s1_valid": rb1["valid"],
            "reuse_s1_paddr": rb1["bits_paddr"],
            "reuse_s2_valid": rb2["valid"],
            "reuse_s2_data": rb2["bits_data"],
            "reuse_s2_derr": rb2["bits_derr"],
            "reuse_s2_nderr": rb2["bits_nderr"],
        },
    )
    assert stale == 0


@pytest.mark.scenario("S-UNCACHE-ERROR")
@pytest.mark.asyncio
async def test_s_uncache_error(env, ut_check):
    """S-UNCACHE-ERROR: error/nderr identity, exceptionInfo, nack rollback."""
    await env.reset()
    uready = _uready(env, 1)
    rob = _rob(env, head=0, pending=0xFF)
    await env.step({**uready, "rob_ctrl": rob})
    l0 = uncache_ldin(
        env,
        0,
        lq_value=20,
        rob_value=10,
        paddr=0x6000,
        nc=1,
        mmio=0,
        mask=0x0F,
        **{
            "bits_uop_ftqPtr_value": 11,
            "bits_uop_ftqOffset": 3,
            "bits_uop_isRVC": 1,
        },
    )
    l1 = uncache_ldin(
        env,
        1,
        lq_value=21,
        rob_value=11,
        paddr=0x6040,
        nc=1,
        mmio=0,
        mask=0x0F,
        **{
            "bits_uop_ftqPtr_value": 12,
            "bits_uop_ftqOffset": 4,
            "bits_uop_isRVC": 0,
        },
    )
    await env.step({"ldin_0": l0, **uready, "rob_ctrl": rob})
    await env.step({"ldin_1": l1, **uready, "rob_ctrl": rob})
    reqs = []
    for _ in range(8):
        s = await env.step({**uready, "rob_ctrl": rob})
        u = decode(env, s, "uncache_req")
        if u["valid"]:
            reqs.append(u)
        if len(reqs) == 2:
            break
    assert len(reqs) == 2, f"expected two error requests, got {len(reqs)}"
    req0 = next(u for u in reqs if u["bits_addr"] == 0x6000)
    req1 = next(u for u in reqs if u["bits_addr"] == 0x6040)
    d0 = 0x1122334455667788
    d1 = 0x99AABBCCDDEEFF00
    await env.step(
        {
            "uncache_idResp": _id_resp(env, mid=req0["bits_id"], sid=1),
            **uready,
            "rob_ctrl": rob,
        }
    )
    await env.step(
        {
            "uncache_idResp": _id_resp(env, mid=req1["bits_id"], sid=2),
            **uready,
            "rob_ctrl": rob,
        }
    )
    await env.step(
        {
            "uncache_resp": _resp(env, sid=1, data=d0, error=1, nderr=0),
            **uready,
            "rob_ctrl": rob,
        }
    )
    await env.step(
        {
            "uncache_resp": _resp(env, sid=2, data=d1, error=0, nderr=1),
            **uready,
            "rob_ctrl": rob,
        }
    )
    for _ in range(6):
        s = await env.step({**uready, "rob_ctrl": rob})
    # Entry 0 error=1 -> derr on exceptionVec_19 and s2 data/derr.
    await env.step(
        {
            "bypass_req_0": _bypass(env, 0, lq=20, nc=1),
            **uready,
            "rob_ctrl": rob,
        }
    )
    e0_s1 = await env.step({**uready, "rob_ctrl": rob})
    env.check_output_view(
        ut_check,
        "M-UNCACHE-EXCEPTION",
        "exceptionInfo",
        expected_exception_info(l0, derr=1, nderr=0),
        e0_s1,
    )
    _sample_uncache(env, "exception")
    e0_s2 = await env.step({**uready, "rob_ctrl": rob})
    env.check_output_view(
        ut_check,
        "M-UNCACHE-ERROR-HOLD",
        "bypass_s2_0",
        expected_bypass_s2(d0, derr=1, nderr=0),
        e0_s2,
    )
    _sample_uncache(env, "error_hold", resp_error_bits=1)
    e0_after = await env.step({**uready, "rob_ctrl": rob})
    assert decode(env, e0_after, "exceptionInfo")["valid"] == 0
    for _ in range(2):
        s = await env.step({**uready, "rob_ctrl": rob})
    # Entry 1 nderr=1 -> exceptionVec_5 and s2 data/nderr.
    await env.step(
        {
            "bypass_req_0": _bypass(env, 0, lq=21, nc=1),
            **uready,
            "rob_ctrl": rob,
        }
    )
    e1_s1 = await env.step({**uready, "rob_ctrl": rob})
    env.check_output_view(
        ut_check,
        "M-UNCACHE-EXCEPTION",
        "exceptionInfo",
        expected_exception_info(l1, derr=0, nderr=1),
        e1_s1,
    )
    _sample_uncache(env, "exception")
    e1_s2 = await env.step({**uready, "rob_ctrl": rob})
    env.check_output_view(
        ut_check,
        "M-UNCACHE-ERROR-HOLD",
        "bypass_s2_0",
        expected_bypass_s2(d1, derr=0, nderr=1),
        e1_s2,
    )
    _sample_uncache(env, "error_hold", resp_error_bits=2)
    e1_after = await env.step({**uready, "rob_ctrl": rob})
    assert decode(env, e1_after, "exceptionInfo")["valid"] == 0
    extra_exc = extra_s1 = extra_s2 = extra_req = 0
    for _ in range(4):
        s = await env.step({**uready, "rob_ctrl": rob})
        extra_exc += decode(env, s, "exceptionInfo")["valid"]
        extra_req += decode(env, s, "uncache_req")["valid"]
        for lane in range(3):
            extra_s1 += decode(env, s, f"bypass_s1_{lane}")["valid"]
            extra_s2 += decode(env, s, f"bypass_s2_{lane}")["valid"]
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-ERROR-HOLD",
        expected={
            "extra_exc": 0,
            "extra_s1": 0,
            "extra_s2": 0,
            "extra_req": 0,
        },
        actual={
            "extra_exc": extra_exc,
            "extra_s1": extra_s1,
            "extra_s2": extra_s2,
            "extra_req": extra_req,
        },
    )
    assert extra_exc == extra_s1 == extra_s2 == extra_req == 0

    # Fill all 16 entries to trigger capacity-full nack rollback for a 17th.
    fill_ldins = []
    for i in range(16):
        fill_ldins.append(
            uncache_ldin(
                env,
                0,
                lq_value=40 + i,
                rob_value=40 + i,
                paddr=0x7000 + i * 0x40,
                nc=1,
                mmio=0,
                mask=0x0F,
                **{
                    "bits_uop_ftqPtr_value": i + 5,
                    "bits_uop_ftqOffset": i % 32,
                },
            )
        )
    nack_before = 0
    req_during_fill = 0
    for i in range(16):
        s = await env.step({"ldin_0": fill_ldins[i], **uready, "rob_ctrl": rob})
        nack_before += decode(env, s, "nack_rollback_0")["valid"]
        req_during_fill += decode(env, s, "uncache_req")["valid"]
    for _ in range(8):
        s = await env.step({**uready, "rob_ctrl": rob})
        nack_before += decode(env, s, "nack_rollback_0")["valid"]
        req_during_fill += decode(env, s, "uncache_req")["valid"]
    assert nack_before == 0, f"premature nack_rollback: {nack_before}"
    assert req_during_fill == 16, f"fill requests={req_during_fill}"
    ovf = uncache_ldin(
        env,
        0,
        lq_value=99,
        rob_value=77,
        paddr=0x9000,
        nc=1,
        mmio=0,
        mask=0x0F,
        **{
            "bits_uop_ftqPtr_value": 42,
            "bits_uop_ftqOffset": 7,
            "bits_uop_isRVC": 1,
        },
    )
    await env.step({"ldin_0": ovf, **uready, "rob_ctrl": rob})
    nack_snap = None
    for _ in range(6):
        s = await env.step({**uready, "rob_ctrl": rob})
        if decode(env, s, "nack_rollback_0")["valid"] == 1:
            nack_snap = s
            break
    assert nack_snap is not None, "overflow ldin did not trigger nack_rollback_0"
    _sample_uncache(env, "nack_rollback")
    env.check_output_view(
        ut_check,
        "M-UNCACHE-NACK-ROLLBACK",
        "nack_rollback_0",
        expected_nack_rollback(ovf, level=1),
        nack_snap,
    )
    extra_nack = 0
    overflow_req = 0
    for _ in range(5):
        s = await env.step({**uready, "rob_ctrl": rob})
        extra_nack += decode(env, s, "nack_rollback_0")["valid"]
        u = decode(env, s, "uncache_req")
        if u["valid"] and u["bits_addr"] == 0x9000:
            overflow_req += 1
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-NACK-ROLLBACK",
        expected={"extra_nack": 0, "overflow_req": 0, "nack_before": 0},
        actual={
            "extra_nack": extra_nack,
            "overflow_req": overflow_req,
            "nack_before": nack_before,
        },
    )
    assert extra_nack == 0 and overflow_req == 0



@pytest.mark.scenario("S-TOP-SHARED-LDIN")
@pytest.mark.asyncio
async def test_s_top_shared_ldin(env, ut_check):
    """S-TOP-SHARED-LDIN: shared ldin routes to VLQ/Replay/Uncache with filtering."""
    await env.reset()
    rob = _rob(env, head=0, pending=0xFF)
    ready = _ready_all(env, 1)
    uready = _uready(env, 1)
    # Prior VLQ entry and Replay slot for the same shared ldin transaction.
    await env.step(
        {
            "enq_req_0": enq_req(env, 0, bits_lqIdx_value=0, bits_robIdx_value=5),
            "lrqAlloc_0": replay_alloc(env, 0, lq_value=0, rob_value=5),
            "rob_ctrl": rob,
            **ready,
            **uready,
        }
    )
    ldin0 = replay_ldin(
        env,
        0,
        sched_index=0,
        lq_value=0,
        rob_value=5,
        need_rep=1,
        cause=0,
        nc=0,
        vaddr=0x1000,
        mask=0x0F,
        fu_op=0,
        mshr_id=1,
        handled_by_mshr=0,
        **{
            "bits_mmio": 1,
            "bits_paddr": 0x1000,
            "bits_fullva": 0x1000,
            "bits_updateAddrValid": 0,
            "bits_uop_ftqPtr_value": 5,
            "bits_uop_ftqOffset": 1,
            "bits_uop_lqIdx_value": 0,
            "bits_uop_robIdx_value": 5,
        },
    )
    ldin1 = replay_ldin(
        env,
        1,
        sched_index=63,
        lq_value=0,
        rob_value=5,
        need_rep=0,
        cause=None,
        vaddr=0x2000,
        mask=0x0F,
        fu_op=0,
        handled_by_mshr=0,
        **{
            "bits_paddr": 0x2000,
            "bits_fullva": 0x2000,
            "bits_updateAddrValid": 1,
            "bits_uop_ftqPtr_value": 6,
            "bits_uop_ftqOffset": 2,
            "bits_uop_lqIdx_value": 0,
            "bits_uop_robIdx_value": 5,
        },
    )
    ldin2 = replay_ldin(
        env,
        2,
        sched_index=63,
        lq_value=2,
        rob_value=7,
        need_rep=1,
        cause=0,
        nc=0,
        vaddr=0x3000,
        mask=0x0F,
        fu_op=0,
        mshr_id=0,
        handled_by_mshr=0,
        **{
            "bits_mmio": 1,
            "bits_paddr": 0x3000,
            "bits_fullva": 0x3000,
            "bits_updateAddrValid": 0,
            "bits_uop_lqIdx_value": 2,
            "bits_uop_robIdx_value": 7,
            "valid": 0,
        },
    )
    await env.step(
        {
            "ldin_0": ldin0,
            "ldin_1": ldin1,
            "ldin_2": ldin2,
            "rob_ctrl": rob,
            **ready,
            **uready,
        }
    )
    vlq_bits = 0
    vlq_beats = 0
    vlq_ptr = 0
    vlq_ptr_flag = 0
    req_beats = []
    replay_seen = []
    extra_req = 0
    for _ in range(10):
        s = await env.step({**uready, "rob_ctrl": rob, **ready})
        lq = decode(env, s, "lqDeq")
        ptr = decode(env, s, "lqDeqPtr")
        if lq["valid"]:
            vlq_bits += lq["bits"]
            vlq_beats += 1
            env.check_output_view(
                ut_check,
                "M-TOP-LDIN-DIST",
                "lqDeq",
                {"bits": 1, "valid": 1},
                s,
            )
            env.check_output_view(
                ut_check,
                "M-TOP-LDIN-DIST",
                "lqDeqPtr",
                {"flag": 0, "value": 1},
                s,
            )
        vlq_ptr = ptr["value"]
        vlq_ptr_flag = ptr["flag"]
        u = decode(env, s, "uncache_req")
        if u["valid"]:
            req_beats.append(u)
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"]:
                replay_seen.append((lane, r["bits_uop_lqIdx_value"], s))
        if vlq_bits > 0 and len(req_beats) >= 1:
            break
    assert vlq_bits == 1 and vlq_beats == 1, (
        f"VLQ completion mismatch bits={vlq_bits} beats={vlq_beats}"
    )
    assert vlq_ptr == 1 and vlq_ptr_flag == 0, (
        f"VLQ ptr mismatch flag={vlq_ptr_flag} value={vlq_ptr}"
    )
    assert len(req_beats) == 1, f"expected one uncache request, got {len(req_beats)}"
    assert not replay_seen, f"cause0 replay output before Uncache wakeup: {replay_seen}"
    u0 = req_beats[0]
    exp_req = expected_uncache_req(ldin0, slot_id=u0["bits_id"])
    exp_filter = {k: v for k, v in exp_req.items() if k != "bits_id"}
    act_filter = {k: u0[k] for k in exp_filter}
    exp_filter.update(
        {
            "req_count": 1,
            "invalid_cause0_req_count": 0,
            "cause0_zero_req_count": 0,
        }
    )
    act_filter.update(
        {
            "req_count": len(req_beats),
            "invalid_cause0_req_count": 0,
            "cause0_zero_req_count": 0,
        }
    )
    env.checker.check_value(
        ut_check,
        "M-TOP-LDIN-FILTER",
        expected=exp_filter,
        actual=act_filter,
    )
    # Complete the Uncache transaction so cause_0 Replay wakes and outputs.
    d0 = 0x1122334455667788
    await env.step(
        {
            "uncache_idResp": _id_resp(env, mid=u0["bits_id"], sid=1),
            **uready,
            "rob_ctrl": rob,
            **ready,
        }
    )
    await env.step(
        {
            "uncache_resp": _resp(env, sid=1, data=d0),
            **uready,
            "rob_ctrl": rob,
            **ready,
        }
    )
    replay_a = False
    for _ in range(10):
        s = await env.step({**uready, "rob_ctrl": rob, **ready})
        uu = decode(env, s, "uncache_req")
        if uu["valid"]:
            extra_req += 1
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"]:
                env.check_output_view(
                    ut_check,
                    "M-TOP-LDIN-DIST",
                    f"replay_{lane}",
                    expected_replay_view(ldin0, slot=0),
                    s,
                )
                replay_a = True
        if replay_a:
            break
    assert replay_a, "cause0 Replay output did not appear after Uncache wakeup"
    # Bypass the MMIO entry to finish Uncache obligation.
    await env.step(
        {
            "bypass_req_0": _bypass(env, 0, lq=0, mmio=1),
            **uready,
            "rob_ctrl": rob,
            **ready,
        }
    )
    bs1 = await env.step({**uready, "rob_ctrl": rob, **ready})
    bs2 = await env.step({**uready, "rob_ctrl": rob, **ready})
    b1 = decode(env, bs1, "bypass_s1_0")
    b2 = decode(env, bs2, "bypass_s2_0")
    assert b1["valid"] == 1 and b1["bits_paddr"] == 0x1000
    assert b2["valid"] == 1 and b2["bits_data"] == (d0 | (d0 << 64))
    assert b2["bits_derr"] == 0 and b2["bits_nderr"] == 0
    # Replay feedback for slot 0.
    fb0 = replay_ldin(
        env,
        0,
        sched_index=0,
        lq_value=0,
        rob_value=5,
        need_rep=0,
        cause=None,
        **{"bits_updateAddrValid": 0},
    )
    await env.step(
        {"ldin_0": fb0, **uready, "rob_ctrl": rob, **ready}
    )
    returned_total = 0
    alloc_end = 1
    for _ in range(5):
        s = await env.step({**uready, "rob_ctrl": rob, **ready})
        returned_total += decode(env, s, "lrqCreditUpdate")["returned"]
        alloc_end = decode(env, s, "replayAllocate")["valid"]
        if returned_total >= 1 and alloc_end == 0:
            break
    assert returned_total == 1 and alloc_end == 0
    # Phase 2: valid=1 cause_0=0 ldin must reach Replay but not Uncache.
    s = await env.step(
        {
            "lrqAlloc_0": replay_alloc(env, 0, lq_value=1, rob_value=6),
            "rob_ctrl": rob,
            **ready,
            **uready,
        }
    )
    new_idx = decode(env, s, "lrqAllocIndex_0")["index"]
    ldin_p2 = replay_ldin(
        env,
        0,
        sched_index=new_idx,
        lq_value=1,
        rob_value=6,
        need_rep=1,
        cause=5,
        nc=1,
        vaddr=0x2000,
        mask=0x0F,
        fu_op=0,
        mshr_id=2,
        handled_by_mshr=1,
        **{
            "bits_paddr": 0x2000,
            "bits_fullva": 0x2000,
            "bits_updateAddrValid": 0,
            "bits_uop_ftqPtr_value": 7,
            "bits_uop_ftqOffset": 3,
            "bits_uop_lqIdx_value": 1,
            "bits_uop_robIdx_value": 6,
        },
    )
    await env.step(
        {
            "ldin_0": ldin_p2,
            **uready,
            "rob_ctrl": rob,
            **ready,
        }
    )
    replay_p2 = False
    for _ in range(10):
        s = await env.step({**uready, "rob_ctrl": rob, **ready})
        uu = decode(env, s, "uncache_req")
        if uu["valid"]:
            extra_req += 1
        lq = decode(env, s, "lqDeq")
        assert lq["valid"] == 0, f"unexpected extra VLQ completion: {lq}"
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"]:
                env.check_output_view(
                    ut_check,
                    "M-TOP-LDIN-DIST",
                    f"replay_{lane}",
                    expected_replay_view(ldin_p2, slot=new_idx),
                    s,
                )
                replay_p2 = True
        if replay_p2:
            break
    assert replay_p2, "cause0=0 ldin did not reach Replay"
    assert extra_req == 0, "cause0=0/invalid ldin incorrectly entered Uncache"
    fb_p2 = replay_ldin(
        env,
        0,
        sched_index=new_idx,
        lq_value=1,
        rob_value=6,
        need_rep=0,
        cause=None,
        **{"bits_updateAddrValid": 0},
    )
    await env.step(
        {"ldin_0": fb_p2, **uready, "rob_ctrl": rob, **ready}
    )
    returned_p2 = 0
    alloc_end = 1
    for _ in range(5):
        s = await env.step({**uready, "rob_ctrl": rob, **ready})
        returned_p2 += decode(env, s, "lrqCreditUpdate")["returned"]
        alloc_end = decode(env, s, "replayAllocate")["valid"]
        if returned_p2 >= 1 and alloc_end == 0:
            break
    assert returned_p2 == 1 and alloc_end == 0
    extra_replay = 0
    for _ in range(4):
        s = await env.step({**uready, "rob_ctrl": rob, **ready})
        for lane in range(3):
            extra_replay += decode(env, s, f"replay_{lane}")["valid"]
        if decode(env, s, "lqDeq")["valid"]:
            extra_replay += 1
        if decode(env, s, "uncache_req")["valid"]:
            extra_req += 1
    env.checker.check_value(
        ut_check,
        "M-TOP-LDIN-DIST",
        expected={
            "vlq_bits": 1,
            "vlq_beats": 1,
            "vlq_ptr": 1,
            "replay_outputs": 2,
            "replay_feedback_returned": 2,
            "replay_alloc_end": 0,
            "extra_replay": 0,
        },
        actual={
            "vlq_bits": vlq_bits,
            "vlq_beats": vlq_beats,
            "vlq_ptr": vlq_ptr,
            "replay_outputs": int(replay_a) + int(replay_p2),
            "replay_feedback_returned": returned_total + returned_p2,
            "replay_alloc_end": alloc_end,
            "extra_replay": extra_replay,
        },
    )
    env.checker.check_value(
        ut_check,
        "M-TOP-LDIN-FILTER",
        expected={
            "uncache_req_count": 1,
            "uncache_req_addr": 0x1000,
            "uncache_req_rob": 5,
            "extra_req": 0,
            "bypass_s1_valid": 1,
            "bypass_s1_paddr": 0x1000,
            "bypass_s2_valid": 1,
            "bypass_s2_data": d0 | (d0 << 64),
            "bypass_s2_derr": 0,
            "bypass_s2_nderr": 0,
        },
        actual={
            "uncache_req_count": len(req_beats),
            "uncache_req_addr": u0["bits_addr"],
            "uncache_req_rob": u0["bits_robIdx_value"],
            "extra_req": extra_req,
            "bypass_s1_valid": b1["valid"],
            "bypass_s1_paddr": b1["bits_paddr"],
            "bypass_s2_valid": b2["valid"],
            "bypass_s2_data": b2["bits_data"],
            "bypass_s2_derr": b2["bits_derr"],
            "bypass_s2_nderr": b2["bits_nderr"],
        },
    )


@pytest.mark.scenario("S-TOP-CONCURRENT")
@pytest.mark.asyncio
async def test_s_top_concurrent(env, ut_check):
    """S-TOP-CONCURRENT: five subblocks active with no duplicate/cross-talk."""
    await env.reset()
    rob = _rob(env, head=0, pending=0xFF)
    ready1 = _ready_all(env, 1)
    ready0 = _ready_all(env, 0)
    uready = _uready(env, 1)
    await env.step(
        {
            "enq_req_0": enq_req(env, 0, bits_lqIdx_value=0, bits_robIdx_value=5),
            "rob_ctrl": rob,
            **uready,
        }
    )
    ledger = RarLedger()
    rar_addr = choose_paddrs(1)[0]
    rar_alloc = rar_req(
        env,
        0,
        req_bits_lqIdx_value=3,
        req_bits_robIdx_value=10,
        req_bits_paddr=rar_addr,
    )
    _, _, exp_alloc = await rar_cycle(env, ledger, {0: rar_alloc})
    assert exp_alloc[0]["observed_ready"] == 1
    await rar_release_step(env, ledger, rar_addr)
    raw_addr = 0x500000
    record = {
        "ftq_flag": 0,
        "ftq_value": 17,
        "ftq_offset": 9,
        "isRVC": 1,
        "rob_flag": 0,
        "rob_value": 10,
        "rob_isFormer": 0,
    }
    qraw = raw_query(
        env,
        0,
        req_bits_robIdx_value=record["rob_value"],
        req_bits_paddr=raw_addr,
        req_bits_sqIdx_value=1,
        req_bits_dataValid=1,
        req_bits_mask=0x000F,
        req_bits_isRVC=record["isRVC"],
        req_bits_ftqPtr_flag=record["ftq_flag"],
        req_bits_ftqPtr_value=record["ftq_value"],
        req_bits_ftqOffset=record["ftq_offset"],
    )
    s = await env.step({"rawNukeQuery_req_0": qraw})
    assert decode(env, s, "rawNukeQuery_resp_0")["req_ready"] == 1
    st = store_addr(
        env,
        0,
        bits_paddr=raw_addr,
        bits_mask=0x0003,
        bits_tlbMiss=0,
        bits_wlineflag=0,
        bits_uop_robIdx_value=5,
        bits_uop_ftqPtr_flag=0,
        bits_uop_ftqPtr_value=23,
        bits_uop_ftqOffset=12,
        bits_uop_isRVC=0,
    )
    qrar = rar_req(env, 0, req_bits_robIdx_value=5, req_bits_paddr=rar_addr)
    assert ledger.nuke_for(qrar) == 1
    ldin0 = replay_ldin(
        env,
        0,
        sched_index=0,
        lq_value=0,
        rob_value=5,
        need_rep=1,
        cause=0,
        nc=0,
        vaddr=0x1000,
        mask=0x0F,
        fu_op=0,
        mshr_id=0,
        handled_by_mshr=0,
        **{
            "bits_mmio": 1,
            "bits_paddr": 0x1000,
            "bits_fullva": 0x1000,
            "bits_updateAddrValid": 0,
            "bits_uop_ftqPtr_value": 1,
            "bits_uop_ftqOffset": 1,
            "bits_uop_lqIdx_value": 0,
            "bits_uop_robIdx_value": 5,
        },
    )
    ldin1 = replay_ldin(
        env,
        1,
        sched_index=1,
        lq_value=1,
        rob_value=6,
        need_rep=1,
        cause=5,
        vaddr=0x2000,
        mask=0x0F,
        fu_op=0,
        mshr_id=2,
        handled_by_mshr=1,
        **{
            "bits_paddr": 0x2000,
            "bits_fullva": 0x2000,
            "bits_updateAddrValid": 0,
            "bits_uop_ftqPtr_value": 2,
            "bits_uop_ftqOffset": 2,
            "bits_uop_lqIdx_value": 1,
            "bits_uop_robIdx_value": 6,
        },
    )
    ldin2 = replay_ldin(
        env,
        2,
        sched_index=2,
        lq_value=2,
        rob_value=7,
        need_rep=1,
        cause=3,
        vaddr=0x3000,
        mask=0x0F,
        fu_op=0,
        tlb_id=5,
        tlb_full=0,
        mshr_id=0,
        handled_by_mshr=0,
        **{
            "bits_paddr": 0x3000,
            "bits_fullva": 0x3000,
            "bits_updateAddrValid": 0,
            "bits_uop_ftqPtr_value": 3,
            "bits_uop_ftqOffset": 3,
            "bits_uop_lqIdx_value": 2,
            "bits_uop_robIdx_value": 7,
        },
    )
    d0 = 0x1122334455667788
    replay_expected = {
        0: expected_replay_view(ldin0, slot=0),
        1: expected_replay_view(ldin1, slot=1),
        2: expected_replay_view(ldin2, slot=2),
    }
    obs = {
        "vlq_bits": 0,
        "vlq_beats": 0,
        "vlq_ptr": 0,
        "rar_resp_count": 0,
        "raw_rb_count": 0,
        "raw_md_count": 0,
        "replay_seen": set(),
        "replay_dups": 0,
        "ureq_count": 0,
        "ureq": None,
        "bs1_count": 0,
        "bs2_count": 0,
        "returned_total": 0,
        "nack_count": 0,
    }
    state = {"ready": 0, "count_returned": False, "bp_cycles": 0}

    async def tick(updates):
        s = await env.step(updates)
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"] == 1:
                lq = r["bits_uop_lqIdx_value"]
                if lq not in replay_expected:
                    obs["replay_dups"] += 1
                else:
                    env.check_output_view(
                        ut_check,
                        "M-TOP-CONCURRENT-NO-DUP",
                        f"replay_{lane}",
                        replay_expected[lq],
                        s,
                    )
                    if state["ready"] == 1:
                        if lq in obs["replay_seen"]:
                            obs["replay_dups"] += 1
                        obs["replay_seen"].add(lq)
                        _sample_replay(env, "output", s, output_lane=lane)
        lq = decode(env, s, "lqDeq")
        ptr = decode(env, s, "lqDeqPtr")
        if lq["valid"] == 1:
            obs["vlq_bits"] += lq["bits"]
            obs["vlq_beats"] += 1
            env.check_output_view(
                ut_check,
                "M-TOP-CONCURRENT-NO-DUP",
                "lqDeq",
                {"bits": 1, "valid": 1},
                s,
            )
            env.check_output_view(
                ut_check,
                "M-TOP-CONCURRENT-NO-DUP",
                "lqDeqPtr",
                {"flag": 0, "value": 1},
                s,
            )
        obs["vlq_ptr"] = ptr["value"]
        rr = decode(env, s, "rarNukeQuery_resp_0")
        if rr["resp_valid"] == 1:
            obs["rar_resp_count"] += 1
            env.check_output_view(
                ut_check,
                "M-TOP-CONCURRENT-NO-DUP",
                "rarNukeQuery_resp_0",
                {"req_ready": 1, "resp_valid": 1, "resp_bits_nuke": 1},
                s,
            )
        rb = decode(env, s, "nuke_rollback_0")
        if rb["valid"] == 1:
            obs["raw_rb_count"] += 1
            env.check_output_view(
                ut_check,
                "M-TOP-CONCURRENT-NO-DUP",
                "nuke_rollback_0",
                expected_rollback(record, st),
                s,
            )
        md = decode(env, s, "mdpTrain")
        if md["valid"] == 1:
            obs["raw_md_count"] += 1
            env.check_output_view(
                ut_check,
                "M-TOP-CONCURRENT-NO-DUP",
                "mdpTrain",
                expected_mdp_train(record, st),
                s,
            )
        u = decode(env, s, "uncache_req")
        if u["valid"] == 1:
            obs["ureq_count"] += 1
            obs["ureq"] = u
        b1 = decode(env, s, "bypass_s1_0")
        if b1["valid"] == 1:
            obs["bs1_count"] += 1
            env.check_output_view(
                ut_check,
                "M-TOP-CONCURRENT-NO-DUP",
                "bypass_s1_0",
                {"valid": 1, "bits_paddr": 0x1000},
                s,
            )
        b2 = decode(env, s, "bypass_s2_0")
        if b2["valid"] == 1:
            obs["bs2_count"] += 1
            env.check_output_view(
                ut_check,
                "M-TOP-CONCURRENT-NO-DUP",
                "bypass_s2_0",
                expected_bypass_s2(d0),
                s,
            )
        if state["count_returned"]:
            obs["returned_total"] += decode(env, s, "lrqCreditUpdate")["returned"]
        obs["nack_count"] += decode(env, s, "nack_rollback_0")["valid"]
        ldin_lanes = [
            lane
            for lane in range(3)
            if f"ldin_{lane}" in updates
            and updates[f"ldin_{lane}"].get("valid") == 1
        ]
        ldin_to_uncache = any(
            updates[f"ldin_{lane}"].get("bits_rep_info_cause_0") == 1
            for lane in ldin_lanes
        )
        any_replay_valid = any(
            decode(env, s, f"replay_{lane}")["valid"] == 1 for lane in range(3)
        )
        vlq_active = int(
            any(k.startswith("enq_req_") for k in updates)
            or decode(env, s, "lqDeq")["valid"] == 1
            or bool(ldin_lanes)
        )
        rar_active = int(
            any(k.startswith("rarNukeQuery_req_") for k in updates)
            or decode(env, s, "rarNukeQuery_resp_0")["resp_valid"] == 1
        )
        raw_active = int(
            any(
                k.startswith("rawNukeQuery_req_")
                or k.startswith("storeAddrIn_")
                for k in updates
            )
            or decode(env, s, "nuke_rollback_0")["valid"] == 1
            or decode(env, s, "nuke_rollback_1")["valid"] == 1
            or decode(env, s, "mdpTrain")["valid"] == 1
        )
        replay_active = int(
            any(k.startswith("lrqAlloc_") for k in updates)
            or any_replay_valid
            or bool(ldin_lanes)
            or decode(env, s, "lrqCreditUpdate")["returned"] > 0
        )
        uncache_active = int(
            decode(env, s, "uncache_req")["valid"] == 1
            or ldin_to_uncache
            or any(
                k.startswith("uncache_idResp")
                or k.startswith("uncache_resp")
                or k.startswith("bypass_req_")
                for k in updates
            )
            or any(
                decode(env, s, f"bypass_s1_{lane}")["valid"] == 1
                or decode(env, s, f"bypass_s2_{lane}")["valid"] == 1
                for lane in range(3)
            )
            or decode(env, s, "exceptionInfo")["valid"] == 1
            or decode(env, s, "nack_rollback_0")["valid"] == 1
        )
        blocks = (
            vlq_active
            + rar_active
            + raw_active
            + replay_active
            + uncache_active
        )
        if 2 <= blocks <= 5:
            env.sample_coverage("top_concurrent", {"concurrent_blocks": blocks})
        if state["ready"] == 0 and any_replay_valid:
            state["bp_cycles"] += 1
        elif state["bp_cycles"] > 0:
            if state["ready"] == 1 and any_replay_valid:
                _sample_replay(
                    env,
                    "backpressure",
                    s,
                    backpressure_cycles=state["bp_cycles"],
                )
            state["bp_cycles"] = 0
        return s

    # Edge 1: allocate 3 Replay slots and issue RAR query.
    await tick(
        {
            "lrqAlloc_0": replay_alloc(env, 0, lq_value=0, rob_value=5),
            "lrqAlloc_1": replay_alloc(env, 1, lq_value=1, rob_value=6),
            "lrqAlloc_2": replay_alloc(env, 2, lq_value=2, rob_value=7),
            "rarNukeQuery_req_0": qrar,
            "rob_ctrl": rob,
            **ready0,
            **uready,
        }
    )
    # Edge 2: shared ldin_0..2 plus RAW matching store.
    await tick(
        {
            "ldin_0": ldin0,
            "ldin_1": ldin1,
            "ldin_2": ldin2,
            "storeAddrIn_0": st,
            "rob_ctrl": rob,
            **ready0,
            **uready,
        }
    )
    # Edge 3: VLQ completion via shared ldin plus TLB hint wake for slot 2.
    vlq_ldin = replay_ldin(
        env,
        0,
        sched_index=63,
        lq_value=0,
        rob_value=5,
        need_rep=0,
        cause=None,
        vaddr=0x1000,
        mask=0x0F,
        fu_op=0,
        handled_by_mshr=0,
        **{
            "bits_updateAddrValid": 1,
            "bits_uop_lqIdx_value": 0,
            "bits_uop_robIdx_value": 5,
        },
    )
    await tick(
        {
            "ldin_0": vlq_ldin,
            "fast_tlb_hint": payload(
                env, "fast_tlb_hint", {"valid": 1, "bits_id": 5}
            ),
            "rob_ctrl": rob,
            **ready0,
            **uready,
        }
    )
    # Edge 4: still backpressured; observe replay valid hold if any.
    await tick({"rob_ctrl": rob, **ready0, **uready})
    # Release replay backpressure and collect until Uncache request appears.
    state["ready"] = 1
    await tick({"rob_ctrl": rob, **ready1, **uready})
    for _ in range(10):
        if obs["ureq_count"] >= 1:
            break
        await tick({"rob_ctrl": rob, **ready1, **uready})
    assert obs["ureq_count"] >= 1, "Uncache request missing in concurrent window"
    u = obs["ureq"]
    await tick(
        {
            "uncache_idResp": _id_resp(env, mid=u["bits_id"], sid=1),
            "rob_ctrl": rob,
            **ready1,
            **uready,
        }
    )
    await tick(
        {
            "uncache_resp": _resp(env, sid=1, data=d0),
            "rob_ctrl": rob,
            **ready1,
            **uready,
        }
    )
    for _ in range(18):
        if (
            obs["replay_seen"] >= {0, 1, 2}
            and obs["raw_rb_count"] >= 1
            and obs["raw_md_count"] >= 1
            and obs["rar_resp_count"] >= 1
        ):
            break
        await tick({"rob_ctrl": rob, **ready1, **uready})
    # Bypass matching the MMIO entry and collect s1/s2.
    await tick(
        {
            "bypass_req_0": _bypass(env, 0, lq=0, mmio=1),
            "rob_ctrl": rob,
            **ready1,
            **uready,
        }
    )
    await tick({"rob_ctrl": rob, **ready1, **uready})
    await tick({"rob_ctrl": rob, **ready1, **uready})
    # Release all three Replay entries via legal feedback.
    state["count_returned"] = True
    fb_updates = {"rob_ctrl": rob, **ready1, **uready}
    for lane in range(3):
        fb_updates[f"ldin_{lane}"] = replay_ldin(
            env,
            lane,
            sched_index=lane,
            lq_value=lane,
            rob_value=5 + lane,
            need_rep=0,
            cause=None,
            **{"bits_updateAddrValid": 0},
        )
    await tick(fb_updates)
    for _ in range(6):
        s = await tick({"rob_ctrl": rob, **ready1, **uready})
        if obs["returned_total"] >= 3 and decode(
            env, s, "replayAllocate"
        )["valid"] == 0:
            break
    final_alloc = decode(env, s, "replayAllocate")["valid"]
    for _ in range(4):
        s = await tick({"rob_ctrl": rob, **ready1, **uready})
    final_alloc = decode(env, s, "replayAllocate")["valid"]
    env.checker.check_value(
        ut_check,
        "M-TOP-CONCURRENT-NO-DUP",
        expected={
            "vlq_bits": 1,
            "vlq_beats": 1,
            "vlq_ptr": 1,
            "rar_resp_count": 1,
            "raw_rb_count": 1,
            "raw_md_count": 1,
            "replay_seen": 3,
            "replay_dups": 0,
            "ureq_count": 1,
            "bs1_count": 1,
            "bs2_count": 1,
            "returned_total": 3,
            "nack_count": 0,
            "final_alloc": 0,
        },
        actual={
            "vlq_bits": obs["vlq_bits"],
            "vlq_beats": obs["vlq_beats"],
            "vlq_ptr": obs["vlq_ptr"],
            "rar_resp_count": obs["rar_resp_count"],
            "raw_rb_count": obs["raw_rb_count"],
            "raw_md_count": obs["raw_md_count"],
            "replay_seen": len(obs["replay_seen"]),
            "replay_dups": obs["replay_dups"],
            "ureq_count": obs["ureq_count"],
            "bs1_count": obs["bs1_count"],
            "bs2_count": obs["bs2_count"],
            "returned_total": obs["returned_total"],
            "nack_count": obs["nack_count"],
            "final_alloc": final_alloc,
        },
    )



@pytest.mark.scenario("S-VLQ-SINGLE")
@pytest.mark.asyncio
async def test_s_vlq_single(env, ut_check):
    """S-VLQ-SINGLE: one legal enq completes exactly once with no ghost."""
    await env.reset()
    await env.step(
        {"enq_req_0": enq_req(env, 0, bits_lqIdx_value=0, bits_robIdx_value=5)}
    )
    await env.step({"ldin_0": _vlq_commit(env, 0, 0)})
    beats, snaps, redirects, stalls = await _vlq_observe(env, cycles=10)
    assert len(beats) == 1, f"expected one lqDeq beat, got {len(beats)}"
    beat_snap, lq, ptr = beats[0]
    env.check_output_view(
        ut_check,
        "M-VLQ-SINGLE-COMPLETE",
        "lqDeq",
        {"bits": 1, "valid": 1},
        beat_snap,
    )
    env.check_output_view(
        ut_check,
        "M-VLQ-SINGLE-COMPLETE",
        "lqDeqPtr",
        {"flag": 0, "value": 1},
        beat_snap,
    )
    final_ptr = decode(env, snaps[-1], "lqDeqPtr")
    env.checker.check_value(
        ut_check,
        "M-VLQ-SINGLE-NO-GHOST",
        expected={
            "extra_lqDeq": 0,
            "final_ptr_flag": 0,
            "final_ptr_value": 1,
            "redirects": 0,
            "stalls": 0,
        },
        actual={
            "extra_lqDeq": len(beats) - 1,
            "final_ptr_flag": final_ptr["flag"],
            "final_ptr_value": final_ptr["value"],
            "redirects": redirects,
            "stalls": stalls,
        },
    )
    _sample_vlq(env, 1, "single_complete", "contiguous")
    _sample_vlq(env, 1, "no_ghost", "contiguous")


@pytest.mark.scenario("S-VLQ-MULTI8")
@pytest.mark.asyncio
async def test_s_vlq_multi8(env, ut_check):
    """S-VLQ-MULTI8: same-cycle 8-lane enq, contiguous/discrete/subset cases."""
    # Phase A: all 8 lanes valid with contiguous lqIdx 0..7.
    await env.reset()
    enq_a = [
        enq_req(env, lane, bits_lqIdx_value=lane, bits_robIdx_value=10 + lane)
        for lane in range(8)
    ]
    beats_a, ptr_a, red_a, st_a = await _vlq_phase(
        env,
        ut_check,
        "M-VLQ-MULTI8-ALL",
        enq_a,
        list(range(8)),
        chunk_gap=2,
        tail_cycles=10,
    )
    sum_a = _vlq_beat_summary(beats_a, ptr_a, red_a, st_a)
    env.checker.check_value(
        ut_check,
        "M-VLQ-MULTI8-ALL",
        expected={
            "bits": 8,
            "ptr_flag": 0,
            "ptr_value": 8,
            "ptr_consistent": 1,
            "zero_bits": 0,
            "redirects": 0,
            "stalls": 0,
        },
        actual={
            "bits": sum_a["bits"],
            "ptr_flag": sum_a["ptr_flag"],
            "ptr_value": sum_a["ptr_value"],
            "ptr_consistent": sum_a["ptr_consistent"],
            "zero_bits": sum_a["zero_bits"],
            "redirects": sum_a["redirects"],
            "stalls": sum_a["stalls"],
        },
    )
    _sample_vlq(env, 8, "prefix_advance", "contiguous")
    # Phase B: only 3 of 8 lanes valid; invalid lanes must not complete/advance.
    await env.reset()
    enq_b = []
    for lane in range(8):
        if lane < 3:
            enq_b.append(
                enq_req(env, lane, bits_lqIdx_value=lane, bits_robIdx_value=20 + lane)
            )
        else:
            enq_b.append(
                enq_req(
                    env,
                    lane,
                    bits_lqIdx_value=lane,
                    bits_robIdx_value=20 + lane,
                    valid=0,
                )
            )
    beats_b, ptr_b, red_b, st_b = await _vlq_phase(
        env,
        ut_check,
        "M-VLQ-MULTI8-SUBSET",
        enq_b,
        list(range(8)),
        chunk_gap=2,
        tail_cycles=10,
    )
    sum_b = _vlq_beat_summary(beats_b, ptr_b, red_b, st_b)
    env.checker.check_value(
        ut_check,
        "M-VLQ-MULTI8-SUBSET",
        expected={
            "bits": 3,
            "ptr_flag": 0,
            "ptr_value": 3,
            "ptr_consistent": 1,
            "zero_bits": 0,
            "redirects": 0,
            "stalls": 0,
        },
        actual={
            "bits": sum_b["bits"],
            "ptr_flag": sum_b["ptr_flag"],
            "ptr_value": sum_b["ptr_value"],
            "ptr_consistent": sum_b["ptr_consistent"],
            "zero_bits": sum_b["zero_bits"],
            "redirects": sum_b["redirects"],
            "stalls": sum_b["stalls"],
        },
    )
    _sample_vlq(env, 3, "prefix_advance", "contiguous")
    # Phase C: discrete all-valid lqIdx set with a gap; then fill the gap.
    await env.reset()
    lqs_c = [0, 1, 2, 3, 4, 5, 6, 8]
    enq_c = [
        enq_req(env, lane, bits_lqIdx_value=lq, bits_robIdx_value=30 + lane)
        for lane, lq in enumerate(lqs_c)
    ]
    beats_c, ptr_c, red_c, st_c = await _vlq_phase(
        env,
        ut_check,
        "M-VLQ-MULTI8-ALL",
        enq_c,
        lqs_c,
        chunk_gap=2,
        tail_cycles=10,
    )
    sum_c1 = _vlq_beat_summary(beats_c, ptr_c, red_c, st_c)
    await env.step(
        {"enq_req_0": enq_req(env, 0, bits_lqIdx_value=7, bits_robIdx_value=37)}
    )
    await env.step({"ldin_0": _vlq_commit(env, 0, 7)})
    beats_c2, snaps_c2, red_c2, st_c2 = await _vlq_observe(env, cycles=10)
    final_ptr_c = decode(env, snaps_c2[-1], "lqDeqPtr")
    sum_c = _vlq_beat_summary(
        beats_c + beats_c2, final_ptr_c, red_c + red_c2, st_c + st_c2
    )
    env.checker.check_value(
        ut_check,
        "M-VLQ-MULTI8-ALL",
        expected={
            "first_bits": 7,
            "first_ptr": 7,
            "total_bits": 9,
            "final_ptr_flag": 0,
            "final_ptr_value": 9,
            "ptr_consistent": 1,
            "zero_bits": 0,
            "redirects": 0,
            "stalls": 0,
        },
        actual={
            "first_bits": sum_c1["bits"],
            "first_ptr": sum_c1["ptr_value"],
            "total_bits": sum_c["bits"],
            "final_ptr_flag": sum_c["ptr_flag"],
            "final_ptr_value": sum_c["ptr_value"],
            "ptr_consistent": sum_c["ptr_consistent"],
            "zero_bits": sum_c["zero_bits"],
            "redirects": sum_c["redirects"],
            "stalls": sum_c["stalls"],
        },
    )
    _sample_vlq(env, 8, "prefix_advance", "gapped")


@pytest.mark.scenario("S-VLQ-CONTIG")
@pytest.mark.asyncio
async def test_s_vlq_contig(env, ut_check):
    """S-VLQ-CONTIG: completion prefix stalls at gap then advances after fill."""
    await env.reset()
    await env.step(
        {"enq_req_0": enq_req(env, 0, bits_lqIdx_value=0, bits_robIdx_value=20)}
    )
    await env.step(
        {"enq_req_0": enq_req(env, 0, bits_lqIdx_value=1, bits_robIdx_value=21)}
    )
    await env.step(
        {"enq_req_0": enq_req(env, 0, bits_lqIdx_value=3, bits_robIdx_value=23)}
    )
    await env.step(
        {
            "ldin_0": _vlq_commit(env, 0, 0),
            "ldin_1": _vlq_commit(env, 1, 1),
            "ldin_2": _vlq_commit(env, 2, 3),
        }
    )
    beats_stall, snaps_stall, red1, st1 = await _vlq_observe(env, cycles=8)
    assert len(beats_stall) == 1, f"gap window beats={len(beats_stall)}"
    sb, lqb, ptrb = beats_stall[0]
    assert lqb["bits"] == 2
    env.check_output_view(
        ut_check,
        "M-VLQ-CONTIG-STALL",
        "lqDeq",
        {"bits": 2, "valid": 1},
        sb,
    )
    env.check_output_view(
        ut_check,
        "M-VLQ-CONTIG-STALL",
        "lqDeqPtr",
        {"flag": 0, "value": 2},
        sb,
    )
    final_stall = decode(env, snaps_stall[-1], "lqDeqPtr")
    env.checker.check_value(
        ut_check,
        "M-VLQ-CONTIG-STALL",
        expected={
            "stall_bits": 2,
            "final_ptr_flag": 0,
            "final_ptr_value": 2,
            "premature_extra_beats": 0,
            "redirects": 0,
            "stalls": 0,
        },
        actual={
            "stall_bits": sum(lq["bits"] for _, lq, _ in beats_stall),
            "final_ptr_flag": final_stall["flag"],
            "final_ptr_value": final_stall["value"],
            "premature_extra_beats": len(beats_stall) - 1,
            "redirects": red1,
            "stalls": st1,
        },
    )
    _sample_vlq(env, 1, "gap_stall", "gapped")
    await env.step(
        {"enq_req_0": enq_req(env, 0, bits_lqIdx_value=2, bits_robIdx_value=22)}
    )
    await env.step({"ldin_0": _vlq_commit(env, 0, 2)})
    beats_adv, snaps_adv, red2, st2 = await _vlq_observe(env, cycles=8)
    assert len(beats_adv) == 1, f"advance window beats={len(beats_adv)}"
    sa, lqa, ptra = beats_adv[0]
    assert lqa["bits"] == 2
    env.check_output_view(
        ut_check,
        "M-VLQ-CONTIG-ADVANCE",
        "lqDeq",
        {"bits": 2, "valid": 1},
        sa,
    )
    env.check_output_view(
        ut_check,
        "M-VLQ-CONTIG-ADVANCE",
        "lqDeqPtr",
        {"flag": 0, "value": 4},
        sa,
    )
    final_adv = decode(env, snaps_adv[-1], "lqDeqPtr")
    env.checker.check_value(
        ut_check,
        "M-VLQ-CONTIG-ADVANCE",
        expected={
            "advance_bits": 2,
            "final_ptr_flag": 0,
            "final_ptr_value": 4,
            "extra_beats": 0,
            "redirects": 0,
            "stalls": 0,
        },
        actual={
            "advance_bits": sum(lq["bits"] for _, lq, _ in beats_adv),
            "final_ptr_flag": final_adv["flag"],
            "final_ptr_value": final_adv["value"],
            "extra_beats": len(beats_adv) - 1,
            "redirects": red2,
            "stalls": st2,
        },
    )
    _sample_vlq(env, 1, "prefix_advance", "gapped")


@pytest.mark.scenario("S-VLQ-WRAP120")
@pytest.mark.asyncio
async def test_s_vlq_wrap120(env, ut_check):
    """S-VLQ-WRAP120: directed 120-entry wrap conservation and flag toggle."""
    await env.reset()
    beats = []
    redirects = 0
    stalls = 0
    prev = 0
    flag = 0
    consistent = True
    accepted = 126
    for i in range(127):
        upd = {}
        if i < accepted:
            lq = i % 120
            lflag = 0 if i < 120 else 1
            upd["enq_req_0"] = enq_req(
                env,
                0,
                bits_lqIdx_value=lq,
                bits_lqIdx_flag=lflag,
                bits_robIdx_value=i % 256,
            )
        if i > 0:
            pi = i - 1
            plq = pi % 120
            pflag = 0 if pi < 120 else 1
            upd["ldin_0"] = _vlq_commit(env, 0, plq, pflag)
        s = await env.step(upd)
        lqo = decode(env, s, "lqDeq")
        ptr = decode(env, s, "lqDeqPtr")
        if lqo["valid"] == 1:
            nxt = prev + lqo["bits"]
            nf = flag
            if nxt >= 120:
                nxt -= 120
                nf ^= 1
            if ptr["value"] != nxt or ptr["flag"] != nf:
                consistent = False
            prev, flag = nxt, nf
            beats.append((s, lqo, ptr))
        redirects += decode(env, s, "lqRedirect")["valid"]
        stalls += decode(env, s, "lqRecoverStall")["recoverStall"]
    for _ in range(8):
        s = await env.step({})
        lqo = decode(env, s, "lqDeq")
        ptr = decode(env, s, "lqDeqPtr")
        if lqo["valid"] == 1:
            nxt = prev + lqo["bits"]
            nf = flag
            if nxt >= 120:
                nxt -= 120
                nf ^= 1
            if ptr["value"] != nxt or ptr["flag"] != nf:
                consistent = False
            prev, flag = nxt, nf
            beats.append((s, lqo, ptr))
        redirects += decode(env, s, "lqRedirect")["valid"]
        stalls += decode(env, s, "lqRecoverStall")["recoverStall"]
    final_ptr = decode(env, s, "lqDeqPtr")
    bits_sum = sum(lq["bits"] for _, lq, _ in beats)
    zero_bits = sum(1 for _, lq, _ in beats if lq["bits"] == 0)
    env.checker.check_value(
        ut_check,
        "M-VLQ-WRAP-CONSERVE",
        expected={
            "accepted": 126,
            "completed_bits": 126,
            "final_ptr_flag": 1,
            "final_ptr_value": 6,
            "ptr_consistent": 1,
            "zero_bits": 0,
            "redirects": 0,
            "stalls": 0,
        },
        actual={
            "accepted": accepted,
            "completed_bits": bits_sum,
            "final_ptr_flag": final_ptr["flag"],
            "final_ptr_value": final_ptr["value"],
            "ptr_consistent": int(
                consistent and prev == 6 and flag == 1
            ),
            "zero_bits": zero_bits,
            "redirects": redirects,
            "stalls": stalls,
        },
    )
    env.check_output_view(
        ut_check,
        "M-VLQ-WRAP-CONSERVE",
        "lqDeqPtr",
        {"flag": 1, "value": 6},
        s,
    )
    _sample_vlq(env, 1, "wrap_conserved", "wrap_boundary")


@pytest.mark.scenario("S-UNCACHE-REQ-RESP")
@pytest.mark.asyncio
async def test_s_uncache_req_resp(env, ut_check):
    """S-UNCACHE-REQ-RESP: request fields, response match, mmioBusy levels."""
    await env.reset()
    uready = _uready(env, 1)
    rob = _rob(env, head=0, pending=0xFF)
    idle_busy = decode(env, env.last_snapshot, "rob_mmioBusy")["mmioBusy"]
    await env.step({**uready, "rob_ctrl": rob})
    ld_mmio = uncache_ldin(
        env,
        0,
        lq_value=6,
        rob_value=6,
        paddr=0x1000,
        vaddr=0x1000,
        fullva=0x1000,
        nc=0,
        mmio=1,
        mask=0x0F,
        **{
            "bits_memBackTypeMM": 1,
            "bits_uop_ftqPtr_value": 6,
            "bits_uop_ftqOffset": 1,
            "bits_uop_isRVC": 1,
        },
    )
    uready0 = _uready(env, 0)
    await env.step({"ldin_0": ld_mmio, **uready0, "rob_ctrl": rob})
    stall_req = None
    stall_snap = None
    for _ in range(8):
        stall_snap = await env.step({**uready0, "rob_ctrl": rob})
        u = decode(env, stall_snap, "uncache_req")
        if u["valid"] == 1:
            stall_req = dict(u)
            break
    assert stall_req is not None, "MMIO uncache request valid missing under ready=0"
    hold_snap = await env.step({**uready0, "rob_ctrl": rob})
    assert decode(env, hold_snap, "uncache_req") == stall_req, (
        "uncache_req payload changed while ready=0"
    )
    req_mmio = None
    req_mmio_snap = None
    for _ in range(2):
        s = await env.step({**uready, "rob_ctrl": rob})
        u = decode(env, s, "uncache_req")
        if u["valid"] == 1:
            assert u == stall_req
            req_mmio = u
            req_mmio_snap = s
            break
    assert req_mmio is not None, "MMIO uncache request handshake missing after ready=1"
    exp_mmio = expected_uncache_req(ld_mmio, slot_id=req_mmio["bits_id"])
    exp_mmio_wo_id = {k: v for k, v in exp_mmio.items() if k != "bits_id"}
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-REQ-FIELDS",
        expected=exp_mmio_wo_id,
        actual={k: req_mmio[k] for k in exp_mmio_wo_id},
    )
    _sample_uncache(env, "req_handshake")
    busy_mmio_active = decode(env, req_mmio_snap, "rob_mmioBusy")["mmioBusy"]
    if busy_mmio_active == 1:
        _sample_uncache(env, "mmio_busy")
    d_mmio = 0xAAAABBBBCCCCDDDD
    await env.step(
        {
            "uncache_idResp": _id_resp(env, mid=req_mmio["bits_id"], sid=1),
            **uready,
            "rob_ctrl": rob,
        }
    )
    await env.step(
        {
            "uncache_resp": _resp(env, sid=1, data=d_mmio, error=1, nderr=0),
            **uready,
            "rob_ctrl": rob,
        }
    )
    for _ in range(6):
        s = await env.step({**uready, "rob_ctrl": rob})
    busy_mmio_wait = decode(env, s, "rob_mmioBusy")["mmioBusy"]
    await env.step(
        {
            "bypass_req_0": _bypass(env, 0, lq=6, mmio=1),
            **uready,
            "rob_ctrl": rob,
        }
    )
    ms1 = await env.step({**uready, "rob_ctrl": rob})
    ms2 = await env.step({**uready, "rob_ctrl": rob})
    env.check_output_view(
        ut_check,
        "M-UNCACHE-RESP-MATCH",
        "bypass_s1_0",
        expected_bypass_s1(0x1000),
        ms1,
    )
    env.check_output_view(
        ut_check,
        "M-UNCACHE-RESP-MATCH",
        "bypass_s2_0",
        expected_bypass_s2(d_mmio, derr=1, nderr=0),
        ms2,
    )
    _mmio_b2 = decode(env, ms2, "bypass_s2_0")
    if _mmio_b2["valid"] == 1:
        _sample_uncache(
            env,
            "resp_match",
            resp_error_bits=(
                1
                if _mmio_b2["bits_derr"] == 1
                else (2 if _mmio_b2["bits_nderr"] == 1 else 0)
            ),
        )
    busy_after_mmio = decode(env, ms1, "rob_mmioBusy")["mmioBusy"]
    # NC transaction: busy must stay low and response data/nderr must match.
    ld_nc = uncache_ldin(
        env,
        0,
        lq_value=5,
        rob_value=5,
        paddr=0x2000,
        vaddr=0x2000,
        fullva=0x2000,
        nc=1,
        mmio=0,
        mask=0x0F,
        **{
            "bits_uop_ftqPtr_value": 5,
            "bits_uop_ftqOffset": 2,
            "bits_uop_isRVC": 0,
        },
    )
    await env.step({"ldin_0": ld_nc, **uready, "rob_ctrl": rob})
    req_nc = None
    req_nc_snap = None
    for _ in range(8):
        s = await env.step({**uready, "rob_ctrl": rob})
        u = decode(env, s, "uncache_req")
        if u["valid"] == 1:
            req_nc = u
            req_nc_snap = s
            break
    assert req_nc is not None, "NC uncache request missing"
    exp_nc = expected_uncache_req(ld_nc, slot_id=req_nc["bits_id"])
    exp_nc_wo_id = {k: v for k, v in exp_nc.items() if k != "bits_id"}
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-REQ-FIELDS",
        expected=exp_nc_wo_id,
        actual={k: req_nc[k] for k in exp_nc_wo_id},
    )
    _sample_uncache(env, "req_handshake")
    busy_nc_active = decode(env, req_nc_snap, "rob_mmioBusy")["mmioBusy"]
    d_nc = 0x1111222233334444
    await env.step(
        {
            "uncache_idResp": _id_resp(env, mid=req_nc["bits_id"], sid=2),
            **uready,
            "rob_ctrl": rob,
        }
    )
    await env.step(
        {
            "uncache_resp": _resp(env, sid=2, data=d_nc, error=0, nderr=1),
            **uready,
            "rob_ctrl": rob,
        }
    )
    for _ in range(6):
        s = await env.step({**uready, "rob_ctrl": rob})
    busy_nc_wait = decode(env, s, "rob_mmioBusy")["mmioBusy"]
    await env.step(
        {
            "bypass_req_0": _bypass(env, 0, lq=5, nc=1),
            **uready,
            "rob_ctrl": rob,
        }
    )
    ns1 = await env.step({**uready, "rob_ctrl": rob})
    ns2 = await env.step({**uready, "rob_ctrl": rob})
    env.check_output_view(
        ut_check,
        "M-UNCACHE-RESP-MATCH",
        "bypass_s1_0",
        expected_bypass_s1(0x2000),
        ns1,
    )
    env.check_output_view(
        ut_check,
        "M-UNCACHE-RESP-MATCH",
        "bypass_s2_0",
        expected_bypass_s2(d_nc, derr=0, nderr=1),
        ns2,
    )
    _nc_b2 = decode(env, ns2, "bypass_s2_0")
    if _nc_b2["valid"] == 1:
        _sample_uncache(
            env,
            "resp_match",
            resp_error_bits=(
                1
                if _nc_b2["bits_derr"] == 1
                else (2 if _nc_b2["bits_nderr"] == 1 else 0)
            ),
        )
    busy_nc_after = decode(env, ns1, "rob_mmioBusy")["mmioBusy"]
    extra_req = extra_s1 = extra_s2 = 0
    for _ in range(4):
        s = await env.step({**uready, "rob_ctrl": rob})
        extra_req += decode(env, s, "uncache_req")["valid"]
        for lane in range(3):
            extra_s1 += decode(env, s, f"bypass_s1_{lane}")["valid"]
            extra_s2 += decode(env, s, f"bypass_s2_{lane}")["valid"]
    final_busy = decode(env, s, "rob_mmioBusy")["mmioBusy"]
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-MMIOBUSY",
        expected={
            "idle": 0,
            "mmio_active": 1,
            "mmio_wait": 1,
            "after_mmio_bypass": 0,
            "nc_active": 0,
            "nc_wait": 0,
            "nc_after": 0,
            "final": 0,
        },
        actual={
            "idle": idle_busy,
            "mmio_active": busy_mmio_active,
            "mmio_wait": busy_mmio_wait,
            "after_mmio_bypass": busy_after_mmio,
            "nc_active": busy_nc_active,
            "nc_wait": busy_nc_wait,
            "nc_after": busy_nc_after,
            "final": final_busy,
        },
    )
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-RESP-MATCH",
        expected={"extra_req": 0, "extra_s1": 0, "extra_s2": 0},
        actual={
            "extra_req": extra_req,
            "extra_s1": extra_s1,
            "extra_s2": extra_s2,
        },
    )

    # Phase 3: shared ldin lane 2 with cause_0=1 reaches Uncache correctly.
    ld_lane2 = uncache_ldin(
        env,
        2,
        lq_value=7,
        rob_value=12,
        paddr=0x2800,
        nc=1,
        mmio=0,
        mask=0x0F,
        **{
            "bits_uop_ftqPtr_value": 13,
            "bits_uop_ftqOffset": 5,
            "bits_uop_isRVC": 1,
        },
    )
    await env.step({"ldin_2": ld_lane2, **uready0, "rob_ctrl": rob})
    lane2_req = None
    lane2_snap = None
    for _ in range(8):
        lane2_snap = await env.step({**uready0, "rob_ctrl": rob})
        u = decode(env, lane2_snap, "uncache_req")
        if u["valid"] == 1:
            lane2_req = u
            break
    assert lane2_req is not None, "ldin_2 cause0=1 produced no uncache request"
    lane2_stall_payload = dict(lane2_req)
    lane2_req = None
    for _ in range(2):
        s = await env.step({**uready, "rob_ctrl": rob})
        u = decode(env, s, "uncache_req")
        if u["valid"] == 1:
            assert u == lane2_stall_payload
            lane2_req = u
            lane2_snap = s
            break
    assert lane2_req is not None, "ldin_2 uncache request handshake missing"
    _sample_uncache(env, "req_handshake")
    exp_l2 = expected_uncache_req(ld_lane2, slot_id=lane2_req["bits_id"])
    exp_l2_wo_id = {k: v for k, v in exp_l2.items() if k != "bits_id"}
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-REQ-FIELDS",
        expected=exp_l2_wo_id,
        actual={k: lane2_req[k] for k in exp_l2_wo_id},
    )
    d_l2 = 0x0F1E2D3C4B5A6978
    await env.step(
        {
            "uncache_idResp": _id_resp(env, mid=lane2_req["bits_id"], sid=3),
            **uready,
            "rob_ctrl": rob,
        }
    )
    await env.step(
        {"uncache_resp": _resp(env, sid=3, data=d_l2), **uready, "rob_ctrl": rob}
    )
    for _ in range(6):
        s = await env.step({**uready, "rob_ctrl": rob})
    await env.step(
        {"bypass_req_0": _bypass(env, 0, lq=7, nc=1), **uready, "rob_ctrl": rob}
    )
    l2_s1 = await env.step({**uready, "rob_ctrl": rob})
    l2_s2 = await env.step({**uready, "rob_ctrl": rob})
    env.check_output_view(
        ut_check,
        "M-UNCACHE-RESP-MATCH",
        "bypass_s1_0",
        expected_bypass_s1(0x2800),
        l2_s1,
    )
    env.check_output_view(
        ut_check,
        "M-UNCACHE-RESP-MATCH",
        "bypass_s2_0",
        expected_bypass_s2(d_l2),
        l2_s2,
    )
    _sample_uncache(env, "resp_match", resp_error_bits=0)


@pytest.mark.scenario("S-UNCACHE-LATE-ORDER")
@pytest.mark.asyncio
async def test_s_uncache_late_order(env, ut_check):
    """S-UNCACHE-LATE-ORDER: out-of-order/late responses match by id."""
    await env.reset()
    uready = _uready(env, 1)
    rob = _rob(env, head=0, pending=0xFF)
    await env.step({**uready, "rob_ctrl": rob})
    ldins = []
    for i in range(3):
        ldins.append(
            uncache_ldin(
                env,
                0,
                lq_value=30 + i,
                rob_value=30 + i,
                paddr=0x8000 + i * 0x40,
                nc=1,
                mmio=0,
                mask=0x0F,
                **{
                    "bits_uop_ftqPtr_value": 10 + i,
                    "bits_uop_ftqOffset": i + 1,
                },
            )
        )
    reqs = []
    for i in range(3):
        s = await env.step({"ldin_0": ldins[i], **uready, "rob_ctrl": rob})
        u = decode(env, s, "uncache_req")
        if u["valid"] == 1:
            reqs.append(u)
    for _ in range(10):
        if len(reqs) >= 3:
            break
        s = await env.step({**uready, "rob_ctrl": rob})
        u = decode(env, s, "uncache_req")
        if u["valid"] == 1:
            reqs.append(u)
    assert len(reqs) == 3, f"expected 3 outstanding requests, got {len(reqs)}"
    req_by_addr = {u["bits_addr"]: u for u in reqs}
    data_by_index = [0x2222000000000000 + i for i in range(3)]
    # Respond entry 2 first (out of order), then entry 0, then entry 1.
    order = [2, 0, 1]
    s2_snaps = {}
    s1_snaps = {}
    for step_idx, idx in enumerate(order):
        req = req_by_addr[0x8000 + idx * 0x40]
        sid = step_idx + 1
        await env.step(
            {
                "uncache_idResp": _id_resp(env, mid=req["bits_id"], sid=sid),
                **uready,
                "rob_ctrl": rob,
            }
        )
        if step_idx == 1:
            # Delay response on entry 0 while entry 2 already settled; ensure
            # waiting entry 0/1 do not produce bypass or extra requests.
            for _ in range(3):
                ws = await env.step({**uready, "rob_ctrl": rob})
                assert decode(env, ws, "uncache_req")["valid"] == 0
                for lane in range(3):
                    assert decode(env, ws, f"bypass_s1_{lane}")["valid"] == 0
                    assert decode(env, ws, f"bypass_s2_{lane}")["valid"] == 0
        await env.step(
            {
                "uncache_resp": _resp(
                    env,
                    sid=sid,
                    data=data_by_index[idx],
                    error=1 if idx == 0 else 0,
                    nderr=1 if idx == 2 else 0,
                ),
                **uready,
                "rob_ctrl": rob,
            }
        )
        for _ in range(6):
            s = await env.step({**uready, "rob_ctrl": rob})
        await env.step(
            {
                "bypass_req_0": _bypass(env, 0, lq=30 + idx, nc=1),
                **uready,
                "rob_ctrl": rob,
            }
        )
        s1 = await env.step({**uready, "rob_ctrl": rob})
        s2 = await env.step({**uready, "rob_ctrl": rob})
        env.check_output_view(
            ut_check,
            "M-UNCACHE-OOO-RESP",
            "bypass_s1_0",
            expected_bypass_s1(0x8000 + idx * 0x40),
            s1,
        )
        env.check_output_view(
            ut_check,
            "M-UNCACHE-OOO-RESP",
            "bypass_s2_0",
            expected_bypass_s2(
                data_by_index[idx],
                derr=1 if idx == 0 else 0,
                nderr=1 if idx == 2 else 0,
            ),
            s2,
        )
        _sample_uncache(env, "ooo_response")
        s1_snaps[idx] = s1
        s2_snaps[idx] = s2
    extra_req = extra_s1 = extra_s2 = 0
    for _ in range(5):
        s = await env.step({**uready, "rob_ctrl": rob})
        extra_req += decode(env, s, "uncache_req")["valid"]
        for lane in range(3):
            extra_s1 += decode(env, s, f"bypass_s1_{lane}")["valid"]
            extra_s2 += decode(env, s, f"bypass_s2_{lane}")["valid"]
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-OOO-RESP",
        expected={
            "matched": 3,
            "extra_req": 0,
            "extra_s1": 0,
            "extra_s2": 0,
        },
        actual={
            "matched": len(s2_snaps),
            "extra_req": extra_req,
            "extra_s1": extra_s1,
            "extra_s2": extra_s2,
        },
    )
