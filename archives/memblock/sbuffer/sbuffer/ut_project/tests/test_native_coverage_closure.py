"""Native coverage-closure scenarios for Sbuffer.

These tests keep the same real-DUT and independent-model comparison rules as
the functional scenarios.  They add legal stimulus that exercises the
per-row/per-lane unrolled datapath and control paths exposed by native line,
branch and toggle coverage: all 16 physical rows, both enqueue ports, all four
16-byte lanes, complementary data/mask patterns, legal zero-payload wline,
forward queries on all three pipelines/lanes, same-block-inflight insertion,
and per-row replay timeout counting.  Expected data still comes only from the
independent SbufferModel/forward_expected helpers; no DUT internals are read.
"""

import pytest

from ut_project.env.scenario_support import (
    DEFAULT_INPUTS,
    SbufferModel,
    accept_enqueue,
    accept_enqueue_pair,
    check_write,
    drive_forward_concurrent,
    enqueue_req,
    forward_expected,
    reset_clean,
)

MAX_TIMEOUT = (1 << 22) - 1
ALL42 = (1 << 42) - 1
ALL44 = (1 << 44) - 1
PAT_A = int("AA" * 16, 16)
PAT_B = int("55" * 16, 16)
FORWARD_CLEAR = {
    "s0_valid": 0,
    "s0_vaddr": 0,
    "s1_paddr": 0,
    "s1_kill": 0,
}


def _row_tags(index, phase=0):
    """Distinct row tags that cover both all-high and all-low tag patterns.

    Phase 0 sets every tag bit above the low nibble; phase 1 clears those bits
    while complementing the low nibble.  Distinct low nibbles keep all rows in
    one phase unique, and alternating phases over resets toggles every stored
    ptag/vtag and forward-latched ptag bit regardless of random register init.
    """
    low = (index & 0xF) if phase == 0 else (0xF ^ (index & 0xF))
    vlow_in = (index ^ 0x5) & 0xF
    vlow = vlow_in if phase == 0 else (0xF ^ vlow_in)
    if phase == 0:
        ptag = (ALL42 & ~0xF) | low
        vtag = (ALL44 & ~0xF) | vlow
    else:
        ptag = low
        vtag = vlow
    return ptag, vtag


def _idle_inputs(req_ready=0, timeout=MAX_TIMEOUT):
    values = {group: dict(fields) for group, fields in DEFAULT_INPUTS.items()}
    values["dcache"]["req_ready"] = req_ready
    values["cfg"]["sbufferTimeout"] = timeout
    values["cfg"]["force_write"] = 0
    return values


async def _reset_quiet(env, *, req_ready=0, timeout=MAX_TIMEOUT, cycles=2):
    await env.cycle(_idle_inputs(req_ready=req_ready, timeout=timeout))
    return await env.reset(cycles=cycles)


async def _fill16_dual(env, model, phase=0):
    """Fill all 16 rows with distinct tags using dual-port pairs."""
    for pair in range(8):
        k0 = 2 * pair
        k1 = k0 + 1
        p0, v0 = _row_tags(k0, phase)
        p1, v1 = _row_tags(k1, phase)
        await accept_enqueue_pair(
            env,
            model,
            enqueue_req(p0, v0, pair % 4, 0xFFFF, PAT_A),
            enqueue_req(p1, v1, (pair + 1) % 4, 0xFFFF, PAT_B),
        )


async def _flush_and_receive(env, model, ut_check, count, matrix_id):
    """Flush active rows, fire count dcache requests and compare each row."""
    await env.pulse_flush(is_cmo=0, cycles=1)
    await env.cycle({"dcache": {"req_ready": 1}})
    responses = []
    for _ in range(count):
        response = await env.receive_dcache_req(timeout_seconds=2.0)
        check_write(env, ut_check, matrix_id, response, model)
        responses.append(response)
    await env.cycle({"dcache": {"req_ready": 0}})
    return responses


async def _forward_all_lanes(env, ut_check, model, row):
    """Query all three forward pipelines over all lanes with offset variety."""
    for round_index in range(4):
        requests = {}
        expected_inputs = {}
        for path in (0, 1, 2):
            lane = (round_index + path) & 3
            low = ((round_index * 13 + path * 7 + 1) & 0x3F) or 1
            byte_offset = 0xF if ((round_index + path) & 1) else 0x0
            s1_kill = 1 if round_index == 3 else 0
            s0_vaddr = (row.vtag << 6) | low
            s1_paddr = (row.ptag << 6) | (lane << 4) | byte_offset
            requests[path] = {
                "s0_vaddr": s0_vaddr,
                "s1_paddr": s1_paddr,
                "s1_kill": s1_kill,
            }
            expected_inputs[path] = (s0_vaddr, s1_paddr, s1_kill)
        _, rec1 = await drive_forward_concurrent(env, requests)
        for path in (0, 1, 2):
            s0_vaddr, s1_paddr, s1_kill = expected_inputs[path]
            expected = forward_expected(model, s0_vaddr, s1_paddr, s1_kill)
            env.checker.check_forward(
                rec1["outputs"], path, expected, "M-FWD-01-LANE-DATA"
            )
        await env.cycle(
            {
                "forward0": dict(FORWARD_CLEAR),
                "forward1": dict(FORWARD_CLEAR),
                "forward2": dict(FORWARD_CLEAR),
            }
        )


@pytest.mark.scenario("S-ENQ-04")
@pytest.mark.scenario("S-WR-02")
@pytest.mark.scenario("S-FWD-01")
@pytest.mark.asyncio
async def test_native_coverage_data_forward_mask_all_rows(env, ut_check):
    """Write all 16 rows/lanes via both ports, query forward, then drain.

    Each row is inserted (row 15 via port 1 after freeing slot 0 so valid
    count never reaches 16 while an active row is being updated), receives a
    legal zero-payload wline pair and two complementary lane-pattern stages
    on both ports, is queried through all forward pipelines/lanes, then is
    drained by a small configured coh timeout and compared byte-for-byte by
    check_write.  Every row is finally released by hit_resp.
    """
    await reset_clean(env)
    await env.cycle(
        {"dcache": {"req_ready": 0}, "cfg": {"sbufferTimeout": MAX_TIMEOUT}}
    )
    model = SbufferModel()
    stored = []
    for row_index in range(16):
        if row_index == 15:
            resp0 = next(
                item for item in stored if (item.payload["id"] & 0xF) == 0
            )
            await env.pulse_hit_resp(0)
            row0 = model.find_key(
                resp0.payload["addr"] >> 6, resp0.payload["vaddr"] >> 6
            )
            if row0 is not None:
                model.rows.remove(row0)
            stored.remove(resp0)
        ptag, vtag = _row_tags(row_index, phase=0)
        port = 1 if row_index == 15 else 0
        await accept_enqueue(
            env, model, port, enqueue_req(ptag, vtag, 0, 0xFFFF, PAT_A)
        )
        zero_req = enqueue_req(ptag, vtag, 0, 0x0, 0, wline=1)
        await accept_enqueue_pair(env, model, zero_req, zero_req)
        await accept_enqueue_pair(
            env,
            model,
            enqueue_req(ptag, vtag, 0, 0xFFFF, PAT_A),
            enqueue_req(ptag, vtag, 1, 0xFFFF, PAT_A),
        )
        await accept_enqueue_pair(
            env,
            model,
            enqueue_req(ptag, vtag, 2, 0xFFFF, PAT_A),
            enqueue_req(ptag, vtag, 3, 0xFFFF, PAT_A),
        )
        row = model.find_key(ptag, vtag)
        await _forward_all_lanes(env, ut_check, model, row)
        await accept_enqueue_pair(
            env,
            model,
            enqueue_req(ptag, vtag, 1, 0xFFFF, PAT_B),
            enqueue_req(ptag, vtag, 0, 0xFFFF, PAT_B),
        )
        await accept_enqueue_pair(
            env,
            model,
            enqueue_req(ptag, vtag, 3, 0xFFFF, PAT_B),
            enqueue_req(ptag, vtag, 2, 0xFFFF, PAT_B),
        )
        await _forward_all_lanes(env, ut_check, model, row)
        await env.cycle(
            {"dcache": {"req_ready": 1}, "cfg": {"sbufferTimeout": 1}}
        )
        response = await env.receive_dcache_req(timeout_seconds=2.0)
        check_write(env, ut_check, "M-WR-02-PAYLOAD", response, model)
        stored.append(response)
        await env.cycle(
            {
                "dcache": {"req_ready": 0},
                "cfg": {"sbufferTimeout": MAX_TIMEOUT},
            }
        )
    for response in list(stored):
        await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle({"dcache": {"req_ready": 0}})
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-ENQ-02")
@pytest.mark.scenario("S-WR-02")
@pytest.mark.scenario("S-FWD-01")
@pytest.mark.asyncio
async def test_native_coverage_port1_alloc_and_sameblock_all_rows(env, ut_check):
    """Cover port-1 insert into every row and same-block waitInflight paths.

    Three deterministic fill sequences select odd, then even (2..14), then
    row 0 through port 1.  Then for each row i and each port a full 16-row
    fill is flushed and selected slots are released via hit_resp while one
    distinct slot remains inflight; the follow-up insert uses that inflight
    row's ptag, exercising the same-block-inflight insertion branch for row i
    on the chosen port.  All emitted dcache payloads are checked by
    check_write against the independent row/lane/byte model.
    """
    await reset_clean(env)
    await env.cycle({"dcache": {"req_ready": 0}})
    model = SbufferModel()
    await _fill16_dual(env, model, phase=0)
    await _reset_quiet(env, req_ready=0)

    model = SbufferModel()
    p0, v0 = _row_tags(0, phase=0)
    await accept_enqueue(
        env, model, 0, enqueue_req(p0, v0, 0, 0xFFFF, PAT_A)
    )
    for pair in range(7):
        k0 = 1 + 2 * pair
        k1 = 2 + 2 * pair
        pa, va = _row_tags(k0, phase=0)
        pb, vb = _row_tags(k1, phase=0)
        await accept_enqueue_pair(
            env,
            model,
            enqueue_req(pa, va, 0, 0xFFFF, PAT_A),
            enqueue_req(pb, vb, 1, 0xFFFF, PAT_B),
        )
    await _reset_quiet(env, req_ready=0)

    model = SbufferModel()
    for slot in range(3):
        p, v = _row_tags(slot, phase=1)
        await accept_enqueue(
            env, model, 0, enqueue_req(p, v, 0, 0xFFFF, PAT_A)
        )
    responses = await _flush_and_receive(
        env, model, ut_check, 3, "M-WR-02-PAYLOAD"
    )
    id_to_response = {r.payload["id"] & 0xF: r for r in responses}
    for slot in (0, 1):
        resp = id_to_response[slot]
        row = model.find_key(resp.payload["addr"] >> 6, resp.payload["vaddr"] >> 6)
        await env.pulse_hit_resp(slot)
        if row is not None:
            model.rows.remove(row)
    kept_ptag = id_to_response[2].payload["addr"] >> 6
    new_vtag = _row_tags(0, phase=1)[1] ^ 0x3
    await accept_enqueue(
        env,
        model,
        1,
        enqueue_req(kept_ptag, new_vtag, 0, 0xFFFF, PAT_B),
    )
    await env.cycle({"dcache": {"req_ready": 0}})

    for target in range(16):
        for port in (0, 1):
            await _reset_quiet(env, req_ready=0)
            await env.cycle({"dcache": {"req_ready": 0}})
            model = SbufferModel()
            await _fill16_dual(env, model, phase=(target + port) & 1)
            responses = await _flush_and_receive(
                env, model, ut_check, 16, "M-WR-02-PAYLOAD"
            )
            id_to_response = {r.payload["id"] & 0xF: r for r in responses}
            if target == 0:
                # Exercise forward matches against inflight rows for every row
                # and each pipeline in both tag phases.  Expected mask/data come
                # from the independent inflight row model.
                for row in list(model.rows):
                    await _forward_all_lanes(env, ut_check, model, row)
            kept_slot = (target + 1) % 16
            if port == 0:
                free_slots = {target}
            elif target % 2 == 1:
                even_slots = [
                    s for s in range(0, 16, 2)
                    if s not in (target, kept_slot)
                ]
                free_slots = {target, even_slots[0]}
            else:
                odd_slots = [
                    s for s in range(1, 16, 2)
                    if s != kept_slot and s != target
                ]
                free_slots = {target, odd_slots[0], odd_slots[1]}
            for slot in sorted(free_slots):
                await env.pulse_hit_resp(slot)
            kept_ptag = id_to_response[kept_slot].payload["addr"] >> 6
            _, new_vtag = _row_tags(16 + target * 2 + port, (target + port) & 1)
            await accept_enqueue(
                env,
                model,
                port,
                enqueue_req(
                    kept_ptag,
                    new_vtag,
                    target % 4,
                    0xFFFF,
                    PAT_A if port == 0 else PAT_B,
                ),
            )
    await env.cycle({"dcache": {"req_ready": 0}})
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.scenario("S-RSP-02")
@pytest.mark.scenario("S-WR-02")
@pytest.mark.asyncio
async def test_native_coverage_replay_count_all_rows(env, ut_check):
    """Flush 16 rows and exercise missqReplayCount update on every slot."""
    await reset_clean(env)
    await env.cycle({"dcache": {"req_ready": 0}})
    model = SbufferModel()
    await _fill16_dual(env, model, phase=0)
    responses = await _flush_and_receive(
        env, model, ut_check, 16, "M-WR-02-PAYLOAD"
    )
    for response in responses:
        slot = response.payload["id"] & 0xF
        if slot == 0:
            continue
        await env.pulse_replay_resp(slot)
        # Wait past the 16-cycle replay delay so the 5-bit retry counter reaches
        # bit 4 and the timeout-mask wire toggles, then clear the row.
        for _ in range(18):
            await env.cycle({"dcache": {"req_ready": 0}})
        await env.pulse_hit_resp(slot)
        await env.cycle({"dcache": {"req_ready": 0}})
    await env.pulse_hit_resp(0)
    for _ in range(4):
        await env.cycle({"dcache": {"req_ready": 0}})
    await env.finish(observe_cycles=2, expected_pending=0)
