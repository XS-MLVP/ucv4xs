"""Scenario tests for active PTWFilterEntry_3 verification scenarios.

Each test drives legal transactions through the public environment, compares the
real DUT outputs against the independent model with ``ut_check`` and settles its
completion obligations with a bounded observation window.
"""

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_entry_prefetch.env.ucagent.transactions import CycleInputs, Response, TlbRequest


CSR_VALUES = {"satp_asid": 3, "vsatp_asid": 0, "hgatp_vmid": 0}


def _req(vpn, s2xlate=0, getGpa=0, fromHwPrefetch=0):
    return TlbRequest(
        valid=1,
        vpn=vpn,
        s2xlate=s2xlate,
        getGpa=getGpa,
        fromHwPrefetch=fromHwPrefetch,
    )


def _mode0_response(vpn, *, asid=3, perm_g=0, valididx=None, level=0, n=0, tag=None):
    return Response(
        valid=1,
        s2xlate=0,
        s1_entry_tag=(vpn >> 3) if tag is None else tag,
        s1_entry_asid=asid,
        s1_entry_vmid=0,
        s1_entry_n=n,
        s1_entry_perm_g=perm_g,
        s1_entry_level=level,
        s1_addr_low=0,
        s1_valididx=(1 << (vpn & 0x7)) if valididx is None else valididx,
        s2_entry_tag=0,
        s2_entry_vmid=0,
        s2_entry_n=0,
        s2_entry_level=0,
    )


def _issued_keys(results):
    return [
        (result.actual.ptw_req_vpn, result.actual.ptw_req_s2xlate)
        for result in results
        if result.issue_fired
    ]


def _pre_edge_key(result):
    if not result.actual.ptw_req_valid:
        return None
    return (result.actual.ptw_req_vpn, result.actual.ptw_req_s2xlate)


@pytest.mark.scenario("S-ALLOC-DEDUP")
@pytest.mark.asyncio
async def test_alloc_dedup_same_key_same_cycle(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Same key A from lanes 0/1/2 is allocated once; differing s2xlate is separate.

    Legal stimulus: reset release plus idle history, then three-lane same-cycle
    A(vpn=0x12340, s2xlate=0) with lane 0 getGpa=1 and lanes 1/2 getGpa=0,
    followed by B(vpn=0x12340, s2xlate=1); ready=1 throughout.
    Independent oracle: input history keyed by (vpn, s2xlate) from
    PTWFilterEntry_3/component_spec.md CK-ALLOC and contract line 12.
    Completion: A and B each handshake exactly once on io_ptw_req_0_valid&&ready,
    the matching A response shows io_refill=1/io_getGpa=1, and a bounded window
    produces no extra transactions.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    key_a = (0x12340, 0)
    key_b = (0x12340, 1)
    first = await env.step(
        CycleInputs(
            csr=csr,
            ready=1,
            tlb_req_0=_req(0x12340, 0, getGpa=1),
            tlb_req_1=_req(0x12340, 0, getGpa=0),
            tlb_req_2=_req(0x12340, 0, getGpa=0),
        )
    )
    assert first.issue_fired is False
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_1=_req(0x12340, 1)))
    await env.step(CycleInputs(csr=csr, ready=1))
    response = await env.deliver_response(_mode0_response(0x12340, asid=3), csr=csr)
    tail = await env.step(CycleInputs(csr=csr, ready=1))
    assert tail.issue_fired is False
    issued = _issued_keys(env.history)
    ut_check(
        "M-ALLOC-A-ONCE",
        expected=[key_a],
        actual=[key for key in issued if key == key_a],
    )
    ut_check(
        "M-ALLOC-DIFF-MODE",
        expected=[key_a, key_b],
        actual=issued,
    )
    ut_check(
        "M-ALLOC-A-FIRST-GPA",
        expected={"refill": 1, "getGpa": 1, "fromHwPrefetch": 0},
        actual={
            "refill": response.refill,
            "getGpa": response.getGpa,
            "fromHwPrefetch": response.fromHwPrefetch,
        },
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True
    assert report.issued_total == 2


@pytest.mark.scenario("S-ALLOC-EACH-LANE")
@pytest.mark.asyncio
async def test_alloc_each_lane_first_request(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Each of lanes 0/1/2 can allocate and issue its first distinct request.

    Legal stimulus: idle history after reset, then sequentially offer one
    distinct mode-0 key from lane 0, lane 1 and lane 2 with ready=1.
    Independent oracle: component_spec port table lines 44-58 and contract
    line 12 require all three lanes to accept the same key format.
    Completion: each of the three keys handshakes exactly once with its
    vpn/s2xlate preserved and lane coverage recorded.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    keys = [(0x21000, 0), (0x22000, 0), (0x23000, 0)]
    for lane, (vpn, mode) in enumerate(keys):
        await env.step(
            CycleInputs(
                csr=csr,
                ready=1,
                **{f"tlb_req_{lane}": _req(vpn, mode)},
            )
        )
    for _ in range(2):
        await env.step(CycleInputs(csr=csr, ready=1))
    issued = _issued_keys(env.history)
    ut_check("M-ALLOC-EACH-LANE", expected=keys, actual=issued)
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True
    assert report.issued_total == 3


async def _run_capacity_scenario(env, ut_check, *, lane, capacity, base):
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    keys = [(base + i * 0x1000, 0) for i in range(capacity + 1)]
    for vpn, mode in keys:
        await env.step(
            CycleInputs(
                csr=csr,
                ready=0,
                **{f"tlb_req_{lane}": _req(vpn, mode)},
            )
        )
    start = len(env.history)
    for _ in range(capacity + 2):
        await env.step(CycleInputs(csr=csr, ready=1))
    issued = _issued_keys(env.history[start:])
    in_capacity = keys[:capacity]
    overflow = keys[capacity]
    prefix = f"L{lane}"
    ut_check(
        f"M-CAP-{prefix}-LIMIT",
        expected=in_capacity,
        actual=[key for key in issued if key in set(in_capacity)],
    )
    ut_check(
        f"M-CAP-{prefix}-OVERFLOW",
        expected={
            "overflow_issued": 0,
            "total_issued": capacity,
            "issued_keys": in_capacity,
        },
        actual={
            "overflow_issued": sum(1 for key in issued if key == overflow),
            "total_issued": len(issued),
            "issued_keys": issued,
        },
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True
    assert report.issued_total == capacity


@pytest.mark.scenario("S-CAP-L0")
@pytest.mark.asyncio
async def test_cap_lane0_limit_and_overflow(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Lane 0 capacity is five entries; the sixth distinct key is suppressed.

    Legal stimulus: reset plus idle cycle, ready=0 while lane 0 offers six
    distinct mode-0 keys K0..K5, then ready=1 to drain.
    Independent oracle: component_spec CK-CAP line 25 and contract line 12
    state lane-0 capacity 5 with no borrowing from other groups.
    Completion: K0..K4 each handshake once, K5 never handshakes, and the
    drained window has no further transactions.
    """
    env = uca_ptwfilter_entry_prefetch_env
    await _run_capacity_scenario(
        env, ut_check, lane=0, capacity=5, base=0x40000
    )


@pytest.mark.scenario("S-CAP-L1")
@pytest.mark.asyncio
async def test_cap_lane1_limit_and_overflow(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Lane 1 capacity is five entries; the sixth distinct key is suppressed.

    Legal stimulus: reset plus idle cycle, ready=0 while lane 1 offers six
    distinct mode-0 keys K0..K5, then ready=1 to drain.
    Independent oracle: component_spec CK-CAP line 25 and contract line 12
    state lane-1 capacity 5 with no borrowing from other groups.
    Completion: K0..K4 each handshake once, K5 never handshakes, and the
    drained window has no further transactions.
    """
    env = uca_ptwfilter_entry_prefetch_env
    await _run_capacity_scenario(
        env, ut_check, lane=1, capacity=5, base=0x44000
    )


@pytest.mark.scenario("S-CAP-L2")
@pytest.mark.asyncio
async def test_cap_lane2_limit_and_overflow(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Lane 2 capacity is six entries; the seventh distinct key is suppressed.

    Legal stimulus: reset plus idle cycle, ready=0 while lane 2 offers seven
    distinct mode-0 keys K0..K6, then ready=1 to drain.
    Independent oracle: component_spec CK-CAP line 25 and contract line 12
    state lane-2 capacity 6 with no borrowing from other groups.
    Completion: K0..K5 each handshake once, K6 never handshakes, and the
    drained window has no further transactions.
    """
    env = uca_ptwfilter_entry_prefetch_env
    await _run_capacity_scenario(
        env, ut_check, lane=2, capacity=6, base=0x48000
    )


@pytest.mark.scenario("S-CAP-RELEASE-RETRY")
@pytest.mark.asyncio
async def test_cap_release_same_cycle_suppressed_next_cycle_accepted(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Release plus same-cycle new key uses pre-edge occupancy; retry succeeds.

    Legal stimulus: lane 0 full with 5 keys including K0 and ready=0; one cycle
    with a matching mode-0 response for K0 and new key K6; next cycle retry K6
    with ready=1.
    Independent oracle: component_spec CK-CAP line 25 and contract line 14:
    same-cycle release/allocation uses pre-edge occupancy.
    Completion: K6 is suppressed in the release cycle, accepted and handshakes
    on the next-cycle retry, and released K0 can handshake again.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    k0_vpn = 0x51000
    k1_vpn = 0x52000
    k6_vpn = 0x56000
    for vpn in (0x51000, 0x52000, 0x53000, 0x54000, 0x55000):
        await env.step(CycleInputs(csr=csr, ready=0, tlb_req_0=_req(vpn)))
    release = await env.step(
        CycleInputs(
            csr=csr,
            ready=0,
            tlb_req_0=_req(k6_vpn),
            response=_mode0_response(k0_vpn),
        )
    )
    retry = await env.step(
        CycleInputs(csr=csr, ready=1, tlb_req_0=_req(k6_vpn))
    )
    retry_start = len(env.history) - 1
    for _ in range(5):
        await env.step(CycleInputs(csr=csr, ready=1))
    retry_issues = _issued_keys(env.history[retry_start:])
    ut_check(
        "M-CAP-SAME-CYCLE-SUPPRESS",
        expected={
            "release_cycle_candidate": (k0_vpn, 0),
            "retry_cycle_candidate": (k1_vpn, 0),
        },
        actual={
            "release_cycle_candidate": _pre_edge_key(release),
            "retry_cycle_candidate": _pre_edge_key(retry),
        },
    )
    await env.deliver_response(_mode0_response(k1_vpn), csr=csr)
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=_req(k0_vpn)))
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    all_issued = _issued_keys(env.history)
    ut_check(
        "M-CAP-NEXT-CYCLE-ACCEPT",
        expected={
            "retry_and_drain_issues": [
                (k1_vpn, 0),
                (k6_vpn, 0),
                (0x53000, 0),
                (0x54000, 0),
                (0x55000, 0),
            ],
            "k0_reoffer_issues": [(k0_vpn, 0)],
        },
        actual={
            "retry_and_drain_issues": retry_issues,
            "k0_reoffer_issues": [
                key for key in all_issued if key == (k0_vpn, 0)
            ],
        },
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True


@pytest.mark.scenario("S-ISSUE-LOWSLOT")
@pytest.mark.asyncio
async def test_issue_wait_no_txn_and_low_slot_candidate(uca_ptwfilter_entry_prefetch_env, ut_check):
    """No handshake while ready=0; low slot is re-selected after candidate wait.

    Legal stimulus: ready=0, lane 2 offers A(vpn=0x31000) then lane 0 offers
    B(vpn=0x32000), wait two cycles, then ready=1 continuous; repeat with lane
    order reversed (lane 0 B first, lane 2 A second).
    Independent oracle: component_spec CK-ISSUE line 26 and contract line 14:
    handshake only when ready and valid are high, low-slot candidate re-selected.
    Completion: two wait cycles produce zero handshakes; each round then issues
    B before A exactly once each, with no extra handshakes.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    a_vpn = 0x31000
    b_vpn = 0x32000
    key_a = (a_vpn, 0)
    key_b = (b_vpn, 0)
    wait_results = []
    round1_start = len(env.history)
    await env.step(CycleInputs(csr=csr, ready=0, tlb_req_2=_req(a_vpn)))
    await env.step(CycleInputs(csr=csr, ready=0, tlb_req_0=_req(b_vpn)))
    wait_results.append(await env.step(CycleInputs(csr=csr, ready=0)))
    wait_results.append(await env.step(CycleInputs(csr=csr, ready=0)))
    first_ready1 = await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    round1_issues = _issued_keys(env.history[round1_start:])
    await env.deliver_response(_mode0_response(a_vpn), csr=csr)
    await env.deliver_response(_mode0_response(b_vpn), csr=csr)
    round2_start = len(env.history)
    await env.step(CycleInputs(csr=csr, ready=0, tlb_req_0=_req(b_vpn)))
    await env.step(CycleInputs(csr=csr, ready=0, tlb_req_2=_req(a_vpn)))
    wait_results.append(await env.step(CycleInputs(csr=csr, ready=0)))
    wait_results.append(await env.step(CycleInputs(csr=csr, ready=0)))
    first_ready2 = await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    round2_issues = _issued_keys(env.history[round2_start:])
    ut_check(
        "M-ISSUE-WAIT-NO-TXN",
        expected={"wait_valid_seen": 1, "wait_handshakes": 0},
        actual={
            "wait_valid_seen": int(
                any(result.actual.ptw_req_valid for result in wait_results)
            ),
            "wait_handshakes": sum(
                1 for result in wait_results if result.issue_fired
            ),
        },
    )
    ut_check(
        "M-ISSUE-LOW-CANDIDATE",
        expected={
            "round1_first_candidate": key_b,
            "round2_first_candidate": key_b,
        },
        actual={
            "round1_first_candidate": _pre_edge_key(first_ready1),
            "round2_first_candidate": _pre_edge_key(first_ready2),
        },
    )
    ut_check(
        "M-ISSUE-CONTINUOUS",
        expected={
            "round1_issues": [key_b, key_a],
            "round2_issues": [key_b, key_a],
        },
        actual={"round1_issues": round1_issues, "round2_issues": round2_issues},
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True
    assert report.issued_total == 4


@pytest.mark.scenario("S-ISSUE-ONCE")
@pytest.mark.asyncio
async def test_issue_no_reissue_before_response_then_after_release(uca_ptwfilter_entry_prefetch_env, ut_check):
    """An issued key is not re-issued before response; after release it is.

    Legal stimulus: idle history, lane 0 offers A with ready=1 (one handshake),
    repeatedly re-offer A with ready=1 before any response, then send matching
    A response and re-offer A.
    Independent oracle: component_spec CK-ISSUE line 26 and contract lines
    12/14: deduplication prevents re-issue until the return releases the entry.
    Completion: exactly one handshake before response, exactly two after the
    response/release re-offer, with clear per-key attribution.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    a_vpn = 0x61000
    key_a = (a_vpn, 0)
    request = _req(a_vpn, 0, getGpa=1)
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=request))
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=request))
    for _ in range(3):
        await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=request))
    pre_response_issues = _issued_keys(env.history)
    ut_check(
        "M-ISSUE-NO-REISSUE",
        expected={"pre_response_issues": [key_a], "pre_response_count": 1},
        actual={
            "pre_response_issues": pre_response_issues,
            "pre_response_count": len(pre_response_issues),
        },
    )
    await env.deliver_response(_mode0_response(a_vpn), csr=csr)
    post_start = len(env.history)
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=request))
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    post_issues = _issued_keys(env.history[post_start:])
    all_issues = _issued_keys(env.history)
    ut_check(
        "M-ISSUE-REISSUE-AFTER-RESP",
        expected={"post_response_issues": [key_a], "total_issues": 2},
        actual={
            "post_response_issues": post_issues,
            "total_issues": len(all_issues),
        },
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True


@pytest.mark.scenario("S-FLUSH-CLEAR")
@pytest.mark.asyncio
async def test_flush_preserves_pre_edge_candidate_and_clears_occupancy(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Flush clears all occupancy at its sampling edge; pre-edge candidate stays visible.

    Legal stimulus: after idle, lane 0 offers A and handshakes (issued);
    ready=0 then lane 1 offers B and lane 2 offers E (pending); one cycle sets
    io_flush=1 (optionally with new key C); pre-edge io_ptw_req_0_valid/bits are
    recorded; then flush=0, ready=1, drain and re-offer new key D.
    Independent oracle: component_spec CK-CLEAR line 29 and contract line 14:
    synchronous single-cycle flush clears all occupancy.
    Completion: pre-edge candidate is visible; after the flush edge no old key
    A/B/E handshakes; after release new key D handshakes exactly once.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    a_vpn, b_vpn, e_vpn, d_vpn = 0x71000, 0x72000, 0x73000, 0x74000
    key_b = (b_vpn, 0)
    key_d = (d_vpn, 0)
    old_keys = {(a_vpn, 0), (b_vpn, 0), (e_vpn, 0)}
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=_req(a_vpn)))
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=0, tlb_req_1=_req(b_vpn)))
    await env.step(CycleInputs(csr=csr, ready=0, tlb_req_2=_req(e_vpn)))
    flush_result = await env.step(CycleInputs(csr=csr, ready=0, flush=1))
    post_start = len(env.history)
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=_req(d_vpn)))
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    post_issues = _issued_keys(env.history[post_start:])
    ut_check(
        "M-FLUSH-PRE-EDGE-CANDIDATE",
        expected={"pre_edge_valid": 1, "pre_edge_key": key_b},
        actual={
            "pre_edge_valid": flush_result.actual.ptw_req_valid,
            "pre_edge_key": _pre_edge_key(flush_result),
        },
    )
    ut_check(
        "M-FLUSH-CLEAR-OLD",
        expected={"old_issues_after_flush": []},
        actual={
            "old_issues_after_flush": [
                key for key in post_issues if key in old_keys
            ]
        },
    )
    ut_check(
        "M-FLUSH-RESUME-NEW",
        expected={"post_flush_issues": [key_d]},
        actual={"post_flush_issues": post_issues},
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True


@pytest.mark.scenario("S-RETURN-GLOBAL")
@pytest.mark.asyncio
async def test_return_global_flag_exempts_asid(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Mode-0 global response bypasses ASID comparison and releases entry A.

    Legal stimulus: occupy mode-0 A(vpn low 3 bits=2); send response with wrong
    ASID=4 but s1_entry_perm_g=1 and matching tag/level/valididx; re-offer A.
    Independent oracle: component_spec CK-RETURN line 27: global bit exempts
    ASID matching.
    Completion: response shows io_refill=1 and releases A; re-offered A
    handshakes exactly once.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    a_vpn = 0x12342
    key_a = (a_vpn, 0)
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=_req(a_vpn)))
    await env.step(CycleInputs(csr=csr, ready=1))
    response = await env.deliver_response(
        _mode0_response(a_vpn, asid=4, perm_g=1), csr=csr
    )
    post_start = len(env.history)
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=_req(a_vpn)))
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    post_issues = _issued_keys(env.history[post_start:])
    all_issues = _issued_keys(env.history)
    ut_check(
        "M-RETURN-GLOBAL",
        expected={
            "refill": 1,
            "post_release_issues": [key_a],
            "total_a_issues": 2,
        },
        actual={
            "refill": response.refill,
            "post_release_issues": post_issues,
            "total_a_issues": sum(1 for key in all_issues if key == key_a),
        },
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True


@pytest.mark.scenario("S-RETURN-VALIDIDX")
@pytest.mark.asyncio
async def test_return_valididx_neighbor_miss_and_correct_hit(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Neighbor valididx does not hit; correct vpn[2:0] valididx does.

    Legal stimulus: mode-0 ASID=3 occupation of A(vpn low 3 bits=2, tag=0x2468,
    level=0); first response sets only neighbor valididx[1] or [3]; then
    response sets valididx[2]=1.
    Independent oracle: component_spec CK-RETURN line 27: index valididx by
    vpn[2:0].
    Completion: neighbor response yields io_refill=0 and no release (re-offer
    does not handshake); correct response yields io_refill=1, release and one
    subsequent handshake on re-offer.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    a_vpn = 0x12342
    key_a = (a_vpn, 0)
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=_req(a_vpn)))
    await env.step(CycleInputs(csr=csr, ready=1))
    neighbor = await env.deliver_response(
        _mode0_response(a_vpn, asid=3, valididx=1 << 1), csr=csr
    )
    neighbor_post_start = len(env.history)
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=_req(a_vpn)))
    await env.step(CycleInputs(csr=csr, ready=1))
    neighbor_post_issues = _issued_keys(env.history[neighbor_post_start:])
    correct = await env.deliver_response(
        _mode0_response(a_vpn, asid=3, valididx=1 << 2), csr=csr
    )
    correct_post_start = len(env.history)
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=_req(a_vpn)))
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    correct_post_issues = _issued_keys(env.history[correct_post_start:])
    all_issues = _issued_keys(env.history)
    ut_check(
        "M-RETURN-VALIDIDX-NEIGHBOR",
        expected={"refill": 0, "post_neighbor_issues": []},
        actual={
            "refill": neighbor.refill,
            "post_neighbor_issues": neighbor_post_issues,
        },
    )
    ut_check(
        "M-RETURN-VALIDIDX-CORRECT",
        expected={
            "refill": 1,
            "post_release_issues": [key_a],
            "total_a_issues": 2,
        },
        actual={
            "refill": correct.refill,
            "post_release_issues": correct_post_issues,
            "total_a_issues": sum(1 for key in all_issues if key == key_a),
        },
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True


@pytest.mark.scenario("S-RETURN-UNSENT")
@pytest.mark.asyncio
async def test_return_unsent_entry_hit_releases_without_issue(uca_ptwfilter_entry_prefetch_env, ut_check):
    """A matching response releases an occupied but unissued entry.

    Legal stimulus: keep ready=0; lane 0 offers mode-0 A; before any handshake
    send the matching A response; then release ready=0 and re-offer A.
    Independent oracle: component_spec CK-RETURN line 27 and contract line 14:
    unsent entries can still be released by a matching response.
    Completion: response shows io_refill=1; after backpressure is removed no A
    handshake occurs; a fresh re-offer handshakes exactly once.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    a_vpn = 0x81000
    key_a = (a_vpn, 0)
    await env.step(CycleInputs(csr=csr, ready=0, tlb_req_0=_req(a_vpn)))
    response = await env.deliver_response(
        _mode0_response(a_vpn, asid=3), csr=csr
    )
    post_start = len(env.history)
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    released_issues = _issued_keys(env.history[post_start:])
    reoffer_start = len(env.history)
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=_req(a_vpn)))
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    reoffer_issues = _issued_keys(env.history[reoffer_start:])
    ut_check(
        "M-RETURN-UNSENT-HIT",
        expected={"refill": 1, "pre_edge_candidate": key_a},
        actual={
            "refill": response.refill,
            "pre_edge_candidate": _pre_edge_key(response.result),
        },
    )
    ut_check(
        "M-RETURN-UNSENT-NOT-ISSUED",
        expected={
            "released_issues_before_reoffer": [],
            "reoffer_issues": [key_a],
        },
        actual={
            "released_issues_before_reoffer": released_issues,
            "reoffer_issues": reoffer_issues,
        },
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True


@pytest.mark.scenario("S-RESET-ASYNC")
@pytest.mark.asyncio
async def test_reset_async_clear_and_resume_after_release(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Asynchronous reset clears valid candidates; release with idle cycle resumes.

    Legal stimulus: after idle, lane 0 offers A and handshakes (issued, no
    response), lane 1 offers B (pending); raise reset between clock edges and
    sample output asynchronously; lower reset, provide an idle cycle, then
    re-offer new key N with ready=1.
    Independent oracle: component_spec CK-CLEAR line 29 and contract line 14:
    active-high asynchronous reset, idle cycle establishes history on release.
    Completion: io_ptw_req_0_valid=0 while reset is high; zero handshakes on
    the release idle cycle; new key N handshakes exactly once afterwards.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    a_vpn, b_vpn, n_vpn = 0x91000, 0x92000, 0x93000
    key_n = (n_vpn, 0)
    old_keys = {(a_vpn, 0), (b_vpn, 0)}
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=_req(a_vpn)))
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=0, tlb_req_1=_req(b_vpn)))
    post_start = len(env.history)
    reset_obs = await env.reset()
    ready_idle = await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=_req(n_vpn)))
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    post_issues = _issued_keys(env.history[post_start:])
    ut_check(
        "M-RESET-ASYNC-CLEAR",
        expected={"during_reset_valid": 0, "old_issues_after_reset": []},
        actual={
            "during_reset_valid": reset_obs.during_reset.ptw_req_valid,
            "old_issues_after_reset": [
                key for key in post_issues if key in old_keys
            ],
        },
    )
    ut_check(
        "M-RESET-IDLE-AFTER-RELEASE",
        expected={
            "release_idle_valid": 0,
            "ready_idle_valid": 0,
            "ready_idle_handshakes": 0,
        },
        actual={
            "release_idle_valid": reset_obs.idle.ptw_req_valid,
            "ready_idle_valid": ready_idle.actual.ptw_req_valid,
            "ready_idle_handshakes": int(ready_idle.issue_fired),
        },
    )
    ut_check(
        "M-RESET-NEW-ACCEPT",
        expected={"new_key_issues": [key_n]},
        actual={"new_key_issues": post_issues},
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True


@pytest.mark.scenario("S-ALLOC-DEDUP")
@pytest.mark.asyncio
async def test_alloc_same_vpn_all_s2xlate_modes_issue(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Same VPN with s2xlate 0/1/2/3 is kept separate and issues each key once.

    Legal stimulus: idle history after reset, lane 0 offers the same VPN with
    s2xlate mode 0, 1, 2 and 3 on consecutive cycles with ready=1.
    Independent oracle: component_spec CK-ALLOC line 24 and contract line 12:
    dedup identity includes s2xlate and differing modes must not merge.
    Completion: each of the four keys handshakes exactly once with its own
    vpn/s2xlate in the observed issue sequence, and the bounded tail is quiet.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    vpn = 0x1A340
    expected_keys = [(vpn, mode) for mode in (0, 1, 2, 3)]
    for _, mode in expected_keys:
        await env.step(
            CycleInputs(csr=csr, ready=1, tlb_req_0=_req(vpn, mode))
        )
    for _ in range(5):
        await env.step(CycleInputs(csr=csr, ready=1))
    issued = _issued_keys(env.history)
    ut_check("M-ALLOC-DIFF-MODE", expected=expected_keys, actual=issued)
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True
    assert report.issued_total == 4


@pytest.mark.scenario("S-ALLOC-ATTR")
@pytest.mark.asyncio
async def test_alloc_first_both_attributes_retained(uca_ptwfilter_entry_prefetch_env, ut_check):
    """First-request getGpa=1 and fromHwPrefetch=1 are both retained.

    Legal stimulus: idle history after reset, lane 0 offers a mode-0 key with
    getGpa=1/fromHwPrefetch=1, re-offers the same key with both attributes 0
    while it is occupied, then a matching mode-0 response is delivered.
    Independent oracle: component_spec CK-ALLOC line 24 and contract line 12:
    the first request's GPA and prefetch flags are retained.
    Completion: the key handshakes once before response; the response shows
    refill=1 with getGpa=1/fromHwPrefetch=1; the released key handshakes once
    more when re-offered with zero attributes.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    vpn = 0x2A340
    key = (vpn, 0)
    first = _req(vpn, 0, getGpa=1, fromHwPrefetch=1)
    overwrite = _req(vpn, 0, getGpa=0, fromHwPrefetch=0)
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=first))
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=overwrite))
    pre_issues = _issued_keys(env.history)
    response = await env.deliver_response(
        _mode0_response(vpn, asid=3), csr=csr
    )
    post_start = len(env.history)
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=overwrite))
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    post_issues = _issued_keys(env.history[post_start:])
    ut_check(
        "M-ALLOC-PREFETCH-ATTR",
        expected={
            "first_issues": [key],
            "refill": 1,
            "getGpa": 1,
            "fromHwPrefetch": 1,
            "post_release_issues": [key],
        },
        actual={
            "first_issues": pre_issues,
            "refill": response.refill,
            "getGpa": response.getGpa,
            "fromHwPrefetch": response.fromHwPrefetch,
            "post_release_issues": post_issues,
        },
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True
    assert report.issued_total == 2


@pytest.mark.scenario("S-RETURN-MATCH")
@pytest.mark.asyncio
async def test_return_correct_asid_multi_valididx_hit_and_reissue(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Correct ASID/tag/level hits with a multi-valid valididx response.

    Legal stimulus: mode-0 ASID=3 occupies A(vpn=0x12342, low 3 bits=2);
    the response sets level=0, n=0, tag=vpn>>3, asid=3 and valididx=0xFF
    (includes vpn[2:0] bit 2), then A is re-offered after release.
    Independent oracle: component_spec CK-RETURN line 27 and contract line 14:
    correct tag/level/asid with valididx[vpn[2:0]]=1 matches and releases.
    Completion: response shows refill=1 with zero attributes; after release A
    handshakes exactly once more for a total of two A issues.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    a_vpn = 0x12342
    key_a = (a_vpn, 0)
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=_req(a_vpn)))
    await env.step(CycleInputs(csr=csr, ready=1))
    response = await env.deliver_response(
        _mode0_response(a_vpn, asid=3, valididx=0xFF), csr=csr
    )
    post_start = len(env.history)
    await env.step(CycleInputs(csr=csr, ready=1, tlb_req_0=_req(a_vpn)))
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    post_issues = _issued_keys(env.history[post_start:])
    all_issues = _issued_keys(env.history)
    ut_check(
        "M-RETURN-CORRECT",
        expected={
            "refill": 1,
            "getGpa": 0,
            "fromHwPrefetch": 0,
            "post_release_issues": [key_a],
            "total_a_issues": 2,
        },
        actual={
            "refill": response.refill,
            "getGpa": response.getGpa,
            "fromHwPrefetch": response.fromHwPrefetch,
            "post_release_issues": post_issues,
            "total_a_issues": sum(1 for key in all_issues if key == key_a),
        },
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True
