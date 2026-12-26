"""Control, flush, refill, performance and wait-safety scenarios (FG-CONTROL/FG-BOUNDARY)."""

import pytest

from suites.memblock.mmu.testbenches.ptw.transactions import HResponse, PtwRequest
from suites.memblock.mmu.testbenches.ptw.tests.ptw_helpers import (
    fresh_reset,
    generated_response,
    level_aligned_leaf_ppn,
    leaf_pte,
    read_pte_address,
    response_projection,
    set_csr_preserving,
    trace_at,
)

CLEAN_SHAPE = {
    "req_ready": 1,
    "resp_valid": 0,
    "llptw_valid": 0,
    "mem_req_valid": 0,
    "hptw_req_valid": 0,
    "bitmap_req_valid": 0,
    "bitmap_resp_ready": 0,
}


def _shape(entry):
    return {key: entry[key] for key in CLEAN_SHAPE}


def _leaf_csr(**overrides):
    csr = {
        "satp_mode": 0,
        "satp_ppn": 0x1000,
        "satp_asid": 0x1234,
        "vsatp_mode": 0,
        "vsatp_ppn": 0x2000,
        "vsatp_asid": 0x2222,
        "hgatp_mode": 0,
        "hgatp_vmid": 0x33,
    }
    csr.update(overrides)
    return csr


async def _async_reset(env):
    start = len(env.trace)
    env.set_control(reset=1)
    await env.step(1)
    return env.trace[start]


async def _setup_state(env, stage):
    if stage == "idle":
        await fresh_reset(env, csr=_leaf_csr())
        return None
    if stage == "mem":
        await fresh_reset(
            env,
            csr=_leaf_csr(),
            mem_read=lambda addr: leaf_pte(ppn=level_aligned_leaf_ppn(2)),
        )
        env.mem.ready_policy = 0
        req = PtwRequest(vpn=0x00402010, s2xlate=0, source=1)
        await env.send_request(req, timeout_cycles=10)
        await env.wait_for(
            lambda e: e.output_value("io_mem_req_valid") == 1,
            timeout_cycles=40,
            name="mem_req_valid",
        )
        return "mem_req_valid"
    if stage == "h":
        await fresh_reset(env, csr=_leaf_csr(hgatp_mode=8, hgatp_vmid=0x44))
        env.h.ready_policy = 0
        req = PtwRequest(vpn=0x00402010, s2xlate=2, source=1)
        await env.send_request(req, timeout_cycles=10)
        await env.wait_for(
            lambda e: e.output_value("io_hptw_req_valid") == 1,
            timeout_cycles=40,
            name="hptw_req_valid",
        )
        return "hptw_req_valid"
    if stage == "bm":
        await fresh_reset(
            env,
            csr=_leaf_csr(bme=1, cmode=0),
            mem_read=lambda addr: leaf_pte(ppn=level_aligned_leaf_ppn(2)),
        )
        env.bitmap.ready_policy = 0
        req = PtwRequest(vpn=0x00402010, s2xlate=0, source=1)
        await env.send_request(req, timeout_cycles=10)
        await env.wait_for(
            lambda e: e.output_value("io_bitmap_req_valid") == 1,
            timeout_cycles=60,
            name="bitmap_req_valid",
        )
        return "bitmap_req_valid"
    if stage == "resp":
        await fresh_reset(
            env,
            csr=_leaf_csr(),
            mem_read=lambda addr: leaf_pte(ppn=level_aligned_leaf_ppn(2)),
        )
        env.resp.ready_policy = 0
        req = PtwRequest(vpn=0x00402010, s2xlate=0, source=1)
        await env.send_request(req, timeout_cycles=10)
        await env.wait_for(
            lambda e: e.output_value("io_resp_valid") == 1,
            timeout_cycles=60,
            name="resp_valid",
        )
        return "resp_valid"
    if stage == "ll":
        nonleaf = (0x1234 << 10) | 0x1
        await fresh_reset(env, csr=_leaf_csr(), mem_read=lambda addr: nonleaf)
        env.ll.ready_policy = 0
        req = PtwRequest(vpn=0x00402010, s2xlate=0, source=1)
        await env.send_request(req, timeout_cycles=10)
        await env.wait_for(
            lambda e: e.output_value("io_llptw_valid") == 1,
            timeout_cycles=80,
            name="llptw_valid",
        )
        return "llptw_valid"
    raise KeyError(stage)


# ---------------------------------------------------------------------------
# S-CTRL-RESET
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-CTRL-RESET")
async def test_ctrl_reset(uca_ptw_env, ut_check):
    """M-CTRL-RESET-01: async reset cancels local occupancy and target waits."""
    env = uca_ptw_env
    cases = [
        ("idle", "idle", None),
        ("mem_wait", "mem", "mem_req_valid"),
        ("h_wait", "h", "hptw_req_valid"),
        ("bm_wait", "bm", "bitmap_req_valid"),
        ("resp_blocked", "resp", "resp_valid"),
    ]
    expected = []
    actual = []
    for name, stage, signal in cases:
        await _setup_state(env, stage)
        if signal is not None:
            assert env.output_value(f"io_{signal}") == 1
        reset_entry = await _async_reset(env)
        expected.append(
            {
                "case": name,
                "reached_wait": signal is not None,
                "reset_shape": dict(CLEAN_SHAPE),
            }
        )
        actual.append(
            {
                "case": name,
                "reached_wait": signal is not None,
                "reset_shape": _shape(reset_entry),
            }
        )
        await fresh_reset(env)
    ut_check("M-CTRL-RESET-01", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-RESET")
async def test_ctrl_reset_idle_output(uca_ptw_env, ut_check):
    """M-CTRL-RESET-02: reset-stable output shape."""
    env = uca_ptw_env
    await _setup_state(env, "mem")
    await _async_reset(env)
    await env.step(1)
    stable = env.trace[-1]
    ut_check(
        "M-CTRL-RESET-02",
        expected={"reset_shape": dict(CLEAN_SHAPE)},
        actual={"reset_shape": _shape(stable)},
    )
    await fresh_reset(env)


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-RESET")
async def test_ctrl_reset_cancel_no_error(uca_ptw_env, ut_check):
    """M-CTRL-RESET-03: no extra error response; entrance attempt not saved."""
    env = uca_ptw_env
    await fresh_reset(
        env,
        csr=_leaf_csr(),
        mem_read=lambda addr: leaf_pte(ppn=level_aligned_leaf_ppn(2)),
    )
    env.mem.latency = 50
    req = PtwRequest(vpn=0x00402010, s2xlate=0, source=1)
    await env.send_request(req, timeout_cycles=10)
    await env.wait_for(
        lambda e: e.output_value("io_mem_req_valid") == 1,
        timeout_cycles=40,
        name="mem_req_valid",
    )
    responses_before = len(env.responses)
    ll_before = len(env.ll_transfers)
    await _async_reset(env)

    # Attempt a REQ handshake while reset is held high.
    attempt = PtwRequest(vpn=0x00000010, s2xlate=0, source=2)
    env.offer_request(attempt)
    await env.step(1)
    attempt_entry = env.trace[-1]

    env.set_control(reset=0)
    env.cancel_outstanding()
    obs_start = len(env.trace)
    await env.step(5)
    post_entries = env.trace[obs_start:]
    resp_during_attempt = len(env.responses) - responses_before
    replay = sum(
        1
        for entry in post_entries
        for key in ("mem_req_valid", "hptw_req_valid", "bitmap_req_valid", "llptw_valid")
        if entry[key]
    )
    ut_check(
        "M-CTRL-RESET-03",
        expected={
            "error_responses_after_cancel": 0,
            "ll_after_cancel": 0,
            "responses_with_attempt_during_reset": 0,
            "replay_or_error_requests_after_release": 0,
            "reset_shape_under_req_attempt": dict(CLEAN_SHAPE),
        },
        actual={
            "error_responses_after_cancel": len(env.responses) - responses_before,
            "ll_after_cancel": len(env.ll_transfers) - ll_before,
            "responses_with_attempt_during_reset": resp_during_attempt,
            "replay_or_error_requests_after_release": replay,
            "reset_shape_under_req_attempt": _shape(attempt_entry),
        },
    )
    await fresh_reset(env)


async def _reset_release_new_request(env, *, from_stage):
    if from_stage == "mem":
        await _setup_state(env, "mem")
    else:
        await fresh_reset(
            env,
            csr=_leaf_csr(),
            mem_read=lambda addr: leaf_pte(ppn=level_aligned_leaf_ppn(2)),
        )
        await _async_reset(env)
    await _async_reset(env) if from_stage != "mem" else await _async_reset(env)
    env.set_control(reset=0)
    env.mem.ready_policy = 1
    env.resp.ready_policy = 1
    env.cancel_outstanding()
    accepts_before = len(env.req_accepts)
    start = len(env.trace)
    vpn_new = 0x00402010 if from_stage == "mem" else 0x000C4010
    req = PtwRequest(vpn=vpn_new, s2xlate=0, source=2)
    offer = env.offer_request(req)
    accept = await env.wait_accepted(timeout_cycles=5)
    response = await env.receive_response(timeout_cycles=120)
    await env.step(1)
    entry = trace_at(env, start, offer.offer_edge)
    expected = generated_response(
        source=2,
        s2xlate=0,
        pte=leaf_pte(ppn=level_aligned_leaf_ppn(2)),
        level=2,
        vpn=vpn_new,
        asid=0x1234,
        vmid=0x33,
        resp_level=2,
    )
    return {
        "accepted_on_first_edge": accept.accept_edge == offer.offer_edge,
        "req_ready_at_accept": entry["req_ready"],
        "accept_count": len(env.req_accepts) - accepts_before,
        "response": response_projection(response),
        "expected_response": expected,
    }


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-RESET")
async def test_ctrl_reset_release_new_request(uca_ptw_env, ut_check):
    """M-CTRL-RESET-05: release then first non-cancel edge accepts correct request."""
    env = uca_ptw_env
    expected = []
    actual = []
    for stage in ("idle", "mem"):
        result = await _reset_release_new_request(env, from_stage=stage)
        expected.append(
            {
                "case": stage,
                "accepted_on_first_edge": True,
                "req_ready_at_accept": 1,
                "accept_count": 1,
                "response": result["expected_response"],
            }
        )
        actual.append(
            {
                "case": stage,
                "accepted_on_first_edge": result["accepted_on_first_edge"],
                "req_ready_at_accept": result["req_ready_at_accept"],
                "accept_count": result["accept_count"],
                "response": result["response"],
            }
        )
        await env.finish(observe_cycles=1)
        await fresh_reset(env)
    ut_check("M-CTRL-RESET-05", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# S-CTRL-FLUSH
# ---------------------------------------------------------------------------
async def _flush_and_observe(env, kind):
    start = len(env.trace)
    env.set_flush(kind)
    await env.step(1)
    env.clear_flush()
    await env.step(1)
    return env.trace[start + 1]


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-FLUSH")
async def test_ctrl_flush(uca_ptw_env, ut_check):
    """M-CTRL-FLUSH-01: each flush class/combination clears occupancy and waits."""
    env = uca_ptw_env
    cases = [
        ("sfence", "mem", "mem_req_valid"),
        ("satp", "h", "hptw_req_valid"),
        ("vsatp", "bm", "bitmap_req_valid"),
        ("hgatp", "resp", "resp_valid"),
        ("priv_virt", "ll", "llptw_valid"),
        ("combined", "idle", None),
    ]
    expected = []
    actual = []
    for kind, stage, signal in cases:
        await _setup_state(env, stage)
        wait_before = 0
        if signal is not None:
            wait_before = env.trace[-1][signal]
        post = await _flush_and_observe(env, kind)
        expected.append(
            {
                "kind": kind,
                "stage": stage,
                "wait_signal_before_flush": 1 if signal is not None else 0,
                "flush_shape": dict(CLEAN_SHAPE),
            }
        )
        actual.append(
            {
                "kind": kind,
                "stage": stage,
                "wait_signal_before_flush": wait_before,
                "flush_shape": _shape(post),
            }
        )
        await fresh_reset(env)
    ut_check("M-CTRL-FLUSH-01", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-FLUSH")
async def test_ctrl_flush_shape_no_mask(uca_ptw_env, ut_check):
    """M-CTRL-FLUSH-02: post-flush shape and no combinational masking of handshake."""
    # Part A: post-flush output shape
    env = uca_ptw_env
    await _setup_state(env, "resp")
    post = await _flush_and_observe(env, "sfence")

    # Part B: a MEM handshake on the same edge as flush is not combinationally masked
    await fresh_reset(
        env,
        csr=_leaf_csr(),
        mem_read=lambda addr: leaf_pte(ppn=level_aligned_leaf_ppn(2)),
    )
    env.mem.ready_policy = 0
    req = PtwRequest(vpn=0x00402010, s2xlate=0, source=1)
    await env.send_request(req, timeout_cycles=10)
    await env.wait_for(
        lambda e: e.output_value("io_mem_req_valid") == 1,
        timeout_cycles=40,
        name="mem_req_valid",
    )
    mem_before = len(env.mem_requests)
    start = len(env.trace)
    env.mem.ready_policy = 1
    env.set_flush("sfence")
    await env.step(1)
    flush_edge = env.trace[start]
    handshake_logged = len(env.mem_requests) - mem_before
    env.clear_flush()
    await env.step(1)
    after = env.trace[start + 1]

    ut_check(
        "M-CTRL-FLUSH-02",
        expected={
            "post_flush_shape": dict(CLEAN_SHAPE),
            "mem_req_valid_on_flush_edge": 1,
            "mem_handshake_logged_on_flush_edge": 1,
            "post_flush_shape_after_handshake": dict(CLEAN_SHAPE),
        },
        actual={
            "post_flush_shape": _shape(post),
            "mem_req_valid_on_flush_edge": flush_edge["mem_req_valid"],
            "mem_handshake_logged_on_flush_edge": handshake_logged,
            "post_flush_shape_after_handshake": _shape(after),
        },
    )
    await fresh_reset(env)


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-FLUSH")
async def test_ctrl_flush_no_replay_async(uca_ptw_env, ut_check):
    """M-CTRL-FLUSH-03: no replay/error response; later non-cancel edge re-accepts."""
    env = uca_ptw_env
    await _setup_state(env, "mem")
    responses_before = len(env.responses)
    mem_before = len(env.mem_requests)
    h_before = len(env.h_requests)
    bm_before = len(env.bitmap_requests)
    ll_before = len(env.ll_transfers)
    start = len(env.trace)
    env.set_flush("sfence")
    await env.step(1)
    env.clear_flush()
    env.cancel_outstanding()
    env.mem.ready_policy = 1
    env.resp.ready_policy = 1
    await env.step(4)
    idle_entries = env.trace[start + 1:]
    replayed = sum(
        1
        for entry in idle_entries
        for key in ("mem_req_valid", "hptw_req_valid", "bitmap_req_valid", "llptw_valid")
        if entry[key]
    )
    responses_after_flush = len(env.responses) - responses_before
    ll_after_flush = len(env.ll_transfers) - ll_before
    replayed_total = (
        replayed
        + (len(env.mem_requests) - mem_before)
        + (len(env.h_requests) - h_before)
        + (len(env.bitmap_requests) - bm_before)
    )
    new_req = PtwRequest(vpn=0x00402010, s2xlate=0, source=2)
    accepts_before = len(env.req_accepts)
    offer = env.offer_request(new_req)
    accept = await env.wait_accepted(timeout_cycles=5)
    response = await env.receive_response(timeout_cycles=120)
    await env.step(1)
    expected_resp = generated_response(
        source=2,
        s2xlate=0,
        pte=leaf_pte(ppn=level_aligned_leaf_ppn(2)),
        level=2,
        vpn=0x00402010,
        asid=0x1234,
        vmid=0x33,
        resp_level=2,
    )
    ut_check(
        "M-CTRL-FLUSH-03",
        expected={
            "responses_after_flush": 0,
            "ll_after_flush": 0,
            "replayed_requests": 0,
            "new_accept_count": 1,
            "new_accept_on_offer_edge": True,
            "new_response": expected_resp,
        },
        actual={
            "responses_after_flush": responses_after_flush,
            "ll_after_flush": ll_after_flush,
            "replayed_requests": replayed_total,
            "new_accept_count": len(env.req_accepts) - accepts_before,
            "new_accept_on_offer_edge": accept.accept_edge == offer.offer_edge,
            "new_response": response_projection(response),
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-FLUSH")
async def test_ctrl_flush_control_change_no_flush(uca_ptw_env, ut_check):
    """M-CTRL-FLUSH-04: changing only PBMTE/bitmap controls does not flush."""
    env = uca_ptw_env
    await fresh_reset(
        env,
        csr=_leaf_csr(hgatp_vmid=0x33),
        mem_read=lambda addr: leaf_pte(ppn=level_aligned_leaf_ppn(2)),
    )
    env.resp.ready_policy = 0
    req = PtwRequest(vpn=0x00402010, s2xlate=0, source=1)
    await env.send_request(req, timeout_cycles=10)
    await env.wait_for(
        lambda e: e.output_value("io_resp_valid") == 1,
        timeout_cycles=60,
        name="resp_valid",
    )
    start = len(env.trace)
    set_csr_preserving(env, mpbmte=1, hpbmte=1, bme=1, cmode=0)
    await env.step(2)
    changed_entries = env.trace[start:]
    env.resp.ready_policy = 1
    response = await env.receive_response(timeout_cycles=20)
    await env.step(1)
    expected_resp = generated_response(
        source=1,
        s2xlate=0,
        pte=leaf_pte(ppn=level_aligned_leaf_ppn(2)),
        level=2,
        vpn=0x00402010,
        asid=0x1234,
        vmid=0x33,
        resp_level=2,
    )
    ut_check(
        "M-CTRL-FLUSH-04",
        expected={
            "req_ready_during_control_change": [0, 0],
            "resp_valid_during_control_change": [1, 1],
            "response_completes": expected_resp,
        },
        actual={
            "req_ready_during_control_change": [e["req_ready"] for e in changed_entries],
            "resp_valid_during_control_change": [e["resp_valid"] for e in changed_entries],
            "response_completes": response_projection(response),
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-FLUSH")
async def test_ctrl_flush_new_identity(uca_ptw_env, ut_check):
    """M-CTRL-FLUSH-05: new request after flush has distinct identity and result."""
    env = uca_ptw_env
    await _setup_state(env, "mem")
    responses_before = len(env.responses)
    env.set_flush("sfence")
    await env.step(1)
    env.clear_flush()
    env.cancel_outstanding()
    env.mem.ready_policy = 1
    env.resp.ready_policy = 1
    new_vpn = 0x000CC010
    new_pte = leaf_pte(ppn=level_aligned_leaf_ppn(2) + 0x40000)
    env.mem.set_read_fn(lambda addr: new_pte)
    old_responses = len(env.responses) - responses_before
    new_req = PtwRequest(vpn=new_vpn, s2xlate=0, source=2)
    await env.send_request(new_req, timeout_cycles=10)
    response = await env.receive_response(timeout_cycles=120)
    await env.step(1)
    expected_new = generated_response(
        source=2,
        s2xlate=0,
        pte=new_pte,
        level=2,
        vpn=new_vpn,
        asid=0x1234,
        vmid=0x33,
        resp_level=2,
    )
    ut_check(
        "M-CTRL-FLUSH-05",
        expected={
            "old_responses_after_cancel": 0,
            "new_response": expected_new,
        },
        actual={
            "old_responses_after_cancel": old_responses,
            "new_response": response_projection(response),
        },
    )


# ---------------------------------------------------------------------------
# S-CTRL-FILL
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-CTRL-FILL")
async def test_ctrl_fill(uca_ptw_env, ut_check):
    """M-CTRL-FILL-01: refill level starts at 3 and follows walk/jump progression."""
    env = uca_ptw_env
    await fresh_reset(env)
    reset_level_observed = env.output_value("io_refill_level")
    start_reset = len(env.trace)
    await env.step(1)
    reset_trace_level = env.trace[start_reset]["refill_level"]

    nonleaf = (0x1234 << 10) | 0x1
    vpn = 0x00C0C010
    csr = _leaf_csr(satp_mode=9, satp_ppn=0x1000)
    await fresh_reset(env, csr=csr, mem_read=lambda addr: nonleaf)
    start = len(env.trace)
    m0 = len(env.mem_requests)
    req = PtwRequest(vpn=vpn, s2xlate=0, source=1, l2_hit=0, l3_hit=0)
    accept = await env.send_request(req, timeout_cycles=10)
    await env.step(1)
    post_accept = trace_at(env, start, accept.accept_edge + 1)
    transfer = await env.receive_ll(timeout_cycles=200)
    await env.step(1)
    mem_reads = env.mem_requests[m0:]
    read_levels = []
    for mem in mem_reads:
        entry = trace_at(env, start, mem["edge"])
        read_levels.append(entry["refill_level"])
    ll_level = trace_at(env, start, env.ll_transfers[-1]["edge"])["refill_level"]
    ut_check(
        "M-CTRL-FILL-01",
        expected={
            "reset_level_output": 3,
            "reset_level_trace": 3,
            "post_accept_level": 3,
            "read_levels": [3, 2, 1],
            "ll_handoff_level": 1,
        },
        actual={
            "reset_level_output": reset_level_observed,
            "reset_level_trace": reset_trace_level,
            "post_accept_level": post_accept["refill_level"],
            "read_levels": read_levels,
            "ll_handoff_level": ll_level,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-FILL")
async def test_ctrl_fill_context(uca_ptw_env, ut_check):
    """M-CTRL-FILL-02: FILL context fields follow normal/jump/pure-stage1 rules."""
    env = uca_ptw_env
    expected = []
    actual = []

    # Normal mode 0 request updates vpn/s2xlate/source.
    vpn_n = 0x00402010
    csr = _leaf_csr(satp_ppn=0x1000, vsatp_ppn=0x2000, vsatp_asid=0x2222)
    await fresh_reset(
        env,
        csr=csr,
        mem_read=lambda addr: leaf_pte(ppn=level_aligned_leaf_ppn(2)),
    )
    start = len(env.trace)
    req_n = PtwRequest(vpn=vpn_n, s2xlate=0, source=1)
    acc_n = await env.send_request(req_n, timeout_cycles=10)
    await env.step(1)
    post_n = trace_at(env, start, acc_n.accept_edge + 1)
    await env.receive_response(timeout_cycles=120)
    await env.step(1)
    expected.append({"case": "normal_mode0", "vpn": vpn_n, "s2xlate": 0, "source": 1})
    actual.append(
        {
            "case": "normal_mode0",
            "vpn": post_n["refill_vpn"],
            "s2xlate": post_n["refill_s2xlate"],
            "source": post_n["refill_source"],
        }
    )

    # Pure stage1 hit after normal: VPN stays at the previous value, source updates.
    slot = 2
    from suites.memblock.mmu.testbenches.ptw.transactions import Stage1Entry

    entries = [
        Stage1Entry(tag=0x100 + i, asid=0x10 + i, vmid=i, level=i & 3, v=1,
                    ppn=0x1000 + i, ppn_low=i & 7, perm_r=1)
        for i in range(8)
    ]
    start = len(env.trace)
    req_s = PtwRequest(
        vpn=0x00000022, s2xlate=0, source=2, stage1_hit=1,
        entries=entries, pteidx_slot=slot,
    )
    acc_s = await env.send_request(req_s, timeout_cycles=10)
    await env.step(1)
    post_s = trace_at(env, start, acc_s.accept_edge + 1)
    await env.receive_response(timeout_cycles=120)
    await env.step(1)
    expected.append({"case": "pure_stage1", "vpn": vpn_n, "s2xlate": 0, "source": 2})
    actual.append(
        {
            "case": "pure_stage1",
            "vpn": post_s["refill_vpn"],
            "s2xlate": post_s["refill_s2xlate"],
            "source": post_s["refill_source"],
        }
    )

    # Mode 1 normal updates s2xlate to 1 and uses the virtual root.
    vpn_m = 0x00084010
    await fresh_reset(
        env,
        csr=csr,
        mem_read=lambda addr: leaf_pte(ppn=level_aligned_leaf_ppn(2)),
    )
    start = len(env.trace)
    req_m = PtwRequest(vpn=vpn_m, s2xlate=1, source=3)
    acc_m = await env.send_request(req_m, timeout_cycles=10)
    await env.step(1)
    post_m = trace_at(env, start, acc_m.accept_edge + 1)
    await env.receive_response(timeout_cycles=120)
    await env.step(1)
    expected.append({"case": "normal_mode1", "vpn": vpn_m, "s2xlate": 1, "source": 3})
    actual.append(
        {
            "case": "normal_mode1",
            "vpn": post_m["refill_vpn"],
            "s2xlate": post_m["refill_s2xlate"],
            "source": post_m["refill_source"],
        }
    )

    # Jump request updates vpn/s2xlate/source and level=SPlevel.
    vpn_j = 0x00A4C010
    cached = leaf_pte(ppn=level_aligned_leaf_ppn(1))
    await fresh_reset(env, csr=csr)
    start = len(env.trace)
    req_j = PtwRequest(
        vpn=vpn_j, s2xlate=0, source=3, jmp_bitmap_check=1,
        bitmap_pte=cached, sp_level=1,
    )
    acc_j = await env.send_request(req_j, timeout_cycles=10)
    await env.step(1)
    post_j = trace_at(env, start, acc_j.accept_edge + 1)
    await env.receive_response(timeout_cycles=120)
    await env.step(1)
    expected.append(
        {"case": "jump", "vpn": vpn_j, "s2xlate": 0, "source": 3, "level": 1}
    )
    actual.append(
        {
            "case": "jump",
            "vpn": post_j["refill_vpn"],
            "s2xlate": post_j["refill_s2xlate"],
            "source": post_j["refill_source"],
            "level": post_j["refill_level"],
        }
    )
    ut_check("M-CTRL-FILL-02", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# S-CTRL-PERF
# ---------------------------------------------------------------------------
async def _perf_stimulus(env):
    pte = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    csr = _leaf_csr()
    await fresh_reset(env, csr=csr, mem_read=lambda addr: pte)
    env.mem.latency = 6
    start = len(env.trace)

    # idle cycle
    await env.step(1)

    # tx1: entrance, busy, blocked MEM request, MEM handshake, long outstanding wait,
    # response blocked, idle again
    env.mem.ready_policy = 0
    req1 = PtwRequest(vpn=0x00402010, s2xlate=0, source=1)
    env.offer_request(req1)
    acc1 = await env.wait_accepted(timeout_cycles=5)
    await env.step(3)
    env.mem.ready_policy = 1
    env.resp.ready_policy = 0
    await env.step(12)
    env.resp.ready_policy = 1
    await env.step(3)
    resp1 = await env.receive_response(timeout_cycles=5)

    # tx2: zero-cycle MEM return on the same edge as the MEM request acceptance
    env.mem.latency = 3
    req2 = PtwRequest(vpn=0x00080010, s2xlate=0, source=2)
    offer2 = env.offer_request(req2)
    acc2 = await env.wait_accepted(timeout_cycles=5)
    assert acc2.accept_edge == offer2.offer_edge
    env.mem.inject_response(pte, acc2.accept_edge + 2)
    await env.step(10)
    resp2 = await env.receive_response(timeout_cycles=5)

    # tx3: read wait spanning a flush and returning later
    env.mem.latency = 8
    env.mem.ready_policy = 1
    env.resp.ready_policy = 1
    req3 = PtwRequest(vpn=0x00C0D010, s2xlate=0, source=3)
    offer3 = env.offer_request(req3)
    acc3 = await env.wait_accepted(timeout_cycles=5)
    assert acc3.accept_edge == offer3.offer_edge
    await env.step(3)
    flush_edge = env.edge_index
    env.set_flush("sfence")
    await env.step(1)
    env.clear_flush()
    env.cancel_outstanding()
    await env.step(9)

    trace = env.trace[start:]
    return {
        "trace": trace,
        "flush_edge": flush_edge,
        "resp1": resp1,
        "resp2": resp2,
    }


def _perf_model(trace):
    events = []
    state5 = []
    state = 0
    for entry in trace:
        ev = [
            entry["req_ready"] & entry["req_valid"],
            1 - entry["req_ready"],
            entry["req_ready"],
            entry["resp_valid"] & (1 - entry["resp_ready"]),
            entry["mem_req_valid"] & entry["mem_req_ready"],
            state,
            entry["mem_req_valid"] & (1 - entry["mem_req_ready"]),
        ]
        events.append([int(v) for v in ev])
        state5.append(state)
        accept = entry["mem_req_valid"] & entry["mem_req_ready"]
        ret = entry["mem_resp_valid"]
        state = 1 if accept else (0 if ret else state)
    expected = [None] * len(trace)
    for i in range(2, len(trace)):
        expected[i] = list(events[i - 2])
    return expected, events, state5


def _perf_actual(trace):
    return [list(entry["perf"]) for entry in trace]


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-PERF")
async def test_ctrl_perf(uca_ptw_env, ut_check):
    """M-CTRL-PERF-01: perf_0 entrance, perf_1 busy, perf_2 idle alignment."""
    env = uca_ptw_env
    stim = await _perf_stimulus(env)
    trace = stim["trace"]
    expected, events, _ = _perf_model(trace)
    actual = _perf_actual(trace)
    assert any(ev[0] for ev in events)
    assert any(ev[1] for ev in events)
    assert any(ev[2] for ev in events)
    exp = [expected[i][:3] for i in range(2, len(trace))]
    act = [actual[i][:3] for i in range(2, len(trace))]
    env.cancel_outstanding()
    await env.finish(observe_cycles=0)
    ut_check("M-CTRL-PERF-01", expected=exp, actual=act)


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-PERF")
async def test_ctrl_perf_resp_blocked(uca_ptw_env, ut_check):
    """M-CTRL-PERF-02: perf_3 response-blocked two-cycle alignment."""
    env = uca_ptw_env
    stim = await _perf_stimulus(env)
    trace = stim["trace"]
    expected, events, _ = _perf_model(trace)
    actual = _perf_actual(trace)
    assert any(ev[3] for ev in events)
    exp = [expected[i][3] for i in range(2, len(trace))]
    act = [actual[i][3] for i in range(2, len(trace))]
    env.cancel_outstanding()
    await env.finish(observe_cycles=0)
    ut_check("M-CTRL-PERF-02", expected=exp, actual=act)


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-PERF")
async def test_ctrl_perf_mem_events(uca_ptw_env, ut_check):
    """M-CTRL-PERF-03: perf_4 handshake, perf_5 outstanding, perf_6 blocked."""
    env = uca_ptw_env
    stim = await _perf_stimulus(env)
    trace = stim["trace"]
    expected, events, state5 = _perf_model(trace)
    actual = _perf_actual(trace)
    assert any(ev[4] for ev in events)
    assert any(ev[6] for ev in events)
    assert any(state5)
    exp = [[expected[i][4], expected[i][5], expected[i][6]] for i in range(2, len(trace))]
    act = [[actual[i][4], actual[i][5], actual[i][6]] for i in range(2, len(trace))]
    env.cancel_outstanding()
    await env.finish(observe_cycles=0)
    ut_check("M-CTRL-PERF-03", expected=exp, actual=act)


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-PERF")
async def test_ctrl_perf_outstanding_record(uca_ptw_env, ut_check):
    """M-CTRL-PERF-04: record set on accept, priority over same-cycle return, clear."""
    env = uca_ptw_env
    stim = await _perf_stimulus(env)
    trace = stim["trace"]
    expected, events, state5 = _perf_model(trace)
    actual = _perf_actual(trace)
    same_cycle = [
        i
        for i, entry in enumerate(trace)
        if entry["mem_req_valid"]
        and entry["mem_req_ready"]
        and entry["mem_resp_valid"]
    ]
    assert same_cycle, "stimulus must include accept and return on the same cycle"
    exp = [expected[i][5] for i in range(2, len(trace))]
    act = [actual[i][5] for i in range(2, len(trace))]
    env.cancel_outstanding()
    await env.finish(observe_cycles=0)
    ut_check("M-CTRL-PERF-04", expected=exp, actual=act)


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-PERF")
async def test_ctrl_perf_zero_extend(uca_ptw_env, ut_check):
    """M-CTRL-PERF-05: seven events zero-extended to 6 bits."""
    env = uca_ptw_env
    stim = await _perf_stimulus(env)
    trace = stim["trace"]
    expected, _, _ = _perf_model(trace)
    actual = _perf_actual(trace)
    for values in actual:
        assert all(v in (0, 1) for v in values), "perf events must be zero-extended 6-bit"
    exp = [expected[i] for i in range(2, len(trace))]
    act = [actual[i] for i in range(2, len(trace))]
    env.cancel_outstanding()
    await env.finish(observe_cycles=0)
    ut_check("M-CTRL-PERF-05", expected=exp, actual=act)


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-PERF")
async def test_ctrl_perf_cross_flush(uca_ptw_env, ut_check):
    """M-CTRL-PERF-07: read wait across a flush returns with correct event alignment."""
    env = uca_ptw_env
    stim = await _perf_stimulus(env)
    trace = stim["trace"]
    expected, events, state5 = _perf_model(trace)
    actual = _perf_actual(trace)
    flush_edge = stim["flush_edge"]
    returns = [
        i
        for i, entry in enumerate(trace)
        if i > flush_edge and entry["mem_resp_valid"]
    ]
    assert returns, "stimulus must include a return after the flush edge"
    return_edge = returns[0]
    begin = flush_edge - 1
    end = return_edge + 5
    exp = [expected[i] for i in range(begin, min(end, len(trace)))]
    act = [actual[i] for i in range(begin, min(end, len(trace)))]
    env.cancel_outstanding()
    await env.finish(observe_cycles=0)
    ut_check("M-CTRL-PERF-07", expected=exp, actual=act)


# ---------------------------------------------------------------------------
# S-WAIT-SAFETY (implemented in a later batch)
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-WAIT-SAFETY")
async def test_wait_safety(uca_ptw_env, ut_check):
    """M-WAIT-PROGRESS-01: long waits accrue no handshake, context retained."""
    env = uca_ptw_env
    vpn = 0x00402010
    pte = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    csr = _leaf_csr()
    expected = []
    actual = []

    # MEM wait
    await fresh_reset(env, csr=csr, mem_read=lambda addr: pte)
    env.mem.ready_policy = 0
    m0 = len(env.mem_requests)
    await env.send_request(
        PtwRequest(vpn=vpn, s2xlate=0, source=1), timeout_cycles=10
    )
    await env.wait_for(
        lambda e: e.output_value("io_mem_req_valid") == 1,
        timeout_cycles=40,
        name="mem_req_valid",
    )
    start = len(env.trace)
    await env.step(8)
    stalled = env.trace[start:]
    during = len(env.mem_requests) - m0
    env.mem.ready_policy = 1
    env.resp.ready_policy = 1
    await env.wait_for(
        lambda e: len(e.mem_requests) > m0, timeout_cycles=20, name="mem_handshake"
    )
    response = await env.receive_response(timeout_cycles=120)
    await env.step(1)
    expected.append(
        {
            "case": "mem_wait",
            "blocked_valid": [1] * 8,
            "handshakes_during_wait": 0,
            "context_occupied": [0] * 8,
            "deliveries_after_resume": 1,
        }
    )
    actual.append(
        {
            "case": "mem_wait",
            "blocked_valid": [e["mem_req_valid"] for e in stalled],
            "handshakes_during_wait": during,
            "context_occupied": [e["req_ready"] for e in stalled],
            "deliveries_after_resume": 1 if response is not None else 0,
        }
    )
    await env.finish(observe_cycles=1)

    # RESP wait
    await fresh_reset(env, csr=csr, mem_read=lambda addr: pte)
    env.resp.ready_policy = 0
    r0 = len(env.responses)
    await env.send_request(
        PtwRequest(vpn=vpn, s2xlate=0, source=1), timeout_cycles=10
    )
    await env.wait_for(
        lambda e: e.output_value("io_resp_valid") == 1,
        timeout_cycles=120,
        name="resp_valid",
    )
    start = len(env.trace)
    await env.step(5)
    stalled = env.trace[start:]
    during = len(env.responses) - r0
    env.resp.ready_policy = 1
    response = await env.receive_response(timeout_cycles=20)
    await env.step(1)
    expected.append(
        {
            "case": "resp_wait",
            "blocked_valid": [1] * 5,
            "handshakes_during_wait": 0,
            "context_occupied": [0] * 5,
            "deliveries_after_resume": 1,
        }
    )
    actual.append(
        {
            "case": "resp_wait",
            "blocked_valid": [e["resp_valid"] for e in stalled],
            "handshakes_during_wait": during,
            "context_occupied": [e["req_ready"] for e in stalled],
            "deliveries_after_resume": 1 if response is not None else 0,
        }
    )
    await env.finish(observe_cycles=1)

    # LL wait
    nonleaf = (0x1234 << 10) | 0x1
    await fresh_reset(env, csr=csr, mem_read=lambda addr: nonleaf)
    env.ll.ready_policy = 0
    l0 = len(env.ll_transfers)
    await env.send_request(
        PtwRequest(vpn=vpn, s2xlate=0, source=1, l2_hit=1, ppn=0x2000),
        timeout_cycles=10,
    )
    await env.wait_for(
        lambda e: e.output_value("io_llptw_valid") == 1,
        timeout_cycles=80,
        name="llptw_valid",
    )
    start = len(env.trace)
    await env.step(4)
    stalled = env.trace[start:]
    during = len(env.ll_transfers) - l0
    env.ll.ready_policy = 1
    await env.wait_for(
        lambda e: len(e.ll_transfers) > l0, timeout_cycles=20, name="llptw_handshake"
    )
    await env.receive_ll(timeout_cycles=5)
    await env.step(1)
    expected.append(
        {
            "case": "ll_wait",
            "blocked_valid": [1] * 4,
            "handshakes_during_wait": 0,
            "context_occupied": [0] * 4,
            "deliveries_after_resume": 1,
        }
    )
    actual.append(
        {
            "case": "ll_wait",
            "blocked_valid": [e["llptw_valid"] for e in stalled],
            "handshakes_during_wait": during,
            "context_occupied": [e["req_ready"] for e in stalled],
            "deliveries_after_resume": len(env.ll_transfers) - l0,
        }
    )
    await env.finish(observe_cycles=1)
    ut_check("M-WAIT-PROGRESS-01", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# Additional cancel-kind x state cross coverage
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-CTRL-FLUSH")
async def test_ctrl_flush_cross_states(uca_ptw_env, ut_check):
    """M-CTRL-FLUSH-01: each flush kind applied to the cross-covered wait state."""
    env = uca_ptw_env
    cases = [
        ("satp", "mem", "mem_req_valid"),
        ("vsatp", "h", "hptw_req_valid"),
        ("hgatp", "bm", "bitmap_req_valid"),
        ("priv_virt", "resp", "resp_valid"),
        ("sfence", "ll", "llptw_valid"),
        ("combined", "mem", "mem_req_valid"),
    ]
    expected = []
    actual = []
    for kind, stage, signal in cases:
        await _setup_state(env, stage)
        wait_before = env.trace[-1][signal]
        post = await _flush_and_observe(env, kind)
        expected.append(
            {
                "kind": kind,
                "stage": stage,
                "wait_signal_before_flush": 1,
                "flush_shape": dict(CLEAN_SHAPE),
            }
        )
        actual.append(
            {
                "kind": kind,
                "stage": stage,
                "wait_signal_before_flush": wait_before,
                "flush_shape": _shape(post),
            }
        )
        await fresh_reset(env)
    ut_check("M-CTRL-FLUSH-01", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-CTRL-RESET")
async def test_ctrl_reset_checking_pmp_and_ll(uca_ptw_env, ut_check):
    """M-CTRL-RESET-01: async reset cancels checking-pmp and LL-wait stages."""
    env = uca_ptw_env
    expected = []
    actual = []

    # reset during the protection-check cycle right after accept
    await fresh_reset(
        env,
        csr=_leaf_csr(),
        mem_read=lambda addr: leaf_pte(ppn=level_aligned_leaf_ppn(2)),
    )
    m0 = len(env.mem_requests)
    req = PtwRequest(vpn=0x00402010, s2xlate=0, source=1)
    await env.send_request(req, timeout_cycles=10)
    reset_entry = await _async_reset(env)
    expected.append(
        {
            "case": "checking_pmp",
            "reset_shape": dict(CLEAN_SHAPE),
            "mem_requests_before_reset": 0,
        }
    )
    actual.append(
        {
            "case": "checking_pmp",
            "reset_shape": _shape(reset_entry),
            "mem_requests_before_reset": len(env.mem_requests) - m0,
        }
    )
    await fresh_reset(env)

    # reset while LL handoff is blocked by ready=0
    await _setup_state(env, "ll")
    wait_before = env.trace[-1]["llptw_valid"]
    reset_entry = await _async_reset(env)
    expected.append(
        {
            "case": "ll_waiting",
            "reset_shape": dict(CLEAN_SHAPE),
            "wait_signal_before_reset": 1,
        }
    )
    actual.append(
        {
            "case": "ll_waiting",
            "reset_shape": _shape(reset_entry),
            "wait_signal_before_reset": wait_before,
        }
    )
    await fresh_reset(env)
    ut_check("M-CTRL-RESET-01", expected=expected, actual=actual)
