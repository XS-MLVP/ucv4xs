"""Native coverage improvement cases for Bitmap.

These cases add legal, independent-model-compared stimulus for the RTL paths
that the baseline full run did not reach: per-slot cache-miss group merge and
bypass paths, round-robin single-candidate fallback, and full-width toggle
stress across all eight slots and ports.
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
def coverage_seed(request):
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


def _request(group: int, low: int, request_id: int, *, tag: int = 0) -> object:
    return minimal_legal_request(
        id=request_id & 7,
        bmppn=((group & ((1 << 31) - 1)) << 5) | (low & 0x1F),
        vpn=(0x100 + low * 8 + tag) & ((1 << 38) - 1),
        level=0,
        way_info=tag & 0xF,
        hptw_bypassed=1,
        s2xlate=tag & 0x3,
        n=0,
    )


async def _to_cache_wait(env, request, order):
    accepted = await env.offer_request(request, max_cycles=8)
    assert accepted.pre.req_ready == 1
    passed = await env.step()
    assert passed.post.cache_req_valid == 1
    env.set_cache_req_ready(1)
    handshake = await env.step()
    env.set_cache_req_ready(0)
    assert handshake.pre.cache_req_valid == 1
    assert handshake.pre.cache_req_order == order
    return accepted, handshake


async def _make_waiting(env, request, slot):
    await _to_cache_wait(env, request, slot)
    env.set_cache_resp(valid=True, order=slot, hit=0, cfs=0)
    miss = await env.step()
    env.clear_cache_resp()
    assert miss.post.mem_req_valid == 1
    env.set_mem_req_ready(1)
    grant = await env.step()
    env.set_mem_req_ready(0)
    assert grant.pre.mem_req_valid == 1
    assert grant.pre.mem_req_id == 8 + slot
    return grant


async def _make_mem_candidate(env, request, slot):
    await _to_cache_wait(env, request, slot)
    env.set_cache_resp(valid=True, order=slot, hit=0, cfs=0)
    miss = await env.step()
    env.clear_cache_resp()
    assert miss.post.mem_req_valid == 1
    assert miss.post.mem_req_id == 8 + slot
    return miss


async def _consume_expected(env, expected_by_id):
    consumed = 0
    while expected_by_id:
        response = await env.receive_response(timeout_cycles=8)
        assert response.id in expected_by_id, response
        expected = expected_by_id.pop(response.id)
        env.compare(expected.as_fields(), response.as_fields())
        consumed += 1
    return consumed


def _line_for(q: int, byte_value: int) -> int:
    word = (0x0123_4567_89AB_CDEF ^ (q * 0x0101_0101_0101_0101)) & WORD_MASK
    byte_index = (q >> 3) & 7
    word = (word & ~(0xFF << (8 * byte_index))) | ((byte_value & 0xFF) << (8 * byte_index))
    return word


@pytest.mark.coverage
async def test_coverage_slot_cache_miss_merge_paths(uca_bitmap_env):
    """Exercise per-slot cache-miss merge, bypass, and same-cycle request paths."""
    env = uca_bitmap_env
    await _reset_common(env)
    for target_slot in range(8):
        group = 0x40 + target_slot
        target = _request(group, target_slot + 1, request_id=1, tag=target_slot)
        partner = _request(group, 0x11, request_id=2, tag=1)

        # Variant 1: cache miss on target while an existing same-group waiter
        # receives its memory return on the same cycle (bypass_return_miss).
        await _reset_common(env)
        if target_slot == 0:
            await _to_cache_wait(env, target, 0)
            partner_slot = 1
            await _to_cache_wait(env, partner, partner_slot)
        else:
            partner_slot = 0
            await _to_cache_wait(env, partner, 0)
            for blocker_slot in range(1, target_slot):
                blocker = _request(0x200 + blocker_slot, blocker_slot, request_id=3 + blocker_slot, tag=blocker_slot)
                await _to_cache_wait(env, blocker, blocker_slot)
            await _to_cache_wait(env, target, target_slot)
        env.set_cache_resp(valid=True, order=partner_slot, hit=0, cfs=0)
        miss = await env.step()
        env.clear_cache_resp()
        assert miss.post.mem_req_valid == 1
        assert miss.post.mem_req_id == 8 + partner_slot
        env.set_mem_req_ready(1)
        grant = await env.step()
        env.set_mem_req_ready(0)
        assert grant.pre.mem_req_id == 8 + partner_slot
        line = _line_for(independent_q(target), 0x5A + target_slot)
        env.set_cache_resp(valid=True, order=target_slot, hit=0, cfs=0)
        env.set_mem_resp(valid=True, resp_id=8 + partner_slot, value=line)
        trigger = await env.step()
        env.clear_cache_resp()
        env.clear_mem_resp()
        assert trigger.post.resp_valid == 1
        expected = {
            target.id: independent_bitmap_response(target, line),
            partner.id: independent_bitmap_response(partner, line),
        }
        await _consume_expected(env, expected)

        # Variant 2: cache miss on target while a same-group memory candidate is
        # granted on the same cycle (cm_to_wait with cm_dup_req_fire true).
        await _reset_common(env)
        if target_slot == 0:
            await _to_cache_wait(env, target, 0)
            partner_slot = 1
            await _to_cache_wait(env, partner, partner_slot)
        else:
            partner_slot = 0
            await _to_cache_wait(env, partner, 0)
            for blocker_slot in range(1, target_slot):
                blocker = _request(0x300 + blocker_slot, blocker_slot, request_id=3 + blocker_slot, tag=blocker_slot)
                await _to_cache_wait(env, blocker, blocker_slot)
            await _to_cache_wait(env, target, target_slot)
        env.set_cache_resp(valid=True, order=partner_slot, hit=0, cfs=0)
        miss = await env.step()
        env.clear_cache_resp()
        assert miss.post.mem_req_valid == 1
        assert miss.post.mem_req_id == 8 + partner_slot
        env.set_cache_resp(valid=True, order=target_slot, hit=0, cfs=0)
        env.set_mem_req_ready(1)
        grant = await env.step()
        env.set_mem_req_ready(0)
        env.clear_cache_resp()
        assert grant.pre.mem_req_valid == 1
        assert grant.pre.mem_req_id == 8 + partner_slot
        line = _line_for(independent_q(target), 0x6B + target_slot)
        env.set_mem_resp(valid=True, resp_id=8 + partner_slot, value=line)
        returned = await env.step()
        env.clear_mem_resp()
        assert returned.post.resp_valid == 1
        expected = {
            target.id: independent_bitmap_response(target, line),
            partner.id: independent_bitmap_response(partner, line),
        }
        await _consume_expected(env, expected)

        # Variant 3: cache miss on target coinciding with acceptance of a new
        # request (pmp-branch inside the cache-response priority block).
        await _reset_common(env)
        for blocker_slot in range(target_slot):
            blocker = _request(0x400 + blocker_slot, blocker_slot, request_id=blocker_slot, tag=blocker_slot)
            await _to_cache_wait(env, blocker, blocker_slot)
        await _to_cache_wait(env, target, target_slot)
        if target_slot == 7:
            env.set_cache_resp(valid=True, order=0, hit=1, cfs=0x3C)
            await env.step()
            env.clear_cache_resp()
            env.set_resp_ready(1)
            consumed = await env.step()
            env.set_resp_ready(0)
            assert consumed.pre.resp_valid == 1
        new_request = minimal_legal_request(
            id=7,
            bmppn=0x2000 + target_slot,
            vpn=0x220 + target_slot,
            level=0,
            hptw_bypassed=1,
        )
        env.send_request(new_request)
        env.set_cache_resp(valid=True, order=target_slot, hit=0, cfs=0)
        accepted = await env.step_events(accept_request=True)
        env.clear_cache_resp()
        assert accepted.pre.req_ready == 1
        assert accepted.pre.cache_resp_ready == 1
        env.compare(
            {
                "pmp_addr": independent_pmp_addr(
                    BASE, independent_q(new_request)
                )
            },
            {"pmp_addr": accepted.post.pmp_addr},
        )

    await env.reset()
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.idle is True


@pytest.mark.coverage
async def test_coverage_bypass_enqueue_dup_wait_resp_slots(uca_bitmap_env):
    """Enqueue a same-group request while an existing waiter returns a memory row."""
    env = uca_bitmap_env
    await _reset_common(env)
    for target_slot in range(1, 8):
        await _reset_common(env)
        group = 0x80 + target_slot
        waiter = _request(group, 0x02, request_id=0, tag=1)
        await _make_waiting(env, waiter, 0)
        for blocker_slot in range(1, target_slot):
            blocker = _request(0x500 + blocker_slot, blocker_slot, request_id=blocker_slot, tag=blocker_slot)
            await _to_cache_wait(env, blocker, blocker_slot)
        new_request = _request(group, 0x13, request_id=7, tag=2)
        line = _line_for(independent_q(new_request), 0x7C)
        env.send_request(new_request)
        env.set_mem_resp(valid=True, resp_id=8, value=line)
        trigger = await env.step_events(accept_request=True)
        env.clear_mem_resp()
        assert trigger.pre.req_ready == 1
        assert trigger.post.resp_valid == 1
        expected = {
            waiter.id: independent_bitmap_response(waiter, line),
            new_request.id: independent_bitmap_response(new_request, line),
        }
        await _consume_expected(env, expected)

    await env.reset()
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.idle is True


async def _rr_target_cycle(env, target_slot, group, *, request_id):
    request = _request(group, target_slot + 1, request_id=request_id, tag=target_slot)
    q = independent_q(request)
    for blocker_slot in range(target_slot):
        blocker = _request(0x600 + blocker_slot, blocker_slot, request_id=blocker_slot, tag=blocker_slot)
        await _to_cache_wait(env, blocker, blocker_slot)
    await _to_cache_wait(env, request, target_slot)
    env.set_cache_resp(valid=True, order=target_slot, hit=0, cfs=0)
    miss = await env.step()
    env.clear_cache_resp()
    assert miss.post.mem_req_valid == 1
    assert miss.post.mem_req_id == 8 + target_slot
    env.set_mem_req_ready(1)
    grant = await env.step()
    env.set_mem_req_ready(0)
    assert grant.pre.mem_req_valid == 1
    assert grant.pre.mem_req_id == 8 + target_slot
    env.check(
        "M-MEMREAD-ADDR",
        expected={"mem_req_addr": independent_pmp_addr(BASE, q)},
        actual={"mem_req_addr": grant.pre.mem_req_addr},
    )
    env.set_refresh(sfence=1)
    await env.step()
    env.set_refresh()


@pytest.mark.coverage
@pytest.mark.scenario("S-MEMREAD-ARB")
async def test_coverage_rr_arbiter_single_candidate_fallback(uca_bitmap_env):
    """History-equal single candidates hit the round-robin fallback branches."""
    env = uca_bitmap_env
    await _reset_common(env)
    for target_slot in (1, 2, 4, 5):
        group = 0x90 + target_slot
        # First grant sets the RR history to target_slot.
        await _rr_target_cycle(env, target_slot, group, request_id=1)
        # Second single-candidate grant with history == target_slot takes the
        # fallback priority arm.
        await _rr_target_cycle(env, target_slot, group, request_id=2)
    env.cancel_outstanding()
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.idle is True


@pytest.mark.coverage
async def test_coverage_full_width_toggle_stress(uca_bitmap_env, coverage_seed):
    """Alternate complementary full-width stimulus across all eight slots."""
    env = uca_bitmap_env
    rng = random.Random(coverage_seed ^ 0xC0FFEE)
    ppn_pattern = [rng.getrandbits(36) for _ in range(4)]
    vpn_pattern = [rng.getrandbits(38) for _ in range(4)]
    way_pattern = [rng.getrandbits(4) for _ in range(4)]
    low_pattern = [rng.getrandbits(5) for _ in range(4)]
    cfs_a = rng.getrandbits(8)
    line_word = rng.getrandbits(64)
    base_pattern = [rng.getrandbits(58) for _ in range(4)]
    mask_pattern = [rng.getrandbits(8) for _ in range(4)]

    mask36 = (1 << 36) - 1
    mask38 = (1 << 38) - 1
    mask31 = (1 << 31) - 1
    mask58 = (1 << 58) - 1

    for round_index in range(8):
        pair = round_index // 2
        complement = round_index % 2 == 1
        await _reset_common(env)

        def pick(value, mask):
            return ((~value) & mask) if complement else value

        base = pick(base_pattern[pair], mask58)
        env.set_base(base)
        # Toggle mask, pmp, refresh, wakeup and resp-ready inputs on idle edges.
        env.set_mem_masks(mask_pattern[pair])
        env.set_pmp(ld=round_index & 1, mmio=(round_index >> 1) & 1)
        env.set_refresh(
            sfence=round_index & 1,
            satp=(round_index >> 1) & 1,
            vsatp=(round_index >> 2) & 1,
            hgatp=1 if pair % 2 else 0,
            priv_virt=0 if pair % 2 else 1,
        )
        env.set_wakeup_ready(0)
        await env.step()
        env.set_pmp(ld=0, mmio=0)
        env.set_refresh()
        env.set_mem_masks(0)
        env.set_wakeup_ready(1)
        await env.step()

        hit_round = round_index % 2 == 0
        ppn_base = pick(ppn_pattern[pair], mask36)
        vpn_base = pick(vpn_pattern[pair], mask38)
        way_base = pick(way_pattern[pair], 0xF)
        low_base = pick(low_pattern[pair], 0x1F)
        requests = []
        qs = []
        for slot in range(8):
            slot_xor = (slot * 0x9E3779B1) & mask31
            group = (ppn_base >> 5) ^ slot_xor
            low = low_base ^ slot
            q_target = ((group & mask31) << 5) | (low & 0x1F)
            vpn_raw = (vpn_base ^ ((slot * 0x5BD1E995) & mask38)) & mask38
            if slot == 0:
                level, hptw, n = 0, 0, 0
                s2xlate = round_index & 3
            else:
                level = (slot + round_index) & 3
                hptw = 1 if level == 0 else ((slot + round_index) & 1)
                n = (slot + round_index) & 1
                s2xlate = (slot + round_index) & 3
            if level == 0:
                low_mask = 0xF if n else 0
            else:
                low_mask = (1 << {1: 9, 2: 18, 3: 27}[level]) - 1
            vpn = (vpn_raw & ~low_mask & mask38) | (q_target & low_mask)
            request = minimal_legal_request(
                id=(slot + round_index) & 7,
                bmppn=q_target,
                vpn=vpn,
                level=level,
                way_info=(way_base ^ slot) & 0xF,
                hptw_bypassed=hptw,
                s2xlate=s2xlate,
                n=n,
            )
            assert independent_q(request) == q_target
            requests.append(request)
            qs.append(q_target)
        assert len(set(q >> 5 for q in qs)) == 8

        for request in requests:
            accepted = await env.offer_request(request, max_cycles=8)
            assert accepted.pre.req_ready == 1

        env.set_cache_req_ready(1)
        seen_orders = set()
        for _ in range(12):
            record = await env.step()
            if record.pre.cache_req_valid:
                seen_orders.add(record.pre.cache_req_order)
            if len(seen_orders) == 8:
                break
        env.set_cache_req_ready(0)
        assert seen_orders == set(range(8))

        line64 = line_word if (pair % 2 == 0) else ((~line_word) & WORD_MASK)
        line512 = 0
        for index in range(8):
            line512 |= line64 << (64 * index)
        hit_cfs = cfs_a if (pair % 2 == 0) else ((~cfs_a) & 0xFF)
        expected_by_id = {}
        miss_slots = []
        for slot, request in enumerate(requests):
            q = independent_q(request)
            if hit_round:
                env.set_cache_resp(valid=True, order=slot, hit=1, cfs=hit_cfs)
                await env.step()
                env.clear_cache_resp()
                expected = ExpectedResponse(
                    id=request.id,
                    cf=(hit_cfs >> (q & 7)) & 1,
                    cfs=hit_cfs,
                )
            else:
                env.set_cache_resp(valid=True, order=slot, hit=0, cfs=0)
                await env.step()
                env.clear_cache_resp()
                miss_slots.append(slot)
                expected = independent_bitmap_response(request, line512)
            expected_by_id[request.id] = expected

        if miss_slots:
            env.set_mem_req_ready(1)
            granted = set()
            for _ in range(len(miss_slots)):
                record = await env.step()
                assert record.pre.mem_req_valid == 1
                granted.add(record.pre.mem_req_id - 8)
            env.set_mem_req_ready(0)
            assert granted == set(miss_slots)
            for slot in miss_slots:
                env.set_mem_resp(valid=True, resp_id=8 + slot, value=line512)
                await env.step()
                env.clear_mem_resp()

        assert expected_by_id
        responses = []
        while expected_by_id:
            response = await env.receive_response(timeout_cycles=8)
            assert response.id in expected_by_id, response
            expected = expected_by_id.pop(response.id)
            env.compare(expected.as_fields(), response.as_fields())
            responses.append(response)
        assert len(responses) == 8

    await env.reset()
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.idle is True
