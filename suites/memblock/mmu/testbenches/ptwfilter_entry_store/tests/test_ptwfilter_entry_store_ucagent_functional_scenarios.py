"""Functional scenario tests for PTWFilterEntry_2.

Each test drives legal hardware transactions through the environment's public
API (offer_request / send_response / cycle / finish), compares observed output
snapshots against independent expectations derived from the confirmed contract
and input history, and settles all outstanding obligations before returning.
"""

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_entry_store.env.ucagent import CycleInputs, PTWResponse, TLBRequest


def _mode0_response(
    vpn,
    *,
    asid=3,
    tag_xor=0,
    level=0,
    n=0,
    perm_g=0,
    addr_low=0,
    valididx=None,
):
    """Build a mode-0 parent response whose tag covers vpn[37:3]."""
    if valididx is None:
        valididx = 1 << (vpn & 7)
    return PTWResponse(
        s2xlate=0,
        s1_entry_tag=((vpn >> 3) ^ tag_xor) & ((1 << 35) - 1),
        s1_entry_asid=asid,
        s1_entry_level=level,
        s1_entry_n=n,
        s1_entry_perm_g=perm_g,
        s1_addr_low=addr_low,
        s1_valididx=valididx,
    )


def _mode2_response(vpn, *, vmid=1, level=0, n=0):
    """Build a mode-2 parent response covering vpn[37:0]."""
    return PTWResponse(
        s2xlate=2,
        s2_entry_tag=vpn,
        s2_entry_vmid=vmid,
        s2_entry_n=n,
        s2_entry_level=level,
    )


def _handshakes(observations):
    """Return (vpn, s2xlate) for every valid&&ready sampling edge."""
    return [
        (obs.snapshot.vpn, obs.snapshot.s2xlate)
        for obs in observations
        if obs.snapshot.valid == 1 and obs.inputs.ready == 1
    ]


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-SAME-LANE-DUP")
async def test_alloc_same_lane_dup(uca_ptwfilter_entry_store_env, ut_check):
    """S-ALLOC-SAME-LANE-DUP / M-ALLOC-SAME-LANE.

    Same-lane duplicate input creates no second entry and handshakes once.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    a = TLBRequest(vpn=0x12340, s2xlate=0, getGpa=1, fromHwPrefetch=0)
    a_dup = TLBRequest(vpn=0x12340, s2xlate=0, getGpa=0, fromHwPrefetch=1)

    obs = []
    first = await env.offer_request(a, lane=0, ready=0)
    obs.append(first.observation)
    dup = await env.offer_request(a_dup, lane=0, ready=0)
    obs.append(dup.observation)
    for _ in range(3):
        obs.append(await env.cycle(CycleInputs(ready=1)))

    assert first.accepted is True
    assert dup.duplicate is True and dup.accepted is False
    ut_check(
        "M-ALLOC-SAME-LANE",
        expected=(a.key,),
        actual=tuple(_handshakes(obs)),
    )
    assert obs[-1].snapshot.valid == 0

    await env.send_response(_mode0_response(a.vpn), ready=0)
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-CROSS-LANE-DUP")
async def test_alloc_cross_lane_dup(uca_ptwfilter_entry_store_env, ut_check):
    """S-ALLOC-CROSS-LANE-DUP / M-ALLOC-CROSS-L1DUP, M-ALLOC-CROSS-L0DUP.

    Cross-lane duplicates are deduplicated globally without using the other
    lane's free slot; each key handshakes exactly once.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    a = TLBRequest(vpn=0x12340, s2xlate=0, getGpa=1, fromHwPrefetch=0)
    a_dup_l1 = TLBRequest(vpn=0x12340, s2xlate=0, getGpa=0, fromHwPrefetch=1)
    b = TLBRequest(vpn=0x23450, s2xlate=0, getGpa=0, fromHwPrefetch=1)
    b_dup_l0 = TLBRequest(vpn=0x23450, s2xlate=0, getGpa=1, fromHwPrefetch=0)

    obs1 = []
    obs1.append((await env.offer_request(a, lane=0, ready=0)).observation)
    dup1 = await env.offer_request(a_dup_l1, lane=1, ready=0)
    obs1.append(dup1.observation)
    for _ in range(3):
        obs1.append(await env.cycle(CycleInputs(ready=1)))
    assert dup1.duplicate is True and dup1.accepted is False
    ut_check(
        "M-ALLOC-CROSS-L1DUP",
        expected=(a.key,),
        actual=tuple(_handshakes(obs1)),
    )

    await env.reset()
    obs2 = []
    obs2.append((await env.offer_request(b, lane=1, ready=0)).observation)
    dup2 = await env.offer_request(b_dup_l0, lane=0, ready=0)
    obs2.append(dup2.observation)
    for _ in range(3):
        obs2.append(await env.cycle(CycleInputs(ready=1)))
    assert dup2.duplicate is True and dup2.accepted is False
    ut_check(
        "M-ALLOC-CROSS-L0DUP",
        expected=(b.key,),
        actual=tuple(_handshakes(obs2)),
    )

    await env.send_response(_mode0_response(b.vpn), ready=0)
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-SAME-PAGE-DIFF-MODE")
async def test_alloc_same_page_diff_mode(uca_ptwfilter_entry_store_env, ut_check):
    """S-ALLOC-SAME-PAGE-DIFF-MODE / M-ALLOC-DIFFMODE-ALLOC,
    M-ALLOC-DIFFMODE-RELEASE.

    Same vpn with different s2xlate stays as two separate entries that each
    handshake once and are independently matched and released.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3, hgatp_vmid=1)
    a0 = TLBRequest(vpn=0x12340, s2xlate=0, getGpa=1, fromHwPrefetch=0)
    a2 = TLBRequest(vpn=0x12340, s2xlate=2, getGpa=0, fromHwPrefetch=1)

    obs = []
    obs.append((await env.offer_request(a0, lane=0, ready=0)).observation)
    obs.append((await env.offer_request(a2, lane=0, ready=0)).observation)
    for _ in range(4):
        obs.append(await env.cycle(CycleInputs(ready=1)))
    ut_check(
        "M-ALLOC-DIFFMODE-ALLOC",
        expected=(a0.key, a2.key),
        actual=tuple(_handshakes(obs)),
    )

    r0 = await env.send_response(_mode0_response(a0.vpn), ready=0)
    r2 = await env.send_response(_mode2_response(a2.vpn, vmid=1), ready=0)
    r0_repeat = await env.send_response(_mode0_response(a0.vpn), ready=0)
    r2_repeat = await env.send_response(_mode2_response(a2.vpn, vmid=1), ready=0)
    ut_check(
        "M-ALLOC-DIFFMODE-RELEASE",
        expected=(1, 1, 0, 1, 0, 1, 0, 0),
        actual=(
            r0.returned,
            r0.observation.snapshot.getGpa,
            r0.observation.snapshot.fromHwPrefetch,
            r2.returned,
            r2.observation.snapshot.getGpa,
            r2.observation.snapshot.fromHwPrefetch,
            r0_repeat.returned,
            r2_repeat.returned,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-VPN-HIGHBIT")
async def test_alloc_vpn_highbit(uca_ptwfilter_entry_store_env, ut_check):
    """S-ALLOC-VPN-HIGHBIT / M-ALLOC-VPN-HIGH.

    Keys differing only in vpn[37] are not merged and each handshakes once
    with the full 38-bit vpn.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    x = TLBRequest(vpn=0x0000000001, s2xlate=0, getGpa=1, fromHwPrefetch=0)
    y = TLBRequest(vpn=0x2000000001, s2xlate=0, getGpa=0, fromHwPrefetch=1)

    obs = []
    obs.append((await env.offer_request(x, lane=0, ready=0)).observation)
    obs.append((await env.offer_request(y, lane=0, ready=0)).observation)
    for _ in range(4):
        obs.append(await env.cycle(CycleInputs(ready=1)))
    ut_check(
        "M-ALLOC-VPN-HIGH",
        expected=(x.key, y.key),
        actual=tuple(_handshakes(obs)),
    )

    await env.send_response(_mode0_response(x.vpn), ready=0)
    await env.send_response(_mode0_response(y.vpn), ready=0)
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CAP-LANE1-FILL-OVERFLOW")
async def test_cap_lane1_fill_overflow(uca_ptwfilter_entry_store_env, ut_check):
    """S-CAP-LANE1-FILL-OVERFLOW / M-CAP-L1-ACCEPT, M-CAP-L1-OVERFLOW,
    M-CAP-L1-ISOLATION.

    Lane 1 accepts four keys, suppresses the fifth, and leaves lane 0 usable
    with lane-0 slot order ahead of group-1 slots.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    keys = [
        TLBRequest(
            vpn=0x70000 + i * 0x1000,
            s2xlate=0,
            getGpa=i & 1,
            fromHwPrefetch=(i >> 1) & 1,
        )
        for i in range(5)
    ]
    l5 = TLBRequest(vpn=0x80000, s2xlate=0, getGpa=1, fromHwPrefetch=1)

    obs = []
    for key in keys:
        obs.append((await env.offer_request(key, lane=1, ready=0)).observation)
    obs.append((await env.offer_request(l5, lane=0, ready=0)).observation)
    for _ in range(6):
        obs.append(await env.cycle(CycleInputs(ready=1)))

    handshakes = _handshakes(obs)
    group1_keys = [key.key for key in keys[:4]]
    ut_check(
        "M-CAP-L1-ACCEPT",
        expected=tuple(group1_keys),
        actual=tuple(item for item in handshakes if item in group1_keys),
    )
    ut_check(
        "M-CAP-L1-OVERFLOW",
        expected=0,
        actual=handshakes.count(keys[4].key),
    )
    ut_check(
        "M-CAP-L1-ISOLATION",
        expected=(l5.key,) + tuple(group1_keys),
        actual=tuple(handshakes),
    )

    for key in keys[:4] + [l5]:
        await env.send_response(_mode0_response(key.vpn), ready=0)
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CAP-LOWEST-FREE")
async def test_cap_lowest_free(uca_ptwfilter_entry_store_env, ut_check):
    """S-CAP-LOWEST-FREE / M-CAP-LOWEST-SLOT, M-CAP-REUSE-ORDER.

    After releasing slots 0 and 1, E and F reuse those lowest free slots and
    drain in slot order E,F,C,D.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    a = TLBRequest(vpn=0x10000, s2xlate=0, getGpa=1, fromHwPrefetch=0)
    b = TLBRequest(vpn=0x11000, s2xlate=0, getGpa=0, fromHwPrefetch=1)
    c = TLBRequest(vpn=0x12000, s2xlate=0, getGpa=1, fromHwPrefetch=1)
    d = TLBRequest(vpn=0x13000, s2xlate=0, getGpa=0, fromHwPrefetch=0)
    e = TLBRequest(vpn=0x14000, s2xlate=0, getGpa=1, fromHwPrefetch=0)
    f = TLBRequest(vpn=0x15000, s2xlate=0, getGpa=0, fromHwPrefetch=1)

    for key in (a, b, c, d):
        await env.offer_request(key, lane=0, ready=0)
    ra = await env.send_response(_mode0_response(a.vpn), ready=0)
    rb = await env.send_response(_mode0_response(b.vpn), ready=0)
    assert ra.returned == 1 and rb.returned == 1
    for key in (e, f):
        await env.offer_request(key, lane=0, ready=0)

    obs = []
    for _ in range(6):
        obs.append(await env.cycle(CycleInputs(ready=1)))
    handshakes = _handshakes(obs)
    ut_check(
        "M-CAP-LOWEST-SLOT",
        expected=(e.key, f.key),
        actual=tuple(handshakes[:2]),
    )
    ut_check(
        "M-CAP-REUSE-ORDER",
        expected=(e.key, f.key, c.key, d.key),
        actual=tuple(handshakes),
    )

    for key in (c, d, e, f):
        await env.send_response(_mode0_response(key.vpn), ready=0)
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CAP-SAME-CYCLE-RELEASE-RETRY")
async def test_cap_same_cycle_release_retry(uca_ptwfilter_entry_store_env, ut_check):
    """S-CAP-SAME-CYCLE-RELEASE-RETRY / M-CAP-SC-SUPPRESS, M-CAP-SC-RETRY.

    A same-cycle release does not free the full group for a new key; the next
    cycle retry is accepted and drains as E,B,C,D.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    a = TLBRequest(vpn=0x10000, s2xlate=0, getGpa=1, fromHwPrefetch=0)
    b = TLBRequest(vpn=0x11000, s2xlate=0, getGpa=0, fromHwPrefetch=1)
    c = TLBRequest(vpn=0x12000, s2xlate=0, getGpa=1, fromHwPrefetch=1)
    d = TLBRequest(vpn=0x13000, s2xlate=0, getGpa=0, fromHwPrefetch=0)
    e = TLBRequest(vpn=0x14000, s2xlate=0, getGpa=1, fromHwPrefetch=0)

    for key in (a, b, c, d):
        await env.offer_request(key, lane=0, ready=0)

    same_cycle = await env.send_response(
        _mode0_response(a.vpn), ready=0, req0=e
    )
    assert same_cycle.returned == 1
    retry = await env.offer_request(e, lane=0, ready=0)

    obs = []
    for _ in range(6):
        obs.append(await env.cycle(CycleInputs(ready=1)))

    ut_check(
        "M-CAP-SC-SUPPRESS",
        expected=(1, b.vpn, b.s2xlate),
        actual=(
            retry.observation.snapshot.valid,
            retry.observation.snapshot.vpn,
            retry.observation.snapshot.s2xlate,
        ),
    )
    ut_check(
        "M-CAP-SC-RETRY",
        expected=(e.key, b.key, c.key, d.key),
        actual=tuple(_handshakes(obs)),
    )

    for key in (b, c, d, e):
        await env.send_response(_mode0_response(key.vpn), ready=0)
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-WAIT-RESELECT")
async def test_issue_wait_reselect(uca_ptwfilter_entry_store_env, ut_check):
    """S-ISSUE-WAIT-RESELECT / M-ISSUE-WAIT-NOHS, M-ISSUE-RESELECT,
    M-ISSUE-ORDER-BA.

    A lower-slot request reselects the pending candidate; ready=0 never
    handshakes and ready=1 drains B then A once each.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    a = TLBRequest(vpn=0x40000, s2xlate=0)
    b = TLBRequest(vpn=0x10000, s2xlate=0)

    oa = await env.offer_request(a, lane=1, ready=0)
    ob = await env.offer_request(b, lane=0, ready=0)
    hold = await env.cycle(CycleInputs(ready=0))
    wait_obs = [ob.observation, hold]
    assert oa.observation.snapshot.valid == 0

    drain = []
    for _ in range(4):
        drain.append(await env.cycle(CycleInputs(ready=1)))

    ut_check(
        "M-ISSUE-WAIT-NOHS",
        expected=((1, 1), 0),
        actual=(
            tuple(obs.snapshot.valid for obs in wait_obs),
            len(_handshakes(wait_obs)),
        ),
    )
    ut_check(
        "M-ISSUE-RESELECT",
        expected=((1, a.vpn, a.s2xlate), (1, b.vpn, b.s2xlate)),
        actual=(
            (
                ob.observation.snapshot.valid,
                ob.observation.snapshot.vpn,
                ob.observation.snapshot.s2xlate,
            ),
            (hold.snapshot.valid, hold.snapshot.vpn, hold.snapshot.s2xlate),
        ),
    )
    ut_check(
        "M-ISSUE-ORDER-BA",
        expected=((b.key, a.key), 0),
        actual=(tuple(_handshakes(drain)), drain[-1].snapshot.valid),
    )

    await env.send_response(_mode0_response(a.vpn), ready=0)
    await env.send_response(_mode0_response(b.vpn), ready=0)
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-DUP-WHILE-UNRETURNED")
async def test_issue_dup_while_unreturned(uca_ptwfilter_entry_store_env, ut_check):
    """S-ISSUE-DUP-WHILE-UNRETURNED / M-ISSUE-DUP-NORETURN.

    Repeated same-key input while the issued entry is unreturned creates no
    second handshake or pending valid entry; the response then settles it.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    a = TLBRequest(vpn=0x12340, s2xlate=0, getGpa=1, fromHwPrefetch=0)
    a_rev = TLBRequest(vpn=0x12340, s2xlate=0, getGpa=0, fromHwPrefetch=1)

    obs = []
    obs.append((await env.offer_request(a, lane=0, ready=1)).observation)
    first_issue = await env.cycle(CycleInputs(ready=1))
    obs.append(first_issue)
    assert first_issue.snapshot.valid == 1 and first_issue.snapshot.vpn == a.vpn

    dup_obs = []
    dup0 = await env.offer_request(a, lane=0, ready=1)
    dup_obs.append(dup0.observation)
    dup1 = await env.offer_request(a_rev, lane=1, ready=1)
    dup_obs.append(dup1.observation)
    dup_obs.append(await env.cycle(CycleInputs(ready=1)))
    assert dup0.duplicate is True and dup0.accepted is False
    assert dup1.duplicate is True and dup1.accepted is False

    ut_check(
        "M-ISSUE-DUP-NORETURN",
        expected=((a.key,), (0, 0, 0)),
        actual=(
            tuple(_handshakes(obs + dup_obs)),
            tuple(obs_item.snapshot.valid for obs_item in dup_obs),
        ),
    )

    settled = await env.send_response(_mode0_response(a.vpn), ready=0)
    assert settled.returned == 1
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-RETURN-MODE0-GLOBAL")
async def test_return_mode0_global(uca_ptwfilter_entry_store_env, ut_check):
    """S-RETURN-MODE0-GLOBAL / M-RETURN-GLOBAL.

    perm_g=1 exempts a wrong ASID and releases the entry; repeat misses.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    g = TLBRequest(vpn=0x12342, s2xlate=0, getGpa=0, fromHwPrefetch=1)

    obs = []
    obs.append((await env.offer_request(g, lane=0, ready=1)).observation)
    handshake_g = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake_g)
    assert handshake_g.snapshot.valid == 1 and handshake_g.snapshot.vpn == g.vpn

    response = _mode0_response(g.vpn, asid=4, perm_g=1)
    first = await env.send_response(response, ready=0)
    repeat = await env.send_response(response, ready=0)
    ut_check(
        "M-RETURN-GLOBAL",
        expected=(1, 0, 1, 0),
        actual=(
            first.returned,
            first.observation.snapshot.getGpa,
            first.observation.snapshot.fromHwPrefetch,
            repeat.returned,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-RETURN-MODE0-TAG-LEVEL0")
async def test_return_mode0_tag_level0(uca_ptwfilter_entry_store_env, ut_check):
    """S-RETURN-MODE0-TAG-LEVEL0 / M-RETURN-TAG-WRONG, M-RETURN-TAG-OK.

    Flipping any tag comparison interval misses and keeps the entry; the
    correct tag matches, returns attributes and releases.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    t = TLBRequest(vpn=0x12342, s2xlate=0, getGpa=1, fromHwPrefetch=0)

    obs = []
    obs.append((await env.offer_request(t, lane=0, ready=1)).observation)
    handshake_t = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake_t)
    assert handshake_t.snapshot.valid == 1 and handshake_t.snapshot.vpn == t.vpn

    negatives = []
    for bit in (34, 28, 20, 10, 2):
        response = _mode0_response(t.vpn, asid=3, tag_xor=(1 << bit))
        negatives.append(await env.send_response(response, ready=0))
    positive = await env.send_response(_mode0_response(t.vpn, asid=3), ready=0)
    positive_repeat = await env.send_response(
        _mode0_response(t.vpn, asid=3), ready=0
    )
    ut_check(
        "M-RETURN-TAG-WRONG",
        expected=(0, 0, 0, 0, 0),
        actual=tuple(outcome.returned for outcome in negatives),
    )
    ut_check(
        "M-RETURN-TAG-OK",
        expected=(1, 1, 0, 0),
        actual=(
            positive.returned,
            positive.observation.snapshot.getGpa,
            positive.observation.snapshot.fromHwPrefetch,
            positive_repeat.returned,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-RETURN-MODE0-VALIDIDX")
async def test_return_mode0_valididx(uca_ptwfilter_entry_store_env, ut_check):
    """S-RETURN-MODE0-VALIDIDX / M-RETURN-VIDX-NEIGHBOR, M-RETURN-VIDX-OK.

    Neighbor valididx bits without the target bit miss; setting the target
    bit matches, returns attributes and releases.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    v = TLBRequest(vpn=0x12342, s2xlate=0, getGpa=1, fromHwPrefetch=0)

    obs = []
    obs.append((await env.offer_request(v, lane=0, ready=1)).observation)
    handshake_v = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake_v)
    assert handshake_v.snapshot.valid == 1 and handshake_v.snapshot.vpn == v.vpn

    negative = await env.send_response(
        _mode0_response(v.vpn, asid=3, valididx=(1 << 1) | (1 << 3)),
        ready=0,
    )
    positive_response = _mode0_response(v.vpn, asid=3, valididx=(1 << 2))
    positive = await env.send_response(positive_response, ready=0)
    repeat = await env.send_response(positive_response, ready=0)
    ut_check(
        "M-RETURN-VIDX-NEIGHBOR",
        expected=0,
        actual=negative.returned,
    )
    ut_check(
        "M-RETURN-VIDX-OK",
        expected=(1, 1, 0, 0),
        actual=(
            positive.returned,
            positive.observation.snapshot.getGpa,
            positive.observation.snapshot.fromHwPrefetch,
            repeat.returned,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-RETURN-RELEASE-UNSENT-RETRY")
async def test_return_release_unsent_retry(uca_ptwfilter_entry_store_env, ut_check):
    """S-RETURN-RELEASE-UNSENT-RETRY / M-RETURN-UNSENT-RELEASE,
    M-RETURN-UNSENT-NOISSUE, M-RETURN-REISSUE.

    An unsent entry is matched and released with its attributes; it never
    issues afterward, and re-offering the key handshakes once with new attrs.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    u = TLBRequest(vpn=0x24680, s2xlate=0, getGpa=0, fromHwPrefetch=1)
    u_new = TLBRequest(vpn=0x24680, s2xlate=0, getGpa=1, fromHwPrefetch=0)

    await env.offer_request(u, lane=0, ready=0)
    released = await env.send_response(_mode0_response(u.vpn), ready=0)
    post_release = await env.cycle(CycleInputs(ready=0))
    pulse = await env.cycle(CycleInputs(ready=1))

    ut_check(
        "M-RETURN-UNSENT-RELEASE",
        expected=(1, 0, 1),
        actual=(
            released.returned,
            released.observation.snapshot.getGpa,
            released.observation.snapshot.fromHwPrefetch,
        ),
    )
    ut_check(
        "M-RETURN-UNSENT-NOISSUE",
        expected=(0, 0),
        actual=(
            pulse.snapshot.valid,
            len(_handshakes([post_release, pulse])),
        ),
    )

    post_reissue_obs = []
    post_reissue_obs.append(
        (await env.offer_request(u_new, lane=0, ready=1)).observation
    )
    for _ in range(3):
        post_reissue_obs.append(await env.cycle(CycleInputs(ready=1)))
    new_resp = await env.send_response(_mode0_response(u.vpn), ready=0)
    new_resp_repeat = await env.send_response(_mode0_response(u.vpn), ready=0)
    ut_check(
        "M-RETURN-REISSUE",
        expected=((u.key,), 1, 1, 0, 0),
        actual=(
            tuple(_handshakes(post_reissue_obs)),
            new_resp.returned,
            new_resp.observation.snapshot.getGpa,
            new_resp.observation.snapshot.fromHwPrefetch,
            new_resp_repeat.returned,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-RETURN-RELEASE-AT-EDGE")
async def test_return_release_at_edge(uca_ptwfilter_entry_store_env, ut_check):
    """S-RETURN-RELEASE-AT-EDGE / M-RETURN-EDGE-REFILL, M-RETURN-EDGE-DROP.

    The first matching edge returns attributes and releases the entry; the
    adjacent cycle with the same response misses.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    r = TLBRequest(vpn=0x12342, s2xlate=0, getGpa=1, fromHwPrefetch=0)

    obs = []
    obs.append((await env.offer_request(r, lane=0, ready=1)).observation)
    handshake_r = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake_r)
    assert handshake_r.snapshot.valid == 1 and handshake_r.snapshot.vpn == r.vpn

    response = _mode0_response(r.vpn)
    first = await env.send_response(response, ready=0)
    second = await env.send_response(response, ready=0)
    ut_check(
        "M-RETURN-EDGE-REFILL",
        expected=(1, 1, 0),
        actual=(
            first.returned,
            first.observation.snapshot.getGpa,
            first.observation.snapshot.fromHwPrefetch,
        ),
    )
    ut_check(
        "M-RETURN-EDGE-DROP",
        expected=0,
        actual=second.returned,
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-STAGE-MODE2-S2-TAG-MISMATCH")
async def test_stage_mode2_s2_tag_mismatch(uca_ptwfilter_entry_store_env, ut_check):
    """S-STAGE-MODE2-S2-TAG-MISMATCH / M-STAGE-S2TAG-MISMATCH,
    M-STAGE-S2TAG-OK.

    Flipping any secondary tag interval misses and keeps the entry; restoring
    the correct tag matches, returns attributes and releases.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(hgatp_vmid=1)
    m2 = TLBRequest(vpn=0x0000000300, s2xlate=2, getGpa=0, fromHwPrefetch=1)

    obs = []
    obs.append((await env.offer_request(m2, lane=0, ready=1)).observation)
    handshake_m2 = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake_m2)
    assert handshake_m2.snapshot.valid == 1 and handshake_m2.snapshot.vpn == m2.vpn

    negatives = []
    for bit in (37, 26, 17, 8):
        response = PTWResponse(
            s2xlate=2,
            s2_entry_tag=m2.vpn ^ (1 << bit),
            s2_entry_vmid=1,
            s2_entry_n=0,
            s2_entry_level=0,
        )
        negatives.append(await env.send_response(response, ready=0))
    positive = await env.send_response(_mode2_response(m2.vpn, vmid=1), ready=0)
    positive_repeat = await env.send_response(
        _mode2_response(m2.vpn, vmid=1), ready=0
    )
    ut_check(
        "M-STAGE-S2TAG-MISMATCH",
        expected=(0, 0, 0, 0),
        actual=tuple(outcome.returned for outcome in negatives),
    )
    ut_check(
        "M-STAGE-S2TAG-OK",
        expected=(1, 0, 1, 0),
        actual=(
            positive.returned,
            positive.observation.snapshot.getGpa,
            positive.observation.snapshot.fromHwPrefetch,
            positive_repeat.returned,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-STAGE-MODE2-VMID-MISMATCH")
async def test_stage_mode2_vmid_mismatch(uca_ptwfilter_entry_store_env, ut_check):
    """S-STAGE-MODE2-VMID-MISMATCH / M-STAGE-VMID-MISMATCH,
    M-STAGE-VMID-OK.

    A VMID mismatch misses and keeps the entry; restoring VMID=1 matches,
    returns attributes and releases.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(hgatp_vmid=1)
    m3 = TLBRequest(vpn=0x0000000300, s2xlate=2, getGpa=1, fromHwPrefetch=1)

    obs = []
    obs.append((await env.offer_request(m3, lane=0, ready=1)).observation)
    handshake_m3 = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake_m3)
    assert handshake_m3.snapshot.valid == 1 and handshake_m3.snapshot.vpn == m3.vpn

    wrong = await env.send_response(_mode2_response(m3.vpn, vmid=2), ready=0)
    right = await env.send_response(_mode2_response(m3.vpn, vmid=1), ready=0)
    right_repeat = await env.send_response(
        _mode2_response(m3.vpn, vmid=1), ready=0
    )
    ut_check(
        "M-STAGE-VMID-MISMATCH",
        expected=0,
        actual=wrong.returned,
    )
    ut_check(
        "M-STAGE-VMID-OK",
        expected=(1, 1, 1, 0),
        actual=(
            right.returned,
            right.observation.snapshot.getGpa,
            right.observation.snapshot.fromHwPrefetch,
            right_repeat.returned,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-STAGE-MULTIHIT-LOWEST")
async def test_stage_multihit_lowest(uca_ptwfilter_entry_store_env, ut_check):
    """S-STAGE-MULTIHIT-LOWEST / M-STAGE-MH-GPA, M-STAGE-MH-PREFETCH,
    M-STAGE-MH-RELEASE.

    A mode-2 level-2 response hits A and B in slots 1 and 2, returns the
    lowest matching slot attributes, releases both hits, keeps N in slot 0.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(hgatp_vmid=1, satp_asid=3)
    n = TLBRequest(vpn=0x00000800, s2xlate=0, getGpa=0, fromHwPrefetch=1)
    a = TLBRequest(vpn=0x00001000, s2xlate=2, getGpa=1, fromHwPrefetch=0)
    b = TLBRequest(vpn=0x00002000, s2xlate=2, getGpa=0, fromHwPrefetch=1)
    for key in (n, a, b):
        await env.offer_request(key, lane=0, ready=0)

    response2 = _mode2_response(0, vmid=1, level=2, n=0)
    first = await env.send_response(response2, ready=0)
    assert first.returned == 1
    repeat = await env.send_response(response2, ready=0)
    final = await env.send_response(_mode0_response(n.vpn), ready=0)

    ut_check(
        "M-STAGE-MH-GPA",
        expected=1,
        actual=first.observation.snapshot.getGpa,
    )
    ut_check(
        "M-STAGE-MH-PREFETCH",
        expected=0,
        actual=first.observation.snapshot.fromHwPrefetch,
    )
    ut_check(
        "M-STAGE-MH-RELEASE",
        expected=(0, 1, 0, 1),
        actual=(
            repeat.returned,
            final.returned,
            final.observation.snapshot.getGpa,
            final.observation.snapshot.fromHwPrefetch,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CLEAR-FLUSH-SENT-AND-PENDING")
async def test_clear_flush_sent_and_pending(uca_ptwfilter_entry_store_env, ut_check):
    """S-CLEAR-FLUSH-SENT-AND-PENDING / M-CLEAR-FLUSH-SENT,
    M-CLEAR-FLUSH-PEND, M-CLEAR-FLUSH-RESENT.

    Flush clears both a sent and a pending entry; the old response no longer
    matches and the same key can be re-offered and handshake once.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    a1 = TLBRequest(vpn=0x51000, s2xlate=0, getGpa=1, fromHwPrefetch=0)
    b1 = TLBRequest(vpn=0x52000, s2xlate=0, getGpa=0, fromHwPrefetch=1)

    obs = []
    obs.append((await env.offer_request(a1, lane=0, ready=1)).observation)
    handshake_a1 = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake_a1)
    assert handshake_a1.snapshot.valid == 1 and handshake_a1.snapshot.vpn == a1.vpn

    obs.append((await env.offer_request(b1, lane=0, ready=0)).observation)
    pending_obs = await env.cycle(CycleInputs(ready=0))
    obs.append(pending_obs)
    assert pending_obs.snapshot.valid == 1 and pending_obs.snapshot.vpn == b1.vpn

    flush_obs = await env.cycle(CycleInputs(flush=1, ready=0))
    obs.append(flush_obs)
    assert flush_obs.snapshot.valid == 1 and flush_obs.snapshot.vpn == b1.vpn

    post_flush = await env.cycle(CycleInputs(ready=0))
    obs.append(post_flush)
    assert post_flush.snapshot.valid == 0

    old_resp = await env.send_response(_mode0_response(a1.vpn), ready=0)
    obs.append(old_resp.observation)

    post_flush_obs = []
    re_offer = await env.offer_request(a1, lane=0, ready=1)
    post_flush_obs.append(re_offer.observation)
    for _ in range(3):
        post_flush_obs.append(await env.cycle(CycleInputs(ready=1)))

    ut_check(
        "M-CLEAR-FLUSH-SENT",
        expected=0,
        actual=old_resp.returned,
    )
    ut_check(
        "M-CLEAR-FLUSH-PEND",
        expected=0,
        actual=sum(1 for hs in _handshakes(obs + post_flush_obs) if hs == b1.key),
    )
    ut_check(
        "M-CLEAR-FLUSH-RESENT",
        expected=(a1.key,),
        actual=tuple(_handshakes(post_flush_obs)),
    )

    await env.send_response(_mode0_response(a1.vpn), ready=0)
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CLEAR-RESET-BETWEEN-EDGES")
async def test_clear_reset_between_edges(uca_ptwfilter_entry_store_env, ut_check):
    """S-CLEAR-RESET-BETWEEN-EDGES / M-CLEAR-RST-ASYNC, M-CLEAR-RST-IDLE,
    M-CLEAR-RST-NEW.

    Raising async reset between edges clears valid before the next rising
    edge, the release idle cycle has no request, and a new key handshakes once.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    p2 = TLBRequest(vpn=0x53000, s2xlate=0, getGpa=1, fromHwPrefetch=0)
    n2 = TLBRequest(vpn=0x54000, s2xlate=0, getGpa=0, fromHwPrefetch=1)

    obs = []
    obs.append((await env.offer_request(p2, lane=0, ready=0)).observation)
    pre_reset = await env.cycle(CycleInputs(ready=0))
    obs.append(pre_reset)
    assert pre_reset.snapshot.valid == 1 and pre_reset.snapshot.vpn == p2.vpn

    async_reset = await env.cycle(CycleInputs(reset=1, ready=0))
    obs.append(async_reset)
    hold_reset = await env.cycle(CycleInputs(reset=1, ready=0))
    obs.append(hold_reset)
    release_idle = await env.cycle(CycleInputs(reset=0, ready=0))
    obs.append(release_idle)
    idle_obs = await env.cycle(CycleInputs(ready=0))
    obs.append(idle_obs)

    post_reset_obs = []
    n2_offer = await env.offer_request(n2, lane=0, ready=1)
    post_reset_obs.append(n2_offer.observation)
    for _ in range(3):
        post_reset_obs.append(await env.cycle(CycleInputs(ready=1)))

    ut_check(
        "M-CLEAR-RST-ASYNC",
        expected=(0, 0),
        actual=(
            async_reset.snapshot.valid,
            sum(1 for hs in _handshakes(obs + post_reset_obs) if hs == p2.key),
        ),
    )
    ut_check(
        "M-CLEAR-RST-IDLE",
        expected=(0, 0),
        actual=(release_idle.snapshot.valid, idle_obs.snapshot.valid),
    )
    ut_check(
        "M-CLEAR-RST-NEW",
        expected=(n2.key,),
        actual=tuple(_handshakes(post_reset_obs)),
    )

    await env.send_response(_mode0_response(n2.vpn), ready=0)
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CLEAR-RESET-SENT")
async def test_clear_reset_sent(uca_ptwfilter_entry_store_env, ut_check):
    """S-CLEAR-RESET-SENT / M-CLEAR-RST-SENT, M-CLEAR-RST-REISSUE.

    Async reset clears a sent entry so the old response no longer matches;
    re-offering the same key handshakes once and later returns new attributes.
    """
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    a2 = TLBRequest(vpn=0x55000, s2xlate=0, getGpa=1, fromHwPrefetch=0)
    a2_new = TLBRequest(vpn=0x55000, s2xlate=0, getGpa=0, fromHwPrefetch=1)

    obs = []
    obs.append((await env.offer_request(a2, lane=0, ready=1)).observation)
    handshake_a2 = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake_a2)
    assert handshake_a2.snapshot.valid == 1 and handshake_a2.snapshot.vpn == a2.vpn

    async_reset = await env.cycle(CycleInputs(reset=1, ready=1))
    obs.append(async_reset)
    hold_reset = await env.cycle(CycleInputs(reset=1, ready=1))
    obs.append(hold_reset)
    release_idle = await env.cycle(CycleInputs(reset=0, ready=0))
    obs.append(release_idle)
    assert release_idle.snapshot.valid == 0

    old_resp = await env.send_response(_mode0_response(a2.vpn), ready=0)
    obs.append(old_resp.observation)

    post_reset_obs = []
    re_offer = await env.offer_request(a2_new, lane=0, ready=1)
    post_reset_obs.append(re_offer.observation)
    for _ in range(3):
        post_reset_obs.append(await env.cycle(CycleInputs(ready=1)))

    ut_check(
        "M-CLEAR-RST-SENT",
        expected=(0, 0),
        actual=(async_reset.snapshot.valid, old_resp.returned),
    )
    new_resp = await env.send_response(_mode0_response(a2.vpn), ready=0)
    ut_check(
        "M-CLEAR-RST-REISSUE",
        expected=((a2.key,), 1, 0, 1),
        actual=(
            tuple(_handshakes(post_reset_obs)),
            new_resp.returned,
            new_resp.observation.snapshot.getGpa,
            new_resp.observation.snapshot.fromHwPrefetch,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0
