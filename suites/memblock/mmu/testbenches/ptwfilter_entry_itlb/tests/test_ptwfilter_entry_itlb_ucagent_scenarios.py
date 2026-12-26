"""Scenario tests for PTWFilterEntry active scenarios.

Each test drives legal stimulus through the public environment transaction
step API, samples the real DUT combinational outputs before the accepting edge
and compares them against the independent reference model in
``ut_project/model.py`` (derived from PTWFilterEntry/component_spec.md P-ALLOC,
P-ISSUE, P-MATCH and P-CLEAR).  Every ``ut_check`` call uses one of the matrix
ids planned under the node's ``@pytest.mark.scenario`` in
``ut_project/docs/spec/verification/PTWFilterEntry.md``.
"""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_entry_itlb.env.ucagent.transactions import Context, LookupRequest, ReplyResponse

MASK35 = (1 << 35) - 1
MASK38 = (1 << 38) - 1


def _req(vpn: int, mode: int, get_gpa: int = 0) -> LookupRequest:
    return LookupRequest(vpn=vpn, s2xlate=mode, get_gpa=get_gpa)


def _reply(
    mode: int,
    word: int = 0,
    *,
    level: int = 3,
    n: int = 0,
    s1_level: int | None = None,
    s2_level: int | None = None,
    s1_n: int | None = None,
    s2_n: int | None = None,
    asid: int = 0,
    vmid: int = 0,
    s2_vmid: int = 0,
    perm_g: int = 0,
    valididx: int = 0,
) -> ReplyResponse:
    """Build a reply whose comparison word is ``word`` (S1 tag+addr_low or S2 tag)."""
    s1_l = level if s1_level is None else s1_level
    s2_l = s1_l if s2_level is None else s2_level
    s1_nn = n if s1_n is None else s1_n
    s2_nn = (n if mode == 2 else 0) if s2_n is None else s2_n
    if mode == 2:
        return ReplyResponse(
            s2xlate=2,
            s1_entry_tag=0,
            s1_entry_asid=asid,
            s1_entry_vmid=vmid,
            s1_entry_n=s1_nn,
            s1_entry_perm_g=perm_g,
            s1_entry_level=s1_l,
            s1_addr_low=0,
            s1_valididx=valididx,
            s2_entry_tag=word & MASK38,
            s2_entry_vmid=s2_vmid,
            s2_entry_n=s2_nn,
            s2_entry_level=s2_l,
        )
    return ReplyResponse(
        s2xlate=mode,
        s1_entry_tag=(word >> 3) & MASK35,
        s1_entry_asid=asid,
        s1_entry_vmid=vmid,
        s1_entry_n=s1_nn,
        s1_entry_perm_g=perm_g,
        s1_entry_level=s1_l,
        s1_addr_low=word & 0x7,
        s1_valididx=valididx,
        s2_entry_tag=word & MASK38,
        s2_entry_vmid=s2_vmid,
        s2_entry_n=s2_nn,
        s2_entry_level=s2_l,
    )


def _expected_input_map(
    *,
    lookup: LookupRequest | None,
    reply: ReplyResponse | None,
    context: Context | None,
    ready: int,
    flush: int,
    lookup_valid: bool = True,
    reply_valid: bool = True,
    reset: int = 0,
) -> dict[str, int]:
    ctx = context if context is not None else Context(
        satp_asid=0, vsatp_asid=0, hgatp_vmid=0
    )
    expected = {
        "io_csr_satp_asid": ctx.satp_asid,
        "io_csr_vsatp_asid": ctx.vsatp_asid,
        "io_csr_hgatp_vmid": ctx.hgatp_vmid,
        "io_tlb_req_0_valid": (
            int(bool(lookup_valid)) if lookup is not None else 0
        ),
        "io_tlb_req_0_bits_vpn": lookup.vpn if lookup is not None else 0,
        "io_tlb_req_0_bits_s2xlate": (
            lookup.s2xlate if lookup is not None else 0
        ),
        "io_tlb_req_0_bits_getGpa": (
            lookup.get_gpa if lookup is not None else 0
        ),
        "io_ptw_req_0_ready": ready,
        "io_flush": flush,
        "reset": reset,
    }
    if reply is None:
        expected.update(
            {
                "io_ptw_resp_valid": 0,
                "io_ptw_resp_bits_s2xlate": 0,
                "io_ptw_resp_bits_s1_entry_tag": 0,
                "io_ptw_resp_bits_s1_entry_asid": 0,
                "io_ptw_resp_bits_s1_entry_vmid": 0,
                "io_ptw_resp_bits_s1_entry_n": 0,
                "io_ptw_resp_bits_s1_entry_perm_g": 0,
                "io_ptw_resp_bits_s1_entry_level": 0,
                "io_ptw_resp_bits_s1_addr_low": 0,
                "io_ptw_resp_bits_s2_entry_tag": 0,
                "io_ptw_resp_bits_s2_entry_vmid": 0,
                "io_ptw_resp_bits_s2_entry_n": 0,
                "io_ptw_resp_bits_s2_entry_level": 0,
            }
        )
        for index in range(8):
            expected[f"io_ptw_resp_bits_s1_valididx_{index}"] = 0
    else:
        expected.update(
            {
                "io_ptw_resp_valid": int(bool(reply_valid)),
                "io_ptw_resp_bits_s2xlate": reply.s2xlate,
                "io_ptw_resp_bits_s1_entry_tag": reply.s1_entry_tag,
                "io_ptw_resp_bits_s1_entry_asid": reply.s1_entry_asid,
                "io_ptw_resp_bits_s1_entry_vmid": reply.s1_entry_vmid,
                "io_ptw_resp_bits_s1_entry_n": reply.s1_entry_n,
                "io_ptw_resp_bits_s1_entry_perm_g": reply.s1_entry_perm_g,
                "io_ptw_resp_bits_s1_entry_level": reply.s1_entry_level,
                "io_ptw_resp_bits_s1_addr_low": reply.s1_addr_low,
                "io_ptw_resp_bits_s2_entry_tag": reply.s2_entry_tag,
                "io_ptw_resp_bits_s2_entry_vmid": reply.s2_entry_vmid,
                "io_ptw_resp_bits_s2_entry_n": reply.s2_entry_n,
                "io_ptw_resp_bits_s2_entry_level": reply.s2_entry_level,
            }
        )
        for index in range(8):
            expected[f"io_ptw_resp_bits_s1_valididx_{index}"] = (
                reply.valididx_bit(index)
            )
    return expected


@pytest.mark.scenario("S-ENTRY-INPUT")
async def test_scenario_entry_input_known_and_stable(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-ENTRY-INPUT (CK-INPUT: M-INPUT-KNOWN)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    ctx_a = Context(satp_asid=0x0102, vsatp_asid=0x0304, hgatp_vmid=0x0506)
    ctx_b = Context(satp_asid=0x1112, vsatp_asid=0x1314, hgatp_vmid=0x1516)
    ctx_c = Context(satp_asid=0x2122, vsatp_asid=0x2324, hgatp_vmid=0x2526)
    req_a = _req(0x8000_0000, 0, 1)
    req_b = _req(0x8800_0000, 1, 0)
    req_c = _req(0x9000_0000, 2, 1)
    rep_a = _reply(0, 0x8000_0000, level=3, asid=0x0102)
    rep_b = _reply(1, 0x8800_0000, level=3, asid=0x1314)
    cycles = [
        dict(lookup=req_a, reply=rep_a, context=ctx_a, ready=0, flush=0,
             lookup_valid=True, reply_valid=True),
        dict(lookup=req_b, reply=rep_b, context=ctx_b, ready=1, flush=0,
             lookup_valid=True, reply_valid=False),
        dict(lookup=req_c, reply=rep_a, context=ctx_c, ready=1, flush=1,
             lookup_valid=False, reply_valid=True),
        dict(lookup=req_a, reply=rep_b, context=ctx_a, ready=0, flush=1,
             lookup_valid=True, reply_valid=True),
        dict(lookup=req_c, reply=rep_b, context=ctx_c, ready=1, flush=0,
             lookup_valid=True, reply_valid=True),
        dict(lookup=req_a, reply=rep_a, context=ctx_a, ready=1, flush=1,
             lookup_valid=True, reply_valid=True),
        dict(lookup=req_b, reply=rep_a, context=ctx_b, ready=1, flush=1,
             lookup_valid=True, reply_valid=False),
    ]
    for args in cycles:
        expected = _expected_input_map(
            lookup=args["lookup"],
            reply=args["reply"],
            context=args["context"],
            ready=args["ready"],
            flush=args["flush"],
            lookup_valid=args["lookup_valid"],
            reply_valid=args["reply_valid"],
            reset=0,
        )
        first = await env.drive_preview_inputs(
            lookup=args["lookup"],
            reply=args["reply"],
            context=args["context"],
            ready=args["ready"],
            flush=args["flush"],
            lookup_valid=args["lookup_valid"],
            reply_valid=args["reply_valid"],
        )
        second = await env.sample_inputs()
        ut_check("M-INPUT-KNOWN", expected=expected, actual=first)
        ut_check("M-INPUT-KNOWN", expected=expected, actual=second)
        await env.step(
            lookup=args["lookup"],
            reply=args["reply"],
            context=args["context"],
            ready=args["ready"],
            flush=args["flush"],
            lookup_valid=args["lookup_valid"],
            reply_valid=args["reply_valid"],
        )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-ENTRY-COVER")
async def test_scenario_entry_cover_suppresses_allocation(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-ENTRY-COVER (CK-ALLOC: M-COVER-SUPPRESS, M-COVER-NO-REFILL)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    cand_vpn = 0x2_0000_0000
    cover_reply = _reply(0, cand_vpn, level=3)
    obs = await env.step(
        lookup=_req(cand_vpn, 0, 1), reply=cover_reply, ready=0
    )
    ut_check("M-COVER-NO-REFILL", expected=0, actual=obs.notice.refill)
    probe = await env.step(ready=1)
    ut_check("M-COVER-SUPPRESS", expected=0, actual=probe.walk.valid)

    await env.reset()
    old_vpn = 0x2_0000_0000
    cand_vpn = 0x2_0000_1000
    await env.step(lookup=_req(old_vpn, 0, 1), ready=0)
    obs = await env.step(
        lookup=_req(cand_vpn, 0, 0),
        reply=_reply(0, old_vpn, level=3),
        ready=0,
    )
    ut_check("M-COVER-NO-REFILL", expected=1, actual=obs.notice.refill)
    probe = await env.step(ready=1)
    ut_check("M-COVER-SUPPRESS", expected=0, actual=probe.walk.valid)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-ENTRY-INVALID")
async def test_scenario_entry_invalid_lookup_not_written(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-ENTRY-INVALID (CK-ALLOC: M-INVALID-LOOKUP-NO-ALLOC)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    a_vpn = 0x8000_0000
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    x_vpn = 0x3F_0000_0000
    obs = await env.step(
        lookup=_req(x_vpn, 1, 0), lookup_valid=False, ready=1
    )
    ut_check(
        "M-INVALID-LOOKUP-NO-ALLOC",
        expected=(1, a_vpn, 0),
        actual=(obs.walk.valid, obs.walk.vpn, obs.walk.s2xlate),
    )
    probe = await env.step(ready=1)
    ut_check("M-INVALID-LOOKUP-NO-ALLOC", expected=0, actual=probe.walk.valid)
    hit = await env.step(reply=_reply(0, a_vpn, level=3), ready=0)
    ut_check("M-INVALID-LOOKUP-NO-ALLOC", expected=1, actual=hit.notice.refill)
    final_probe = await env.step(ready=1)
    ut_check(
        "M-INVALID-LOOKUP-NO-ALLOC",
        expected=0,
        actual=final_probe.walk.valid,
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-ENTRY-CONTEXT")
async def test_scenario_entry_realtime_context_not_in_key(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-ENTRY-CONTEXT (CK-ALLOC: M-CONTEXT-ONLY-OVERWRITE)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    ctx1 = Context(satp_asid=0x0011, vsatp_asid=0x0022, hgatp_vmid=0x0003)
    ctx2 = Context(satp_asid=0x0044, vsatp_asid=0x0055, hgatp_vmid=0x0006)
    ctx3 = Context(satp_asid=0x0077, vsatp_asid=0x0088, hgatp_vmid=0x0009)
    k1_vpn = 0x8000_0000
    k2_vpn = 0x8800_0000
    await env.step(lookup=_req(k1_vpn, 0, 1), context=ctx1, ready=0)
    await env.step(lookup=_req(k1_vpn, 0, 0), context=ctx2, ready=0)
    await env.step(lookup=_req(k2_vpn, 1, 0), context=ctx3, ready=0)
    emitted = []
    for _ in range(2):
        obs = await env.step(ready=1)
        if obs.handshake:
            emitted.append((obs.walk.vpn, obs.walk.s2xlate))
    ut_check(
        "M-CONTEXT-ONLY-OVERWRITE",
        expected=[(k1_vpn, 0), (k2_vpn, 1)],
        actual=emitted,
    )
    probe = await env.step(ready=1)
    ut_check("M-CONTEXT-ONLY-OVERWRITE", expected=0, actual=probe.walk.valid)

    await env.reset()
    cand_vpn = 0x1_2345_6780
    cand = _req(cand_vpn, 1, 0)
    reply = _reply(1, cand_vpn, level=3, vmid=0, asid=0, perm_g=0)
    match_ctx = Context(satp_asid=0, vsatp_asid=0, hgatp_vmid=0)
    obs_match = await env.step(
        lookup=cand, reply=reply, context=match_ctx, ready=0
    )
    ut_check(
        "M-CONTEXT-ONLY-OVERWRITE",
        expected=0,
        actual=obs_match.notice.refill,
    )
    probe_match = await env.step(ready=1, context=match_ctx)
    ut_check(
        "M-CONTEXT-ONLY-OVERWRITE",
        expected=0,
        actual=probe_match.walk.valid,
    )

    await env.reset()
    mismatch_ctx = Context(satp_asid=0, vsatp_asid=0, hgatp_vmid=1)
    obs_mis = await env.step(
        lookup=cand, reply=reply, context=mismatch_ctx, ready=0
    )
    ut_check(
        "M-CONTEXT-ONLY-OVERWRITE",
        expected=0,
        actual=obs_mis.notice.refill,
    )
    probe_mis = await env.step(ready=1, context=mismatch_ctx)
    ut_check(
        "M-CONTEXT-ONLY-OVERWRITE",
        expected=(1, cand_vpn, 1),
        actual=(probe_mis.walk.valid, probe_mis.walk.vpn, probe_mis.walk.s2xlate),
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-SEND-PRIORITY")
async def test_scenario_send_priority_lowest_and_retain(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-SEND-PRIORITY (CK-SEND: M-SEND-VALID-EQUIV/LOWEST/ONCE/SENT-RETAIN)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    keys = [(i + 1) << 27 for i in range(8)]
    for index, vpn in enumerate(keys):
        await env.step(lookup=_req(vpn, 0, index & 1), ready=0)
    for index in (1, 2, 4, 5, 6):
        await env.step(reply=_reply(0, keys[index], level=3), ready=0)

    obs = await env.step(ready=0)
    ut_check("M-SEND-VALID-EQUIV", expected=1, actual=obs.walk.valid)
    ut_check(
        "M-SEND-LOWEST",
        expected=(keys[0], 0),
        actual=(obs.walk.vpn, obs.walk.s2xlate),
    )
    ut_check("M-SEND-ONCE", expected=0, actual=obs.handshake)

    for index in (0, 3):
        obs = await env.step(ready=1)
        ut_check("M-SEND-VALID-EQUIV", expected=1, actual=obs.walk.valid)
        ut_check(
            "M-SEND-LOWEST",
            expected=(keys[index], 0),
            actual=(obs.walk.vpn, obs.walk.s2xlate),
        )
        ut_check("M-SEND-ONCE", expected=1, actual=obs.handshake)

    obs = await env.step(ready=0)
    ut_check("M-SEND-VALID-EQUIV", expected=1, actual=obs.walk.valid)
    ut_check(
        "M-SEND-LOWEST",
        expected=(keys[7], 0),
        actual=(obs.walk.vpn, obs.walk.s2xlate),
    )
    ut_check("M-SEND-ONCE", expected=0, actual=obs.handshake)
    obs = await env.step(ready=1)
    ut_check(
        "M-SEND-LOWEST",
        expected=(keys[7], 0),
        actual=(obs.walk.vpn, obs.walk.s2xlate),
    )
    ut_check("M-SEND-ONCE", expected=1, actual=obs.handshake)
    obs = await env.step(ready=1)
    ut_check("M-SEND-VALID-EQUIV", expected=0, actual=obs.walk.valid)

    ticket = await env.offer_lookup(_req(keys[0], 0, 0), ready=0)
    assert ticket.outcome == "duplicate"
    probe = await env.step(ready=1)
    ut_check("M-SEND-SENT-RETAIN", expected=0, actual=probe.walk.valid)
    hit = await env.step(reply=_reply(0, keys[0], level=3), ready=0)
    ut_check(
        "M-SEND-SENT-RETAIN",
        expected=(1, 0),
        actual=(hit.notice.refill, hit.notice.get_gpa),
    )
    probe_hit = await env.step(reply=_reply(0, keys[0], level=3), ready=0)
    ut_check(
        "M-SEND-SENT-RETAIN",
        expected=0,
        actual=probe_hit.notice.refill,
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-SEND-NO-BYPASS")
async def test_scenario_send_no_combinational_bypass(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-SEND-NO-BYPASS (CK-SEND: M-SEND-NO-BYPASS)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    req = _req(0x3_0000_0000, 2, 1)
    obs = await env.step(lookup=req, ready=1)
    ut_check("M-SEND-NO-BYPASS", expected=0, actual=obs.walk.valid)
    obs2 = await env.step(ready=1)
    ut_check(
        "M-SEND-NO-BYPASS",
        expected=(1, req.vpn, req.s2xlate),
        actual=(obs2.walk.valid, obs2.walk.vpn, obs2.walk.s2xlate),
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-SEND-CSR")
async def test_scenario_send_csr_does_not_rewrite_payload(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-SEND-CSR (CK-SEND: M-SEND-CSR-STABLE)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    req = _req(0x8000_0000, 1, 0)
    await env.step(lookup=req, ready=0)
    ctx1 = Context(satp_asid=0x1111, vsatp_asid=0x2222, hgatp_vmid=0x3333)
    obs = await env.step(ready=0, context=ctx1)
    ut_check(
        "M-SEND-CSR-STABLE",
        expected=(1, req.vpn, req.s2xlate),
        actual=(obs.walk.valid, obs.walk.vpn, obs.walk.s2xlate),
    )
    ctx2 = Context(satp_asid=0x4444, vsatp_asid=0x5555, hgatp_vmid=0x6666)
    obs2 = await env.step(ready=1, context=ctx2)
    ut_check(
        "M-SEND-CSR-STABLE",
        expected=(1, req.vpn, req.s2xlate),
        actual=(obs2.walk.valid, obs2.walk.vpn, obs2.walk.s2xlate),
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-SEND-COMPETE")
async def test_scenario_send_same_cycle_hit_or_flush(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-SEND-COMPETE (CK-SEND: M-SEND-SAME-CYCLE-HIT)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    a_vpn = 0x8000_0000
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    hit_obs = await env.step(reply=_reply(0, a_vpn, level=3), ready=1)
    ut_check(
        "M-SEND-SAME-CYCLE-HIT",
        expected=(1, a_vpn, 0, 1, 1),
        actual=(
            hit_obs.walk.valid,
            hit_obs.walk.vpn,
            hit_obs.walk.s2xlate,
            hit_obs.handshake,
            hit_obs.notice.refill,
        ),
    )
    probe = await env.step(ready=1)
    ut_check("M-SEND-SAME-CYCLE-HIT", expected=0, actual=probe.walk.valid)
    probe_reply = await env.step(
        reply=_reply(0, a_vpn, level=3), ready=0
    )
    ut_check(
        "M-SEND-SAME-CYCLE-HIT",
        expected=0,
        actual=probe_reply.notice.refill,
    )

    await env.reset()
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    flush_obs = await env.step(flush=1, ready=1)
    ut_check(
        "M-SEND-SAME-CYCLE-HIT",
        expected=(1, a_vpn, 0, 1),
        actual=(
            flush_obs.walk.valid,
            flush_obs.walk.vpn,
            flush_obs.walk.s2xlate,
            flush_obs.handshake,
        ),
    )
    probe2 = await env.step(ready=1)
    ut_check("M-SEND-SAME-CYCLE-HIT", expected=0, actual=probe2.walk.valid)
    probe2_reply = await env.step(
        reply=_reply(0, a_vpn, level=3), ready=0
    )
    ut_check(
        "M-SEND-SAME-CYCLE-HIT",
        expected=0,
        actual=probe2_reply.notice.refill,
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-WAIT-EMPTY")
async def test_scenario_wait_empty_valid_low(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-WAIT-EMPTY (CK-WAIT: M-WAIT-EMPTY-VALID)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    for _ in range(4):
        obs = await env.step(ready=1)
        ut_check(
            "M-WAIT-EMPTY-VALID",
            expected=(0, 0),
            actual=(obs.walk.valid, obs.handshake),
        )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-WAIT-HOLD")
async def test_scenario_wait_hold_backpressure_payload(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-WAIT-HOLD (CK-WAIT: M-WAIT-HOLD-PAYLOAD)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    a_vpn = 0x8000_0000
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    for _ in range(3):
        obs = await env.step(ready=0)
        ut_check(
            "M-WAIT-HOLD-PAYLOAD",
            expected=(1, a_vpn, 0, 0),
            actual=(
                obs.walk.valid,
                obs.walk.vpn,
                obs.walk.s2xlate,
                obs.handshake,
            ),
        )
    obs = await env.step(ready=1)
    ut_check(
        "M-WAIT-HOLD-PAYLOAD",
        expected=(1, a_vpn, 0, 1),
        actual=(
            obs.walk.valid,
            obs.walk.vpn,
            obs.walk.s2xlate,
            obs.handshake,
        ),
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-WAIT-RESELECT")
async def test_scenario_wait_reselect_lower_slot(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-WAIT-RESELECT (CK-WAIT: M-WAIT-RESELECT-LOW)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    keys = [(i + 1) << 27 for i in range(8)]
    for vpn in keys:
        await env.step(lookup=_req(vpn, 0, 0), ready=0)
    await env.step(ready=1)
    for index in (1, 2, 3, 4, 6, 7):
        await env.step(reply=_reply(0, keys[index], level=3), ready=0)
    obs = await env.step(ready=0)
    ut_check(
        "M-WAIT-RESELECT-LOW",
        expected=(1, keys[5], 0),
        actual=(obs.walk.valid, obs.walk.vpn, obs.walk.s2xlate),
    )
    new_vpn = 0x3F_0000_0000
    await env.step(lookup=_req(new_vpn, 0, 1), ready=0)
    obs2 = await env.step(ready=0)
    ut_check(
        "M-WAIT-RESELECT-LOW",
        expected=(1, new_vpn, 0),
        actual=(obs2.walk.valid, obs2.walk.vpn, obs2.walk.s2xlate),
    )
    obs3 = await env.step(ready=1)
    ut_check(
        "M-WAIT-RESELECT-LOW",
        expected=(1, new_vpn, 0, 1),
        actual=(
            obs3.walk.valid,
            obs3.walk.vpn,
            obs3.walk.s2xlate,
            obs3.handshake,
        ),
    )
    obs4 = await env.step(ready=1)
    ut_check(
        "M-WAIT-RESELECT-LOW",
        expected=(1, keys[5], 0, 1),
        actual=(
            obs4.walk.valid,
            obs4.walk.vpn,
            obs4.walk.s2xlate,
            obs4.handshake,
        ),
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-WAIT-PRIORITY")
async def test_scenario_wait_fixed_priority_no_lock(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-WAIT-PRIORITY (CK-WAIT: M-WAIT-NO-LOCK)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    keys = [(i + 1) << 27 for i in range(8)]
    for vpn in keys:
        await env.step(lookup=_req(vpn, 0, 0), ready=0)
    for index in range(1, 7):
        await env.step(reply=_reply(0, keys[index], level=3), ready=0)

    def _check(obs, expected):
        ut_check(
            "M-WAIT-NO-LOCK",
            expected=expected,
            actual=(obs.walk.valid, obs.walk.vpn, obs.walk.s2xlate),
        )

    _check(await env.step(ready=0), (1, keys[0], 0))
    _check(await env.step(ready=0), (1, keys[0], 0))
    _check(await env.step(ready=1), (1, keys[0], 0))
    _check(await env.step(ready=0), (1, keys[7], 0))

    n1 = _req(0x3F_0000_0000, 0, 1)
    _check(await env.step(lookup=n1, ready=0), (1, keys[7], 0))
    _check(await env.step(ready=0), (1, n1.vpn, 0))
    _check(await env.step(ready=1), (1, n1.vpn, 0))

    n2 = _req(0x3F_1000_0000, 0, 0)
    _check(await env.step(lookup=n2, ready=0), (1, keys[7], 0))
    _check(await env.step(ready=0), (1, n2.vpn, 0))
    _check(await env.step(ready=1), (1, n2.vpn, 0))

    _check(await env.step(ready=0), (1, keys[7], 0))
    _check(await env.step(ready=1), (1, keys[7], 0))
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-MODE-CONTEXT")
async def test_scenario_hit_mode_context_four_modes(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-MODE-CONTEXT (CK-HIT: M-HIT-MODE0/1/2/3)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    vpn0 = 0x8000_0000
    ctx0 = Context(satp_asid=0x1234, vsatp_asid=0x5678, hgatp_vmid=0x9ABC)
    await env.step(lookup=_req(vpn0, 0, 1), ready=0)
    obs = await env.step(
        reply=_reply(0, vpn0, level=3, asid=0x1234, perm_g=0),
        context=ctx0,
        ready=0,
    )
    ut_check("M-HIT-MODE0", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn0, 0, 1), ready=0)
    obs = await env.step(
        reply=_reply(0, vpn0, level=3, asid=0x9999, perm_g=0),
        context=ctx0,
        ready=0,
    )
    ut_check("M-HIT-MODE0", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(0, vpn0, level=3, asid=0x1234, perm_g=0),
        context=ctx0,
        ready=0,
    )
    ut_check("M-HIT-MODE0", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn0, 0, 1), ready=0)
    obs = await env.step(
        reply=_reply(0, vpn0, level=3, asid=0x9999, perm_g=1),
        context=ctx0,
        ready=0,
    )
    ut_check("M-HIT-MODE0", expected=1, actual=obs.notice.refill)

    vpn1 = 0x8800_0000
    ctx1 = Context(satp_asid=0, vsatp_asid=0x1111, hgatp_vmid=0x0002)
    await env.step(lookup=_req(vpn1, 1, 0), ready=0)
    obs = await env.step(
        reply=_reply(1, vpn1, level=3, vmid=0x0002, asid=0x1111),
        context=ctx1,
        ready=0,
    )
    ut_check("M-HIT-MODE1", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn1, 1, 0), ready=0)
    obs = await env.step(
        reply=_reply(1, vpn1, level=3, vmid=0x0002, asid=0x2222),
        context=ctx1,
        ready=0,
    )
    ut_check("M-HIT-MODE1", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(1, vpn1, level=3, vmid=0x0002, asid=0x1111),
        context=ctx1,
        ready=0,
    )
    ut_check("M-HIT-MODE1", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn1, 1, 0), ready=0)
    obs = await env.step(
        reply=_reply(1, vpn1, level=3, vmid=0x0003, asid=0x1111),
        context=ctx1,
        ready=0,
    )
    ut_check("M-HIT-MODE1", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(
            1, vpn1, level=3, vmid=0x0003, asid=0x2222, perm_g=1
        ),
        context=ctx1,
        ready=0,
    )
    ut_check("M-HIT-MODE1", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(
            1, vpn1, level=3, vmid=0x0002, asid=0x2222, perm_g=1
        ),
        context=ctx1,
        ready=0,
    )
    ut_check("M-HIT-MODE1", expected=1, actual=obs.notice.refill)

    vpn2 = 0x9000_0000
    ctx2 = Context(satp_asid=0x1111, vsatp_asid=0x2222, hgatp_vmid=0x0004)
    await env.step(lookup=_req(vpn2, 2, 0), ready=0)
    obs = await env.step(
        reply=_reply(
            2, vpn2, level=3, s2_vmid=0x0004,
            asid=0x9999, vmid=0x3FFF, perm_g=0,
        ),
        context=ctx2,
        ready=0,
    )
    ut_check("M-HIT-MODE2", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn2, 2, 0), ready=0)
    obs = await env.step(
        reply=_reply(2, vpn2, level=3, s2_vmid=0x0005),
        context=ctx2,
        ready=0,
    )
    ut_check("M-HIT-MODE2", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(
            2, vpn2, level=3, s2_vmid=0x0004,
            asid=0x9999, vmid=0x3FFF,
        ),
        context=ctx2,
        ready=0,
    )
    ut_check("M-HIT-MODE2", expected=1, actual=obs.notice.refill)

    vpn3 = 0x9800_0000
    ctx3 = Context(satp_asid=0, vsatp_asid=0x3333, hgatp_vmid=0x0006)
    await env.step(lookup=_req(vpn3, 3, 0), ready=0)
    obs = await env.step(
        reply=_reply(3, vpn3, level=3, vmid=0x0006, asid=0x3333),
        context=ctx3,
        ready=0,
    )
    ut_check("M-HIT-MODE3", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn3, 3, 0), ready=0)
    obs = await env.step(
        reply=_reply(3, vpn3, level=3, vmid=0x0007, asid=0x3333),
        context=ctx3,
        ready=0,
    )
    ut_check("M-HIT-MODE3", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(3, vpn3, level=3, vmid=0x0006, asid=0x4444),
        context=ctx3,
        ready=0,
    )
    ut_check("M-HIT-MODE3", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(
            3, vpn3, level=3, vmid=0x0006, asid=0x4444, perm_g=1
        ),
        context=ctx3,
        ready=0,
    )
    ut_check("M-HIT-MODE3", expected=1, actual=obs.notice.refill)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-VMID-WIDTH")
async def test_scenario_hit_vmid_full_width_padding(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-VMID-WIDTH (CK-HIT: M-HIT-VMID-PAD)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    vpn = 0x8000_0000
    ctx_high = Context(satp_asid=0, vsatp_asid=0, hgatp_vmid=0xC123)
    ctx_low = Context(satp_asid=0, vsatp_asid=0, hgatp_vmid=0x0123)
    for mode in (1, 2, 3):
        await env.step(lookup=_req(vpn, mode, 0), ready=0)
        if mode == 2:
            miss_reply = _reply(2, vpn, level=3, s2_vmid=0x0123)
            hit_reply = _reply(2, vpn, level=3, s2_vmid=0x0123)
        else:
            miss_reply = _reply(mode, vpn, level=3, vmid=0x0123)
            hit_reply = _reply(mode, vpn, level=3, vmid=0x0123)
        obs = await env.step(reply=miss_reply, context=ctx_high, ready=0)
        ut_check("M-HIT-VMID-PAD", expected=0, actual=obs.notice.refill)
        obs = await env.step(reply=hit_reply, context=ctx_low, ready=0)
        ut_check("M-HIT-VMID-PAD", expected=1, actual=obs.notice.refill)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-CSR-REALTIME")
async def test_scenario_hit_realtime_csr_and_global_vmid(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-CSR-REALTIME (CK-HIT: M-HIT-CSR-REALTIME, M-HIT-GLOBAL-NO-BYPASS)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    vpn = 0x8000_0000
    ctx_match = Context(satp_asid=0, vsatp_asid=0x0020, hgatp_vmid=0x0010)
    ctx_mismatch = Context(satp_asid=0, vsatp_asid=0x0020, hgatp_vmid=0x0011)
    reply = _reply(1, vpn, level=3, vmid=0x0010, asid=0x0020)
    await env.step(lookup=_req(vpn, 1, 0), ready=0)
    obs = await env.step(reply=reply, context=ctx_match, ready=0)
    ut_check("M-HIT-CSR-REALTIME", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn, 1, 0), ready=0)
    obs = await env.step(reply=reply, context=ctx_mismatch, ready=0)
    ut_check("M-HIT-CSR-REALTIME", expected=0, actual=obs.notice.refill)
    obs = await env.step(reply=reply, context=ctx_match, ready=0)
    ut_check("M-HIT-CSR-REALTIME", expected=1, actual=obs.notice.refill)

    global_reply = _reply(
        1, vpn, level=3, vmid=0x0010, asid=0x9999, perm_g=1
    )
    await env.step(lookup=_req(vpn, 1, 0), ready=0)
    obs = await env.step(reply=global_reply, context=ctx_mismatch, ready=0)
    ut_check("M-HIT-GLOBAL-NO-BYPASS", expected=0, actual=obs.notice.refill)
    obs = await env.step(reply=global_reply, context=ctx_match, ready=0)
    ut_check("M-HIT-GLOBAL-NO-BYPASS", expected=1, actual=obs.notice.refill)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-LEVEL-MASK")
async def test_scenario_hit_level_masks_l3_l2_l1(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-LEVEL-MASK (CK-HIT: M-HIT-LEVEL-L321)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    vpn = 0x2_5A5A_5A5A
    for level in (3, 2, 1):
        await env.step(lookup=_req(vpn, 0, 1), ready=0)
        obs = await env.step(reply=_reply(0, vpn, level=level), ready=0)
        ut_check("M-HIT-LEVEL-L321", expected=1, actual=obs.notice.refill)
        await env.step(lookup=_req(vpn, 0, 1), ready=0)
        obs = await env.step(
            reply=_reply(0, vpn ^ 0x1, level=level), ready=0
        )
        ut_check("M-HIT-LEVEL-L321", expected=1, actual=obs.notice.refill)
        await env.step(lookup=_req(vpn, 0, 1), ready=0)
        obs = await env.step(
            reply=_reply(0, vpn ^ (1 << 27), level=level), ready=0
        )
        ut_check("M-HIT-LEVEL-L321", expected=0, actual=obs.notice.refill)
        obs = await env.step(reply=_reply(0, vpn, level=level), ready=0)
        ut_check("M-HIT-LEVEL-L321", expected=1, actual=obs.notice.refill)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-L0-INDEX")
async def test_scenario_hit_l0_n1_and_index_bitmap(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-L0-INDEX (CK-HIT: M-HIT-L0-N1/N0-MODE0/N0-OTHER/INDEX-IGNORE)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    vpn_n1 = 0x2_5A5A_5A50
    await env.step(lookup=_req(vpn_n1, 0, 1), ready=0)
    obs = await env.step(
        reply=_reply(0, vpn_n1 ^ 0xF, level=0, n=1), ready=0
    )
    ut_check("M-HIT-L0-N1", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn_n1, 0, 1), ready=0)
    obs = await env.step(
        reply=_reply(0, vpn_n1 ^ 0x10, level=0, n=1), ready=0
    )
    ut_check("M-HIT-L0-N1", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(0, vpn_n1, level=0, n=1), ready=0
    )
    ut_check("M-HIT-L0-N1", expected=1, actual=obs.notice.refill)

    vpn_idx = 0x2_5A5A_5A05
    await env.step(lookup=_req(vpn_idx, 0, 1), ready=0)
    obs = await env.step(
        reply=_reply(0, vpn_idx ^ 0x7, level=0, n=0, valididx=1 << 5),
        ready=0,
    )
    ut_check("M-HIT-L0-N0-MODE0", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn_idx, 0, 1), ready=0)
    obs = await env.step(
        reply=_reply(0, vpn_idx, level=0, n=0, valididx=0), ready=0
    )
    ut_check("M-HIT-L0-N0-MODE0", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(0, vpn_idx, level=0, n=0, valididx=1 << 5),
        ready=0,
    )
    ut_check("M-HIT-L0-N0-MODE0", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn_idx, 0, 1), ready=0)
    obs = await env.step(
        reply=_reply(
            0, vpn_idx ^ (1 << 3), level=0, n=0, valididx=1 << 5
        ),
        ready=0,
    )
    ut_check("M-HIT-L0-N0-MODE0", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(0, vpn_idx, level=0, n=0, valididx=1 << 5),
        ready=0,
    )
    ut_check("M-HIT-L0-N0-MODE0", expected=1, actual=obs.notice.refill)

    await env.step(lookup=_req(vpn_idx, 2, 0), ready=0)
    obs = await env.step(
        reply=_reply(2, vpn_idx, level=0, n=0, s2_vmid=0, valididx=0),
        ready=0,
    )
    ut_check("M-HIT-L0-N0-OTHER", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn_idx, 2, 0), ready=0)
    obs = await env.step(
        reply=_reply(
            2, vpn_idx ^ 0x1, level=0, n=0, s2_vmid=0, valididx=0
        ),
        ready=0,
    )
    ut_check("M-HIT-L0-N0-OTHER", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(2, vpn_idx, level=0, n=0, s2_vmid=0, valididx=0),
        ready=0,
    )
    ut_check("M-HIT-L0-N0-OTHER", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn_idx, 1, 0), ready=0)
    obs = await env.step(
        reply=_reply(1, vpn_idx, level=0, n=0, valididx=0), ready=0
    )
    ut_check("M-HIT-L0-N0-OTHER", expected=1, actual=obs.notice.refill)

    await env.step(lookup=_req(vpn_idx, 0, 1), ready=0)
    obs = await env.step(
        reply=_reply(0, vpn_idx, level=3, n=0, valididx=0), ready=0
    )
    ut_check("M-HIT-INDEX-IGNORE", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn_idx, 0, 1), ready=0)
    obs = await env.step(
        reply=_reply(0, vpn_idx, level=0, n=1, valididx=0), ready=0
    )
    ut_check("M-HIT-INDEX-IGNORE", expected=1, actual=obs.notice.refill)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-MODE3-MERGE")
async def test_scenario_hit_mode3_level_n_merge(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-MODE3-MERGE (CK-HIT: M-HIT-MODE3-LN)."""
    env = uca_ptwfilter_entry_itlb_env
    base = 0x2_5A5A_5A55
    cases = [
        (3, 3, 0, 0, base, 1),
        (1, 2, 0, 0, base ^ (1 << 12), 0),
        (2, 1, 0, 0, base ^ (1 << 12), 0),
        (2, 2, 0, 0, base ^ (1 << 12), 1),
        (0, 0, 0, 0, base ^ 0x1, 0),
        (0, 0, 0, 0, base, 1),
        (0, 1, 1, 0, base ^ 0xF, 1),
        (0, 0, 1, 0, base ^ 0xF, 0),
        (1, 0, 0, 1, base ^ 0xF, 1),
        (0, 0, 0, 1, base ^ 0xF, 0),
        (0, 0, 1, 1, base ^ 0xF, 1),
        (1, 1, 0, 1, base, 1),
    ]
    for s1_l, s2_l, s1_n, s2_n, word, expected in cases:
        await env.reset()
        await env.step(lookup=_req(base, 3, 0), ready=0)
        obs = await env.step(
            reply=_reply(
                3, word,
                s1_level=s1_l, s2_level=s2_l,
                s1_n=s1_n, s2_n=s2_n,
            ),
            ready=0,
        )
        ut_check("M-HIT-MODE3-LN", expected=expected, actual=obs.notice.refill)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-RELEASE")
async def test_scenario_hit_release_all_and_keep_misses(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-RELEASE (CK-HIT: M-HIT-RELEASE-ALL, M-HIT-RELEASE-KEEP-MISS)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    a_vpn = 0x8000_0000
    c_vpn = 0x8000_1000
    b_vpn = 0x8800_0000
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    await env.step(lookup=_req(b_vpn, 0, 0), ready=0)
    await env.step(lookup=_req(c_vpn, 0, 1), ready=0)
    await env.step(ready=1)
    obs = await env.step(reply=_reply(0, a_vpn, level=3), ready=0)
    ut_check(
        "M-HIT-RELEASE-ALL",
        expected=(1, 1),
        actual=(obs.notice.refill, obs.notice.get_gpa),
    )
    probe = await env.step(ready=0)
    ut_check(
        "M-HIT-RELEASE-KEEP-MISS",
        expected=(1, b_vpn, 0),
        actual=(probe.walk.valid, probe.walk.vpn, probe.walk.s2xlate),
    )
    probe_reply = await env.step(
        reply=_reply(0, a_vpn, level=3), ready=0
    )
    ut_check(
        "M-HIT-RELEASE-ALL",
        expected=0,
        actual=probe_reply.notice.refill,
    )
    hit_b = await env.step(reply=_reply(0, b_vpn, level=3), ready=0)
    ut_check(
        "M-HIT-RELEASE-KEEP-MISS",
        expected=(1, 0),
        actual=(hit_b.notice.refill, hit_b.notice.get_gpa),
    )
    after = await env.step(ready=0)
    ut_check("M-HIT-RELEASE-KEEP-MISS", expected=0, actual=after.walk.valid)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-ZERO")
async def test_scenario_hit_zero_miss_refill_and_getgpa(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-ZERO (CK-HIT: M-HIT-ZERO-REFILL, M-HIT-ZERO-GETGPA-KNOWN)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    zero_reply = _reply(0, 0x0, level=3)
    obs = await env.step(reply=zero_reply, ready=0)
    ut_check("M-HIT-ZERO-REFILL", expected=0, actual=obs.notice.refill)
    assert obs.notice.get_gpa in (0, 1)

    vpn = 0x8000_0000
    await env.step(lookup=_req(vpn, 0, 1), ready=0)
    await env.step(reply=_reply(0, vpn, level=3), ready=0)
    obs = await env.step(reply=zero_reply, ready=0)
    ut_check("M-HIT-ZERO-REFILL", expected=0, actual=obs.notice.refill)
    ut_check("M-HIT-ZERO-GETGPA-KNOWN", expected=1, actual=obs.notice.get_gpa)

    await env.step(lookup=_req(vpn, 0, 0), ready=0)
    await env.step(reply=_reply(0, vpn, level=3), ready=0)
    obs = await env.step(reply=zero_reply, ready=0)
    ut_check("M-HIT-ZERO-REFILL", expected=0, actual=obs.notice.refill)
    ut_check("M-HIT-ZERO-GETGPA-KNOWN", expected=0, actual=obs.notice.get_gpa)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-INVALID")
async def test_scenario_hit_invalid_reply_no_effect(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-INVALID (CK-HIT: M-HIT-INVALID-NOTICE, M-HIT-INVALID-NOEFFECT)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    o_vpn = 0x8000_0000
    c_vpn = 0x8800_0000
    await env.step(lookup=_req(o_vpn, 0, 1), ready=0)
    invalid_reply = _reply(0, o_vpn, level=3)
    obs = await env.step(
        lookup=_req(c_vpn, 0, 0),
        reply=invalid_reply,
        reply_valid=False,
        ready=0,
    )
    ut_check(
        "M-HIT-INVALID-NOTICE",
        expected=(0, 0),
        actual=(obs.notice.refill, obs.notice.get_gpa),
    )
    survived = await env.step(ready=0)
    ut_check(
        "M-HIT-INVALID-NOEFFECT",
        expected=(1, o_vpn, 0),
        actual=(
            survived.walk.valid,
            survived.walk.vpn,
            survived.walk.s2xlate,
        ),
    )
    w1 = await env.step(ready=1)
    ut_check(
        "M-HIT-INVALID-NOEFFECT",
        expected=(1, o_vpn, 0),
        actual=(w1.walk.valid, w1.walk.vpn, w1.walk.s2xlate),
    )
    w2 = await env.step(ready=1)
    ut_check(
        "M-HIT-INVALID-NOEFFECT",
        expected=(1, c_vpn, 0),
        actual=(w2.walk.valid, w2.walk.vpn, w2.walk.s2xlate),
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-CONSEC")
async def test_scenario_hit_consecutive_and_flush_notice(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-CONSEC (CK-HIT: M-HIT-CONSECUTIVE, M-HIT-FLUSH-NOTICE)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    a_vpn = 0x8000_0000
    b_vpn = 0x8800_0000
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    await env.step(lookup=_req(b_vpn, 0, 0), ready=0)
    obs1 = await env.step(reply=_reply(0, a_vpn, level=3), ready=0)
    ut_check(
        "M-HIT-CONSECUTIVE",
        expected=(1, 1),
        actual=(obs1.notice.refill, obs1.notice.get_gpa),
    )
    obs2 = await env.step(
        reply=_reply(0, 0xC000_0000, level=3), ready=0
    )
    ut_check(
        "M-HIT-CONSECUTIVE",
        expected=(0, 1),
        actual=(obs2.notice.refill, obs2.notice.get_gpa),
    )
    obs3 = await env.step(
        reply=_reply(0, b_vpn, level=3), flush=1, ready=0
    )
    ut_check(
        "M-HIT-FLUSH-NOTICE",
        expected=(1, 0),
        actual=(obs3.notice.refill, obs3.notice.get_gpa),
    )
    obs4 = await env.step(ready=0)
    ut_check("M-HIT-FLUSH-NOTICE", expected=0, actual=obs4.walk.valid)
    obs5 = await env.step(reply=_reply(0, b_vpn, level=3), ready=0)
    ut_check("M-HIT-FLUSH-NOTICE", expected=0, actual=obs5.notice.refill)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-REUSE")
async def test_scenario_hit_reuse_key_old_response_clears(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-REUSE (CK-HIT: M-HIT-REUSE-CLEAR)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    vpn = 0x8000_0000
    await env.step(lookup=_req(vpn, 0, 1), ready=0)
    first = await env.step(reply=_reply(0, vpn, level=3), ready=0)
    ut_check("M-HIT-REUSE-CLEAR", expected=1, actual=first.notice.refill)
    await env.step(lookup=_req(vpn, 0, 0), ready=0)
    late = await env.step(reply=_reply(0, vpn, level=3), ready=0)
    ut_check(
        "M-HIT-REUSE-CLEAR",
        expected=(1, 0),
        actual=(late.notice.refill, late.notice.get_gpa),
    )
    probe = await env.step(reply=_reply(0, vpn, level=3), ready=0)
    ut_check("M-HIT-REUSE-CLEAR", expected=0, actual=probe.notice.refill)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-CLEAR-RESET")
async def test_scenario_clear_async_reset_clears_valid_and_sent(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-CLEAR-RESET (CK-CLEAR: M-CLEAR-RESET-ASYNC, M-CLEAR-RESET-PRIORITY)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    a_vpn = 0x8000_0000
    b_vpn = 0x8800_0000
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    await env.step(lookup=_req(b_vpn, 0, 0), ready=0)
    await env.step(ready=1)
    await env.set_reset(1)
    peek = await env.peek()
    ut_check("M-CLEAR-RESET-ASYNC", expected=0, actual=peek.walk.valid)
    c_vpn = 0x9000_0000
    obs = await env.step(lookup=_req(c_vpn, 0, 1), ready=1)
    ut_check("M-CLEAR-RESET-PRIORITY", expected=0, actual=obs.walk.valid)
    await env.step(ready=1)
    await env.set_reset(0)
    d_vpn = 0x9800_0000
    alloc_obs = await env.step(lookup=_req(d_vpn, 1, 0), ready=1)
    ut_check(
        "M-CLEAR-RESET-PRIORITY",
        expected=0,
        actual=alloc_obs.walk.valid,
    )
    hand_obs = await env.step(ready=1)
    ut_check(
        "M-CLEAR-RESET-ASYNC",
        expected=(1, d_vpn, 1),
        actual=(
            hand_obs.walk.valid,
            hand_obs.walk.vpn,
            hand_obs.walk.s2xlate,
        ),
    )
    probe = await env.step(ready=1)
    ut_check("M-CLEAR-RESET-ASYNC", expected=0, actual=probe.walk.valid)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-CLEAR-FLUSH")
async def test_scenario_clear_sync_flush_and_precombinational(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-CLEAR-FLUSH (CK-CLEAR: M-CLEAR-FLUSH-SYNC/PRECOMB/NOTICE)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    a_vpn = 0x8000_0000
    b_vpn = 0x8800_0000
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    await env.step(lookup=_req(b_vpn, 0, 0), ready=0)
    await env.step(ready=1)
    for _ in range(2):
        obs = await env.step(ready=0, flush=0)
        ut_check(
            "M-CLEAR-FLUSH-SYNC",
            expected=(1, b_vpn, 0),
            actual=(obs.walk.valid, obs.walk.vpn, obs.walk.s2xlate),
        )
    pre = await env.step(
        reply=_reply(0, b_vpn, level=3), flush=1, ready=0
    )
    ut_check(
        "M-CLEAR-FLUSH-PRECOMB",
        expected=(1, b_vpn, 0, 1),
        actual=(
            pre.walk.valid,
            pre.walk.vpn,
            pre.walk.s2xlate,
            pre.notice.refill,
        ),
    )
    post_walk = await env.step(ready=0)
    post_reply = await env.step(reply=_reply(0, b_vpn, level=3), ready=0)
    ut_check(
        "M-CLEAR-FLUSH-NOTICE",
        expected=(0, 0),
        actual=(post_walk.walk.valid, post_reply.notice.refill),
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-CLEAR-COMPETE")
async def test_scenario_clear_flush_same_cycle_competition(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-CLEAR-COMPETE (CK-CLEAR: M-CLEAR-FLUSH-WRITE/HANDSHAKE/HIT)."""
    env = uca_ptwfilter_entry_itlb_env
    a_vpn = 0x8000_0000
    await env.reset()
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    n_vpn = 0x8800_0000
    await env.step(lookup=_req(n_vpn, 0, 0), flush=1, ready=0)
    probe = await env.step(ready=1)
    ut_check("M-CLEAR-FLUSH-WRITE", expected=0, actual=probe.walk.valid)

    await env.reset()
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    hs = await env.step(flush=1, ready=1)
    ut_check(
        "M-CLEAR-FLUSH-HANDSHAKE",
        expected=(1, a_vpn, 0, 1),
        actual=(
            hs.walk.valid,
            hs.walk.vpn,
            hs.walk.s2xlate,
            hs.handshake,
        ),
    )
    probe_hs = await env.step(ready=1)
    ut_check(
        "M-CLEAR-FLUSH-HANDSHAKE", expected=0, actual=probe_hs.walk.valid
    )

    await env.reset()
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    hit = await env.step(
        reply=_reply(0, a_vpn, level=3), flush=1, ready=0
    )
    ut_check(
        "M-CLEAR-FLUSH-HIT",
        expected=(1, 1),
        actual=(hit.notice.refill, hit.notice.get_gpa),
    )
    probe_hit = await env.step(ready=0)
    probe_hit_reply = await env.step(
        reply=_reply(0, a_vpn, level=3), ready=0
    )
    ut_check(
        "M-CLEAR-FLUSH-HIT",
        expected=(0, 0),
        actual=(probe_hit.walk.valid, probe_hit_reply.notice.refill),
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-CLEAR-REUSE")
async def test_scenario_clear_reuse_and_sent_history(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-CLEAR-REUSE (CK-CLEAR: M-CLEAR-REUSE-ALLOC, M-CLEAR-SENT-HISTORY)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    old_vpn = 0x8000_0000
    await env.step(lookup=_req(old_vpn, 0, 1), ready=0)
    await env.step(flush=1, ready=0)
    new_vpn = 0x8800_0000
    alloc = await env.step(lookup=_req(new_vpn, 0, 0), ready=1)
    ut_check("M-CLEAR-REUSE-ALLOC", expected=0, actual=alloc.walk.valid)
    hs = await env.step(ready=1)
    ut_check(
        "M-CLEAR-REUSE-ALLOC",
        expected=(1, new_vpn, 0, 1),
        actual=(hs.walk.valid, hs.walk.vpn, hs.walk.s2xlate, hs.handshake),
    )

    await env.reset()
    a_vpn = 0x9000_0000
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    await env.step(ready=1)
    await env.step(flush=1, ready=0)
    r_vpn = 0x9800_0000
    await env.step(lookup=_req(r_vpn, 0, 0), ready=0)
    re_hs = await env.step(ready=1)
    ut_check(
        "M-CLEAR-SENT-HISTORY",
        expected=(1, r_vpn, 0, 1),
        actual=(
            re_hs.walk.valid,
            re_hs.walk.vpn,
            re_hs.walk.s2xlate,
            re_hs.handshake,
        ),
    )
    probe = await env.step(ready=1)
    ut_check("M-CLEAR-SENT-HISTORY", expected=0, actual=probe.walk.valid)

    await env.reset()
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    await env.step(ready=1)
    await env.step(reply=_reply(0, a_vpn, level=3), ready=0)
    r2_vpn = 0x3F_0000_0000
    await env.step(lookup=_req(r2_vpn, 0, 0), ready=0)
    re2_hs = await env.step(ready=1)
    ut_check(
        "M-CLEAR-SENT-HISTORY",
        expected=(1, r2_vpn, 0, 1),
        actual=(
            re2_hs.walk.valid,
            re2_hs.walk.vpn,
            re2_hs.walk.s2xlate,
            re2_hs.handshake,
        ),
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-ENTRY-FULL")
async def test_scenario_entry_full_same_cycle_release(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-ENTRY-FULL (CK-ALLOC: M-FULL-SAME-CYCLE-RELEASE)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    vpns = [(i + 1) << 27 for i in range(8)]
    for index, vpn in enumerate(vpns):
        await env.step(lookup=_req(vpn, 0, index & 1), ready=0)
    new_vpn = 0x3F_0000_0000
    obs = await env.step(
        lookup=_req(new_vpn, 0, 0),
        reply=_reply(0, vpns[0], level=3),
        ready=0,
    )
    ut_check(
        "M-FULL-SAME-CYCLE-RELEASE",
        expected=1,
        actual=obs.notice.refill,
    )
    emitted = []
    for _ in range(8):
        out = await env.step(ready=1)
        if out.handshake:
            emitted.append((out.walk.vpn, out.walk.s2xlate))
    ut_check(
        "M-FULL-SAME-CYCLE-RELEASE",
        expected=[(vpn, 0) for vpn in vpns[1:]],
        actual=emitted,
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-SEND-PRIORITY")
async def test_scenario_send_mode3_handshake(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-SEND-PRIORITY (CK-SEND: M-SEND-VALID-EQUIV/LOWEST/ONCE, mode 3)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    vpn = 0x2_0000_0000
    req = _req(vpn, 3, 1)
    write = await env.step(lookup=req, ready=0)
    ut_check("M-SEND-VALID-EQUIV", expected=0, actual=write.walk.valid)
    hs = await env.step(ready=1)
    ut_check("M-SEND-VALID-EQUIV", expected=1, actual=hs.walk.valid)
    ut_check(
        "M-SEND-LOWEST",
        expected=(vpn, 3),
        actual=(hs.walk.vpn, hs.walk.s2xlate),
    )
    ut_check("M-SEND-ONCE", expected=1, actual=hs.handshake)
    probe = await env.step(ready=1)
    ut_check("M-SEND-VALID-EQUIV", expected=0, actual=probe.walk.valid)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-LEVEL-MASK")
async def test_scenario_hit_mode_level_and_range_n_cross(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-LEVEL-MASK (CK-HIT: M-HIT-LEVEL-L321 across mode/level and level/N)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    base = 0x2_5A5A_5A55
    ctx0 = Context(satp_asid=0, vsatp_asid=0, hgatp_vmid=0)
    for mode, level in ((1, 1), (1, 2), (2, 1), (2, 2)):
        await env.step(lookup=_req(base, mode, 1), ready=0)
        hit = await env.step(
            reply=_reply(mode, base, level=level, n=0, asid=0, vmid=0, s2_vmid=0),
            context=ctx0,
            ready=0,
        )
        ut_check("M-HIT-LEVEL-L321", expected=1, actual=hit.notice.refill)

        await env.step(lookup=_req(base, mode, 1), ready=0)
        miss_bit = 9 if level == 1 else 18
        miss = await env.step(
            reply=_reply(
                mode,
                base ^ (1 << miss_bit),
                level=level,
                n=0,
                asid=0,
                vmid=0,
                s2_vmid=0,
            ),
            context=ctx0,
            ready=0,
        )
        ut_check("M-HIT-LEVEL-L321", expected=0, actual=miss.notice.refill)
        release = await env.step(
            reply=_reply(mode, base, level=level, n=0, asid=0, vmid=0, s2_vmid=0),
            context=ctx0,
            ready=0,
        )
        ut_check("M-HIT-LEVEL-L321", expected=1, actual=release.notice.refill)

    for level, mask_bit in ((2, 18), (3, 27)):
        await env.step(lookup=_req(base, 0, 1), ready=0)
        hit = await env.step(
            reply=_reply(0, base, level=level, n=1, valididx=0), ready=0
        )
        ut_check("M-HIT-LEVEL-L321", expected=1, actual=hit.notice.refill)

        await env.step(lookup=_req(base, 0, 1), ready=0)
        miss = await env.step(
            reply=_reply(
                0, base ^ (1 << mask_bit), level=level, n=1, valididx=0
            ),
            ready=0,
        )
        ut_check("M-HIT-LEVEL-L321", expected=0, actual=miss.notice.refill)
        release = await env.step(
            reply=_reply(0, base, level=level, n=1, valididx=0), ready=0
        )
        ut_check("M-HIT-LEVEL-L321", expected=1, actual=release.notice.refill)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-CLEAR-REUSE")
async def test_scenario_clear_reuse_different_slot(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-CLEAR-REUSE (CK-CLEAR: M-CLEAR-REUSE-ALLOC) with a different cleared slot."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    a_vpn = 0x8000_0000
    b_vpn = 0x8800_0000
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    await env.step(lookup=_req(b_vpn, 0, 0), ready=0)
    await env.step(ready=1)
    hit = await env.step(reply=_reply(0, a_vpn, level=3), ready=0)
    assert hit.notice.refill == 1
    await env.step(flush=1, ready=0)
    new_vpn = 0x9000_0000
    alloc = await env.step(lookup=_req(new_vpn, 0, 0), ready=1)
    ut_check(
        "M-CLEAR-REUSE-ALLOC",
        expected=(0, 0),
        actual=(alloc.walk.valid, alloc.handshake),
    )
    hs = await env.step(ready=1)
    ut_check(
        "M-CLEAR-REUSE-ALLOC",
        expected=(1, new_vpn, 0, 1),
        actual=(hs.walk.valid, hs.walk.vpn, hs.walk.s2xlate, hs.handshake),
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-MODE3-MERGE")
async def test_scenario_hit_mode3_level_nonzero_and_n_boundary(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-MODE3-MERGE (CK-HIT: M-HIT-MODE3-LN nonzero level and N gates)."""
    env = uca_ptwfilter_entry_itlb_env
    base = 0x2_5A5A_5A55
    cases = [
        (0, 2, 1, 0, base ^ 0xF, 1),
        (0, 3, 1, 0, base ^ 0xF, 1),
        (0, 2, 0, 0, base ^ 0xF, 0),
        (2, 0, 0, 1, base ^ 0xF, 1),
        (3, 0, 0, 1, base ^ 0xF, 1),
        (0, 3, 1, 0, base ^ 0x10, 0),
        (0, 0, 1, 0, base ^ 0xF, 0),
    ]
    for s1_l, s2_l, s1_n, s2_n, word, expected in cases:
        await env.reset()
        await env.step(lookup=_req(base, 3, 0), ready=0)
        obs = await env.step(
            reply=_reply(
                3,
                word,
                s1_level=s1_l,
                s2_level=s2_l,
                s1_n=s1_n,
                s2_n=s2_n,
            ),
            ready=0,
        )
        ut_check("M-HIT-MODE3-LN", expected=expected, actual=obs.notice.refill)
    await env.reset()
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-L0-INDEX")
async def test_scenario_hit_l0_index_selects_vpn_low_bits(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-L0-INDEX (CK-HIT: M-HIT-L0-N0-MODE0/M-HIT-INDEX-IGNORE)."""
    env = uca_ptwfilter_entry_itlb_env
    for vpn in (0x2_5A5A_5A05, 0x2_5A5A_5A02):
        index = vpn & 0x7
        other = (index + 1) & 0x7
        await env.reset()
        await env.step(lookup=_req(vpn, 0, 1), ready=0)
        obs = await env.step(
            reply=_reply(
                0, vpn ^ 0x7, level=0, n=0, valididx=1 << other
            ),
            ready=0,
        )
        ut_check("M-HIT-L0-N0-MODE0", expected=0, actual=obs.notice.refill)
        obs = await env.step(
            reply=_reply(
                0, vpn ^ 0x7, level=0, n=0, valididx=1 << index
            ),
            ready=0,
        )
        ut_check("M-HIT-L0-N0-MODE0", expected=1, actual=obs.notice.refill)
    await env.reset()
    await env.step(lookup=_req(vpn, 0, 1), ready=0)
    obs = await env.step(
        reply=_reply(0, vpn, level=1, n=0, valididx=0), ready=0
    )
    ut_check("M-HIT-INDEX-IGNORE", expected=1, actual=obs.notice.refill)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-HIT-L0-INDEX")
async def test_scenario_hit_l0_n_boundaries_across_modes(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-HIT-L0-INDEX (CK-HIT: M-HIT-L0-N0-MODE0/N0-OTHER/N1 boundaries)."""
    env = uca_ptwfilter_entry_itlb_env
    vpn = 0x2_5A5A_5A55
    await env.reset()
    await env.step(lookup=_req(vpn, 0, 1), ready=0)
    obs = await env.step(
        reply=_reply(
            0,
            vpn ^ 0x10,
            level=0,
            n=0,
            valididx=1 << (vpn & 0x7),
        ),
        ready=0,
    )
    ut_check("M-HIT-L0-N0-MODE0", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(
            0, vpn, level=0, n=0, valididx=1 << (vpn & 0x7)
        ),
        ready=0,
    )
    ut_check("M-HIT-L0-N0-MODE0", expected=1, actual=obs.notice.refill)

    await env.reset()
    await env.step(lookup=_req(vpn, 1, 0), ready=0)
    obs = await env.step(
        reply=_reply(1, vpn ^ 0x1, level=0, n=0, asid=0, vmid=0),
        ready=0,
    )
    ut_check("M-HIT-L0-N0-OTHER", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(1, vpn, level=0, n=0, asid=0, vmid=0), ready=0
    )
    ut_check("M-HIT-L0-N0-OTHER", expected=1, actual=obs.notice.refill)

    await env.reset()
    await env.step(lookup=_req(vpn, 1, 0), ready=0)
    obs = await env.step(
        reply=_reply(1, vpn ^ 0xF, level=0, n=1, asid=0, vmid=0),
        ready=0,
    )
    ut_check("M-HIT-L0-N1", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn, 1, 0), ready=0)
    obs = await env.step(
        reply=_reply(1, vpn ^ 0x10, level=0, n=1, asid=0, vmid=0),
        ready=0,
    )
    ut_check("M-HIT-L0-N1", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(1, vpn, level=0, n=1, asid=0, vmid=0), ready=0
    )
    ut_check("M-HIT-L0-N1", expected=1, actual=obs.notice.refill)

    await env.reset()
    await env.step(lookup=_req(vpn, 2, 0), ready=0)
    obs = await env.step(
        reply=_reply(2, vpn ^ 0xF, level=0, n=1, s2_vmid=0),
        ready=0,
    )
    ut_check("M-HIT-L0-N1", expected=1, actual=obs.notice.refill)
    await env.step(lookup=_req(vpn, 2, 0), ready=0)
    obs = await env.step(
        reply=_reply(2, vpn ^ 0x10, level=0, n=1, s2_vmid=0),
        ready=0,
    )
    ut_check("M-HIT-L0-N1", expected=0, actual=obs.notice.refill)
    obs = await env.step(
        reply=_reply(2, vpn, level=0, n=1, s2_vmid=0), ready=0
    )
    ut_check("M-HIT-L0-N1", expected=1, actual=obs.notice.refill)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-CLEAR-COMPETE")
@pytest.mark.scenario("S-CLEAR-REUSE")
async def test_scenario_clear_flush_handshake_then_same_slot_reuse(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-CLEAR-COMPETE/REUSE (CK-CLEAR: M-CLEAR-FLUSH-HANDSHAKE/SENT-HISTORY)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    a_vpn = 0x8000_0000
    b_vpn = 0x8800_0000
    c_vpn = 0x9000_0000
    d_vpn = 0x9800_0000
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    await env.step(lookup=_req(b_vpn, 0, 0), ready=0)
    await env.step(ready=1)
    flush_hs = await env.step(flush=1, ready=1)
    ut_check(
        "M-CLEAR-FLUSH-HANDSHAKE",
        expected=(1, b_vpn, 0, 1),
        actual=(
            flush_hs.walk.valid,
            flush_hs.walk.vpn,
            flush_hs.walk.s2xlate,
            flush_hs.handshake,
        ),
    )
    probe_flush = await env.step(ready=0)
    ut_check(
        "M-CLEAR-FLUSH-HANDSHAKE", expected=0, actual=probe_flush.walk.valid
    )
    alloc_c = await env.step(lookup=_req(c_vpn, 0, 1), ready=1)
    ut_check(
        "M-CLEAR-SENT-HISTORY",
        expected=(0, 0),
        actual=(alloc_c.walk.valid, alloc_c.handshake),
    )
    hs_c = await env.step(ready=1)
    ut_check(
        "M-CLEAR-SENT-HISTORY",
        expected=(1, c_vpn, 0, 1),
        actual=(
            hs_c.walk.valid,
            hs_c.walk.vpn,
            hs_c.walk.s2xlate,
            hs_c.handshake,
        ),
    )
    alloc_d = await env.step(lookup=_req(d_vpn, 0, 0), ready=1)
    ut_check(
        "M-CLEAR-SENT-HISTORY",
        expected=(0, 0),
        actual=(alloc_d.walk.valid, alloc_d.handshake),
    )
    hs_d = await env.step(ready=1)
    ut_check(
        "M-CLEAR-SENT-HISTORY",
        expected=(1, d_vpn, 0, 1),
        actual=(
            hs_d.walk.valid,
            hs_d.walk.vpn,
            hs_d.walk.s2xlate,
            hs_d.handshake,
        ),
    )
    probe = await env.step(ready=1)
    ut_check("M-CLEAR-SENT-HISTORY", expected=0, actual=probe.walk.valid)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-WAIT-RESELECT")
async def test_scenario_wait_reselect_into_lower_empty_slot0(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-WAIT-RESELECT (CK-WAIT: M-WAIT-RESELECT-LOW into empty slot 0)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    a_vpn = 0x8000_0000
    b_vpn = 0x8800_0000
    c_vpn = 0x9000_0000
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    await env.step(lookup=_req(b_vpn, 0, 0), ready=0)
    await env.step(reply=_reply(0, a_vpn, level=3), ready=0)
    for _ in range(2):
        obs = await env.step(ready=0)
        ut_check(
            "M-WAIT-RESELECT-LOW",
            expected=(1, b_vpn, 0, 0),
            actual=(
                obs.walk.valid,
                obs.walk.vpn,
                obs.walk.s2xlate,
                obs.handshake,
            ),
        )
    await env.step(lookup=_req(c_vpn, 0, 1), ready=0)
    obs = await env.step(ready=0)
    ut_check(
        "M-WAIT-RESELECT-LOW",
        expected=(1, c_vpn, 0, 0),
        actual=(
            obs.walk.valid,
            obs.walk.vpn,
            obs.walk.s2xlate,
            obs.handshake,
        ),
    )
    hs_c = await env.step(ready=1)
    ut_check(
        "M-WAIT-RESELECT-LOW",
        expected=(1, c_vpn, 0, 1),
        actual=(
            hs_c.walk.valid,
            hs_c.walk.vpn,
            hs_c.walk.s2xlate,
            hs_c.handshake,
        ),
    )
    hs_b = await env.step(ready=1)
    ut_check(
        "M-WAIT-RESELECT-LOW",
        expected=(1, b_vpn, 0, 1),
        actual=(
            hs_b.walk.valid,
            hs_b.walk.vpn,
            hs_b.walk.s2xlate,
            hs_b.handshake,
        ),
    )
    probe = await env.step(ready=1)
    ut_check("M-WAIT-RESELECT-LOW", expected=0, actual=probe.walk.valid)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-CLEAR-RESET")
async def test_scenario_clear_reset_notice_and_earliest_reuse(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-CLEAR-RESET (CK-CLEAR: M-CLEAR-RESET-ASYNC/PRIORITY after reset)."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    a_vpn = 0x8000_0000
    b_vpn = 0x8800_0000
    c_vpn = 0x9000_0000
    d_vpn = 0x9800_0000
    await env.step(lookup=_req(a_vpn, 0, 1), ready=0)
    await env.step(lookup=_req(b_vpn, 0, 0), ready=0)
    await env.step(ready=1)
    await env.set_reset(1)
    peek = await env.peek()
    ut_check("M-CLEAR-RESET-ASYNC", expected=0, actual=peek.walk.valid)
    old_reply = await env.step(
        reply=_reply(0, a_vpn, level=3), ready=0
    )
    ut_check(
        "M-CLEAR-RESET-ASYNC", expected=0, actual=old_reply.notice.refill
    )
    reset_lookup = await env.step(lookup=_req(c_vpn, 0, 1), ready=1)
    ut_check(
        "M-CLEAR-RESET-PRIORITY",
        expected=0,
        actual=reset_lookup.walk.valid,
    )
    await env.set_reset(0)
    post_reset = await env.step(
        reply=_reply(0, a_vpn, level=3), ready=1
    )
    ut_check(
        "M-CLEAR-RESET-ASYNC",
        expected=(0, 0, 0),
        actual=(
            post_reset.walk.valid,
            post_reset.handshake,
            post_reset.notice.refill,
        ),
    )
    alloc_d = await env.step(lookup=_req(d_vpn, 1, 0), ready=1)
    ut_check(
        "M-CLEAR-RESET-PRIORITY",
        expected=(0, 0),
        actual=(alloc_d.walk.valid, alloc_d.handshake),
    )
    hs_d = await env.step(ready=1)
    ut_check(
        "M-CLEAR-RESET-ASYNC",
        expected=(1, d_vpn, 1, 1),
        actual=(
            hs_d.walk.valid,
            hs_d.walk.vpn,
            hs_d.walk.s2xlate,
            hs_d.handshake,
        ),
    )
    probe = await env.step(ready=1)
    ut_check("M-CLEAR-RESET-ASYNC", expected=0, actual=probe.walk.valid)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.scenario("S-ENTRY-ALLOC")
@pytest.mark.scenario("S-CLEAR-REUSE")
async def test_scenario_toggle_all_slots_complementary_reuse(uca_ptwfilter_entry_itlb_env, ut_check):
    """S-ENTRY-ALLOC/S-CLEAR-REUSE: fill all eight slots, handshake, flush, refill complements.

    Three passes (A, bitwise complement B, A again) make every payload bit
    reach both 0->1 and 1->0 in each slot, and sent history from each pass is
    cleared by same-slot reallocation after flush.
    """
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    mask38 = (1 << 38) - 1
    reqs_a = [
        _req(
            (0x2A_0000_0001 + index * 0x1_2345) & mask38,
            index & 3,
            index & 1,
        )
        for index in range(8)
    ]
    for index, request in enumerate(reqs_a):
        ticket = await env.offer_lookup(request, ready=0)
        assert ticket.accepted is True
        assert ticket.outcome == "allocated"
        assert ticket.slot == index

    walks_a = [await env.await_walk(timeout_cycles=4) for _ in range(8)]
    observed_a = [(walk.vpn, walk.s2xlate, walk.expected_slot) for walk in walks_a]
    expected_a = [
        (request.vpn, request.s2xlate, index)
        for index, request in enumerate(reqs_a)
    ]
    assert observed_a == expected_a
    ut_check("M-ALLOC-FIXED-8", expected=8, actual=len(observed_a))

    await env.step(flush=1, ready=0)
    cleared = await env.step(ready=0)
    assert cleared.walk.valid == 0

    reqs_b = [
        _req(
            mask38 ^ request.vpn,
            3 ^ request.s2xlate,
            1 ^ request.get_gpa,
        )
        for request in reqs_a
    ]
    for index, request in enumerate(reqs_b):
        ticket = await env.offer_lookup(request, ready=0)
        assert ticket.accepted is True
        assert ticket.outcome == "allocated"
        assert ticket.slot == index

    walks_b = [await env.await_walk(timeout_cycles=4) for _ in range(8)]
    observed_b = [(walk.vpn, walk.s2xlate, walk.expected_slot) for walk in walks_b]
    expected_b = [
        (request.vpn, request.s2xlate, index)
        for index, request in enumerate(reqs_b)
    ]
    assert observed_b == expected_b
    ut_check(
        "M-CLEAR-SENT-HISTORY",
        expected=expected_b,
        actual=observed_b,
    )

    await env.step(flush=1, ready=0)
    for index, request in enumerate(reqs_a):
        ticket = await env.offer_lookup(request, ready=0)
        assert ticket.accepted is True
        assert ticket.outcome == "allocated"
        assert ticket.slot == index

    walks_c = [await env.await_walk(timeout_cycles=4) for _ in range(8)]
    observed_c = [(walk.vpn, walk.s2xlate, walk.expected_slot) for walk in walks_c]
    assert observed_c == [
        (request.vpn, request.s2xlate, index)
        for index, request in enumerate(reqs_a)
    ]
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0
