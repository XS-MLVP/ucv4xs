"""Constrained-random scenarios for Uncache with declared native seed.

Each test uses only the transaction API and the real native DUT fixture.  The
random generator is seeded from the same pytest option that the root fixture
passes to the native DUT constructor, so targeted runs and the full run are
reproducible and reconcilable.  Expected values are computed from the input
transactions and interface semantics; the environment's independent model and
checker validate every observed snapshot as well.
"""

from __future__ import annotations

import random

import pytest

from transactions import (
    ForwardReq,
    LEGAL_MASKS,
    LsqReq,
    TlDResp,
    XRD,
    XWR,
    is_legal_mask,
    mask_lowest_bit,
    mask_size_code,
)

LEGAL = sorted(LEGAL_MASKS)
COMPAT_PAIRS = [
    (a, b)
    for a in LEGAL
    for b in LEGAL
    if is_legal_mask(a | b)
]
BAD_MASK_PAIRS = [
    (a, b)
    for a in LEGAL
    for b in LEGAL
    if not is_legal_mask(a | b)
]
DISJOINT_COMPAT_PAIRS = [
    (a, b)
    for a in LEGAL
    for b in LEGAL
    if (a & b) == 0 and is_legal_mask(a | b)
]


def _seed_rng(request):
    seed = int(request.config.getoption("toffee_ut_seed"))
    declared = dict(request.node.user_properties).get("toffee_ut_seed")
    assert declared == seed
    return seed, random.Random(seed)


def _mk(cmd, addr, mask, req_id, data=0, nc=1, mm=0, vaddr=None):
    return LsqReq(
        cmd=cmd,
        addr=addr,
        vaddr=addr if vaddr is None else vaddr,
        data=data,
        mask=mask,
        id=req_id,
        nc=nc,
        memBackTypeMM=mm,
    )


def _a_addr(req):
    low = mask_lowest_bit(req.mask)
    off = low.bit_length() - 1 if low else 0
    return (req.addr & ~0x7) | off


def _aligned(base, mask):
    low = mask & -mask
    return (base & ~0x7) | ((low.bit_length() - 1) if low else 0)


def _merge_bytes(old_data, new_data, new_mask):
    result = old_data
    for byte in range(8):
        if (new_mask >> byte) & 1:
            result &= ~(0xFF << (8 * byte))
            result |= ((new_data >> (8 * byte)) & 0xFF) << (8 * byte)
    return result & ((1 << 64) - 1)


async def _issue_id(env, req, timeout=8):
    await env.issue(req, timeout_cycles=timeout)
    return await env.next_idresp(timeout_cycles=timeout)


async def _serve_one(env, sid, data=0, denied=0, corrupt=0, timeout=16):
    await env.send_tl_d(
        TlDResp(source=sid, denied=denied, data=data, corrupt=corrupt)
    )
    resp = await env.next_resp(timeout_cycles=timeout)
    assert resp.id == sid
    return resp


def _rand_id(rng, used):
    for _ in range(256):
        value = rng.randrange(0, 128)
        if value not in used:
            used.add(value)
            return value
    raise AssertionError("no unused 7-bit mid available")


@pytest.mark.random
@pytest.mark.scenario("S-MERGE-COMPAT")
async def test_random_merge_compat(env, request):
    seed, rng = _seed_rng(request)
    await env.reset()
    env.set_enable_outstanding(1)
    iterations = 5
    merges = 0
    for it in range(iterations):
        cmd = rng.choice((XRD, XWR))
        block_base = 0x400000 + it * 0x1000 + rng.randrange(0, 0x100) * 8
        m1, m2 = rng.choice(COMPAT_PAIRS)
        union = m1 | m2
        addr1 = block_base | ((m1 & -m1).bit_length() - 1)
        addr2 = block_base | ((m2 & -m2).bit_length() - 1)
        data1 = rng.getrandbits(64)
        data2 = rng.getrandbits(64)
        used = set()
        id1 = _rand_id(rng, used)
        id2 = _rand_id(rng, used)
        mm = rng.randrange(2)
        r1 = _mk(cmd, addr1, m1, id1, data=data1, nc=1, mm=mm)
        r2 = _mk(cmd, addr2, m2, id2, data=data2, nc=1, mm=mm)
        env.set_tl_a_ready(0)
        i1 = await _issue_id(env, r1)
        assert i1.mid == id1 and i1.is2lq == (1 if cmd == XRD else 0)
        await env.wait_cycles(1)
        assert env.pending_counts()["tl_a"] == 0
        i2 = await _issue_id(env, r2)
        assert i2.mid == id2 and i2.sid == i1.sid
        assert i2.is2lq == (1 if cmd == XRD else 0)
        merges += 1
        assert env.checker.model.merge_count == merges
        assert env.checker.model.alloc_count == it + 1
        env.set_tl_a_ready(1)
        a = await env.next_tl_a(timeout_cycles=8)
        assert a.source == i1.sid
        assert a.opcode == (4 if cmd == XRD else 1)
        assert a.mask == union
        assert a.size == mask_size_code(union)
        assert a.address == _aligned(block_base, union)
        assert a.nc == 1 and a.mm == mm
        expected_data = _merge_bytes(data1, data2, m2)
        if cmd == XWR:
            assert a.data == expected_data
        await env.wait_cycles(1)
        assert env.pending_counts()["tl_a"] == 0
        d_data = rng.getrandbits(64)
        resp = await _serve_one(env, i1.sid, data=d_data)
        assert resp.is2lq == (1 if cmd == XRD else 0)
        assert resp.error == 0 and resp.nderr == 0
        assert resp.data == (d_data if cmd == XRD else expected_data)
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.model.merge_count == iterations
    assert env.checker.model.alloc_count == iterations
    counts = env.transaction_counts()
    assert counts["accepted"] == 2 * iterations
    assert counts["idresp"] == 2 * iterations
    assert counts["tl_a"] == iterations
    assert counts["tl_d"] == iterations
    assert counts["resp"] == iterations


@pytest.mark.random
@pytest.mark.scenario("S-MERGE-INCOMPATIBLE")
async def test_random_merge_incompatible(env, request):
    seed, rng = _seed_rng(request)
    await env.reset()
    env.set_enable_outstanding(1)
    kinds = ("cmd", "nc", "mm", "mask", "block")
    total = 0
    for it in range(5):
        kind = kinds[it] if it < len(kinds) else rng.choice(kinds)
        block_base = 0x500000 + it * 0x1000 + rng.randrange(0, 0x100) * 8
        cmd = rng.choice((XRD, XWR))
        mm = rng.randrange(2)
        used = set()
        id1 = _rand_id(rng, used)
        id2 = _rand_id(rng, used)
        d1 = rng.getrandbits(64)
        d2 = rng.getrandbits(64)
        if kind == "mask":
            m1, m2 = rng.choice(BAD_MASK_PAIRS)
        else:
            m1 = rng.choice(LEGAL)
            compat = [m for m in LEGAL if is_legal_mask(m1 | m)]
            m2 = rng.choice(compat)
        old_addr = block_base | ((m1 & -m1).bit_length() - 1)
        bad_block = block_base if kind != "block" else block_base + 0x1000
        bad_addr = bad_block | ((m2 & -m2).bit_length() - 1)
        old = _mk(cmd, old_addr, m1, id1, data=d1, nc=1, mm=mm)
        if kind == "cmd":
            bad = _mk(XWR if cmd == XRD else XRD, bad_addr, m2, id2, data=d2, nc=1, mm=mm)
            same_block_conflict = True
        elif kind == "nc":
            bad = _mk(cmd, bad_addr, m2, id2, data=d2, nc=0, mm=mm)
            same_block_conflict = True
        elif kind == "mm":
            bad = _mk(cmd, bad_addr, m2, id2, data=d2, nc=1, mm=1 - mm)
            same_block_conflict = True
        elif kind == "mask":
            bad = _mk(cmd, bad_addr, m2, id2, data=d2, nc=1, mm=mm)
            same_block_conflict = True
        else:
            bad = _mk(cmd, bad_addr, m2, id2, data=d2, nc=1, mm=mm)
            same_block_conflict = False
        env.set_tl_a_ready(0)
        i1 = await _issue_id(env, old)
        assert i1.mid == id1
        await env.wait_cycles(1)
        assert env.pending_counts()["tl_a"] == 0
        if same_block_conflict:
            before = env.transaction_counts()
            await env.issue(bad, timeout_cycles=8)
            await env.wait_cycles(2)
            held = env.transaction_counts()
            assert held["accepted"] == before["accepted"] + 1
            assert held["idresp"] == before["idresp"]
            assert held["entries"] == 1 and held["pending"] == 1
            assert env.lsq_req_ready() == 0
            env.set_tl_a_ready(1)
            a_old = await env.next_tl_a(timeout_cycles=8)
            assert a_old.source == i1.sid
            assert a_old.mask == m1 and a_old.address == _a_addr(old)
            if cmd == XWR:
                assert a_old.data == d1
            d_old = rng.getrandbits(64)
            resp_old = await _serve_one(env, i1.sid, data=d_old)
            assert resp_old.data == (d_old if cmd == XRD else d1)
            i2 = await env.next_idresp(timeout_cycles=8)
            assert i2.mid == id2
            a_bad = await env.next_tl_a(timeout_cycles=8)
            assert a_bad.source == i2.sid
            assert a_bad.opcode == (4 if bad.cmd == XRD else 1)
            assert a_bad.mask == bad.mask and a_bad.size == mask_size_code(bad.mask)
            assert a_bad.address == _a_addr(bad)
            assert a_bad.nc == bad.nc and a_bad.mm == bad.memBackTypeMM
            if bad.cmd == XWR:
                assert a_bad.data == bad.data
            d_bad = rng.getrandbits(64)
            resp_bad = await _serve_one(env, i2.sid, data=d_bad)
            assert resp_bad.data == (d_bad if bad.cmd == XRD else bad.data)
            assert resp_bad.is2lq == (1 if bad.cmd == XRD else 0)
        else:
            i2 = await _issue_id(env, bad)
            assert i2.mid == id2 and i2.sid != i1.sid
            env.set_tl_a_ready(1)
            a_by_sid = {}
            for _ in range(2):
                a = await env.next_tl_a(timeout_cycles=8)
                assert a.source not in a_by_sid
                a_by_sid[a.source] = a
            assert set(a_by_sid) == {i1.sid, i2.sid}
            for sid, req in ((i1.sid, old), (i2.sid, bad)):
                a = a_by_sid[sid]
                assert a.opcode == (4 if req.cmd == XRD else 1)
                assert a.mask == req.mask and a.size == mask_size_code(req.mask)
                assert a.address == _a_addr(req)
                assert a.nc == req.nc and a.mm == req.memBackTypeMM
                if req.cmd == XWR:
                    assert a.data == req.data
            d_map = {i1.sid: rng.getrandbits(64), i2.sid: rng.getrandbits(64)}
            for sid in rng.sample([i1.sid, i2.sid], 2):
                await env.send_tl_d(
                    TlDResp(source=sid, denied=0, data=d_map[sid], corrupt=0)
                )
            resps = {}
            for _ in range(2):
                r = await env.next_resp(timeout_cycles=16)
                assert r.id not in resps
                resps[r.id] = r
            assert set(resps) == {i1.sid, i2.sid}
            for sid, req in ((i1.sid, old), (i2.sid, bad)):
                r = resps[sid]
                assert r.data == (d_map[sid] if req.cmd == XRD else req.data)
                assert r.is2lq == (1 if req.cmd == XRD else 0)
                assert r.error == 0 and r.nderr == 0
        total += 2
        assert env.checker.model.merge_count == 0
        assert env.checker.model.alloc_count == total
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.model.merge_count == 0
    counts = env.transaction_counts()
    assert counts["accepted"] == total
    assert counts["idresp"] == total
    assert counts["tl_a"] == total
    assert counts["tl_d"] == total
    assert counts["resp"] == total


@pytest.mark.random
@pytest.mark.scenario("S-IDRESP-ALLOC-MERGE")
async def test_random_idresp_alloc_merge(env, request):
    seed, rng = _seed_rng(request)
    await env.reset()
    env.set_enable_outstanding(1)
    env.set_tl_a_ready(0)
    block_base_a = 0x1000000 + rng.randrange(0, 0x100) * 8
    cmd_a = rng.choice((XRD, XWR))
    mm_a = rng.randrange(2)
    m1 = rng.choice(LEGAL)
    compat = [m for m in LEGAL if is_legal_mask(m1 | m)]
    m2 = rng.choice(compat)
    union = m1 | m2
    addr1 = block_base_a | ((m1 & -m1).bit_length() - 1)
    addr2 = block_base_a | ((m2 & -m2).bit_length() - 1)
    d1 = rng.getrandbits(64)
    d2 = rng.getrandbits(64)
    used = {0, 127}
    ids = [0, 127]
    ids += [_rand_id(rng, used) for _ in range(3)]
    rng.shuffle(ids)
    reqs = [
        _mk(cmd_a, addr1, m1, ids[0], data=d1, nc=1, mm=mm_a),
        _mk(cmd_a, addr2, m2, ids[1], data=d2, nc=1, mm=mm_a),
    ]
    for k in range(3):
        block_base = block_base_a + (k + 1) * 0x1000 + rng.randrange(0, 0x100) * 8
        mask = rng.choice(LEGAL)
        addr = block_base | ((mask & -mask).bit_length() - 1)
        reqs.append(
            _mk(
                rng.choice((XRD, XWR)),
                addr,
                mask,
                ids[2 + k],
                data=rng.getrandbits(64),
                nc=rng.randrange(2),
                mm=rng.randrange(2),
            )
        )
    sids = []
    for idx, req in enumerate(reqs):
        idr = await _issue_id(env, req)
        assert idr.mid == req.id
        assert idr.is2lq == (1 if req.cmd != XWR else 0)
        assert 0 <= idr.sid <= 15
        if idx == 1:
            assert idr.sid == sids[0]
        else:
            assert idr.sid not in sids
        sids.append(idr.sid)
    assert env.checker.model.merge_count == 1
    assert env.checker.model.alloc_count == 4
    expected = {}
    expected[sids[0]] = {
        "cmd": reqs[0].cmd,
        "mask": union,
        "data": _merge_bytes(d1, d2, m2),
        "addr": _aligned(block_base_a, union),
        "nc": 1,
        "mm": mm_a,
    }
    for idx in range(2, 5):
        req = reqs[idx]
        expected[sids[idx]] = {
            "cmd": req.cmd,
            "mask": req.mask,
            "data": req.data,
            "addr": _a_addr(req),
            "nc": req.nc,
            "mm": req.memBackTypeMM,
        }
    env.set_tl_a_ready(1)
    a_by_sid = {}
    for _ in range(4):
        a = await env.next_tl_a(timeout_cycles=8)
        assert a.source in expected and a.source not in a_by_sid
        a_by_sid[a.source] = a
    assert set(a_by_sid) == set(expected)
    for sid, exp in expected.items():
        a = a_by_sid[sid]
        assert a.opcode == (4 if exp["cmd"] == XRD else 1)
        assert a.mask == exp["mask"]
        assert a.size == mask_size_code(exp["mask"])
        assert a.address == exp["addr"]
        assert a.nc == exp["nc"] and a.mm == exp["mm"]
        if exp["cmd"] == XWR:
            assert a.data == exp["data"]
    d_map = {sid: rng.getrandbits(64) for sid in expected}
    order = list(expected)
    rng.shuffle(order)
    for sid in order:
        await env.send_tl_d(
            TlDResp(source=sid, denied=0, data=d_map[sid], corrupt=0)
        )
    resps = {}
    for _ in range(4):
        r = await env.next_resp(timeout_cycles=16)
        assert r.id in expected and r.id not in resps
        resps[r.id] = r
    assert set(resps) == set(expected)
    for sid, exp in expected.items():
        r = resps[sid]
        assert r.data == (d_map[sid] if exp["cmd"] == XRD else exp["data"])
        assert r.is2lq == (1 if exp["cmd"] == XRD else 0)
        assert r.error == 0 and r.nderr == 0
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == 5 and counts["idresp"] == 5
    assert counts["tl_a"] == 4 and counts["tl_d"] == 4 and counts["resp"] == 4


@pytest.mark.random
@pytest.mark.scenario("S-ISSUE-FIELDS")
async def test_random_issue_fields(env, request):
    seed, rng = _seed_rng(request)
    await env.reset()
    modes = [0, 1]
    rng.shuffle(modes)
    total = 0
    for phase, outstanding in enumerate(modes):
        env.set_enable_outstanding(outstanding)
        base = 0x600000 + phase * 0x10000
        used = set()
        reqs = []
        for i in range(4):
            block_base = base + i * 0x1000 + rng.randrange(0, 0x100) * 8
            mask = rng.choice(LEGAL)
            addr = block_base | ((mask & -mask).bit_length() - 1)
            reqs.append(
                _mk(
                    rng.choice((XRD, XWR)),
                    addr,
                    mask,
                    _rand_id(rng, used),
                    data=rng.getrandbits(64),
                    nc=rng.randrange(2),
                    mm=rng.randrange(2),
                )
            )
        env.set_tl_a_ready(0)
        req_by_sid = {}
        for req in reqs:
            idr = await _issue_id(env, req)
            assert idr.mid == req.id
            assert idr.is2lq == (1 if req.cmd != XWR else 0)
            assert idr.sid not in req_by_sid
            req_by_sid[idr.sid] = req
        await env.wait_cycles(2)
        assert env.pending_counts()["tl_a"] == 0
        snap1 = env.last_snapshot()
        assert snap1.tl_a_valid == 1
        stable = (
            snap1.tl_a_opcode,
            snap1.tl_a_size,
            snap1.tl_a_source,
            snap1.tl_a_address,
            snap1.tl_a_nc,
            snap1.tl_a_mm,
            snap1.tl_a_mask,
            snap1.tl_a_data,
        )
        await env.wait_cycles(2)
        snap2 = env.last_snapshot()
        assert snap2.tl_a_valid == 1
        assert (
            snap2.tl_a_opcode,
            snap2.tl_a_size,
            snap2.tl_a_source,
            snap2.tl_a_address,
            snap2.tl_a_nc,
            snap2.tl_a_mm,
            snap2.tl_a_mask,
            snap2.tl_a_data,
        ) == stable
        env.set_tl_a_ready(1)
        served = {}
        resps = {}
        d_map = {}
        for _ in range(240):
            if len(served) == len(req_by_sid) and len(resps) == len(req_by_sid):
                break
            moved = False
            if env.pending_counts()["tl_a"] > 0:
                a = await env.next_tl_a(timeout_cycles=1)
                assert a.source in req_by_sid and a.source not in served
                req = req_by_sid[a.source]
                assert a.opcode == (4 if req.cmd == XRD else 1)
                assert a.size == mask_size_code(req.mask)
                assert a.address == _a_addr(req)
                assert a.mask == req.mask
                assert a.nc == req.nc and a.mm == req.memBackTypeMM
                if req.cmd == XWR:
                    assert a.data == req.data
                served[a.source] = a
                d_map[a.source] = rng.getrandbits(64)
                await env.send_tl_d(
                    TlDResp(
                        source=a.source,
                        denied=0,
                        data=d_map[a.source],
                        corrupt=0,
                    )
                )
                moved = True
            if env.pending_counts()["resp"] > 0:
                r = await env.next_resp(timeout_cycles=1)
                assert r.id in req_by_sid and r.id not in resps
                resps[r.id] = r
                moved = True
            if not moved:
                await env.wait_cycles(1)
        assert set(served) == set(req_by_sid) == set(resps)
        for sid, req in req_by_sid.items():
            r = resps[sid]
            assert r.data == (d_map[sid] if req.cmd == XRD else req.data)
            assert r.is2lq == (1 if req.cmd == XRD else 0)
            assert r.error == 0 and r.nderr == 0
        total += len(reqs)
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == total and counts["idresp"] == total
    assert counts["tl_a"] == total and counts["tl_d"] == total
    assert counts["resp"] == total


@pytest.mark.random
@pytest.mark.scenario("S-OUTSTANDING-CONCURRENT")
async def test_random_outstanding_concurrent(env, request):
    seed, rng = _seed_rng(request)
    await env.reset()
    env.set_enable_outstanding(1)
    n = 5
    base = 0x700000
    used = set()
    reqs = []
    for i in range(n):
        block_base = base + i * 0x1000 + rng.randrange(0, 0x100) * 8
        mask = rng.choice(LEGAL)
        addr = block_base | ((mask & -mask).bit_length() - 1)
        reqs.append(
            _mk(
                rng.choice((XRD, XWR)),
                addr,
                mask,
                _rand_id(rng, used),
                data=rng.getrandbits(64),
                nc=rng.randrange(2),
                mm=rng.randrange(2),
            )
        )
    env.set_tl_a_ready(1)
    sid_by_mid = {}
    for req in reqs:
        idr = await _issue_id(env, req)
        assert idr.mid == req.id
        assert idr.is2lq == (1 if req.cmd != XWR else 0)
        sid_by_mid[req.id] = idr.sid
    assert len(set(sid_by_mid.values())) == n
    req_by_sid = {sid_by_mid[req.id]: req for req in reqs}
    a_list = [await env.next_tl_a(timeout_cycles=8) for _ in range(n)]
    assert {a.source for a in a_list} == set(req_by_sid)
    for a in a_list:
        req = req_by_sid[a.source]
        assert a.opcode == (4 if req.cmd == XRD else 1)
        assert a.size == mask_size_code(req.mask)
        assert a.address == _a_addr(req)
        assert a.mask == req.mask
        assert a.nc == req.nc and a.mm == req.memBackTypeMM
        if req.cmd == XWR:
            assert a.data == req.data
    plan = {}
    for sid in req_by_sid:
        plan[sid] = (rng.randrange(2), rng.randrange(2), rng.getrandbits(64))
    order = list(req_by_sid)
    rng.shuffle(order)
    for sid in order:
        denied, corrupt, data = plan[sid]
        await env.send_tl_d(
            TlDResp(source=sid, denied=denied, data=data, corrupt=corrupt)
        )
        if rng.random() < 0.5:
            await env.wait_cycles(rng.randint(1, 2))
    resps = {}
    for _ in range(n):
        r = await env.next_resp(timeout_cycles=16)
        assert r.id in req_by_sid and r.id not in resps
        resps[r.id] = r
    assert set(resps) == set(req_by_sid)
    for sid, req in req_by_sid.items():
        denied, corrupt, data = plan[sid]
        r = resps[sid]
        assert r.data == (data if req.cmd == XRD else req.data)
        assert r.is2lq == (1 if req.cmd == XRD else 0)
        assert r.error == (1 if corrupt and not denied else 0)
        assert r.nderr == (1 if denied else 0)
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.model.max_inflight >= 2
    counts = env.transaction_counts()
    assert counts["accepted"] == n and counts["idresp"] == n
    assert counts["tl_a"] == n and counts["tl_d"] == n and counts["resp"] == n


@pytest.mark.random
@pytest.mark.scenario("S-LSQRESP-ORDER-BACKPRESSURE")
async def test_random_lsqresp_backpressure(env, request):
    seed, rng = _seed_rng(request)
    await env.reset()
    env.set_enable_outstanding(1)
    env.set_lsq_resp_ready(0)
    n = 4
    base = 0x800000
    used = set()
    reqs = []
    for i in range(n):
        block_base = base + i * 0x1000 + rng.randrange(0, 0x100) * 8
        mask = rng.choice(LEGAL)
        addr = block_base | ((mask & -mask).bit_length() - 1)
        reqs.append(
            _mk(
                rng.choice((XRD, XWR)),
                addr,
                mask,
                _rand_id(rng, used),
                data=rng.getrandbits(64),
                nc=rng.randrange(2),
                mm=rng.randrange(2),
            )
        )
    env.set_tl_a_ready(1)
    sid_by_mid = {}
    for req in reqs:
        idr = await _issue_id(env, req)
        assert idr.mid == req.id
        sid_by_mid[req.id] = idr.sid
    req_by_sid = {sid_by_mid[req.id]: req for req in reqs}
    a_list = [await env.next_tl_a(timeout_cycles=8) for _ in range(n)]
    assert {a.source for a in a_list} == set(req_by_sid)
    plan = {}
    for sid in req_by_sid:
        plan[sid] = (rng.randrange(2), rng.randrange(2), rng.getrandbits(64))
    order = list(req_by_sid)
    rng.shuffle(order)
    for sid in order:
        denied, corrupt, data = plan[sid]
        await env.send_tl_d(
            TlDResp(source=sid, denied=denied, data=data, corrupt=corrupt)
        )
    await env.wait_cycles(2)
    snap = env.last_snapshot()
    assert snap.resp_valid == 1 and snap.resp_ready == 0
    stable = (
        snap.resp_data,
        snap.resp_id,
        snap.resp_is2lq,
        snap.resp_error,
        snap.resp_nderr,
    )
    for _ in range(rng.randint(2, 4)):
        await env.wait_cycles(1)
        snap = env.last_snapshot()
        assert snap.resp_valid == 1 and snap.resp_ready == 0
        assert (
            snap.resp_data,
            snap.resp_id,
            snap.resp_is2lq,
            snap.resp_error,
            snap.resp_nderr,
        ) == stable
    resps = {}
    steps = 0
    while len(resps) < n and steps < 400:
        if steps > 200:
            ready = 1
        else:
            ready = 1 if rng.random() < 0.55 else 0
        env.set_lsq_resp_ready(ready)
        await env.wait_cycles(1)
        while env.pending_counts()["resp"] > 0:
            r = await env.next_resp(timeout_cycles=1)
            assert r.id in req_by_sid and r.id not in resps
            resps[r.id] = r
        steps += 1
    env.set_lsq_resp_ready(1)
    assert set(resps) == set(req_by_sid)
    for sid, req in req_by_sid.items():
        denied, corrupt, data = plan[sid]
        r = resps[sid]
        assert r.data == (data if req.cmd == XRD else req.data)
        assert r.is2lq == (1 if req.cmd == XRD else 0)
        assert r.error == (1 if corrupt and not denied else 0)
        assert r.nderr == (1 if denied else 0)
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == n and counts["idresp"] == n
    assert counts["tl_a"] == n and counts["tl_d"] == n and counts["resp"] == n


@pytest.mark.random
@pytest.mark.scenario("S-FORWARD-CROSS-MASK")
async def test_random_forward_cross_mask(env, request):
    seed, rng = _seed_rng(request)
    await env.reset()
    env.set_enable_outstanding(1)
    env.set_tl_a_ready(1)
    iterations = 4
    for it in range(iterations):
        window = 0x900000 + it * 0x1000 + rng.randrange(0, 0x100) * 0x10
        high = 8 if rng.randrange(2) else 0
        mask = rng.choice(LEGAL)
        addr = window + high + ((mask & -mask).bit_length() - 1)
        offset = high
        data = rng.getrandbits(64)
        mm = rng.randrange(2)
        used = set()
        req_id = _rand_id(rng, used)
        port = rng.randrange(3)
        req = _mk(XWR, addr, mask, req_id, data=data, nc=1, mm=mm)
        sid = (await _issue_id(env, req)).sid
        tl_a = await env.next_tl_a(timeout_cycles=8)
        assert tl_a.source == sid and tl_a.opcode == 1
        assert tl_a.mask == mask and tl_a.address == _a_addr(req)
        assert tl_a.data == data
        await env.forward(ForwardReq(port=port, vaddr=addr, paddr=addr, kill=0))
        fwd = await env.next_forward(timeout_cycles=8)
        assert fwd.port == port
        assert fwd.match_invalid == 0
        expected_mask = (mask << offset) & 0xFFFF
        assert fwd.forward_mask == expected_mask
        for byte in range(8):
            if (mask >> byte) & 1:
                assert fwd.forward_data[offset + byte] == (
                    (data >> (8 * byte)) & 0xFF
                )
        resp = await _serve_one(env, sid, data=rng.getrandbits(64))
        assert resp.data == data
        assert resp.is2lq == 0 and resp.error == 0 and resp.nderr == 0
        await env.wait_cycles(1)
    await env.finish(timeout_cycles=16, observe_cycles=2)
    counts = env.transaction_counts()
    assert counts["accepted"] == iterations and counts["resp"] == iterations
    assert env.checker.model.forward_resp_count == iterations


@pytest.mark.random
@pytest.mark.scenario("S-FORWARD-HIT-PARTIAL")
async def test_random_forward_hit_partial(env, request):
    seed, rng = _seed_rng(request)
    await env.reset()
    env.set_enable_outstanding(1)
    env.set_tl_a_ready(1)
    env.set_lsq_resp_ready(1)
    iterations = 3
    total_accepted = 0
    total_resp = 0
    for it in range(iterations):
        window = 0xA00000 + it * 0x1000 + rng.randrange(0, 0x100) * 0x10
        high = 8 if rng.randrange(2) else 0
        offset = high
        block_base = window + high
        port = rng.randrange(3)
        used = set()
        if it % 2 == 0:
            m_old, m_new = rng.choice(DISJOINT_COMPAT_PAIRS)
            d_old, d_new = rng.getrandbits(64), rng.getrandbits(64)
            mm = rng.randrange(2)
            id1 = _rand_id(rng, used)
            id2 = _rand_id(rng, used)
            old_addr = block_base | ((m_old & -m_old).bit_length() - 1)
            new_addr = block_base | ((m_new & -m_new).bit_length() - 1)
            old = _mk(XWR, old_addr, m_old, id1, data=d_old, nc=1, mm=mm)
            new = _mk(XWR, new_addr, m_new, id2, data=d_new, nc=1, mm=mm)
            sid_old = (await _issue_id(env, old)).sid
            await env.next_tl_a(timeout_cycles=8)
            sid_new = (await _issue_id(env, new)).sid
            assert sid_new != sid_old
            await env.wait_cycles(2)
            assert env.pending_counts()["tl_a"] == 0
            await env.forward(
                ForwardReq(port=port, vaddr=block_base, paddr=block_base, kill=0)
            )
            fwd = await env.next_forward(timeout_cycles=8)
            assert fwd.port == port and fwd.match_invalid == 0
            expected_mask = ((m_old | m_new) << offset) & 0xFFFF
            assert fwd.forward_mask == expected_mask
            for byte in range(8):
                if (m_old >> byte) & 1:
                    assert fwd.forward_data[offset + byte] == (
                        (d_old >> (8 * byte)) & 0xFF
                    )
                elif (m_new >> byte) & 1:
                    assert fwd.forward_data[offset + byte] == (
                        (d_new >> (8 * byte)) & 0xFF
                    )
            d_resp_old = rng.getrandbits(64)
            await env.send_tl_d(
                TlDResp(source=sid_old, denied=0, data=d_resp_old, corrupt=0)
            )
            resp_old = await env.next_resp(timeout_cycles=16)
            assert resp_old.id == sid_old and resp_old.data == d_old
            a_new = await env.next_tl_a(timeout_cycles=8)
            assert a_new.source == sid_new
            assert a_new.mask == m_new and a_new.address == _a_addr(new)
            assert a_new.data == d_new
            resp_new = await _serve_one(env, sid_new, data=rng.getrandbits(64))
            assert resp_new.data == d_new
            total_accepted += 2
            total_resp += 2
        else:
            env.set_lsq_resp_ready(0)
            mask = rng.choice(LEGAL)
            data = rng.getrandbits(64)
            mm = rng.randrange(2)
            req_id = _rand_id(rng, used)
            addr = block_base | ((mask & -mask).bit_length() - 1)
            req = _mk(XWR, addr, mask, req_id, data=data, nc=1, mm=mm)
            sid = (await _issue_id(env, req)).sid
            await env.next_tl_a(timeout_cycles=8)
            await env.send_tl_d(
                TlDResp(
                    source=sid, denied=0, data=rng.getrandbits(64), corrupt=0
                )
            )
            await env.wait_cycles(2)
            assert env.last_snapshot().resp_valid == 1
            assert env.last_snapshot().resp_ready == 0
            await env.forward(
                ForwardReq(port=port, vaddr=block_base, paddr=block_base, kill=0)
            )
            fwd = await env.next_forward(timeout_cycles=8)
            assert fwd.port == port and fwd.match_invalid == 0
            expected_mask = (mask << offset) & 0xFFFF
            assert fwd.forward_mask == expected_mask
            for byte in range(8):
                if (mask >> byte) & 1:
                    assert fwd.forward_data[offset + byte] == (
                        (data >> (8 * byte)) & 0xFF
                    )
            env.set_lsq_resp_ready(1)
            resp = await env.next_resp(timeout_cycles=16)
            assert resp.id == sid and resp.data == data
            assert resp.is2lq == 0 and resp.error == 0 and resp.nderr == 0
            total_accepted += 1
            total_resp += 1
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.model.forward_resp_count == iterations
    counts = env.transaction_counts()
    assert counts["accepted"] == total_accepted and counts["resp"] == total_resp
