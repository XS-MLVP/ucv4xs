"""Constrained-random scenario tests for PTWFilterEntry_3.

Each test draws a reproducible stimulus sequence from the task seed
(``toffee_ut_seed``), drives the real DUT through the public environment, and
relies on the environment's per-cycle independent model comparison plus the
listed ``ut_check`` matrix units.  Generated histories stay inside the
confirmed contract: mode-0 responses, pre-edge occupancy accounting, no
same-cycle response/request suppression probes and no flush/request probes.
"""

from random import Random

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_entry_prefetch.env.ucagent.transactions import CycleInputs, Response, TlbRequest


CSR_VALUES = {"satp_asid": 3, "vsatp_asid": 0, "hgatp_vmid": 0}
LANE_BASE_SLOT = {0: 0, 1: 5, 2: 10}


def _req(vpn, s2xlate=0, getGpa=0, fromHwPrefetch=0):
    return TlbRequest(
        valid=1,
        vpn=vpn,
        s2xlate=s2xlate,
        getGpa=getGpa,
        fromHwPrefetch=fromHwPrefetch,
    )


def _mode0_response(vpn, *, asid=3, perm_g=0, valididx=None):
    return Response(
        valid=1,
        s2xlate=0,
        s1_entry_tag=vpn >> 3,
        s1_entry_asid=asid,
        s1_entry_vmid=0,
        s1_entry_n=0,
        s1_entry_perm_g=perm_g,
        s1_entry_level=0,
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


def _task_seed(request):
    seed = request.config.getoption("toffee_ut_seed")
    print(f"toffee_ut_seed={seed}")
    return seed


def _unique_vpn(rng, forbidden):
    while True:
        vpn = rng.randrange(0, 1 << 38)
        if vpn not in forbidden:
            return vpn


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-DEDUP")
@pytest.mark.scenario("S-ALLOC-ATTR")
@pytest.mark.asyncio
async def test_random_dedup_and_attribute_histories(uca_ptwfilter_entry_prefetch_env, ut_check, request):
    """Random same-key, mode and attribute histories across lanes 0-2.

    Expected: the independent (vpn, s2xlate) history retains the first
    getGpa/fromHwPrefetch and issues each occupied key once before release;
    compared every rising edge by env.step and on matching response flags.
    Completion: bounded drain, ut_check matrix comparisons and finish
    conservation.
    """
    env = uca_ptwfilter_entry_prefetch_env
    seed = _task_seed(request)
    rng = Random(seed * 1009 + 11)
    csr = env.set_csr(CSR_VALUES)
    attr_hits_expected = []
    attr_hits_actual = []

    await env.reset()
    a_vpn = rng.randrange(0, 1 << 38)
    key_a = (a_vpn, 0)
    first_attrs = (1, rng.randrange(2))
    start = len(env.history)
    await env.step(
        CycleInputs(
            csr=csr,
            ready=0,
            tlb_req_0=_req(a_vpn, 0, *first_attrs),
            tlb_req_1=_req(a_vpn, 0, 0, 0),
            tlb_req_2=_req(a_vpn, 0, 0, 0),
        )
    )
    await env.step(
        CycleInputs(csr=csr, ready=0, tlb_req_1=_req(a_vpn, 0, 0, 0))
    )
    await env.step(
        CycleInputs(csr=csr, ready=1, tlb_req_0=_req(a_vpn, 0, 0, 0))
    )
    await env.step(CycleInputs(csr=csr, ready=1))
    pre_response_issues = _issued_keys(env.history[start:])
    response = await env.deliver_response(
        _mode0_response(a_vpn, asid=3), csr=csr, ready=0
    )
    post_start = len(env.history)
    await env.step(
        CycleInputs(csr=csr, ready=1, tlb_req_0=_req(a_vpn, 0, 0, 1))
    )
    await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=1))
    post_response_issues = _issued_keys(env.history[post_start:])
    ut_check(
        "M-ALLOC-A-ONCE",
        expected=[key_a],
        actual=pre_response_issues,
    )
    ut_check(
        "M-ALLOC-A-FIRST-GPA",
        expected={"refill": 1, "getGpa": 1},
        actual={"refill": response.refill, "getGpa": response.getGpa},
    )
    attr_hits_expected.append(
        {
            "key": key_a,
            "refill": 1,
            "getGpa": first_attrs[0],
            "fromHwPrefetch": first_attrs[1],
        }
    )
    attr_hits_actual.append(
        {
            "key": key_a,
            "refill": response.refill,
            "getGpa": response.getGpa,
            "fromHwPrefetch": response.fromHwPrefetch,
        }
    )
    assert post_response_issues == [key_a]

    await env.reset()
    vpn_b = rng.randrange(0, 1 << 38)
    modes = [0, 1, 2, 3]
    rng.shuffle(modes)
    mode_start = len(env.history)
    for mode in modes:
        await env.step(
            CycleInputs(csr=csr, ready=1, tlb_req_0=_req(vpn_b, mode))
        )
    for _ in range(5):
        await env.step(CycleInputs(csr=csr, ready=1))
    mode_issues = _issued_keys(env.history[mode_start:])
    expected_mode_issues = [(vpn_b, mode) for mode in modes]
    ut_check(
        "M-ALLOC-DIFF-MODE",
        expected=expected_mode_issues,
        actual=mode_issues,
    )
    assert mode_issues == expected_mode_issues

    await env.reset()
    pool = []
    while len(pool) < 4:
        vpn = rng.randrange(0, 1 << 38)
        if vpn not in pool:
            pool.append(vpn)
    first_attrs_by_key = {}
    retention_reoffers = 0

    async def deliver_for_key(key):
        obs = await env.deliver_response(
            _mode0_response(key[0], asid=3), csr=csr, ready=0
        )
        expected_attr = first_attrs_by_key[key]
        attr_hits_expected.append(
            {
                "key": key,
                "refill": 1,
                "getGpa": expected_attr[0],
                "fromHwPrefetch": expected_attr[1],
            }
        )
        attr_hits_actual.append(
            {
                "key": key,
                "refill": obs.refill,
                "getGpa": obs.getGpa,
                "fromHwPrefetch": obs.fromHwPrefetch,
            }
        )
        return obs

    for i in range(14):
        occupied = [
            (env.model.vpn[s], env.model.s2xlate[s])
            for s in range(16)
            if env.model.valid[s] and env.model.s2xlate[s] == 0
        ]
        if i in (3, 7) and occupied:
            key = rng.choice(occupied)
            old_attr = first_attrs_by_key[key]
            new_attr = (1 - old_attr[0], 1 - old_attr[1])
            retention_reoffers += 1
            await env.step(
                CycleInputs(
                    csr=csr,
                    ready=rng.randrange(2),
                    tlb_req_0=_req(key[0], 0, *new_attr),
                )
            )
            continue
        if i in (5, 9, 12) and occupied:
            await deliver_for_key(rng.choice(occupied))
            continue
        if occupied and rng.random() < 0.35:
            await deliver_for_key(rng.choice(occupied))
            continue
        nlanes = rng.choice([1, 1, 2])
        lanes = rng.sample([0, 1, 2], nlanes)
        chosen_vpns = rng.sample(pool, nlanes)
        kwargs = {}
        occupied_keys = set(occupied)
        for lane, vpn in zip(lanes, chosen_vpns):
            key = (vpn, 0)
            attrs = (rng.randrange(2), rng.randrange(2))
            if key in occupied_keys and attrs != first_attrs_by_key.get(key):
                retention_reoffers += 1
            kwargs[f"tlb_req_{lane}"] = _req(vpn, 0, *attrs)
        result = await env.step(
            CycleInputs(csr=csr, ready=rng.randrange(2), **kwargs)
        )
        for alloc in result.expected.allocations:
            key = (alloc.request.vpn, alloc.request.s2xlate)
            first_attrs_by_key[key] = (
                alloc.request.getGpa,
                alloc.request.fromHwPrefetch,
            )
    while True:
        occupied = [
            (env.model.vpn[s], env.model.s2xlate[s])
            for s in range(16)
            if env.model.valid[s] and env.model.s2xlate[s] == 0
        ]
        if not occupied:
            break
        await deliver_for_key(rng.choice(occupied))
    ut_check(
        "M-ALLOC-PREFETCH-ATTR",
        expected=attr_hits_expected,
        actual=attr_hits_actual,
    )
    assert retention_reoffers >= 1
    assert len(attr_hits_expected) >= 3
    report = await env.finish(observe_cycles=2, require_drained=True)
    assert report.conserved is True


@pytest.mark.random
@pytest.mark.scenario("S-CAP-RELEASE-RETRY")
@pytest.mark.asyncio
async def test_random_capacity_release_retry_histories(uca_ptwfilter_entry_prefetch_env, ut_check, request):
    """Random lane and key histories for full-group release and retry.

    Expected: pre-edge occupancy suppresses the same-cycle new key and the
    retry cycle shows the next lowest pending candidate; the retry key is then
    accepted and issued once.  Compared every rising edge by env.step and by
    the listed matrix units.  Completion: bounded drain and finish
    conservation.
    """
    env = uca_ptwfilter_entry_prefetch_env
    seed = _task_seed(request)
    rng = Random(seed * 1009 + 23)
    csr = env.set_csr(CSR_VALUES)
    capacities = {0: 5, 1: 5, 2: 6}
    lanes_order = [0, 1, 2]
    rng.shuffle(lanes_order)
    suppress_expected = []
    suppress_actual = []
    accept_expected = []
    accept_actual = []
    for lane in lanes_order:
        cap = capacities[lane]
        await env.reset()
        vpns = []
        while len(vpns) < cap + 1:
            vpn = rng.randrange(0, 1 << 38)
            if vpn not in vpns:
                vpns.append(vpn)
        rng.shuffle(vpns)
        fill_keys = vpns[:cap]
        new_vpn = vpns[cap]
        for vpn in fill_keys:
            await env.step(
                CycleInputs(
                    csr=csr,
                    ready=0,
                    **{
                        f"tlb_req_{lane}": _req(
                            vpn, 0, rng.randrange(2), rng.randrange(2)
                        )
                    },
                )
            )
        release_vpn = fill_keys[0]
        release_cycle = await env.step(
            CycleInputs(
                csr=csr,
                ready=0,
                response=_mode0_response(release_vpn, asid=3),
                **{f"tlb_req_{lane}": _req(new_vpn, 0)},
            )
        )
        retry_start = len(env.history)
        retry_cycle = await env.step(
            CycleInputs(
                csr=csr,
                ready=1,
                **{f"tlb_req_{lane}": _req(new_vpn, 0)},
            )
        )
        for _ in range(cap + 1):
            await env.step(CycleInputs(csr=csr, ready=1))
        round_issues = _issued_keys(env.history[retry_start:])
        expected_order = [(fill_keys[1], 0), (new_vpn, 0)] + [
            (fill_keys[i], 0) for i in range(2, cap)
        ]
        suppress_expected.append(
            {
                "release_candidate": (fill_keys[0], 0),
                "retry_candidate": (fill_keys[1], 0),
            }
        )
        suppress_actual.append(
            {
                "release_candidate": _pre_edge_key(release_cycle),
                "retry_candidate": _pre_edge_key(retry_cycle),
            }
        )
        accept_expected.append(
            {
                "issues": expected_order,
                "new_key_issue_count": 1,
            }
        )
        accept_actual.append(
            {
                "issues": round_issues,
                "new_key_issue_count": sum(
                    1 for key in round_issues if key == (new_vpn, 0)
                ),
            }
        )
        assert round_issues == expected_order
    ut_check(
        "M-CAP-SAME-CYCLE-SUPPRESS",
        expected=suppress_expected,
        actual=suppress_actual,
    )
    ut_check(
        "M-CAP-NEXT-CYCLE-ACCEPT",
        expected=accept_expected,
        actual=accept_actual,
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True


@pytest.mark.random
@pytest.mark.scenario("S-ISSUE-LOWSLOT")
@pytest.mark.scenario("S-ISSUE-ONCE")
@pytest.mark.asyncio
async def test_random_issue_candidate_and_reissue_histories(uca_ptwfilter_entry_prefetch_env, ut_check, request):
    """Random lane arrival order and duplicate re-offer histories.

    Expected: the lowest unsent slot candidate issues only when ready, pending
    keys issue once in slot order, duplicate re-offers do not reissue before a
    response, and a released key issues once more on re-offer.  Compared each
    edge by env.step and the listed matrix units; completion by finish
    conservation.
    """
    env = uca_ptwfilter_entry_prefetch_env
    seed = _task_seed(request)
    rng = Random(seed * 1009 + 31)
    csr = env.set_csr(CSR_VALUES)
    wait_expected = []
    wait_actual = []
    candidate_expected = []
    candidate_actual = []
    continuous_expected = []
    continuous_actual = []
    no_reissue_expected = []
    no_reissue_actual = []
    reissue_expected = []
    reissue_actual = []
    for _ in range(3):
        await env.reset()
        vpns = []
        while len(vpns) < 3:
            vpn = rng.randrange(0, 1 << 38)
            if vpn not in vpns:
                vpns.append(vpn)
        order = [0, 1, 2]
        rng.shuffle(order)
        if order[0] == 0:
            j = 1 + rng.randrange(2)
            order[0], order[j] = order[j], order[0]
        round_start = len(env.history)
        wait_results = []
        for lane in order:
            wait_results.append(
                await env.step(
                    CycleInputs(
                        csr=csr,
                        ready=0,
                        **{f"tlb_req_{lane}": _req(vpns[lane], 0)},
                    )
                )
            )
            wait_results.append(
                await env.step(CycleInputs(csr=csr, ready=0))
            )
        first_ready = await env.step(CycleInputs(csr=csr, ready=1))
        for _ in range(3):
            await env.step(CycleInputs(csr=csr, ready=1))
        round_issues = _issued_keys(env.history[round_start:])
        expected_issues = [(vpns[0], 0), (vpns[1], 0), (vpns[2], 0)]
        wait_expected.append(
            {"wait_valid_seen": 1, "wait_handshakes": 0}
        )
        wait_actual.append(
            {
                "wait_valid_seen": int(
                    any(result.actual.ptw_req_valid for result in wait_results)
                ),
                "wait_handshakes": sum(
                    1 for result in wait_results if result.issue_fired
                ),
            }
        )
        candidate_expected.append((vpns[0], 0))
        candidate_actual.append(_pre_edge_key(first_ready))
        continuous_expected.append(expected_issues)
        continuous_actual.append(round_issues)
        assert round_issues == expected_issues
    for _ in range(3):
        await env.reset()
        vpn = rng.randrange(0, 1 << 38)
        lane = rng.randrange(3)
        key = (vpn, 0)
        attrs = (rng.randrange(2), rng.randrange(2))
        await env.step(
            CycleInputs(
                csr=csr,
                ready=0,
                **{f"tlb_req_{lane}": _req(vpn, 0, *attrs)},
            )
        )
        pre_start = len(env.history)
        await env.step(
            CycleInputs(
                csr=csr,
                ready=1,
                **{
                    f"tlb_req_{lane}": _req(
                        vpn, 0, rng.randrange(2), rng.randrange(2)
                    )
                },
            )
        )
        for _ in range(rng.randrange(1, 4)):
            await env.step(
                CycleInputs(
                    csr=csr,
                    ready=rng.randrange(2),
                    **{
                        f"tlb_req_{lane}": _req(
                            vpn, 0, rng.randrange(2), rng.randrange(2)
                        )
                    },
                )
            )
        pre_issues = _issued_keys(env.history[pre_start:])
        response = await env.deliver_response(
            _mode0_response(vpn, asid=3), csr=csr, ready=0
        )
        post_start = len(env.history)
        await env.step(
            CycleInputs(
                csr=csr,
                ready=1,
                **{f"tlb_req_{lane}": _req(vpn, 0)},
            )
        )
        await env.step(CycleInputs(csr=csr, ready=1))
        await env.step(CycleInputs(csr=csr, ready=1))
        post_issues = _issued_keys(env.history[post_start:])
        no_reissue_expected.append(
            {"pre_response_issues": [key], "pre_response_count": 1}
        )
        no_reissue_actual.append(
            {
                "pre_response_issues": pre_issues,
                "pre_response_count": len(pre_issues),
            }
        )
        reissue_expected.append(
            {"post_response_issues": [key], "total_issues": 2}
        )
        reissue_actual.append(
            {
                "post_response_issues": post_issues,
                "total_issues": len(pre_issues) + len(post_issues),
            }
        )
        assert pre_issues == [key]
        assert post_issues == [key]
        assert (response.getGpa, response.fromHwPrefetch) == attrs
    ut_check(
        "M-ISSUE-WAIT-NO-TXN", expected=wait_expected, actual=wait_actual
    )
    ut_check(
        "M-ISSUE-LOW-CANDIDATE",
        expected=candidate_expected,
        actual=candidate_actual,
    )
    ut_check(
        "M-ISSUE-CONTINUOUS",
        expected=continuous_expected,
        actual=continuous_actual,
    )
    ut_check(
        "M-ISSUE-NO-REISSUE",
        expected=no_reissue_expected,
        actual=no_reissue_actual,
    )
    ut_check(
        "M-ISSUE-REISSUE-AFTER-RESP",
        expected=reissue_expected,
        actual=reissue_actual,
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True


@pytest.mark.random
@pytest.mark.scenario("S-RETURN-MATCH")
@pytest.mark.scenario("S-RETURN-GLOBAL")
@pytest.mark.scenario("S-RETURN-VALIDIDX")
@pytest.mark.scenario("S-RETURN-UNSENT")
@pytest.mark.asyncio
async def test_random_return_match_histories(uca_ptwfilter_entry_prefetch_env, ut_check, request):
    """Random mode-0 response fields, sent/unsent histories and re-offers.

    Expected: the independent ASID/global/tag/valididx rule predicts refill
    and release; compared on the response edge and on subsequent issue and
    re-offer edges by env.step and the listed matrix units.  Completion:
    bounded idle and re-offer window plus finish conservation.
    """
    env = uca_ptwfilter_entry_prefetch_env
    seed = _task_seed(request)
    rng = Random(seed * 1009 + 37)
    satp_asid = rng.randrange(0, 1 << 16)
    csr = env.set_csr(
        {"satp_asid": satp_asid, "vsatp_asid": 0, "hgatp_vmid": 0}
    )
    response_plan = [
        (rtype, sent)
        for rtype in (
            "wrong_asid",
            "global",
            "correct",
            "neighbor",
            "valididx_ff",
        )
        for sent in (False, True)
    ]
    rng.shuffle(response_plan)
    wrong_asid_expected, wrong_asid_actual = [], []
    correct_expected, correct_actual = [], []
    global_expected, global_actual = [], []
    neighbor_expected, neighbor_actual = [], []
    valididx_expected, valididx_actual = [], []
    reissue_expected, reissue_actual = [], []
    unsent_hit_expected, unsent_hit_actual = [], []
    unsent_not_issued_expected, unsent_not_issued_actual = [], []
    for rtype, sent in response_plan:
        await env.reset()
        vpn = rng.randrange(0, 1 << 38)
        low3 = vpn & 0x7
        lane = rng.randrange(3)
        attrs = (rng.randrange(2), rng.randrange(2))
        key = (vpn, 0)
        await env.step(
            CycleInputs(
                csr=csr,
                ready=0,
                **{f"tlb_req_{lane}": _req(vpn, 0, *attrs)},
            )
        )
        if sent:
            await env.step(CycleInputs(csr=csr, ready=1))
        else:
            await env.step(CycleInputs(csr=csr, ready=0))
        if rtype == "wrong_asid":
            wrong = (satp_asid + 1) & 0xFFFF
            resp = _mode0_response(vpn, asid=wrong, perm_g=0)
            expected_hit = 0
        elif rtype == "global":
            wrong = (satp_asid + 1) & 0xFFFF
            resp = _mode0_response(vpn, asid=wrong, perm_g=1)
            expected_hit = 1
        elif rtype == "correct":
            resp = _mode0_response(
                vpn, asid=satp_asid, perm_g=0, valididx=1 << low3
            )
            expected_hit = 1
        elif rtype == "neighbor":
            neighbor_bit = (low3 + 1) % 8
            resp = _mode0_response(
                vpn, asid=satp_asid, perm_g=0, valididx=1 << neighbor_bit
            )
            expected_hit = 0
        else:
            resp = _mode0_response(
                vpn, asid=satp_asid, perm_g=0, valididx=0xFF
            )
            expected_hit = 1
        resp_obs = await env.deliver_response(resp, csr=csr, ready=0)
        post_start = len(env.history)
        await env.step(CycleInputs(csr=csr, ready=1))
        idle_issues = _issued_keys(env.history[post_start:])
        reoffer_start = len(env.history)
        await env.step(
            CycleInputs(
                csr=csr,
                ready=1,
                **{f"tlb_req_{lane}": _req(vpn, 0)},
            )
        )
        await env.step(CycleInputs(csr=csr, ready=1))
        reoffer_issues = _issued_keys(env.history[reoffer_start:])
        assert resp_obs.refill == expected_hit
        if expected_hit:
            assert (resp_obs.getGpa, resp_obs.fromHwPrefetch) == attrs
            expected_post = {"idle_issues": [], "reoffer_issues": [key]}
        elif sent:
            expected_post = {"idle_issues": [], "reoffer_issues": []}
        else:
            expected_post = {"idle_issues": [key], "reoffer_issues": []}
        actual_post = {
            "idle_issues": idle_issues,
            "reoffer_issues": reoffer_issues,
        }
        assert actual_post == expected_post
        if rtype == "wrong_asid":
            wrong_asid_expected.append({"refill": 0, **expected_post})
            wrong_asid_actual.append(
                {"refill": resp_obs.refill, **actual_post}
            )
        elif rtype == "global":
            global_expected.append(
                {
                    "refill": 1,
                    "getGpa": attrs[0],
                    "fromHwPrefetch": attrs[1],
                    **expected_post,
                }
            )
            global_actual.append(
                {
                    "refill": resp_obs.refill,
                    "getGpa": resp_obs.getGpa,
                    "fromHwPrefetch": resp_obs.fromHwPrefetch,
                    **actual_post,
                }
            )
        elif rtype == "correct":
            correct_expected.append(
                {
                    "refill": 1,
                    "getGpa": attrs[0],
                    "fromHwPrefetch": attrs[1],
                    **expected_post,
                }
            )
            correct_actual.append(
                {
                    "refill": resp_obs.refill,
                    "getGpa": resp_obs.getGpa,
                    "fromHwPrefetch": resp_obs.fromHwPrefetch,
                    **actual_post,
                }
            )
            valididx_expected.append(
                {
                    "refill": 1,
                    "getGpa": attrs[0],
                    "fromHwPrefetch": attrs[1],
                    **expected_post,
                }
            )
            valididx_actual.append(
                {
                    "refill": resp_obs.refill,
                    "getGpa": resp_obs.getGpa,
                    "fromHwPrefetch": resp_obs.fromHwPrefetch,
                    **actual_post,
                }
            )
        elif rtype == "neighbor":
            neighbor_expected.append({"refill": 0, **expected_post})
            neighbor_actual.append(
                {"refill": resp_obs.refill, **actual_post}
            )
        else:
            correct_expected.append(
                {
                    "refill": 1,
                    "getGpa": attrs[0],
                    "fromHwPrefetch": attrs[1],
                    **expected_post,
                }
            )
            correct_actual.append(
                {
                    "refill": resp_obs.refill,
                    "getGpa": resp_obs.getGpa,
                    "fromHwPrefetch": resp_obs.fromHwPrefetch,
                    **actual_post,
                }
            )
        if expected_hit:
            reissue_expected.append({"reissue_issues": [key]})
            reissue_actual.append({"reissue_issues": reoffer_issues})
            if not sent:
                unsent_hit_expected.append(
                    {
                        "refill": 1,
                        "pre_edge_candidate": key,
                        "released_issues_before_reoffer": [],
                    }
                )
                unsent_hit_actual.append(
                    {
                        "refill": resp_obs.refill,
                        "pre_edge_candidate": _pre_edge_key(resp_obs.result),
                        "released_issues_before_reoffer": idle_issues,
                    }
                )
                unsent_not_issued_expected.append(
                    {
                        "released_issues_before_reoffer": [],
                        "reoffer_issues": [key],
                    }
                )
                unsent_not_issued_actual.append(
                    {
                        "released_issues_before_reoffer": idle_issues,
                        "reoffer_issues": reoffer_issues,
                    }
                )
    ut_check(
        "M-RETURN-WRONG-ASID",
        expected=wrong_asid_expected,
        actual=wrong_asid_actual,
    )
    ut_check(
        "M-RETURN-CORRECT",
        expected=correct_expected,
        actual=correct_actual,
    )
    ut_check(
        "M-RETURN-REISSUE",
        expected=reissue_expected,
        actual=reissue_actual,
    )
    ut_check(
        "M-RETURN-GLOBAL",
        expected=global_expected,
        actual=global_actual,
    )
    ut_check(
        "M-RETURN-VALIDIDX-NEIGHBOR",
        expected=neighbor_expected,
        actual=neighbor_actual,
    )
    ut_check(
        "M-RETURN-VALIDIDX-CORRECT",
        expected=valididx_expected,
        actual=valididx_actual,
    )
    ut_check(
        "M-RETURN-UNSENT-HIT",
        expected=unsent_hit_expected,
        actual=unsent_hit_actual,
    )
    ut_check(
        "M-RETURN-UNSENT-NOT-ISSUED",
        expected=unsent_not_issued_expected,
        actual=unsent_not_issued_actual,
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH-CLEAR")
@pytest.mark.scenario("S-RESET-ASYNC")
@pytest.mark.asyncio
async def test_random_flush_reset_recovery_histories(uca_ptwfilter_entry_prefetch_env, ut_check, request):
    """Random occupancy mixes cancelled by flush or asynchronous reset.

    Expected: the pre-edge pending candidate stays visible at flush, old
    entries never issue after flush or reset, and a new key is accepted and
    issued once after recovery.  Compared each edge by env.step and the listed
    matrix units; completion by bounded recovery window and finish
    conservation.
    """
    env = uca_ptwfilter_entry_prefetch_env
    seed = _task_seed(request)
    rng = Random(seed * 1009 + 53)
    csr = env.set_csr(CSR_VALUES)
    events = ["flush", "flush", "reset", "reset"]
    rng.shuffle(events)
    flush_pre_expected, flush_pre_actual = [], []
    flush_old_expected, flush_old_actual = [], []
    flush_new_expected, flush_new_actual = [], []
    reset_clear_expected, reset_clear_actual = [], []
    reset_idle_expected, reset_idle_actual = [], []
    reset_new_expected, reset_new_actual = [], []
    for event in events:
        await env.reset()
        nkeys = rng.randrange(2, 4)
        lanes = [0, 1, 2]
        rng.shuffle(lanes)
        lanes = lanes[:nkeys]
        entries = []
        for lane in lanes:
            vpn = rng.randrange(0, 1 << 38)
            entries.append((lane, (vpn, 0)))
        entries_sorted = sorted(
            entries, key=lambda item: LANE_BASE_SLOT[item[0]]
        )
        old_vpns = {key[0] for _, key in entries}
        old_keys = {key for _, key in entries}
        for lane, key in entries:
            await env.step(
                CycleInputs(
                    csr=csr,
                    ready=0,
                    **{f"tlb_req_{lane}": _req(key[0], 0)},
                )
            )
        if event == "flush":
            issue_first = rng.randrange(2)
            if issue_first:
                await env.step(CycleInputs(csr=csr, ready=1))
            pending = entries_sorted[1:] if issue_first else entries_sorted
            expected_candidate = pending[0][1]
            flush_result = await env.step(
                CycleInputs(csr=csr, ready=0, flush=1)
            )
            post_start = len(env.history)
            await env.step(CycleInputs(csr=csr, ready=1))
            await env.step(CycleInputs(csr=csr, ready=1))
            new_vpn = _unique_vpn(rng, old_vpns)
            new_lane = rng.randrange(3)
            await env.step(
                CycleInputs(
                    csr=csr,
                    ready=1,
                    **{f"tlb_req_{new_lane}": _req(new_vpn, 0)},
                )
            )
            await env.step(CycleInputs(csr=csr, ready=1))
            await env.step(CycleInputs(csr=csr, ready=1))
            post_issues = _issued_keys(env.history[post_start:])
            new_key = (new_vpn, 0)
            flush_pre_expected.append(
                {"pre_edge_valid": 1, "pre_edge_key": expected_candidate}
            )
            flush_pre_actual.append(
                {
                    "pre_edge_valid": flush_result.actual.ptw_req_valid,
                    "pre_edge_key": _pre_edge_key(flush_result),
                }
            )
            flush_old_expected.append({"old_issues_after_flush": []})
            flush_old_actual.append(
                {
                    "old_issues_after_flush": [
                        key for key in post_issues if key in old_keys
                    ]
                }
            )
            flush_new_expected.append({"post_flush_issues": [new_key]})
            flush_new_actual.append({"post_flush_issues": post_issues})
            assert post_issues == [new_key]
        else:
            sent_count = rng.randrange(1, nkeys)
            for _ in range(sent_count):
                await env.step(CycleInputs(csr=csr, ready=1))
            reset_obs = await env.reset()
            post_start = len(env.history)
            ready_idle = await env.step(CycleInputs(csr=csr, ready=1))
            new_vpn = _unique_vpn(rng, old_vpns)
            new_lane = rng.randrange(3)
            await env.step(
                CycleInputs(
                    csr=csr,
                    ready=1,
                    **{f"tlb_req_{new_lane}": _req(new_vpn, 0)},
                )
            )
            await env.step(CycleInputs(csr=csr, ready=1))
            await env.step(CycleInputs(csr=csr, ready=1))
            post_issues = _issued_keys(env.history[post_start:])
            new_key = (new_vpn, 0)
            reset_clear_expected.append(
                {"during_reset_valid": 0, "old_issues_after_reset": []}
            )
            reset_clear_actual.append(
                {
                    "during_reset_valid": reset_obs.during_reset.ptw_req_valid,
                    "old_issues_after_reset": [
                        key for key in post_issues if key in old_keys
                    ],
                }
            )
            reset_idle_expected.append(
                {
                    "release_idle_valid": 0,
                    "ready_idle_valid": 0,
                    "ready_idle_handshakes": 0,
                }
            )
            reset_idle_actual.append(
                {
                    "release_idle_valid": reset_obs.idle.ptw_req_valid,
                    "ready_idle_valid": ready_idle.actual.ptw_req_valid,
                    "ready_idle_handshakes": int(ready_idle.issue_fired),
                }
            )
            reset_new_expected.append({"new_key_issues": [new_key]})
            reset_new_actual.append({"new_key_issues": post_issues})
            assert post_issues == [new_key]
    ut_check(
        "M-FLUSH-PRE-EDGE-CANDIDATE",
        expected=flush_pre_expected,
        actual=flush_pre_actual,
    )
    ut_check(
        "M-FLUSH-CLEAR-OLD",
        expected=flush_old_expected,
        actual=flush_old_actual,
    )
    ut_check(
        "M-FLUSH-RESUME-NEW",
        expected=flush_new_expected,
        actual=flush_new_actual,
    )
    ut_check(
        "M-RESET-ASYNC-CLEAR",
        expected=reset_clear_expected,
        actual=reset_clear_actual,
    )
    ut_check(
        "M-RESET-IDLE-AFTER-RELEASE",
        expected=reset_idle_expected,
        actual=reset_idle_actual,
    )
    ut_check(
        "M-RESET-NEW-ACCEPT",
        expected=reset_new_expected,
        actual=reset_new_actual,
    )
    report = await env.finish(observe_cycles=1, require_drained=False)
    assert report.conserved is True
