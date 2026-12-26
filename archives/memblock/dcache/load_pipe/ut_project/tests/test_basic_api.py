"""DUT functional tests for the implemented LoadPipe transaction API.

Every test here runs on the real registered native LoadPipe through the
transaction-level environment, is tagged `api` and maps to an active scenario
from docs/spec/verification/LoadPipe.md.  Expected values are derived from the
legal producer inputs and the candidate requirement formulas, never from DUT
outputs.  The cycle checker independently compares every active S0/S1/S2/S3
window and settles each accepted UID before the test finishes.
"""

import pytest

from env import CyclePlan
from transactions import (
    BankDataResponse,
    LoadRequest,
    MissControl,
    S1Response,
    S2Response,
    S3Delayed,
    TagMetaResponse,
    encode_tag_ecc,
)


pytestmark = [pytest.mark.api]

DEFAULT_BANK_DATA = tuple(0xA000 + i * 0x111 for i in range(8))
DEFAULT_PACKED = 0xA777A666A555A444A333A222A111A000
NONMATCH_TAG_BASE = 0x30000


def _hash_pairs(vaddr):
    value = vaddr & ((1 << 50) - 1)
    result = 0
    for shift in range(12, 48, 2):
        result ^= (value >> shift) & 0x3
    return result


def _dcache_idx(vaddr):
    return ((_hash_pairs(vaddr) << 6) | ((vaddr >> 6) & 0x3F)) & 0xFF


def _bank_mask_normal(mask, vaddr):
    pair_or = 0
    for bank in range(8):
        if (mask >> (2 * bank)) & 0x3:
            pair_or |= 1 << bank
    return (pair_or << (((vaddr >> 4) & 0x3) * 8)) & 0xFFFFFFFF


def _bank_mask_load128(vaddr):
    base = 1 << ((vaddr >> 1) & 0x1F)
    result = 0
    for shift in range(8):
        result |= base << shift
    return result & 0xFFFFFFFF


def _base_vaddr(req):
    return (req.vaddr & ~0xF) if req.load128Req else req.vaddr


def _low6_for_load128(paddr, load128):
    if load128:
        return ((paddr >> 4) & 0x3) << 4
    return paddr & 0x3F


def _s1_vaddr(req):
    low = _low6_for_load128(req.paddr_dup_lsu, req.load128Req)
    return (_base_vaddr(req) & ~0x3F) | low


def _bank_addr(req):
    low = _low6_for_load128(req.paddr_dup_lsu, req.load128Req)
    return ((_base_vaddr(req) >> 6) << 6) | low


def _bank_addr_dup(req):
    low = _low6_for_load128(req.paddr_dup_dcache, req.load128Req)
    return ((req.vaddr_dup >> 6) << 6) | low


def _miss_addr(req):
    return req.paddr_dup_dcache & ~0x3F


def _pack128(bank_data):
    value = 0
    for bank, word in enumerate(bank_data):
        value |= word << (16 * bank)
    return value


def _ptag(req):
    return (req.paddr_dup_dcache >> 12) & ((1 << 36) - 1)


def _make_request(
    uid,
    vaddr,
    tag36,
    *,
    mask=0x00F0,
    instrtype=0,
    lqIdx_flag=1,
    lqIdx_value=0x2A,
    load128=0,
):
    offset = vaddr & 0xFFF
    paddr = ((tag36 & ((1 << 36) - 1)) << 12) | offset
    vaddr_dup = vaddr ^ (0x40 << 12)
    return LoadRequest(
        uid=uid,
        cmd=0,
        vaddr=vaddr,
        vaddr_dup=vaddr_dup,
        mask=mask,
        instrtype=instrtype,
        lqIdx_flag=lqIdx_flag,
        lqIdx_value=lqIdx_value,
        load128Req=load128,
        paddr_dup_lsu=paddr,
        paddr_dup_dcache=paddr,
    )


def _miss_meta(req, coh_states=(1, 1, 1, 1), prefetch=(0, 0, 0, 0)):
    tags = [encode_tag_ecc(NONMATCH_TAG_BASE + way) for way in range(4)]
    return TagMetaResponse(
        tuple(tags),
        tuple(coh_states),
        prefetch=tuple(prefetch),
    )


def _hit_meta(req, way, hit_coh=1, prefetch=(0, 0, 0, 0)):
    tags = [encode_tag_ecc(NONMATCH_TAG_BASE + w) for w in range(4)]
    coh_states = [0, 0, 0, 0]
    tags[way] = encode_tag_ecc(_ptag(req))
    coh_states[way] = hit_coh
    return TagMetaResponse(
        tuple(tags),
        tuple(coh_states),
        prefetch=tuple(prefetch),
    )


def _match_coh_zero_meta(req, way):
    tags = [encode_tag_ecc(NONMATCH_TAG_BASE + w) for w in range(4)]
    tags[way] = encode_tag_ecc(_ptag(req))
    return TagMetaResponse(tuple(tags), (0, 0, 0, 0))


def _s1(meta, *, s1_kill=0, ready=1, specmiss=0, mshr_full=0):
    return S1Response(
        tag_meta=meta,
        s1_kill=s1_kill,
        banked_data_read_ready=ready,
        specmiss=specmiss,
        mshr_full=mshr_full,
    )


def _s2(
    bank_data=DEFAULT_BANK_DATA,
    *,
    miss_ready=1,
    miss_id=0x5,
    handled=1,
    wbq=0,
    occupy_fail=0,
    grant_valid=0,
    grant_bits=0,
    bank_conflict=0,
    rr_conflict=0,
    s2_kill=0,
):
    return S2Response(
        bank_data=BankDataResponse(tuple(bank_data)),
        miss=MissControl(
            miss_req_ready=miss_ready,
            miss_resp_id=miss_id,
            miss_resp_handled=handled,
            wbq_block_miss_req=wbq,
            occupy_fail=occupy_fail,
        ),
        grant_valid=grant_valid,
        grant_bits=grant_bits,
        bank_conflict_slow=bank_conflict,
        rr_bank_conflict_slow=rr_conflict,
        s2_kill=s2_kill,
    )


def _s3(first=0, second=0):
    return S3Delayed(first, second)


def _assert_first_response(outcome, uid):
    assert outcome.launched
    assert outcome.accepted
    assert outcome.accept_cycle is not None
    assert outcome.response_snapshot is not None
    assert outcome.completion_snapshot is not None
    accept = outcome.launch_cycles[-1]
    assert accept.cycle == outcome.accept_cycle
    assert outcome.response_snapshot.cycle == outcome.accept_cycle + 1
    assert outcome.completion_snapshot.cycle == outcome.accept_cycle + 2
    assert accept.inp("request", "req_valid") == 1
    assert accept.out("s0_read", "req_ready") == 1
    assert outcome.completed
    assert not outcome.cancelled
    assert outcome.terminated
    return accept, outcome.response_snapshot, outcome.completion_snapshot


@pytest.mark.scenario("LP-SC-PIPE-SINGLE")
async def test_pipe_single_first_response_and_settlement(env):
    await env.reset()
    req = _make_request(0x101, 0x000123456740, 0x12345)
    meta = _hit_meta(req, way=1)
    s1 = _s1(meta)
    s2 = _s2()
    outcome = await env.submit(req, s1, s2, _s3())

    accept, response, completion = _assert_first_response(outcome, 0x101)
    expected_idx = 0x9D
    assert _dcache_idx(req.vaddr) == expected_idx
    assert accept.out("s0_read", "meta_read_valid") == 1
    assert accept.out("s0_read", "tag_read_valid") == 1
    assert accept.out("s0_read", "meta_read_idx") == expected_idx
    assert accept.out("s0_read", "tag_read_idx") == expected_idx
    assert accept.out("mtrack", "s0_valid") == 1
    assert accept.out("mtrack", "s0_vaddr") == req.vaddr
    assert accept.out("bank_read", "bank_read_valid") == 1
    assert accept.out("bank_read", "way_en") == 0x2
    assert accept.out("bank_read", "addr") == _bank_addr(req)
    assert accept.out("bank_read", "addr_dup") == _bank_addr_dup(req)
    assert accept.out("bank_read", "bankMask") == _bank_mask_normal(req.mask, req.vaddr)
    assert accept.out("bank_read", "lqIdx_flag") == 1
    assert accept.out("bank_read", "lqIdx_value") == 0x2A
    assert accept.out("spec", "query_valid") == 0
    assert response.out("response", "miss") == 0
    assert response.out("response", "data") == DEFAULT_PACKED
    assert response.out("response", "handled") == 0
    assert response.out("response", "mshr_id") == 0x5
    assert response.out("response", "meta_prefetch") == 0
    assert response.out("miss_channel", "miss_req_valid") == 0
    assert response.out("conflict", "s2_mq_nack") == 0
    assert response.out("mtrack", "s2_valid") == 1
    assert response.out("mtrack", "s2_vaddr") == req.vaddr
    assert response.out("mtrack", "s2_way") == 0x2
    assert response.out("evict", "tag_evict_valid") == 0
    assert completion.out("response", "error_delayed") == 0
    assert completion.out("response", "ecc_replay_delayed") == 0
    assert completion.out("response", "tl_denied_delayed") == 0
    assert completion.out("response", "tl_corrupt_delayed") == 0
    assert completion.out("evict", "data_evict_valid") == 0

    ledger = await env.finish(observe_cycles=1)
    assert ledger["offered"] == 1
    assert ledger["accepted"] == 1
    assert ledger["completed"] == 1
    assert ledger["cancelled"] == 0
    assert ledger["outstanding"] == 0
    assert ledger["unaccepted_offers"] == 0


@pytest.mark.scenario("LP-SC-PIPE-STREAM")
async def test_pipe_stream_ready_gating_gap_and_back_to_back(env):
    await env.reset()

    req0 = _make_request(0x201, 0x000123456740, 0x12345)
    s1_0 = _s1(_hit_meta(req0, way=1))
    s2_0 = _s2()
    gated = await env.submit(req0, s1_0, s2_0, ready_pattern=(0, 1))
    assert len(gated.launch_cycles) == 2
    first_launch, accept = gated.launch_cycles
    assert first_launch.out("s0_read", "req_ready") == 0
    assert first_launch.out("s0_read", "meta_read_valid") == 0
    assert first_launch.out("s0_read", "tag_read_valid") == 0
    assert first_launch.out("bank_read", "bank_read_valid") == 0
    assert accept.out("s0_read", "req_ready") == 1
    assert accept.out("s0_read", "meta_read_valid") == 1
    assert gated.accept_cycle == accept.cycle
    assert gated.response_snapshot.cycle == accept.cycle + 1
    assert gated.completion_snapshot.cycle == accept.cycle + 2
    assert gated.completed
    assert gated.response_snapshot.out("response", "data") == DEFAULT_PACKED

    # One explicit idle gap edge, then another accepted request.
    await env.step(1)
    req1 = _make_request(0x202, 0x000123456740, 0x12345)
    s1_1 = _s1(_hit_meta(req1, way=2), specmiss=0)
    s2_1 = _s2()
    gap_outcome = await env.submit(req1, s1_1, s2_1)
    _assert_first_response(gap_outcome, 0x202)
    assert gap_outcome.launch_cycles[-1].out("bank_read", "way_en") == 0x4

    # Back-to-back accepts sharing the same S1 response and duplicate paddr.
    base_tag = 0x22222
    req_a = _make_request(0x203, 0x000122226740, base_tag, lqIdx_flag=1, lqIdx_value=0x11)
    req_b = _make_request(0x204, 0x000132226740, base_tag, lqIdx_flag=0, lqIdx_value=0x22)
    shared_meta = _hit_meta(req_a, way=3)
    shared_s1 = _s1(shared_meta, ready=1)
    data_a = tuple(0x1100 + i for i in range(8))
    data_b = tuple(0x2200 + i for i in range(8))
    streams = await env.offer_many(
        (
            (req_a, shared_s1, _s2(data_a)),
            (req_b, shared_s1, _s2(data_b)),
        )
    )
    assert len(streams) == 4
    assert streams[0].out("bank_read", "way_en") == 0x8
    assert streams[1].out("bank_read", "way_en") == 0x8
    assert streams[1].out("response", "data") == _pack128(data_a)
    assert streams[2].out("response", "data") == _pack128(data_b)
    assert streams[1].out("response", "miss") == 0
    assert streams[2].out("response", "miss") == 0

    # One-cycle gap: accept cycles c and c+2 with exactly one idle cycle
    # between them, using explicit aligned plans.
    req_g0 = _make_request(0x207, 0x000123456740, 0x12345)
    s1_g0 = _s1(_hit_meta(req_g0, way=0))
    data_g0 = tuple((0x3300 + bank) & 0xFFFF for bank in range(8))
    s2_g0 = _s2(data_g0)
    req_g1 = _make_request(0x208, 0x000123456740, 0x12345)
    s1_g1 = _s1(_hit_meta(req_g1, way=3))
    data_g1 = tuple((0x4400 + bank) & 0xFFFF for bank in range(8))
    s2_g1 = _s2(data_g1)
    gap_snaps = await env.run_plan(
        (
            CyclePlan(req_g0, 1, s1_g0, env.idle_s2(), env.idle_s3()),
            CyclePlan(None, 0, s1_g0, s2_g0, env.idle_s3()),
            CyclePlan(req_g1, 1, s1_g1, env.idle_s2(), env.idle_s3()),
            CyclePlan(None, 0, s1_g1, s2_g1, env.idle_s3()),
            CyclePlan(None, 0, env.idle_s1(), env.idle_s2(), env.idle_s3()),
        )
    )
    assert gap_snaps[0].out("s0_read", "req_ready") == 1
    assert gap_snaps[0].out("s0_read", "meta_read_valid") == 1
    assert gap_snaps[0].out("bank_read", "way_en") == 0x1
    assert gap_snaps[1].out("response", "data") == _pack128(data_g0)
    assert gap_snaps[1].out("response", "miss") == 0
    assert gap_snaps[2].out("s0_read", "req_ready") == 1
    assert gap_snaps[2].out("bank_read", "way_en") == 0x8
    assert gap_snaps[3].out("response", "data") == _pack128(data_g1)
    assert gap_snaps[3].out("response", "miss") == 0
    assert gap_snaps[3].out("mtrack", "s2_way") == 0x8

    ledger = await env.finish(observe_cycles=1)
    assert ledger["offered"] == 6
    assert ledger["accepted"] == 6
    assert ledger["completed"] == 6
    assert ledger["cancelled"] == 0
    assert ledger["outstanding"] == 0


@pytest.mark.scenario("LP-SC-ADDR-MAP")
async def test_addr_map_miss_fields_match_independent_address_model(env):
    await env.reset()
    req = _make_request(0x301, 0x000123456740, 0x12345)
    meta = _miss_meta(req)
    s1 = _s1(meta)
    s2 = _s2(miss_id=0xA, grant_bits=0x3)
    outcome = await env.submit(req, s1, s2)
    accept, response, completion = _assert_first_response(outcome, 0x301)

    idx = _dcache_idx(req.vaddr)
    assert idx == 0x9D
    assert accept.out("s0_read", "meta_read_idx") == idx
    assert accept.out("s0_read", "tag_read_idx") == idx
    assert accept.out("bank_read", "way_en") == 0
    assert accept.out("bank_read", "addr") == _bank_addr(req)
    assert accept.out("bank_read", "addr_dup") == _bank_addr_dup(req)
    assert accept.out("bank_read", "bankMask") == _bank_mask_normal(req.mask, req.vaddr)
    assert accept.out("spec", "query_vaddr") == _s1_vaddr(req)
    assert accept.out("spec", "query_paddr") == req.paddr_dup_dcache
    assert response.out("response", "miss") == 1
    assert response.out("response", "data") == DEFAULT_PACKED
    assert response.out("miss_channel", "miss_req_valid") == 1
    assert response.out("miss_channel", "miss_source") == 0
    assert response.out("miss_channel", "miss_cmd") == 0
    assert response.out("miss_channel", "miss_addr") == _miss_addr(req)
    assert response.out("miss_channel", "miss_vaddr") == _s1_vaddr(req)
    assert response.out("miss_channel", "miss_vaddrAlias") == _hash_pairs(req.vaddr)
    assert response.out("miss_channel", "miss_vaddrSet") == idx
    assert response.out("miss_channel", "miss_req_coh_state") == 0
    assert response.out("miss_channel", "miss_id") == 0x3
    assert response.out("miss_channel", "miss_isBtoT") == 0
    assert response.out("miss_channel", "miss_occupy_way") == 0
    assert response.out("miss_channel", "miss_cancel") == 0
    assert response.out("miss_channel", "miss_isSpecMiss") == 0
    assert response.out("miss_channel", "wbq_conflict_check_valid") == 1
    assert response.out("miss_channel", "wbq_conflict_check_bits") == _miss_addr(req)
    assert response.out("mtrack", "s2_valid") == 0
    assert completion.out("evict", "data_evict_valid") == 0

    ledger = await env.finish(observe_cycles=1)
    assert ledger["accepted"] == 1
    assert ledger["completed"] == 1
    assert ledger["outstanding"] == 0


@pytest.mark.scenario("LP-SC-ADDR-BOUNDARY")
async def test_addr_boundary_set_hash_and_duplicate_addresses(env):
    await env.reset()
    cases = [
        (0x000000000000, 0x1001),
        (0x000000000030, 0x1002),
        (0x000000000FC0, 0x1003),
        (0x0000000003FC0, 0x1004),
        (0x0000000003F80, 0x1005),
        (0x000123456740, 0x12345),
        (0x000123456750, 0x12345),
        (0x000123456760, 0x12345),
        (0x000123456770, 0x12345),
        (0x000123450740, 0x12346),
        (0x000123446740, 0x12347),
    ]
    completed = 0
    for idx_case, (vaddr, tag) in enumerate(cases):
        req = _make_request(0x310 + idx_case, vaddr, tag)
        way = idx_case % 4
        s1 = _s1(_hit_meta(req, way=way))
        data = tuple((0x0100 * (idx_case + 1) + bank) & 0xFFFF for bank in range(8))
        s2 = _s2(data)
        outcome = await env.submit(req, s1, s2)
        accept, response, _ = _assert_first_response(outcome, req.uid)
        expected_idx = _dcache_idx(vaddr)
        assert accept.out("s0_read", "meta_read_idx") == expected_idx
        assert accept.out("s0_read", "tag_read_idx") == expected_idx
        assert accept.out("bank_read", "way_en") == (1 << way)
        assert accept.out("bank_read", "addr") == _bank_addr(req)
        assert accept.out("bank_read", "addr_dup") == _bank_addr_dup(req)
        assert accept.out("bank_read", "bankMask") == _bank_mask_normal(req.mask, vaddr)
        assert response.out("response", "miss") == 0
        assert response.out("response", "data") == _pack128(data)
        completed += 1
    # Boundary expectations are distinct.
    assert _dcache_idx(0x0) == 0x00
    assert _dcache_idx(0x3FC0) == 0xFF
    assert _dcache_idx(0x3F80) == 0xFE
    assert completed == len(cases)
    ledger = await env.finish(observe_cycles=1)
    assert ledger["accepted"] == len(cases)
    assert ledger["completed"] == len(cases)
    assert ledger["outstanding"] == 0


@pytest.mark.scenario("LP-SC-HIT-WAY")
async def test_hit_way_one_hot_and_data_patterns(env):
    await env.reset()
    patterns = [
        (0, 0, 0, 0, 0, 0, 0, 0),
        (0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF),
        (0x0001, 0x0002, 0x0004, 0x0008, 0x0010, 0x0020, 0x0040, 0x0080),
        (0x1110, 0x2221, 0x3332, 0x4443, 0x5554, 0x6665, 0x7776, 0x8887),
    ]
    uids = [0x401, 0x402, 0x403, 0x404]
    for way in range(4):
        req = _make_request(uids[way], 0x000123456740, 0x12345)
        prefetch = (0, 2, 0, 0) if way == 1 else (0, 0, 0, 0)
        meta = _hit_meta(req, way=way, prefetch=prefetch)
        s1 = _s1(meta)
        data = patterns[way]
        s2 = _s2(data)
        outcome = await env.submit(req, s1, s2)
        accept, response, completion = _assert_first_response(outcome, uids[way])
        assert accept.out("bank_read", "way_en") == (1 << way)
        assert accept.out("bank_read", "bank_read_valid") == 1
        assert accept.out("spec", "query_valid") == 0
        assert response.out("response", "miss") == 0
        assert response.out("response", "data") == _pack128(data)
        assert response.out("response", "meta_prefetch") == (2 if way == 1 else 0)
        assert response.out("response", "handled") == 0
        assert response.out("miss_channel", "miss_req_valid") == 0
        assert response.out("mtrack", "s2_valid") == 1
        assert response.out("mtrack", "s2_vaddr") == req.vaddr
        assert response.out("mtrack", "s2_way") == (1 << way)
        assert response.out("evict", "tag_evict_valid") == 0
        assert completion.out("response", "error_delayed") == 0
    ledger = await env.finish(observe_cycles=1)
    assert ledger["accepted"] == 4
    assert ledger["completed"] == 4
    assert ledger["outstanding"] == 0


@pytest.mark.scenario("LP-SC-HIT-MISS")
async def test_hit_miss_no_match_and_zero_coh(env):
    await env.reset()

    req_a = _make_request(0x501, 0x000123456740, 0x12345)
    s1_a = _s1(_miss_meta(req_a, coh_states=(1, 1, 1, 1)))
    data_a = tuple(0x5500 + i for i in range(8))
    outcome_a = await env.submit(req_a, s1_a, _s2(data_a, miss_id=0xB))
    accept_a, response_a, _ = _assert_first_response(outcome_a, 0x501)
    assert accept_a.out("bank_read", "way_en") == 0
    assert response_a.out("response", "miss") == 1
    assert response_a.out("response", "data") == _pack128(data_a)
    assert response_a.out("miss_channel", "miss_req_valid") == 1
    assert response_a.out("response", "handled") == 1
    assert response_a.out("response", "mshr_id") == 0xB
    assert response_a.out("conflict", "s2_mq_nack") == 0
    assert response_a.out("mtrack", "s2_valid") == 0
    assert response_a.out("mtrack", "s2_way") == 0

    req_b = _make_request(0x502, 0x000123456740, 0x12345)
    s1_b = _s1(_match_coh_zero_meta(req_b, way=2))
    data_b = tuple(0x6600 + i for i in range(8))
    outcome_b = await env.submit(req_b, s1_b, _s2(data_b, miss_id=0xC))
    accept_b, response_b, _ = _assert_first_response(outcome_b, 0x502)
    assert accept_b.out("bank_read", "way_en") == 0
    assert accept_b.out("bank_read", "bank_read_valid") == 1
    assert response_b.out("response", "miss") == 1
    assert response_b.out("response", "data") == _pack128(data_b)
    assert response_b.out("miss_channel", "miss_req_valid") == 1
    assert response_b.out("miss_channel", "miss_req_coh_state") == 0
    assert response_b.out("miss_channel", "miss_occupy_way") == 0
    assert response_b.out("response", "mshr_id") == 0xC

    ledger = await env.finish(observe_cycles=1)
    assert ledger["accepted"] == 2
    assert ledger["completed"] == 2
    assert ledger["outstanding"] == 0


@pytest.mark.scenario("LP-SC-MISS-NORMAL")
async def test_miss_normal_fields_and_handled_ack(env):
    await env.reset()
    req = _make_request(0x601, 0x000123456740, 0x12345)
    s1 = _s1(_miss_meta(req))
    s2 = _s2(
        DEFAULT_BANK_DATA,
        miss_ready=1,
        miss_id=0xA,
        handled=1,
        wbq=0,
        grant_valid=0,
        grant_bits=0x5,
    )
    outcome = await env.submit(req, s1, s2)
    accept, response, completion = _assert_first_response(outcome, 0x601)
    idx = _dcache_idx(req.vaddr)
    assert response.out("response", "miss") == 1
    assert response.out("response", "data") == DEFAULT_PACKED
    assert response.out("response", "handled") == 1
    assert response.out("response", "mshr_id") == 0xA
    assert response.out("response", "meta_prefetch") == 0
    assert response.out("miss_channel", "miss_req_valid") == 1
    assert response.out("miss_channel", "miss_source") == 0
    assert response.out("miss_channel", "miss_cmd") == 0
    assert response.out("miss_channel", "miss_addr") == _miss_addr(req)
    assert response.out("miss_channel", "miss_vaddr") == _s1_vaddr(req)
    assert response.out("miss_channel", "miss_vaddrAlias") == _hash_pairs(req.vaddr)
    assert response.out("miss_channel", "miss_vaddrSet") == idx
    assert response.out("miss_channel", "miss_req_coh_state") == 0
    assert response.out("miss_channel", "miss_id") == 0x5
    assert response.out("miss_channel", "miss_isBtoT") == 0
    assert response.out("miss_channel", "miss_occupy_way") == 0
    assert response.out("miss_channel", "miss_cancel") == 0
    assert response.out("miss_channel", "miss_isSpecMiss") == 0
    assert response.out("conflict", "s2_mq_nack") == 0
    assert response.out("mtrack", "s2_valid") == 0
    assert response.out("evict", "tag_evict_valid") == 0
    assert completion.out("evict", "data_evict_valid") == 0
    ledger = await env.finish(observe_cycles=1)
    assert ledger["accepted"] == 1
    assert ledger["completed"] == 1
    assert ledger["outstanding"] == 0


@pytest.mark.scenario("LP-SC-MISS-BLOCK")
async def test_miss_block_control_combinations(env):
    await env.reset()
    controls = [
        (0, 0, 1, 0, 0x1),
        (1, 1, 1, 0, 0x2),
        (1, 0, 0, 0, 0x3),
        (1, 0, 1, 1, 0x4),
        (0, 1, 1, 1, 0x5),
        (0, 0, 1, 1, 0x6),
        (1, 1, 1, 1, 0x7),
    ]
    req_base = _make_request(0x701, 0x000123456740, 0x12345)
    meta = _miss_meta(req_base)
    for index, (ready, wbq, handled, mshr_full, miss_id) in enumerate(controls):
        req = _make_request(0x710 + index, 0x000123456740, 0x12345)
        s1 = _s1(meta, specmiss=0, mshr_full=mshr_full)
        s2 = _s2(
            miss_ready=ready,
            miss_id=miss_id,
            handled=handled,
            wbq=wbq,
            grant_bits=index,
        )
        outcome = await env.submit(req, s1, s2)
        _, response, _ = _assert_first_response(outcome, req.uid)
        expected_handled = 1 if (ready and not wbq and handled) else 0
        expected_nack = 1 if ((not ready) or wbq) else 0
        assert response.out("miss_channel", "miss_req_valid") == 1
        assert response.out("miss_channel", "wbq_conflict_check_valid") == 1
        assert response.out("response", "handled") == expected_handled
        assert response.out("response", "mshr_id") == miss_id
        assert response.out("conflict", "s2_mq_nack") == expected_nack
        assert response.out("miss_channel", "miss_id") == index
        assert response.out("response", "miss") == 1

    # Hit control: ready/block inputs must not create miss or nack.
    req_hit = _make_request(0x720, 0x000123456740, 0x12345)
    s1_hit = _s1(_hit_meta(req_hit, way=1))
    s2_hit = _s2(miss_ready=0, wbq=1, handled=1, miss_id=0xD)
    outcome_hit = await env.submit(req_hit, s1_hit, s2_hit)
    _, response_hit, _ = _assert_first_response(outcome_hit, 0x720)
    assert response_hit.out("miss_channel", "miss_req_valid") == 0
    assert response_hit.out("response", "handled") == 0
    assert response_hit.out("conflict", "s2_mq_nack") == 0
    assert response_hit.out("response", "miss") == 0

    ledger = await env.finish(observe_cycles=1)
    assert ledger["accepted"] == len(controls) + 1
    assert ledger["completed"] == len(controls) + 1
    assert ledger["outstanding"] == 0


@pytest.mark.scenario("LP-SC-KILL-S1")
async def test_kill_s1_suppresses_s2_and_next_request_completes(env):
    await env.reset()
    killed = 0
    completed = 0

    def _assert_killed_no_s2(response):
        assert response.out("miss_channel", "miss_req_valid") == 0
        assert response.out("mtrack", "s2_valid") == 0
        assert response.out("response", "handled") == 0
        assert response.out("miss_channel", "wbq_conflict_check_valid") == 0
        assert response.out("miss_channel", "miss_isSpecMiss") == 0
        assert response.out("evict", "tag_evict_valid") == 0

    # 1) hit killed in S1, followed by a normal hit request.
    req_hit = _make_request(0x801, 0x000123456740, 0x12345)
    out_hit_kill = await env.submit(
        req_hit,
        _s1(_hit_meta(req_hit, way=1), s1_kill=1),
        _s2(),
    )
    assert out_hit_kill.accepted
    assert out_hit_kill.cancelled
    assert not out_hit_kill.completed
    assert out_hit_kill.terminated
    assert out_hit_kill.response_snapshot is not None
    _assert_killed_no_s2(out_hit_kill.response_snapshot)
    killed += 1

    next_hit = _make_request(0x802, 0x000123456740, 0x12345)
    out_next_hit = await env.submit(
        next_hit, _s1(_hit_meta(next_hit, way=2)), _s2()
    )
    _, response_next, _ = _assert_first_response(out_next_hit, 0x802)
    assert response_next.out("response", "miss") == 0
    completed += 1

    # 2) miss killed in S1, followed by an accepted miss request.
    req_miss = _make_request(0x803, 0x000123456740, 0x12345)
    out_miss_kill = await env.submit(
        req_miss,
        _s1(_miss_meta(req_miss), s1_kill=1),
        _s2(),
    )
    assert out_miss_kill.accepted
    assert out_miss_kill.cancelled
    assert not out_miss_kill.completed
    _assert_killed_no_s2(out_miss_kill.response_snapshot)
    killed += 1

    next_miss = _make_request(0x804, 0x000123456740, 0x12345)
    out_next_miss = await env.submit(
        next_miss, _s1(_miss_meta(next_miss)), _s2()
    )
    _, response_next_miss, _ = _assert_first_response(out_next_miss, 0x804)
    assert response_next_miss.out("miss_channel", "miss_req_valid") == 1
    completed += 1

    # 3) specmiss candidate killed in S1 suppresses query and S2.
    req_spec = _make_request(0x805, 0x000123456740, 0x12345)
    out_spec_kill = await env.submit(
        req_spec,
        _s1(_miss_meta(req_spec), s1_kill=1, specmiss=1),
        _s2(grant_valid=0),
    )
    accept_spec = out_spec_kill.launch_cycles[-1]
    assert accept_spec.out("spec", "query_valid") == 0
    assert out_spec_kill.accepted
    assert out_spec_kill.cancelled
    assert not out_spec_kill.completed
    _assert_killed_no_s2(out_spec_kill.response_snapshot)
    killed += 1

    next_after_spec = _make_request(0x806, 0x000123456740, 0x12345)
    out_next_after_spec = await env.submit(
        next_after_spec, _s1(_hit_meta(next_after_spec, way=0)), _s2()
    )
    _, response_next_after, _ = _assert_first_response(out_next_after_spec, 0x806)
    assert response_next_after.out("response", "miss") == 0
    completed += 1

    ledger = await env.finish(observe_cycles=1)
    assert ledger["accepted"] == killed + completed
    assert ledger["cancelled"] == killed
    assert ledger["completed"] == completed
    assert ledger["outstanding"] == 0
    assert ledger["unaccepted_offers"] == 0


@pytest.mark.scenario("LP-SC-CONFLICT")
async def test_conflict_same_cycle_passthrough_combinations(env):
    await env.reset()
    combinations = ((0, 0), (0, 1), (1, 0), (1, 1))
    for index, (bank_in, rr_in) in enumerate(combinations):
        req = _make_request(0x901 + index, 0x000123456740, 0x12345)
        s1 = _s1(_hit_meta(req, way=1))
        s2 = _s2(bank_conflict=bank_in, rr_conflict=rr_in)
        outcome = await env.submit(req, s1, s2)
        _, response, _ = _assert_first_response(outcome, req.uid)
        assert response.out("conflict", "s2_bank_conflict") == bank_in
        assert response.out("conflict", "s2_rr_bank_conflict") == rr_in
        assert response.inp("conflict", "bank_conflict_slow") == bank_in
        assert response.inp("conflict", "rr_bank_conflict_slow") == rr_in
        assert response.out("response", "miss") == 0

    # Idle/no-S2 observation: conflict combinational pass-through is recorded
    # as OBS-012; no request-completion expectation is attached to it.
    idle_s2 = _s2(
        bank_data=(0,) * 8,
        miss_ready=0,
        miss_id=0,
        handled=0,
        bank_conflict=1,
        rr_conflict=0,
    )
    snapshots = await env.run_plan(
        (CyclePlan(None, 0, env.idle_s1(), idle_s2, env.idle_s3()),)
    )
    assert snapshots[0].out("conflict", "s2_bank_conflict") == 1
    assert snapshots[0].out("conflict", "s2_rr_bank_conflict") == 0
    assert snapshots[0].out("miss_channel", "miss_req_valid") == 0

    ledger = await env.finish(observe_cycles=1)
    assert ledger["accepted"] == len(combinations)
    assert ledger["completed"] == len(combinations)
    assert ledger["outstanding"] == 0


@pytest.mark.scenario("LP-SC-MASK-NORMAL")
async def test_mask_normal_pair_or_shift_and_lqidx(env):
    await env.reset()
    mask_cases = []
    for offset_class in range(4):
        mask_cases.extend(
            (
                (0x0000, offset_class),
                (0x0003, offset_class),
                (0xFFFF, offset_class),
                (0x0001, offset_class),
            )
        )
    for index, (mask, offset_class) in enumerate(mask_cases):
        vaddr = 0x000123456740 + offset_class * 0x10
        uid = 0xA01 + index
        flag = index & 1
        lq_value = (0x15 + index) & 0x7F
        req = _make_request(
            uid,
            vaddr,
            0x12345,
            mask=mask,
            lqIdx_flag=flag,
            lqIdx_value=lq_value,
        )
        s1 = _s1(_hit_meta(req, way=1))
        data = tuple((0x7100 + index * 0x100 + bank) & 0xFFFF for bank in range(8))
        outcome = await env.submit(req, s1, _s2(data))
        accept, response, _ = _assert_first_response(outcome, uid)
        expected_mask = _bank_mask_normal(mask, vaddr)
        assert accept.out("bank_read", "bankMask") == expected_mask
        assert accept.out("bank_read", "lqIdx_flag") == flag
        assert accept.out("bank_read", "lqIdx_value") == lq_value
        assert accept.out("bank_read", "bank_read_valid") == 1
        assert accept.out("bank_read", "addr") == _bank_addr(req)
        assert accept.out("bank_read", "addr_dup") == _bank_addr_dup(req)
        assert response.out("response", "miss") == 0
        assert response.out("response", "data") == _pack128(data)

    assert _bank_mask_normal(0x00F0, 0x000123456740) == 0x0C
    assert _bank_mask_normal(0xFFFF, 0x000123456740) == 0xFF
    assert _bank_mask_normal(0xFFFF, 0x000123456750) == 0xFF00
    assert _bank_mask_normal(0xFFFF, 0x000123456760) == 0xFF0000
    assert _bank_mask_normal(0xFFFF, 0x000123456770) == 0xFF000000
    ledger = await env.finish(observe_cycles=1)
    assert ledger["accepted"] == len(mask_cases)
    assert ledger["completed"] == len(mask_cases)
    assert ledger["outstanding"] == 0


@pytest.mark.scenario("LP-SC-MASK-LOAD128")
async def test_mask_load128_contiguous_banks_and_control(env):
    await env.reset()
    for offset_class in range(4):
        vaddr = 0x000123456740 + offset_class * 0x10
        uid = 0xB01 + offset_class
        req = _make_request(uid, vaddr, 0x12345, load128=1, mask=0x0000)
        s1 = _s1(_hit_meta(req, way=1))
        data = tuple((0x8100 + offset_class * 0x10 + bank) & 0xFFFF for bank in range(8))
        outcome = await env.submit(req, s1, _s2(data))
        accept, response, _ = _assert_first_response(outcome, uid)
        expected_mask = _bank_mask_load128(vaddr)
        assert expected_mask == (0xFF << (8 * offset_class)) & 0xFFFFFFFF
        assert accept.out("bank_read", "bankMask") == expected_mask
        assert accept.out("bank_read", "addr") == _bank_addr(req)
        assert accept.out("bank_read", "addr_dup") == _bank_addr_dup(req)
        assert (accept.out("bank_read", "addr") & 0xF) == 0
        assert (accept.out("bank_read", "addr_dup") & 0xF) == 0
        assert accept.out("bank_read", "bank_read_valid") == 1
        assert accept.out("mtrack", "s0_valid") == 0
        assert response.out("mtrack", "s2_valid") == 0
        assert response.out("response", "miss") == 0
        assert response.out("response", "data") == _pack128(data)

    # Control: same address with load128Req=0 and a distinguishing mask.
    req_ctl = _make_request(0xB10, 0x000123456740, 0x12345, load128=0, mask=0x0001)
    outcome_ctl = await env.submit(
        req_ctl, _s1(_hit_meta(req_ctl, way=1)), _s2()
    )
    accept_ctl, _, _ = _assert_first_response(outcome_ctl, 0xB10)
    assert accept_ctl.out("bank_read", "bankMask") == 0x01
    assert accept_ctl.out("bank_read", "bankMask") != _bank_mask_load128(
        0x000123456740
    )
    assert accept_ctl.out("mtrack", "s0_valid") == 1

    ledger = await env.finish(observe_cycles=1)
    assert ledger["accepted"] == 5
    assert ledger["completed"] == 5
    assert ledger["outstanding"] == 0


@pytest.mark.scenario("LP-SC-MASK-PREFETCH")
async def test_mask_prefetch_excludes_bank_read_with_control(env):
    await env.reset()
    req_pf = _make_request(0xC01, 0x000123456740, 0x12345, instrtype=3)
    s1_pf = _s1(_hit_meta(req_pf, way=1))
    outcome_pf = await env.submit(req_pf, s1_pf, _s2())
    accept_pf, response_pf, _ = _assert_first_response(outcome_pf, 0xC01)
    assert accept_pf.out("bank_read", "bank_read_valid") == 0
    assert accept_pf.out("mtrack", "s0_valid") == 0
    assert accept_pf.out("bank_read", "way_en") == 0x2
    assert response_pf.out("mtrack", "s2_valid") == 0
    assert response_pf.out("response", "miss") == 0
    assert response_pf.out("response", "data") == DEFAULT_PACKED

    req_norm = _make_request(0xC02, 0x000123456740, 0x12345, instrtype=0)
    outcome_norm = await env.submit(
        req_norm, _s1(_hit_meta(req_norm, way=1)), _s2()
    )
    accept_norm, response_norm, _ = _assert_first_response(outcome_norm, 0xC02)
    assert accept_norm.out("bank_read", "bank_read_valid") == 1
    assert accept_norm.out("mtrack", "s0_valid") == 1
    assert response_norm.out("mtrack", "s2_valid") == 1
    assert response_norm.out("response", "miss") == 0

    req_pf_miss = _make_request(0xC03, 0x000123456740, 0x12345, instrtype=3)
    outcome_pf_miss = await env.submit(
        req_pf_miss, _s1(_miss_meta(req_pf_miss)), _s2()
    )
    accept_pf_miss, response_pf_miss, _ = _assert_first_response(
        outcome_pf_miss, 0xC03
    )
    assert accept_pf_miss.out("bank_read", "bank_read_valid") == 0
    assert response_pf_miss.out("response", "miss") == 1
    assert response_pf_miss.out("miss_channel", "miss_req_valid") == 1
    assert response_pf_miss.out("miss_channel", "miss_source") == 3

    ledger = await env.finish(observe_cycles=1)
    assert ledger["accepted"] == 3
    assert ledger["completed"] == 3
    assert ledger["outstanding"] == 0


@pytest.mark.scenario("LP-SC-SPEC-QUERY")
async def test_spec_query_conditions_and_grant_qualified_is_spec_miss(env):
    await env.reset()

    # Legal candidate emits one query and a matching grant marks the S2 miss.
    req = _make_request(0xD01, 0x000123456740, 0x12345)
    meta = _miss_meta(req)
    s1 = _s1(meta, specmiss=1, mshr_full=0, s1_kill=0)
    s2 = _s2(miss_ready=1, handled=1, grant_valid=1, grant_bits=0x9)
    outcome = await env.submit(req, s1, s2)
    accept, response, completion = _assert_first_response(outcome, 0xD01)
    assert accept.out("spec", "query_valid") == 1
    assert accept.out("spec", "query_vaddr") == _s1_vaddr(req)
    assert accept.out("spec", "query_paddr") == req.paddr_dup_dcache
    assert accept.out("spec", "query_grow") == 0
    assert response.out("miss_channel", "miss_req_valid") == 1
    assert response.out("miss_channel", "miss_isSpecMiss") == 1
    assert response.out("miss_channel", "miss_id") == 0x9
    assert response.out("response", "miss") == 1
    assert response.out("response", "handled") == 1
    assert completion.out("evict", "data_evict_valid") == 0

    # mshr_full suppresses query; no grant is driven, so no spec miss flag.
    req_blocked = _make_request(0xD02, 0x000123456740, 0x12345)
    outcome_blocked = await env.submit(
        req_blocked,
        _s1(_miss_meta(req_blocked), specmiss=1, mshr_full=1),
        _s2(grant_valid=0),
    )
    accept_blocked, response_blocked, _ = _assert_first_response(
        outcome_blocked, 0xD02
    )
    assert accept_blocked.out("spec", "query_valid") == 0
    assert response_blocked.out("miss_channel", "miss_req_valid") == 1
    assert response_blocked.out("miss_channel", "miss_isSpecMiss") == 0

    # No specmiss: no query even when mshr_full=0.
    req_none = _make_request(0xD03, 0x000123456740, 0x12345)
    outcome_none = await env.submit(
        req_none,
        _s1(_miss_meta(req_none), specmiss=0, mshr_full=0),
        _s2(grant_valid=0),
    )
    accept_none, _, _ = _assert_first_response(outcome_none, 0xD03)
    assert accept_none.out("spec", "query_valid") == 0

    # Grant on a matching hit does not set isSpecMiss.
    req_hit = _make_request(0xD04, 0x000123456740, 0x12345)
    outcome_hit = await env.submit(
        req_hit,
        _s1(_hit_meta(req_hit, way=1), specmiss=0),
        _s2(grant_valid=1, grant_bits=0x4),
    )
    accept_hit, response_hit, _ = _assert_first_response(outcome_hit, 0xD04)
    assert accept_hit.out("spec", "query_valid") == 0
    assert response_hit.out("miss_channel", "miss_isSpecMiss") == 0
    assert response_hit.out("response", "miss") == 0

    # Query emitted without S2 grant on a miss: miss stays valid, no
    # isSpecMiss, and miss_req.id still takes grant_bits.
    req_no_grant = _make_request(0xD05, 0x000123456740, 0x12345)
    outcome_no_grant = await env.submit(
        req_no_grant,
        _s1(_miss_meta(req_no_grant), specmiss=1, mshr_full=0),
        _s2(miss_ready=1, handled=1, grant_valid=0, grant_bits=0x6),
    )
    accept_ng, response_ng, _ = _assert_first_response(
        outcome_no_grant, 0xD05
    )
    assert accept_ng.out("spec", "query_valid") == 1
    assert accept_ng.out("spec", "query_vaddr") == _s1_vaddr(req_no_grant)
    assert accept_ng.out("spec", "query_paddr") == req_no_grant.paddr_dup_dcache
    assert accept_ng.out("spec", "query_grow") == 0
    assert response_ng.out("response", "miss") == 1
    assert response_ng.out("response", "handled") == 1
    assert response_ng.out("miss_channel", "miss_req_valid") == 1
    assert response_ng.out("miss_channel", "miss_isSpecMiss") == 0
    assert response_ng.out("miss_channel", "miss_id") == 0x6

    # Query emitted on a matching hit: grant does not set isSpecMiss and
    # the hit response is unaffected.
    req_hit_spec = _make_request(0xD06, 0x000123456740, 0x12345)
    outcome_hit_spec = await env.submit(
        req_hit_spec,
        _s1(_hit_meta(req_hit_spec, way=1), specmiss=1, mshr_full=0),
        _s2(grant_valid=1, grant_bits=0x2),
    )
    accept_hs, response_hs, _ = _assert_first_response(
        outcome_hit_spec, 0xD06
    )
    assert accept_hs.out("spec", "query_valid") == 1
    assert accept_hs.out("bank_read", "way_en") == 0x2
    assert response_hs.out("response", "miss") == 0
    assert response_hs.out("response", "data") == DEFAULT_PACKED
    assert response_hs.out("miss_channel", "miss_req_valid") == 0
    assert response_hs.out("miss_channel", "miss_isSpecMiss") == 0
    assert response_hs.out("mtrack", "s2_valid") == 1

    ledger = await env.finish(observe_cycles=1)
    assert ledger["accepted"] == 6
    assert ledger["completed"] == 6
    assert ledger["outstanding"] == 0
