"""Seeded constrained-random real-DUT scenarios for Bitmap.

Each case derives its pseudo-random input sequence from the same
``toffee_ut_seed`` option that the root ``native_dut`` fixture forwards to the
native simulator (``+verilator+seed+<seed>``), records the accepted inputs and
compares every observable result against the independent specification model.
"""

from __future__ import annotations

import random

import pytest

from suites.memblock.mmu.testbenches.bitmap.env.ucagent import (
    ExpectedResponse,
    independent_bitmap_response,
    independent_pmp_addr,
    independent_q,
    minimal_legal_request,
)

BASE = 0x0000_1234_5678_9ABC
WORD_MASK = (1 << 64) - 1


@pytest.fixture
def random_seed(request):
    return int(request.config.getoption("toffee_ut_seed"))


async def _reset_common(env):
    await env.reset()
    env.set_base(BASE)
    env.set_mem_masks(0)
    env.set_resp_ready(0)
    env.set_wakeup_ready(1)
    env.set_pmp(ld=0, mmio=0)
    env.set_cache_req_ready(0)
    env.set_mem_req_ready(0)
    env.clear_cache_resp()
    env.clear_mem_resp()
    env.clear_request()
    env.set_refresh()


async def _to_mem_waiting(env, request):
    accepted = await env.offer_request(request, max_cycles=8)
    assert accepted.accepted is True
    assert accepted.pre.req_ready == 1
    env.set_pmp(ld=0, mmio=0)
    passed = await env.step()
    assert passed.post.cache_req_valid == 1
    env.set_cache_req_ready(1)
    cache_hs = await env.step()
    env.set_cache_req_ready(0)
    assert cache_hs.pre.cache_req_valid == 1
    order = cache_hs.pre.cache_req_order
    env.set_cache_resp(valid=True, order=order, hit=0, cfs=0)
    await env.step()
    env.clear_cache_resp()
    env.set_mem_req_ready(1)
    mem_hs = await env.step()
    env.set_mem_req_ready(0)
    assert mem_hs.pre.mem_req_valid == 1
    return accepted, cache_hs, mem_hs


def _wake_fields(snapshot):
    return {
        "tag": snapshot.wakeup_tag,
        "set_index": snapshot.wakeup_set_index,
        "pte_index": snapshot.wakeup_pte_index,
        "way_info": snapshot.wakeup_way_info,
        "s2xlate": snapshot.wakeup_s2xlate,
        "check_success": snapshot.wakeup_check_success,
    }


def _rr_choose(available, last_grant):
    greater = [slot for slot in available if slot > last_grant]
    return min(greater) if greater else min(available)


@pytest.mark.random
@pytest.mark.scenario("S-QADDR-LEVELS")
@pytest.mark.scenario("S-QADDR-BADDR")
@pytest.mark.scenario("S-CACHEQ-HIT")
@pytest.mark.scenario("S-WAKE-ELIGIBLE")
async def test_random_qaddr_cache_hit_and_wakeup(uca_bitmap_env, random_seed):
    """Random level/n/ppn/vpn/base inputs through pmp address, cache hit and wake."""
    env = uca_bitmap_env
    rng = random.Random(random_seed ^ 0x0AD0)
    await _reset_common(env)
    rounds = 16
    for _ in range(rounds):
        base = rng.getrandbits(58)
        env.set_base(base)
        request = minimal_legal_request(
            id=rng.randrange(8),
            bmppn=rng.getrandbits(36),
            vpn=rng.getrandbits(38),
            level=rng.randrange(4),
            way_info=rng.randrange(16),
            hptw_bypassed=rng.randrange(2),
            s2xlate=rng.randrange(4),
            n=rng.randrange(2),
        )
        q = independent_q(request)
        cfs = rng.randrange(256)
        accepted = await env.offer_request(request, max_cycles=8)
        assert accepted.pre.req_ready == 1
        env.check(
            "M-QADDR-ADDR",
            expected={"pmp_addr": independent_pmp_addr(base, q)},
            actual={"pmp_addr": accepted.post.pmp_addr},
        )
        passed = await env.step()
        level_id = "M-QADDR-L0" if request.level == 0 else "M-QADDR-L123"
        env.check(
            level_id,
            expected={"cache_req_valid": 1, "order": 0, "tag": q},
            actual={
                "cache_req_valid": passed.post.cache_req_valid,
                "order": passed.post.cache_req_order,
                "tag": passed.post.cache_req_tag,
            },
        )
        env.check(
            "M-QADDR-TAG",
            expected={"tag": q},
            actual={"tag": passed.post.cache_req_tag},
        )
        env.set_cache_req_ready(1)
        cache_hs = await env.step()
        env.set_cache_req_ready(0)
        assert cache_hs.pre.cache_req_valid == 1
        assert cache_hs.pre.cache_req_order == 0
        assert cache_hs.pre.cache_req_tag == q
        env.check(
            "M-CACHEQ-READY",
            expected={"cache_resp_ready": 1},
            actual={"cache_resp_ready": cache_hs.post.cache_resp_ready},
        )
        env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs)
        done = await env.step()
        env.clear_cache_resp()
        expected = ExpectedResponse(
            id=request.id,
            cf=(cfs >> (q & 7)) & 1,
            cfs=cfs,
        )
        env.check(
            "M-CACHEQ-HIT",
            expected={"resp_valid": 1, **expected.as_fields()},
            actual={"resp_valid": done.post.resp_valid, **done.post.response_fields()},
        )
        eligible = (
            request.level == 0 and request.hptw_bypassed == 0 and request.n == 0
        )
        if eligible:
            env.check(
                "M-WAKE-ELIG",
                expected={"wakeup_valid": 1},
                actual={"wakeup_valid": done.post.wakeup_valid},
            )
            env.check(
                "M-WAKE-FIELDS",
                expected={
                    "tag": request.vpn,
                    "set_index": (request.vpn >> 3) & 0x3F,
                    "pte_index": request.vpn & 0x7,
                    "way_info": request.way_info,
                    "s2xlate": request.s2xlate,
                    "check_success": 1 - expected.cf,
                },
                actual=_wake_fields(done.post),
            )
        else:
            env.check(
                "M-WAKE-NOELIG",
                expected={"wakeup_valid": 0},
                actual={"wakeup_valid": done.post.wakeup_valid},
            )
        response = await env.receive_response(timeout_cycles=4)
        env.check_response("M-CACHEQ-HIT", expected, response)
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == rounds
    assert report.completed == rounds
    assert report.idle is True


@pytest.mark.random
@pytest.mark.scenario("S-MEMDATA-EXTRACT")
@pytest.mark.scenario("S-QADDR-BADDR")
@pytest.mark.scenario("S-MEMREAD-ARB")
async def test_random_memdata_extract(uca_bitmap_env, random_seed):
    """Random 512-bit rows and random Q word/byte/bit selection through a miss."""
    env = uca_bitmap_env
    rng = random.Random(random_seed ^ 0xDA7A)
    await _reset_common(env)
    rounds = 12
    for _ in range(rounds):
        request = minimal_legal_request(
            id=rng.randrange(8),
            bmppn=rng.getrandbits(36),
            vpn=rng.getrandbits(38),
            level=rng.randrange(4),
            way_info=rng.randrange(16),
            hptw_bypassed=1,
            s2xlate=rng.randrange(4),
            n=rng.randrange(2),
        )
        q = independent_q(request)
        line = rng.getrandbits(512)
        expected = independent_bitmap_response(request, line)
        word = (line >> (64 * ((q >> 6) & 0x7))) & WORD_MASK
        accepted = await env.offer_request(request, max_cycles=8)
        assert accepted.pre.req_ready == 1
        env.check(
            "M-QADDR-ADDR",
            expected={"pmp_addr": independent_pmp_addr(BASE, q)},
            actual={"pmp_addr": accepted.post.pmp_addr},
        )
        await env.step()
        env.set_cache_req_ready(1)
        cache_hs = await env.step()
        env.set_cache_req_ready(0)
        assert cache_hs.pre.cache_req_valid == 1
        assert cache_hs.pre.cache_req_order == 0
        env.set_cache_resp(valid=True, order=0, hit=0, cfs=0)
        miss = await env.step()
        env.clear_cache_resp()
        assert miss.post.mem_req_valid == 1
        assert miss.post.mem_req_id == 8
        env.set_mem_req_ready(1)
        mem_hs = await env.step()
        env.set_mem_req_ready(0)
        assert mem_hs.pre.mem_req_valid == 1
        assert mem_hs.pre.mem_req_id == 8
        env.check(
            "M-MEMREAD-ADDR",
            expected={"mem_req_addr": independent_pmp_addr(BASE, q)},
            actual={"mem_req_addr": mem_hs.pre.mem_req_addr},
        )
        env.set_mem_resp(valid=True, resp_id=8, value=line)
        done = await env.step()
        env.clear_mem_resp()
        env.check(
            "M-MEMDATA-WORD",
            expected={"word": word, "refill_tag": q},
            actual={"word": done.post.refill_data, "refill_tag": done.post.refill_tag},
        )
        env.check(
            "M-MEMDATA-BYTE",
            expected={"cfs": expected.cfs},
            actual={"cfs": done.post.resp_cfs},
        )
        env.check(
            "M-MEMDATA-BIT",
            expected={"cf": expected.cf},
            actual={"cf": done.post.resp_cf},
        )
        response = await env.receive_response(timeout_cycles=4)
        env.check_response("M-MEMDATA-BIT", expected, response)
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == rounds
    assert report.completed == rounds
    assert report.idle is True


@pytest.mark.random
@pytest.mark.scenario("S-MEMREAD-ARB")
@pytest.mark.scenario("S-MEMREAD-MASK")
async def test_random_memread_mask_and_round_robin(uca_bitmap_env, random_seed):
    """Random masks, ready backpressure and RR history over eight distinct groups."""
    env = uca_bitmap_env
    rng = random.Random(random_seed ^ 0x3AB1)
    await _reset_common(env)
    groups = rng.sample(range(1, 1 << 20), 8)
    reqs = [
        minimal_legal_request(
            id=rng.randrange(8),
            bmppn=(groups[index] << 5) | rng.randrange(32),
            vpn=rng.getrandbits(38),
            level=0,
            way_info=rng.randrange(16),
            hptw_bypassed=1,
            s2xlate=rng.randrange(4),
            n=0,
        )
        for index in range(8)
    ]
    qs = [independent_q(request) for request in reqs]
    for index, request in enumerate(reqs):
        accepted = await env.offer_request(request, max_cycles=8)
        assert accepted.pre.req_ready == 1
        await env.step()
        env.set_cache_req_ready(1)
        cache_hs = await env.step()
        env.set_cache_req_ready(0)
        assert cache_hs.pre.cache_req_valid == 1
        assert cache_hs.pre.cache_req_order == index
        env.set_cache_resp(valid=True, order=index, hit=0, cfs=0)
        await env.step()
        env.clear_cache_resp()

    candidates = set(range(8))
    last_grant = 0
    granted = []
    steps = 0
    while candidates and steps < 60:
        steps += 1
        if steps > 40 or len(candidates) == 1:
            mask = 0
            ready = 1
        else:
            roll = rng.random()
            if roll < 0.25:
                mask = 0xFF
            elif roll < 0.70:
                mask = rng.randrange(256)
            else:
                mask = 0
            ready = 1 if rng.random() < 0.6 else 0
        env.set_mem_masks(mask)
        env.set_mem_req_ready(ready)
        record = await env.step()
        available = sorted(
            slot for slot in candidates if not ((mask >> slot) & 1)
        )
        if available:
            expected_slot = _rr_choose(available, last_grant)
            env.check(
                "M-MEMREAD-MASK",
                expected={
                    "mem_req_valid": 1,
                    "mem_req_id": 8 + expected_slot,
                    "mem_req_addr": independent_pmp_addr(BASE, qs[expected_slot]),
                },
                actual={
                    "mem_req_valid": record.pre.mem_req_valid,
                    "mem_req_id": record.pre.mem_req_id,
                    "mem_req_addr": record.pre.mem_req_addr,
                },
            )
            if mask == 0:
                env.check(
                    "M-MEMREAD-RR",
                    expected={"mem_req_valid": 1, "mem_req_id": 8 + expected_slot},
                    actual={
                        "mem_req_valid": record.pre.mem_req_valid,
                        "mem_req_id": record.pre.mem_req_id,
                    },
                )
                env.check(
                    "M-MEMREAD-ADDR",
                    expected={
                        "mem_req_addr": independent_pmp_addr(BASE, qs[expected_slot])
                    },
                    actual={"mem_req_addr": record.pre.mem_req_addr},
                )
            if ready:
                last_grant = expected_slot
                granted.append(expected_slot)
                candidates.remove(expected_slot)
        else:
            env.check(
                "M-MEMREAD-MASK",
                expected={"mem_req_valid": 0},
                actual={"mem_req_valid": record.pre.mem_req_valid},
            )
    assert not candidates
    assert sorted(granted) == list(range(8))
    env.set_mem_masks(0)
    env.set_mem_req_ready(0)

    lines = {}
    for slot in rng.sample(range(8), 8):
        line = rng.getrandbits(512)
        lines[slot] = line
        env.set_mem_resp(valid=True, resp_id=8 + slot, value=line)
        await env.step()
        env.clear_mem_resp()
    for slot in range(8):
        expected = independent_bitmap_response(reqs[slot], lines[slot])
        response = await env.receive_response(timeout_cycles=4)
        env.check_response("M-MEMREAD-RR", expected, response)
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 8
    assert report.completed == 8
    assert report.idle is True


@pytest.mark.random
@pytest.mark.scenario("S-MEMREAD-SHARE")
async def test_random_memread_group_share(uca_bitmap_env, random_seed):
    """Random group keys and low offsets for same-group merge and cross-group split."""
    env = uca_bitmap_env
    rng = random.Random(random_seed ^ 0x5A4E)
    await _reset_common(env)
    group_ab, group_c = rng.sample(range(1, 1 << 20), 2)
    low_a, low_b = rng.sample(range(32), 2)
    low_c = rng.randrange(32)
    ids = rng.sample(range(8), 3)
    req_a = minimal_legal_request(
        id=ids[0],
        bmppn=(group_ab << 5) | low_a,
        vpn=rng.getrandbits(38),
        level=0,
        way_info=rng.randrange(16),
        hptw_bypassed=1,
        s2xlate=rng.randrange(4),
        n=0,
    )
    req_b = minimal_legal_request(
        id=ids[1],
        bmppn=(group_ab << 5) | low_b,
        vpn=rng.getrandbits(38),
        level=0,
        way_info=rng.randrange(16),
        hptw_bypassed=1,
        s2xlate=rng.randrange(4),
        n=0,
    )
    req_c = minimal_legal_request(
        id=ids[2],
        bmppn=(group_c << 5) | low_c,
        vpn=rng.getrandbits(38),
        level=0,
        way_info=rng.randrange(16),
        hptw_bypassed=1,
        s2xlate=rng.randrange(4),
        n=0,
    )
    qa, qb, qc = (independent_q(req) for req in (req_a, req_b, req_c))
    assert (qa >> 5) == (qb >> 5)
    assert (qa >> 5) != (qc >> 5)
    for index, request in enumerate((req_a, req_b, req_c)):
        accepted = await env.offer_request(request, max_cycles=8)
        assert accepted.pre.req_ready == 1
        await env.step()
        env.set_cache_req_ready(1)
        cache_hs = await env.step()
        env.set_cache_req_ready(0)
        assert cache_hs.pre.cache_req_valid == 1
        assert cache_hs.pre.cache_req_order == index
        env.set_cache_resp(valid=True, order=index, hit=0, cfs=0)
        await env.step()
        env.clear_cache_resp()
    env.set_mem_req_ready(1)
    rd1 = await env.step()
    env.check(
        "M-MEMREAD-SHARE",
        expected={
            "mem_req_valid": 1,
            "mem_req_id": 9,
            "mem_req_addr": independent_pmp_addr(BASE, qb),
        },
        actual={
            "mem_req_valid": rd1.pre.mem_req_valid,
            "mem_req_id": rd1.pre.mem_req_id,
            "mem_req_addr": rd1.pre.mem_req_addr,
        },
    )
    rd2 = await env.step()
    env.check(
        "M-MEMREAD-CROSS",
        expected={
            "mem_req_valid": 1,
            "mem_req_id": 10,
            "mem_req_addr": independent_pmp_addr(BASE, qc),
        },
        actual={
            "mem_req_valid": rd2.pre.mem_req_valid,
            "mem_req_id": rd2.pre.mem_req_id,
            "mem_req_addr": rd2.pre.mem_req_addr,
        },
    )
    env.set_mem_req_ready(0)

    line_ab = rng.getrandbits(512)
    expected_a = independent_bitmap_response(req_a, line_ab)
    expected_b = independent_bitmap_response(req_b, line_ab)
    env.set_mem_resp(valid=True, resp_id=9, value=line_ab)
    await env.step()
    env.clear_mem_resp()
    response_a = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-MEMREAD-SHARE",
        expected=expected_a.as_fields(),
        actual=response_a.as_fields(),
    )
    response_b = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-MEMREAD-SHARE",
        expected=expected_b.as_fields(),
        actual=response_b.as_fields(),
    )
    line_c = rng.getrandbits(512)
    expected_c = independent_bitmap_response(req_c, line_c)
    env.set_mem_resp(valid=True, resp_id=10, value=line_c)
    await env.step()
    env.clear_mem_resp()
    response_c = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-MEMREAD-CROSS",
        expected=expected_c.as_fields(),
        actual=response_c.as_fields(),
    )
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 3
    assert report.completed == 3
    assert report.idle is True


@pytest.mark.random
@pytest.mark.scenario("S-BYPASS-ENQ")
async def test_random_bypass_enq(uca_bitmap_env, random_seed):
    """Random same-group return bypass on new entry with random row data."""
    env = uca_bitmap_env
    rng = random.Random(random_seed ^ 0xB1A5)
    await _reset_common(env)
    group = rng.randrange(1, 1 << 20)
    low_a, low_b = rng.sample(range(32), 2)
    ids = rng.sample(range(8), 2)
    req_a = minimal_legal_request(
        id=ids[0],
        bmppn=(group << 5) | low_a,
        vpn=rng.getrandbits(38),
        level=0,
        way_info=rng.randrange(16),
        hptw_bypassed=1,
        s2xlate=rng.randrange(4),
        n=0,
    )
    req_b = minimal_legal_request(
        id=ids[1],
        bmppn=(group << 5) | low_b,
        vpn=rng.getrandbits(38),
        level=0,
        way_info=rng.randrange(16),
        hptw_bypassed=1,
        s2xlate=rng.randrange(4),
        n=0,
    )
    qa, qb = independent_q(req_a), independent_q(req_b)
    assert (qa >> 5) == (qb >> 5)
    assert qa != qb
    await _to_mem_waiting(env, req_a)
    line = rng.getrandbits(512)
    expected_a = independent_bitmap_response(req_a, line)
    expected_b = independent_bitmap_response(req_b, line)
    offer_b = env.send_request(req_b)
    env.set_mem_resp(valid=True, resp_id=8, value=line)
    accepted_b = await env.wait_accepted(offer_b, max_cycles=4)
    env.clear_mem_resp()
    assert accepted_b.pre.req_ready == 1
    env.check(
        "M-BYPASS-ENQ",
        expected={"resp_valid": 1, "cache_req_valid": 0, "mem_req_valid": 0},
        actual={
            "resp_valid": accepted_b.post.resp_valid,
            "cache_req_valid": accepted_b.post.cache_req_valid,
            "mem_req_valid": accepted_b.post.mem_req_valid,
        },
    )
    response_a = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-BYPASS-ENQ",
        expected=expected_a.as_fields(),
        actual=response_a.as_fields(),
    )
    response_b = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-BYPASS-ENQ",
        expected={
            "id": expected_b.id,
            "cf": expected_b.cf,
            "cfs": expected_b.cfs,
            "refill_valid": 0,
        },
        actual={
            "id": response_b.id,
            "cf": response_b.cf,
            "cfs": response_b.cfs,
            "refill_valid": response_b.snapshot.refill_valid,
        },
    )
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 2
    assert report.completed == 2
    assert report.idle is True


@pytest.mark.random
@pytest.mark.scenario("S-RESULT-ORDER")
@pytest.mark.scenario("S-RESULT-REPLACE")
@pytest.mark.scenario("S-WAIT-RESP-RESELECT")
async def test_random_result_order_and_backpressure(uca_bitmap_env, random_seed):
    """Random completion order, ids, cfs and response backpressure across eight slots."""
    env = uca_bitmap_env
    rng = random.Random(random_seed ^ 0x4E57)
    await _reset_common(env)
    ids = rng.sample(range(8), 8)
    reqs = []
    cfs_values = []
    for index in range(8):
        reqs.append(
            minimal_legal_request(
                id=ids[index],
                bmppn=rng.getrandbits(36),
                vpn=rng.getrandbits(38),
                level=0,
                way_info=rng.randrange(16),
                hptw_bypassed=1,
                s2xlate=rng.randrange(4),
                n=0,
            )
        )
        cfs_values.append(rng.randrange(256))
    qs = [independent_q(request) for request in reqs]
    for request in reqs:
        accepted = await env.offer_request(request, max_cycles=8)
        assert accepted.pre.req_ready == 1
    env.set_pmp(ld=0, mmio=0)
    await env.step()
    env.set_cache_req_ready(1)
    for index in range(8):
        record = await env.step()
        assert record.pre.cache_req_valid == 1
        assert record.pre.cache_req_order == index
    env.set_cache_req_ready(0)

    def expected_for(slot):
        return ExpectedResponse(
            id=reqs[slot].id,
            cf=(cfs_values[slot] >> (qs[slot] & 7)) & 1,
            cfs=cfs_values[slot],
        )

    ready = set()

    def check_display(snapshot, matrix_id):
        if ready:
            slot = min(ready)
            expected = expected_for(slot)
            env.check(
                matrix_id,
                expected={"resp_valid": 1, **expected.as_fields()},
                actual={"resp_valid": snapshot.resp_valid, **snapshot.response_fields()},
            )
        else:
            env.check(
                matrix_id,
                expected={"resp_valid": 0},
                actual={"resp_valid": snapshot.resp_valid},
            )

    env.set_resp_ready(0)
    order = list(range(8))
    rng.shuffle(order)
    for slot in order:
        env.set_cache_resp(valid=True, order=slot, hit=1, cfs=cfs_values[slot])
        record = await env.step()
        env.clear_cache_resp()
        previous_min = min(ready) if ready else None
        ready.add(slot)
        check_display(record.post, "M-RESULT-PRIO")
        if previous_min is not None and slot < previous_min:
            env.check(
                "M-RESULT-REPLACE",
                expected={"resp_valid": 1, **expected_for(slot).as_fields()},
                actual={
                    "resp_valid": record.post.resp_valid,
                    **record.post.response_fields(),
                },
            )
    cycles = 0
    while ready and cycles < 80:
        cycles += 1
        want_ready = 1 if (rng.random() < 0.5 or cycles > 50) else 0
        env.set_resp_ready(want_ready)
        slot = min(ready)
        expected = expected_for(slot)
        consume = bool(want_ready)
        record = await env.step_events(consume_response=consume)
        env.check(
            "M-RESULT-PRIO",
            expected={"resp_valid": 1, **expected.as_fields()},
            actual={"resp_valid": record.pre.resp_valid, **record.pre.response_fields()},
        )
        if consume:
            env.check(
                "M-RESULT-HANDSHAKE",
                expected=expected.as_fields(),
                actual=record.pre.response_fields(),
            )
            ready.remove(slot)
            if ready:
                check_display(record.post, "M-WAIT-RESP")
            else:
                env.check(
                    "M-WAIT-RESP",
                    expected={"resp_valid": 0},
                    actual={"resp_valid": record.post.resp_valid},
                )
        else:
            env.check(
                "M-WAIT-RESP",
                expected={"resp_valid": 1, **expected.as_fields()},
                actual={
                    "resp_valid": record.post.resp_valid,
                    **record.post.response_fields(),
                },
            )
    env.set_resp_ready(0)
    assert not ready
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 8
    assert report.completed == 8
    assert report.idle is True
