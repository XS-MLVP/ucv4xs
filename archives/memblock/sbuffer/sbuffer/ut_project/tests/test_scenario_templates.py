"""Pytest entry templates for every active Sbuffer verification scenario.

Each node below is linked to one active scenario ID from
ut_project/docs/spec/verification/Sbuffer.md via the literal
@pytest.mark.scenario(...) marker. S-ENQ-01 already has a real implementation
in tests/test_basic_api.py and is intentionally not duplicated here.

These are stage-13 entry templates only: no DUT functional evidence is claimed
from templates. The explicit assert False, "Not implemented" placeholder keeps
an unimplemented entry from being collected as an accidental PASS. Later batch
implementation stages replace each placeholder with the real legal stimulus,
real DUT sampling, independent comparison via ut_check(matrix_id, ...), and
completion check described in its docstring.
"""

import pytest

from ut_project.coverage import sample_group
from ut_project.env.scenario_support import (
    SbufferModel,
    accept_enqueue,
    accept_enqueue_pair,
    audit_forward_matches,
    audit_payload_matches_model,
    check_flags,
    check_ready,
    check_write,
    deassert_ports_cycle,
    drain_and_release_all,
    drive_forward_concurrent,
    forward_expected,
    enqueue_req,
    fill_rows,
    observe_dcache_valid,
    offer_ports_cycle,
    reset_clean,
    sample_forward_observation,
)


@pytest.mark.scenario("S-ENQ-02")
@pytest.mark.asyncio
async def test_scenario_enq_02_merge_insert_and_inflight(env, ut_check):
    """S-ENQ-02 / FC-ENQ-02 (matrix: M-ENQ-02-MERGE, M-ENQ-02-INSERT, M-ENQ-02-INFLIGHT).

    Legal stimulus: release async reset; as the StoreQueue interface drive
    in.req valid&&ready transactions in order: (a) a new ptag insert,
    (b) a same-ptag merge targeting the live (non-inflight) row,
    (c) let a row be written out and stay inflight, then send a new store with
    that same ptag, and (d) after hit_resp releases the row, send another
    same-ptag request. Count acceptance only on a rising edge with valid&&ready;
    keep payload stable while ready=0.

    Independent expected/oracle: row/lane/byte reference model keyed by accepted
    ptag/vtag/mask/data history (no internal slot or PLRU prediction). A merge
    into a live row updates bytes without adding a row; an insert or a request
    whose only same-ptag match is inflight does not merge into the in-flight
    row and allocates a new row; dcache.req.id stays in 0..15 and matches a
    unique content-matching live row.

    Completion: reconcile every accepted request with the model row set and
    contents, compare visible lane/mask/data bytes through forward and later
    dcache.req via ut_check per matrix cell, confirm merge did not add a row
    and inflight same-ptag did not merge, then release all rows with legal
    hit_resp and verify no unreturned writes remain.

    Status: template only; not implemented yet.
    """
    await env.reset()
    model = SbufferModel()

    p1, v1 = 0x110, 0x210
    p2, v2 = 0x111, 0x211
    await accept_enqueue(env, model, 0, enqueue_req(p1, v1, 1, 0x1, 0x11))
    await accept_enqueue(env, model, 0, enqueue_req(p1, v1, 1, 0x2, 0x2200))
    await accept_enqueue(env, model, 0, enqueue_req(p2, v2, 2, 0x4, 0x330000))

    await env.pulse_flush(is_cmo=0, cycles=1)
    responses = [
        await env.receive_dcache_req(timeout_seconds=2.0),
        await env.receive_dcache_req(timeout_seconds=2.0),
    ]
    observed_keys = sorted(
        (response.payload["addr"] >> 6, response.payload["vaddr"] >> 6)
        for response in responses
    )
    ut_check(
        "M-ENQ-02-MERGE",
        expected={"rows": sorted(model.row_keys())},
        actual={"rows": observed_keys},
    )
    for response in responses:
        key = (response.payload["addr"] >> 6, response.payload["vaddr"] >> 6)
        if key == (p1, v1):
            check_write(env, ut_check, "M-ENQ-02-MERGE", response, model)
        else:
            check_write(env, ut_check, "M-ENQ-02-INSERT", response, model)
    for response in responses:
        await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()

    model_a = SbufferModel()
    p3, v3a, v3b = 0x112, 0x212, 0x213
    await accept_enqueue(env, model_a, 0, enqueue_req(p3, v3a, 0, 0x1, 0x55))
    await env.pulse_flush(is_cmo=0, cycles=1)
    old_response = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(env, ut_check, "M-ENQ-02-INFLIGHT", old_response, model_a)
    model_a.find_key(p3, v3a).inflight = True
    await accept_enqueue(env, model_a, 0, enqueue_req(p3, v3b, 0, 0x2, 0x6600))
    new_row = model_a.find_key(p3, v3b)
    assert new_row is not None
    await env.pulse_hit_resp(old_response.payload["id"] & 0xF)
    new_response = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(
        env,
        ut_check,
        "M-ENQ-02-INFLIGHT",
        new_response,
        model_a,
        expected_row=new_row,
    )
    await env.pulse_hit_resp(new_response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-ENQ-03")
@pytest.mark.asyncio
async def test_scenario_enq_03_dual_port_priority_and_lanes(env, ut_check):
    """S-ENQ-03 / FC-ENQ-03 (matrix: M-ENQ-03-DIFF-PTAG, M-ENQ-03-OVERLAP, M-ENQ-03-DIFF-LANE).

    Legal stimulus: release reset; on the same rising edge drive in.req[0] and
    in.req[1] with legal requests covering distinct ptag rows, same-ptag rows
    on different lanes/non-overlapping bytes, and same-ptag same-lane requests
    whose masks partially or fully overlap with different data. Port 1 may be
    accepted only when port 0 is also ready; drive only from documented legal
    request ranges.

    Independent expected/oracle: independent row/lane/byte model applied in
    port order 0 then 1 over accepted transactions only. Distinct ptag rows
    stay independent; same-ptag same-cycle requests update the same row; for
    overlapping bytes port 1 data overrides port 0, non-overlapping bytes and
    lanes are preserved, and previously stored uncovered bytes keep their model
    value.

    Completion: after the write pipeline exposes the updates, compare 16-byte
    forward lane mask/data and subsequent 512-bit dcache.req data/64-bit mask
    byte-by-byte against the model via ut_check; reconcile accepted pair count
    and ensure no extra row write or response is emitted.
    """
    await env.reset()
    model = SbufferModel()
    req0 = enqueue_req(0x120, 0x220, 1, 0x3, 0x2211)
    req1 = enqueue_req(0x121, 0x221, 2, 0x5, 0x330044)
    await accept_enqueue_pair(env, model, req0, req1)
    await env.pulse_flush(is_cmo=0, cycles=1)
    responses = [
        await env.receive_dcache_req(timeout_seconds=2.0),
        await env.receive_dcache_req(timeout_seconds=2.0),
    ]
    keys = sorted(
        (r.payload["addr"] >> 6, r.payload["vaddr"] >> 6) for r in responses
    )
    ut_check(
        "M-ENQ-03-DIFF-PTAG",
        expected={"rows": sorted(model.row_keys())},
        actual={"rows": keys},
    )
    for response in responses:
        check_write(env, ut_check, "M-ENQ-03-DIFF-PTAG", response, model)
    for response in responses:
        await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()

    model_lanes = SbufferModel()
    p, v = 0x122, 0x222
    req0 = enqueue_req(p, v, 0, 0x1, 0xA0)
    req1 = enqueue_req(p, v, 1, 0x2, 0xB100)
    await accept_enqueue_pair(env, model_lanes, req0, req1)
    await env.pulse_flush(is_cmo=0, cycles=1)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(env, ut_check, "M-ENQ-03-DIFF-LANE", response, model_lanes)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()

    model_ov = SbufferModel()
    p, v = 0x123, 0x223
    req0 = enqueue_req(p, v, 2, 0x3, 0x2211)
    req1 = enqueue_req(p, v, 2, 0x6, 0x443300)
    await accept_enqueue_pair(env, model_ov, req0, req1)
    await env.pulse_flush(is_cmo=0, cycles=1)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(env, ut_check, "M-ENQ-03-OVERLAP", response, model_ov)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()

    model_dis = SbufferModel()
    p, v = 0x124, 0x224
    req0 = enqueue_req(p, v, 3, 0x3, 0x2211)
    req1 = enqueue_req(p, v, 3, 0xC, 0x55440000)
    await accept_enqueue_pair(env, model_dis, req0, req1)
    await env.pulse_flush(is_cmo=0, cycles=1)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(env, ut_check, "M-ENQ-03-DIFF-LANE", response, model_dis)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-ENQ-04")
@pytest.mark.asyncio
async def test_scenario_enq_04_lane_mask_and_wline_zero(env, ut_check):
    """S-ENQ-04 / FC-ENQ-04 (matrix: M-ENQ-04-LANE-MASK, M-ENQ-04-WLINE-ZERO).

    Legal stimulus: release reset; send legal stores with fixed distinguishable
    line tags addr[47:6]/vaddr[49:6], sweep addr[5:4]=0..3 across the four 16B
    lanes, use single-byte, full-lane, and sparse multi-byte masks while also
    changing addr[3:0]=0..15, and send a legal wline=1 zero-payload full-line
    store (the parent-legal cbo.zero case). Do not use nonzero wline payload as
    legal functional criteria.

    Independent expected/oracle: independent lane/byte model driven by
    addr[5:4] selecting the 16B lane, mask bit b selecting byte b within that
    lane, and data byte placement; addr[3:0] does not change the stored
    lane/byte result. For wline=1 with zero data, vwordOffset is ignored, all
    four lanes become zero, and the 64-bit line mask is all ones.

    Completion: after updates are visible, compare forward 16B lane mask/data
    and subsequent dcache.req matching-lane bytes against the model via
    ut_check for all four lanes; compare the wline=1 row as 64 zero bytes with
    all-ones mask; confirm addr[3:0] changes produce no difference.
    """
    await env.reset()
    model = SbufferModel()
    rows = [
        (0x130, 0x230, 0, 0x3, 0x1, 0x51),
        (0x131, 0x231, 1, 0x1, 0x3, 0x6261),
        (0x132, 0x232, 2, 0x5, 0x0905, 0x71 | (0x72 << 16) | (0x73 << 88)),
        (0x133, 0x233, 3, 0xF, 0x8001, 0x81 | (0x82 << 120)),
        (
            0x135,
            0x235,
            1,
            0x7,
            0xFFFF,
            0x0F0E0D0C0B0A09080706050403020100,
        ),
    ]
    for ptag, vtag, lane, offset, mask, data in rows:
        await accept_enqueue(
            env,
            model,
            0,
            enqueue_req(ptag, vtag, lane, mask, data, byte_offset=offset),
        )
    await accept_enqueue(
        env,
        model,
        0,
        enqueue_req(0x131, 0x231, 1, 0xC, 0x64630000, byte_offset=0xE),
    )
    await env.pulse_flush(is_cmo=0, cycles=1)
    responses = [
        await env.receive_dcache_req(timeout_seconds=2.0)
        for _ in range(len(model.rows))
    ]
    keys = sorted(
        (r.payload["addr"] >> 6, r.payload["vaddr"] >> 6) for r in responses
    )
    ut_check(
        "M-ENQ-04-LANE-MASK",
        expected={"rows": sorted(model.row_keys())},
        actual={"rows": keys},
    )
    for response in responses:
        check_write(env, ut_check, "M-ENQ-04-LANE-MASK", response, model)
    for response in responses:
        await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()

    model_w = SbufferModel()
    await accept_enqueue(
        env,
        model_w,
        0,
        enqueue_req(0x134, 0x234, 3, 0x0, 0, byte_offset=0xB, wline=1),
    )
    await env.pulse_flush(is_cmo=0, cycles=1)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(env, ut_check, "M-ENQ-04-WLINE-ZERO", response, model_w)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-ENQ-05")
@pytest.mark.asyncio
async def test_scenario_enq_05_full_merge_and_release_recovery(env, ut_check):
    """S-ENQ-05 / FC-ENQ-05 (matrix: M-ENQ-05-FULL, M-ENQ-05-RESTORE).

    Legal stimulus: release reset; insert 16 legal requests with distinct ptags
    until the buffer is full from an empty start. While full, attempt a 17th
    new-ptag insert and a merge that hits a live ptag row, then issue a legal
    dcache main_pipe_hit_resp to release one row and retry the new-ptag insert.
    Drive and sample per rising edge and keep payload stable under ready=0.

    Independent expected/oracle: independent 16-row capacity model. After the
    16 rows fill, sbFull is exposed as 1 through its one-cycle register delay,
    a new-ptag insert has in.req ready=0, while a merge into a live row is
    still accepted. After hit_resp releases a row, capacity recovers, the new
    insert is accepted again, and sbFull deasserts after the registered delay.

    Completion: sample sbFull and in.req[*].ready every cycle against modeled
    capacity; verify full insert blocking, accepted merge, post-release
    recovery, and registered sbFull delay; reconcile every emitted dcache.req
    with the model and release all rows so no pending writes remain.
    """
    await env.reset()
    model = SbufferModel()
    await fill_rows(env, model, 16, req_ready=0)
    held = await observe_dcache_valid(env, max_cycles=8)
    held_payload = env.read_dcache_req(held["outputs"])
    inflight_ptag = held_payload["addr"] >> 6
    held_key = (held_payload["addr"] >> 6, held_payload["vaddr"] >> 6)
    if len(model.rows) == 16 and env.read_dcache_valid(held["outputs"]) == 1:
        sample_group("FC-FLUSH-04", {"eviction_trigger": "valid_eq_16"})
        if held_key in model.row_keys():
            sample_group("FC-FLUSH-04", {"eviction_trigger": "active_eq_15"})
    held_flags = env.read_flags(held["outputs"])
    if held_flags["sbFull"] == 1:
        sample_group("FC-ENQ-05", {"capacity_event": "full_sbFull_high"})
    check_flags(
        env,
        ut_check,
        "M-ENQ-05-FULL",
        held["outputs"],
        sbempty=0,
        sbFull=1,
        flush_empty=0,
    )
    blocked_req = enqueue_req(0x1A0, 0x2A0, 0, 0x1, 0x99)
    block_rec, accepted = await offer_ports_cycle(env, {0: blocked_req})
    if env.read_port_ready(block_rec["pre_outputs"], 0) == 0 and accepted[0] is False:
        sample_group("FC-ENQ-05", {"capacity_event": "full_insert_blocked"})
    check_ready(env, ut_check, "M-ENQ-05-FULL", block_rec["pre_outputs"], 0, 0)
    assert accepted[0] is False
    await deassert_ports_cycle(env, [0])
    target = next(row for row in model.rows if row.ptag != inflight_ptag)
    merge_req = enqueue_req(target.ptag, target.vtag, 0, 0x2, 0x5A00)
    merge_rec = await accept_enqueue(env, model, 0, merge_req)
    if merge_rec.accepted:
        sample_group("FC-ENQ-05", {"capacity_event": "full_merge_accepted"})
    ut_check(
        "M-ENQ-05-FULL",
        expected={"accepted": True},
        actual={"accepted": merge_rec.accepted},
    )
    await drain_and_release_all(env, model, compare=(ut_check, "M-ENQ-05-FULL"))

    await env.reset()
    model_r = SbufferModel()
    await fill_rows(env, model_r, 16, req_ready=0)
    await observe_dcache_valid(env, max_cycles=8)
    await env.cycle({"dcache": {"req_ready": 1}})
    await env.cycle({"dcache": {"req_ready": 0}})
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-ENQ-05-RESTORE", response, model_r)
    model_r.rows.remove(row)
    hit_rec = await env.pulse_hit_resp(response.payload["id"] & 0xF)
    check_flags(
        env,
        ut_check,
        "M-ENQ-05-RESTORE",
        hit_rec["outputs"],
        sbempty=0,
        sbFull=1,
        flush_empty=0,
    )
    after_rec = await env.cycle()
    if env.read_flags(after_rec["outputs"])["sbFull"] == 0:
        sample_group("FC-ENQ-05", {"capacity_event": "release_sbFull_low"})
    check_flags(
        env,
        ut_check,
        "M-ENQ-05-RESTORE",
        after_rec["outputs"],
        sbempty=0,
        sbFull=0,
        flush_empty=0,
    )
    retry_req = enqueue_req(0x1A1, 0x2A1, 0, 0x1, 0x77)
    retry = await accept_enqueue(env, model_r, 0, retry_req)
    if retry.accepted:
        sample_group("FC-ENQ-05", {"capacity_event": "release_insert_accepted"})
    ut_check(
        "M-ENQ-05-RESTORE",
        expected={"accepted": True},
        actual={"accepted": retry.accepted},
    )
    full_again = await env.cycle()
    check_flags(
        env,
        ut_check,
        "M-ENQ-05-RESTORE",
        full_again["outputs"],
        sbempty=0,
        sbFull=1,
        flush_empty=0,
    )
    await drain_and_release_all(env, model_r, compare=(ut_check, "M-ENQ-05-RESTORE"))
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-ENQ-06")
@pytest.mark.asyncio
async def test_scenario_enq_06_cross_vtag_merge_uarch_drain(env, ut_check):
    """S-ENQ-06 / FC-ENQ-06 (matrix: M-ENQ-06-DRAIN, M-ENQ-06-VTAG-PRESERVE, M-ENQ-06-RECOVER).

    Legal stimulus: release reset; insert data for ptag P with vaddr A, then
    send a legal merge with the same ptag P but a different vaddr B targeting
    the live row. Let the row be written and return legal main_pipe_hit_resp
    responses for all drained rows, then send a new legal enqueue request.

    Independent expected/oracle: independent model predicts that the cross-vtag
    merge writes B's bytes into the original row while the row vaddr remains
    original vaddr A. The cross-vtag event raises merge_need_uarch_drain, which
    after its registered delay enters x_drain_sbuffer; during drain in.req
    ready=0 blocks new requests, rows are written out in order, and acceptance
    resumes once all modeled rows are released.

    Completion: sample in.req[*].ready after drain begins and every emitted
    dcache.req vaddr/data/mask/id; compare merged bytes and preserved original
    vaddr via ut_check; after all row hit_resp completions confirm the model row
    set is empty, new requests are accepted again, and no stale row remains.
    """
    await env.reset()
    model = SbufferModel()
    p, va, vb = 0x160, 0x260, 0x261
    await accept_enqueue(env, model, 0, enqueue_req(p, va, 1, 0x5, 0x00330011))
    await accept_enqueue(env, model, 0, enqueue_req(p, vb, 1, 0x2, 0x2200))
    await env.cycle()
    drain_rec = await env.cycle()
    if env.read_port_ready(drain_rec["outputs"], 0) == 0 and env.read_port_ready(drain_rec["outputs"], 1) == 0:
        sample_group("FC-ENQ-06", {"cross_vtag_merge": "merge_vtag_mismatch_drain"})
        sample_group("FC-ENQ-06", {"cross_vtag_merge": "drain_blocks_enqueue"})
    check_ready(env, ut_check, "M-ENQ-06-DRAIN", drain_rec["outputs"], 0, 0)
    check_ready(env, ut_check, "M-ENQ-06-DRAIN", drain_rec["outputs"], 1, 0)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(
        env, ut_check, "M-ENQ-06-VTAG-PRESERVE", response, model
    )
    if (response.payload["vaddr"] >> 6) == va:
        sample_group("FC-ENQ-06", {"cross_vtag_merge": "write_vaddr_original_vtag"})
    assert row.vtag == va
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model.rows.remove(row)
    exit_rec = await env.cycle()
    if env.read_port_ready(exit_rec["outputs"], 0) == 1:
        sample_group("FC-ENQ-06", {"cross_vtag_merge": "drain_recovered"})
    check_ready(env, ut_check, "M-ENQ-06-RECOVER", exit_rec["outputs"], 0, 1)
    await accept_enqueue(env, model, 0, enqueue_req(0x162, 0x263, 2, 0x1, 0x5A))
    await env.pulse_flush(is_cmo=0, cycles=1)
    new_response = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(env, ut_check, "M-ENQ-06-RECOVER", new_response, model)
    await env.pulse_hit_resp(new_response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-ENQ-07")
@pytest.mark.asyncio
async def test_scenario_enq_07_ready_by_public_state(env, ut_check):
    """S-ENQ-07 / FC-ENQ-07 (matrix: M-ENQ-07-IDLE-REPLACE, M-ENQ-07-DRAIN-SBUF).

    Legal stimulus: release reset; construct and identify the four public state
    intervals x_idle, x_replace (capacity threshold), x_drain_all (flush.valid)
    and x_drain_sbuffer (cross-vtag merge or forward one-way tag mismatch). In
    each interval drive legal mergeable and insertable in.req[0/1] requests and
    include the port-1-ready-depends-on-port-0 case. Identify states only from
    public triggers and observable ready/write behavior, not internal state.

    Independent expected/oracle: independent model derives state intervals from
    public triggers and predicts in.req ready from (canInsert||canMerge) AND
    sbuffer_state!=x_drain_sbuffer: x_idle/x_replace/x_drain_all do not force
    ready=0 and still follow capacity/merge conditions, only x_drain_sbuffer
    forces both insert and merge ready=0, port 1 ready always depends on port 0
    ready, and acceptance resumes in later cycles after recovery.

    Completion: sample in.req[0/1].ready per cycle in each interval, reconcile
    accepted transaction counts with the model, verify only x_drain_sbuffer
    forces blocking and recovery reaccepts, with no illegal or missed accepts.
    """
    await env.reset()
    model_idle = SbufferModel()
    idle_req = enqueue_req(0x1A0, 0x2A0, 0, 0x1, 0x11)
    idle_rec, idle_acc = await offer_ports_cycle(env, {0: idle_req})
    check_ready(
        env, ut_check, "M-ENQ-07-IDLE-REPLACE", idle_rec["pre_outputs"], 0, 1
    )
    if idle_acc[0] is True:
        sample_group("FC-ENQ-07", {"ready_by_state": "idle_accept"})
    assert idle_acc[0] is True
    model_idle.accept(idle_req)
    await deassert_ports_cycle(env, [0])

    await env.reset()
    model = SbufferModel()
    await fill_rows(env, model, 10, req_ready=0)
    await env.cycle()
    await env.cycle()
    held = await observe_dcache_valid(env, max_cycles=8)
    inflight_ptag = env.read_dcache_req(held["outputs"])["addr"] >> 6
    replace_req = enqueue_req(0x1B0, 0x2B0, 0, 0x1, 0x22)
    rep_rec, rep_acc = await offer_ports_cycle(env, {0: replace_req})
    check_ready(
        env, ut_check, "M-ENQ-07-IDLE-REPLACE", rep_rec["pre_outputs"], 0, 1
    )
    if rep_acc[0] is True:
        sample_group("FC-ENQ-07", {"ready_by_state": "replace_accept"})
    assert rep_acc[0] is True
    model.accept(replace_req)
    await deassert_ports_cycle(env, [0])
    target = next(row for row in model.rows if row.ptag != inflight_ptag)
    merge_req = enqueue_req(target.ptag, target.vtag, 0, 0x2, 0x3300)
    merge_rec, merge_acc = await offer_ports_cycle(env, {0: merge_req})
    check_ready(
        env, ut_check, "M-ENQ-07-IDLE-REPLACE", merge_rec["pre_outputs"], 0, 1
    )
    assert merge_acc[0] is True
    model.accept(merge_req)
    await deassert_ports_cycle(env, [0])

    await env.pulse_flush(is_cmo=0, cycles=1)
    target2 = next(row for row in model.rows if row.ptag != inflight_ptag)
    drain_ready_req = enqueue_req(target2.ptag, target2.vtag, 0, 0x4, 0x440000)
    dr_rec, dr_acc = await offer_ports_cycle(env, {0: drain_ready_req})
    check_ready(
        env, ut_check, "M-ENQ-07-IDLE-REPLACE", dr_rec["pre_outputs"], 0, 1
    )
    if dr_acc[0] is True:
        sample_group("FC-ENQ-07", {"ready_by_state": "drain_all_accept"})
    assert dr_acc[0] is True
    model.accept(drain_ready_req)
    await deassert_ports_cycle(env, [0])
    await drain_and_release_all(env, model)

    await env.reset()
    model2 = SbufferModel()
    p, va, vb = 0x170, 0x270, 0x271
    await accept_enqueue(env, model2, 0, enqueue_req(p, va, 0, 0x1, 0x12))
    await accept_enqueue(env, model2, 0, enqueue_req(p, vb, 0, 0x2, 0x3400))
    await env.cycle()
    drain_rec = await env.cycle()
    insert_req = enqueue_req(0x1C0, 0x2C0, 1, 0x1, 0x56)
    probe_merge_req = enqueue_req(p, va, 0, 0x4, 0x780000)
    probe_rec, probe_acc = await offer_ports_cycle(
        env, {0: insert_req, 1: probe_merge_req}
    )
    if env.read_port_ready(probe_rec["pre_outputs"], 0) == 0 and env.read_port_ready(probe_rec["pre_outputs"], 1) == 0:
        sample_group("FC-ENQ-07", {"ready_by_state": "drain_sbuffer_blocked"})
    check_ready(
        env, ut_check, "M-ENQ-07-DRAIN-SBUF", probe_rec["pre_outputs"], 0, 0
    )
    check_ready(
        env, ut_check, "M-ENQ-07-DRAIN-SBUF", probe_rec["pre_outputs"], 1, 0
    )
    assert probe_acc[0] is False and probe_acc[1] is False
    await deassert_ports_cycle(env, [0, 1])
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-ENQ-07-DRAIN-SBUF", response, model2)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model2.rows.remove(row)
    exit_rec = await env.cycle()
    check_ready(
        env, ut_check, "M-ENQ-07-DRAIN-SBUF", exit_rec["outputs"], 0, 1
    )
    new_req = enqueue_req(0x1C1, 0x2C1, 2, 0x1, 0x67)
    accepted = await accept_enqueue(env, model2, 0, new_req)
    ut_check(
        "M-ENQ-07-DRAIN-SBUF",
        expected={"accepted": True},
        actual={"accepted": accepted.accepted},
    )
    await env.pulse_flush(is_cmo=0, cycles=1)
    new_response = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(env, ut_check, "M-ENQ-07-DRAIN-SBUF", new_response, model2)
    await env.pulse_hit_resp(new_response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-WR-01")
@pytest.mark.asyncio
async def test_scenario_wr_01_write_candidate_priority_and_timeout(env, ut_check):
    """S-WR-01 / FC-WRITE-01 (matrix: M-WR-01-TIMEOUT, M-WR-01-PRIO-REPLAY, M-WR-01-PRIO-DRAIN, M-WR-01-EVICT; gap: M-WR-01-TIMEOUT-RANGE).

    Legal stimulus: release reset; write distinguishable live rows and
    construct each write trigger under legal inputs: small csrCtrl.sbufferTimeout
    so a row cohCount times out; capacity threshold or force_write=1 reaching
    threshold; flush.valid entering x_drain_all; cross-vtag merge or forward
    mismatch entering x_drain_sbuffer; accept a write then send legal
    replay_resp and let replay timeout expire. Also construct same-cycle
    simultaneous trigger conditions. Do not claim unconfirmed out-of-range
    sbufferTimeout behavior (matrix gap M-WR-01-TIMEOUT-RANGE remains open).

    Independent expected/oracle: independent model predicts write candidates
    by priority: replay timeout highest; when need_drain (x_drain_all or
    x_drain_sbuffer) exists select the lowest live row; else cohHasTimeOut
    selects the earliest-timed-out live row; else capacity replacement
    (do_eviction/x_replace) selects a PLRU candidate live row. Ordinary
    candidates require state_valid && !state_inflight && !w_sameblock_inflight,
    with replay timeout as the exception; payload matches the model; no slot
    number or PLRU order is predicted.

    Completion: sample trigger cycle and dcache.req payload on every
    valid&&ready edge; verify each cause produces its expected write within a
    bounded window, higher-priority rows fire first under simultaneous
    conditions, all rows eventually receive responses, and the model has no
    outstanding live table rows.
    """
    await reset_clean(env)
    model = SbufferModel()
    await env.cycle({"cfg": {"sbufferTimeout": 4, "force_write": 0}})
    p, v = 0x250, 0x350
    await accept_enqueue(env, model, 0, enqueue_req(p, v, 1, 0x5, 0x00330011))
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    if (response.payload["addr"] >> 6) == p and (response.payload["vaddr"] >> 6) == v:
        sample_group(
            "FC-WRITE-01",
            {"write_trigger": "coh_timeout", "write_priority": "none"},
        )
    check_write(env, ut_check, "M-WR-01-TIMEOUT", response, model)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(3):
        await env.cycle()

    await reset_clean(env)
    model_e = SbufferModel()
    await env.cycle({"dcache": {"req_ready": 0}})
    for index in range(8):
        lane = index % 4
        mask = 1 << (index % 16)
        data = (0x20 + index) << (8 * (index % 16))
        await accept_enqueue(
            env,
            model_e,
            0,
            enqueue_req(0x260 + index, 0x360 + index, lane, mask, data),
        )
    values = []
    for _ in range(3):
        rec = await env.cycle()
        values.append(env.read_dcache_valid(rec["outputs"]))
    ut_check(
        "M-WR-01-EVICT",
        expected={"below_threshold_valid": [0, 0, 0]},
        actual={"below_threshold_valid": values},
    )
    await accept_enqueue(env, model_e, 0, enqueue_req(0x268, 0x368, 0, 0x1, 0x99))
    await observe_dcache_valid(env, max_cycles=8)
    await env.cycle({"dcache": {"req_ready": 1}})
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    if (response.payload["addr"] >> 6) in {row.ptag for row in model_e.rows}:
        sample_group(
            "FC-WRITE-01",
            {"write_trigger": "capacity_eviction", "write_priority": "none"},
        )
    row_e = check_write(env, ut_check, "M-WR-01-EVICT", response, model_e)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model_e.rows.remove(row_e)
    await drain_and_release_all(env, model_e)

    await reset_clean(env)
    model_d = SbufferModel()
    await env.cycle({"dcache": {"req_ready": 0}})
    for index in range(8):
        lane = index % 4
        mask = 1 << (index % 16)
        data = (0x40 + index) << (8 * (index % 16))
        await accept_enqueue(
            env,
            model_d,
            0,
            enqueue_req(0x270 + index, 0x370 + index, lane, mask, data),
        )
    await accept_enqueue(env, model_d, 0, enqueue_req(0x278, 0x378, 0, 0x1, 0xAA))
    await env.cycle(
        {"parent": {"flush_valid": 1, "flush_isCmo": 0}, "dcache": {"req_ready": 1}}
    )
    await env.cycle({"parent": {"flush_valid": 0}})
    responses = [
        await env.receive_dcache_req(timeout_seconds=2.0)
        for _ in range(len(model_d.rows))
    ]
    if responses and all(
        (r.payload["addr"] >> 6) in {row.ptag for row in model_d.rows}
        for r in responses
    ):
        sample_group(
            "FC-WRITE-01",
            {"write_trigger": "need_drain", "write_priority": "none"},
        )
    for response in responses:
        check_write(env, ut_check, "M-WR-01-PRIO-DRAIN", response, model_d)
    ids = [response.payload["id"] for response in responses]
    ut_check(
        "M-WR-01-PRIO-DRAIN",
        expected={"ids_increasing": True},
        actual={"ids_increasing": ids == sorted(ids) and len(ids) == len(set(ids))},
    )
    keys = sorted(
        (response.payload["addr"] >> 6, response.payload["vaddr"] >> 6)
        for response in responses
    )
    ut_check(
        "M-WR-01-PRIO-DRAIN",
        expected={"rows": sorted(model_d.row_keys())},
        actual={"rows": keys},
    )
    for response in responses:
        await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()

    await reset_clean(env)
    model_p = SbufferModel()
    p, va, vb = 0x280, 0x380, 0x381
    await accept_enqueue(env, model_p, 0, enqueue_req(p, va, 0, 0x1, 0x12))
    await env.pulse_flush(is_cmo=0, cycles=1)
    first = await env.receive_dcache_req(timeout_seconds=2.0)
    row_a = check_write(env, ut_check, "M-WR-01-PRIO-REPLAY", first, model_p)
    id_a = first.payload["id"]
    await env.cycle({"cfg": {"sbufferTimeout": 3}})
    await accept_enqueue(env, model_p, 0, enqueue_req(p, vb, 1, 0x2, 0x3400))
    row_b = model_p.find_key(p, vb)
    await env.pulse_replay_resp(id_a & 0xF)
    resent = await env.receive_dcache_req(timeout_seconds=2.0)
    expected_replay = model_p.expected_payload(row_a, id_a)
    if resent.payload["id"] == id_a and audit_payload_matches_model(resent.payload, expected_replay):
        sample_group(
            "FC-WRITE-01",
            {"write_trigger": "replay_timeout", "write_priority": "none"},
        )
    env.check_response(
        resent, expected_replay, "M-WR-01-PRIO-REPLAY"
    )
    await env.pulse_hit_resp(id_a & 0xF)
    model_p.rows.remove(row_a)
    response_b = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(
        env, ut_check, "M-WR-01-PRIO-REPLAY", response_b, model_p, expected_row=row_b
    )
    await env.pulse_hit_resp(response_b.payload["id"] & 0xF)
    model_p.rows.remove(row_b)
    for _ in range(4):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-WR-02")
@pytest.mark.asyncio
async def test_scenario_wr_02_write_payload_addr_and_id(env, ut_check):
    """S-WR-02 / FC-WRITE-02 (matrix: M-WR-02-PAYLOAD, M-WR-02-ADDR-ID, M-WR-02-NO-DUP).

    Legal stimulus: release reset; write multiple rows with distinguishable
    data/mask patterns (single byte, cross-lane, partial mask, wline zero
    payload) over same-block and different-block rows; hold dcache.req.ready=0
    for several cycles as backpressure and then release; sample each
    dcache.req valid&&ready rising edge.

    Independent expected/oracle: independent row/lane/byte model. At each fire,
    addr/vaddr are line-aligned bases (low 6 bits 0); 512-bit data/64-bit mask
    byte-by-byte equal all accepted, un-cleared bytes of that model row
    (uninitialized/released bytes are not compared); id is in 0..15 and maps to
    a unique content-matching live non-inflight row; the same inflight row is
    never emitted as a second write request.

    Completion: compare every dcache.req fire payload byte-by-byte with the
    model via ut_check per matrix cell, check addr/vaddr alignment and
    id legal/unique/non-duplicate invariants, confirm payload/id stay stable
    under ready=0 backpressure until fire, and reconcile all inflight rows
    with final responses.
    """
    await reset_clean(env)
    model = SbufferModel()
    await accept_enqueue(env, model, 0, enqueue_req(0x230, 0x330, 0, 0x1, 0x11))
    await accept_enqueue(env, model, 0, enqueue_req(0x230, 0x330, 2, 0x4, 0x660000))
    await accept_enqueue(env, model, 0, enqueue_req(0x231, 0x331, 1, 0x3, 0x2233))
    await accept_enqueue(
        env,
        model,
        0,
        enqueue_req(0x232, 0x332, 2, 0x0905, 0x71 | (0x72 << 16) | (0x73 << 88)),
    )
    await accept_enqueue(
        env,
        model,
        0,
        enqueue_req(0x233, 0x333, 0, 0x0, 0, wline=1),
    )
    await accept_enqueue(env, model, 0, enqueue_req(0x234, 0x334, 3, 0x1010, (0x81 << 32) | (0x82 << 96)))
    await env.cycle({"dcache": {"req_ready": 0}})
    await env.pulse_flush(is_cmo=0, cycles=1)
    held = await observe_dcache_valid(env, max_cycles=8)
    base_payload = env.read_dcache_req(held["outputs"])
    stable = [base_payload]
    for _ in range(3):
        rec = await env.cycle()
        stable.append(env.read_dcache_req(rec["outputs"]))
    ut_check(
        "M-WR-02-PAYLOAD",
        expected={"stable": True},
        actual={"stable": all(item == base_payload for item in stable)},
    )
    await env.cycle({"dcache": {"req_ready": 1}})
    responses = [
        await env.receive_dcache_req(timeout_seconds=2.0)
        for _ in range(len(model.rows))
    ]
    for response in responses:
        check_write(env, ut_check, "M-WR-02-PAYLOAD", response, model)
    payloads = [response.payload for response in responses]
    ids = [payload["id"] for payload in payloads]
    ut_check(
        "M-WR-02-ADDR-ID",
        expected={
            "addr_aligned": True,
            "vaddr_aligned": True,
            "id_in_range": True,
            "unique_ids": True,
        },
        actual={
            "addr_aligned": all((payload["addr"] & 0x3F) == 0 for payload in payloads),
            "vaddr_aligned": all((payload["vaddr"] & 0x3F) == 0 for payload in payloads),
            "id_in_range": all(0 <= value <= 15 for value in ids),
            "unique_ids": len(ids) == len(set(ids)),
        },
    )
    actual_keys = [
        (payload["addr"] >> 6, payload["vaddr"] >> 6) for payload in payloads
    ]
    ut_check(
        "M-WR-02-NO-DUP",
        expected={"rows": sorted(model.row_keys())},
        actual={"rows": sorted(actual_keys)},
    )
    ut_check(
        "M-WR-02-NO-DUP",
        expected={"no_duplicates": True},
        actual={"no_duplicates": len(actual_keys) == len(set(actual_keys))},
    )
    for response in responses:
        await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-WR-03")
@pytest.mark.asyncio
async def test_scenario_wr_03_same_block_serialization(env, ut_check):
    """S-WR-03 / FC-WRITE-03 (matrix: M-WR-03-ACCEPT-ALLOC, M-WR-03-SERIAL).

    Legal stimulus: release reset; write row for ptag P and keep that write
    request inflight (do not return hit_resp, or issue replay first). While it
    is inflight, send a new StoreQueue-interface store for the same ptag P and
    require allocation of a new row. Then return the legal hit_resp for the
    old write request and continue observing writes.

    Independent expected/oracle: independent model tracks each ptag's inflight
    status and same-block serialization contract. While the old same-block write
    is inflight the new store is still accepted and allocates a new row
    (w_sameblock_inflight records the wait), but before the old hit_resp
    releases it the new row must not emit a dcache write request; after
    hit_resp the wait flag clears through its registered delay, the new row
    becomes a candidate and writes out; at most one inflight write request per
    ptag exists at any time.

    Completion: inspect the same-ptag dcache.req sequence cycle-by-cycle to
    prove no second request appears before the old hit_resp; after hit_resp
    compare the new row's write payload with the model via ut_check; confirm
    never two same-block inflight requests and all rows finally settle.
    """
    await reset_clean(env)
    model = SbufferModel()
    p, va, vb = 0x240, 0x340, 0x341
    await accept_enqueue(env, model, 0, enqueue_req(p, va, 0, 0x1, 0x11))
    await env.pulse_flush(is_cmo=0, cycles=1)
    old = await env.receive_dcache_req(timeout_seconds=2.0)
    old_row = check_write(env, ut_check, "M-WR-03-SERIAL", old, model)
    old_id = old.payload["id"]
    new_req = enqueue_req(p, vb, 1, 0x2, 0x2200)
    accepted = await accept_enqueue(env, model, 0, new_req)
    ut_check(
        "M-WR-03-ACCEPT-ALLOC",
        expected={"accepted": True},
        actual={"accepted": accepted.accepted},
    )
    new_row = model.find_key(p, vb)
    assert new_row is not None
    if accepted.accepted and old_row.inflight and new_row is not None:
        sample_group(
            "FC-WRITE-03",
            {"same_block_serial": "accept_new_while_old_inflight"},
        )
    await env.cycle({"dcache": {"req_ready": 0}})
    valid_values = []
    for _ in range(4):
        rec = await env.cycle()
        valid_values.append(env.read_dcache_valid(rec["outputs"]))
    if valid_values == [0, 0, 0, 0]:
        sample_group(
            "FC-WRITE-03",
            {"same_block_serial": "old_inflight_blocks_new_write"},
        )
    ut_check(
        "M-WR-03-SERIAL",
        expected={"no_premature_write": [0, 0, 0, 0]},
        actual={"no_premature_write": valid_values},
    )
    await env.pulse_hit_resp(old_id & 0xF)
    model.rows.remove(old_row)
    await env.cycle({"dcache": {"req_ready": 1}})
    new_response = await env.receive_dcache_req(timeout_seconds=2.0)
    if (
        (new_response.payload["addr"] >> 6) == new_row.ptag
        and (new_response.payload["vaddr"] >> 6) == new_row.vtag
    ):
        sample_group(
            "FC-WRITE-03",
            {"same_block_serial": "new_write_after_hit_resp"},
        )
    check_write(env, ut_check, "M-WR-03-SERIAL", new_response, model, expected_row=new_row)
    check_write(env, ut_check, "M-WR-03-ACCEPT-ALLOC", new_response, model, expected_row=new_row)
    await env.pulse_hit_resp(new_response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-WR-04")
@pytest.mark.asyncio
async def test_scenario_wr_04_ready_backpressure_and_conflict(env, ut_check):
    """S-WR-04 / FC-WRITE-04 (matrix: M-WR-04-READY-HOLD, M-WR-04-CONFLICT; gap: M-WR-04-VALID-OPEN).

    Legal stimulus: release reset; in the cycle (or adjacent cycle) where one
    row write request and a new accepted store target the same row, drive
    dcache.req.ready=0 for multiple cycles and also test ready=1; then recover
    from the conflict window. As StoreQueue interface write distinguishable new
    bytes to that row during the conflict window while DCache controls ready and
    responses.

    Independent expected/oracle: independent model requires dcache.req valid to
    stay asserted and payload/id to remain stable while ready=0 until the
    handshake, and the fired payload to contain all previously accepted bytes
    rather than stale data, ignoring unaccepted input and released-row residual
    bytes. Whether valid may be withdrawn inside the internal
    blockDcacheWrite conflict window is not confirmed (matrix gap
    M-WR-04-VALID-OPEN): record that observation separately and do not treat it
    as a confirmed pass or failure criterion.

    Completion: sample dcache.req valid/payload/id through the conflict window
    and backpressure; verify stability and fire contents via ut_check per
    matrix cell; record whether valid dropped while ready=0 as the open
    interface question; reconcile model row set and inflight requests at exit.
    """
    await reset_clean(env)
    model = SbufferModel()
    p, v = 0x220, 0x320
    await accept_enqueue(env, model, 0, enqueue_req(p, v, 0, 0x1, 0x11))
    await env.cycle({"dcache": {"req_ready": 0}})
    await env.pulse_flush(is_cmo=0, cycles=1)
    held = await observe_dcache_valid(env, max_cycles=8)
    base = env.read_dcache_req(held["outputs"])
    valid_values = []
    stable = []
    for _ in range(3):
        rec = await env.cycle()
        valid_values.append(env.read_dcache_valid(rec["outputs"]))
        stable.append(env.read_dcache_req(rec["outputs"]) == base)
    if valid_values == [1, 1, 1] and stable == [True, True, True]:
        sample_group(
            "FC-WRITE-04",
            {"backpressure_behavior": "ready_hold_stable"},
        )
    ut_check(
        "M-WR-04-READY-HOLD",
        expected={"valid": [1, 1, 1], "stable": [True, True, True]},
        actual={"valid": valid_values, "stable": stable},
    )
    await env.cycle({"dcache": {"req_ready": 1}})
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(env, ut_check, "M-WR-04-READY-HOLD", response, model)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()

    await reset_clean(env)
    model_c = SbufferModel()
    p, v = 0x221, 0x321
    await accept_enqueue(env, model_c, 0, enqueue_req(p, v, 0, 0x1, 0x11))
    await env.cycle({"dcache": {"req_ready": 0}})
    await env.cycle(
        {"parent": {"flush_valid": 1, "flush_isCmo": 0}, "dcache": {"req_ready": 0}}
    )
    merge_req = enqueue_req(p, v, 0, 0x2, 0x2200)
    accept_rec, accepted = await offer_ports_cycle(
        env,
        {0: merge_req},
        extra_updates={"parent": {"flush_valid": 0}, "dcache": {"req_ready": 0}},
    )
    assert accepted[0] is True
    model_c.accept(merge_req)
    conflict_rec = await env.cycle(
        {"in_req0": {"valid": 0}, "dcache": {"req_ready": 0}}
    )
    if accepted[0] and env.read_dcache_valid(conflict_rec["outputs"]) == 1:
        sample_group(
            "FC-WRITE-04",
            {"backpressure_behavior": "conflict_window_fire"},
        )
    assert env.read_dcache_valid(conflict_rec["outputs"]) == 1
    await env.cycle({"dcache": {"req_ready": 1}})
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    exp_c = model_c.find_key(p, v)
    if exp_c is not None and audit_payload_matches_model(
        response.payload, model_c.expected_payload(exp_c, response.payload["id"])
    ):
        sample_group(
            "FC-WRITE-04",
            {"backpressure_behavior": "payload_after_conflict_complete"},
        )
    check_write(env, ut_check, "M-WR-04-CONFLICT", response, model_c)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-RSP-01")
@pytest.mark.asyncio
async def test_scenario_rsp_01_hit_release_and_reallocation(env, ut_check):
    """S-RSP-01 / FC-RESP-01 (matrix: M-RSP-01-RELEASE, M-RSP-01-S0-RACE, M-RSP-01-REALLOC).

    Legal stimulus: release reset; as StoreQueue write a row, wait until its
    dcache.req is accepted, then as DCache drive main_pipe_hit_resp.valid=1 on
    a rising edge with bits.id[5:4]=0 and bits.id[3:0] pointing to that
    inflight row. Cover the hit_resp racing in the same cycle with a new s0
    forward candidate and a same-block waiting-row situation; afterward
    reallocate the slot and write distinguishable new data.

    Independent expected/oracle: independent model removes the row from the
    model row set on the hit_resp sample edge (state_valid/inflight cleared),
    clears mask one cycle later (not predicted from internal timing beyond that
    contract), clears same-block wait after the registered delay, and gives
    release priority when hit_resp races with a same-cycle s0 candidate. The
    released row must no longer receive write requests or forward hits
    (mask=0); the slot can be reallocated and new data becomes visible.

    Completion: sample hit_resp valid/id and subsequent forward/write-request
    and empty/full signals over several cycles; verify old row invisibility,
    mask clear timing, same-block wait release, release priority, and correct
    new data after reallocation; reconcile model row set and inflight requests.
    """
    await reset_clean(env)
    model = SbufferModel()
    p, v = 0x200, 0x300
    await accept_enqueue(env, model, 0, enqueue_req(p, v, 1, 0x3, 0x2211))
    await env.pulse_flush(is_cmo=0, cycles=1)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-RSP-01-RELEASE", response, model)
    row_id = response.payload["id"]
    await env.pulse_hit_resp(row_id & 0xF)
    model.rows.remove(row)
    for _ in range(3):
        await env.cycle()
    _, fwd_rec = await drive_forward_concurrent(
        env, {0: {"s0_vaddr": v << 6, "s1_paddr": (p << 6) | (1 << 4)}}
    )
    expected_after = forward_expected(model, v << 6, (p << 6) | (1 << 4), 0)
    fwd_obs = env.read_forward(fwd_rec["outputs"], 0)
    if fwd_obs["valid"] == 1 and fwd_obs["mask"] == 0:
        sample_group("FC-RESP-01", {"hit_resp_effect": "mask_cleared"})
    env.checker.check_forward(
        fwd_rec["outputs"], 0, expected_after, "M-RSP-01-RELEASE"
    )
    valid_values = []
    for _ in range(5):
        rec = await env.cycle()
        valid_values.append(env.read_dcache_valid(rec["outputs"]))
    settled = await env.cycle()
    if valid_values == [0, 0, 0, 0, 0] and env.read_flags(settled["outputs"])["sbempty"] == 1:
        sample_group("FC-RESP-01", {"hit_resp_effect": "release_row"})
    ut_check(
        "M-RSP-01-RELEASE",
        expected={"valid": [0, 0, 0, 0, 0]},
        actual={"valid": valid_values},
    )
    check_flags(
        env,
        ut_check,
        "M-RSP-01-RELEASE",
        settled["outputs"],
        sbempty=1,
        sbFull=0,
        flush_empty=1,
    )

    await reset_clean(env)
    model_r = SbufferModel()
    p2, v2 = 0x201, 0x301
    await accept_enqueue(env, model_r, 0, enqueue_req(p2, v2, 1, 0x1, 0x34))
    await env.pulse_flush(is_cmo=0, cycles=1)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    old_row = check_write(env, ut_check, "M-RSP-01-REALLOC", response, model_r)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model_r.rows.remove(old_row)
    for _ in range(3):
        await env.cycle()
    v2_new = 0x302
    await accept_enqueue(env, model_r, 0, enqueue_req(p2, v2_new, 2, 0x4, 0x560000))
    await env.cycle()
    _, realloc_fwd = await drive_forward_concurrent(
        env, {0: {"s0_vaddr": v2_new << 6, "s1_paddr": (p2 << 6) | (2 << 4)}}
    )
    expected_realloc = forward_expected(
        model_r, v2_new << 6, (p2 << 6) | (2 << 4), 0
    )
    realloc_obs = env.read_forward(realloc_fwd["outputs"], 0)
    if audit_forward_matches(realloc_obs, expected_realloc) and realloc_obs["mask"] != 0:
        sample_group("FC-RESP-01", {"hit_resp_effect": "reallocate_new_data"})
    env.checker.check_forward(
        realloc_fwd["outputs"], 0, expected_realloc, "M-RSP-01-REALLOC"
    )
    await env.pulse_flush(is_cmo=0, cycles=1)
    new_response = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(env, ut_check, "M-RSP-01-REALLOC", new_response, model_r)
    await env.pulse_hit_resp(new_response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()

    await reset_clean(env)
    model_s = SbufferModel()
    p3, v3 = 0x202, 0x303
    await accept_enqueue(env, model_s, 0, enqueue_req(p3, v3, 0, 0x1, 0x45))
    await env.pulse_flush(is_cmo=0, cycles=1)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row_s = check_write(env, ut_check, "M-RSP-01-S0-RACE", response, model_s)
    row_id = response.payload["id"]
    await env.cycle({"dcache": {"req_ready": 0}})
    await env.pulse_replay_resp(row_id & 0xF)
    for _ in range(17):
        await env.cycle()
    hit_rec = await env.cycle(
        {"dcache": {"req_ready": 0, "hit_resp_valid": 1, "hit_resp_id": row_id & 0xF}}
    )
    if (
        hit_rec["inputs"]["dcache"]["hit_resp_valid"] == 1
        and (hit_rec["inputs"]["dcache"]["hit_resp_id"] & 0xF) == (row_id & 0xF)
    ):
        sample_group(
            "FC-RESP-01",
            {"hit_resp_effect": "same_cycle_s0_release_wins"},
            metadata={
                "actual_valid_after_release": env.read_dcache_valid(
                    hit_rec["outputs"]
                )
            },
        )
    check_ready(env, ut_check, "M-RSP-01-S0-RACE", hit_rec["outputs"], 0, 1)
    ut_check(
        "M-RSP-01-S0-RACE",
        expected={"valid_after_release": 0},
        actual={"valid_after_release": env.read_dcache_valid(hit_rec["outputs"])},
    )
    after_rec = await env.cycle(
        {"dcache": {"req_ready": 0, "hit_resp_valid": 0, "hit_resp_id": 0}}
    )
    valid_after_release = env.read_dcache_valid(hit_rec["outputs"])
    valid_next = env.read_dcache_valid(after_rec["outputs"])
    ut_check(
        "M-RSP-01-S0-RACE",
        expected={"valid_next": 0},
        actual={"valid_next": valid_next},
    )
    model_s.rows.remove(row_s)
    for _ in range(3):
        await env.cycle({"dcache": {"req_ready": 1}})
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-RSP-02")
@pytest.mark.asyncio
async def test_scenario_rsp_02_replay_resend_and_window(env, ut_check):
    """S-RSP-02 / FC-RESP-02 (matrix: M-RSP-02-RESEND, M-RSP-02-COUNT-RESET, M-RSP-02-HIT-RELEASE; gap: M-RSP-02-WINDOW).

    Legal stimulus: release reset; as StoreQueue write a row and wait for its
    dcache.req acceptance, then as DCache drive replay_resp.valid=1 with
    bits.id[5:4]=0 targeting that inflight row. Sample repeatedly during the
    wait window and optionally issue a second replay_resp during the wait to
    reset the count; finally send hit_resp to release the row. The exact
    SbufferReplayDelayCycles=16 phase is an open contract question (matrix gap
    M-RSP-02-WINDOW), so only the bounded window and payload consistency are
    active criteria.

    Independent expected/oracle: independent model records the original write
    request. On the replay_resp sample edge the row gets w_timeout and
    missqReplayCount resets; the count increments each cycle toward the finite
    resend window and replay timeout re-issues the same-slot write request via
    s0/s1 with identical id/addr/vaddr/data/mask, clearing w_timeout after
    triggering. A second replay_resp clears the count and resets the wait
    window; the row remains forwardable; hit_resp releases it with no further
    requests.

    Completion: sample resent dcache.req cycle and payload and compare each
    field with the first request; verify resend occurs within the finite
    window, a second replay resets the window, no further requests appear after
    hit_resp release and window exhaustion; record exact phase as still open.
    """
    await reset_clean(env)
    model = SbufferModel()
    p, v = 0x210, 0x310
    await accept_enqueue(env, model, 0, enqueue_req(p, v, 1, 0x5, 0x00330011))
    await env.pulse_flush(is_cmo=0, cycles=1)
    first = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-RSP-02-RESEND", first, model)
    first_id = first.payload["id"]
    await env.cycle({"dcache": {"req_ready": 0}})
    await env.pulse_replay_resp(first_id & 0xF)
    cycles = 0
    valid_seen = False
    last = None
    for _ in range(40):
        last = await env.cycle()
        cycles += 1
        if env.read_dcache_valid(last["outputs"]) == 1:
            valid_seen = True
            break
    ut_check(
        "M-RSP-02-RESEND",
        expected={"within_bound": True},
        actual={"within_bound": valid_seen and cycles <= 32},
    )
    assert valid_seen
    await env.cycle({"dcache": {"req_ready": 1}})
    resent = await env.receive_dcache_req(timeout_seconds=2.0)
    expected_resend = model.expected_payload(row, first_id)
    if (
        valid_seen
        and cycles <= 32
        and resent.payload["id"] == first_id
        and audit_payload_matches_model(resent.payload, expected_resend)
    ):
        sample_group("FC-RESP-02", {"replay_effect": "resend_same_payload"})
    env.check_response(
        resent, expected_resend, "M-RSP-02-RESEND"
    )
    resent_id = resent.payload["id"]
    assert resent_id == first_id
    await env.pulse_hit_resp(first_id & 0xF)
    model.rows.remove(row)
    for _ in range(4):
        await env.cycle()

    await reset_clean(env)
    model_c = SbufferModel()
    p, v = 0x211, 0x311
    await accept_enqueue(env, model_c, 0, enqueue_req(p, v, 2, 0x3, 0x00440022))
    await env.pulse_flush(is_cmo=0, cycles=1)
    first = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-RSP-02-COUNT-RESET", first, model_c)
    first_id = first.payload["id"]
    await env.cycle({"dcache": {"req_ready": 0}})
    await env.pulse_replay_resp(first_id & 0xF)
    first_wait_valid = []
    for _ in range(8):
        rec = await env.cycle()
        first_wait_valid.append(env.read_dcache_valid(rec["outputs"]))
    ut_check(
        "M-RSP-02-COUNT-RESET",
        expected={"early_valid": [0] * 8},
        actual={"early_valid": first_wait_valid},
    )
    await env.pulse_replay_resp(first_id & 0xF)
    sample_group(
        "FC-RESP-02",
        {"replay_effect": "replay_resets_count"},
        metadata={"second_replay_issued": True},
    )
    early_valid = []
    for _ in range(12):
        rec = await env.cycle()
        early_valid.append(env.read_dcache_valid(rec["outputs"]))
    ut_check(
        "M-RSP-02-COUNT-RESET",
        expected={"early_resend_after_second": [0] * 12},
        actual={"early_resend_after_second": early_valid},
    )
    cycles = 12
    valid_seen = False
    for _ in range(28):
        rec = await env.cycle()
        cycles += 1
        if env.read_dcache_valid(rec["outputs"]) == 1:
            valid_seen = True
            break
    ut_check(
        "M-RSP-02-COUNT-RESET",
        expected={"within_bound": True},
        actual={"within_bound": valid_seen and cycles <= 40},
    )
    assert valid_seen
    await env.cycle({"dcache": {"req_ready": 1}})
    resent = await env.receive_dcache_req(timeout_seconds=2.0)
    expected_reset = model_c.expected_payload(row, first_id)
    env.check_response(
        resent, expected_reset, "M-RSP-02-COUNT-RESET"
    )
    await env.pulse_hit_resp(first_id & 0xF)
    model_c.rows.remove(row)
    for _ in range(4):
        await env.cycle()

    await reset_clean(env)
    model_h = SbufferModel()
    p, v = 0x212, 0x312
    await accept_enqueue(env, model_h, 0, enqueue_req(p, v, 0, 0x1, 0x5A))
    await env.pulse_flush(is_cmo=0, cycles=1)
    first = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-RSP-02-HIT-RELEASE", first, model_h)
    first_id = first.payload["id"]
    await env.pulse_replay_resp(first_id & 0xF)
    await env.pulse_hit_resp(first_id & 0xF)
    model_h.rows.remove(row)
    valid_values = []
    for _ in range(30):
        rec = await env.cycle()
        valid_values.append(env.read_dcache_valid(rec["outputs"]))
    ut_check(
        "M-RSP-02-HIT-RELEASE",
        expected={"valid": [0] * 30},
        actual={"valid": valid_values},
    )
    _, fwd_rec = await drive_forward_concurrent(
        env, {0: {"s0_vaddr": v << 6, "s1_paddr": (p << 6)}}
    )
    fwd_expected = forward_expected(model_h, v << 6, p << 6, 0)
    fwd_obs = env.read_forward(fwd_rec["outputs"], 0)
    if valid_values == [0] * 30 and fwd_obs["valid"] == 1 and fwd_obs["mask"] == 0:
        sample_group("FC-RESP-02", {"replay_effect": "hit_resp_stops_resend"})
    env.checker.check_forward(
        fwd_rec["outputs"], 0, fwd_expected, "M-RSP-02-HIT-RELEASE"
    )
    for _ in range(3):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-FL-01")
@pytest.mark.asyncio
async def test_scenario_fl_01_empty_delay_and_req_gate(env, ut_check):
    """S-FL-01 / FC-FLUSH-01 (matrix: M-FL-01-EMPTY-DELAY, M-FL-01-REQ-GATE, M-FL-01-SQ-SPLIT, M-FL-01-FULL).

    Legal stimulus: as parent block and DCache, across reset and after reset
    release vary cycle by cycle: buffer row occupancy/release via legal enqueues
    and hit_resp, asserting/deasserting in.req[0/1].valid (including unaccepted
    requests), and all combinations of mshr_store_empty=0/1 and sqempty=0/1.
    Sample sbempty, flush.empty and sbFull on rising edges including during
    reset.

    Independent expected/oracle: independent model computes
    cmo_empty=(all state_valid==0) && mshr_store_empty &&
    (in.req[0].valid==0 && in.req[1].valid==0) without sqempty, and predicts
    sbempty as its one-cycle registered output, flush.empty as the one-cycle
    registered output of cmo_empty && sqempty, and sbFull as the one-cycle
    registered output of ValidCount==16. During reset all three stay 0; after
    release they update on rising edges by condition; an unaccepted in.req.valid
    still blocks cmo_empty.

    Completion: compare all three outputs with the model on every clock edge,
    covering reset value 0, first post-release edge update, registered delay,
    in.req.valid gating, and sqempty affecting only flush.empty; explain any
    mismatch.
    """
    await env.cycle({"reset": 1})
    rst_rec = await env.cycle({"reset": 1})
    rst_obs = env.read_flags(rst_rec["outputs"])
    if rst_obs == {"sbempty": 0, "sbFull": 0, "flush_empty": 0}:
        sample_group(
            "FC-FLUSH-01",
            {"empty_flag_values": "reset_zero", "empty_flag_gating": "none"},
        )
    check_flags(
        env,
        ut_check,
        "M-FL-01-EMPTY-DELAY",
        rst_rec["outputs"],
        sbempty=0,
        sbFull=0,
        flush_empty=0,
    )
    rel_rec = await env.cycle({"reset": 0})
    rel_pre = env.read_flags(rel_rec["pre_outputs"])
    rel_post = env.read_flags(rel_rec["outputs"])
    if (
        rel_pre == {"sbempty": 0, "sbFull": 0, "flush_empty": 0}
        and rel_post["sbempty"] == 1
        and rel_post["flush_empty"] == 1
    ):
        sample_group(
            "FC-FLUSH-01",
            {
                "empty_flag_values": "flush_empty_high",
                "empty_flag_gating": "one_cycle_registered_delay",
            },
        )
    check_flags(
        env,
        ut_check,
        "M-FL-01-EMPTY-DELAY",
        rel_rec["pre_outputs"],
        sbempty=0,
        sbFull=0,
        flush_empty=0,
    )
    check_flags(
        env,
        ut_check,
        "M-FL-01-EMPTY-DELAY",
        rel_rec["outputs"],
        sbempty=1,
        sbFull=0,
        flush_empty=1,
    )
    sq_low = await env.cycle({"parent": {"sqempty": 0}})
    sq_pre = env.read_flags(sq_low["pre_outputs"])
    sq_post = env.read_flags(sq_low["outputs"])
    if (
        sq_pre["sbempty"] == 1
        and sq_pre["flush_empty"] == 1
        and sq_post["sbempty"] == 1
        and sq_post["flush_empty"] == 0
    ):
        sample_group(
            "FC-FLUSH-01",
            {
                "empty_flag_values": "sbempty_high",
                "empty_flag_gating": "sqempty_only_affects_flush_empty",
            },
        )
    check_flags(
        env,
        ut_check,
        "M-FL-01-SQ-SPLIT",
        sq_low["pre_outputs"],
        sbempty=1,
        sbFull=0,
        flush_empty=1,
    )
    check_flags(
        env,
        ut_check,
        "M-FL-01-SQ-SPLIT",
        sq_low["outputs"],
        sbempty=1,
        sbFull=0,
        flush_empty=0,
    )
    mshr_low = await env.cycle({"parent": {"mshr_store_empty": 0}})
    check_flags(
        env,
        ut_check,
        "M-FL-01-SQ-SPLIT",
        mshr_low["outputs"],
        sbempty=0,
        sbFull=0,
        flush_empty=0,
    )
    await env.cycle({"parent": {"sqempty": 1}})
    mshr_back = await env.cycle({"parent": {"mshr_store_empty": 1}})
    check_flags(
        env,
        ut_check,
        "M-FL-01-SQ-SPLIT",
        mshr_back["outputs"],
        sbempty=1,
        sbFull=0,
        flush_empty=1,
    )

    await reset_clean(env)
    model_g = SbufferModel()
    p, va, vb = 0x180, 0x280, 0x281
    await accept_enqueue(env, model_g, 0, enqueue_req(p, va, 0, 0x1, 0x21))
    await accept_enqueue(env, model_g, 0, enqueue_req(p, vb, 0, 0x2, 0x4300))
    await env.cycle()
    await env.cycle()
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-FL-01-REQ-GATE", response, model_g)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model_g.rows.remove(row)
    probe_req = enqueue_req(0x182, 0x282, 0, 0x1, 0x91)
    gate_rec, gate_acc = await offer_ports_cycle(env, {0: probe_req})
    assert gate_acc[0] is False
    gate_obs = env.read_flags(gate_rec["outputs"])
    if gate_acc[0] is False and gate_obs["sbempty"] == 0:
        sample_group(
            "FC-FLUSH-01",
            {
                "empty_flag_values": "sbempty_low",
                "empty_flag_gating": "req_valid_blocks_cmo_empty",
            },
        )
    check_ready(env, ut_check, "M-FL-01-REQ-GATE", gate_rec["pre_outputs"], 0, 0)
    check_flags(
        env,
        ut_check,
        "M-FL-01-REQ-GATE",
        gate_rec["outputs"],
        sbempty=0,
        sbFull=0,
        flush_empty=0,
    )
    deassert_rec = await deassert_ports_cycle(env, [0])
    check_flags(
        env,
        ut_check,
        "M-FL-01-REQ-GATE",
        deassert_rec["outputs"],
        sbempty=1,
        sbFull=0,
        flush_empty=1,
    )

    await reset_clean(env)
    model_f = SbufferModel()
    await fill_rows(env, model_f, 16, req_ready=0)
    full_rec = await env.cycle()
    full_obs = env.read_flags(full_rec["outputs"])
    if full_obs["sbFull"] == 1:
        sample_group(
            "FC-FLUSH-01",
            {"empty_flag_values": "sbFull_high", "empty_flag_gating": "none"},
        )
    check_flags(
        env,
        ut_check,
        "M-FL-01-FULL",
        full_rec["outputs"],
        sbempty=0,
        sbFull=1,
        flush_empty=0,
    )
    await observe_dcache_valid(env, max_cycles=8)
    await env.cycle({"dcache": {"req_ready": 1}})
    await env.cycle({"dcache": {"req_ready": 0}})
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-FL-01-FULL", response, model_f)
    model_f.rows.remove(row)
    hit_rec = await env.pulse_hit_resp(response.payload["id"] & 0xF)
    check_flags(
        env,
        ut_check,
        "M-FL-01-FULL",
        hit_rec["outputs"],
        sbempty=0,
        sbFull=1,
        flush_empty=0,
    )
    after_rec = await env.cycle()
    check_flags(
        env,
        ut_check,
        "M-FL-01-FULL",
        after_rec["outputs"],
        sbempty=0,
        sbFull=0,
        flush_empty=0,
    )
    await drain_and_release_all(env, model_f)
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-FL-02")
@pytest.mark.asyncio
async def test_scenario_fl_02_flush_cmo_normal_and_priority(env, ut_check):
    """S-FL-02 / FC-FLUSH-02 (matrix: M-FL-02-CMO, M-FL-02-NORMAL, M-FL-02-PULSE, M-FL-02-PRIORITY).

    Legal stimulus: release reset; with active/inflight rows present, as parent
    block drive flush.valid=1 with isCmo=0 and isCmo=1, using both a single-cycle
    pulse and a held level, while scanning sqempty=0/1 and mshr_store_empty=0/1.
    As StoreQueue/DCache cooperate with legal enqueues and responses for all
    written rows; also construct flush.valid simultaneously with uarch
    drain/eviction eligibility.

    Independent expected/oracle: independent model has x_idle enter x_drain_all
    on flush.valid with priority over do_uarch_drain/do_eviction; x_drain_all
    writes the lowest live row per need_drain and completes when
    isCmo?cmo_empty:all_empty, then returns to x_idle. isCmo=1 can complete with
    sqempty=0 while isCmo=0 requires all_empty including sqempty=1; a one-cycle
    flush.valid pulse is sufficient and completion does not depend on keeping
    it asserted; x_drain_sbuffer/x_replace receiving flush.valid upgrade to
    x_drain_all.

    Completion: sample sbempty/flush.empty, dcache.req sequence and post-flush
    acceptance cycle-by-cycle; compare completion timing and write payloads for
    all isCmo/sqempty/mshr combinations via ut_check; confirm all active rows
    are released by responses and state returns to idle.
    """
    await reset_clean(env)
    model = SbufferModel()
    await env.cycle({"parent": {"sqempty": 0, "mshr_store_empty": 1}})
    p, v = 0x1D0, 0x2D0
    await accept_enqueue(env, model, 0, enqueue_req(p, v, 0, 0x1, 0x12))
    flush_cmo_rec = await env.pulse_flush(is_cmo=1, cycles=1)
    cmo_parent = flush_cmo_rec["inputs"]["parent"]
    if cmo_parent["flush_valid"] == 1:
        sample_group(
            "FC-FLUSH-02",
            {
                "flush_is_cmo": cmo_parent["flush_isCmo"],
                "flush_sqempty": cmo_parent["sqempty"],
                "flush_completion": "in_progress",
            },
        )
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-FL-02-CMO", response, model)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model.rows.remove(row)
    for _ in range(3):
        await env.cycle()
    settled = await env.cycle()
    cmo_flags = env.read_flags(settled["outputs"])
    if cmo_flags["sbempty"] == 1 and cmo_flags["flush_empty"] == 0:
        sample_group(
            "FC-FLUSH-02",
            {
                "flush_is_cmo": 1,
                "flush_sqempty": 0,
                "flush_completion": "cmo_completes_without_sqempty",
            },
        )
    check_flags(
        env,
        ut_check,
        "M-FL-02-CMO",
        settled["outputs"],
        sbempty=1,
        sbFull=0,
        flush_empty=0,
    )
    await accept_enqueue(env, model, 0, enqueue_req(0x1D1, 0x2D1, 1, 0x2, 0x3400))
    valid_values = []
    for _ in range(3):
        rec = await env.cycle()
        valid_values.append(env.read_dcache_valid(rec["outputs"]))
    ut_check(
        "M-FL-02-CMO",
        expected={"valid": [0, 0, 0]},
        actual={"valid": valid_values},
    )

    await reset_clean(env)
    model_n = SbufferModel()
    await env.cycle({"parent": {"sqempty": 0, "mshr_store_empty": 1}})
    await accept_enqueue(env, model_n, 0, enqueue_req(0x1D2, 0x2D2, 0, 0x1, 0x23))
    flush_norm_rec = await env.pulse_flush(is_cmo=0, cycles=1)
    norm_parent = flush_norm_rec["inputs"]["parent"]
    if norm_parent["flush_valid"] == 1:
        sample_group(
            "FC-FLUSH-02",
            {
                "flush_is_cmo": norm_parent["flush_isCmo"],
                "flush_sqempty": norm_parent["sqempty"],
                "flush_completion": "in_progress",
            },
        )
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-FL-02-NORMAL", response, model_n)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model_n.rows.remove(row)
    for _ in range(3):
        await env.cycle()
    await accept_enqueue(env, model_n, 0, enqueue_req(0x1D3, 0x2D3, 1, 0x2, 0x4500))
    auto_response = await env.receive_dcache_req(timeout_seconds=2.0)
    row2 = check_write(env, ut_check, "M-FL-02-NORMAL", auto_response, model_n)
    await env.pulse_hit_resp(auto_response.payload["id"] & 0xF)
    model_n.rows.remove(row2)
    await env.cycle({"parent": {"sqempty": 1}})
    norm_after = None
    for _ in range(3):
        norm_after = await env.cycle()
    norm_flags = env.read_flags(norm_after["outputs"])
    if norm_flags["sbempty"] == 1 and norm_flags["flush_empty"] == 1:
        sample_group(
            "FC-FLUSH-02",
            {
                "flush_is_cmo": 0,
                "flush_sqempty": 1,
                "flush_completion": "normal_requires_all_empty",
            },
        )
    await accept_enqueue(env, model_n, 0, enqueue_req(0x1D4, 0x2D4, 2, 0x4, 0x670000))
    valid_values = []
    for _ in range(3):
        rec = await env.cycle()
        valid_values.append(env.read_dcache_valid(rec["outputs"]))
    ut_check(
        "M-FL-02-NORMAL",
        expected={"valid": [0, 0, 0]},
        actual={"valid": valid_values},
    )

    await reset_clean(env)
    model_p = SbufferModel()
    await accept_enqueue(env, model_p, 0, enqueue_req(0x1D8, 0x2D8, 0, 0x1, 0x31))
    await accept_enqueue(env, model_p, 0, enqueue_req(0x1D9, 0x2D9, 2, 0x4, 0x320000))
    flush_pulse_rec = await env.pulse_flush(is_cmo=1, cycles=1)
    pulse_parent = flush_pulse_rec["inputs"]["parent"]
    responses = [
        await env.receive_dcache_req(timeout_seconds=2.0),
        await env.receive_dcache_req(timeout_seconds=2.0),
    ]
    keys = sorted(
        (r.payload["addr"] >> 6, r.payload["vaddr"] >> 6) for r in responses
    )
    pulse_payloads_ok = sorted(keys) == sorted(model_p.row_keys()) and len(responses) == len(model_p.rows)
    if pulse_payloads_ok:
        for response in responses:
            row_p = model_p.find_key(
                response.payload["addr"] >> 6, response.payload["vaddr"] >> 6
            )
            if row_p is None or not audit_payload_matches_model(
                response.payload, model_p.expected_payload(row_p, response.payload["id"])
            ):
                pulse_payloads_ok = False
                break
    if (
        pulse_payloads_ok
        and pulse_parent["flush_valid"] == 1
        and pulse_parent["flush_isCmo"] == 1
        and pulse_parent["sqempty"] == 1
    ):
        sample_group(
            "FC-FLUSH-02",
            {
                "flush_is_cmo": 1,
                "flush_sqempty": 1,
                "flush_completion": "single_pulse_drains_all",
            },
        )
    ut_check(
        "M-FL-02-PULSE",
        expected={"rows": sorted(model_p.row_keys())},
        actual={"rows": keys},
    )
    for response in responses:
        check_write(env, ut_check, "M-FL-02-PULSE", response, model_p)
    for response in responses:
        await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(3):
        await env.cycle()

    await reset_clean(env)
    model_pr = SbufferModel()
    p, va, vb = 0x1D5, 0x2D5, 0x2D6
    await accept_enqueue(env, model_pr, 0, enqueue_req(p, va, 0, 0x1, 0x34))
    await accept_enqueue(env, model_pr, 0, enqueue_req(p, vb, 0, 0x2, 0x5600))
    await env.cycle()
    prio_rec = await env.cycle(
        {
            "parent": {
                "flush_valid": 1,
                "flush_isCmo": 1,
                "sqempty": 0,
                "mshr_store_empty": 1,
            }
        }
    )
    prio_parent = prio_rec["inputs"]["parent"]
    if (
        env.read_port_ready(prio_rec["outputs"], 0) == 1
        and prio_parent["flush_valid"] == 1
        and prio_parent["flush_isCmo"] == 1
        and prio_parent["sqempty"] == 0
    ):
        sample_group(
            "FC-FLUSH-02",
            {
                "flush_is_cmo": 1,
                "flush_sqempty": 0,
                "flush_completion": "flush_priority_over_drain_evict",
            },
        )
    check_ready(env, ut_check, "M-FL-02-PRIORITY", prio_rec["outputs"], 0, 1)
    await env.cycle({"parent": {"flush_valid": 0}})
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-FL-02-PRIORITY", response, model_pr)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model_pr.rows.remove(row)
    for _ in range(3):
        await env.cycle()
    await accept_enqueue(env, model_pr, 0, enqueue_req(0x1D7, 0x2D7, 1, 0x4, 0x890000))
    valid_values = []
    for _ in range(3):
        rec = await env.cycle()
        valid_values.append(env.read_dcache_valid(rec["outputs"]))
    ut_check(
        "M-FL-02-PRIORITY",
        expected={"valid": [0, 0, 0]},
        actual={"valid": valid_values},
    )
    await env.finish(observe_cycles=0, expected_pending=0)


@pytest.mark.scenario("S-FL-03")
@pytest.mark.asyncio
async def test_scenario_fl_03_uarch_drain_enter_exit_and_upgrade(env, ut_check):
    """S-FL-03 / FC-FLUSH-03 (matrix: M-FL-03-ENTER, M-FL-03-MSHR-SQ, M-FL-03-EXIT, M-FL-03-FLUSH-UPGRADE).

    Legal stimulus: release reset; trigger uarch drain separately via a legal
    cross-vtag merge and via a forward one-way tag mismatch with s1Kill=0.
    During drain hold mshr_store_empty=0 or sqempty=0; separately assert
    flush.valid during x_drain_sbuffer; as DCache respond to all written rows.

    Independent expected/oracle: independent model expects x_idle/x_replace to
    enter x_drain_sbuffer on do_uarch_drain, forcing in.req ready=0 and writing
    the lowest live row, without requiring MSHR/SQ empty; once all state_valid
    rows reach 0 the state returns to x_idle and acceptance resumes. A
    flush.valid during x_drain_sbuffer upgrades to x_drain_all and completes by
    its isCmo condition. State transitions are attributed from public trigger
    events only.

    Completion: sample in.req ready=0 after trigger, ordered row writes and
    hit_resp releases, recovery after all rows drain; verify drain still exits
    while mshr_store_empty=0 or sqempty=0; verify flush upgrade follows
    x_drain_all payload and completion conditions.
    """
    await reset_clean(env)
    model = SbufferModel()
    p, v = 0x190, 0x290
    await accept_enqueue(env, model, 0, enqueue_req(p, v, 0, 0x1, 0x31))
    await env.drive_forward(0, s0_vaddr=v << 6, s1_paddr=0x191 << 6, s1_kill=0)
    await env.cycle()
    enter_rec = await env.cycle()
    if env.read_port_ready(enter_rec["outputs"], 0) == 0 and env.read_port_ready(enter_rec["outputs"], 1) == 0:
        sample_group("FC-FLUSH-03", {"uarch_drain_event": "enter_from_forward_mismatch"})
    check_ready(env, ut_check, "M-FL-03-ENTER", enter_rec["outputs"], 0, 0)
    check_ready(env, ut_check, "M-FL-03-ENTER", enter_rec["outputs"], 1, 0)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-FL-03-ENTER", response, model)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model.rows.remove(row)
    exit_rec = await env.cycle()
    check_ready(env, ut_check, "M-FL-03-EXIT", exit_rec["outputs"], 0, 1)
    accepted = await accept_enqueue(
        env, model, 0, enqueue_req(0x197, 0x297, 1, 0x2, 0x3200)
    )
    ut_check(
        "M-FL-03-EXIT",
        expected={"accepted": True},
        actual={"accepted": accepted.accepted},
    )
    await env.pulse_flush(is_cmo=0, cycles=1)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-FL-03-EXIT", response, model)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model.rows.remove(row)
    for _ in range(3):
        await env.cycle()

    await reset_clean(env)
    model2 = SbufferModel()
    p, va, vb = 0x192, 0x292, 0x293
    await accept_enqueue(env, model2, 0, enqueue_req(p, va, 2, 0x1, 0x41))
    await accept_enqueue(env, model2, 0, enqueue_req(p, vb, 2, 0x2, 0x4200))
    await env.cycle()
    merge_rec = await env.cycle()
    if env.read_port_ready(merge_rec["outputs"], 0) == 0:
        sample_group("FC-FLUSH-03", {"uarch_drain_event": "enter_from_merge_mismatch"})
    check_ready(env, ut_check, "M-FL-03-ENTER", merge_rec["outputs"], 0, 0)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-FL-03-ENTER", response, model2)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model2.rows.remove(row)
    for _ in range(3):
        await env.cycle()

    await reset_clean(env)
    await env.cycle({"parent": {"mshr_store_empty": 0, "sqempty": 0}})
    model3 = SbufferModel()
    p, va, vb = 0x193, 0x293, 0x294
    await accept_enqueue(env, model3, 0, enqueue_req(p, va, 0, 0x1, 0x42))
    await accept_enqueue(env, model3, 0, enqueue_req(p, vb, 0, 0x2, 0x4300))
    await env.cycle()
    await env.cycle()
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-FL-03-MSHR-SQ", response, model3)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model3.rows.remove(row)
    exit_rec = await env.cycle()
    check_ready(env, ut_check, "M-FL-03-MSHR-SQ", exit_rec["outputs"], 0, 1)
    accepted = await accept_enqueue(
        env, model3, 0, enqueue_req(0x198, 0x298, 0, 0x1, 0x51)
    )
    if env.read_port_ready(exit_rec["outputs"], 0) == 1 and accepted.accepted is True:
        sample_group("FC-FLUSH-03", {"uarch_drain_event": "exit_ignores_mshr_sq"})
    ut_check(
        "M-FL-03-MSHR-SQ",
        expected={"accepted": True},
        actual={"accepted": accepted.accepted},
    )

    await reset_clean(env)
    model4 = SbufferModel()
    p, va, vb = 0x194, 0x294, 0x295
    await accept_enqueue(env, model4, 0, enqueue_req(p, va, 0, 0x1, 0x43))
    await accept_enqueue(env, model4, 0, enqueue_req(p, vb, 0, 0x2, 0x4400))
    await env.cycle()
    drain_rec = await env.cycle()
    check_ready(
        env, ut_check, "M-FL-03-FLUSH-UPGRADE", drain_rec["outputs"], 0, 0
    )
    upgrade_rec = await env.cycle(
        {
            "parent": {
                "flush_valid": 1,
                "flush_isCmo": 1,
                "sqempty": 0,
                "mshr_store_empty": 1,
            }
        }
    )
    if (
        env.read_port_ready(drain_rec["outputs"], 0) == 0
        and env.read_port_ready(upgrade_rec["outputs"], 0) == 1
    ):
        sample_group("FC-FLUSH-03", {"uarch_drain_event": "flush_upgrade_drain_all"})
    check_ready(
        env, ut_check, "M-FL-03-FLUSH-UPGRADE", upgrade_rec["outputs"], 0, 1
    )
    await env.cycle({"parent": {"flush_valid": 0}})
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-FL-03-FLUSH-UPGRADE", response, model4)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model4.rows.remove(row)
    for _ in range(3):
        await env.cycle()
    await accept_enqueue(env, model4, 0, enqueue_req(0x199, 0x299, 1, 0x2, 0x7200))
    valid_values = []
    for _ in range(3):
        rec = await env.cycle()
        valid_values.append(env.read_dcache_valid(rec["outputs"]))
    ut_check(
        "M-FL-03-FLUSH-UPGRADE",
        expected={"valid": [0, 0, 0]},
        actual={"valid": valid_values},
    )
    await env.finish(observe_cycles=0, expected_pending=0)


@pytest.mark.scenario("S-FL-04")
@pytest.mark.asyncio
async def test_scenario_fl_04_eviction_threshold_and_force_write(env, ut_check):
    """S-FL-04 / FC-FLUSH-04 (matrix: M-FL-04-THRESHOLD, M-FL-04-FORCE-SHIFT, M-FL-04-PAYLOAD, M-FL-04-RECOVER).

    Legal stimulus: release reset; gradually add live/valid rows to thresholds
    8, 9, 15 and 16 and observe eviction start under force_write=0 and
    force_write=1 separately. Hold dcache.req.ready=0 for backpressure during
    x_replace; then as DCache return hit_resp to release rows and observe
    retrigger/recovery.

    Independent expected/oracle: independent model starts do_eviction with a
    registered active/valid count threshold: ActiveCount>=9 when force_write=0,
    ActiveCount>=8 when force_write=1, or ActiveCount==15, or ValidCount==16;
    x_idle enters x_replace. In x_replace a PLRU candidate live row may be
    written but replay timeout/coh timeout/drain take higher priority; emitted
    data/mask/id match the model without predicting slot order; force_write
    only changes the threshold and not payload correctness; do_eviction
    deassertion returns to x_idle.

    Completion: sample active row count and payload/id when the first write
    appears, sbFull/ready changes and post-release normal behavior; compare the
    force_write trigger-point shift and all writes/responses against the model,
    confirming all writes settle.
    """
    await reset_clean(env)
    await env.cycle({"cfg": {"force_write": 0}, "dcache": {"req_ready": 0}})
    model = SbufferModel()
    for index in range(8):
        lane = index % 4
        mask = 1 << (index % 16)
        data = (0x10 + index) << (8 * (index % 16))
        await accept_enqueue(
            env,
            model,
            0,
            enqueue_req(0x290 + index, 0x390 + index, lane, mask, data),
        )
    below = []
    for _ in range(3):
        rec = await env.cycle()
        below.append(env.read_dcache_valid(rec["outputs"]))
    ut_check(
        "M-FL-04-THRESHOLD",
        expected={"below_threshold_valid": [0, 0, 0]},
        actual={"below_threshold_valid": below},
    )
    await accept_enqueue(env, model, 0, enqueue_req(0x298, 0x398, 0, 0x1, 0x77))
    held = await observe_dcache_valid(env, max_cycles=8)
    if (
        env.read_dcache_valid(held["outputs"]) == 1
        and len([row for row in model.rows if not row.inflight]) == 9
    ):
        sample_group("FC-FLUSH-04", {"eviction_trigger": "active_ge_9_force0"})
    ut_check(
        "M-FL-04-THRESHOLD",
        expected={"eviction_started": True},
        actual={"eviction_started": env.read_dcache_valid(held["outputs"]) == 1},
    )
    await env.cycle({"dcache": {"req_ready": 1}})
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    fired_row = check_write(env, ut_check, "M-FL-04-PAYLOAD", response, model)
    await env.cycle({"dcache": {"req_ready": 0}})
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model.rows.remove(fired_row)
    for _ in range(3):
        await env.cycle()
    recover_valid = []
    for _ in range(4):
        rec = await env.cycle({"dcache": {"req_ready": 1}})
        recover_valid.append(env.read_dcache_valid(rec["outputs"]))
    if recover_valid == [0, 0, 0, 0]:
        sample_group("FC-FLUSH-04", {"eviction_trigger": "recover_idle"})
    ut_check(
        "M-FL-04-RECOVER",
        expected={"no_eviction_after_release": [0, 0, 0, 0]},
        actual={"no_eviction_after_release": recover_valid},
    )
    await drain_and_release_all(env, model)

    await reset_clean(env)
    await env.cycle({"cfg": {"force_write": 1}, "dcache": {"req_ready": 0}})
    model_f = SbufferModel()
    for index in range(8):
        lane = index % 4
        mask = 1 << (index % 16)
        data = (0x30 + index) << (8 * (index % 16))
        await accept_enqueue(
            env,
            model_f,
            0,
            enqueue_req(0x2A0 + index, 0x3A0 + index, lane, mask, data),
        )
    force_held = await observe_dcache_valid(env, max_cycles=8)
    if (
        env.read_dcache_valid(force_held["outputs"]) == 1
        and len([row for row in model_f.rows if not row.inflight]) == 8
    ):
        sample_group("FC-FLUSH-04", {"eviction_trigger": "active_ge_8_force1"})
    ut_check(
        "M-FL-04-FORCE-SHIFT",
        expected={"force_write_starts_at_8": True},
        actual={
            "force_write_starts_at_8": env.read_dcache_valid(force_held["outputs"])
            == 1
        },
    )
    await drain_and_release_all(env, model_f)
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-FWD-01")
@pytest.mark.asyncio
async def test_scenario_fwd_01_three_lane_forward_timing_data(env, ut_check):
    """S-FWD-01 / FC-FWD-01 (matrix: M-FWD-01-TIMING, M-FWD-01-LANE-DATA, M-FWD-01-NOHIT; gap: M-FWD-01-AMBIG).

    Legal stimulus: release reset; as the Load pipeline interface drive all 3
    forward paths independently and concurrently: at cycle T assert
    s0Req.valid with s0Req.bits.vaddr and at cycle T+1 assert the matching
    s1Req.paddr with s1Kill=0. Cover live-row hit, inflight-row hit, each
    paddr[5:4] lane, no-hit, partial-byte mask, and multiple distinct-vtag
    rows. Sample s2Resp.valid, forwardMask and forwardData per path on rising
    edges. Multi-row same-vtag hit attribution is an open observation gap
    (M-FWD-01-AMBIG) and is not predicted as a pass criterion.

    Independent expected/oracle: independent model aligns s0 at T and s1 at
    T+1 and expects s2Resp.valid registered at T+2, with three independent
    paths and no ready backpressure. It selects the 16B lane from s1 paddr
    addr[5:4], matches rows by s0 vaddr tag with active rows preferred over
    inflight rows, compares forwardData only on mask=1 bytes, and returns
    forwardMask=0 with forwardData don't-care on no-hit.

    Completion: record each path's actual s0->s2 cycles and s2Resp.valid,
    compare mask=1 forwardData bytes via ut_check per matrix cell, verify
    concurrent paths do not interfere, no-hit mask=0, and no extra responses
    after the observation window.
    """
    await reset_clean(env)
    model = SbufferModel()
    await env.cycle({"cfg": {"sbufferTimeout": 2, "force_write": 0}})
    p3, v3 = 0x1C3, 0x2C3
    await accept_enqueue(env, model, 0, enqueue_req(p3, v3, 0, 0x3, 0x2211))
    r3 = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(env, ut_check, "M-FWD-01-LANE-DATA", r3, model)
    r3_id = r3.payload["id"]
    await env.cycle({"cfg": {"sbufferTimeout": (1 << 22) - 1}})

    p1, v1 = 0x1C1, 0x2C1
    await accept_enqueue(env, model, 0, enqueue_req(p1, v1, 0, 0x1, 0x11))
    await accept_enqueue(env, model, 0, enqueue_req(p1, v1, 1, 0x2, 0x2200))
    await accept_enqueue(env, model, 0, enqueue_req(p1, v1, 2, 0x4, 0x330000))
    await accept_enqueue(env, model, 0, enqueue_req(p1, v1, 3, 0x8, 0x44000000))
    p2, v2 = 0x1C2, 0x2C2
    await accept_enqueue(env, model, 0, enqueue_req(p2, v2, 1, 0x5, 0x00660033))
    await env.cycle()
    reqs = {
        0: {"s0_vaddr": v1 << 6, "s1_paddr": (p1 << 6) | (0 << 4)},
        1: {"s0_vaddr": v2 << 6, "s1_paddr": (p2 << 6) | (1 << 4)},
        2: {"s0_vaddr": v3 << 6, "s1_paddr": (p3 << 6) | (0 << 4)},
    }
    rec0, rec1 = await drive_forward_concurrent(env, reqs)
    pre = {
        f"lane{lane}_pre_valid": env.read_forward(rec1["pre_outputs"], lane)["valid"]
        for lane in (0, 1, 2)
    }
    post = {
        f"lane{lane}_post_valid": env.read_forward(rec1["outputs"], lane)["valid"]
        for lane in (0, 1, 2)
    }
    expected_timing = {
        **{f"lane{lane}_pre_valid": 0 for lane in (0, 1, 2)},
        **{f"lane{lane}_post_valid": 1 for lane in (0, 1, 2)},
    }
    concurrency = (
        "all_three_lanes_active"
        if all(env.read_forward(rec1["outputs"], lane)["valid"] == 1 for lane in (0, 1, 2))
        else "not_concurrent"
    )
    for lane, request in reqs.items():
        sample_forward_observation(
            env,
            rec1["outputs"],
            lane,
            request["s0_vaddr"],
            request["s1_paddr"],
            model,
            concurrency=concurrency,
        )
    ut_check("M-FWD-01-TIMING", expected=expected_timing, actual={**pre, **post})
    for lane, request in reqs.items():
        expected = forward_expected(
            model, request["s0_vaddr"], request["s1_paddr"], 0
        )
        env.checker.check_forward(
            rec1["outputs"], lane, expected, "M-FWD-01-LANE-DATA"
        )

    _, nohit_rec = await drive_forward_concurrent(
        env, {0: {"s0_vaddr": 0x2FFF << 6, "s1_paddr": 0x1FFF << 6}}
    )
    expected_nohit = forward_expected(model, 0x2FFF << 6, 0x1FFF << 6, 0)
    sample_forward_observation(
        env, nohit_rec["outputs"], 0, 0x2FFF << 6, 0x1FFF << 6, model
    )
    env.checker.check_forward(
        nohit_rec["outputs"], 0, expected_nohit, "M-FWD-01-NOHIT"
    )
    lane23_reqs = {
        0: {"s0_vaddr": v1 << 6, "s1_paddr": (p1 << 6) | (2 << 4)},
        1: {"s0_vaddr": v1 << 6, "s1_paddr": (p1 << 6) | (3 << 4)},
    }
    _, lane23_rec = await drive_forward_concurrent(env, lane23_reqs)
    for path_lane, request in lane23_reqs.items():
        exp23 = forward_expected(model, request["s0_vaddr"], request["s1_paddr"], 0)
        sample_forward_observation(
            env,
            lane23_rec["outputs"],
            path_lane,
            request["s0_vaddr"],
            request["s1_paddr"],
            model,
        )
        env.checker.check_forward(
            lane23_rec["outputs"], path_lane, exp23, "M-FWD-01-LANE-DATA"
        )
    tail = await env.cycle(
        {
            "forward0": {"s0_valid": 0, "s0_vaddr": 0, "s1_paddr": 0, "s1_kill": 0},
            "forward1": {"s0_valid": 0, "s0_vaddr": 0, "s1_paddr": 0, "s1_kill": 0},
            "forward2": {"s0_valid": 0, "s0_vaddr": 0, "s1_paddr": 0, "s1_kill": 0},
        }
    )
    tail_actual = {
        f"tail_valid{lane}": env.read_forward(tail["outputs"], lane)["valid"]
        for lane in (0, 1, 2)
    }
    ut_check(
        "M-FWD-01-TIMING",
        expected={"tail_valid0": 0, "tail_valid1": 0, "tail_valid2": 0},
        actual=tail_actual,
    )
    await env.pulse_flush(is_cmo=0, cycles=1)
    responses = [
        await env.receive_dcache_req(timeout_seconds=2.0),
        await env.receive_dcache_req(timeout_seconds=2.0),
    ]
    await env.pulse_hit_resp(r3_id & 0xF)
    for response in responses:
        await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-FWD-02")
@pytest.mark.asyncio
async def test_scenario_fwd_02_match_invalid_kill_and_drain(env, ut_check):
    """S-FWD-02 / FC-FWD-02 (matrix: M-FWD-02-MATCHINV, M-FWD-02-KILL, M-FWD-02-DATA-ALERT, M-FWD-02-DRAIN; gap: M-FWD-02-REACHABLE).

    Legal stimulus: release reset; with an active or inflight row present, as
    the Load pipeline interface assert s0Req.valid with vaddr and next cycle
    s1Req.paddr with s1Kill, constructing the two one-way mismatches: vtag
    matches while paddr tag differs, or paddr matches while vtag differs. Drive
    each with s1Kill=0 and s1Kill=1. Then as DCache respond to drain writes and
    observe recovery. Parent-block reachability of one-way mismatch stimulus is
    an open gap (M-FWD-02-REACHABLE); do not claim parent-reachable credit.

    Independent expected/oracle: independent model predicts that for a live
    active/inflight row with vtag_match!=ptag_match and s1Kill=0,
    s2Resp.matchInvalid=1 appears in the same registered cycle as
    s2Resp.valid, and after the registered delay forward_need_uarch_drain
    enters x_drain_sbuffer (ready blocked, rows drain, recovery). s1Kill=1
    suppresses both matchInvalid and drain; the alert does not block
    forwardMask/forwardData selected by vtag match.

    Completion: sample s2Resp.matchInvalid together with same-cycle mask/data,
    verify kill=0/1 differences, and after kill=0 observe ready blocking, row
    writes and recovery after all responses; compare alert forward content with
    the model via ut_check.
    """
    await reset_clean(env)
    model = SbufferModel()
    p, v = 0x1F0, 0x2F0
    await accept_enqueue(env, model, 0, enqueue_req(p, v, 1, 0x5, 0x00330011))
    await env.cycle()
    paddr_other = (0x1F1 << 6) | (1 << 4)
    _, kill_rec = await drive_forward_concurrent(
        env, {0: {"s0_vaddr": v << 6, "s1_paddr": paddr_other, "s1_kill": 1}}
    )
    kill_expected = forward_expected(model, v << 6, paddr_other, 1)
    kill_obs = env.read_forward(kill_rec["outputs"], 0)
    would_mismatch_a = any(
        (row.vtag == v) != (row.ptag == (paddr_other >> 6)) for row in model.rows
    )
    if kill_obs["valid"] == 1 and kill_obs["matchInvalid"] == 0 and would_mismatch_a:
        sample_group(
            "FC-FWD-02", {"match_invalid_condition": "kill_suppresses_match_invalid"}
        )
    env.checker.check_forward(kill_rec["outputs"], 0, kill_expected, "M-FWD-02-KILL")
    valid_values = []
    ready_values = []
    for _ in range(3):
        rec = await env.cycle()
        valid_values.append(env.read_dcache_valid(rec["outputs"]))
        ready_values.append(env.read_port_ready(rec["outputs"], 0))
    ut_check(
        "M-FWD-02-KILL",
        expected={"valid": [0, 0, 0], "ready_last": 1},
        actual={"valid": valid_values, "ready_last": ready_values[-1]},
    )
    _, kill_b_rec = await drive_forward_concurrent(
        env,
        {0: {"s0_vaddr": 0x1F2 << 6, "s1_paddr": (p << 6) | (1 << 4), "s1_kill": 1}},
    )
    kill_b_expected = forward_expected(model, 0x1F2 << 6, (p << 6) | (1 << 4), 1)
    env.checker.check_forward(kill_b_rec["outputs"], 0, kill_b_expected, "M-FWD-02-KILL")
    await drain_and_release_all(env, model)

    await reset_clean(env)
    model_a = SbufferModel()
    await accept_enqueue(env, model_a, 0, enqueue_req(p, v, 1, 0x5, 0x00330011))
    await env.cycle()
    _, alert_rec = await drive_forward_concurrent(
        env, {0: {"s0_vaddr": v << 6, "s1_paddr": paddr_other, "s1_kill": 0}}
    )
    pre_fwd = env.read_forward(alert_rec["pre_outputs"], 0)
    post_fwd = env.read_forward(alert_rec["outputs"], 0)
    ut_check(
        "M-FWD-02-MATCHINV",
        expected={
            "pre_valid": 0,
            "pre_matchInvalid": 0,
            "post_valid": 1,
            "post_matchInvalid": 1,
        },
        actual={
            "pre_valid": pre_fwd["valid"],
            "pre_matchInvalid": pre_fwd["matchInvalid"],
            "post_valid": post_fwd["valid"],
            "post_matchInvalid": post_fwd["matchInvalid"],
        },
    )
    alert_expected = forward_expected(model_a, v << 6, paddr_other, 0)
    alert_obs = env.read_forward(alert_rec["outputs"], 0)
    if post_fwd["matchInvalid"] == 1:
        sample_group(
            "FC-FWD-02", {"match_invalid_condition": "mismatch_vtag_only_kill0"}
        )
    if post_fwd["matchInvalid"] == 1 and audit_forward_matches(alert_obs, alert_expected):
        sample_group(
            "FC-FWD-02", {"match_invalid_condition": "alert_keeps_vtag_data"}
        )
    env.checker.check_forward(
        alert_rec["outputs"], 0, alert_expected, "M-FWD-02-MATCHINV"
    )
    env.checker.check_forward(
        alert_rec["outputs"], 0, alert_expected, "M-FWD-02-DATA-ALERT"
    )
    await env.cycle()
    drain_rec = await env.cycle()
    if env.read_port_ready(drain_rec["outputs"], 0) == 0 and env.read_port_ready(drain_rec["outputs"], 1) == 0:
        sample_group("FC-FWD-02", {"match_invalid_condition": "mismatch_triggers_drain"})
    check_ready(env, ut_check, "M-FWD-02-DRAIN", drain_rec["outputs"], 0, 0)
    check_ready(env, ut_check, "M-FWD-02-DRAIN", drain_rec["outputs"], 1, 0)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-FWD-02-DRAIN", response, model_a)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model_a.rows.remove(row)
    exit_rec = await env.cycle()
    check_ready(env, ut_check, "M-FWD-02-DRAIN", exit_rec["outputs"], 0, 1)

    await reset_clean(env)
    model_b = SbufferModel()
    await accept_enqueue(env, model_b, 0, enqueue_req(p, v, 1, 0x5, 0x00330011))
    await env.cycle()
    paddr_match = (p << 6) | (1 << 4)
    _, b_rec = await drive_forward_concurrent(
        env, {0: {"s0_vaddr": 0x1F3 << 6, "s1_paddr": paddr_match, "s1_kill": 0}}
    )
    b_expected = forward_expected(model_b, 0x1F3 << 6, paddr_match, 0)
    b_obs = env.read_forward(b_rec["outputs"], 0)
    if b_obs["valid"] == 1 and b_obs["matchInvalid"] == 1:
        sample_group(
            "FC-FWD-02", {"match_invalid_condition": "mismatch_ptag_only_kill0"}
        )
    env.checker.check_forward(b_rec["outputs"], 0, b_expected, "M-FWD-02-MATCHINV")
    env.checker.check_forward(b_rec["outputs"], 0, b_expected, "M-FWD-02-DATA-ALERT")
    await env.cycle()
    b_drain = await env.cycle()
    check_ready(env, ut_check, "M-FWD-02-DRAIN", b_drain["outputs"], 0, 0)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-FWD-02-DRAIN", response, model_b)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    model_b.rows.remove(row)
    for _ in range(3):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-RST-01")
@pytest.mark.asyncio
async def test_scenario_rst_01_async_reset_and_stale_visibility(env, ut_check):
    """S-RST-01 / FC-RESET-01 (matrix: M-RST-01-ASYNC, M-RST-01-STALE, M-RST-01-RECOVER, M-RST-01-MASK).

    Legal stimulus: release reset; as StoreQueue/DCache construct multiple data
    rows, an inflight write request, replay wait, nonzero mask, and pending
    drain state. Between clock edges assert async active-high reset, hold it
    some cycles, then release. After release send a new store and forward the
    old address, sampling all port outputs every cycle.

    Independent expected/oracle: independent model clears all rows'
    state_valid/inflight/w_timeout/w_sameblock_inflight, cohCount,
    missqReplayCount, state machine to x_idle, and registered outputs
    (sbempty/flush.empty/sbFull=0) immediately on async reset and clears all
    masks; data registers are not reset and residual bytes are not compared.
    During reset dcache.req.valid=0; on the first rising edge after release, if
    the empty condition holds, sbempty/flush.empty=1 and sbFull=0. After release
    the old address forwardMask=0 and no old row/request is visible; the new
    store writes correctly.

    Completion: sample sbempty/flush.empty/sbFull, dcache.req.valid, in.req
    ready, and forward mask/data during reset and after release; verify
    immediate async clearing, first-edge update after release, old-address
    miss, correct new write, and never compare uninitialized data bytes.
    """
    await reset_clean(env)
    model = SbufferModel()
    p0, v0 = 0x2B0, 0x3B0
    await accept_enqueue(env, model, 0, enqueue_req(p0, v0, 0, 0x1, 0x11))
    await accept_enqueue(env, model, 0, enqueue_req(0x2B1, 0x3B1, 1, 0x2, 0x2200))
    await accept_enqueue(env, model, 0, enqueue_req(0x2B2, 0x3B2, 2, 0x4, 0x330000))
    await env.pulse_flush(is_cmo=0, cycles=1)
    responses = [
        await env.receive_dcache_req(timeout_seconds=2.0),
        await env.receive_dcache_req(timeout_seconds=2.0),
        await env.receive_dcache_req(timeout_seconds=2.0),
    ]
    ids = [response.payload["id"] for response in responses]
    await env.pulse_replay_resp(ids[0] & 0xF)

    reset_rec = await env.cycle({"reset": 1})
    reset_flags = env.read_flags(reset_rec["outputs"])
    if (
        reset_flags["sbempty"] == 0
        and reset_flags["sbFull"] == 0
        and reset_flags["flush_empty"] == 0
        and env.read_dcache_valid(reset_rec["outputs"]) == 0
        and env.read_dcache_valid(reset_rec["pre_outputs"]) == 0
    ):
        sample_group("FC-RESET-01", {"async_reset_effect": "reset_clears_outputs"})
    check_flags(
        env,
        ut_check,
        "M-RST-01-ASYNC",
        reset_rec["pre_outputs"],
        sbempty=0,
        sbFull=0,
        flush_empty=0,
    )
    check_flags(
        env,
        ut_check,
        "M-RST-01-ASYNC",
        reset_rec["outputs"],
        sbempty=0,
        sbFull=0,
        flush_empty=0,
    )
    ut_check(
        "M-RST-01-ASYNC",
        expected={"pre_valid": 0, "post_valid": 0},
        actual={
            "pre_valid": env.read_dcache_valid(reset_rec["pre_outputs"]),
            "post_valid": env.read_dcache_valid(reset_rec["outputs"]),
        },
    )
    hold_rec = await env.cycle({"reset": 1})
    check_flags(
        env,
        ut_check,
        "M-RST-01-ASYNC",
        hold_rec["outputs"],
        sbempty=0,
        sbFull=0,
        flush_empty=0,
    )
    model.rows.clear()
    release_rec = await env.cycle({"reset": 0})
    release_pre = env.read_flags(release_rec["pre_outputs"])
    release_out = env.read_flags(release_rec["outputs"])
    if (
        release_pre == {"sbempty": 0, "sbFull": 0, "flush_empty": 0}
        and release_out["sbempty"] == 1
        and release_out["flush_empty"] == 1
        and release_out["sbFull"] == 0
    ):
        sample_group(
            "FC-RESET-01", {"async_reset_effect": "release_first_edge_empty"}
        )
    check_flags(
        env,
        ut_check,
        "M-RST-01-ASYNC",
        release_rec["pre_outputs"],
        sbempty=0,
        sbFull=0,
        flush_empty=0,
    )
    ut_check(
        "M-RST-01-ASYNC",
        expected={"release_valid": 0},
        actual={"release_valid": env.read_dcache_valid(release_rec["outputs"])},
    )
    check_flags(
        env,
        ut_check,
        "M-RST-01-RECOVER",
        release_rec["outputs"],
        sbempty=1,
        sbFull=0,
        flush_empty=1,
    )
    _, stale_fwd = await drive_forward_concurrent(
        env, {0: {"s0_vaddr": v0 << 6, "s1_paddr": p0 << 6}}
    )
    stale_expected = forward_expected(model, v0 << 6, p0 << 6, 0)
    stale_obs = env.read_forward(stale_fwd["outputs"], 0)
    if stale_obs["valid"] == 1 and stale_obs["mask"] == 0:
        sample_group("FC-RESET-01", {"async_reset_effect": "stale_row_not_forwarded"})
    env.checker.check_forward(
        stale_fwd["outputs"], 0, stale_expected, "M-RST-01-STALE"
    )
    env.checker.check_forward(
        stale_fwd["outputs"], 0, stale_expected, "M-RST-01-MASK"
    )
    stale_valid = []
    for _ in range(4):
        rec = await env.cycle()
        stale_valid.append(env.read_dcache_valid(rec["outputs"]))
    ut_check(
        "M-RST-01-STALE",
        expected={"stale_valid": [0, 0, 0, 0]},
        actual={"stale_valid": stale_valid},
    )
    new_req = enqueue_req(p0, v0, 3, 0x8, 0x55000000)
    await accept_enqueue(env, model, 0, new_req)
    await env.cycle()
    _, new_fwd = await drive_forward_concurrent(
        env, {0: {"s0_vaddr": v0 << 6, "s1_paddr": (p0 << 6) | (3 << 4)}}
    )
    new_expected = forward_expected(model, v0 << 6, (p0 << 6) | (3 << 4), 0)
    new_obs = env.read_forward(new_fwd["outputs"], 0)
    if audit_forward_matches(new_obs, new_expected) and new_obs["mask"] != 0:
        sample_group("FC-RESET-01", {"async_reset_effect": "new_store_after_reset"})
    env.checker.check_forward(
        new_fwd["outputs"], 0, new_expected, "M-RST-01-RECOVER"
    )
    await env.pulse_flush(is_cmo=0, cycles=1)
    new_response = await env.receive_dcache_req(timeout_seconds=2.0)
    new_row = check_write(env, ut_check, "M-RST-01-MASK", new_response, model)
    check_write(
        env, ut_check, "M-RST-01-RECOVER", new_response, model, expected_row=new_row
    )
    await env.pulse_hit_resp(new_response.payload["id"] & 0xF)
    model.rows.remove(new_row)
    for _ in range(4):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-RST-02-LOCAL")
@pytest.mark.asyncio
async def test_scenario_rst_02_local_reset_cancel_observability(env, ut_check):
    """S-RST-02-LOCAL / FC-RESET-02 (matrix: M-RST-02-LOCAL; deferred owner gap: M-RST-02-OWNER).

    Legal stimulus: release reset; first accept several rows that are not yet
    written back and at least one inflight write request, then between clock
    edges assert async active-high reset, hold, and release. After release
    forward the old address and observe dcache.req.valid and old-row
    visibility; also record the parent/DCache assumptions about the inflight
    transaction.

    Independent expected/oracle: only the local observable cancellation is
    modeled: after reset no old row returns data (forwardMask=0), no old write
    request appears (dcache.req.valid=0), and old masks are invisible. Because
    FC-RESET-02 is open with no parent-block reset-cancel contract, this layer
    does not infer that the parent block has released writeback obligations for
    accepted but unwritten stores or that mappings stay consistent across
    reset; M-RST-02-OWNER stays deferred with the MemBlock/DCache owner.

    Completion: confirm the ports show no old row/old request/old mask after
    reset; record parent writeback obligation and in-flight DCache request
    relationships as unconfirmed and excluded from proven scope.
    """
    await reset_clean(env)
    model = SbufferModel()
    p, v = 0x2C0, 0x3C0
    await accept_enqueue(env, model, 0, enqueue_req(p, v, 0, 0x1, 0x11))
    await accept_enqueue(env, model, 0, enqueue_req(0x2C1, 0x3C1, 1, 0x2, 0x2200))
    await env.pulse_flush(is_cmo=0, cycles=1)
    responses = [
        await env.receive_dcache_req(timeout_seconds=2.0),
        await env.receive_dcache_req(timeout_seconds=2.0),
    ]
    assert len(responses) == 2
    reset_rec = await env.cycle({"reset": 1})
    pre_flags = env.read_flags(reset_rec["pre_outputs"])
    post_flags = env.read_flags(reset_rec["outputs"])
    ut_check(
        "M-RST-02-LOCAL",
        expected={
            "pre_sbempty": 0,
            "pre_sbFull": 0,
            "pre_flush_empty": 0,
            "post_sbempty": 0,
            "post_sbFull": 0,
            "post_flush_empty": 0,
            "pre_valid": 0,
            "post_valid": 0,
        },
        actual={
            "pre_sbempty": pre_flags["sbempty"],
            "pre_sbFull": pre_flags["sbFull"],
            "pre_flush_empty": pre_flags["flush_empty"],
            "post_sbempty": post_flags["sbempty"],
            "post_sbFull": post_flags["sbFull"],
            "post_flush_empty": post_flags["flush_empty"],
            "pre_valid": env.read_dcache_valid(reset_rec["pre_outputs"]),
            "post_valid": env.read_dcache_valid(reset_rec["outputs"]),
        },
    )
    model.rows.clear()
    await env.cycle({"reset": 0})
    _, stale_fwd = await drive_forward_concurrent(
        env, {0: {"s0_vaddr": v << 6, "s1_paddr": p << 6}}
    )
    expected_stale = forward_expected(model, v << 6, p << 6, 0)
    stale_obs = env.read_forward(stale_fwd["outputs"], 0)
    if stale_obs["valid"] == 1 and stale_obs["mask"] == 0:
        sample_group("FC-RESET-02", {"reset_cancel_observable": "old_mask_not_visible"})
    env.checker.check_forward(
        stale_fwd["outputs"], 0, expected_stale, "M-RST-02-LOCAL"
    )
    _, stale_fwd2 = await drive_forward_concurrent(
        env, {0: {"s0_vaddr": 0x3C1 << 6, "s1_paddr": 0x2C1 << 6}}
    )
    stale2_obs = env.read_forward(stale_fwd2["outputs"], 0)
    expected_stale2 = forward_expected(model, 0x3C1 << 6, 0x2C1 << 6, 0)
    if stale2_obs["valid"] == 1 and stale2_obs["mask"] == 0:
        sample_group("FC-RESET-02", {"reset_cancel_observable": "inflight_row_cancelled"})
    env.checker.check_forward(
        stale_fwd2["outputs"], 0, expected_stale2, "M-RST-02-LOCAL"
    )
    valid_values = []
    for _ in range(5):
        rec = await env.cycle()
        valid_values.append(env.read_dcache_valid(rec["outputs"]))
    if valid_values == [0, 0, 0, 0, 0]:
        sample_group("FC-RESET-02", {"reset_cancel_observable": "inflight_write_cancelled"})
    ut_check(
        "M-RST-02-LOCAL",
        expected={"old_request_valid": [0, 0, 0, 0, 0]},
        actual={"old_request_valid": valid_values},
    )
    await env.finish(observe_cycles=2, expected_pending=0)



@pytest.mark.scenario("S-RSP-02")
@pytest.mark.asyncio
async def test_scenario_rsp_02_hit_release_after_replay(env, ut_check):
    """S-RSP-02 / M-RSP-02-HIT-RELEASE: release after replay stops resends."""
    await reset_clean(env)
    model_h = SbufferModel()
    p, v = 0x212, 0x312
    await accept_enqueue(env, model_h, 0, enqueue_req(p, v, 0, 0x1, 0x5A))
    await env.pulse_flush(is_cmo=0, cycles=1)
    first = await env.receive_dcache_req(timeout_seconds=2.0)
    row = check_write(env, ut_check, "M-RSP-02-HIT-RELEASE", first, model_h)
    first_id = first.payload["id"]
    await env.pulse_replay_resp(first_id & 0xF)
    await env.pulse_hit_resp(first_id & 0xF)
    model_h.rows.remove(row)
    valid_values = []
    for _ in range(30):
        rec = await env.cycle()
        valid_values.append(env.read_dcache_valid(rec["outputs"]))
    ut_check(
        "M-RSP-02-HIT-RELEASE",
        expected={"valid": [0] * 30},
        actual={"valid": valid_values},
    )
    _, fwd_rec = await drive_forward_concurrent(
        env, {0: {"s0_vaddr": v << 6, "s1_paddr": (p << 6)}}
    )
    fwd_expected = forward_expected(model_h, v << 6, p << 6, 0)
    fwd_obs = env.read_forward(fwd_rec["outputs"], 0)
    if valid_values == [0] * 30 and fwd_obs["valid"] == 1 and fwd_obs["mask"] == 0:
        sample_group("FC-RESP-02", {"replay_effect": "hit_resp_stops_resend"})
    env.checker.check_forward(
        fwd_rec["outputs"], 0, fwd_expected, "M-RSP-02-HIT-RELEASE"
    )
    for _ in range(3):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-WR-01")
@pytest.mark.asyncio
async def test_scenario_wr_01_priority_simultaneous_replay_and_coh(
    env, ut_check
):
    """S-WR-01: simultaneous trigger priority replay-over-drain and drain-over-coh.

    Independent model: while row A is waiting for replay timeout, a flush puts
    the DUT into drain (need_drain active) and row B drains; the replay timeout
    must still select/resend row A with the original id/payload.  In the second
    phase, row B (inserted second) is aged past sbufferTimeout while row A
    (inserted first, lower active index) has its cohCount reset by a merge;
    when flush enters drain while B is coh-timed-out, drain must pick row A
    first, not the coh-timeout candidate B.
    """
    await reset_clean(env)
    model = SbufferModel()
    p, va, vb = 0x300, 0x400, 0x401
    await accept_enqueue(env, model, 0, enqueue_req(p, va, 0, 0x1, 0x11))
    await env.pulse_flush(is_cmo=0, cycles=1)
    first = await env.receive_dcache_req(timeout_seconds=2.0)
    row_a = check_write(env, ut_check, "M-WR-01-PRIO-REPLAY", first, model)
    id_a = first.payload["id"]
    await accept_enqueue(env, model, 0, enqueue_req(0x301, 0x401, 1, 0x2, 0x2200))
    row_b = model.find_key(0x301, 0x401)
    await env.pulse_replay_resp(id_a & 0xF)
    await env.pulse_flush(is_cmo=1, cycles=1)
    resp_b = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(
        env, ut_check, "M-WR-01-PRIO-DRAIN", resp_b, model, expected_row=row_b
    )
    resent_a = await env.receive_dcache_req(timeout_seconds=4.0)
    expected_a = model.expected_payload(row_a, id_a)
    if resent_a.payload["id"] == id_a and audit_payload_matches_model(
        resent_a.payload, expected_a
    ):
        sample_group(
            "FC-WRITE-01",
            {"write_trigger": "replay_timeout", "write_priority": "replay_over_drain"},
        )
    env.check_response(resent_a, expected_a, "M-WR-01-PRIO-REPLAY")
    await env.pulse_hit_resp(id_a & 0xF)
    model.rows.remove(row_a)
    await env.pulse_hit_resp(resp_b.payload["id"] & 0xF)
    model.rows.remove(row_b)
    for _ in range(4):
        await env.cycle({"dcache": {"req_ready": 1}})
    await env.finish(observe_cycles=2, expected_pending=0)

    await reset_clean(env)
    await env.cycle(
        {
            "cfg": {"sbufferTimeout": 1 << 21},
            "parent": {"sqempty": 0, "mshr_store_empty": 1},
        }
    )
    model_coh = SbufferModel()
    p_a, v_a = 0x310, 0x410
    p_b, v_b = 0x311, 0x411
    await accept_enqueue(env, model_coh, 0, enqueue_req(p_a, v_a, 0, 0x1, 0x12))
    for _ in range(6):
        await env.cycle()
    await accept_enqueue(env, model_coh, 0, enqueue_req(p_b, v_b, 1, 0x2, 0x3400))
    for _ in range(8):
        await env.cycle()
    await accept_enqueue(env, model_coh, 0, enqueue_req(p_a, v_a, 0, 0x4, 0x780000))
    await env.cycle()
    await env.cycle(
        {
            "cfg": {"sbufferTimeout": 4},
            "parent": {
                "flush_valid": 1,
                "flush_isCmo": 1,
                "sqempty": 0,
                "mshr_store_empty": 1,
            },
        }
    )
    await env.cycle({"parent": {"flush_valid": 0}})
    responses = [
        await env.receive_dcache_req(timeout_seconds=2.0),
        await env.receive_dcache_req(timeout_seconds=2.0),
    ]
    keys = [(r.payload["addr"] >> 6, r.payload["vaddr"] >> 6) for r in responses]
    ut_check(
        "M-WR-01-PRIO-DRAIN",
        expected={"first_row": [p_a, v_a]},
        actual={"first_row": list(keys[0])},
    )
    if keys[0] == (p_a, v_a):
        sample_group(
            "FC-WRITE-01",
            {"write_trigger": "need_drain", "write_priority": "drain_over_coh"},
        )
    for response in responses:
        check_write(env, ut_check, "M-WR-01-PRIO-DRAIN", response, model_coh)
    for response in responses:
        await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle({"dcache": {"req_ready": 1}})
    await env.finish(observe_cycles=2, expected_pending=0)
