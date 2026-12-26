"""Replayable constrained-random tests for L2TlbPrefetch.

Each test derives its random draws from the task seed returned by
``request.config.getoption("toffee_ut_seed")`` -- the same seed the registered
native DUT fixture passes to Verilator -- so targeted runs and the full run
can be reconciled.  Expected values come from the independent specification
formula and reference model; key matrix cells reuse the existing ``ut_check``
ids and every real DUT cycle is also compared by the environment.
"""

from random import Random

import pytest

from suites.memblock.mmu.testbenches.l2pf.checker import check_matrix_outputs
from suites.memblock.mmu.testbenches.l2pf.transactions import (
    FLUSH_SOURCE_NAMES,
    MAX_VPN,
    independent_candidate_vpn,
    independent_s2xlate,
)

CANDIDATE_HIGH_WIDTH = 35
VPN_WIDTH = 38


def _seed(request):
    return int(request.config.getoption("toffee_ut_seed"))


def _rand_mode(rng):
    return {
        "priv_virt": rng.randrange(2),
        "vsatp_mode": rng.randrange(16),
        "hgatp_mode": rng.randrange(16),
    }


def _candidate_high(vpn):
    return ((vpn >> 3) + 1) & ((1 << CANDIDATE_HIGH_WIDTH) - 1)


def _draw_distinct_vpns(rng, count):
    """Draw ordinary (non-boundary) VPNs with distinct candidate high bits."""
    vpns = []
    seen = set()
    while len(vpns) < count:
        vpn = rng.randrange(1 << VPN_WIDTH)
        in_high = vpn >> 3
        cand_high = _candidate_high(vpn)
        if 0 in (in_high, cand_high):
            continue
        if in_high == (1 << CANDIDATE_HIGH_WIDTH) - 1:
            continue
        if cand_high == (1 << CANDIDATE_HIGH_WIDTH) - 1:
            continue
        if cand_high in seen:
            continue
        seen.add(cand_high)
        vpns.append(vpn)
    return vpns


def _check(ut_check, matrix_id, result, *, phase):
    exp = result.expectation
    actual = result.pre if phase == "pre" else result.post
    if phase == "pre":
        ev, ep, es = exp.pre_valid, exp.pre_vpn, exp.pre_s2xlate
    else:
        ev, ep, es = exp.post_valid, exp.post_vpn, exp.post_s2xlate
    check_matrix_outputs(
        ut_check,
        matrix_id,
        expected_valid=ev,
        expected_vpn=ep,
        expected_s2xlate=es,
        actual=actual,
    )


async def _write_history(env, vpns, mode):
    """Write each candidate through one legal handshake using a ready=1 stream."""
    first = await env.cycle(in_valid=1, in_vpn=vpns[0], out_ready=0, **mode)
    assert first.post.valid == 1
    assert first.post.vpn == independent_candidate_vpn(vpns[0])
    handshakes = []
    for idx in range(1, len(vpns)):
        hs = await env.cycle(in_valid=1, in_vpn=vpns[idx], out_ready=1, **mode)
        assert hs.expectation.handshake is True
        assert hs.pre.vpn == independent_candidate_vpn(vpns[idx - 1])
        assert hs.post.valid == 1
        assert hs.post.vpn == independent_candidate_vpn(vpns[idx])
        handshakes.append(hs)
    final = await env.cycle(out_ready=1, **mode)
    assert final.expectation.handshake is True
    assert final.pre.vpn == independent_candidate_vpn(vpns[-1])
    assert final.post.valid == 0
    handshakes.append(final)
    return handshakes


@pytest.mark.random
@pytest.mark.scenario("S-SEND-EMPTY-LOAD")
async def test_random_empty_load(uca_l2pf_env, ut_check, request):
    env = uca_l2pf_env
    seed = _seed(request)
    rng = Random(seed)
    vpns = _draw_distinct_vpns(rng, 3)
    print(f"seed={seed} empty_load_vpns={[hex(v) for v in vpns]}")
    for vpn in vpns:
        mode = _rand_mode(rng)
        cand = independent_candidate_vpn(vpn)
        code = independent_s2xlate(**mode)
        await env.reset()
        est = await env.cycle(in_valid=1, in_vpn=vpn, out_ready=0, **mode)
        assert est.pre.valid == 0
        assert est.expectation.handshake is False
        assert est.post.valid == 1
        assert est.post.vpn == cand
        assert est.post.s2xlate == code
        _check(ut_check, "M-SEND-EMPTY-VALID", est, phase="pre")
        _check(ut_check, "M-SEND-EMPTY-VALID", est, phase="post")
        _check(ut_check, "M-SEND-EMPTY-ADDR", est, phase="post")
        accept = await env.cycle(out_ready=1, **mode)
        assert accept.expectation.handshake is True
        assert accept.pre.valid == 1 and accept.pre.vpn == cand
        assert accept.post.valid == 0
        _check(ut_check, "M-SEND-EMPTY-ADDR", accept, phase="pre")
        for _ in range(2):
            idle = await env.cycle(**mode)
            assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.random
@pytest.mark.scenario("S-SEND-BOUNDARY-WRAP")
async def test_random_boundary_wrap(uca_l2pf_env, ut_check, request):
    env = uca_l2pf_env
    seed = _seed(request)
    rng = Random(seed)
    layers = ["low3", "max", "normal", "normal"]
    rng.shuffle(layers)
    mode = _rand_mode(rng)
    code = independent_s2xlate(**mode)
    print(f"seed={seed} layers={layers} mode={mode}")
    for layer in layers:
        if layer == "low3":
            vpn = rng.randrange(8)
            expected = 8
        elif layer == "max":
            vpn = (MAX_VPN & ~7) | rng.randrange(8)
            expected = 0
        else:
            while True:
                vpn = rng.randrange(1 << VPN_WIDTH)
                in_high = vpn >> 3
                if in_high not in (0, (1 << CANDIDATE_HIGH_WIDTH) - 1):
                    break
            expected = independent_candidate_vpn(vpn)
        cand = independent_candidate_vpn(vpn)
        assert cand == expected
        assert cand & 7 == 0
        print(f"  layer={layer} vpn={hex(vpn)} cand={hex(cand)}")
        await env.reset()
        est = await env.cycle(in_valid=1, in_vpn=vpn, out_ready=0, **mode)
        assert est.pre.valid == 0
        assert est.post.valid == 1
        assert est.post.vpn == cand
        assert est.post.s2xlate == code
        if layer == "max":
            _check(ut_check, "M-SEND-WRAP-MAX", est, phase="post")
        else:
            _check(ut_check, "M-SEND-LOW3-ALIGN", est, phase="post")
        accept = await env.cycle(out_ready=1, **mode)
        assert accept.expectation.handshake is True
        assert accept.pre.vpn == cand
        assert accept.post.valid == 0
        idle = await env.cycle(**mode)
        assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.random
@pytest.mark.scenario("S-SEND-CONTINUOUS")
async def test_random_continuous_stream(uca_l2pf_env, ut_check, request):
    env = uca_l2pf_env
    seed = _seed(request)
    rng = Random(seed)
    vpns = _draw_distinct_vpns(rng, 8)
    modes = [_rand_mode(rng) for _ in vpns]
    print(f"seed={seed} continuous_vpns={[hex(v) for v in vpns]}")
    await env.reset()
    first = await env.cycle(in_valid=1, in_vpn=vpns[0], out_ready=1, **modes[0])
    assert first.expectation.handshake is False
    assert first.pre.valid == 0
    assert first.post.valid == 1
    assert first.post.vpn == independent_candidate_vpn(vpns[0])
    assert first.post.s2xlate == independent_s2xlate(**modes[0])
    _check(ut_check, "M-SEND-CONTINUOUS-THROUGHPUT", first, phase="pre")
    _check(ut_check, "M-SEND-CONTINUOUS-THROUGHPUT", first, phase="post")
    accepted = 0
    for idx in range(1, len(vpns)):
        res = await env.cycle(in_valid=1, in_vpn=vpns[idx], out_ready=1, **modes[idx])
        assert res.expectation.handshake is True
        accepted += 1
        assert res.pre.valid == 1
        assert res.pre.vpn == independent_candidate_vpn(vpns[idx - 1])
        assert res.pre.s2xlate == independent_s2xlate(**modes[idx])
        assert res.post.valid == 1
        assert res.post.vpn == independent_candidate_vpn(vpns[idx])
        assert res.post.s2xlate == independent_s2xlate(**modes[idx])
        _check(ut_check, "M-SEND-CONTINUOUS-THROUGHPUT", res, phase="pre")
        _check(ut_check, "M-SEND-CONTINUOUS-THROUGHPUT", res, phase="post")
    final = await env.cycle(out_ready=1, **modes[-1])
    accepted += 1
    assert final.expectation.handshake is True
    assert final.pre.vpn == independent_candidate_vpn(vpns[-1])
    assert final.post.valid == 0
    _check(ut_check, "M-SEND-CONTINUOUS-THROUGHPUT", final, phase="pre")
    _check(ut_check, "M-SEND-CONTINUOUS-THROUGHPUT", final, phase="post")
    assert accepted == len(vpns)
    for _ in range(2):
        idle = await env.cycle(**modes[-1])
        assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.random
@pytest.mark.scenario("S-SEND-WAIT-IDLE", "S-SEND-BACKPRESSURE")
async def test_random_backpressure_wait(uca_l2pf_env, ut_check, request):
    env = uca_l2pf_env
    seed = _seed(request)
    rng = Random(seed)
    lengths = [rng.randrange(0, 4), rng.randrange(4, 13), rng.randrange(13, 26)]
    rng.shuffle(lengths)
    vpns = _draw_distinct_vpns(rng, 3)
    print(f"seed={seed} wait_lengths={lengths} vpns={[hex(v) for v in vpns]}")
    await env.reset()
    for vpn, wait_len in zip(vpns, lengths):
        mode = _rand_mode(rng)
        cand = independent_candidate_vpn(vpn)
        code = independent_s2xlate(**mode)
        est = await env.cycle(in_valid=1, in_vpn=vpn, out_ready=0, **mode)
        assert est.post.valid == 1
        assert est.post.vpn == cand
        assert est.post.s2xlate == code
        for _ in range(wait_len):
            held = await env.cycle(out_ready=0, **mode)
            assert held.expectation.handshake is False
            assert held.pre.valid == 1 and held.pre.vpn == cand
            assert held.post.valid == 1 and held.post.vpn == cand
            _check(ut_check, "M-SEND-WAIT-HOLD-VALID", held, phase="pre")
            _check(ut_check, "M-SEND-WAIT-HOLD-ADDR", held, phase="post")
        accept = await env.cycle(out_ready=1, **mode)
        assert accept.expectation.handshake is True
        assert accept.pre.valid == 1 and accept.pre.vpn == cand
        assert accept.post.valid == 0
        if wait_len >= 13:
            _check(ut_check, "M-SEND-WAIT-UNBOUNDED", accept, phase="pre")
            _check(ut_check, "M-SEND-WAIT-UNBOUNDED", accept, phase="post")
        idle = await env.cycle(**mode)
        assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.random
@pytest.mark.scenario("S-HIST-ROTATION-FILTER", "S-HIST-HIT-NO-REFRESH")
async def test_random_history_rotation(uca_l2pf_env, ut_check, request):
    env = uca_l2pf_env
    seed = _seed(request)
    rng = Random(seed)
    mode = _rand_mode(rng)
    vpns = _draw_distinct_vpns(rng, 8)
    hit_indices = rng.sample(range(4), k=rng.randrange(1, 4))
    print(
        f"seed={seed} rotation_vpns={[hex(v) for v in vpns]} hit_indices={hit_indices}"
    )
    await env.reset()
    await _write_history(env, vpns[:4], mode)
    for vpn in vpns[:4]:
        probe = await env.cycle(in_valid=1, in_vpn=vpn, out_ready=0, **mode)
        assert probe.post.valid == 0
        _check(ut_check, "M-HIST-FILTER-LAST-FOUR", probe, phase="post")
    for idx in hit_indices:
        probe = await env.cycle(in_valid=1, in_vpn=vpns[idx], out_ready=0, **mode)
        assert probe.post.valid == 0
        _check(ut_check, "M-HIST-HIT-NO-REFRESH", probe, phase="post")
    est = await env.cycle(in_valid=1, in_vpn=vpns[4], out_ready=0, **mode)
    assert est.post.valid == 1
    assert est.post.vpn == independent_candidate_vpn(vpns[4])
    _check(ut_check, "M-HIST-NEW-MISS-ISSUE", est, phase="post")
    fifth = await env.cycle(out_ready=1, **mode)
    assert fifth.expectation.handshake is True
    assert fifth.pre.vpn == independent_candidate_vpn(vpns[4])
    assert fifth.post.valid == 0
    for vpn in vpns[1:5]:
        probe = await env.cycle(in_valid=1, in_vpn=vpn, out_ready=0, **mode)
        assert probe.post.valid == 0
        _check(ut_check, "M-HIST-FIFTH-EVICT", probe, phase="post")
    evicted = await env.cycle(in_valid=1, in_vpn=vpns[0], out_ready=0, **mode)
    assert evicted.post.valid == 1
    assert evicted.post.vpn == independent_candidate_vpn(vpns[0])
    _check(ut_check, "M-HIST-FIFTH-EVICT", evicted, phase="post")
    _check(ut_check, "M-HIST-HIT-NO-REFRESH", evicted, phase="post")
    _check(ut_check, "M-HIST-NEW-MISS-ISSUE", evicted, phase="post")
    settle = await env.cycle(out_ready=1, **mode)
    assert settle.expectation.handshake is True
    assert settle.pre.vpn == independent_candidate_vpn(vpns[0])
    assert settle.post.valid == 0
    idle = await env.cycle(**mode)
    assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.random
@pytest.mark.scenario("S-HIST-EVICT-SAME-EDGE")
async def test_random_evict_same_edge(uca_l2pf_env, ut_check, request):
    env = uca_l2pf_env
    seed = _seed(request)
    rng = Random(seed)
    mode = _rand_mode(rng)
    vpns = _draw_distinct_vpns(rng, 5)
    print(f"seed={seed} evict_same_edge_vpns={[hex(v) for v in vpns]}")
    await env.reset()
    await _write_history(env, vpns[:4], mode)
    pending = await env.cycle(in_valid=1, in_vpn=vpns[4], out_ready=0, **mode)
    assert pending.post.valid == 1
    assert pending.post.vpn == independent_candidate_vpn(vpns[4])
    edge = await env.cycle(in_valid=1, in_vpn=vpns[0], out_ready=1, **mode)
    assert edge.expectation.handshake is True
    assert edge.pre.valid == 1
    assert edge.pre.vpn == independent_candidate_vpn(vpns[4])
    assert edge.post.valid == 0
    _check(ut_check, "M-HIST-EVICT-PRE-COMPARE", edge, phase="post")
    for vpn in vpns[1:5]:
        probe = await env.cycle(in_valid=1, in_vpn=vpn, out_ready=0, **mode)
        assert probe.post.valid == 0
        _check(ut_check, "M-HIST-EVICT-PRE-COMPARE", probe, phase="post")
    probe_a = await env.cycle(in_valid=1, in_vpn=vpns[0], out_ready=0, **mode)
    assert probe_a.post.valid == 1
    assert probe_a.post.vpn == independent_candidate_vpn(vpns[0])
    _check(ut_check, "M-HIST-EVICT-PRE-COMPARE", probe_a, phase="post")
    settle = await env.cycle(out_ready=1, **mode)
    assert settle.expectation.handshake is True
    assert settle.pre.vpn == independent_candidate_vpn(vpns[0])
    idle = await env.cycle(**mode)
    assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.random
@pytest.mark.scenario("S-HIST-EMPTY-REPEAT")
async def test_random_empty_repeat(uca_l2pf_env, ut_check, request):
    env = uca_l2pf_env
    seed = _seed(request)
    rng = Random(seed)
    mode = _rand_mode(rng)
    vpn = _draw_distinct_vpns(rng, 1)[0]
    cand = independent_candidate_vpn(vpn)
    print(f"seed={seed} empty_repeat_vpn={hex(vpn)} cand={hex(cand)}")
    await env.reset()
    est = await env.cycle(in_valid=1, in_vpn=vpn, out_ready=0, **mode)
    assert est.post.valid == 1 and est.post.vpn == cand
    edge_n = await env.cycle(in_valid=1, in_vpn=vpn, out_ready=1, **mode)
    assert edge_n.expectation.handshake is True
    assert edge_n.pre.valid == 1 and edge_n.pre.vpn == cand
    assert edge_n.post.valid == 1 and edge_n.post.vpn == cand
    _check(ut_check, "M-HIST-SAME-EDGE-REPEAT", edge_n, phase="pre")
    _check(ut_check, "M-HIST-SAME-EDGE-REPEAT", edge_n, phase="post")
    edge_n1 = await env.cycle(out_ready=1, **mode)
    assert edge_n1.expectation.handshake is True
    assert edge_n1.pre.valid == 1 and edge_n1.pre.vpn == cand
    assert edge_n1.post.valid == 0
    _check(ut_check, "M-HIST-SAME-EDGE-REPEAT", edge_n1, phase="pre")
    _check(ut_check, "M-HIST-SAME-EDGE-REPEAT", edge_n1, phase="post")
    for _ in range(2):
        idle = await env.cycle(**mode)
        assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.random
@pytest.mark.scenario("S-HIST-RESET-ASYNC")
async def test_random_reset_async(uca_l2pf_env, ut_check, request):
    env = uca_l2pf_env
    seed = _seed(request)
    rng = Random(seed)
    mode = _rand_mode(rng)
    vpns = _draw_distinct_vpns(rng, 5)
    flush_pin = rng.choice(list(FLUSH_SOURCE_NAMES))
    print(f"seed={seed} reset_vpns={[hex(v) for v in vpns]} flush_pin={flush_pin}")
    await env.reset()
    await _write_history(env, vpns[:4], mode)
    pending = await env.cycle(in_valid=1, in_vpn=vpns[4], out_ready=0, **mode)
    assert pending.post.valid == 1
    assert pending.post.vpn == independent_candidate_vpn(vpns[4])
    reset_kwargs = {"reset": 1, "out_ready": 1, flush_pin: 1, **mode}
    rst = await env.cycle(**reset_kwargs)
    assert rst.pre.valid == 0 and rst.post.valid == 0
    assert rst.expectation.handshake is False
    _check(ut_check, "M-HIST-RESET-ASYNC-VALID", rst, phase="pre")
    _check(ut_check, "M-HIST-RESET-PRIORITY", rst, phase="pre")
    _check(ut_check, "M-HIST-RESET-PRIORITY", rst, phase="post")
    env.note_reset_observation("async_clear")
    env.note_reset_observation("priority")
    for _ in range(rng.randrange(1, 5)):
        idle = await env.cycle(reset=0, out_ready=rng.randrange(2), **mode)
        assert idle.pre.valid == 0 and idle.post.valid == 0
        assert idle.expectation.handshake is False
        _check(ut_check, "M-HIST-RESET-NO-REPLAY", idle, phase="post")
    env.note_reset_observation("no_replay")
    old_vpn = rng.choice(vpns)
    old_cand = independent_candidate_vpn(old_vpn)
    resend = await env.cycle(in_valid=1, in_vpn=old_vpn, out_ready=0, **mode)
    assert resend.post.valid == 1 and resend.post.vpn == old_cand
    _check(ut_check, "M-HIST-RESET-HISTORY-CLEAR", resend, phase="post")
    env.note_reset_observation("resend")
    settle = await env.cycle(out_ready=1, **mode)
    assert settle.expectation.handshake is True
    assert settle.pre.vpn == old_cand
    assert settle.post.valid == 0
    idle = await env.cycle(**mode)
    assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.random
@pytest.mark.scenario("S-HIST-FLUSH-RECOVERY")
async def test_random_flush_recovery(uca_l2pf_env, ut_check, request):
    env = uca_l2pf_env
    seed = _seed(request)
    rng = Random(seed)
    mode = _rand_mode(rng)
    a_vpn, b_vpn = _draw_distinct_vpns(rng, 2)
    a_addr = independent_candidate_vpn(a_vpn)
    b_addr = independent_candidate_vpn(b_vpn)
    flush_pin = rng.choice(list(FLUSH_SOURCE_NAMES))
    print(
        f"seed={seed} a={hex(a_vpn)} b={hex(b_vpn)} flush_pin={flush_pin}"
    )
    await env.reset()
    est_a = await env.cycle(in_valid=1, in_vpn=a_vpn, out_ready=0, **mode)
    assert est_a.post.valid == 1 and est_a.post.vpn == a_addr
    rec = await env.cycle(out_ready=1, **mode)
    assert rec.expectation.handshake is True and rec.pre.vpn == a_addr
    pending = await env.cycle(in_valid=1, in_vpn=b_vpn, out_ready=0, **mode)
    assert pending.post.valid == 1 and pending.post.vpn == b_addr
    flush_kwargs = {"out_ready": 0, flush_pin: 1, **mode}
    flushed = await env.cycle(**flush_kwargs)
    assert flushed.pre.valid == 1 and flushed.pre.vpn == b_addr
    assert flushed.expectation.handshake is False
    assert flushed.post.valid == 0
    _check(ut_check, "M-HIST-FLUSH-NO-RESIDUE", flushed, phase="post")
    for _ in range(rng.randrange(2, 6)):
        idle = await env.cycle(out_ready=0, **mode)
        assert idle.pre.valid == 0 and idle.post.valid == 0
        _check(ut_check, "M-HIST-FLUSH-NO-RESIDUE", idle, phase="post")
    resend_vpn = (a_vpn & ~7) | rng.randrange(8)
    assert independent_candidate_vpn(resend_vpn) == a_addr
    resend = await env.cycle(in_valid=1, in_vpn=resend_vpn, out_ready=0, **mode)
    assert resend.post.valid == 1 and resend.post.vpn == a_addr
    _check(ut_check, "M-HIST-FLUSH-RESEND-ACCEPT", resend, phase="post")
    settle = await env.cycle(out_ready=1, **mode)
    assert settle.expectation.handshake is True
    assert settle.pre.vpn == a_addr
    assert settle.post.valid == 0
    _check(ut_check, "M-HIST-FLUSH-RESEND-ACCEPT", settle, phase="pre")
    for _ in range(2):
        idle = await env.cycle(**mode)
        assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.random
@pytest.mark.scenario("S-HIST-NO-HANDSHAKE-NO-WRITE")
async def test_random_no_handshake_no_write(uca_l2pf_env, ut_check, request):
    env = uca_l2pf_env
    seed = _seed(request)
    rng = Random(seed)
    mode = _rand_mode(rng)
    a_vpn, b_vpn = _draw_distinct_vpns(rng, 2)
    ready_only_cycles = rng.randrange(1, 6)
    wait_cycles = rng.randrange(1, 6)
    print(
        f"seed={seed} a={hex(a_vpn)} b={hex(b_vpn)} "
        f"ready_only={ready_only_cycles} wait={wait_cycles}"
    )
    await env.reset()
    for _ in range(ready_only_cycles):
        ready_only = await env.cycle(out_ready=1, **mode)
        assert ready_only.pre.valid == 0 and ready_only.post.valid == 0
        assert ready_only.expectation.handshake is False
        _check(ut_check, "M-HIST-READY-ONLY-NO-WRITE", ready_only, phase="post")
    a_addr = independent_candidate_vpn(a_vpn)
    est_a = await env.cycle(in_valid=1, in_vpn=a_vpn, out_ready=0, **mode)
    assert est_a.post.valid == 1 and est_a.post.vpn == a_addr
    _check(ut_check, "M-HIST-READY-ONLY-NO-WRITE", est_a, phase="post")
    hs_a = await env.cycle(out_ready=1, **mode)
    assert hs_a.expectation.handshake is True
    assert hs_a.pre.vpn == a_addr and hs_a.post.valid == 0
    resend_a = await env.cycle(in_valid=1, in_vpn=a_vpn, out_ready=0, **mode)
    assert resend_a.post.valid == 0
    _check(ut_check, "M-HIST-READY-ONLY-NO-WRITE", resend_a, phase="post")
    await env.reset()
    b_addr = independent_candidate_vpn(b_vpn)
    est_b = await env.cycle(in_valid=1, in_vpn=b_vpn, out_ready=0, **mode)
    assert est_b.post.valid == 1 and est_b.post.vpn == b_addr
    for _ in range(wait_cycles):
        wait = await env.cycle(out_ready=0, **mode)
        assert wait.pre.valid == 1 and wait.pre.vpn == b_addr
        assert wait.post.valid == 1 and wait.post.vpn == b_addr
        assert wait.expectation.handshake is False
        _check(ut_check, "M-HIST-WAIT-NO-WRITE", wait, phase="post")
    hs_b = await env.cycle(out_ready=1, **mode)
    assert hs_b.expectation.handshake is True
    assert hs_b.pre.vpn == b_addr and hs_b.post.valid == 0
    resend_b = await env.cycle(in_valid=1, in_vpn=b_vpn, out_ready=0, **mode)
    assert resend_b.post.valid == 0
    _check(ut_check, "M-HIST-WAIT-NO-WRITE", resend_b, phase="post")
    idle = await env.cycle(**mode)
    assert idle.pre.valid == 0 and idle.post.valid == 0
