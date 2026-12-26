"""Constrained-random real-DUT scenarios for Sbuffer.

Each node is marked with @pytest.mark.random and one active scenario ID from
ut_project/docs/spec/verification/Sbuffer.md.  Inputs are generated from the
task seed (toffee_ut_seed) and every observed write/forward is compared with the
independent row/lane/byte model in env/scenario_support.py.  These tests add
legal payload, tag, lane, mask, port-pattern, timing, and concurrency
combinations beyond the directed scenario tests; they do not predict internal
slots or PLRU order.
"""

from random import Random

import pytest

from ut_project.env.scenario_support import (
    Row,
    SbufferModel,
    accept_enqueue,
    accept_enqueue_pair,
    check_write,
    drive_forward_concurrent,
    enqueue_req,
    forward_expected,
    observe_dcache_valid,
    offer_ports_cycle,
    reset_clean,
    sample_forward_observation,
)

FORWARD_CLEAR = {
    "s0_valid": 0,
    "s0_vaddr": 0,
    "s1_paddr": 0,
    "s1_kill": 0,
}


def _random_payload(rng, ptag, vtag, *, allow_wline=False):
    """Generate one legal in.req payload with random lane/mask/data."""
    lane = rng.randrange(4)
    byte_offset = rng.randrange(16)
    if allow_wline and rng.random() < 0.2:
        return enqueue_req(
            ptag, vtag, lane, 0, 0, byte_offset=byte_offset, wline=1
        )
    mask = rng.randrange(1, 1 << 16)
    data = rng.getrandbits(128)
    return enqueue_req(
        ptag, vtag, lane, mask, data, byte_offset=byte_offset
    )


def _unique_tags(rng, model, ptag_base, vtag_base):
    """Pick ptag/vtag pair not present in the current model row set."""
    while True:
        ptag = ptag_base + rng.randrange(0x100)
        vtag = vtag_base + rng.randrange(0x100)
        if all(row.ptag != ptag and row.vtag != vtag for row in model.rows):
            return ptag, vtag


async def _flush_and_check_all(env, ut_check, model, default_matrix, row_matrix=None):
    """Flush model rows, compare every fired write, then release via hit_resp."""
    await env.pulse_flush(is_cmo=0, cycles=1)
    responses = [
        await env.receive_dcache_req(timeout_seconds=2.0)
        for _ in model.rows
    ]
    keys = sorted(
        (response.payload["addr"] >> 6, response.payload["vaddr"] >> 6)
        for response in responses
    )
    ut_check(
        default_matrix,
        expected={"rows": sorted(model.row_keys())},
        actual={"rows": keys},
    )
    for response in responses:
        key = (
            response.payload["addr"] >> 6,
            response.payload["vaddr"] >> 6,
        )
        matrix = default_matrix
        if row_matrix is not None:
            matrix = row_matrix.get(key, default_matrix)
        check_write(env, ut_check, matrix, response, model)
    for response in responses:
        await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()
    return responses


@pytest.mark.random
@pytest.mark.scenario("S-ENQ-01")
@pytest.mark.asyncio
async def test_random_enq_01_payload_and_port_patterns(env, ut_check, request):
    """Random legal enqueues across ports, lanes, masks and byte data.

    Oracle: independent SbufferModel updated only on real valid&&ready
    acceptance, then compared byte-by-byte on forward and dcache.req.
    Completion: every accepted request is visible in the model and flushed
    write payloads match; all rows released; no pending response remains.
    """
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await reset_clean(env)
    model = SbufferModel()
    count = rng.randint(3, 6)
    requests = []
    for _ in range(count):
        ptag, vtag = _unique_tags(rng, model, 0x300, 0x400)
        # Reserve the tag pair in a temporary row so later rows stay distinct.
        model.rows.append(Row(ptag=ptag, vtag=vtag))
        requests.append(_random_payload(rng, ptag, vtag, allow_wline=True))
    model.rows.clear()
    print(f"seed={seed} scenario=S-ENQ-01 count={len(requests)}")
    index = 0
    while index < len(requests):
        if index + 1 < len(requests) and rng.random() < 0.4:
            await accept_enqueue_pair(
                env, model, requests[index], requests[index + 1]
            )
            print(
                "pair accepted ptag0="
                f"{requests[index]['addr'] >> 6:#x} ptag1="
                f"{requests[index + 1]['addr'] >> 6:#x}"
            )
            index += 2
        else:
            port = rng.randrange(2)
            await accept_enqueue(env, model, port, requests[index])
            print(
                f"port={port} accepted ptag={requests[index]['addr'] >> 6:#x} "
                f"lane={(requests[index]['addr'] >> 4) & 0x3}"
            )
            index += 1
    row = model.rows[rng.randrange(len(model.rows))]
    lane = rng.randrange(4)
    _, fwd_rec = await drive_forward_concurrent(
        env,
        {
            0: {
                "s0_vaddr": row.vtag << 6,
                "s1_paddr": (row.ptag << 6) | (lane << 4),
            }
        },
    )
    expected_fwd = forward_expected(
        model, row.vtag << 6, (row.ptag << 6) | (lane << 4), 0
    )
    env.checker.check_forward(
        fwd_rec["outputs"], 0, expected_fwd, "M-ENQ-01-SINGLE"
    )
    await env.cycle({"forward0": dict(FORWARD_CLEAR)})
    await _flush_and_check_all(
        env, ut_check, model, "M-ENQ-01-SINGLE"
    )
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.random
@pytest.mark.scenario("S-ENQ-02")
@pytest.mark.asyncio
async def test_random_enq_02_merge_insert_inflight(env, ut_check, request):
    """Random insert/merge histories plus same-ptag inflight allocation."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await reset_clean(env)
    model = SbufferModel()
    count = rng.randint(2, 4)
    for _ in range(count):
        ptag, vtag = _unique_tags(rng, model, 0x500, 0x600)
        base = _random_payload(rng, ptag, vtag)
        await accept_enqueue(env, model, rng.randrange(2), base)
        for _ in range(rng.randint(0, 2)):
            merge = _random_payload(rng, ptag, vtag)
            await accept_enqueue(env, model, rng.randrange(2), merge)
    print(
        f"seed={seed} scenario=S-ENQ-02 rows={len(model.rows)} "
        f"keys={sorted(model.row_keys())}"
    )
    await _flush_and_check_all(env, ut_check, model, "M-ENQ-02-MERGE")

    await reset_clean(env)
    model_i = SbufferModel()
    ptag, vtag_a = _unique_tags(rng, model_i, 0x520, 0x620)
    await accept_enqueue(
        env, model_i, rng.randrange(2), _random_payload(rng, ptag, vtag_a)
    )
    await env.pulse_flush(is_cmo=0, cycles=1)
    old_response = await env.receive_dcache_req(timeout_seconds=2.0)
    old_row = check_write(
        env, ut_check, "M-ENQ-02-INFLIGHT", old_response, model_i
    )
    vtag_b = vtag_a + rng.randrange(1, 8)
    new_req = _random_payload(rng, ptag, vtag_b)
    await accept_enqueue(env, model_i, rng.randrange(2), new_req)
    new_row = model_i.find_key(ptag, vtag_b)
    assert new_row is not None
    print(
        f"seed={seed} inflight ptag={ptag:#x} old_vtag={vtag_a:#x} "
        f"new_vtag={vtag_b:#x}"
    )
    await env.pulse_hit_resp(old_response.payload["id"] & 0xF)
    new_response = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(
        env,
        ut_check,
        "M-ENQ-02-INFLIGHT",
        new_response,
        model_i,
        expected_row=new_row,
    )
    await env.pulse_hit_resp(new_response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.random
@pytest.mark.scenario("S-ENQ-03")
@pytest.mark.asyncio
async def test_random_enq_03_dual_port_overlap(env, ut_check, request):
    """Random same-cycle dual-port relations with randomized masks/data."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    relations = [
        "different_ptag",
        "different_lane",
        "disjoint",
        "overlap",
    ]
    for round_index in range(rng.randint(2, 3)):
        await reset_clean(env)
        model = SbufferModel()
        relation = relations[rng.randrange(len(relations))]
        ptag, vtag = _unique_tags(rng, model, 0x580, 0x680)
        lane0 = rng.randrange(4)
        if relation == "different_ptag":
            ptag1 = ptag + rng.randrange(1, 16)
            vtag1 = vtag + rng.randrange(1, 16)
            req0 = _random_payload(rng, ptag, vtag)
            req1 = _random_payload(rng, ptag1, vtag1)
            matrix = "M-ENQ-03-DIFF-PTAG"
        elif relation == "different_lane":
            lane1 = (lane0 + rng.randrange(1, 4)) % 4
            req0 = _random_payload(rng, ptag, vtag)
            req1 = enqueue_req(
                ptag,
                vtag,
                lane1,
                rng.randrange(1, 1 << 16),
                rng.getrandbits(128),
                byte_offset=rng.randrange(16),
            )
            matrix = "M-ENQ-03-DIFF-LANE"
        elif relation == "disjoint":
            mask0 = rng.randrange(1, 0x100)
            available = (~mask0) & 0xFFFF
            mask1 = 0
            for bit in range(16):
                if ((available >> bit) & 1) and rng.random() < 0.5:
                    mask1 |= 1 << bit
            if mask1 == 0:
                mask1 = available & -available
            req0 = enqueue_req(
                ptag,
                vtag,
                lane0,
                mask0,
                rng.getrandbits(128),
                byte_offset=rng.randrange(16),
            )
            req1 = enqueue_req(
                ptag,
                vtag,
                lane0,
                mask1,
                rng.getrandbits(128),
                byte_offset=rng.randrange(16),
            )
            matrix = "M-ENQ-03-DIFF-LANE"
        else:
            mask0 = rng.randrange(1, 1 << 16)
            mask1 = mask0 | rng.getrandbits(16)
            overlap = mask0 & mask1
            bit = (overlap & -overlap).bit_length() - 1
            data0 = rng.getrandbits(128)
            data1 = rng.getrandbits(128)
            byte0 = (data0 >> (8 * bit)) & 0xFF
            data1 = (data1 & ~(0xFF << (8 * bit))) | (
                (byte0 ^ 0xFF) << (8 * bit)
            )
            req0 = enqueue_req(
                ptag, vtag, lane0, mask0, data0, byte_offset=rng.randrange(16)
            )
            req1 = enqueue_req(
                ptag, vtag, lane0, mask1, data1, byte_offset=rng.randrange(16)
            )
            matrix = "M-ENQ-03-OVERLAP"
        await accept_enqueue_pair(env, model, req0, req1)
        print(
            f"seed={seed} scenario=S-ENQ-03 round={round_index} "
            f"relation={relation} ptag={ptag:#x} vtag={vtag:#x}"
        )
        await _flush_and_check_all(env, ut_check, model, matrix)
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.random
@pytest.mark.scenario("S-ENQ-04")
@pytest.mark.asyncio
async def test_random_enq_04_lane_mask_and_wline(env, ut_check, request):
    """Random lanes, byte offsets, sparse masks and zero wline rows."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await reset_clean(env)
    model = SbufferModel()
    row_matrix = {}
    count = rng.randint(4, 8)
    for index in range(count):
        ptag, vtag = _unique_tags(rng, model, 0x700, 0x800)
        if index == 0:
            lane = rng.randrange(4)
            req = enqueue_req(
                ptag,
                vtag,
                lane,
                0,
                0,
                byte_offset=rng.randrange(16),
                wline=1,
            )
        else:
            req = _random_payload(rng, ptag, vtag)
        await accept_enqueue(env, model, rng.randrange(2), req)
        row_matrix[(ptag, vtag)] = (
            "M-ENQ-04-WLINE-ZERO" if req["wline"] else "M-ENQ-04-LANE-MASK"
        )
    row = model.rows[rng.randrange(len(model.rows))]
    lane = rng.randrange(4)
    _, fwd_rec = await drive_forward_concurrent(
        env,
        {
            0: {
                "s0_vaddr": row.vtag << 6,
                "s1_paddr": (row.ptag << 6) | (lane << 4),
            }
        },
    )
    expected_fwd = forward_expected(
        model, row.vtag << 6, (row.ptag << 6) | (lane << 4), 0
    )
    env.checker.check_forward(
        fwd_rec["outputs"], 0, expected_fwd, "M-ENQ-04-LANE-MASK"
    )
    await env.cycle({"forward0": dict(FORWARD_CLEAR)})
    print(
        f"seed={seed} scenario=S-ENQ-04 rows={len(model.rows)} "
        f"fwd_row=({row.ptag:#x},{row.vtag:#x}) lane={lane}"
    )
    await _flush_and_check_all(
        env,
        ut_check,
        model,
        "M-ENQ-04-LANE-MASK",
        row_matrix=row_matrix,
    )
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.random
@pytest.mark.scenario("S-WR-02")
@pytest.mark.asyncio
async def test_random_wr_02_payload_and_backpressure(env, ut_check, request):
    """Random multi-row payloads with randomized backpressure duration."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await reset_clean(env)
    model = SbufferModel()
    count = rng.randint(3, 5)
    for _ in range(count):
        ptag, vtag = _unique_tags(rng, model, 0x900, 0xA00)
        await accept_enqueue(
            env, model, rng.randrange(2), _random_payload(rng, ptag, vtag, allow_wline=True)
        )
        for _ in range(rng.randint(0, 2)):
            await accept_enqueue(
                env, model, rng.randrange(2), _random_payload(rng, ptag, vtag)
            )
    backpressure = rng.randint(1, 5)
    print(
        f"seed={seed} scenario=S-WR-02 rows={len(model.rows)} "
        f"backpressure_cycles={backpressure}"
    )
    await env.cycle({"dcache": {"req_ready": 0}})
    await env.pulse_flush(is_cmo=0, cycles=1)
    held = await observe_dcache_valid(env, max_cycles=8)
    base_payload = env.read_dcache_req(held["outputs"])
    valid_values = []
    stable = []
    for _ in range(backpressure):
        rec = await env.cycle()
        valid_values.append(env.read_dcache_valid(rec["outputs"]))
        stable.append(env.read_dcache_req(rec["outputs"]) == base_payload)
    ut_check(
        "M-WR-02-PAYLOAD",
        expected={
            "valid": [1] * backpressure,
            "stable": [True] * backpressure,
        },
        actual={"valid": valid_values, "stable": stable},
    )
    await env.cycle({"dcache": {"req_ready": 1}})
    responses = [
        await env.receive_dcache_req(timeout_seconds=2.0)
        for _ in model.rows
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


@pytest.mark.random
@pytest.mark.scenario("S-WR-04")
@pytest.mark.asyncio
async def test_random_wr_04_backpressure_and_conflict(env, ut_check, request):
    """Random backpressure length and same-row conflict-window writes."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await reset_clean(env)
    model = SbufferModel()
    ptag, vtag = _unique_tags(rng, model, 0x980, 0xA80)
    await accept_enqueue(
        env, model, 0, _random_payload(rng, ptag, vtag, allow_wline=True)
    )
    await env.cycle({"dcache": {"req_ready": 0}})
    await env.pulse_flush(is_cmo=0, cycles=1)
    held = await observe_dcache_valid(env, max_cycles=8)
    base = env.read_dcache_req(held["outputs"])
    hold = rng.randint(1, 5)
    valid_values = []
    stable = []
    for _ in range(hold):
        rec = await env.cycle()
        valid_values.append(env.read_dcache_valid(rec["outputs"]))
        stable.append(env.read_dcache_req(rec["outputs"]) == base)
    ut_check(
        "M-WR-04-READY-HOLD",
        expected={"valid": [1] * hold, "stable": [True] * hold},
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
    ptag_c, vtag_c = _unique_tags(rng, model_c, 0x9A0, 0xAA0)
    await accept_enqueue(
        env, model_c, 0, _random_payload(rng, ptag_c, vtag_c)
    )
    await env.cycle({"dcache": {"req_ready": 0}})
    await env.cycle(
        {
            "parent": {"flush_valid": 1, "flush_isCmo": 0},
            "dcache": {"req_ready": 0},
        }
    )
    merge_req = _random_payload(rng, ptag_c, vtag_c)
    _, accepted = await offer_ports_cycle(
        env,
        {0: merge_req},
        extra_updates={
            "parent": {"flush_valid": 0},
            "dcache": {"req_ready": 0},
        },
    )
    assert accepted[0] is True
    model_c.accept(merge_req)
    conflict_rec = await env.cycle(
        {"in_req0": {"valid": 0}, "dcache": {"req_ready": 0}}
    )
    assert env.read_dcache_valid(conflict_rec["outputs"]) == 1
    print(
        f"seed={seed} scenario=S-WR-04 hold={hold} "
        f"conflict_ptag={ptag_c:#x} vtag={vtag_c:#x}"
    )
    await env.cycle({"dcache": {"req_ready": 1}})
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    check_write(env, ut_check, "M-WR-04-CONFLICT", response, model_c)
    await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.random
@pytest.mark.scenario("S-FWD-01")
@pytest.mark.asyncio
async def test_random_fwd_01_forward_queries(env, ut_check, request):
    """Random 3-lane concurrent forward hits/no-hits over random row bytes."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await reset_clean(env)
    model = SbufferModel()
    count = rng.randint(2, 4)
    for _ in range(count):
        ptag, vtag = _unique_tags(rng, model, 0xB00, 0xC00)
        for _ in range(rng.randint(1, 3)):
            await accept_enqueue(
                env, model, rng.randrange(2), _random_payload(rng, ptag, vtag)
            )
    await env.cycle()
    print(
        f"seed={seed} scenario=S-FWD-01 rows={len(model.rows)} "
        f"keys={sorted(model.row_keys())}"
    )
    for round_index in range(rng.randint(2, 4)):
        reqs = {}
        hit_flags = {}
        for path_lane in (0, 1, 2):
            if rng.random() < 0.65:
                row = model.rows[rng.randrange(len(model.rows))]
                lane = rng.randrange(4)
                reqs[path_lane] = {
                    "s0_vaddr": row.vtag << 6,
                    "s1_paddr": (row.ptag << 6) | (lane << 4),
                }
                hit_flags[path_lane] = True
            else:
                while True:
                    vtag = 0xE00 + rng.randrange(0x100)
                    ptag = 0xF00 + rng.randrange(0x100)
                    if all(
                        item.vtag != vtag and item.ptag != ptag
                        for item in model.rows
                    ):
                        break
                lane = rng.randrange(4)
                reqs[path_lane] = {
                    "s0_vaddr": vtag << 6,
                    "s1_paddr": (ptag << 6) | (lane << 4),
                }
                hit_flags[path_lane] = False
        _, rec1 = await drive_forward_concurrent(env, reqs)
        pre = {
            f"lane{lane}_pre_valid": env.read_forward(
                rec1["pre_outputs"], lane
            )["valid"]
            for lane in (0, 1, 2)
        }
        post = {
            f"lane{lane}_post_valid": env.read_forward(
                rec1["outputs"], lane
            )["valid"]
            for lane in (0, 1, 2)
        }
        ut_check(
            "M-FWD-01-TIMING",
            expected={
                **{f"lane{lane}_pre_valid": 0 for lane in (0, 1, 2)},
                **{f"lane{lane}_post_valid": 1 for lane in (0, 1, 2)},
            },
            actual={**pre, **post},
        )
        for path_lane, forward_req in reqs.items():
            expected = forward_expected(
                model,
                forward_req["s0_vaddr"],
                forward_req["s1_paddr"],
                0,
            )
            matrix = (
                "M-FWD-01-LANE-DATA"
                if hit_flags[path_lane]
                else "M-FWD-01-NOHIT"
            )
            sample_forward_observation(
                env,
                rec1["outputs"],
                path_lane,
                forward_req["s0_vaddr"],
                forward_req["s1_paddr"],
                model,
            )
            env.checker.check_forward(
                rec1["outputs"], path_lane, expected, matrix
            )
        tail = await env.cycle(
            {
                "forward0": dict(FORWARD_CLEAR),
                "forward1": dict(FORWARD_CLEAR),
                "forward2": dict(FORWARD_CLEAR),
            }
        )
        tail_actual = {
            f"tail_valid{lane}": env.read_forward(tail["outputs"], lane)["valid"]
            for lane in (0, 1, 2)
        }
        ut_check(
            "M-FWD-01-TIMING",
            expected={
                "tail_valid0": 0,
                "tail_valid1": 0,
                "tail_valid2": 0,
            },
            actual=tail_actual,
        )
        print(
            f"seed={seed} scenario=S-FWD-01 round={round_index} "
            f"hits={[hit_flags[lane] for lane in (0, 1, 2)]}"
        )
    await _flush_and_check_all(
        env, ut_check, model, "M-FWD-01-LANE-DATA"
    )
    await env.finish(observe_cycles=2, expected_pending=0)
