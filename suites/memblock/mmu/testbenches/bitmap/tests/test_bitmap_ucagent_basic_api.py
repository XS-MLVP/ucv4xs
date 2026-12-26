"""Real-DUT basic transaction API cases for Bitmap.

Each case drives one accepted request through the public BitmapEnv API,
checks the contract-defined first response phase, compares independent
expectations and settles every obligation with a bounded finish.
"""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.bitmap.env.ucagent import (
    ExpectedResponse,
    independent_bitmap_response,
    independent_fault_response,
    independent_pmp_addr,
    independent_q,
    minimal_legal_request,
)

BASE = 0x0000_1234_5678_9ABC
WORD_MASK = (1 << 64) - 1


def build_line(word_index: int, byte_index: int, byte_value: int) -> int:
    line = 0
    for index in range(8):
        word = (0x1111_2222_3333_4444 ^ (index * 0x0101_0101_0101_0101)) & WORD_MASK
        line |= word << (64 * index)
    word = (line >> (64 * word_index)) & WORD_MASK
    word &= ~(0xFF << (8 * byte_index))
    word |= (byte_value & 0xFF) << (8 * byte_index)
    line &= ~(WORD_MASK << (64 * word_index))
    line |= word << (64 * word_index)
    return line


@pytest.mark.api
@pytest.mark.scenario("S-PMP-FAULT")
async def test_api_pmp_fault_transaction(uca_bitmap_env):
    env = uca_bitmap_env
    await env.reset()
    env.set_base(BASE)
    env.set_mem_masks(0)
    env.set_resp_ready(0)
    env.set_wakeup_ready(1)

    request = minimal_legal_request(
        id=6,
        bmppn=0x12345,
        vpn=0x2ABCD,
        level=0,
        way_info=0x9,
        hptw_bypassed=1,
        s2xlate=1,
        n=0,
    )
    offer = env.send_request(request)
    assert offer.accepted is False
    accepted = await env.wait_accepted(offer, max_cycles=8)
    assert accepted.accepted is True
    assert accepted.pre.req_ready == 1

    q = independent_q(request)
    env.compare(
        {"pmp_addr": independent_pmp_addr(BASE, q)},
        {"pmp_addr": accepted.post.pmp_addr},
    )

    env.set_pmp(ld=1, mmio=0)
    decision = await env.step()
    env.set_pmp(ld=0, mmio=0)
    env.compare({"cache_req_valid": 0}, {"cache_req_valid": decision.pre.cache_req_valid})
    env.compare({"cache_req_valid": 0}, {"cache_req_valid": decision.post.cache_req_valid})
    env.compare({"mem_req_valid": 0}, {"mem_req_valid": decision.post.mem_req_valid})

    expected = independent_fault_response(request)
    env.compare({"resp_valid": 1}, {"resp_valid": decision.post.resp_valid})
    env.compare(expected.as_fields(), decision.post.response_fields())

    response = await env.receive_response(timeout_cycles=4)
    env.check_response("M-PMP-LD", expected, response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1
    assert report.completed == 1
    assert report.idle is True


@pytest.mark.api
@pytest.mark.scenario("S-CACHEQ-HIT")
async def test_api_cache_hit_transaction(uca_bitmap_env):
    env = uca_bitmap_env
    await env.reset()
    env.set_base(BASE)
    env.set_mem_masks(0)
    env.set_resp_ready(0)
    env.set_wakeup_ready(1)
    env.set_cache_req_ready(0)

    request = minimal_legal_request(
        id=5,
        bmppn=0x0000_00A5,
        vpn=0x1_2345,
        level=0,
        way_info=0x3,
        hptw_bypassed=1,
        s2xlate=0,
        n=0,
    )
    q = independent_q(request)
    cfs = 0x3C
    expected = ExpectedResponse(
        id=request.id,
        cf=(cfs >> (q & 7)) & 1,
        cfs=cfs,
    )

    accepted = await env.offer_request(request, max_cycles=8)
    assert accepted.accepted is True
    assert accepted.pre.req_ready == 1
    env.compare(
        {"pmp_addr": independent_pmp_addr(BASE, q)},
        {"pmp_addr": accepted.post.pmp_addr},
    )

    env.set_pmp(ld=0, mmio=0)
    decision = await env.step()
    env.compare(
        {"cache_req_valid": 1, "order": 0, "tag": q},
        {
            "cache_req_valid": decision.post.cache_req_valid,
            "order": decision.post.cache_req_order,
            "tag": decision.post.cache_req_tag,
        },
    )
    env.compare({"resp_valid": 0}, {"resp_valid": decision.post.resp_valid})

    env.set_cache_req_ready(1)
    cache_hs = await env.step()
    env.set_cache_req_ready(0)
    env.compare(
        {"valid": 1, "order": 0, "tag": q},
        {
            "valid": cache_hs.pre.cache_req_valid,
            "order": cache_hs.pre.cache_req_order,
            "tag": cache_hs.pre.cache_req_tag,
        },
    )
    env.check(
        "M-CACHEQ-READY",
        expected={"cache_resp_ready": 1},
        actual={"cache_resp_ready": cache_hs.post.cache_resp_ready},
    )

    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs)
    cache_resp = await env.step()
    env.set_cache_resp(valid=False)
    env.compare(
        {"resp_valid": 1, "id": expected.id, "cf": expected.cf, "cfs": expected.cfs},
        {
            "resp_valid": cache_resp.post.resp_valid,
            **cache_resp.post.response_fields(),
        },
    )
    env.compare({"mem_req_valid": 0}, {"mem_req_valid": cache_resp.post.mem_req_valid})

    response = await env.receive_response(timeout_cycles=4)
    env.check_response("M-CACHEQ-HIT", expected, response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1
    assert report.completed == 1
    assert report.idle is True


@pytest.mark.api
@pytest.mark.scenario("S-MEMDATA-EXTRACT")
async def test_api_cache_miss_mem_extract_transaction(uca_bitmap_env):
    env = uca_bitmap_env
    await env.reset()
    env.set_base(BASE)
    env.set_mem_masks(0)
    env.set_resp_ready(0)
    env.set_wakeup_ready(1)
    env.set_cache_req_ready(0)
    env.set_mem_req_ready(0)

    request = minimal_legal_request(
        id=3,
        bmppn=0x0000_015E,
        vpn=0x2_BCDE,
        level=0,
        way_info=0x6,
        hptw_bypassed=1,
        s2xlate=1,
        n=0,
    )
    q = independent_q(request)
    word_index = (q >> 6) & 0x7
    byte_index = (q >> 3) & 0x7
    byte_value = 0x5A
    line = build_line(word_index, byte_index, byte_value)
    expected = independent_bitmap_response(request, line)
    expected_word = (line >> (64 * word_index)) & WORD_MASK
    assert expected.as_fields() == {
        "id": request.id,
        "cf": (byte_value >> (q & 7)) & 1,
        "cfs": byte_value,
    }

    accepted = await env.offer_request(request, max_cycles=8)
    assert accepted.accepted is True
    assert accepted.pre.req_ready == 1
    env.compare(
        {"pmp_addr": independent_pmp_addr(BASE, q)},
        {"pmp_addr": accepted.post.pmp_addr},
    )

    env.set_pmp(ld=0, mmio=0)
    decision = await env.step()
    env.compare(
        {"cache_req_valid": 1, "order": 0, "tag": q},
        {
            "cache_req_valid": decision.post.cache_req_valid,
            "order": decision.post.cache_req_order,
            "tag": decision.post.cache_req_tag,
        },
    )

    env.set_cache_req_ready(1)
    cache_hs = await env.step()
    env.set_cache_req_ready(0)
    env.compare({"valid": 1, "order": 0}, {"valid": cache_hs.pre.cache_req_valid, "order": cache_hs.pre.cache_req_order})

    env.set_cache_resp(valid=True, order=0, hit=0, cfs=0)
    cache_miss = await env.step()
    env.set_cache_resp(valid=False)
    env.compare(
        {"mem_req_valid": 1, "id": 8, "addr": independent_pmp_addr(BASE, q)},
        {
            "mem_req_valid": cache_miss.post.mem_req_valid,
            "id": cache_miss.post.mem_req_id,
            "addr": cache_miss.post.mem_req_addr,
        },
    )
    env.compare({"resp_valid": 0}, {"resp_valid": cache_miss.post.resp_valid})

    env.set_mem_req_ready(1)
    mem_hs = await env.step()
    env.set_mem_req_ready(0)
    env.compare(
        {"valid": 1, "id": 8, "addr": independent_pmp_addr(BASE, q)},
        {
            "valid": mem_hs.pre.mem_req_valid,
            "id": mem_hs.pre.mem_req_id,
            "addr": mem_hs.pre.mem_req_addr,
        },
    )
    env.compare({"mem_req_valid": 0}, {"mem_req_valid": mem_hs.post.mem_req_valid})

    env.set_mem_resp(valid=True, resp_id=8, value=line)
    mem_done = await env.step()
    env.set_mem_resp(valid=False)
    env.compare({"resp_valid": 1}, {"resp_valid": mem_done.post.resp_valid})
    env.compare(
        {"resp_valid": 1, "id": expected.id, "cf": expected.cf, "cfs": expected.cfs},
        {"resp_valid": mem_done.post.resp_valid, **mem_done.post.response_fields()},
    )
    env.check("M-MEMDATA-WORD", expected={"word": expected_word}, actual={"word": mem_done.post.refill_data})
    env.check("M-MEMDATA-BYTE", expected={"cfs": expected.cfs}, actual={"cfs": mem_done.post.resp_cfs})
    env.check("M-MEMDATA-BIT", expected={"cf": expected.cf}, actual={"cf": mem_done.post.resp_cf})

    response = await env.receive_response(timeout_cycles=4)
    env.check_response("M-MEMDATA-BIT", expected, response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1
    assert report.completed == 1
    assert report.idle is True


@pytest.mark.api
@pytest.mark.scenario("S-MEMDATA-EXTRACT")
async def test_api_memdata_shared_group_extract_transaction(uca_bitmap_env):
    env = uca_bitmap_env
    await env.reset()
    env.set_base(BASE)
    env.set_mem_masks(0)
    env.set_resp_ready(0)
    env.set_wakeup_ready(1)
    env.set_cache_req_ready(0)
    env.set_mem_req_ready(0)

    req_a = minimal_legal_request(id=1, bmppn=0x1000, vpn=0x301, level=0, hptw_bypassed=1)
    req_b = minimal_legal_request(id=2, bmppn=0x1008, vpn=0x302, level=0, hptw_bypassed=1)
    qa = independent_q(req_a)
    qb = independent_q(req_b)
    assert (qa >> 5) == (qb >> 5)
    assert ((qa >> 3) & 7) != ((qb >> 3) & 7)

    for index, request in enumerate((req_a, req_b)):
        accepted = await env.offer_request(request, max_cycles=8)
        assert accepted.pre.req_ready == 1
        await env.step()
        env.set_cache_req_ready(1)
        cache_hs = await env.step()
        env.set_cache_req_ready(0)
        assert cache_hs.pre.cache_req_valid == 1 and cache_hs.pre.cache_req_order == index
        env.set_cache_resp(valid=True, order=index, hit=0, cfs=0)
        await env.step()
        env.clear_cache_resp()
    env.set_mem_req_ready(1)
    grant = await env.step()
    env.set_mem_req_ready(0)
    assert grant.pre.mem_req_valid == 1 and grant.pre.mem_req_id == 9

    line = build_line(0, 0, 0x5A)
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
    for expected, q, word in (
        (expected_a, qa, word_a),
        (expected_b, qb, word_b),
    ):
        response = await env.receive_response(timeout_cycles=4)
        env.check(
            "M-MEMDATA-SHARE",
            expected={
                "id": expected.id,
                "cf": expected.cf,
                "cfs": expected.cfs,
                "refill_valid": 1,
                "refill_tag": q,
                "refill_data": word,
            },
            actual={
                "id": response.id,
                "cf": response.cf,
                "cfs": response.cfs,
                "refill_valid": response.snapshot.refill_valid,
                "refill_tag": response.snapshot.refill_tag,
                "refill_data": response.snapshot.refill_data,
            },
        )
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 2 and report.completed == 2 and report.idle is True


@pytest.mark.api
@pytest.mark.scenario("S-PMP-FAULT")
async def test_api_pmp_mmio_and_both_transactions(uca_bitmap_env):
    env = uca_bitmap_env
    for index, (ld, mmio) in enumerate(((0, 1), (1, 1))):
        await env.reset()
        env.set_base(BASE)
        env.set_mem_masks(0)
        env.set_resp_ready(0)
        env.set_wakeup_ready(1)
        env.set_cache_req_ready(0)
        env.set_mem_req_ready(0)
        request = minimal_legal_request(
            id=index + 2,
            bmppn=0x12345 + index,
            vpn=0x2ABCD + index,
            level=0,
            way_info=0x3,
            hptw_bypassed=1,
            s2xlate=1,
            n=0,
        )
        accepted = await env.offer_request(request, max_cycles=8)
        assert accepted.pre.req_ready == 1
        env.set_pmp(ld=ld, mmio=mmio)
        fault = await env.step()
        env.set_pmp(ld=0, mmio=0)
        env.check(
            "M-PMP-MMIO",
            expected={"cache_req_valid": 0, "resp_valid": 1, "cf": 1, "cfs": 0xFF},
            actual={
                "cache_req_valid": fault.post.cache_req_valid,
                "resp_valid": fault.post.resp_valid,
                "cf": fault.post.resp_cf,
                "cfs": fault.post.resp_cfs,
            },
        )
        expected = ExpectedResponse(id=request.id, cf=1, cfs=0xFF)
        response = await env.receive_response(timeout_cycles=4)
        env.check_response("M-PMP-MMIO", expected, response)
        report = await env.finish(timeout_cycles=4, observe_cycles=2)
        assert report.accepted == 1 and report.completed == 1 and report.idle is True


@pytest.mark.api
@pytest.mark.scenario("S-PMP-FAULT")
async def test_api_pmp_pass_transaction(uca_bitmap_env):
    env = uca_bitmap_env
    await env.reset()
    env.set_base(BASE)
    env.set_mem_masks(0)
    env.set_resp_ready(0)
    env.set_wakeup_ready(1)
    env.set_cache_req_ready(0)
    env.set_mem_req_ready(0)
    request = minimal_legal_request(
        id=4,
        bmppn=0x1000,
        vpn=0x2ABCD,
        level=0,
        way_info=0x3,
        hptw_bypassed=1,
        s2xlate=1,
        n=0,
    )
    q = independent_q(request)
    accepted = await env.offer_request(request, max_cycles=8)
    assert accepted.pre.req_ready == 1
    env.set_pmp(ld=0, mmio=0)
    passed = await env.step()
    env.check(
        "M-PMP-PASS",
        expected={"cache_req_valid": 1, "order": 0, "tag": q, "resp_valid": 0},
        actual={
            "cache_req_valid": passed.post.cache_req_valid,
            "order": passed.post.cache_req_order,
            "tag": passed.post.cache_req_tag,
            "resp_valid": passed.post.resp_valid,
        },
    )
    env.set_cache_req_ready(1)
    cache_hs = await env.step()
    env.set_cache_req_ready(0)
    assert cache_hs.pre.cache_req_valid == 1 and cache_hs.pre.cache_req_order == 0
    cfs = 0x3C
    expected = ExpectedResponse(id=request.id, cf=(cfs >> (q & 7)) & 1, cfs=cfs)
    assert expected.as_fields() != {"id": request.id, "cf": 1, "cfs": 0xFF}
    env.set_cache_resp(valid=True, order=0, hit=1, cfs=cfs)
    await env.step()
    env.clear_cache_resp()
    response = await env.receive_response(timeout_cycles=4)
    env.check_response("M-PMP-PASS", expected, response)
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.accepted == 1 and report.completed == 1 and report.idle is True
