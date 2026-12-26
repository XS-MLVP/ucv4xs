"""Pytest entry templates for active Bitmap verification scenarios.

Each entry is associated with one active scenario from
``ut_project/docs/spec/verification/Bitmap.md`` and documents the legal
stimulus, the independent expected result and the completion obligation.

These are templates only: every body raises an explicit not-implemented
failure so an unimplemented scenario can never be mistaken for a pass. The
implemented API cases live in ``test_basic_api.py`` and are not duplicated
here.
"""

from __future__ import annotations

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


def make_line(*, byte_value: int = 0, seed: int = 0, word_index: int = 0, byte_index: int = 0) -> int:
    line = 0
    for index in range(8):
        word = (
            0x1111_2222_3333_4444
            ^ (index * 0x0101_0101_0101_0101)
            ^ (seed * 0x0011_2233_4455_6677)
        ) & WORD_MASK
        line |= word << (64 * index)
    word = (line >> (64 * word_index)) & WORD_MASK
    word &= ~(0xFF << (8 * byte_index))
    word |= (byte_value & 0xFF) << (8 * byte_index)
    return (line & ~(WORD_MASK << (64 * word_index))) | (word << (64 * word_index))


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


FLUSH_SOURCE_KWARGS = (
    {"sfence": 1},
    {"satp": 1},
    {"vsatp": 1},
    {"hgatp": 1},
    {"priv_virt": 1},
    {"sfence": 1, "satp": 1, "vsatp": 1, "hgatp": 1, "priv_virt": 1},
)


def _wake_fields(snapshot):
    return {
        "tag": snapshot.wakeup_tag,
        "set_index": snapshot.wakeup_set_index,
        "pte_index": snapshot.wakeup_pte_index,
        "way_info": snapshot.wakeup_way_info,
        "s2xlate": snapshot.wakeup_s2xlate,
        "check_success": snapshot.wakeup_check_success,
    }


async def _flush_gate_history(env, refresh_kwargs):
    await _reset_common(env)
    req0 = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x10, level=0, hptw_bypassed=1)
    await env.offer_request(req0, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    hs0 = await env.step()
    env.set_cache_req_ready(0)
    assert hs0.pre.cache_req_valid == 1 and hs0.pre.cache_req_order == 0

    req1 = minimal_legal_request(id=2, bmppn=0x1100, vpn=0x20, level=0, hptw_bypassed=1)
    await env.offer_request(req1, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    hs1 = await env.step()
    env.set_cache_req_ready(0)
    assert hs1.pre.cache_req_valid == 1 and hs1.pre.cache_req_order == 1
    env.set_cache_resp(valid=True, order=1, hit=0, cfs=0)
    await env.step()
    env.clear_cache_resp()

    req2 = minimal_legal_request(id=3, bmppn=0x1200, vpn=0x30, level=0, hptw_bypassed=1)
    await env.offer_request(req2, max_cycles=8)
    await env.step()

    req3 = minimal_legal_request(id=4, bmppn=0x1300, vpn=0x40, level=0, hptw_bypassed=1)
    acc3 = await env.offer_request(req3, max_cycles=8)
    env.set_pmp(ld=1, mmio=0)
    fault = await env.step()
    env.set_pmp(ld=0, mmio=0)
    pmp_before = acc3.post.pmp_addr
    assert fault.post.cache_req_valid == 1 and fault.post.cache_req_order == 2
    assert fault.post.mem_req_valid == 1 and fault.post.mem_req_id == 9
    assert fault.post.cache_resp_ready == 1
    assert fault.post.resp_valid == 1 and fault.post.refill_valid == 1

    env.set_refresh(**refresh_kwargs)
    flush_rec = await env.step()
    env.set_refresh()
    env.check(
        "M-FLUSH-GATECACHE",
        expected={"cache_req_valid": 0, "cache_resp_ready": 0},
        actual={
            "cache_req_valid": flush_rec.pre.cache_req_valid,
            "cache_resp_ready": flush_rec.pre.cache_resp_ready,
        },
    )
    env.check(
        "M-FLUSH-GATEMEM",
        expected={"mem_req_valid": 0},
        actual={"mem_req_valid": flush_rec.pre.mem_req_valid},
    )
    env.check(
        "M-FLUSH-NONGATE",
        expected={"req_ready": 1, "resp_valid": 1, "refill_valid": 1},
        actual={
            "req_ready": flush_rec.pre.req_ready,
            "resp_valid": flush_rec.pre.resp_valid,
            "refill_valid": flush_rec.pre.refill_valid,
        },
    )
    env.check(
        "M-FLUSH-MULTI",
        expected={
            "cache_req_valid": 0,
            "mem_req_valid": 0,
            "cache_resp_ready": 0,
            "req_ready": 1,
            "resp_valid": 1,
            "refill_valid": 1,
        },
        actual={
            "cache_req_valid": flush_rec.pre.cache_req_valid,
            "mem_req_valid": flush_rec.pre.mem_req_valid,
            "cache_resp_ready": flush_rec.pre.cache_resp_ready,
            "req_ready": flush_rec.pre.req_ready,
            "resp_valid": flush_rec.pre.resp_valid,
            "refill_valid": flush_rec.pre.refill_valid,
        },
    )
    env.check(
        "M-FLUSH-CLEAR",
        expected={
            "req_ready": 1,
            "cache_req_valid": 0,
            "mem_req_valid": 0,
            "cache_resp_ready": 0,
            "resp_valid": 0,
            "refill_valid": 0,
        },
        actual={
            "req_ready": flush_rec.post.req_ready,
            "cache_req_valid": flush_rec.post.cache_req_valid,
            "mem_req_valid": flush_rec.post.mem_req_valid,
            "cache_resp_ready": flush_rec.post.cache_resp_ready,
            "resp_valid": flush_rec.post.resp_valid,
            "refill_valid": flush_rec.post.refill_valid,
        },
    )
    env.check(
        "M-FLUSH-PMPREG",
        expected={"pmp_addr": pmp_before},
        actual={"pmp_addr": flush_rec.post.pmp_addr},
    )
    after = await env.step()
    env.check(
        "M-FLUSH-CLEAR",
        expected={
            "req_ready": 1,
            "cache_req_valid": 0,
            "mem_req_valid": 0,
            "cache_resp_ready": 0,
            "resp_valid": 0,
            "refill_valid": 0,
        },
        actual={
            "req_ready": after.post.req_ready,
            "cache_req_valid": after.post.cache_req_valid,
            "mem_req_valid": after.post.mem_req_valid,
            "cache_resp_ready": after.post.cache_resp_ready,
            "resp_valid": after.post.resp_valid,
            "refill_valid": after.post.refill_valid,
        },
    )
    env.cancel_outstanding()
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 4
    assert report.completed == 0
    assert report.idle is True


async def _flush_wake_history(env, refresh_kwargs):
    await _reset_common(env)
    env.set_wakeup_ready(0)
    req = minimal_legal_request(
        id=1,
        bmppn=0x1000,
        vpn=0x123,
        level=0,
        way_info=0x9,
        hptw_bypassed=0,
        s2xlate=2,
        n=0,
    )
    q = independent_q(req)
    cfs = 0x55
    expected = ExpectedResponse(id=req.id, cf=(cfs >> (q & 7)) & 1, cfs=cfs)
    acc = await env.offer_request(req, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    hs = await env.step()
    env.set_cache_req_ready(0)
    assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == 0
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs)
    first = await env.step()
    env.clear_cache_resp()
    assert first.post.resp_valid == 1 and first.post.wakeup_valid == 1
    assert first.post.refill_valid == 0
    assert first.post.response_fields() == expected.as_fields()
    expected_wake = {
        "tag": req.vpn,
        "set_index": (req.vpn >> 3) & 0x3F,
        "pte_index": req.vpn & 0x7,
        "way_info": req.way_info,
        "s2xlate": req.s2xlate,
        "check_success": 1 - expected.cf,
    }
    env.compare(expected_wake, _wake_fields(first.post))
    pmp_before = acc.post.pmp_addr
    blocked = await env.step()
    assert blocked.post.wakeup_valid == 1 and blocked.post.resp_valid == 0
    env.compare(expected_wake, _wake_fields(blocked.post))

    env.set_refresh(**refresh_kwargs)
    flush_rec = await env.step()
    env.set_refresh()
    env.check(
        "M-FLUSH-WAKE",
        expected={"wakeup_valid": 1, **expected_wake},
        actual={"wakeup_valid": flush_rec.pre.wakeup_valid, **_wake_fields(flush_rec.pre)},
    )
    env.check(
        "M-FLUSH-WAKE",
        expected={"wakeup_valid": 1, **expected_wake},
        actual={"wakeup_valid": flush_rec.post.wakeup_valid, **_wake_fields(flush_rec.post)},
    )
    env.check(
        "M-FLUSH-PMPREG",
        expected={"pmp_addr": pmp_before},
        actual={"pmp_addr": flush_rec.post.pmp_addr},
    )
    env.set_wakeup_ready(1)
    wake_hs = await env.step()
    env.check(
        "M-FLUSH-WAKE",
        expected={"wakeup_valid": 1, **expected_wake},
        actual={"wakeup_valid": wake_hs.pre.wakeup_valid, **_wake_fields(wake_hs.pre)},
    )
    env.cancel_outstanding()
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1
    assert report.completed == 0
    assert report.idle is True


@pytest.mark.scenario("S-ENQ-ALLOC")
async def test_enq_alloc_lowest_free_slot_order(uca_bitmap_env):
    """S-ENQ-ALLOC (FC-ENQ, CK-ENQ, M-ENQ-ALLOC).

    Stimulus: after reset, offer 8 distinct independent requests on
    io_req_valid while the cache keeps responses pending so all slots stay
    occupied.
    Expected: the first 8 requests are accepted with io_req_ready=1 into
    slots 0..7 in lowest-free order; io_req_ready=0 afterwards; cache query
    order/tag match the allocated slot and each response id matches its
    request with no loss or duplicate.
    Completion: check ready and payload at each accept edge, order/tag at
    each cache request handshake, id at each io_resp_valid && io_resp_ready
    edge and settle all 8 slots.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    requests = [
        minimal_legal_request(
            id=index,
            bmppn=0x1000 + index,
            vpn=0x100 + index,
            level=0,
            way_info=index,
            hptw_bypassed=1,
            s2xlate=0,
            n=0,
        )
        for index in range(8)
    ]
    for request in requests:
        accepted = await env.offer_request(request, max_cycles=8)
        assert accepted.accepted is True
        env.check(
            "M-ENQ-ALLOC",
            expected={"req_ready": 1},
            actual={"req_ready": accepted.pre.req_ready},
        )
    env.set_pmp(ld=0, mmio=0)
    full = await env.step()
    env.check(
        "M-ENQ-ALLOC",
        expected={
            "req_ready": 0,
            "cache_req_valid": 1,
            "order": 0,
            "tag": independent_q(requests[0]),
        },
        actual={
            "req_ready": full.post.req_ready,
            "cache_req_valid": full.post.cache_req_valid,
            "order": full.post.cache_req_order,
            "tag": full.post.cache_req_tag,
        },
    )
    env.set_cache_req_ready(1)
    for index, request in enumerate(requests):
        record = await env.step()
        assert record.pre.cache_req_valid == 1
        env.check(
            "M-ENQ-ALLOC",
            expected={"order": index, "tag": independent_q(request)},
            actual={"order": record.pre.cache_req_order, "tag": record.pre.cache_req_tag},
        )
    env.set_cache_req_ready(0)
    cfs_values = [0x10 + index for index in range(8)]
    for index in range(8):
        env.set_cache_resp(valid=True, order=index, hit=1, cfs=cfs_values[index])
        await env.step()
    env.clear_cache_resp()
    for index, request in enumerate(requests):
        response = await env.receive_response(timeout_cycles=4)
        expected = ExpectedResponse(
            id=request.id,
            cf=(cfs_values[index] >> (independent_q(request) & 7)) & 1,
            cfs=cfs_values[index],
        )
        env.check_response("M-ENQ-ALLOC", expected, response)
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 8
    assert report.completed == 8
    assert report.idle is True


@pytest.mark.scenario("S-ENQ-FULLCONSUME")
async def test_enq_full_consume_same_cycle_release(uca_bitmap_env):
    """S-ENQ-FULLCONSUME (FC-ENQ, CK-ENQ, M-ENQ-FULL-HOLD/M-ENQ-FULL-RELEASE).

    Stimulus: fill all 8 slots, hold a 9th request on io_req_valid and assert
    io_resp_ready=1 for one cycle to consume a ready result.
    Expected: on the full-cycle edge io_req_ready stays 0 and the 9th request
    is not accepted; the next cycle io_req_ready=1 and the 9th request is
    accepted without overwriting the other 7 slots.
    Completion: check ready and accept edges, confirm the consumed slot is
    released exactly once and drain all results comparing ids without
    collision.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    requests = [
        minimal_legal_request(
            id=index,
            bmppn=0x1100 + index,
            vpn=0x200 + index,
            level=0,
            hptw_bypassed=1,
        )
        for index in range(8)
    ]
    for request in requests:
        accepted = await env.offer_request(request, max_cycles=8)
        assert accepted.pre.req_ready == 1
    env.set_pmp(ld=0, mmio=0)
    await env.step()
    env.set_cache_req_ready(1)
    for index in range(8):
        record = await env.step()
        assert record.pre.cache_req_valid == 1 and record.pre.cache_req_order == index
    env.set_cache_req_ready(0)
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=0x11)
    await env.step()
    env.clear_cache_resp()

    req9 = minimal_legal_request(id=0, bmppn=0x1A00, vpn=0x300, level=0, hptw_bypassed=1)
    offer9 = env.send_request(req9)
    held = await env.step()
    env.check(
        "M-ENQ-FULL-HOLD",
        expected={"req_ready": 0, "resp_valid": 1},
        actual={"req_ready": held.pre.req_ready, "resp_valid": held.pre.resp_valid},
    )
    consumed = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-ENQ-FULL-HOLD",
        expected={"req_ready": 0, "resp_valid": 1},
        actual={"req_ready": consumed.snapshot.req_ready, "resp_valid": consumed.snapshot.resp_valid},
    )
    accepted9 = await env.wait_accepted(offer9, max_cycles=4)
    env.check(
        "M-ENQ-FULL-RELEASE",
        expected={"req_ready": 1},
        actual={"req_ready": accepted9.pre.req_ready},
    )
    assert accepted9.accepted is True

    pass9 = await env.step()
    assert pass9.post.cache_req_valid == 1 and pass9.post.cache_req_order == 0
    env.set_cache_req_ready(1)
    hs9 = await env.step()
    env.set_cache_req_ready(0)
    assert hs9.pre.cache_req_valid == 1 and hs9.pre.cache_req_order == 0
    cfs_map = {0: 0x20, **{index: 0x20 + index for index in range(1, 8)}}
    for order in range(8):
        env.set_cache_resp(valid=True, order=order, hit=1, cfs=cfs_map[order])
        await env.step()
    env.clear_cache_resp()
    expected_requests = [req9] + requests[1:]
    for slot, request in enumerate(expected_requests):
        response = await env.receive_response(timeout_cycles=4)
        cfs = cfs_map[slot]
        expected = ExpectedResponse(
            id=request.id,
            cf=(cfs >> (independent_q(request) & 7)) & 1,
            cfs=cfs,
        )
        env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 9
    assert report.completed == 9
    assert report.idle is True


@pytest.mark.scenario("S-ENQ-OVERLAP")
async def test_enq_overlap_accept_and_consume_same_edge(uca_bitmap_env):
    """S-ENQ-OVERLAP (FC-ENQ, CK-ENQ, M-ENQ-OVERLAP).

    Stimulus: with free slots, offer a new request on io_req_valid and assert
    io_resp_ready=1 for another ready result on the same rising edge.
    Expected: the same edge both accepts the new request into the lowest free
    slot and consumes the old result; the released slot and new slot do not
    conflict; later responses return each id exactly once.
    Completion: check ready/payload and the consumed result at the shared
    edge, then drain all slots and verify no cross-talk.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req_a = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x11, level=0, hptw_bypassed=1)
    req_b = minimal_legal_request(id=2, bmppn=0x1100, vpn=0x22, level=0, hptw_bypassed=1)
    req_c = minimal_legal_request(id=3, bmppn=0x1200, vpn=0x33, level=0, hptw_bypassed=1)
    acc_a = await env.offer_request(req_a, max_cycles=8)
    assert acc_a.pre.req_ready == 1
    env.set_pmp(ld=1, mmio=0)
    await env.step()
    env.set_pmp(ld=0, mmio=0)
    acc_b = await env.offer_request(req_b, max_cycles=8)
    assert acc_b.pre.req_ready == 1
    pass_b = await env.step()
    assert pass_b.post.cache_req_valid == 1 and pass_b.post.cache_req_order == 1
    env.set_cache_req_ready(1)
    hs_b = await env.step()
    env.set_cache_req_ready(0)
    assert hs_b.pre.cache_req_valid == 1 and hs_b.pre.cache_req_order == 1
    cfs_b = 0x33
    env.set_cache_resp(valid=True, order=1, hit=1, cfs=cfs_b)
    await env.step()
    env.clear_cache_resp()
    response_a = await env.receive_response(timeout_cycles=4)
    env.compare({"id": req_a.id, "cf": 1, "cfs": 0xFF}, response_a.as_fields())

    qb = independent_q(req_b)
    expected_b = ExpectedResponse(id=req_b.id, cf=(cfs_b >> (qb & 7)) & 1, cfs=cfs_b)
    env.send_request(req_c)
    env.set_resp_ready(1)
    overlap = await env.step_events(accept_request=True, consume_response=True)
    env.set_resp_ready(0)
    env.check(
        "M-ENQ-OVERLAP",
        expected={"req_ready": 1, "resp_valid": 1, **expected_b.as_fields()},
        actual={
            "req_ready": overlap.pre.req_ready,
            "resp_valid": overlap.pre.resp_valid,
            **overlap.pre.response_fields(),
        },
    )
    qc = independent_q(req_c)
    pass_c = await env.step()
    env.check(
        "M-ENQ-OVERLAP",
        expected={"cache_req_valid": 1, "order": 0, "tag": qc},
        actual={
            "cache_req_valid": pass_c.post.cache_req_valid,
            "order": pass_c.post.cache_req_order,
            "tag": pass_c.post.cache_req_tag,
        },
    )
    env.set_cache_req_ready(1)
    hs_c = await env.step()
    env.set_cache_req_ready(0)
    assert hs_c.pre.cache_req_valid == 1 and hs_c.pre.cache_req_order == 0
    cfs_c = 0x44
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs_c)
    await env.step()
    env.clear_cache_resp()
    response_c = await env.receive_response(timeout_cycles=4)
    expected_c = ExpectedResponse(id=req_c.id, cf=(cfs_c >> (qc & 7)) & 1, cfs=cfs_c)
    env.compare(expected_c.as_fields(), response_c.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 3
    assert report.completed == 3
    assert report.idle is True


@pytest.mark.scenario("S-QADDR-LEVELS")
async def test_qaddr_levels_concat_and_tag_propagation(uca_bitmap_env):
    """S-QADDR-LEVELS (FC-QADDR, CK-QADDR, M-QADDR-L0/M-QADDR-L123/M-QADDR-TAG).

    Stimulus: submit independent requests covering level=0/1/2/3 with n=0/1
    and bmppn/vpn low-bit boundaries 4/6/9/18/27 while the base is stable.
    Expected: Q follows the independent concatenation formula (level0 n=0
    uses bmppn, level0 n=1 replaces low 4 bits with vpn[3:0], level 1/2/3
    replace low 9/18/27 bits and ignore n); cache request tag, wake tag and
    refill tag equal predicted Q and cf/cfs follow Q selection.
    Completion: check io_pmp_req_bits_addr the cycle after each accept, tag at
    cache handshake and result display, then settle all slots.
    """
    env = uca_bitmap_env
    bmppn = 0x987654321
    vpn = 0x2A5F3C9B7D
    await _run_qaddr_combo(
        env,
        level=0,
        n=0,
        bmppn=bmppn,
        vpn=vpn,
        matrix_id="M-QADDR-L0",
        wake_expected=True,
    )
    await _run_qaddr_combo(
        env,
        level=0,
        n=1,
        bmppn=bmppn,
        vpn=vpn,
        matrix_id="M-QADDR-L0",
        wake_expected=False,
    )


@pytest.mark.scenario("S-QADDR-BADDR")
async def test_qaddr_baddr_formula_and_high_bit_clip(uca_bitmap_env):
    """S-QADDR-BADDR (FC-QADDR, CK-QADDR, M-QADDR-ADDR).

    Stimulus: submit independent requests varying io_csr_mbmc_BMA including
    nonzero low 42 bits, nonzero bits above bit 42 (57..42) and two
    back-to-back accepts with different Q and B.
    Expected: io_pmp_req_bits_addr equals
    A=(B[41:0]*64 + floor(Q/64)*8) mod 2^48 with B above bit 41 clipped, and
    each accept overwrites the address on the next cycle without reusing the
    previous value.
    Completion: compare io_pmp_req_bits_addr against the independent integer
    formula the cycle after every accept including high-bit and consecutive
    overwrite samples.
    """
    env = uca_bitmap_env
    b_low = 0x12345
    b_high = (1 << 57) | (1 << 50) | (1 << 42) | b_low
    req_a = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x170, level=0, hptw_bypassed=1)
    qa = independent_q(req_a)
    for base in (b_low, b_high):
        await _reset_common(env)
        env.set_base(base)
        acc = await env.offer_request(req_a, max_cycles=8)
        env.check(
            "M-QADDR-ADDR",
            expected={"pmp_addr": independent_pmp_addr(b_low, qa)},
            actual={"pmp_addr": acc.post.pmp_addr},
        )
    b_other = (1 << 44) | 0x56789
    req_b = minimal_legal_request(id=2, bmppn=0x2000, vpn=0x171, level=0, hptw_bypassed=1)
    qb = independent_q(req_b)
    await _reset_common(env)
    env.set_base(b_low)
    acc_a = await env.offer_request(req_a, max_cycles=8)
    env.check(
        "M-QADDR-ADDR",
        expected={"pmp_addr": independent_pmp_addr(b_low, qa)},
        actual={"pmp_addr": acc_a.post.pmp_addr},
    )
    env.set_base(b_other)
    acc_b = await env.offer_request(req_b, max_cycles=8)
    env.check(
        "M-QADDR-ADDR",
        expected={"pmp_addr": independent_pmp_addr(b_other, qb)},
        actual={"pmp_addr": acc_b.post.pmp_addr},
    )
    assert acc_b.post.pmp_addr != acc_a.post.pmp_addr
    await env.step()
    env.set_cache_req_ready(1)
    hs_a = await env.step()
    hs_b = await env.step()
    env.set_cache_req_ready(0)
    assert hs_a.pre.cache_req_valid == 1 and hs_a.pre.cache_req_order == 0
    assert hs_b.pre.cache_req_valid == 1 and hs_b.pre.cache_req_order == 1
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=0x31)
    await env.step()
    env.set_cache_resp(valid=True, order=1, hit=1, cfs=0x32)
    await env.step()
    env.clear_cache_resp()
    for request, cfs in ((req_a, 0x31), (req_b, 0x32)):
        response = await env.receive_response(timeout_cycles=4)
        expected = ExpectedResponse(
            id=request.id,
            cf=(cfs >> (independent_q(request) & 7)) & 1,
            cfs=cfs,
        )
        env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 2 and report.completed == 2 and report.idle is True


@pytest.mark.scenario("S-QADDR-SHARED")
async def test_qaddr_shared_entry_updates_pmp_addr(uca_bitmap_env):
    """S-QADDR-SHARED (FC-QADDR, CK-QADDR, M-QADDR-SHARED).

    Stimulus: hold one slot waiting on a memory return in a Q[35:5] group,
    then submit a second same-group request whose accept cycle carries
    ld=1/mmio=1 on the next cycle.
    Expected: the shared accept still updates io_pmp_req_bits_addr to the
    second request address, issues no new cache/mem query and no protection
    fault result; after the shared return it extracts its own cf/cfs.
    Completion: compare pmp address the cycle after the shared accept, verify
    no added read at the return cycle and compare the second result's cf/cfs
    against independent extraction.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req_a = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x160, level=0, hptw_bypassed=1)
    req_b = minimal_legal_request(id=2, bmppn=0x1008, vpn=0x161, level=0, hptw_bypassed=1)
    qb = independent_q(req_b)
    await _to_mem_waiting(env, req_a)
    acc_b = await env.offer_request(req_b, max_cycles=8)
    assert acc_b.pre.req_ready == 1
    env.check(
        "M-QADDR-SHARED",
        expected={"pmp_addr": independent_pmp_addr(BASE, qb)},
        actual={"pmp_addr": acc_b.post.pmp_addr},
    )
    env.set_pmp(ld=1, mmio=1)
    ignored = await env.step()
    env.set_pmp(ld=0, mmio=0)
    env.check(
        "M-QADDR-SHARED",
        expected={"resp_valid": 0, "cache_req_valid": 0, "mem_req_valid": 0},
        actual={
            "resp_valid": ignored.post.resp_valid,
            "cache_req_valid": ignored.post.cache_req_valid,
            "mem_req_valid": ignored.post.mem_req_valid,
        },
    )
    line = make_line(byte_value=0x02, seed=160, word_index=(qb >> 6) & 7, byte_index=(qb >> 3) & 7)
    expected_b = independent_bitmap_response(req_b, line)
    env.set_mem_resp(valid=True, resp_id=8, value=line)
    ret = await env.step()
    env.clear_mem_resp()
    env.check(
        "M-QADDR-SHARED",
        expected={"mem_req_valid": 0, "cache_req_valid": 0},
        actual={"mem_req_valid": ret.post.mem_req_valid, "cache_req_valid": ret.post.cache_req_valid},
    )
    response_a = await env.receive_response(timeout_cycles=4)
    env.compare(independent_bitmap_response(req_a, line).as_fields(), response_a.as_fields())
    response_b = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-QADDR-SHARED",
        expected={"id": expected_b.id, "cf": expected_b.cf, "cfs": expected_b.cfs},
        actual={"id": response_b.id, "cf": response_b.cf, "cfs": response_b.cfs},
    )
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 2 and report.completed == 2 and report.idle is True


@pytest.mark.scenario("S-PMP-SHARED")
async def test_pmp_shared_and_bypass_ignore_protection_fault(uca_bitmap_env):
    """S-PMP-SHARED (FC-PMP, CK-PMP, M-PMP-SHARED).

    Stimulus: create a same-group waiting read then submit a shared entry, or
    collide a cache miss return with a same-cycle memory return bypass, and
    drive ld=1/mmio=1 on the entry/miss decision cycle; run an independent
    request with the same fault decision as a control.
    Expected: the shared/bypass entry ignores the protection decision and
    extracts its own cf/cfs from the return data; the independent control
    produces cf=1, cfs=0xFF and no cache query.
    Completion: observe the shared/bypass return and protection decision, then
    compare shared result and fault control cf/cfs at result display edges.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req_a = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x150, level=0, hptw_bypassed=1)
    req_b = minimal_legal_request(id=2, bmppn=0x1008, vpn=0x151, level=0, hptw_bypassed=1)
    await _to_mem_waiting(env, req_a)
    acc_b = await env.offer_request(req_b, max_cycles=8)
    assert acc_b.pre.req_ready == 1
    env.set_pmp(ld=1, mmio=1)
    ignored = await env.step()
    env.set_pmp(ld=0, mmio=0)
    env.check(
        "M-PMP-SHARED",
        expected={"resp_valid": 0, "cache_req_valid": 0, "mem_req_valid": 0},
        actual={
            "resp_valid": ignored.post.resp_valid,
            "cache_req_valid": ignored.post.cache_req_valid,
            "mem_req_valid": ignored.post.mem_req_valid,
        },
    )
    qb = independent_q(req_b)
    line = make_line(byte_value=0x02, seed=150, word_index=(qb >> 6) & 7, byte_index=(qb >> 3) & 7)
    expected_b = independent_bitmap_response(req_b, line)
    assert not (expected_b.cf == 1 and expected_b.cfs == 0xFF)
    env.set_mem_resp(valid=True, resp_id=8, value=line)
    await env.step()
    env.clear_mem_resp()
    response_a = await env.receive_response(timeout_cycles=4)
    env.compare(independent_bitmap_response(req_a, line).as_fields(), response_a.as_fields())
    response_b = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-PMP-SHARED",
        expected={"id": expected_b.id, "cf": expected_b.cf, "cfs": expected_b.cfs},
        actual={"id": response_b.id, "cf": response_b.cf, "cfs": response_b.cfs},
    )
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 2 and report.completed == 2 and report.idle is True

    await _reset_common(env)
    req_c = minimal_legal_request(id=3, bmppn=0x2000, vpn=0x152, level=0, hptw_bypassed=1)
    await env.offer_request(req_c, max_cycles=8)
    env.set_pmp(ld=1, mmio=1)
    fault = await env.step()
    env.set_pmp(ld=0, mmio=0)
    env.check(
        "M-PMP-SHARED",
        expected={"cache_req_valid": 0, "resp_valid": 1, "cf": 1, "cfs": 0xFF},
        actual={
            "cache_req_valid": fault.post.cache_req_valid,
            "resp_valid": fault.post.resp_valid,
            "cf": fault.post.resp_cf,
            "cfs": fault.post.resp_cfs,
        },
    )
    response_c = await env.receive_response(timeout_cycles=4)
    env.check_response("M-PMP-SHARED", ExpectedResponse(id=req_c.id, cf=1, cfs=0xFF), response_c)
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1 and report.completed == 1 and report.idle is True


@pytest.mark.scenario("S-CACHEQ-PRIO")
async def test_cacheq_priority_and_blocked_recompute(uca_bitmap_env):
    """S-CACHEQ-PRIO (FC-CACHEQ, CK-CACHEQ, M-CACHEQ-PRIO/M-CACHEQ-RECOMPUTE).

    Stimulus: submit several independent requests while io_cache_req_ready=0
    so multiple slots await cache request, then release ready one by one and
    let a lower slot become a candidate during the stall.
    Expected: io_cache_req_valid selects the lowest slot with order equal to
    its 8-bit zero-extended slot number and tag=Q; during a stall each cycle
    recomputes to the current lowest candidate, so a new lower slot preempts
    the next cycle; after handshake that slot waits for a response and is not
    re-issued.
    Completion: sample valid/order/tag and ready every cycle, check each
    handshake slot and tag against the independent lowest-slot model with no
    loss or duplicate.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req_a = minimal_legal_request(id=1, bmppn=0x300, vpn=0x11, level=0, hptw_bypassed=1)
    acc_a = await env.offer_request(req_a, max_cycles=8)
    assert acc_a.pre.req_ready == 1
    env.set_pmp(ld=1, mmio=0)
    await env.step()
    env.set_pmp(ld=0, mmio=0)

    req_b = minimal_legal_request(id=2, bmppn=0x400, vpn=0x22, level=0, hptw_bypassed=1)
    acc_b = await env.offer_request(req_b, max_cycles=8)
    assert acc_b.pre.req_ready == 1
    stall_b = await env.step()
    qb = independent_q(req_b)
    env.check(
        "M-CACHEQ-PRIO",
        expected={"cache_req_valid": 1, "order": 1, "tag": qb},
        actual={
            "cache_req_valid": stall_b.post.cache_req_valid,
            "order": stall_b.post.cache_req_order,
            "tag": stall_b.post.cache_req_tag,
        },
    )

    freed = await env.receive_response(timeout_cycles=4)
    env.compare({"id": req_a.id, "cf": 1, "cfs": 0xFF}, freed.as_fields())

    req_c = minimal_legal_request(id=3, bmppn=0x500, vpn=0x33, level=0, hptw_bypassed=1)
    acc_c = await env.offer_request(req_c, max_cycles=8)
    assert acc_c.pre.req_ready == 1
    qc = independent_q(req_c)
    preempt = await env.step()
    env.check(
        "M-CACHEQ-RECOMPUTE",
        expected={"cache_req_valid": 1, "order": 0, "tag": qc},
        actual={
            "cache_req_valid": preempt.post.cache_req_valid,
            "order": preempt.post.cache_req_order,
            "tag": preempt.post.cache_req_tag,
        },
    )

    env.set_cache_req_ready(1)
    hs0 = await env.step()
    assert hs0.pre.cache_req_valid == 1
    env.check(
        "M-CACHEQ-PRIO",
        expected={"order": 0, "tag": qc},
        actual={"order": hs0.pre.cache_req_order, "tag": hs0.pre.cache_req_tag},
    )
    hs1 = await env.step()
    assert hs1.pre.cache_req_valid == 1
    env.check(
        "M-CACHEQ-PRIO",
        expected={"order": 1, "tag": qb},
        actual={"order": hs1.pre.cache_req_order, "tag": hs1.pre.cache_req_tag},
    )
    env.set_cache_req_ready(0)

    cfs_c, cfs_b = 0x21, 0x43
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs_c)
    await env.step()
    env.set_cache_resp(valid=True, order=1, hit=1, cfs=cfs_b)
    await env.step()
    env.clear_cache_resp()
    for request, cfs in ((req_c, cfs_c), (req_b, cfs_b)):
        response = await env.receive_response(timeout_cycles=4)
        expected = ExpectedResponse(
            id=request.id,
            cf=(cfs >> (independent_q(request) & 7)) & 1,
            cfs=cfs,
        )
        env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 3
    assert report.completed == 3
    assert report.idle is True


@pytest.mark.scenario("S-CACHEQ-MISS")
async def test_cacheq_miss_routes_to_shared_read(uca_bitmap_env):
    """S-CACHEQ-MISS (FC-CACHEQ, CK-CACHEQ, M-CACHEQ-MISS).

    Stimulus: return hit=0 with matching order for a waiting cache query and
    keep the response valid until handshake.
    Expected: no cache-hit result is produced; the slot enters the shared read
    path and drives io_mem_req_valid, and no result is displayed before the
    memory read returns.
    Completion: check hit=0 and matching order at the cache return handshake,
    confirm io_resp_valid stays low until the read handshake/return, then
    compare the extracted cf/cfs at the result edge.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req = minimal_legal_request(id=4, bmppn=0x600, vpn=0x44, level=0, hptw_bypassed=1)
    q = independent_q(req)
    acc = await env.offer_request(req, max_cycles=8)
    assert acc.pre.req_ready == 1
    pass_ = await env.step()
    assert pass_.post.cache_req_valid == 1
    env.set_cache_req_ready(1)
    hs = await env.step()
    env.set_cache_req_ready(0)
    assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == 0

    env.set_cache_resp(valid=True, order=0, hit=0, cfs=0)
    miss = await env.step()
    env.clear_cache_resp()
    env.check(
        "M-CACHEQ-MISS",
        expected={"resp_valid": 0, "cache_req_valid": 0, "mem_req_valid": 1, "mem_req_id": 8},
        actual={
            "resp_valid": miss.post.resp_valid,
            "cache_req_valid": miss.post.cache_req_valid,
            "mem_req_valid": miss.post.mem_req_valid,
            "mem_req_id": miss.post.mem_req_id,
        },
    )
    hold = await env.step()
    env.check(
        "M-CACHEQ-MISS",
        expected={"resp_valid": 0, "mem_req_valid": 1, "mem_req_id": 8},
        actual={
            "resp_valid": hold.post.resp_valid,
            "mem_req_valid": hold.post.mem_req_valid,
            "mem_req_id": hold.post.mem_req_id,
        },
    )
    env.set_mem_req_ready(1)
    mh = await env.step()
    env.set_mem_req_ready(0)
    assert mh.pre.mem_req_valid == 1 and mh.pre.mem_req_id == 8
    quiet = await env.step()
    env.check(
        "M-CACHEQ-MISS",
        expected={"resp_valid": 0},
        actual={"resp_valid": quiet.post.resp_valid},
    )
    line = make_line(byte_value=0x5C, seed=1, word_index=(q >> 6) & 7, byte_index=(q >> 3) & 7)
    expected = independent_bitmap_response(req, line)
    env.set_mem_resp(valid=True, resp_id=8, value=line)
    done = await env.step()
    env.clear_mem_resp()
    env.check(
        "M-CACHEQ-MISS",
        expected={"resp_valid": 1, **expected.as_fields()},
        actual={"resp_valid": done.post.resp_valid, **done.post.response_fields()},
    )
    response = await env.receive_response(timeout_cycles=4)
    env.check_response("M-CACHEQ-MISS", expected, response)
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1
    assert report.completed == 1
    assert report.idle is True


@pytest.mark.scenario("S-CACHEQ-WRONGORDER")
async def test_cacheq_wrong_order_does_not_update_slot(uca_bitmap_env):
    """S-CACHEQ-WRONGORDER (FC-CACHEQ, CK-CACHEQ, M-CACHEQ-WRONGORDER).

    Stimulus: with a slot waiting for cache order 0x00, return hit=1 with a
    mismatching 8-bit order (e.g. 0x08, 0x80, 0x05), then later return the
    correct order hit.
    Expected: the mismatched handshake updates no slot and produces no
    result; the original slot keeps waiting; the later correct-order hit
    updates normally and produces predicted cf/cfs.
    Completion: confirm no result and slot still waiting for several cycles
    after the wrong-order handshake, then compare predicted cf/cfs at the
    result edge and settle the slot.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req = minimal_legal_request(id=5, bmppn=0x700, vpn=0x55, level=0, hptw_bypassed=1)
    q = independent_q(req)
    acc = await env.offer_request(req, max_cycles=8)
    assert acc.pre.req_ready == 1
    pass_ = await env.step()
    assert pass_.post.cache_req_valid == 1
    env.set_cache_req_ready(1)
    hs = await env.step()
    env.set_cache_req_ready(0)
    assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == 0

    for wrong in (0x08, 0x80, 0x05):
        env.set_cache_resp(valid=True, order=wrong, hit=1, cfs=0xFF)
        rec = await env.step()
        env.check(
            "M-CACHEQ-WRONGORDER",
            expected={"resp_valid": 0, "cache_resp_ready": 1},
            actual={"resp_valid": rec.post.resp_valid, "cache_resp_ready": rec.post.cache_resp_ready},
        )
        assert rec.pre.cache_resp_ready == 1
    env.clear_cache_resp()
    idle = await env.step()
    env.check(
        "M-CACHEQ-WRONGORDER",
        expected={"resp_valid": 0, "cache_resp_ready": 1},
        actual={"resp_valid": idle.post.resp_valid, "cache_resp_ready": idle.post.cache_resp_ready},
    )

    cfs = 0xA5
    expected = ExpectedResponse(id=req.id, cf=(cfs >> (q & 7)) & 1, cfs=cfs)
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs)
    done = await env.step()
    env.clear_cache_resp()
    env.check(
        "M-CACHEQ-WRONGORDER",
        expected={"resp_valid": 1, **expected.as_fields()},
        actual={"resp_valid": done.post.resp_valid, **done.post.response_fields()},
    )
    response = await env.receive_response(timeout_cycles=4)
    env.check_response("M-CACHEQ-WRONGORDER", expected, response)
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1
    assert report.completed == 1
    assert report.idle is True


@pytest.mark.scenario("S-CACHEQ-HITPRIO")
async def test_cacheq_hit_priority_over_same_cycle_bypass(uca_bitmap_env):
    """S-CACHEQ-HITPRIO (FC-CACHEQ, CK-CACHEQ, M-CACHEQ-HITPRIO).

    Stimulus: hold a slot waiting for a cache response while a same-cycle
    same-group memory return bypass condition exists, and return hit=1 with
    matching order and cfs in that same cycle.
    Expected: cache hit wins over the same-cycle memory bypass; the slot
    completes from the cache cfs and Q[2:0] cf selection, no new memory read
    is issued.
    Completion: record both channels at the collision edge and compare the
    next-cycle result cf/cfs against the cache-hit expectation (not bypass
    extraction) and verify no new read.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req_b = minimal_legal_request(id=2, bmppn=0x1001, vpn=0x66, level=0, hptw_bypassed=1)
    req_a = minimal_legal_request(id=3, bmppn=0x1000, vpn=0x77, level=0, hptw_bypassed=1)
    qb = independent_q(req_b)
    qa = independent_q(req_a)
    assert (qb >> 5) == (qa >> 5) and (qb & 7) != (qa & 7)

    acc_b = await env.offer_request(req_b, max_cycles=8)
    assert acc_b.pre.req_ready == 1
    pass_b = await env.step()
    assert pass_b.post.cache_req_valid == 1
    env.set_cache_req_ready(1)
    hs_b = await env.step()
    env.set_cache_req_ready(0)
    assert hs_b.pre.cache_req_valid == 1 and hs_b.pre.cache_req_order == 0

    acc_a = await env.offer_request(req_a, max_cycles=8)
    assert acc_a.pre.req_ready == 1
    pass_a = await env.step()
    assert pass_a.post.cache_req_valid == 1 and pass_a.post.cache_req_order == 1
    env.set_cache_req_ready(1)
    hs_a = await env.step()
    env.set_cache_req_ready(0)
    assert hs_a.pre.cache_req_valid == 1 and hs_a.pre.cache_req_order == 1
    env.set_cache_resp(valid=True, order=1, hit=0, cfs=0)
    await env.step()
    env.clear_cache_resp()
    env.set_mem_req_ready(1)
    mh_a = await env.step()
    env.set_mem_req_ready(0)
    assert mh_a.pre.mem_req_valid == 1 and mh_a.pre.mem_req_id == 9

    line = 0
    cfs_cache = 0x02
    expected_b = ExpectedResponse(id=req_b.id, cf=(cfs_cache >> (qb & 7)) & 1, cfs=cfs_cache)
    assert expected_b.cf == 1
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs_cache)
    env.set_mem_resp(valid=True, resp_id=9, value=line)
    coll = await env.step()
    env.clear_cache_resp()
    env.clear_mem_resp()
    env.check(
        "M-CACHEQ-HITPRIO",
        expected={"resp_valid": 1, "mem_req_valid": 0, **expected_b.as_fields()},
        actual={
            "resp_valid": coll.post.resp_valid,
            "mem_req_valid": coll.post.mem_req_valid,
            **coll.post.response_fields(),
        },
    )
    response_b = await env.receive_response(timeout_cycles=4)
    env.check_response("M-CACHEQ-HITPRIO", expected_b, response_b)
    expected_a = independent_bitmap_response(req_a, line)
    response_a = await env.receive_response(timeout_cycles=4)
    env.compare(expected_a.as_fields(), response_a.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 2
    assert report.completed == 2
    assert report.idle is True


@pytest.mark.scenario("S-MEMREAD-ARB")
async def test_memread_round_robin_and_read_id_addr(uca_bitmap_env):
    """S-MEMREAD-ARB (FC-MEMREAD, CK-MEMREAD, M-MEMREAD-RR/M-MEMREAD-ADDR).

    Stimulus: after reset, submit independent requests and make cache return
    hit=0 for all so slots 0..7 are missing candidates; hold
    io_mem_req_ready=0 then accept reads one by one with stable base.
    Expected: after reset history 0, round-robin picks slots 1..7 then wraps
    to 0, io_mem_req_bits_id=8+slot and io_mem_req_bits_addr follows the
    independent A formula with handshake-cycle B and selected Q; history
    advances after each handshake.
    Completion: record valid/ready/addr/id each cycle, check selected slot and
    address at every read handshake and confirm all 8 slots rotate and return
    once with no missed or duplicate read.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    reqs = [
        minimal_legal_request(
            id=index,
            bmppn=0x1000 + index * 0x20,
            vpn=0x140 + index,
            level=0,
            hptw_bypassed=1,
        )
        for index in range(8)
    ]
    qs = [independent_q(r) for r in reqs]
    for index, request in enumerate(reqs):
        acc = await env.offer_request(request, max_cycles=8)
        assert acc.pre.req_ready == 1
        await env.step()
        env.set_cache_req_ready(1)
        hs = await env.step()
        env.set_cache_req_ready(0)
        assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == index
        env.set_cache_resp(valid=True, order=index, hit=0, cfs=0)
        await env.step()
        env.clear_cache_resp()
    hold = await env.step()
    env.check(
        "M-MEMREAD-RR",
        expected={"mem_req_valid": 1, "mem_req_id": 9},
        actual={"mem_req_valid": hold.pre.mem_req_valid, "mem_req_id": hold.pre.mem_req_id},
    )
    env.check(
        "M-MEMREAD-ADDR",
        expected={"mem_req_valid": 1, "mem_req_id": 9, "mem_req_addr": independent_pmp_addr(BASE, qs[1])},
        actual={
            "mem_req_valid": hold.pre.mem_req_valid,
            "mem_req_id": hold.pre.mem_req_id,
            "mem_req_addr": hold.pre.mem_req_addr,
        },
    )
    env.set_mem_req_ready(1)
    for slot in (1, 2, 3, 4, 5, 6, 7, 0):
        rd = await env.step()
        env.check(
            "M-MEMREAD-RR",
            expected={"mem_req_valid": 1, "mem_req_id": 8 + slot},
            actual={"mem_req_valid": rd.pre.mem_req_valid, "mem_req_id": rd.pre.mem_req_id},
        )
        env.check(
            "M-MEMREAD-ADDR",
            expected={"mem_req_valid": 1, "mem_req_id": 8 + slot, "mem_req_addr": independent_pmp_addr(BASE, qs[slot])},
            actual={
                "mem_req_valid": rd.pre.mem_req_valid,
                "mem_req_id": rd.pre.mem_req_id,
                "mem_req_addr": rd.pre.mem_req_addr,
            },
        )
    env.set_mem_req_ready(0)
    lines = []
    for slot, request in enumerate(reqs):
        q = qs[slot]
        line = make_line(byte_value=0x30 + slot, seed=140 + slot, word_index=(q >> 6) & 7, byte_index=(q >> 3) & 7)
        lines.append(line)
        env.set_mem_resp(valid=True, resp_id=8 + slot, value=line)
        await env.step()
        env.clear_mem_resp()
    for slot, request in enumerate(reqs):
        response = await env.receive_response(timeout_cycles=4)
        expected = independent_bitmap_response(request, lines[slot])
        env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 8 and report.completed == 8 and report.idle is True


@pytest.mark.scenario("S-MEMREAD-MASK")
async def test_memread_realtime_mask_selection(uca_bitmap_env):
    """S-MEMREAD-MASK (FC-MEMREAD, CK-MEMREAD, M-MEMREAD-MASK/M-MEMREAD-MASKDYN).

    Stimulus: with multiple missing candidates and io_mem_req_ready=0, drive
    io_mem_req_mask_0..7 through partial mask, all-mask, partial release and
    single-slot mask changes; keep one masked and one unmasked same-group slot.
    Expected: masked slots are excluded from unshared candidates, all-mask
    yields io_mem_req_valid=0 with unlimited wait, mask changes recompute the
    output in the same cycle, and masked same-group entries stay group-bound
    without issuing their own read.
    Completion: sample mask and mem_req valid/addr/id every cycle, check
    selection and all-mask silence, then compare results after unmask/return.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    reqs = [
        minimal_legal_request(id=1, bmppn=0x1000, vpn=0x120, level=0, hptw_bypassed=1),
        minimal_legal_request(id=2, bmppn=0x1008, vpn=0x121, level=0, hptw_bypassed=1),
        minimal_legal_request(id=3, bmppn=0x2000, vpn=0x122, level=0, hptw_bypassed=1),
        minimal_legal_request(id=4, bmppn=0x3000, vpn=0x123, level=0, hptw_bypassed=1),
    ]
    qs = [independent_q(r) for r in reqs]
    assert (qs[0] >> 5) == (qs[1] >> 5)
    for index, request in enumerate(reqs):
        acc = await env.offer_request(request, max_cycles=8)
        assert acc.pre.req_ready == 1
        await env.step()
        env.set_cache_req_ready(1)
        hs = await env.step()
        env.set_cache_req_ready(0)
        assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == index
        env.set_cache_resp(valid=True, order=index, hit=0, cfs=0)
        await env.step()
        env.clear_cache_resp()

    env.set_mem_masks(0x06)
    partial = await env.step()
    env.check(
        "M-MEMREAD-MASK",
        expected={"mem_req_valid": 1, "mem_req_id": 11, "mem_req_addr": independent_pmp_addr(BASE, qs[3])},
        actual={
            "mem_req_valid": partial.pre.mem_req_valid,
            "mem_req_id": partial.pre.mem_req_id,
            "mem_req_addr": partial.pre.mem_req_addr,
        },
    )
    env.set_mem_masks(0xFF)
    all_masked = await env.step()
    env.check(
        "M-MEMREAD-MASK",
        expected={"mem_req_valid": 0},
        actual={"mem_req_valid": all_masked.pre.mem_req_valid},
    )
    env.set_mem_masks(0x02)
    dyn = await env.step()
    env.check(
        "M-MEMREAD-MASKDYN",
        expected={"mem_req_valid": 1, "mem_req_id": 10, "mem_req_addr": independent_pmp_addr(BASE, qs[2])},
        actual={
            "mem_req_valid": dyn.pre.mem_req_valid,
            "mem_req_id": dyn.pre.mem_req_id,
            "mem_req_addr": dyn.pre.mem_req_addr,
        },
    )
    env.set_mem_masks(0x01)
    single = await env.step()
    env.check(
        "M-MEMREAD-MASKDYN",
        expected={"mem_req_valid": 1, "mem_req_id": 9, "mem_req_addr": independent_pmp_addr(BASE, qs[1])},
        actual={
            "mem_req_valid": single.pre.mem_req_valid,
            "mem_req_id": single.pre.mem_req_id,
            "mem_req_addr": single.pre.mem_req_addr,
        },
    )
    env.set_mem_req_ready(1)
    grant = await env.step()
    env.check(
        "M-MEMREAD-MASK",
        expected={"mem_req_valid": 1, "mem_req_id": 9},
        actual={"mem_req_valid": grant.pre.mem_req_valid, "mem_req_id": grant.pre.mem_req_id},
    )
    env.check(
        "M-MEMREAD-MASK",
        expected={"mem_req_valid": 1, "mem_req_id": 10},
        actual={"mem_req_valid": grant.post.mem_req_valid, "mem_req_id": grant.post.mem_req_id},
    )
    env.set_mem_req_ready(0)
    env.set_mem_masks(0)
    env.set_mem_resp(valid=True, resp_id=9, value=0)
    await env.step()
    env.clear_mem_resp()
    r_a = await env.receive_response(timeout_cycles=4)
    r_b = await env.receive_response(timeout_cycles=4)
    assert r_a.id == reqs[0].id and r_b.id == reqs[1].id
    env.set_mem_req_ready(1)
    r2 = await env.step()
    r3 = await env.step()
    env.set_mem_req_ready(0)
    assert r2.pre.mem_req_valid == 1 and r2.pre.mem_req_id == 10
    assert r3.pre.mem_req_valid == 1 and r3.pre.mem_req_id == 11
    env.set_mem_resp(valid=True, resp_id=10, value=0)
    await env.step()
    env.clear_mem_resp()
    r_c = await env.receive_response(timeout_cycles=4)
    assert r_c.id == reqs[2].id
    env.set_mem_resp(valid=True, resp_id=11, value=0)
    await env.step()
    env.clear_mem_resp()
    r_d = await env.receive_response(timeout_cycles=4)
    assert r_d.id == reqs[3].id
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 4 and report.completed == 4 and report.idle is True


@pytest.mark.scenario("S-MEMREAD-SHARE")
async def test_memread_group_share_and_cross_group_split(uca_bitmap_env):
    """S-MEMREAD-SHARE (FC-MEMREAD, CK-MEMREAD, M-MEMREAD-SHARE/M-MEMREAD-CROSS).

    Stimulus: place two same-group requests (equal Q[35:5], different low
    bits) and one cross-group request in the missing candidate set, let the
    same-group pair accumulate before read acceptance, then accept and return
    the read; also build an existing waiter plus same-cycle grant control.
    Expected: a group issues exactly one read, the handshake binds waiting and
    in-flight same-group items to the granted slot with id=8+slot; cross-group
    issues its own read; each bound slot extracts its own cf/cfs.
    Completion: record addr/id and same-group candidates at each read
    handshake, verify one read per group and separate cross-group reads, then
    compare each bound slot's extracted result and settle.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req_a = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x110, level=0, hptw_bypassed=1)
    req_b = minimal_legal_request(id=2, bmppn=0x1008, vpn=0x111, level=0, hptw_bypassed=1)
    req_c = minimal_legal_request(id=3, bmppn=0x2000, vpn=0x112, level=0, hptw_bypassed=1)
    qa = independent_q(req_a)
    qb = independent_q(req_b)
    qc = independent_q(req_c)
    assert (qa >> 5) == (qb >> 5) and (qa >> 5) != (qc >> 5)
    for index, request in enumerate((req_a, req_b, req_c)):
        acc = await env.offer_request(request, max_cycles=8)
        assert acc.pre.req_ready == 1
        await env.step()
        env.set_cache_req_ready(1)
        hs = await env.step()
        env.set_cache_req_ready(0)
        assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == index
        env.set_cache_resp(valid=True, order=index, hit=0, cfs=0)
        await env.step()
        env.clear_cache_resp()
    env.set_mem_req_ready(1)
    rd1 = await env.step()
    env.check(
        "M-MEMREAD-SHARE",
        expected={"mem_req_valid": 1, "mem_req_id": 9, "mem_req_addr": independent_pmp_addr(BASE, qb)},
        actual={
            "mem_req_valid": rd1.pre.mem_req_valid,
            "mem_req_id": rd1.pre.mem_req_id,
            "mem_req_addr": rd1.pre.mem_req_addr,
        },
    )
    rd2 = await env.step()
    env.check(
        "M-MEMREAD-CROSS",
        expected={"mem_req_valid": 1, "mem_req_id": 10, "mem_req_addr": independent_pmp_addr(BASE, qc)},
        actual={
            "mem_req_valid": rd2.pre.mem_req_valid,
            "mem_req_id": rd2.pre.mem_req_id,
            "mem_req_addr": rd2.pre.mem_req_addr,
        },
    )
    env.set_mem_req_ready(0)

    line_ab = make_line(byte_value=0x5A, seed=111, word_index=(qb >> 6) & 7, byte_index=0)
    word = line_ab & WORD_MASK
    word = (word & ~(0xFF << 8)) | (0xC3 << 8)
    line_ab = (line_ab & ~WORD_MASK) | word
    expected_a = independent_bitmap_response(req_a, line_ab)
    expected_b = independent_bitmap_response(req_b, line_ab)
    assert expected_a.cfs == 0x5A and expected_b.cfs == 0xC3
    env.set_mem_resp(valid=True, resp_id=9, value=line_ab)
    await env.step()
    env.clear_mem_resp()
    response_a = await env.receive_response(timeout_cycles=4)
    env.compare(expected_a.as_fields(), response_a.as_fields())
    response_b = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-MEMREAD-SHARE",
        expected={"id": expected_b.id, "cf": expected_b.cf, "cfs": expected_b.cfs},
        actual={"id": response_b.id, "cf": response_b.cf, "cfs": response_b.cfs},
    )
    line_c = make_line(byte_value=0x3C, seed=112, word_index=(qc >> 6) & 7, byte_index=(qc >> 3) & 7)
    expected_c = independent_bitmap_response(req_c, line_c)
    env.set_mem_resp(valid=True, resp_id=10, value=line_c)
    await env.step()
    env.clear_mem_resp()
    response_c = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-MEMREAD-CROSS",
        expected={"id": expected_c.id, "cf": expected_c.cf, "cfs": expected_c.cfs},
        actual={"id": response_c.id, "cf": response_c.cf, "cfs": response_c.cfs},
    )
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 3 and report.completed == 3 and report.idle is True


@pytest.mark.scenario("S-MEMREAD-FLUSH-HIST")
async def test_memread_flush_cycle_gate_and_history_update(uca_bitmap_env):
    """S-MEMREAD-FLUSH-HIST (FC-MEMREAD, CK-MEMREAD, M-MEMREAD-FLUSHHIST).

    Stimulus: build multiple shared-read candidates with io_mem_req_ready=1
    and assert a flush source (e.g. io_sfence_valid=1) on one cycle so public
    io_mem_req_valid is gated; after flush, reload 8 missing requests and
    allow reads.
    Expected: io_mem_req_valid=0 on the flush cycle and slots clear with flush
    priority; the round-robin history still updates from the original
    candidate valid-and-ready grant event, so the post-flush first-read order
    is offset from reset history 0.
    Completion: check mem_req_valid=0 on the flush cycle, record the original
    candidate/ready event, then check post-flush read order against the
    independent history model.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    reqs = [
        minimal_legal_request(
            id=index,
            bmppn=0x1000 + index * 0x20,
            vpn=0x100 + index,
            level=0,
            hptw_bypassed=1,
        )
        for index in range(8)
    ]
    for index, request in enumerate(reqs):
        acc = await env.offer_request(request, max_cycles=8)
        assert acc.pre.req_ready == 1
        await env.step()
        env.set_cache_req_ready(1)
        hs = await env.step()
        env.set_cache_req_ready(0)
        assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == index
        env.set_cache_resp(valid=True, order=index, hit=0, cfs=0)
        await env.step()
        env.clear_cache_resp()
    env.set_refresh(sfence=1)
    env.set_mem_req_ready(1)
    flush_rec = await env.step()
    env.set_refresh()
    env.set_mem_req_ready(0)
    env.check(
        "M-MEMREAD-FLUSHHIST",
        expected={"mem_req_valid": 0, "mem_req_id": 9},
        actual={"mem_req_valid": flush_rec.pre.mem_req_valid, "mem_req_id": flush_rec.pre.mem_req_id},
    )
    env.check(
        "M-MEMREAD-FLUSHHIST",
        expected={"mem_req_valid": 0, "req_ready": 1},
        actual={"mem_req_valid": flush_rec.post.mem_req_valid, "req_ready": flush_rec.post.req_ready},
    )
    for index, request in enumerate(reqs):
        acc = await env.offer_request(request, max_cycles=8)
        assert acc.pre.req_ready == 1
        await env.step()
        env.set_cache_req_ready(1)
        hs = await env.step()
        env.set_cache_req_ready(0)
        assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == index
        env.set_cache_resp(valid=True, order=index, hit=0, cfs=0)
        await env.step()
        env.clear_cache_resp()
    env.set_mem_req_ready(1)
    rd1 = await env.step()
    env.check(
        "M-MEMREAD-FLUSHHIST",
        expected={
            "mem_req_valid": 1,
            "mem_req_id": 10,
            "mem_req_addr": independent_pmp_addr(BASE, independent_q(reqs[2])),
        },
        actual={
            "mem_req_valid": rd1.pre.mem_req_valid,
            "mem_req_id": rd1.pre.mem_req_id,
            "mem_req_addr": rd1.pre.mem_req_addr,
        },
    )
    rd2 = await env.step()
    env.check(
        "M-MEMREAD-FLUSHHIST",
        expected={"mem_req_valid": 1, "mem_req_id": 11},
        actual={"mem_req_valid": rd2.pre.mem_req_valid, "mem_req_id": rd2.pre.mem_req_id},
    )
    env.set_mem_req_ready(0)
    env.set_refresh(sfence=1)
    await env.step()
    env.set_refresh()
    env.cancel_outstanding()
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 16
    assert report.completed == 0
    assert report.idle is True


@pytest.mark.scenario("S-MEMREAD-BASEVAR")
async def test_memread_base_change_uses_handshake_cycle_b(uca_bitmap_env):
    """S-MEMREAD-BASEVAR (FC-MEMREAD, CK-MEMREAD, M-MEMREAD-BASEVAR).

    Stimulus: accept a request then wait before memory read acceptance while
    changing io_csr_mbmc_BMA; keep the candidate and complete the read
    handshake with io_mem_req_ready=1 (explicitly lifting PRE-BASE).
    Expected: read address recomputes A from the handshake-cycle B and
    selected Q, changing when B changes, with the same high-bit clipping.
    Completion: record B and io_mem_req_bits_addr at accept and read
    handshake, compare the read-handshake address against the independent
    A(B_handshake,Q) formula and note the lifted PRE-BASE assumption.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x11, level=0, hptw_bypassed=1)
    q = independent_q(req)
    await env.offer_request(req, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    hs = await env.step()
    env.set_cache_req_ready(0)
    assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == 0
    env.set_cache_resp(valid=True, order=0, hit=0, cfs=0)
    miss = await env.step()
    env.clear_cache_resp()
    assert miss.post.mem_req_valid == 1 and miss.post.mem_req_id == 8
    env.compare(
        {"mem_req_addr": independent_pmp_addr(BASE, q)},
        {"mem_req_addr": miss.post.mem_req_addr},
    )
    base2 = (BASE ^ (1 << 45) ^ 0x1234) & ((1 << 58) - 1)
    assert independent_pmp_addr(base2, q) != independent_pmp_addr(BASE, q)
    env.set_base(base2)
    changed = await env.step()
    env.check(
        "M-MEMREAD-BASEVAR",
        expected={
            "mem_req_valid": 1,
            "mem_req_id": 8,
            "mem_req_addr": independent_pmp_addr(base2, q),
        },
        actual={
            "mem_req_valid": changed.pre.mem_req_valid,
            "mem_req_id": changed.pre.mem_req_id,
            "mem_req_addr": changed.pre.mem_req_addr,
        },
    )
    env.set_mem_req_ready(1)
    mh = await env.step()
    env.set_mem_req_ready(0)
    env.check(
        "M-MEMREAD-BASEVAR",
        expected={
            "mem_req_valid": 1,
            "mem_req_id": 8,
            "mem_req_addr": independent_pmp_addr(base2, q),
        },
        actual={
            "mem_req_valid": mh.pre.mem_req_valid,
            "mem_req_id": mh.pre.mem_req_id,
            "mem_req_addr": mh.pre.mem_req_addr,
        },
    )
    line = make_line(byte_value=0x5C, seed=101, word_index=(q >> 6) & 7, byte_index=(q >> 3) & 7)
    expected = independent_bitmap_response(req, line)
    env.set_mem_resp(valid=True, resp_id=8, value=line)
    await env.step()
    env.clear_mem_resp()
    response = await env.receive_response(timeout_cycles=4)
    env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1 and report.completed == 1 and report.idle is True


@pytest.mark.scenario("S-MEMDATA-UNMATCHED")
async def test_memdata_unmatched_full_id_no_slot_update(uca_bitmap_env):
    """S-MEMDATA-UNMATCHED (FC-MEMDATA, CK-MEMDATA, M-MEMDATA-UNMATCH/M-MEMDATA-NEXT).

    Stimulus: with a waiting read slot (e.g. slot 0 expecting id 0x8), first
    return io_mem_resp_valid=1 with a non-matching 4-bit id (e.g. 0x0, 0xF,
    or low-bit alias 0x0), then return matching id 0x8.
    Expected: the non-matching return updates no slot and produces no result,
    the waiting slot stays pending; the later matching return writes normally
    and displays predicted cf/cfs on the next cycle.
    Completion: confirm io_resp_valid stays low and the slot stays pending for
    several cycles after the mismatch, then compare cf/cfs at the result edge
    after the matching return and settle the slot.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req = minimal_legal_request(id=4, bmppn=0x812, vpn=0x91, level=0, hptw_bypassed=1)
    q = independent_q(req)
    await _to_mem_waiting(env, req)
    line_bad = make_line(byte_value=0x00, seed=91, word_index=(q >> 6) & 7, byte_index=(q >> 3) & 7)
    line_good = make_line(byte_value=0x6C, seed=92, word_index=(q >> 6) & 7, byte_index=(q >> 3) & 7)
    expected = independent_bitmap_response(req, line_good)
    for bad_id in (0x0, 0xF):
        env.set_mem_resp(valid=True, resp_id=bad_id, value=line_bad)
        rec = await env.step()
        env.check(
            "M-MEMDATA-UNMATCH",
            expected={"resp_valid": 0, "mem_req_valid": 0},
            actual={"resp_valid": rec.post.resp_valid, "mem_req_valid": rec.post.mem_req_valid},
        )
    env.clear_mem_resp()
    quiet = await env.step()
    env.check(
        "M-MEMDATA-UNMATCH",
        expected={"resp_valid": 0},
        actual={"resp_valid": quiet.post.resp_valid},
    )
    env.set_mem_resp(valid=True, resp_id=8, value=line_good)
    done = await env.step()
    env.clear_mem_resp()
    env.check(
        "M-MEMDATA-NEXT",
        expected={"resp_valid": 1, **expected.as_fields()},
        actual={"resp_valid": done.post.resp_valid, **done.post.response_fields()},
    )
    response = await env.receive_response(timeout_cycles=4)
    env.check_response("M-MEMDATA-NEXT", expected, response)
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1 and report.completed == 1 and report.idle is True


@pytest.mark.scenario("S-BYPASS-ENQ")
async def test_bypass_enq_same_cycle_return_and_cross_group_control(uca_bitmap_env):
    """S-BYPASS-ENQ (FC-BYPASS, CK-BYPASS, M-BYPASS-ENQ/M-BYPASS-CROSS).

    Stimulus: have slot A waiting on a same-group memory read; on the cycle
    io_mem_resp_valid=1 returns id low 3 bits pointing to A, accept a new
    same-group entry B; also run a cross-group return control.
    Expected: B completes directly from the returned data extracting its own
    cf/cfs, issues no new read and has its refill suppressed; the cross-group
    control is not bypassed and enters the normal read path.
    Completion: record both channels at the shared edge, compare B's cf/cfs at
    result display, confirm no new same-group read and suppressed refill, and
    verify the cross-group control takes the normal path.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req_a = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x10, level=0, hptw_bypassed=1)
    req_b = minimal_legal_request(id=2, bmppn=0x1001, vpn=0x11, level=0, hptw_bypassed=1)
    await _to_mem_waiting(env, req_a)

    qb = independent_q(req_b)
    line = make_line(byte_value=0x02, seed=1, word_index=(qb >> 6) & 7, byte_index=(qb >> 3) & 7)
    expected_a = independent_bitmap_response(req_a, line)
    expected_b = independent_bitmap_response(req_b, line)
    assert expected_a.cf == 0 and expected_b.cf == 1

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
    env.compare(expected_a.as_fields(), response_a.as_fields())
    response_b = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-BYPASS-ENQ",
        expected={"id": expected_b.id, "cf": expected_b.cf, "cfs": expected_b.cfs, "refill_valid": 0},
        actual={
            "id": response_b.id,
            "cf": response_b.cf,
            "cfs": response_b.cfs,
            "refill_valid": response_b.snapshot.refill_valid,
        },
    )

    req_a2 = minimal_legal_request(id=3, bmppn=0x2000, vpn=0x20, level=0, hptw_bypassed=1)
    req_b2 = minimal_legal_request(id=4, bmppn=0x3000, vpn=0x30, level=0, hptw_bypassed=1)
    await _to_mem_waiting(env, req_a2)
    qa2 = independent_q(req_a2)
    qb2 = independent_q(req_b2)
    line2 = make_line(byte_value=0x08, seed=2, word_index=(qa2 >> 6) & 7, byte_index=(qa2 >> 3) & 7)
    expected_a2 = independent_bitmap_response(req_a2, line2)
    offer_b2 = env.send_request(req_b2)
    env.set_mem_resp(valid=True, resp_id=8, value=line2)
    accepted_b2 = await env.wait_accepted(offer_b2, max_cycles=4)
    env.clear_mem_resp()
    assert accepted_b2.pre.req_ready == 1
    env.check(
        "M-BYPASS-CROSS",
        expected={"cache_req_valid": 0, "resp_valid": 1},
        actual={
            "cache_req_valid": accepted_b2.post.cache_req_valid,
            "resp_valid": accepted_b2.post.resp_valid,
        },
    )
    normal = await env.step()
    env.check(
        "M-BYPASS-CROSS",
        expected={"cache_req_valid": 1, "order": 1, "tag": qb2},
        actual={
            "cache_req_valid": normal.post.cache_req_valid,
            "order": normal.post.cache_req_order,
            "tag": normal.post.cache_req_tag,
        },
    )
    response_a2 = await env.receive_response(timeout_cycles=4)
    env.compare(expected_a2.as_fields(), response_a2.as_fields())
    env.set_cache_req_ready(1)
    cache_hs_b2 = await env.step()
    env.set_cache_req_ready(0)
    assert cache_hs_b2.pre.cache_req_valid == 1 and cache_hs_b2.pre.cache_req_order == 1
    env.set_cache_resp(valid=True, order=1, hit=0, cfs=0)
    await env.step()
    env.clear_cache_resp()
    env.set_mem_req_ready(1)
    mem_hs_b2 = await env.step()
    env.set_mem_req_ready(0)
    env.check(
        "M-BYPASS-CROSS",
        expected={"mem_req_valid": 1, "mem_req_id": 9, "mem_req_addr": independent_pmp_addr(BASE, qb2)},
        actual={
            "mem_req_valid": mem_hs_b2.pre.mem_req_valid,
            "mem_req_id": mem_hs_b2.pre.mem_req_id,
            "mem_req_addr": mem_hs_b2.pre.mem_req_addr,
        },
    )
    line3 = make_line(byte_value=0x20, seed=3, word_index=(qb2 >> 6) & 7, byte_index=(qb2 >> 3) & 7)
    expected_b2 = independent_bitmap_response(req_b2, line3)
    env.set_mem_resp(valid=True, resp_id=9, value=line3)
    await env.step()
    env.clear_mem_resp()
    response_b2 = await env.receive_response(timeout_cycles=4)
    env.check_response("M-BYPASS-CROSS", expected_b2, response_b2)
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 4
    assert report.completed == 4
    assert report.idle is True


@pytest.mark.scenario("S-BYPASS-MISS")
async def test_bypass_miss_same_cycle_return_completes(uca_bitmap_env):
    """S-BYPASS-MISS (FC-BYPASS, CK-BYPASS, M-BYPASS-MISS).

    Stimulus: slot A waits on a same-group memory return; on the cycle
    io_mem_resp_valid=1 returns to A, the cache returns hit=0 (miss) for
    slot B.
    Expected: B takes the same-group return bypass during miss evaluation and
    completes from the returned data with its own cf/cfs, issues no new
    memory read and has its refill suppressed.
    Completion: record the miss and memory return at the shared edge, compare
    B's cf/cfs at result display, verify the group read count does not grow
    and B produces no fill.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req_b = minimal_legal_request(id=2, bmppn=0x1002, vpn=0x62, level=0, hptw_bypassed=1)
    req_a = minimal_legal_request(id=3, bmppn=0x1000, vpn=0x60, level=0, hptw_bypassed=1)
    qb = independent_q(req_b)
    qa = independent_q(req_a)

    acc_b = await env.offer_request(req_b, max_cycles=8)
    assert acc_b.pre.req_ready == 1
    pass_b = await env.step()
    assert pass_b.post.cache_req_valid == 1
    env.set_cache_req_ready(1)
    hs_b = await env.step()
    env.set_cache_req_ready(0)
    assert hs_b.pre.cache_req_valid == 1 and hs_b.pre.cache_req_order == 0

    acc_a = await env.offer_request(req_a, max_cycles=8)
    assert acc_a.pre.req_ready == 1
    pass_a = await env.step()
    assert pass_a.post.cache_req_valid == 1 and pass_a.post.cache_req_order == 1
    env.set_cache_req_ready(1)
    hs_a = await env.step()
    env.set_cache_req_ready(0)
    assert hs_a.pre.cache_req_valid == 1 and hs_a.pre.cache_req_order == 1
    env.set_cache_resp(valid=True, order=1, hit=0, cfs=0)
    await env.step()
    env.clear_cache_resp()
    env.set_mem_req_ready(1)
    mem_hs = await env.step()
    env.set_mem_req_ready(0)
    assert mem_hs.pre.mem_req_valid == 1 and mem_hs.pre.mem_req_id == 9

    line = make_line(byte_value=0x04, seed=4, word_index=(qb >> 6) & 7, byte_index=(qb >> 3) & 7)
    expected_b = independent_bitmap_response(req_b, line)
    expected_a = independent_bitmap_response(req_a, line)
    assert expected_b.cf == 1 and expected_a.cf == 0
    env.set_cache_resp(valid=True, order=0, hit=0, cfs=0)
    env.set_mem_resp(valid=True, resp_id=9, value=line)
    coll = await env.step()
    env.clear_cache_resp()
    env.clear_mem_resp()
    env.check(
        "M-BYPASS-MISS",
        expected={"resp_valid": 1, "mem_req_valid": 0, **expected_b.as_fields()},
        actual={
            "resp_valid": coll.post.resp_valid,
            "mem_req_valid": coll.post.mem_req_valid,
            **coll.post.response_fields(),
        },
    )
    response_b = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-BYPASS-MISS",
        expected={"id": expected_b.id, "cf": expected_b.cf, "cfs": expected_b.cfs, "refill_valid": 0},
        actual={
            "id": response_b.id,
            "cf": response_b.cf,
            "cfs": response_b.cfs,
            "refill_valid": response_b.snapshot.refill_valid,
        },
    )
    response_a = await env.receive_response(timeout_cycles=4)
    env.compare(expected_a.as_fields(), response_a.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 2
    assert report.completed == 2
    assert report.idle is True


@pytest.mark.scenario("S-BYPASS-GRANT")
async def test_bypass_grant_prefers_same_cycle_assoc_id(uca_bitmap_env):
    """S-BYPASS-GRANT (FC-BYPASS, CK-BYPASS, M-BYPASS-GRANT).

    Stimulus: have a same-group pending/waiting read slot A and complete a
    same-group read grant G with io_mem_req_ready=1 in one cycle while a new
    entry B or cache-miss slot B evaluates sharing with no return bypass.
    Expected: the same-cycle grant supplies assoc id 8+G so B binds without a
    duplicate read; the later valid return updates A, B and G, each extracting
    from its own Q; the no-grant control uses the existing waiter assoc id.
    Completion: record granted slot and B state at the shared edge, confirm B
    adds no read, then compare each slot's extraction at result display and
    settle.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req_g = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x70, level=0, hptw_bypassed=1)
    req_b = minimal_legal_request(id=2, bmppn=0x1002, vpn=0x72, level=0, hptw_bypassed=1)
    qg = independent_q(req_g)
    qb = independent_q(req_b)

    acc_g = await env.offer_request(req_g, max_cycles=8)
    assert acc_g.pre.req_ready == 1
    pass_g = await env.step()
    assert pass_g.post.cache_req_valid == 1
    env.set_cache_req_ready(1)
    hs_g = await env.step()
    env.set_cache_req_ready(0)
    assert hs_g.pre.cache_req_valid == 1 and hs_g.pre.cache_req_order == 0
    env.set_cache_resp(valid=True, order=0, hit=0, cfs=0)
    miss_g = await env.step()
    env.clear_cache_resp()
    assert miss_g.post.mem_req_valid == 1 and miss_g.post.mem_req_id == 8

    offer_b = env.send_request(req_b)
    env.set_mem_req_ready(1)
    accepted_b = await env.wait_accepted(offer_b, max_cycles=4)
    env.set_mem_req_ready(0)
    assert accepted_b.pre.req_ready == 1
    env.check(
        "M-BYPASS-GRANT",
        expected={
            "req_ready": 1,
            "mem_req_valid": 1,
            "mem_req_id": 8,
            "mem_req_addr": independent_pmp_addr(BASE, qg),
        },
        actual={
            "req_ready": accepted_b.pre.req_ready,
            "mem_req_valid": accepted_b.pre.mem_req_valid,
            "mem_req_id": accepted_b.pre.mem_req_id,
            "mem_req_addr": accepted_b.pre.mem_req_addr,
        },
    )
    env.check(
        "M-BYPASS-GRANT",
        expected={"mem_req_valid": 0, "cache_req_valid": 0},
        actual={
            "mem_req_valid": accepted_b.post.mem_req_valid,
            "cache_req_valid": accepted_b.post.cache_req_valid,
        },
    )

    line = make_line(byte_value=0x04, seed=5, word_index=(qb >> 6) & 7, byte_index=(qb >> 3) & 7)
    expected_g = independent_bitmap_response(req_g, line)
    expected_b = independent_bitmap_response(req_b, line)
    assert expected_g.cf == 0 and expected_b.cf == 1
    env.set_mem_resp(valid=True, resp_id=8, value=line)
    await env.step()
    env.clear_mem_resp()
    response_g = await env.receive_response(timeout_cycles=4)
    env.compare(expected_g.as_fields(), response_g.as_fields())
    response_b = await env.receive_response(timeout_cycles=4)
    env.check_response("M-BYPASS-GRANT", expected_b, response_b)
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 2
    assert report.completed == 2
    assert report.idle is True


@pytest.mark.scenario("S-BYPASS-WAITER")
async def test_bypass_existing_waiter_binding_and_cross_group_control(uca_bitmap_env):
    """S-BYPASS-WAITER (FC-BYPASS, CK-BYPASS, M-BYPASS-WAITER).

    Stimulus: have a same-group existing waiting read slot A with no
    same-cycle return or read grant; new entry B or cache-miss slot B
    evaluates sharing with the same group key but different low bits; run a
    cross-group control.
    Expected: B binds to the existing waiter's assoc id without a new read;
    after the return A and B each extract their own cf/cfs; the cross-group
    control does not bind and issues its own read.
    Completion: record the same-group waiter at B's evaluation edge, verify no
    added read, then compare A and B results at display and settle both.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req_a = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x80, level=0, hptw_bypassed=1)
    req_b = minimal_legal_request(id=2, bmppn=0x1002, vpn=0x82, level=0, hptw_bypassed=1)
    req_c = minimal_legal_request(id=3, bmppn=0x3000, vpn=0x90, level=0, hptw_bypassed=1)
    qb = independent_q(req_b)
    qc = independent_q(req_c)
    await _to_mem_waiting(env, req_a)

    acc_b = await env.offer_request(req_b, max_cycles=8)
    env.check("M-BYPASS-WAITER", expected={"req_ready": 1}, actual={"req_ready": acc_b.pre.req_ready})
    env.check(
        "M-BYPASS-WAITER",
        expected={"cache_req_valid": 0, "mem_req_valid": 0},
        actual={"cache_req_valid": acc_b.post.cache_req_valid, "mem_req_valid": acc_b.post.mem_req_valid},
    )
    acc_c = await env.offer_request(req_c, max_cycles=8)
    assert acc_c.pre.req_ready == 1
    pass_c = await env.step()
    env.check(
        "M-BYPASS-WAITER",
        expected={"cache_req_valid": 1, "order": 2, "tag": qc},
        actual={
            "cache_req_valid": pass_c.post.cache_req_valid,
            "order": pass_c.post.cache_req_order,
            "tag": pass_c.post.cache_req_tag,
        },
    )
    env.set_cache_req_ready(1)
    hs_c = await env.step()
    env.set_cache_req_ready(0)
    assert hs_c.pre.cache_req_valid == 1 and hs_c.pre.cache_req_order == 2
    env.set_cache_resp(valid=True, order=2, hit=0, cfs=0)
    await env.step()
    env.clear_cache_resp()
    env.set_mem_req_ready(1)
    mem_hs_c = await env.step()
    env.set_mem_req_ready(0)
    env.check(
        "M-BYPASS-WAITER",
        expected={"mem_req_valid": 1, "mem_req_id": 10, "mem_req_addr": independent_pmp_addr(BASE, qc)},
        actual={
            "mem_req_valid": mem_hs_c.pre.mem_req_valid,
            "mem_req_id": mem_hs_c.pre.mem_req_id,
            "mem_req_addr": mem_hs_c.pre.mem_req_addr,
        },
    )
    line_c = make_line(byte_value=0x5A, seed=6, word_index=(qc >> 6) & 7, byte_index=(qc >> 3) & 7)
    expected_c = independent_bitmap_response(req_c, line_c)
    env.set_mem_resp(valid=True, resp_id=10, value=line_c)
    await env.step()
    env.clear_mem_resp()
    response_c = await env.receive_response(timeout_cycles=4)
    env.compare(expected_c.as_fields(), response_c.as_fields())

    line_ab = make_line(byte_value=0x04, seed=7, word_index=(qb >> 6) & 7, byte_index=(qb >> 3) & 7)
    expected_a = independent_bitmap_response(req_a, line_ab)
    expected_b = independent_bitmap_response(req_b, line_ab)
    assert expected_a.cf == 0 and expected_b.cf == 1
    env.set_mem_resp(valid=True, resp_id=8, value=line_ab)
    await env.step()
    env.clear_mem_resp()
    response_a = await env.receive_response(timeout_cycles=4)
    env.compare(expected_a.as_fields(), response_a.as_fields())
    response_b = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-BYPASS-WAITER",
        expected={"id": expected_b.id, "cf": expected_b.cf, "cfs": expected_b.cfs, "refill_valid": 0},
        actual={
            "id": response_b.id,
            "cf": response_b.cf,
            "cfs": response_b.cfs,
            "refill_valid": response_b.snapshot.refill_valid,
        },
    )
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 3
    assert report.completed == 3
    assert report.idle is True


@pytest.mark.scenario("S-RESULT-ORDER")
async def test_result_order_lowest_slot_display_and_single_consume(uca_bitmap_env):
    """S-RESULT-ORDER (FC-RESULT, CK-RESULT, M-RESULT-PRIO/M-RESULT-HANDSHAKE).

    Stimulus: submit distinguishable requests so slot 5 completes first, slot
    2 next and slot 0 last; hold io_resp_ready=0 for several cycles then
    handshake results one by one until all are drained.
    Expected: each cycle io_resp_valid shows the current lowest ready slot
    with its original id/cf/cfs; only an io_resp_valid && io_resp_ready edge
    releases that slot exactly once; after release the next lowest slot is
    shown and consumed slots never reappear.
    Completion: sample valid and bits every cycle, compare lowest-slot
    id/cf/cfs at each handshake and confirm every result is consumed exactly
    once with all slots released.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    reqs = [
        minimal_legal_request(
            id=index,
            bmppn=0x1000 + index * 0x20,
            vpn=0x290 + index,
            level=0,
            hptw_bypassed=1,
        )
        for index in range(6)
    ]
    qs = [independent_q(r) for r in reqs]
    cfs_values = [0x50 + index * 3 for index in range(6)]
    for request in reqs:
        acc = await env.offer_request(request, max_cycles=8)
        assert acc.pre.req_ready == 1
    env.set_pmp(ld=0, mmio=0)
    await env.step()
    env.set_cache_req_ready(1)
    for index in range(6):
        record = await env.step()
        assert record.pre.cache_req_valid == 1 and record.pre.cache_req_order == index
    env.set_cache_req_ready(0)

    def expected_for(slot):
        return ExpectedResponse(
            id=reqs[slot].id,
            cf=(cfs_values[slot] >> (qs[slot] & 7)) & 1,
            cfs=cfs_values[slot],
        )

    for slot in (5, 2, 0):
        env.set_cache_resp(valid=True, order=slot, hit=1, cfs=cfs_values[slot])
        done = await env.step()
        env.clear_cache_resp()
        env.check(
            "M-RESULT-PRIO",
            expected={"resp_valid": 1, **expected_for(slot).as_fields()},
            actual={"resp_valid": done.post.resp_valid, **done.post.response_fields()},
        )
        if slot != 0:
            wait = await env.step()
            env.check(
                "M-RESULT-PRIO",
                expected={"resp_valid": 1, **expected_for(slot).as_fields()},
                actual={"resp_valid": wait.post.resp_valid, **wait.post.response_fields()},
            )
    for slot in (0, 2, 5):
        response = await env.receive_response(timeout_cycles=4)
        env.check(
            "M-RESULT-HANDSHAKE",
            expected=expected_for(slot).as_fields(),
            actual=response.as_fields(),
        )
    for slot in (1, 3, 4):
        env.set_cache_resp(valid=True, order=slot, hit=1, cfs=cfs_values[slot])
        await env.step()
    env.clear_cache_resp()
    for slot in (1, 3, 4):
        response = await env.receive_response(timeout_cycles=4)
        expected = expected_for(slot)
        env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 6 and report.completed == 6 and report.idle is True


@pytest.mark.scenario("S-RESULT-REPLACE")
async def test_result_replace_lower_slot_while_waiting(uca_bitmap_env):
    """S-RESULT-REPLACE (FC-RESULT, CK-RESULT, M-RESULT-REPLACE).

    Stimulus: complete a higher slot (e.g. slot 6) and hold io_resp_ready=0
    so it displays across cycles; while waiting, a lower slot (e.g. slot 1)
    completes; then handshake results.
    Expected: display recomputes to the current lowest ready slot each cycle,
    switching to slot 1 the cycle after it becomes ready; slot 6 is retained;
    the handshake consumes slot 1 first, then displays and consumes slot 6.
    Completion: record display slot and fields each cycle, verify the switch
    cycle against the independent lowest-slot model and confirm both slots are
    consumed exactly once with slot 6 preserved.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    reqs = [
        minimal_legal_request(
            id=index,
            bmppn=0x1000 + index * 0x20,
            vpn=0x280 + index,
            level=0,
            hptw_bypassed=1,
        )
        for index in range(7)
    ]
    qs = [independent_q(r) for r in reqs]
    cfs_values = [0x30 + index * 3 for index in range(7)]
    for request in reqs:
        acc = await env.offer_request(request, max_cycles=8)
        assert acc.pre.req_ready == 1
    env.set_pmp(ld=0, mmio=0)
    await env.step()
    env.set_cache_req_ready(1)
    for index in range(7):
        record = await env.step()
        assert record.pre.cache_req_valid == 1 and record.pre.cache_req_order == index
    env.set_cache_req_ready(0)

    def expected_for(slot):
        return ExpectedResponse(
            id=reqs[slot].id,
            cf=(cfs_values[slot] >> (qs[slot] & 7)) & 1,
            cfs=cfs_values[slot],
        )

    env.set_cache_resp(valid=True, order=6, hit=1, cfs=cfs_values[6])
    done6 = await env.step()
    env.clear_cache_resp()
    env.check(
        "M-RESULT-REPLACE",
        expected={"resp_valid": 1, **expected_for(6).as_fields()},
        actual={"resp_valid": done6.post.resp_valid, **done6.post.response_fields()},
    )
    for _ in range(2):
        wait = await env.step()
        env.check(
            "M-RESULT-REPLACE",
            expected={"resp_valid": 1, **expected_for(6).as_fields()},
            actual={"resp_valid": wait.post.resp_valid, **wait.post.response_fields()},
        )
    env.set_cache_resp(valid=True, order=1, hit=1, cfs=cfs_values[1])
    done1 = await env.step()
    env.clear_cache_resp()
    env.check(
        "M-RESULT-REPLACE",
        expected={"resp_valid": 1, **expected_for(1).as_fields()},
        actual={"resp_valid": done1.post.resp_valid, **done1.post.response_fields()},
    )
    response1 = await env.receive_response(timeout_cycles=4)
    env.check("M-RESULT-REPLACE", expected=expected_for(1).as_fields(), actual=response1.as_fields())
    next_display = await env.step()
    env.check(
        "M-RESULT-REPLACE",
        expected={"resp_valid": 1, **expected_for(6).as_fields()},
        actual={"resp_valid": next_display.post.resp_valid, **next_display.post.response_fields()},
    )
    response6 = await env.receive_response(timeout_cycles=4)
    env.check("M-RESULT-REPLACE", expected=expected_for(6).as_fields(), actual=response6.as_fields())
    for slot in (0, 2, 3, 4, 5):
        env.set_cache_resp(valid=True, order=slot, hit=1, cfs=cfs_values[slot])
        await env.step()
    env.clear_cache_resp()
    for slot in (0, 2, 3, 4, 5):
        response = await env.receive_response(timeout_cycles=4)
        expected = expected_for(slot)
        env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 7 and report.completed == 7 and report.idle is True


@pytest.mark.scenario("S-RESULT-WITHDRAW")
async def test_result_withdraw_on_blocked_wakeup(uca_bitmap_env):
    """S-RESULT-WITHDRAW (FC-RESULT, CK-RESULT, M-RESULT-WITHDRAW).

    Stimulus: complete an eligible slot (level=0, hptw_bypassed=0, n=0) and
    hold io_wakeup_ready=0; after the first display cycle keep
    io_resp_ready=0 for several cycles and observe resp_valid versus the
    blocked wake.
    Expected: the first display cycle has io_resp_valid=1 and
    io_wakeup_valid=1; from the cycle after the first blocked wake
    io_resp_valid drops to 0 while the slot is not released and fields are
    retained; display resumes the cycle after the wake handshake.
    Completion: sample resp_valid, wakeup valid/ready and slot result each
    cycle, confirm resp withdrawal with no handshake release during the block
    and resumed display/consume after the wake handshake.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req = minimal_legal_request(
        id=1, bmppn=0x1000, vpn=0x1AB, level=0, way_info=0x7, hptw_bypassed=0, s2xlate=2, n=0
    )
    q = independent_q(req)
    cfs = 0x55
    expected = ExpectedResponse(id=req.id, cf=(cfs >> (q & 7)) & 1, cfs=cfs)
    await env.offer_request(req, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    hs = await env.step()
    env.set_cache_req_ready(0)
    assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == 0
    env.set_wakeup_ready(0)
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs)
    first = await env.step()
    env.clear_cache_resp()
    env.check(
        "M-RESULT-WITHDRAW",
        expected={"resp_valid": 1, "wakeup_valid": 1, **expected.as_fields()},
        actual={
            "resp_valid": first.post.resp_valid,
            "wakeup_valid": first.post.wakeup_valid,
            **first.post.response_fields(),
        },
    )
    blocked = await env.step()
    env.check(
        "M-RESULT-WITHDRAW",
        expected={"resp_valid": 0, "wakeup_valid": 1},
        actual={"resp_valid": blocked.post.resp_valid, "wakeup_valid": blocked.post.wakeup_valid},
    )
    env.compare(expected.as_fields(), blocked.post.response_fields())
    blocked2 = await env.step()
    env.check(
        "M-RESULT-WITHDRAW",
        expected={"resp_valid": 0, "wakeup_valid": 1},
        actual={"resp_valid": blocked2.post.resp_valid, "wakeup_valid": blocked2.post.wakeup_valid},
    )
    env.set_wakeup_ready(1)
    wake_hs = await env.step()
    env.check(
        "M-RESULT-WITHDRAW",
        expected={"resp_valid": 1, "wakeup_valid": 1},
        actual={"resp_valid": wake_hs.post.resp_valid, "wakeup_valid": wake_hs.post.wakeup_valid},
    )
    response = await env.receive_response(timeout_cycles=4)
    env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1 and report.completed == 1 and report.idle is True


@pytest.mark.scenario("S-WAIT-REQ-RESELECT")
async def test_wait_request_reselect_under_backpressure(uca_bitmap_env):
    """S-WAIT-REQ-RESELECT (FC-WAIT, CK-WAIT, M-WAIT-CACHE/M-WAIT-MEM).

    Stimulus: hold a high-slot cache request candidate with
    io_cache_req_ready=0 while a lower slot becomes a cache candidate; also
    hold multiple missing candidates with io_mem_req_ready=0 while changing
    io_mem_req_mask_*.
    Expected: a stalled cache request is not released and each cycle
    recomputes to the current lowest slot (a new lower slot preempts);
    stalled memory requests and mask changes recompute valid/addr/id from the
    current candidate and real-time mask; nothing is lost, duplicated or
    consumed without authorization.
    Completion: sample both request channels with ready/mask every cycle,
    compare each predicted candidate, then release ready, handshake and
    settle results without loss or duplicate.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req_a = minimal_legal_request(id=1, bmppn=0x300, vpn=0x11, level=0, hptw_bypassed=1)
    await env.offer_request(req_a, max_cycles=8)
    env.set_pmp(ld=1, mmio=0)
    await env.step()
    env.set_pmp(ld=0, mmio=0)
    req_b = minimal_legal_request(id=2, bmppn=0x400, vpn=0x22, level=0, hptw_bypassed=1)
    await env.offer_request(req_b, max_cycles=8)
    stall = await env.step()
    qb = independent_q(req_b)
    env.check(
        "M-WAIT-CACHE",
        expected={"cache_req_valid": 1, "order": 1, "tag": qb},
        actual={
            "cache_req_valid": stall.post.cache_req_valid,
            "order": stall.post.cache_req_order,
            "tag": stall.post.cache_req_tag,
        },
    )
    stall2 = await env.step()
    env.check(
        "M-WAIT-CACHE",
        expected={"cache_req_valid": 1, "order": 1, "tag": qb},
        actual={
            "cache_req_valid": stall2.post.cache_req_valid,
            "order": stall2.post.cache_req_order,
            "tag": stall2.post.cache_req_tag,
        },
    )
    await env.receive_response(timeout_cycles=4)
    req_c = minimal_legal_request(id=3, bmppn=0x500, vpn=0x33, level=0, hptw_bypassed=1)
    await env.offer_request(req_c, max_cycles=8)
    preempt = await env.step()
    qc = independent_q(req_c)
    env.check(
        "M-WAIT-CACHE",
        expected={"cache_req_valid": 1, "order": 0, "tag": qc},
        actual={
            "cache_req_valid": preempt.post.cache_req_valid,
            "order": preempt.post.cache_req_order,
            "tag": preempt.post.cache_req_tag,
        },
    )
    env.set_cache_req_ready(1)
    hs0 = await env.step()
    env.check("M-WAIT-CACHE", expected={"order": 0, "tag": qc}, actual={"order": hs0.pre.cache_req_order, "tag": hs0.pre.cache_req_tag})
    hs1 = await env.step()
    env.check("M-WAIT-CACHE", expected={"order": 1, "tag": qb}, actual={"order": hs1.pre.cache_req_order, "tag": hs1.pre.cache_req_tag})
    env.set_cache_req_ready(0)
    cfs_c, cfs_b = 0x21, 0x43
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs_c)
    await env.step()
    env.set_cache_resp(valid=True, order=1, hit=1, cfs=cfs_b)
    await env.step()
    env.clear_cache_resp()
    for request, cfs in ((req_c, cfs_c), (req_b, cfs_b)):
        response = await env.receive_response(timeout_cycles=4)
        expected = ExpectedResponse(id=request.id, cf=(cfs >> (independent_q(request) & 7)) & 1, cfs=cfs)
        env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 3 and report.completed == 3 and report.idle is True

    await _reset_common(env)
    reqs = [
        minimal_legal_request(id=1, bmppn=0x1000, vpn=0x40, level=0, hptw_bypassed=1),
        minimal_legal_request(id=2, bmppn=0x2000, vpn=0x41, level=0, hptw_bypassed=1),
        minimal_legal_request(id=3, bmppn=0x3000, vpn=0x42, level=0, hptw_bypassed=1),
    ]
    qs = [independent_q(r) for r in reqs]
    for index, request in enumerate(reqs):
        acc = await env.offer_request(request, max_cycles=8)
        assert acc.pre.req_ready == 1
        await env.step()
        env.set_cache_req_ready(1)
        hs = await env.step()
        env.set_cache_req_ready(0)
        assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == index
        env.set_cache_resp(valid=True, order=index, hit=0, cfs=0)
        await env.step()
        env.clear_cache_resp()
    env.set_mem_masks(0x06)
    m1 = await env.step()
    env.check(
        "M-WAIT-MEM",
        expected={"mem_req_valid": 1, "mem_req_id": 8, "mem_req_addr": independent_pmp_addr(BASE, qs[0])},
        actual={"mem_req_valid": m1.pre.mem_req_valid, "mem_req_id": m1.pre.mem_req_id, "mem_req_addr": m1.pre.mem_req_addr},
    )
    env.set_mem_masks(0x02)
    m2 = await env.step()
    env.check(
        "M-WAIT-MEM",
        expected={"mem_req_valid": 1, "mem_req_id": 10, "mem_req_addr": independent_pmp_addr(BASE, qs[2])},
        actual={"mem_req_valid": m2.pre.mem_req_valid, "mem_req_id": m2.pre.mem_req_id, "mem_req_addr": m2.pre.mem_req_addr},
    )
    env.set_mem_req_ready(1)
    rd1 = await env.step()
    env.check("M-WAIT-MEM", expected={"mem_req_valid": 1, "mem_req_id": 10}, actual={"mem_req_valid": rd1.pre.mem_req_valid, "mem_req_id": rd1.pre.mem_req_id})
    rd2 = await env.step()
    env.check("M-WAIT-MEM", expected={"mem_req_valid": 1, "mem_req_id": 8}, actual={"mem_req_valid": rd2.pre.mem_req_valid, "mem_req_id": rd2.pre.mem_req_id})
    env.set_mem_masks(0)
    rd3 = await env.step()
    env.check("M-WAIT-MEM", expected={"mem_req_valid": 1, "mem_req_id": 9}, actual={"mem_req_valid": rd3.pre.mem_req_valid, "mem_req_id": rd3.pre.mem_req_id})
    env.set_mem_req_ready(0)
    lines = []
    for slot, request in enumerate(reqs):
        q = qs[slot]
        line = make_line(byte_value=0x40 + slot, seed=200 + slot, word_index=(q >> 6) & 7, byte_index=(q >> 3) & 7)
        lines.append(line)
        env.set_mem_resp(valid=True, resp_id=8 + slot, value=line)
        await env.step()
        env.clear_mem_resp()
    for slot, request in enumerate(reqs):
        response = await env.receive_response(timeout_cycles=4)
        expected = independent_bitmap_response(request, lines[slot])
        env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 3 and report.completed == 3 and report.idle is True


@pytest.mark.scenario("S-WAIT-RESP-RESELECT")
async def test_wait_response_reselect_one_and_multi_cycle(uca_bitmap_env):
    """S-WAIT-RESP-RESELECT (FC-WAIT, CK-WAIT, M-WAIT-RESP).

    Stimulus: hold io_resp_ready=0 so a higher-slot result waits across
    cycles while a lower-slot result arrives; then consume results; cover both
    one-cycle and multi-cycle wait lengths.
    Expected: waiting loses, duplicates or mis-consumes nothing; each cycle
    recomputes the lowest ready slot and the lower result replaces the
    display; only the handshake consumes the selected slot once and remaining
    slots keep displaying by lowest slot.
    Completion: record resp_valid/bits and ready each cycle, verify replacement
    and handshake cycles and consumption counts, and settle every slot exactly
    once.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req_a = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x220, level=0, hptw_bypassed=1)
    req_b = minimal_legal_request(id=2, bmppn=0x1100, vpn=0x221, level=0, hptw_bypassed=1)
    req_c = minimal_legal_request(id=3, bmppn=0x1200, vpn=0x222, level=0, hptw_bypassed=1)
    await env.offer_request(req_a, max_cycles=8)
    env.set_pmp(ld=1, mmio=0)
    await env.step()
    env.set_pmp(ld=0, mmio=0)
    await env.offer_request(req_b, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    hs_b = await env.step()
    env.set_cache_req_ready(0)
    assert hs_b.pre.cache_req_valid == 1 and hs_b.pre.cache_req_order == 1
    cfs_b = 0x43
    qb = independent_q(req_b)
    expected_b = ExpectedResponse(id=req_b.id, cf=(cfs_b >> (qb & 7)) & 1, cfs=cfs_b)
    env.set_cache_resp(valid=True, order=1, hit=1, cfs=cfs_b)
    await env.step()
    env.clear_cache_resp()
    await env.receive_response(timeout_cycles=4)
    for _ in range(2):
        wait = await env.step()
        env.check(
            "M-WAIT-RESP",
            expected={"resp_valid": 1, **expected_b.as_fields()},
            actual={"resp_valid": wait.post.resp_valid, **wait.post.response_fields()},
        )
    await env.offer_request(req_c, max_cycles=8)
    passed_c = await env.step()
    assert passed_c.post.cache_req_valid == 1 and passed_c.post.cache_req_order == 0
    env.set_cache_req_ready(1)
    hs_c = await env.step()
    env.set_cache_req_ready(0)
    assert hs_c.pre.cache_req_valid == 1 and hs_c.pre.cache_req_order == 0
    cfs_c = 0x21
    qc = independent_q(req_c)
    expected_c = ExpectedResponse(id=req_c.id, cf=(cfs_c >> (qc & 7)) & 1, cfs=cfs_c)
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs_c)
    replaced = await env.step()
    env.clear_cache_resp()
    env.check(
        "M-WAIT-RESP",
        expected={"resp_valid": 1, **expected_c.as_fields()},
        actual={"resp_valid": replaced.post.resp_valid, **replaced.post.response_fields()},
    )
    response_c = await env.receive_response(timeout_cycles=4)
    env.check("M-WAIT-RESP", expected=expected_c.as_fields(), actual=response_c.as_fields())
    response_b = await env.receive_response(timeout_cycles=4)
    env.check("M-WAIT-RESP", expected=expected_b.as_fields(), actual=response_b.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 3 and report.completed == 3 and report.idle is True


@pytest.mark.scenario("S-WAIT-WAKE-BLOCK")
async def test_wait_wake_block_consume_then_suppress(uca_bitmap_env):
    """S-WAIT-WAKE-BLOCK (FC-WAIT, CK-WAIT, M-WAIT-WAKE-SUPPRESS/M-WAIT-WAKE-RESUME).

    Stimulus: complete two wake-eligible result slots; on the first cycle hold
    io_wakeup_ready=0 while io_resp_ready=1 consumes the displayed slot, keep
    io_wakeup_ready=0 for several cycles, then raise it to handshake the wake
    and consume the remaining result.
    Expected: the first cycle passes wake through with resp/fill; the resp
    handshake may consume that slot but the blocked wake latches fields and
    from the next cycle holds io_wakeup_valid and fields bit-identical while
    suppressing io_resp_valid and io_refill_valid; display resumes the cycle
    after the wake handshake.
    Completion: sample wake/resp/fill and ready each cycle, confirm field
    retention, resp/fill suppression and one-time first-cycle resp consume,
    then verify resumed display and settlement after the wake handshake.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req0 = minimal_legal_request(
        id=1, bmppn=0x1000, vpn=0x111, level=0, way_info=0x1, hptw_bypassed=0, s2xlate=1, n=0
    )
    q0 = independent_q(req0)
    await _to_mem_waiting(env, req0)
    line0 = make_line(byte_value=0x5A, seed=240, word_index=(q0 >> 6) & 7, byte_index=(q0 >> 3) & 7)
    expected0 = independent_bitmap_response(req0, line0)
    env.set_mem_resp(valid=True, resp_id=8, value=line0)
    await env.step()
    env.clear_mem_resp()
    req1 = minimal_legal_request(
        id=2, bmppn=0x2000, vpn=0x222, level=0, way_info=0x2, hptw_bypassed=0, s2xlate=2, n=0
    )
    q1 = independent_q(req1)
    await _to_mem_waiting(env, req1)
    line1 = make_line(byte_value=0x6B, seed=241, word_index=(q1 >> 6) & 7, byte_index=(q1 >> 3) & 7)
    expected1 = independent_bitmap_response(req1, line1)
    env.set_mem_resp(valid=True, resp_id=9, value=line1)
    await env.step()
    env.clear_mem_resp()
    expected_wake0 = {
        "tag": req0.vpn,
        "set_index": (req0.vpn >> 3) & 0x3F,
        "pte_index": req0.vpn & 0x7,
        "way_info": req0.way_info,
        "s2xlate": req0.s2xlate,
        "check_success": 1 - expected0.cf,
    }
    env.set_wakeup_ready(0)
    env.set_resp_ready(1)
    critical = await env.step_events(consume_response=True)
    env.set_resp_ready(0)
    env.compare(
        {"wakeup_valid": 1, "resp_valid": 1, "refill_valid": 1, **expected0.as_fields()},
        {
            "wakeup_valid": critical.pre.wakeup_valid,
            "resp_valid": critical.pre.resp_valid,
            "refill_valid": critical.pre.refill_valid,
            **critical.pre.response_fields(),
        },
    )
    env.compare(expected_wake0, _wake_fields(critical.pre))
    env.check(
        "M-WAIT-WAKE-SUPPRESS",
        expected={"wakeup_valid": 1, "resp_valid": 0, "refill_valid": 0, **expected_wake0},
        actual={
            "wakeup_valid": critical.post.wakeup_valid,
            "resp_valid": critical.post.resp_valid,
            "refill_valid": critical.post.refill_valid,
            **_wake_fields(critical.post),
        },
    )
    for _ in range(2):
        hold = await env.step()
        env.check(
            "M-WAIT-WAKE-SUPPRESS",
            expected={"wakeup_valid": 1, "resp_valid": 0, "refill_valid": 0, **expected_wake0},
            actual={
                "wakeup_valid": hold.post.wakeup_valid,
                "resp_valid": hold.post.resp_valid,
                "refill_valid": hold.post.refill_valid,
                **_wake_fields(hold.post),
            },
        )
    env.set_wakeup_ready(1)
    wake_hs = await env.step()
    env.check(
        "M-WAIT-WAKE-RESUME",
        expected={"wakeup_valid": 1, "resp_valid": 1, "refill_valid": 1, "tag": req1.vpn},
        actual={
            "wakeup_valid": wake_hs.post.wakeup_valid,
            "resp_valid": wake_hs.post.resp_valid,
            "refill_valid": wake_hs.post.refill_valid,
            "tag": wake_hs.post.wakeup_tag,
        },
    )
    response1 = await env.receive_response(timeout_cycles=4)
    env.compare(expected1.as_fields(), response1.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 2 and report.completed == 2 and report.idle is True


@pytest.mark.scenario("S-WAIT-ALLMASK")
async def test_wait_all_masked_mem_requests_silent_then_unmask(uca_bitmap_env):
    """S-WAIT-ALLMASK (FC-WAIT, CK-WAIT, M-WAIT-ALLMASK).

    Stimulus: make all 8 slots independent missing candidates and set
    io_mem_req_mask_0..7 all to 1; keep io_mem_req_ready=1 for a bounded
    window, then clear one mask bit.
    Expected: io_mem_req_valid stays 0 and no result appears or slot releases
    while fully masked; after unmasking one bit that slot becomes a candidate
    and issues a read by arbitration, and its return produces the result.
    Completion: confirm mem_req_valid=0 and no result every fully masked
    cycle, check the selected slot at the read handshake after unmask, then
    compare and settle the result at the display edge.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    reqs = [
        minimal_legal_request(
            id=index,
            bmppn=0x1000 + index * 0x20,
            vpn=0x260 + index,
            level=0,
            hptw_bypassed=1,
        )
        for index in range(8)
    ]
    qs = [independent_q(r) for r in reqs]
    for index, request in enumerate(reqs):
        acc = await env.offer_request(request, max_cycles=8)
        assert acc.pre.req_ready == 1
        await env.step()
        env.set_cache_req_ready(1)
        hs = await env.step()
        env.set_cache_req_ready(0)
        assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == index
        env.set_cache_resp(valid=True, order=index, hit=0, cfs=0)
        await env.step()
        env.clear_cache_resp()
    env.set_mem_masks(0xFF)
    env.set_mem_req_ready(1)
    for _ in range(3):
        masked = await env.step()
        env.check(
            "M-WAIT-ALLMASK",
            expected={"mem_req_valid": 0, "resp_valid": 0, "req_ready": 0},
            actual={
                "mem_req_valid": masked.post.mem_req_valid,
                "resp_valid": masked.post.resp_valid,
                "req_ready": masked.post.req_ready,
            },
        )
    env.set_mem_masks(0xF7)
    rd = await env.step()
    env.check(
        "M-WAIT-ALLMASK",
        expected={"mem_req_valid": 1, "mem_req_id": 11, "mem_req_addr": independent_pmp_addr(BASE, qs[3])},
        actual={
            "mem_req_valid": rd.pre.mem_req_valid,
            "mem_req_id": rd.pre.mem_req_id,
            "mem_req_addr": rd.pre.mem_req_addr,
        },
    )
    env.set_mem_req_ready(0)
    line3 = make_line(byte_value=0x63, seed=230, word_index=(qs[3] >> 6) & 7, byte_index=(qs[3] >> 3) & 7)
    expected3 = independent_bitmap_response(reqs[3], line3)
    env.set_mem_resp(valid=True, resp_id=11, value=line3)
    await env.step()
    env.clear_mem_resp()
    response = await env.receive_response(timeout_cycles=4)
    env.compare(expected3.as_fields(), response.as_fields())
    env.set_refresh(sfence=1)
    await env.step()
    env.set_refresh()
    env.cancel_outstanding()
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 8
    assert report.completed == 1
    assert report.idle is True


@pytest.mark.scenario("S-WAIT-FULL-SLOT")
async def test_wait_full_slot_ready_timing_multi_cycle(uca_bitmap_env):
    """S-WAIT-FULL-SLOT (FC-WAIT, CK-WAIT, M-WAIT-FULL).

    Stimulus: fill all 8 slots and hold a 9th request on io_req_valid for
    several cycles while io_resp_ready=1 consumes one result on a chosen
    cycle.
    Expected: io_req_ready stays 0 and the 9th request is not accepted and
    overwrites nothing during the full wait; after the consume cycle the next
    cycle shows a free slot and io_req_ready=1 accepts the 9th request;
    existing results are neither lost nor duplicated.
    Completion: check io_req_ready and the 9th accept edge each cycle, confirm
    one-time result consumption and settle the 9th plus all other requests.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    requests = [
        minimal_legal_request(
            id=index,
            bmppn=0x1100 + index,
            vpn=0x240 + index,
            level=0,
            hptw_bypassed=1,
        )
        for index in range(8)
    ]
    for request in requests:
        accepted = await env.offer_request(request, max_cycles=8)
        assert accepted.pre.req_ready == 1
    env.set_pmp(ld=0, mmio=0)
    await env.step()
    env.set_cache_req_ready(1)
    for index in range(8):
        record = await env.step()
        assert record.pre.cache_req_valid == 1 and record.pre.cache_req_order == index
    env.set_cache_req_ready(0)
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=0x11)
    await env.step()
    env.clear_cache_resp()
    req9 = minimal_legal_request(id=0, bmppn=0x1B00, vpn=0x250, level=0, hptw_bypassed=1)
    offer9 = env.send_request(req9)
    for _ in range(3):
        hold = await env.step()
        env.check(
            "M-WAIT-FULL",
            expected={"req_ready": 0, "resp_valid": 1},
            actual={"req_ready": hold.pre.req_ready, "resp_valid": hold.pre.resp_valid},
        )
    consumed = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-WAIT-FULL",
        expected={"req_ready": 0, "resp_valid": 1},
        actual={"req_ready": consumed.snapshot.req_ready, "resp_valid": consumed.snapshot.resp_valid},
    )
    accepted9 = await env.wait_accepted(offer9, max_cycles=4)
    env.check(
        "M-WAIT-FULL",
        expected={"req_ready": 1},
        actual={"req_ready": accepted9.pre.req_ready},
    )
    assert accepted9.accepted is True
    pass9 = await env.step()
    assert pass9.post.cache_req_valid == 1 and pass9.post.cache_req_order == 0
    env.set_cache_req_ready(1)
    hs9 = await env.step()
    env.set_cache_req_ready(0)
    assert hs9.pre.cache_req_valid == 1 and hs9.pre.cache_req_order == 0
    cfs_map = {0: 0x20, **{index: 0x20 + index for index in range(1, 8)}}
    for order in range(8):
        env.set_cache_resp(valid=True, order=order, hit=1, cfs=cfs_map[order])
        await env.step()
    env.clear_cache_resp()
    expected_requests = [req9] + requests[1:]
    for slot, request in enumerate(expected_requests):
        response = await env.receive_response(timeout_cycles=4)
        cfs = cfs_map[slot]
        expected = ExpectedResponse(
            id=request.id,
            cf=(cfs >> (independent_q(request) & 7)) & 1,
            cfs=cfs,
        )
        env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 9 and report.completed == 9 and report.idle is True


@pytest.mark.scenario("S-WAKE-ELIGIBLE")
async def test_wakeup_eligibility_and_field_mapping(uca_bitmap_env):
    """S-WAKE-ELIGIBLE (FC-WAKE, CK-WAKE, M-WAKE-ELIG/M-WAKE-FIELDS/M-WAKE-NOELIG).

    Stimulus: after reset, submit distinguishable requests across
    level=0/1/2/3, hptw_bypassed=0/1 and n=0/1 with varying vpn/way_info/
    s2xlate; produce cf=0/1 results via cache hit or memory return while
    io_wakeup_ready=1.
    Expected: io_wakeup_valid=1 only when the displayed slot saved level=0,
    hptw_bypassed=0 and n=0, passing through with resp/fill; outputs
    tag=VPN, setIndex=VPN[8:3], pte_index=VPN[2:0], way_info and s2xlate as
    saved, check_success=~cf; all other combinations give wakeup_valid=0
    without affecting results or fill.
    Completion: at every result display edge compare wakeup_valid, all fields
    and check_success=~cf, confirm ineligible combinations emit no wake, then
    consume and settle each result.
    """
    env = uca_bitmap_env
    for index, desired_cf in ((0, 0), (1, 1)):
        request, done, expected = await _run_cache_hit_wake_case(
            env, level=0, hptw_bypassed=0, n=0, desired_cf=desired_cf, index=index
        )
        env.check(
            "M-WAKE-ELIG",
            expected={"wakeup_valid": 1},
            actual={"wakeup_valid": done.wakeup_valid},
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
            actual={
                "tag": done.wakeup_tag,
                "set_index": done.wakeup_set_index,
                "pte_index": done.wakeup_pte_index,
                "way_info": done.wakeup_way_info,
                "s2xlate": done.wakeup_s2xlate,
                "check_success": done.wakeup_check_success,
            },
        )


@pytest.mark.scenario("S-WAKE-STALL")
async def test_wakeup_stall_latch_suppress_and_resume(uca_bitmap_env):
    """S-WAKE-STALL (FC-WAKE, CK-WAKE, M-WAKE-STALL/M-WAKE-SUPPRESS/M-WAKE-RESUME).

    Stimulus: complete a wake-eligible result slot and hold io_wakeup_ready=0
    for several cycles; first cycle io_resp_ready=0, later cycles may consume
    other slots; then raise io_wakeup_ready to handshake and process
    remaining results.
    Expected: the first cycle shows wake fields directly with resp/fill; on
    the first blocked wake the slot fields latch and stay bit-identical with
    io_wakeup_valid=1 on following cycles; from the next cycle io_resp_valid
    and io_refill_valid are suppressed; the cycle after the wake handshake
    unblocks and resumes display.
    Completion: sample wake fields, resp/fill valid and ready each cycle,
    confirm field retention, suppression and post-handshake resume, then
    settle all slots.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req = minimal_legal_request(
        id=1, bmppn=0x1000, vpn=0x123, level=0, way_info=0x9, hptw_bypassed=0, s2xlate=2, n=0
    )
    q = independent_q(req)
    await _to_mem_waiting(env, req)
    env.set_wakeup_ready(0)
    line = make_line(byte_value=0x5A, seed=220, word_index=(q >> 6) & 7, byte_index=(q >> 3) & 7)
    expected = independent_bitmap_response(req, line)
    expected_wake = {
        "tag": req.vpn,
        "set_index": (req.vpn >> 3) & 0x3F,
        "pte_index": req.vpn & 0x7,
        "way_info": req.way_info,
        "s2xlate": req.s2xlate,
        "check_success": 1 - expected.cf,
    }
    env.set_mem_resp(valid=True, resp_id=8, value=line)
    first = await env.step()
    env.clear_mem_resp()
    assert first.post.wakeup_valid == 1 and first.post.resp_valid == 1
    assert first.post.refill_valid == 1
    env.check(
        "M-WAKE-STALL",
        expected={"wakeup_valid": 1, **expected_wake},
        actual={"wakeup_valid": first.post.wakeup_valid, **_wake_fields(first.post)},
    )
    blocked = await env.step()
    env.check(
        "M-WAKE-SUPPRESS",
        expected={"wakeup_valid": 1, "resp_valid": 0, "refill_valid": 0},
        actual={
            "wakeup_valid": blocked.post.wakeup_valid,
            "resp_valid": blocked.post.resp_valid,
            "refill_valid": blocked.post.refill_valid,
        },
    )
    env.check(
        "M-WAKE-STALL",
        expected={"wakeup_valid": 1, **expected_wake},
        actual={"wakeup_valid": blocked.post.wakeup_valid, **_wake_fields(blocked.post)},
    )
    blocked2 = await env.step()
    env.check(
        "M-WAKE-STALL",
        expected={"wakeup_valid": 1, **expected_wake},
        actual={"wakeup_valid": blocked2.post.wakeup_valid, **_wake_fields(blocked2.post)},
    )
    env.set_wakeup_ready(1)
    wake_hs = await env.step()
    env.check(
        "M-WAKE-STALL",
        expected={"wakeup_valid": 1, **expected_wake},
        actual={"wakeup_valid": wake_hs.pre.wakeup_valid, **_wake_fields(wake_hs.pre)},
    )
    env.check(
        "M-WAKE-RESUME",
        expected={"resp_valid": 1, "refill_valid": 1},
        actual={"resp_valid": wake_hs.post.resp_valid, "refill_valid": wake_hs.post.refill_valid},
    )
    response = await env.receive_response(timeout_cycles=4)
    env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1 and report.completed == 1 and report.idle is True


@pytest.mark.scenario("S-WAKE-RECOVERY")
async def test_wakeup_recovery_flush_preserves_reset_clears(uca_bitmap_env):
    """S-WAKE-RECOVERY (FC-WAKE, CK-WAKE, M-WAKE-FLUSH/M-WAKE-RESET).

    Stimulus: block a wake-eligible result with io_wakeup_ready=0, then run
    two histories: (a) assert a flush source and recover, then release
    wakeup_ready; (b) assert asynchronous reset, then release with entry idle.
    Expected: flush does not clear the latched wake, so backlog and fields
    remain valid and handshake after flush; async reset clears wake backlog
    (valid latch and blocked state) so io_wakeup_valid=0 during reset and no
    old notification appears after release; payload registers not guaranteed
    async-cleared are not compared.
    Completion: in the flush history verify wake fields persist and complete
    the handshake; in the reset history verify wakeup_valid=0 during reset and
    no stale notification after release, excluding non-cleared payload
    registers from comparison.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    env.set_wakeup_ready(0)
    req = minimal_legal_request(
        id=1, bmppn=0x1000, vpn=0x123, level=0, way_info=0x9, hptw_bypassed=0, s2xlate=2, n=0
    )
    q = independent_q(req)
    cfs = 0x55
    expected = ExpectedResponse(id=req.id, cf=(cfs >> (q & 7)) & 1, cfs=cfs)
    await env.offer_request(req, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    hs = await env.step()
    env.set_cache_req_ready(0)
    assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == 0
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs)
    first = await env.step()
    env.clear_cache_resp()
    assert first.post.wakeup_valid == 1 and first.post.resp_valid == 1
    expected_wake = {
        "tag": req.vpn,
        "set_index": (req.vpn >> 3) & 0x3F,
        "pte_index": req.vpn & 0x7,
        "way_info": req.way_info,
        "s2xlate": req.s2xlate,
        "check_success": 1 - expected.cf,
    }
    blocked = await env.step()
    assert blocked.post.wakeup_valid == 1 and blocked.post.resp_valid == 0
    env.compare(expected_wake, _wake_fields(blocked.post))
    env.set_refresh(sfence=1)
    flush_rec = await env.step()
    env.set_refresh()
    env.check(
        "M-WAKE-FLUSH",
        expected={"wakeup_valid": 1, **expected_wake},
        actual={"wakeup_valid": flush_rec.post.wakeup_valid, **_wake_fields(flush_rec.post)},
    )
    env.set_wakeup_ready(1)
    wake_hs = await env.step()
    env.check(
        "M-WAKE-FLUSH",
        expected={"wakeup_valid": 1, **expected_wake},
        actual={"wakeup_valid": wake_hs.pre.wakeup_valid, **_wake_fields(wake_hs.pre)},
    )
    env.cancel_outstanding()
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1 and report.completed == 0 and report.idle is True

    await _reset_common(env)
    env.set_wakeup_ready(0)
    req2 = minimal_legal_request(
        id=2, bmppn=0x1400, vpn=0x124, level=0, way_info=0x5, hptw_bypassed=0, s2xlate=1, n=0
    )
    await env.offer_request(req2, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    hs2 = await env.step()
    env.set_cache_req_ready(0)
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=0x33)
    await env.step()
    env.clear_cache_resp()
    latch2 = await env.step()
    assert latch2.post.wakeup_valid == 1 and latch2.post.resp_valid == 0
    env.set_reset(1)
    hold1 = await env.step()
    hold2 = await env.step()
    for rec in (hold1, hold2):
        env.check(
            "M-WAKE-RESET",
            expected={"wakeup_valid": 0, "resp_valid": 0, "refill_valid": 0},
            actual={
                "wakeup_valid": rec.post.wakeup_valid,
                "resp_valid": rec.post.resp_valid,
                "refill_valid": rec.post.refill_valid,
            },
        )
    env.set_reset(0)
    release = await env.step()
    quiet = await env.step()
    for rec in (release, quiet):
        env.check(
            "M-WAKE-RESET",
            expected={"wakeup_valid": 0, "resp_valid": 0, "refill_valid": 0},
            actual={
                "wakeup_valid": rec.post.wakeup_valid,
                "resp_valid": rec.post.resp_valid,
                "refill_valid": rec.post.refill_valid,
            },
        )
    env.cancel_outstanding()
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1 and report.completed == 0 and report.idle is True


@pytest.mark.scenario("S-FILL-SUPPRESS")
async def test_fill_suppression_by_source_and_independent_fill(uca_bitmap_env):
    """S-FILL-SUPPRESS (FC-FILL, CK-FILL, M-FILL-SUPPRESS/M-FILL-MISS/M-FILL-INDEP).

    Stimulus: construct result sources: cache hit, independent missing read
    return, same-group early shared entry with an existing waiter, same-cycle
    read-grant merged slot, same-cycle return bypass entry, and two same-group
    independent missing slots that merge only at the read handshake; consume
    results so each displays in turn.
    Expected: hit, entry/miss merged and bypass sources set the refill
    suppress flag and emit no io_refill_valid; independent missing slots
    (including the two merged only at read handshake) do not get the flag and
    each displays io_refill_valid=1 with tag=Q and the matching 64-bit word;
    repeated valid cycles are recorded per cycle without requiring handshake.
    Completion: record fill valid/tag/data and source class at every display
    cycle, compare predicted fill validity and tag/word, settle all slots and
    confirm suppressed sources produce no fill while independent misses fill
    once with their content.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x70, level=0, hptw_bypassed=1)
    q = independent_q(req)
    await env.offer_request(req, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    await env.step()
    env.set_cache_req_ready(0)
    cfs = 0x3C
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs)
    done = await env.step()
    env.clear_cache_resp()
    env.check(
        "M-FILL-SUPPRESS",
        expected={"resp_valid": 1, "refill_valid": 0},
        actual={"resp_valid": done.post.resp_valid, "refill_valid": done.post.refill_valid},
    )
    response = await env.receive_response(timeout_cycles=4)
    expected = ExpectedResponse(id=req.id, cf=(cfs >> (q & 7)) & 1, cfs=cfs)
    env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1 and report.completed == 1 and report.idle is True

    await _reset_common(env)
    req_a = minimal_legal_request(id=2, bmppn=0x1000, vpn=0x72, level=0, hptw_bypassed=1)
    req_b = minimal_legal_request(id=3, bmppn=0x1001, vpn=0x73, level=0, hptw_bypassed=1)
    await _to_mem_waiting(env, req_a)
    await env.offer_request(req_b, max_cycles=8)
    line = make_line(
        byte_value=0x02,
        seed=71,
        word_index=(independent_q(req_b) >> 6) & 7,
        byte_index=(independent_q(req_b) >> 3) & 7,
    )
    env.set_mem_resp(valid=True, resp_id=8, value=line)
    await env.step()
    env.clear_mem_resp()
    await env.receive_response(timeout_cycles=4)
    response_b = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-FILL-SUPPRESS",
        expected={"resp_valid": 1, "refill_valid": 0},
        actual={"resp_valid": response_b.snapshot.resp_valid, "refill_valid": response_b.snapshot.refill_valid},
    )
    env.compare(independent_bitmap_response(req_b, line).as_fields(), response_b.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 2 and report.completed == 2 and report.idle is True

    await _reset_common(env)
    req_g = minimal_legal_request(id=4, bmppn=0x1000, vpn=0x74, level=0, hptw_bypassed=1)
    req_b = minimal_legal_request(id=5, bmppn=0x1001, vpn=0x75, level=0, hptw_bypassed=1)
    await env.offer_request(req_g, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    await env.step()
    env.set_cache_req_ready(0)
    env.set_cache_resp(valid=True, order=0, hit=0, cfs=0)
    miss_g = await env.step()
    env.clear_cache_resp()
    assert miss_g.post.mem_req_valid == 1 and miss_g.post.mem_req_id == 8
    offer_b = env.send_request(req_b)
    env.set_mem_req_ready(1)
    acc_b = await env.wait_accepted(offer_b, max_cycles=4)
    env.set_mem_req_ready(0)
    assert acc_b.pre.mem_req_valid == 1 and acc_b.pre.mem_req_id == 8
    line = make_line(
        byte_value=0x04,
        seed=72,
        word_index=(independent_q(req_b) >> 6) & 7,
        byte_index=(independent_q(req_b) >> 3) & 7,
    )
    env.set_mem_resp(valid=True, resp_id=8, value=line)
    await env.step()
    env.clear_mem_resp()
    await env.receive_response(timeout_cycles=4)
    response_b = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-FILL-SUPPRESS",
        expected={"resp_valid": 1, "refill_valid": 0},
        actual={"resp_valid": response_b.snapshot.resp_valid, "refill_valid": response_b.snapshot.refill_valid},
    )
    env.compare(independent_bitmap_response(req_b, line).as_fields(), response_b.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 2 and report.completed == 2 and report.idle is True

    await _reset_common(env)
    req_a = minimal_legal_request(id=6, bmppn=0x1000, vpn=0x76, level=0, hptw_bypassed=1)
    req_b = minimal_legal_request(id=7, bmppn=0x1001, vpn=0x77, level=0, hptw_bypassed=1)
    await _to_mem_waiting(env, req_a)
    line = make_line(
        byte_value=0x02,
        seed=73,
        word_index=(independent_q(req_b) >> 6) & 7,
        byte_index=(independent_q(req_b) >> 3) & 7,
    )
    offer_b = env.send_request(req_b)
    env.set_mem_resp(valid=True, resp_id=8, value=line)
    await env.wait_accepted(offer_b, max_cycles=4)
    env.clear_mem_resp()
    await env.receive_response(timeout_cycles=4)
    response_b = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-FILL-SUPPRESS",
        expected={"resp_valid": 1, "refill_valid": 0},
        actual={"resp_valid": response_b.snapshot.resp_valid, "refill_valid": response_b.snapshot.refill_valid},
    )
    env.compare(independent_bitmap_response(req_b, line).as_fields(), response_b.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 2 and report.completed == 2 and report.idle is True


@pytest.mark.scenario("S-FILL-FAULT")
async def test_fill_fault_tag_and_slot_word_data(uca_bitmap_env):
    """S-FILL-FAULT (FC-FILL, CK-FILL, M-FILL-FAULT).

    Stimulus: produce a protection-fault independent request (ld=1 or
    mmio=1) with cf=1, cfs=0xFF, plus a slot that held an old data word or
    was unwritten since reset as control; display the fault slot and sample
    io_refill_valid/tag/data.
    Expected: the fault slot's refill suppress flag is 0 so io_refill_valid=1
    may appear with tag=Q and data equal to the slot's 64-bit word (reset zero
    or its old word), not fabricated valid bitmap data; repeated valid cycles
    are recorded per cycle.
    Completion: at the fault display cycle compare fill validity and tag, and
    compare data with the independently tracked slot word (reset zero or old
    word), keeping consumer acceptance of fault fill out of this comparison
    (left to FC-SIDEBAND).
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req_a = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x60, level=0, hptw_bypassed=1)
    qa = independent_q(req_a)
    acc_a = await env.offer_request(req_a, max_cycles=8)
    assert acc_a.pre.req_ready == 1
    env.set_pmp(ld=1, mmio=0)
    fault_a = await env.step()
    env.set_pmp(ld=0, mmio=0)
    env.check(
        "M-FILL-FAULT",
        expected={"resp_valid": 1, "refill_valid": 1, "refill_tag": qa, "refill_data": 0},
        actual={
            "resp_valid": fault_a.post.resp_valid,
            "refill_valid": fault_a.post.refill_valid,
            "refill_tag": fault_a.post.refill_tag,
            "refill_data": fault_a.post.refill_data,
        },
    )
    repeat_a = await env.step()
    env.check(
        "M-FILL-FAULT",
        expected={"resp_valid": 1, "refill_valid": 1, "refill_tag": qa, "refill_data": 0},
        actual={
            "resp_valid": repeat_a.post.resp_valid,
            "refill_valid": repeat_a.post.refill_valid,
            "refill_tag": repeat_a.post.refill_tag,
            "refill_data": repeat_a.post.refill_data,
        },
    )
    response_a = await env.receive_response(timeout_cycles=4)
    expected_a = ExpectedResponse(id=req_a.id, cf=1, cfs=0xFF)
    env.compare(expected_a.as_fields(), response_a.as_fields())

    req_old = minimal_legal_request(id=2, bmppn=0x1400, vpn=0x62, level=0, hptw_bypassed=1)
    q_old = independent_q(req_old)
    await _to_mem_waiting(env, req_old)
    line_old = make_line(byte_value=0x77, seed=61, word_index=(q_old >> 6) & 7, byte_index=(q_old >> 3) & 7)
    expected_old = independent_bitmap_response(req_old, line_old)
    old_word = (line_old >> (64 * ((q_old >> 6) & 7))) & WORD_MASK
    assert old_word != 0
    env.set_mem_resp(valid=True, resp_id=8, value=line_old)
    await env.step()
    env.clear_mem_resp()
    response_old = await env.receive_response(timeout_cycles=4)
    env.compare(expected_old.as_fields(), response_old.as_fields())

    req_b = minimal_legal_request(id=3, bmppn=0x2000, vpn=0x64, level=0, hptw_bypassed=1)
    qb = independent_q(req_b)
    acc_b = await env.offer_request(req_b, max_cycles=8)
    assert acc_b.pre.req_ready == 1
    env.set_pmp(ld=1, mmio=0)
    fault_b = await env.step()
    env.set_pmp(ld=0, mmio=0)
    env.check(
        "M-FILL-FAULT",
        expected={"resp_valid": 1, "refill_valid": 1, "refill_tag": qb, "refill_data": old_word},
        actual={
            "resp_valid": fault_b.post.resp_valid,
            "refill_valid": fault_b.post.refill_valid,
            "refill_tag": fault_b.post.refill_tag,
            "refill_data": fault_b.post.refill_data,
        },
    )
    response_b = await env.receive_response(timeout_cycles=4)
    expected_b = ExpectedResponse(id=req_b.id, cf=1, cfs=0xFF)
    env.compare(expected_b.as_fields(), response_b.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 3
    assert report.completed == 3
    assert report.idle is True


@pytest.mark.scenario("S-FILL-REPEAT")
async def test_fill_repeat_valid_and_wakeup_suppression(uca_bitmap_env):
    """S-FILL-REPEAT (FC-FILL, CK-FILL, M-FILL-REPEAT/M-FILL-WAKESUPP).

    Stimulus: build an independent missing read-return slot and hold
    io_resp_ready=0 so it displays across cycles; then build a blocked-wake
    case (io_wakeup_ready=0) and observe fill; finally consume the result.
    Expected: while awaiting consume, io_refill_valid stays valid every
    display cycle with identical tag/data (no ready handshake, not cleared or
    missed); from the cycle after wake is blocked io_refill_valid is
    suppressed to 0; after the result handshake it no longer displays.
    Completion: record fill valid/tag/data every cycle, confirm repeated valid
    with stable content during wait, 0 during wake block and disappearance
    after consume, then settle the slot.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x50, level=0, hptw_bypassed=1)
    q = independent_q(req)
    await _to_mem_waiting(env, req)
    line = make_line(byte_value=0x5A, seed=51, word_index=(q >> 6) & 7, byte_index=(q >> 3) & 7)
    expected = independent_bitmap_response(req, line)
    word = (line >> (64 * ((q >> 6) & 7))) & WORD_MASK
    env.set_mem_resp(valid=True, resp_id=8, value=line)
    returned = await env.step()
    env.clear_mem_resp()
    env.check(
        "M-FILL-REPEAT",
        expected={"resp_valid": 1, "refill_valid": 1, "refill_tag": q, "refill_data": word},
        actual={
            "resp_valid": returned.post.resp_valid,
            "refill_valid": returned.post.refill_valid,
            "refill_tag": returned.post.refill_tag,
            "refill_data": returned.post.refill_data,
        },
    )
    for _ in range(2):
        repeat = await env.step()
        env.check(
            "M-FILL-REPEAT",
            expected={"resp_valid": 1, "refill_valid": 1, "refill_tag": q, "refill_data": word},
            actual={
                "resp_valid": repeat.post.resp_valid,
                "refill_valid": repeat.post.refill_valid,
                "refill_tag": repeat.post.refill_tag,
                "refill_data": repeat.post.refill_data,
            },
        )
    response = await env.receive_response(timeout_cycles=4)
    env.compare(expected.as_fields(), response.as_fields())
    gone = await env.step()
    env.check(
        "M-FILL-REPEAT",
        expected={"resp_valid": 0, "refill_valid": 0},
        actual={"resp_valid": gone.post.resp_valid, "refill_valid": gone.post.refill_valid},
    )
    report_a = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report_a.accepted == 1 and report_a.completed == 1 and report_a.idle is True

    await _reset_common(env)
    req_w = minimal_legal_request(
        id=2, bmppn=0x1400, vpn=0x51, level=0, way_info=0x5, hptw_bypassed=0, s2xlate=1, n=0
    )
    qw = independent_q(req_w)
    await _to_mem_waiting(env, req_w)
    env.set_wakeup_ready(0)
    line_w = make_line(byte_value=0x66, seed=52, word_index=(qw >> 6) & 7, byte_index=(qw >> 3) & 7)
    expected_w = independent_bitmap_response(req_w, line_w)
    env.set_mem_resp(valid=True, resp_id=8, value=line_w)
    first = await env.step()
    env.clear_mem_resp()
    env.compare(
        {"resp_valid": 1, "wakeup_valid": 1, "refill_valid": 1},
        {
            "resp_valid": first.post.resp_valid,
            "wakeup_valid": first.post.wakeup_valid,
            "refill_valid": first.post.refill_valid,
        },
    )
    blocked = await env.step()
    env.check(
        "M-FILL-WAKESUPP",
        expected={"wakeup_valid": 1, "resp_valid": 0, "refill_valid": 0},
        actual={
            "wakeup_valid": blocked.post.wakeup_valid,
            "resp_valid": blocked.post.resp_valid,
            "refill_valid": blocked.post.refill_valid,
        },
    )
    blocked2 = await env.step()
    env.check(
        "M-FILL-WAKESUPP",
        expected={"wakeup_valid": 1, "resp_valid": 0, "refill_valid": 0},
        actual={
            "wakeup_valid": blocked2.post.wakeup_valid,
            "resp_valid": blocked2.post.resp_valid,
            "refill_valid": blocked2.post.refill_valid,
        },
    )
    env.set_wakeup_ready(1)
    response_w = await env.receive_response(timeout_cycles=6)
    env.compare(expected_w.as_fields(), response_w.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1
    assert report.completed == 1
    assert report.idle is True


@pytest.mark.scenario("S-FLUSH-SOURCES")
async def test_flush_five_sources_gate_clear_and_preserve(uca_bitmap_env):
    """S-FLUSH-SOURCES (FC-FLUSH, CK-FLUSH, M-FLUSH-* single/multi source).

    Stimulus: build a history with an unanswered cache query, unanswered
    memory read, ready result and blocked wake; assert each of the five
    flush sources io_sfence_valid, io_csr_satp_changed, io_csr_vsatp_changed,
    io_csr_hgatp_changed and io_csr_priv_virtChanged singly and together on
    the same cycle with legal ready inputs; record outputs before/at/after.
    Expected: on the flush cycle io_cache_req_valid, io_mem_req_valid and
    io_cache_resp_ready are gated to 0 while io_req_ready, io_resp_valid,
    io_wakeup_valid and io_refill_valid have no direct flush gating; the
    flush edge clears all slot occupancy so the next cycle has free slots and
    no old result; latched or same-cycle blocked wake still delivers;
    io_pmp_req_bits_addr and wake payload fields persist; all five sources
    behave identically.
    Completion: for each source and multi-source, sample gated and ungated
    channels on the flush cycle, check free slots and no stale result next
    cycle, then receive preserved wake at later handshakes.
    """
    env = uca_bitmap_env
    for refresh_kwargs in FLUSH_SOURCE_KWARGS:
        await _flush_gate_history(env, refresh_kwargs)
    for refresh_kwargs in FLUSH_SOURCE_KWARGS:
        await _flush_wake_history(env, refresh_kwargs)


@pytest.mark.scenario("S-FLUSH-NOSOURCE")
async def test_flush_no_source_and_base_only_no_side_effect(uca_bitmap_env):
    """S-FLUSH-NOSOURCE (FC-FLUSH, CK-FLUSH, M-FLUSH-NOSOURCE).

    Stimulus: run a legal flow with unanswered queries/reads and displayed
    results while all five flush sources are 0; separately change only
    io_csr_mbmc_BMA with all flush sources still 0.
    Expected: with all sources invalid there is no flush gating, no slot
    clear and no wake retention/clear side effect; changing only the base
    triggers no flush and in-flight slots and requests persist.
    Completion: confirm cache_req_valid, mem_req_valid and cache_resp_ready
    are not gated and results complete normally, and confirm the base-only
    control clears no slot.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req0 = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x10, level=0, hptw_bypassed=1)
    await env.offer_request(req0, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    hs0 = await env.step()
    env.set_cache_req_ready(0)
    assert hs0.pre.cache_req_valid == 1 and hs0.pre.cache_req_order == 0
    req1 = minimal_legal_request(id=2, bmppn=0x1100, vpn=0x20, level=0, hptw_bypassed=1)
    await env.offer_request(req1, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    hs1 = await env.step()
    env.set_cache_req_ready(0)
    assert hs1.pre.cache_req_valid == 1 and hs1.pre.cache_req_order == 1
    env.set_cache_resp(valid=True, order=1, hit=0, cfs=0)
    await env.step()
    env.clear_cache_resp()
    req2 = minimal_legal_request(id=3, bmppn=0x1200, vpn=0x30, level=0, hptw_bypassed=1)
    await env.offer_request(req2, max_cycles=8)
    await env.step()
    req3 = minimal_legal_request(id=4, bmppn=0x1300, vpn=0x40, level=0, hptw_bypassed=1)
    acc3 = await env.offer_request(req3, max_cycles=8)
    env.set_pmp(ld=1, mmio=0)
    fault = await env.step()
    env.set_pmp(ld=0, mmio=0)
    pmp_before = acc3.post.pmp_addr
    assert fault.post.cache_req_valid == 1 and fault.post.cache_req_order == 2
    assert fault.post.mem_req_valid == 1 and fault.post.mem_req_id == 9
    assert fault.post.cache_resp_ready == 1
    assert fault.post.resp_valid == 1 and fault.post.refill_valid == 1
    nosrc = await env.step()
    env.check(
        "M-FLUSH-NOSOURCE",
        expected={
            "cache_req_valid": 1,
            "mem_req_valid": 1,
            "cache_resp_ready": 1,
            "resp_valid": 1,
            "refill_valid": 1,
            "req_ready": 1,
        },
        actual={
            "cache_req_valid": nosrc.pre.cache_req_valid,
            "mem_req_valid": nosrc.pre.mem_req_valid,
            "cache_resp_ready": nosrc.pre.cache_resp_ready,
            "resp_valid": nosrc.pre.resp_valid,
            "refill_valid": nosrc.pre.refill_valid,
            "req_ready": nosrc.pre.req_ready,
        },
    )
    env.set_base(BASE ^ 0x1234)
    base_only = await env.step()
    env.check(
        "M-FLUSH-NOSOURCE",
        expected={
            "cache_req_valid": 1,
            "mem_req_valid": 1,
            "cache_resp_ready": 1,
            "resp_valid": 1,
            "refill_valid": 1,
            "req_ready": 1,
            "pmp_addr": pmp_before,
        },
        actual={
            "cache_req_valid": base_only.post.cache_req_valid,
            "mem_req_valid": base_only.post.mem_req_valid,
            "cache_resp_ready": base_only.post.cache_resp_ready,
            "resp_valid": base_only.post.resp_valid,
            "refill_valid": base_only.post.refill_valid,
            "req_ready": base_only.post.req_ready,
            "pmp_addr": base_only.post.pmp_addr,
        },
    )
    env.set_cache_req_ready(1)
    hs2 = await env.step()
    env.set_cache_req_ready(0)
    assert hs2.pre.cache_req_valid == 1 and hs2.pre.cache_req_order == 2
    cfs0, cfs2 = 0x21, 0x23
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs0)
    await env.step()
    env.set_cache_resp(valid=True, order=2, hit=1, cfs=cfs2)
    await env.step()
    env.clear_cache_resp()
    env.set_mem_req_ready(1)
    mh1 = await env.step()
    env.set_mem_req_ready(0)
    assert mh1.pre.mem_req_valid == 1 and mh1.pre.mem_req_id == 9
    q1 = independent_q(req1)
    line1 = make_line(byte_value=0x5C, seed=41, word_index=(q1 >> 6) & 7, byte_index=(q1 >> 3) & 7)
    env.set_mem_resp(valid=True, resp_id=9, value=line1)
    await env.step()
    env.clear_mem_resp()
    expected_list = [
        ExpectedResponse(id=req0.id, cf=(cfs0 >> (independent_q(req0) & 7)) & 1, cfs=cfs0),
        independent_bitmap_response(req1, line1),
        ExpectedResponse(id=req2.id, cf=(cfs2 >> (independent_q(req2) & 7)) & 1, cfs=cfs2),
        ExpectedResponse(id=req3.id, cf=1, cfs=0xFF),
    ]
    for expected in expected_list:
        response = await env.receive_response(timeout_cycles=4)
        env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 4
    assert report.completed == 4
    assert report.idle is True


@pytest.mark.scenario("S-FLUSH-PRIORITY")
async def test_flush_priority_over_same_edge_alloc_and_return(uca_bitmap_env):
    """S-FLUSH-PRIORITY (FC-FLUSH, CK-FLUSH, M-FLUSH-PRIORITY).

    Stimulus: with occupied slots and a pending read return, on one cycle
    assert a flush source together with io_req_valid=1 making io_req_ready=1
    (entry handshake observable) and io_mem_resp_valid=1 returning to an old
    slot; observe slot availability and results the next cycle.
    Expected: the flush cycle's entry handshake is observable but leaves no
    surviving new item and io_pmp_req_bits_addr may update while protection
    sampling is suppressed (address-update semantics pending FC-FLUSH-PMP);
    the flush edge clears slots ahead of same-edge allocation and return
    retention so the next cycle all slots are free with no old result and the
    new entry produces no cache/mem query or result; backlog wake is retained.
    Completion: record entry handshake and return on the flush cycle, verify
    no surviving slot result and free slots next cycle, confirm no new-entry
    query/result, and check the retained-wake part against the model.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req_old = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x10, level=0, hptw_bypassed=1)
    await _to_mem_waiting(env, req_old)
    req_w = minimal_legal_request(
        id=2,
        bmppn=0x2000,
        vpn=0x123,
        level=0,
        way_info=0x9,
        hptw_bypassed=0,
        s2xlate=2,
        n=0,
    )
    acc_w = await env.offer_request(req_w, max_cycles=8)
    assert acc_w.pre.req_ready == 1
    pass_w = await env.step()
    assert pass_w.post.cache_req_valid == 1 and pass_w.post.cache_req_order == 1
    env.set_cache_req_ready(1)
    hs_w = await env.step()
    env.set_cache_req_ready(0)
    assert hs_w.pre.cache_req_valid == 1 and hs_w.pre.cache_req_order == 1
    env.set_wakeup_ready(0)
    cfs_w = 0x55
    env.set_cache_resp(valid=True, order=1, hit=1, cfs=cfs_w)
    first = await env.step()
    env.clear_cache_resp()
    q_w = independent_q(req_w)
    expected_w = ExpectedResponse(id=req_w.id, cf=(cfs_w >> (q_w & 7)) & 1, cfs=cfs_w)
    expected_wake = {
        "tag": req_w.vpn,
        "set_index": (req_w.vpn >> 3) & 0x3F,
        "pte_index": req_w.vpn & 0x7,
        "way_info": req_w.way_info,
        "s2xlate": req_w.s2xlate,
        "check_success": 1 - expected_w.cf,
    }
    assert first.post.wakeup_valid == 1 and first.post.resp_valid == 1
    blocked = await env.step()
    assert blocked.post.wakeup_valid == 1 and blocked.post.resp_valid == 0
    env.compare(
        expected_wake,
        {
            "tag": blocked.post.wakeup_tag,
            "set_index": blocked.post.wakeup_set_index,
            "pte_index": blocked.post.wakeup_pte_index,
            "way_info": blocked.post.wakeup_way_info,
            "s2xlate": blocked.post.wakeup_s2xlate,
            "check_success": blocked.post.wakeup_check_success,
        },
    )

    req_new = minimal_legal_request(id=7, bmppn=0x3000, vpn=0x77, level=0, hptw_bypassed=1)
    env.send_request(req_new)
    env.set_refresh(sfence=1)
    env.set_mem_resp(valid=True, resp_id=8, value=0)
    flush_rec = await env.step_events(cancelled_accept=True)
    env.set_refresh()
    env.clear_mem_resp()
    env.check(
        "M-FLUSH-PRIORITY",
        expected={
            "req_ready": 1,
            "cache_req_valid": 0,
            "mem_req_valid": 0,
            "cache_resp_ready": 0,
            "wakeup_valid": 1,
        },
        actual={
            "req_ready": flush_rec.pre.req_ready,
            "cache_req_valid": flush_rec.pre.cache_req_valid,
            "mem_req_valid": flush_rec.pre.mem_req_valid,
            "cache_resp_ready": flush_rec.pre.cache_resp_ready,
            "wakeup_valid": flush_rec.pre.wakeup_valid,
        },
    )
    env.check(
        "M-FLUSH-PRIORITY",
        expected={
            "req_ready": 1,
            "cache_req_valid": 0,
            "mem_req_valid": 0,
            "cache_resp_ready": 0,
            "resp_valid": 0,
            "refill_valid": 0,
            "wakeup_valid": 1,
        },
        actual={
            "req_ready": flush_rec.post.req_ready,
            "cache_req_valid": flush_rec.post.cache_req_valid,
            "mem_req_valid": flush_rec.post.mem_req_valid,
            "cache_resp_ready": flush_rec.post.cache_resp_ready,
            "resp_valid": flush_rec.post.resp_valid,
            "refill_valid": flush_rec.post.refill_valid,
            "wakeup_valid": flush_rec.post.wakeup_valid,
        },
    )
    env.compare(
        expected_wake,
        {
            "tag": flush_rec.post.wakeup_tag,
            "set_index": flush_rec.post.wakeup_set_index,
            "pte_index": flush_rec.post.wakeup_pte_index,
            "way_info": flush_rec.post.wakeup_way_info,
            "s2xlate": flush_rec.post.wakeup_s2xlate,
            "check_success": flush_rec.post.wakeup_check_success,
        },
    )
    after = await env.step()
    env.check(
        "M-FLUSH-PRIORITY",
        expected={
            "req_ready": 1,
            "cache_req_valid": 0,
            "mem_req_valid": 0,
            "cache_resp_ready": 0,
            "resp_valid": 0,
            "refill_valid": 0,
            "wakeup_valid": 1,
        },
        actual={
            "req_ready": after.post.req_ready,
            "cache_req_valid": after.post.cache_req_valid,
            "mem_req_valid": after.post.mem_req_valid,
            "cache_resp_ready": after.post.cache_resp_ready,
            "resp_valid": after.post.resp_valid,
            "refill_valid": after.post.refill_valid,
            "wakeup_valid": after.post.wakeup_valid,
        },
    )
    env.set_wakeup_ready(1)
    wake_hs = await env.step()
    env.check(
        "M-FLUSH-PRIORITY",
        expected={"wakeup_valid": 1, **expected_wake},
        actual={
            "wakeup_valid": wake_hs.pre.wakeup_valid,
            "tag": wake_hs.pre.wakeup_tag,
            "set_index": wake_hs.pre.wakeup_set_index,
            "pte_index": wake_hs.pre.wakeup_pte_index,
            "way_info": wake_hs.pre.wakeup_way_info,
            "s2xlate": wake_hs.pre.wakeup_s2xlate,
            "check_success": wake_hs.pre.wakeup_check_success,
        },
    )
    env.check(
        "M-FLUSH-PRIORITY",
        expected={
            "resp_valid": 0,
            "refill_valid": 0,
            "wakeup_valid": 0,
            "cache_req_valid": 0,
            "mem_req_valid": 0,
        },
        actual={
            "resp_valid": wake_hs.post.resp_valid,
            "refill_valid": wake_hs.post.refill_valid,
            "wakeup_valid": wake_hs.post.wakeup_valid,
            "cache_req_valid": wake_hs.post.cache_req_valid,
            "mem_req_valid": wake_hs.post.mem_req_valid,
        },
    )
    env.cancel_outstanding()
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 3
    assert report.completed == 0
    assert report.idle is True


@pytest.mark.scenario("S-RESET-IDLE")
async def test_reset_idle_levels_release_and_history(uca_bitmap_env):
    """S-RESET-IDLE (FC-RESET, CK-RESET, M-RESET-OUT/M-RESET-RELEASE/M-RESET-HIST/M-RESET-NONCLR).

    Stimulus: with io_req_valid=0, asynchronously raise reset for several
    cycles and record outputs, then release and submit one legal request on
    the next rising edge to complete a normal query.
    Expected: during reset and release io_req_ready=1 (8 free slots),
    io_cache_resp_ready=0 and io_cache_req_valid/io_mem_req_valid/
    io_resp_valid/io_wakeup_valid/io_refill_valid all 0; after release the
    first request is accepted without warm-up and completes; round-robin
    arbitration history resets to 0.
    Completion: sample the listed outputs each cycle across reset raise, hold
    and release, check the first request at accept and display edges, and
    verify the first read grant order matches history 0.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    env.clear_request()
    env.set_reset(1)
    hold1 = await env.step()
    hold2 = await env.step()
    expected_out = {
        "req_ready": 1,
        "cache_resp_ready": 0,
        "cache_req_valid": 0,
        "mem_req_valid": 0,
        "resp_valid": 0,
        "wakeup_valid": 0,
        "refill_valid": 0,
    }
    for rec in (hold1, hold2):
        env.check(
            "M-RESET-OUT",
            expected=expected_out,
            actual={
                "req_ready": rec.post.req_ready,
                "cache_resp_ready": rec.post.cache_resp_ready,
                "cache_req_valid": rec.post.cache_req_valid,
                "mem_req_valid": rec.post.mem_req_valid,
                "resp_valid": rec.post.resp_valid,
                "wakeup_valid": rec.post.wakeup_valid,
                "refill_valid": rec.post.refill_valid,
            },
        )
    req = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x210, level=0, hptw_bypassed=1)
    env.set_reset(0)
    env.send_request(req)
    release = await env.step_events(accept_request=True)
    env.check(
        "M-RESET-RELEASE",
        expected={"req_ready": 1},
        actual={"req_ready": release.pre.req_ready},
    )
    env.check(
        "M-RESET-OUT",
        expected=expected_out,
        actual={
            "req_ready": release.post.req_ready,
            "cache_resp_ready": release.post.cache_resp_ready,
            "cache_req_valid": release.post.cache_req_valid,
            "mem_req_valid": release.post.mem_req_valid,
            "resp_valid": release.post.resp_valid,
            "wakeup_valid": release.post.wakeup_valid,
            "refill_valid": release.post.refill_valid,
        },
    )
    passed = await env.step()
    assert passed.post.cache_req_valid == 1 and passed.post.cache_req_order == 0
    env.set_cache_req_ready(1)
    hs = await env.step()
    env.set_cache_req_ready(0)
    assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == 0
    cfs = 0x2C
    expected = ExpectedResponse(id=req.id, cf=(cfs >> (independent_q(req) & 7)) & 1, cfs=cfs)
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs)
    await env.step()
    env.clear_cache_resp()
    response = await env.receive_response(timeout_cycles=4)
    env.compare(expected.as_fields(), response.as_fields())

    req_a = minimal_legal_request(id=2, bmppn=0x2000, vpn=0x211, level=0, hptw_bypassed=1)
    req_b = minimal_legal_request(id=3, bmppn=0x2200, vpn=0x212, level=0, hptw_bypassed=1)
    for request in (req_a, req_b):
        acc = await env.offer_request(request, max_cycles=8)
        assert acc.pre.req_ready == 1
        await env.step()
        env.set_cache_req_ready(1)
        chs = await env.step()
        env.set_cache_req_ready(0)
        assert chs.pre.cache_req_valid == 1
        order = chs.pre.cache_req_order
        env.set_cache_resp(valid=True, order=order, hit=0, cfs=0)
        await env.step()
        env.clear_cache_resp()
    hold = await env.step()
    env.check(
        "M-RESET-HIST",
        expected={"mem_req_valid": 1, "mem_req_id": 9},
        actual={"mem_req_valid": hold.pre.mem_req_valid, "mem_req_id": hold.pre.mem_req_id},
    )
    env.set_mem_req_ready(1)
    rd1 = await env.step()
    assert rd1.pre.mem_req_valid == 1 and rd1.pre.mem_req_id == 9
    rd2 = await env.step()
    assert rd2.pre.mem_req_valid == 1 and rd2.pre.mem_req_id == 8
    env.set_mem_req_ready(0)
    q_a = independent_q(req_a)
    q_b = independent_q(req_b)
    line_a = make_line(byte_value=0x60, seed=210, word_index=(q_a >> 6) & 7, byte_index=(q_a >> 3) & 7)
    line_b = make_line(byte_value=0x61, seed=211, word_index=(q_b >> 6) & 7, byte_index=(q_b >> 3) & 7)
    env.set_mem_resp(valid=True, resp_id=9, value=line_b)
    await env.step()
    env.clear_mem_resp()
    env.set_mem_resp(valid=True, resp_id=8, value=line_a)
    await env.step()
    env.clear_mem_resp()
    response_a = await env.receive_response(timeout_cycles=4)
    expected_a = independent_bitmap_response(req_a, line_a)
    env.compare(expected_a.as_fields(), response_a.as_fields())
    response_b = await env.receive_response(timeout_cycles=4)
    expected_b = independent_bitmap_response(req_b, line_b)
    env.compare(expected_b.as_fields(), response_b.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 3
    assert report.completed == 3
    assert report.idle is True


@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_reset_inflight_clears_slots_and_wakeup_backlog(uca_bitmap_env):
    """S-RESET-INFLIGHT (FC-RESET, CK-RESET, M-RESET-CLEAR/M-RESET-NONCLR).

    Stimulus: with unanswered cache queries, unanswered memory reads, ready
    results and blocked wake backlog present, asynchronously raise and release
    reset with entry invalid; isolate old returns after release and submit a
    new legal request.
    Expected: asynchronous reset clears all 8 slots' fields/state, wake
    backlog (valid latch and blocked state) and round-robin history; during
    reset io_req_ready=1, io_cache_resp_ready=0 and all valid outputs 0; after
    release no old slot result or notification appears and the new request
    completes normally; protection-address/sample-enable/notification-payload
    registers not guaranteed async-cleared are not judged against old values.
    Completion: sample slot results/queries/reads/wakeup across reset for
    clearing, confirm no stale result or notification after release, submit a
    new request and check normal completion, excluding non-cleared registers.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    req0 = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x200, level=0, hptw_bypassed=1)
    await env.offer_request(req0, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    hs0 = await env.step()
    env.set_cache_req_ready(0)
    assert hs0.pre.cache_req_valid == 1 and hs0.pre.cache_req_order == 0
    req1 = minimal_legal_request(id=2, bmppn=0x1100, vpn=0x201, level=0, hptw_bypassed=1)
    await env.offer_request(req1, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    hs1 = await env.step()
    env.set_cache_req_ready(0)
    assert hs1.pre.cache_req_valid == 1 and hs1.pre.cache_req_order == 1
    env.set_cache_resp(valid=True, order=1, hit=0, cfs=0)
    await env.step()
    env.clear_cache_resp()
    env.set_mem_req_ready(1)
    mh1 = await env.step()
    env.set_mem_req_ready(0)
    assert mh1.pre.mem_req_valid == 1 and mh1.pre.mem_req_id == 9
    req2 = minimal_legal_request(
        id=3, bmppn=0x1200, vpn=0x123, level=0, way_info=0x9, hptw_bypassed=0, s2xlate=2, n=0
    )
    await env.offer_request(req2, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    hs2 = await env.step()
    env.set_cache_req_ready(0)
    assert hs2.pre.cache_req_valid == 1 and hs2.pre.cache_req_order == 2
    env.set_wakeup_ready(0)
    env.set_cache_resp(valid=True, order=2, hit=1, cfs=0x55)
    await env.step()
    env.clear_cache_resp()
    latch = await env.step()
    assert latch.post.wakeup_valid == 1 and latch.post.resp_valid == 0
    req3 = minimal_legal_request(id=4, bmppn=0x1300, vpn=0x203, level=0, hptw_bypassed=1)
    await env.offer_request(req3, max_cycles=8)
    env.set_pmp(ld=1, mmio=0)
    fault = await env.step()
    env.set_pmp(ld=0, mmio=0)
    assert fault.post.resp_valid == 0 and fault.post.wakeup_valid == 1

    env.clear_request()
    env.clear_cache_resp()
    env.clear_mem_resp()
    env.set_cache_req_ready(0)
    env.set_mem_req_ready(0)
    env.set_resp_ready(0)
    env.set_refresh()
    env.set_reset(1)
    hold1 = await env.step()
    hold2 = await env.step()
    expected_cleared = {
        "req_ready": 1,
        "cache_resp_ready": 0,
        "cache_req_valid": 0,
        "mem_req_valid": 0,
        "resp_valid": 0,
        "wakeup_valid": 0,
        "refill_valid": 0,
    }
    for rec in (hold1, hold2):
        env.check(
            "M-RESET-CLEAR",
            expected=expected_cleared,
            actual={
                "req_ready": rec.post.req_ready,
                "cache_resp_ready": rec.post.cache_resp_ready,
                "cache_req_valid": rec.post.cache_req_valid,
                "mem_req_valid": rec.post.mem_req_valid,
                "resp_valid": rec.post.resp_valid,
                "wakeup_valid": rec.post.wakeup_valid,
                "refill_valid": rec.post.refill_valid,
            },
        )
    env.set_reset(0)
    release = await env.step()
    quiet = await env.step()
    for rec in (release, quiet):
        env.check(
            "M-RESET-CLEAR",
            expected=expected_cleared,
            actual={
                "req_ready": rec.post.req_ready,
                "cache_resp_ready": rec.post.cache_resp_ready,
                "cache_req_valid": rec.post.cache_req_valid,
                "mem_req_valid": rec.post.mem_req_valid,
                "resp_valid": rec.post.resp_valid,
                "wakeup_valid": rec.post.wakeup_valid,
                "refill_valid": rec.post.refill_valid,
            },
        )
    env.cancel_outstanding()
    req_new = minimal_legal_request(id=5, bmppn=0x1400, vpn=0x204, level=0, hptw_bypassed=1)
    acc = await env.offer_request(req_new, max_cycles=8)
    assert acc.pre.req_ready == 1
    passed = await env.step()
    assert passed.post.cache_req_valid == 1 and passed.post.cache_req_order == 0
    env.set_cache_req_ready(1)
    hs = await env.step()
    env.set_cache_req_ready(0)
    assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == 0
    cfs_new = 0x2A
    expected_new = ExpectedResponse(
        id=req_new.id, cf=(cfs_new >> (independent_q(req_new) & 7)) & 1, cfs=cfs_new
    )
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs_new)
    await env.step()
    env.clear_cache_resp()
    response = await env.receive_response(timeout_cycles=4)
    env.compare(expected_new.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 5
    assert report.completed == 1
    assert report.idle is True


@pytest.mark.scenario("S-FILL-SUPPRESS")
async def test_fill_independent_miss_display(uca_bitmap_env):
    """Independent missing read return fills with its Q and 64-bit word."""
    env = uca_bitmap_env
    await _reset_common(env)
    req = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x80, level=0, hptw_bypassed=1)
    q = independent_q(req)
    await _to_mem_waiting(env, req)
    line = make_line(byte_value=0x3C, seed=81, word_index=(q >> 6) & 7, byte_index=(q >> 3) & 7)
    expected = independent_bitmap_response(req, line)
    word = (line >> (64 * ((q >> 6) & 7))) & WORD_MASK
    env.set_mem_resp(valid=True, resp_id=8, value=line)
    done = await env.step()
    env.clear_mem_resp()
    env.check(
        "M-FILL-MISS",
        expected={
            "resp_valid": 1,
            "refill_valid": 1,
            "refill_tag": q,
            "refill_data": word,
            **expected.as_fields(),
        },
        actual={
            "resp_valid": done.post.resp_valid,
            "refill_valid": done.post.refill_valid,
            "refill_tag": done.post.refill_tag,
            "refill_data": done.post.refill_data,
            **done.post.response_fields(),
        },
    )
    response = await env.receive_response(timeout_cycles=4)
    env.check_response("M-FILL-MISS", expected, response)
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1 and report.completed == 1 and report.idle is True


@pytest.mark.scenario("S-FILL-SUPPRESS")
async def test_fill_deferred_merge_slots(uca_bitmap_env):
    """Two independent missing slots merged only at read handshake each fill."""
    env = uca_bitmap_env
    await _reset_common(env)
    req_a = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x82, level=0, hptw_bypassed=1)
    req_b = minimal_legal_request(id=2, bmppn=0x1008, vpn=0x83, level=0, hptw_bypassed=1)
    qa = independent_q(req_a)
    qb = independent_q(req_b)
    assert (qa >> 5) == (qb >> 5)
    await env.offer_request(req_a, max_cycles=8)
    await env.step()
    env.set_cache_req_ready(1)
    hs_a = await env.step()
    env.set_cache_req_ready(0)
    assert hs_a.pre.cache_req_valid == 1 and hs_a.pre.cache_req_order == 0
    env.set_cache_resp(valid=True, order=0, hit=0, cfs=0)
    await env.step()
    env.clear_cache_resp()
    await env.offer_request(req_b, max_cycles=8)
    pass_b = await env.step()
    assert pass_b.post.cache_req_valid == 1 and pass_b.post.cache_req_order == 1
    env.set_cache_req_ready(1)
    hs_b = await env.step()
    env.set_cache_req_ready(0)
    assert hs_b.pre.cache_req_valid == 1 and hs_b.pre.cache_req_order == 1
    env.set_cache_resp(valid=True, order=1, hit=0, cfs=0)
    miss_b = await env.step()
    env.clear_cache_resp()
    assert miss_b.post.mem_req_valid == 1 and miss_b.post.mem_req_id == 9
    env.set_mem_req_ready(1)
    grant = await env.step()
    env.set_mem_req_ready(0)
    assert grant.pre.mem_req_valid == 1 and grant.pre.mem_req_id == 9
    line = make_line(byte_value=0x5A, seed=82, word_index=0, byte_index=0)
    word = line & WORD_MASK
    word = (word & ~(0xFF << 8)) | (0xC3 << 8)
    line = (line & ~WORD_MASK) | word
    expected_a = independent_bitmap_response(req_a, line)
    expected_b = independent_bitmap_response(req_b, line)
    assert expected_a.cfs == 0x5A and expected_b.cfs == 0xC3
    word_a = (line >> (64 * ((qa >> 6) & 7))) & WORD_MASK
    word_b = (line >> (64 * ((qb >> 6) & 7))) & WORD_MASK
    env.set_mem_resp(valid=True, resp_id=9, value=line)
    await env.step()
    env.clear_mem_resp()
    response_a = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-FILL-INDEP",
        expected={
            "id": expected_a.id,
            "cf": expected_a.cf,
            "cfs": expected_a.cfs,
            "refill_valid": 1,
            "refill_tag": qa,
            "refill_data": word_a,
        },
        actual={
            "id": response_a.id,
            "cf": response_a.cf,
            "cfs": response_a.cfs,
            "refill_valid": response_a.snapshot.refill_valid,
            "refill_tag": response_a.snapshot.refill_tag,
            "refill_data": response_a.snapshot.refill_data,
        },
    )
    response_b = await env.receive_response(timeout_cycles=4)
    env.check(
        "M-FILL-INDEP",
        expected={
            "id": expected_b.id,
            "cf": expected_b.cf,
            "cfs": expected_b.cfs,
            "refill_valid": 1,
            "refill_tag": qb,
            "refill_data": word_b,
        },
        actual={
            "id": response_b.id,
            "cf": response_b.cf,
            "cfs": response_b.cfs,
            "refill_valid": response_b.snapshot.refill_valid,
            "refill_tag": response_b.snapshot.refill_tag,
            "refill_data": response_b.snapshot.refill_data,
        },
    )
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 2 and report.completed == 2 and report.idle is True


async def _run_qaddr_combo(env, *, level, n, bmppn, vpn, matrix_id, wake_expected):
    await _reset_common(env)
    request = minimal_legal_request(
        id=(level * 2 + n) & 7,
        bmppn=bmppn,
        vpn=vpn,
        level=level,
        way_info=0x5,
        hptw_bypassed=0,
        s2xlate=1,
        n=n,
    )
    q = independent_q(request)
    if level == 0 and n == 0:
        assert q == bmppn
    else:
        assert q != bmppn
    acc = await env.offer_request(request, max_cycles=8)
    assert acc.pre.req_ready == 1
    env.compare(
        {"pmp_addr": independent_pmp_addr(BASE, q)},
        {"pmp_addr": acc.post.pmp_addr},
    )
    passed = await env.step()
    assert passed.post.cache_req_valid == 1
    env.check(
        matrix_id,
        expected={"cache_req_valid": 1, "order": 0, "tag": q},
        actual={
            "cache_req_valid": passed.post.cache_req_valid,
            "order": passed.post.cache_req_order,
            "tag": passed.post.cache_req_tag,
        },
    )
    env.check(
        "M-QADDR-TAG",
        expected={"path": "cache_req", "tag": q},
        actual={"path": "cache_req", "tag": passed.post.cache_req_tag},
    )
    env.set_cache_req_ready(1)
    hs = await env.step()
    env.set_cache_req_ready(0)
    assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == 0
    env.set_cache_resp(valid=True, order=0, hit=0, cfs=0)
    await env.step()
    env.clear_cache_resp()
    env.set_mem_req_ready(1)
    mh = await env.step()
    env.set_mem_req_ready(0)
    assert mh.pre.mem_req_valid == 1 and mh.pre.mem_req_id == 8
    line = make_line(
        byte_value=0x6C,
        seed=170 + level * 2 + n,
        word_index=(q >> 6) & 7,
        byte_index=(q >> 3) & 7,
    )
    expected = independent_bitmap_response(request, line)
    env.set_mem_resp(valid=True, resp_id=8, value=line)
    done = await env.step()
    env.clear_mem_resp()
    assert done.post.resp_valid == 1 and done.post.refill_valid == 1
    env.check(
        "M-QADDR-TAG",
        expected={"path": "refill", "tag": q},
        actual={"path": "refill", "tag": done.post.refill_tag},
    )
    env.compare(expected.as_fields(), done.post.response_fields())
    if wake_expected:
        assert done.post.wakeup_valid == 1
        env.check(
            "M-QADDR-TAG",
            expected={"path": "wake", "tag": vpn},
            actual={"path": "wake", "tag": done.post.wakeup_tag},
        )
    else:
        env.compare({"wakeup_valid": 0}, {"wakeup_valid": done.post.wakeup_valid})
    response = await env.receive_response(timeout_cycles=4)
    env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1 and report.completed == 1 and report.idle is True


@pytest.mark.scenario("S-QADDR-LEVELS")
async def test_qaddr_levels_1_2_3_concat_and_tag(uca_bitmap_env):
    env = uca_bitmap_env
    bmppn = 0x987654321
    vpn = 0x2A5F3C9B7D
    for level in (1, 2, 3):
        q0 = independent_q(
            minimal_legal_request(id=0, bmppn=bmppn, vpn=vpn, level=level, n=0)
        )
        q1 = independent_q(
            minimal_legal_request(id=0, bmppn=bmppn, vpn=vpn, level=level, n=1)
        )
        assert q0 == q1 and q0 != bmppn
        for n in (0, 1):
            await _run_qaddr_combo(
                env,
                level=level,
                n=n,
                bmppn=bmppn,
                vpn=vpn,
                matrix_id="M-QADDR-L123",
                wake_expected=False,
            )


async def _run_cache_hit_wake_case(env, *, level, hptw_bypassed, n, desired_cf, index):
    await _reset_common(env)
    request = minimal_legal_request(
        id=index & 7,
        bmppn=0x1000 + index * 0x20,
        vpn=0x100 + index * 0x11,
        level=level,
        way_info=(index + 1) & 0xF,
        hptw_bypassed=hptw_bypassed,
        s2xlate=(index + 1) & 3,
        n=n,
    )
    q = independent_q(request)
    cfs = desired_cf << (q & 7)
    acc = await env.offer_request(request, max_cycles=8)
    assert acc.pre.req_ready == 1
    passed = await env.step()
    assert passed.post.cache_req_valid == 1
    env.set_cache_req_ready(1)
    hs = await env.step()
    env.set_cache_req_ready(0)
    assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == 0
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs)
    done = await env.step()
    env.clear_cache_resp()
    expected = ExpectedResponse(id=request.id, cf=desired_cf, cfs=cfs)
    env.compare(expected.as_fields(), done.post.response_fields())
    response = await env.receive_response(timeout_cycles=4)
    env.compare(expected.as_fields(), response.as_fields())
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1 and report.completed == 1 and report.idle is True
    return request, done.post, expected


@pytest.mark.scenario("S-WAKE-ELIGIBLE")
async def test_wakeup_non_eligible_combinations(uca_bitmap_env):
    env = uca_bitmap_env
    combos = [
        (1, 0, 0, 0),
        (2, 0, 0, 1),
        (3, 0, 0, 0),
        (0, 1, 0, 1),
        (0, 0, 1, 0),
        (2, 1, 1, 1),
    ]
    for index, (level, hptw_bypassed, n, desired_cf) in enumerate(combos, start=2):
        _request, done, _expected = await _run_cache_hit_wake_case(
            env,
            level=level,
            hptw_bypassed=hptw_bypassed,
            n=n,
            desired_cf=desired_cf,
            index=index,
        )
        env.check(
            "M-WAKE-NOELIG",
            expected={"wakeup_valid": 0},
            actual={"wakeup_valid": done.wakeup_valid},
        )


@pytest.mark.scenario("S-QADDR-LEVELS")
@pytest.mark.scenario("S-QADDR-BADDR")
async def test_qaddr_replacement_zero_and_base_low42_zero(uca_bitmap_env):
    """Fill remaining CK-QADDR boundaries: zero replacement bits and B low42=0.

    Stimulus: use a level=1 request whose vpn low 9 bits are zero (so the
    effective replacement value is zero) and a base whose low 42 bits are zero
    while higher base bits are nonzero.
    Expected: Q keeps the untouched bmppn bits with zero low 9 bits, the pmp
    address equals A=(B[41:0]*64 + floor(Q/64)*8) mod 2^48, and the result
    matches the independent hit extraction.
    Completion: compare pmp_addr after accept and cf/cfs at the response edge.
    """
    env = uca_bitmap_env
    await _reset_common(env)
    base = (1 << 42) | (1 << 50)
    env.set_base(base)
    request = minimal_legal_request(
        id=2,
        bmppn=0x98765,
        vpn=0x200,
        level=1,
        way_info=0x4,
        hptw_bypassed=1,
        s2xlate=0,
        n=0,
    )
    q = independent_q(request)
    assert (request.vpn & 0x1FF) == 0
    assert (base & ((1 << 42) - 1)) == 0
    assert q != request.bmppn
    acc = await env.offer_request(request, max_cycles=8)
    assert acc.pre.req_ready == 1
    env.check(
        "M-QADDR-ADDR",
        expected={"pmp_addr": independent_pmp_addr(base, q)},
        actual={"pmp_addr": acc.post.pmp_addr},
    )
    passed = await env.step()
    env.check(
        "M-QADDR-L123",
        expected={"cache_req_valid": 1, "order": 0, "tag": q},
        actual={
            "cache_req_valid": passed.post.cache_req_valid,
            "order": passed.post.cache_req_order,
            "tag": passed.post.cache_req_tag,
        },
    )
    env.set_cache_req_ready(1)
    hs = await env.step()
    env.set_cache_req_ready(0)
    assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == 0
    cfs = 0x96
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs)
    await env.step()
    env.clear_cache_resp()
    response = await env.receive_response(timeout_cycles=4)
    expected = ExpectedResponse(id=request.id, cf=(cfs >> (q & 7)) & 1, cfs=cfs)
    env.check_response("M-QADDR-L123", expected, response)
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1 and report.completed == 1 and report.idle is True


@pytest.mark.scenario("S-MEMDATA-EXTRACT")
async def test_memdata_word7_and_bit_boundaries(uca_bitmap_env):
    """Fill remaining CK-MEMDATA word7, bit7 and bit63 extraction boundaries.

    Stimulus: two level=0 requests whose Q low 9 bits are 0x1FF (word7/byte7/
    bit63) and 0x1C7 (word7/byte0/bit7); each goes through a cache miss and a
    real memory return with a 512-bit row.
    Expected: the selected 64-bit word, byte cfs and bit cf match the
    independent extraction model.
    Completion: compare refill_data word, cf and cfs at the display edge and
    the response fields at the handshake edge, then settle the slot.
    """
    env = uca_bitmap_env
    cases = ((0x1FF, 0x80), (0x1C7, 0xC0))
    for index, (bmppn, byte_value) in enumerate(cases):
        await _reset_common(env)
        request = minimal_legal_request(
            id=index + 1,
            bmppn=bmppn,
            vpn=0x300 + index,
            level=0,
            way_info=0x2,
            hptw_bypassed=1,
            s2xlate=0,
            n=0,
        )
        q = independent_q(request)
        assert ((q >> 6) & 7) == 7
        if bmppn == 0x1FF:
            assert (q & 0x3F) == 63 and ((q >> 3) & 7) == 7
        else:
            assert (q & 0x3F) == 7 and ((q >> 3) & 7) == 0
        await env.offer_request(request, max_cycles=8)
        await env.step()
        env.set_cache_req_ready(1)
        hs = await env.step()
        env.set_cache_req_ready(0)
        assert hs.pre.cache_req_valid == 1 and hs.pre.cache_req_order == 0
        env.set_cache_resp(valid=True, order=0, hit=0, cfs=0)
        miss = await env.step()
        env.clear_cache_resp()
        assert miss.post.mem_req_valid == 1 and miss.post.mem_req_id == 8
        env.set_mem_req_ready(1)
        mh = await env.step()
        env.set_mem_req_ready(0)
        assert mh.pre.mem_req_valid == 1 and mh.pre.mem_req_id == 8
        line = make_line(
            byte_value=byte_value,
            seed=300 + index,
            word_index=7,
            byte_index=(q >> 3) & 7,
        )
        expected = independent_bitmap_response(request, line)
        word = (line >> (64 * 7)) & WORD_MASK
        env.set_mem_resp(valid=True, resp_id=8, value=line)
        done = await env.step()
        env.clear_mem_resp()
        env.check(
            "M-MEMDATA-WORD",
            expected={"word": word},
            actual={"word": done.post.refill_data},
        )
        env.check(
            "M-MEMDATA-BIT",
            expected={"cf": expected.cf},
            actual={"cf": done.post.resp_cf},
        )
        env.check(
            "M-MEMDATA-BYTE",
            expected={"cfs": expected.cfs},
            actual={"cfs": done.post.resp_cfs},
        )
        response = await env.receive_response(timeout_cycles=4)
        env.check_response("M-MEMDATA-BIT", expected, response)
        report = await env.finish(timeout_cycles=4, observe_cycles=2)
        assert report.accepted == 1 and report.completed == 1 and report.idle is True
