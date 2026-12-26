"""Targeted experiments for static RTL candidates (static_bug_validation).

Each case constructs the minimal legal history described in
``docs/reviews/LLPTW-static-review.md`` and compares the real LLPTW DUT against
the independent contract/model already used by the verification environment.
These are targeted experiments, not new active scenarios.
"""

import pytest

from suites.memblock.mmu.testbenches.llptw.env.ucagent import EntryRequest, direct_pmp_addr


MASK64 = (1 << 64) - 1


def _val(snapshot, name):
    return int(snapshot[name].as_int())


def make_pte(ppn=0, *, v=0, r=0, w=0, x=0, pbmt=0, n=0, reserved=0):
    value = (ppn & ((1 << 44) - 1)) << 10
    value |= v | (r << 1) | (w << 2) | (x << 3)
    value |= (reserved & 0x7F) << 54
    value |= (pbmt & 0x3) << 61
    value |= (n & 1) << 63
    return value & MASK64


def _hptw_resp(resp_id, tag, *, ppn=0x11110, level=0, perm_r=1, gpf=0, gaf=0):
    return {
        "id": resp_id,
        "tag": tag,
        "vmid": 0x11,
        "n": 0,
        "pbmt": 0,
        "ppn": ppn,
        "perm_d": 0,
        "perm_a": 0,
        "perm_x": 0,
        "perm_w": 0,
        "perm_r": perm_r,
        "level": level,
        "gpf": gpf,
        "gaf": gaf,
    }


async def _prepare(env, *, pmp0_policy=None, pmp1_policy=None):
    await env.reset()
    env.out_ready = 1
    env.hptw_ready = 0
    env.mem_ready = 0
    env.bitmap_ready = 0
    env.auto_mem = False
    env.mem_response_fn = None
    env.pmp0_policy = pmp0_policy or (lambda addr: (0, 0))
    env.pmp1_policy = pmp1_policy or (lambda addr: (0, 0))
    env.mem_mask = [0] * 6
    env.flush_latch = [0] * 6


@pytest.mark.scenario("S-READ-ISSUE-SHARE")
async def test_static_share_waiting_slot_not_excluded(uca_llptw_env, ut_check):
    """S-SHARE-1: a same-key mode-3 first response in the peer read-issue cycle.

    Slot 0 (B) is already in state 4 (read candidate) with mem backpressured;
    slot 1 (C) is waiting for its first translation reply.  At the cycle B is
    granted its memory read, C's matching first translation reply arrives.
    Independent P-MEM sharing expects C to merge into B's wait id 0 and no
    second read; the candidate hypothesis predicts a second read and wait-id
    overwrite because state 5 is not excluded from _GEN_134.
    """
    env = uca_llptw_env
    await _prepare(env)

    req_b = EntryRequest(vpn=0x2C0, s2xlate=3, source=0, ppn=0x2600)
    req_c = EntryRequest(vpn=0x2C7, s2xlate=3, source=1, ppn=0x2600)

    acc_b = await env.submit_entry(req_b, timeout_cycles=10)
    assert acc_b["slot"] == 0
    env.hptw_ready = 1
    ev = await env.tick()
    assert ev.hptw_handshake is not None and ev.hptw_handshake["id"] == 0
    env.hptw_ready = 0

    acc_c = await env.submit_entry(req_c, timeout_cycles=10)
    assert acc_c["slot"] == 1

    env.schedule_hptw_response(_hptw_resp(0, req_b.ppn, ppn=0x11110), delay=1)
    await env.tick()  # B first reply sampled -> pmp1 pending
    await env.tick()  # B pmp1 decision -> state 4 read candidate

    env.hptw_ready = 1
    ev = await env.tick()  # C first translation request -> state 2
    assert ev.hptw_handshake is not None and ev.hptw_handshake["id"] == 1
    env.hptw_ready = 0

    env.mem_ready = 1
    env.schedule_hptw_response(_hptw_resp(1, req_c.ppn, ppn=0x11110), delay=1)
    ev = await env.tick()  # B read issue + C first reply in the same cycle
    assert ev.mem_handshake is not None and ev.mem_handshake["id"] == 0

    env.mem_ready = 0
    await env.tick()  # C pmp1 decision; model expects C to join B wait id 0

    env.mem_ready = 1
    await env.tick()  # DUT must not issue a second read for the same-key peer

    ut_check(
        "M-READ-SHARE-ID",
        expected={"case": "share-waiting-slot", "issues": 1, "ids": [0]},
        actual={
            "case": "share-waiting-slot",
            "issues": len(env.mem_req_records),
            "ids": [rec["id"] for rec in env.mem_req_records],
        },
    )


@pytest.mark.scenario("S-HYP-RESP-MATCH")
@pytest.mark.scenario("S-READ-DIRECT-AF")
async def test_static_hptw_wrong_id_hijacks_direct_pmp(uca_llptw_env, ut_check):
    """S-HIJACK-1: wrong-ID HPTW reply concurrent with a direct entry accept.

    Slot 0 waits for its first translation reply (id 0).  A direct request is
    accepted into slot 1 in the same cycle a wrong-ID HPTW reply with id 1 is
    driven.  PMP0 rejects the direct request while PMP1 passes.  Independent
    P-MEM expects af=1 and no memory read for the rejected direct request.
    """
    env = uca_llptw_env
    await _prepare(
        env,
        pmp0_policy=lambda addr: (1, 0),
        pmp1_policy=lambda addr: (0, 0),
    )

    req_m = EntryRequest(vpn=0x1A0, s2xlate=3, source=0, ppn=0x12345)
    req_d = EntryRequest(vpn=0x2C0, s2xlate=0, source=1, ppn=0x2000)

    acc_m = await env.submit_entry(req_m, timeout_cycles=10)
    assert acc_m["slot"] == 0
    env.hptw_ready = 1
    ev = await env.tick()
    assert ev.hptw_handshake is not None and ev.hptw_handshake["id"] == 0
    env.hptw_ready = 0

    env.offer_entry(req_d)
    env.schedule_hptw_response(_hptw_resp(1, req_m.ppn, ppn=0x11110), delay=1)
    ev = await env.tick()  # direct accept into slot 1 + wrong-ID reply id 1
    env.stop_entry()
    assert ev.entry_accept is not None and ev.entry_accept["slot"] == 1

    await env.tick()  # direct PMP0 decision cycle (PMP0 rejects, PMP1 passes)

    env.mem_ready = 1
    await env.tick()  # a hijacked PMP1 pass would issue a read for slot 1 here

    ut_check(
        "M-READ-DIRECT-FAULT",
        expected={"case": "wrong-id-hijack", "mem_reads": 0},
        actual={"case": "wrong-id-hijack", "mem_reads": len(env.mem_req_records)},
    )


@pytest.mark.scenario("S-SLOT-REQCACHE")
@pytest.mark.scenario("S-SLOT-ALLOC-OUT")
async def test_static_state9_requery_vs_same_key_read(uca_llptw_env, ut_check):
    """S-STATE9-1: state-9 requery candidate during a same-key read grant.

    Slot 0 is a read candidate (mem backpressured), slot 1 has a deliverable
    result (PMP0 fault, result backpressured), and slot 2 is accepted as a
    same-key requery candidate.  Then slot 0 is granted its read.  The
    experiment records whether the requery candidate leaves the cache exit
    without a cache handshake and whether it is still delivered exactly once.
    """
    env = uca_llptw_env
    await _prepare(env)
    env.out_ready = 0

    req_b = EntryRequest(vpn=0x1A0, s2xlate=0, source=0, ppn=0x2000)
    req_p = EntryRequest(vpn=0x1A7, s2xlate=0, source=1, ppn=0x2400)
    req_a = EntryRequest(vpn=0x1A5, s2xlate=0, source=0, ppn=0x2600)

    acc_b = await env.submit_entry(req_b, timeout_cycles=10)
    assert acc_b["slot"] == 0
    await env.tick()  # B pmp0 pass -> state 4 read candidate

    p_addr = direct_pmp_addr(req_p)
    env.pmp0_policy = lambda addr: (1, 0) if addr == p_addr else (0, 0)
    acc_p = await env.submit_entry(req_p, timeout_cycles=10)
    assert acc_p["slot"] == 1
    await env.tick()  # P pmp0 fault -> state 6 result
    assert env.slots[1].pmp_fault is True

    acc_a = await env.submit_entry(req_a, timeout_cycles=10)
    assert acc_a["slot"] == 2
    ev_accept = await env.tick()  # A becomes requery candidate (state 9)
    cache_valid_before = _val(ev_accept.snapshot, "io_cache_valid")
    cache_handshakes_before = len(env.cache_records)

    env.mem_ready = 1
    ev_issue = await env.tick()  # B read issue while A is still a candidate
    assert ev_issue.mem_handshake is not None and ev_issue.mem_handshake["id"] == 0
    env.mem_ready = 0
    ev_after_issue = await env.tick()
    cache_valid_after = _val(ev_after_issue.snapshot, "io_cache_valid")
    cache_handshakes_after = len(env.cache_records)

    pte0 = make_pte(ppn=0x11110, v=1, r=1)
    pte5 = make_pte(ppn=0x22220, v=1, r=1)
    mem_value = (pte0 << 0) | (pte5 << (64 * 5))
    env.schedule_mem_response(0, mem_value, delay=1)
    await env.tick()  # memory return sampled by B and A
    await env.tick()  # results become deliverable

    env.out_ready = 1
    for _ in range(8):
        if not env.slots:
            break
        await env.tick()
    summary = sorted(
        (rec["slot"], _val(rec["snapshot"], "io_out_bits_req_info_vpn"))
        for rec in env.result_records
    )
    ut_check(
        "M-SLOT-REQCACHE-CAND",
        expected={
            "case": "state9-vs-read",
            "cache_valid_before": 1,
            "cache_valid_after": 0,
            "cache_handshakes": 0,
            "results": [(0, 0x1A0), (1, 0x1A7), (2, 0x1A5)],
        },
        actual={
            "case": "state9-vs-read",
            "cache_valid_before": cache_valid_before,
            "cache_valid_after": cache_valid_after,
            "cache_handshakes": cache_handshakes_after - cache_handshakes_before,
            "results": summary,
        },
    )
