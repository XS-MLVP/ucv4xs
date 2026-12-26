"""Basic real-DUT transaction API scenarios for PTWFilterEntry_2.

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


def _mode2_response(vpn, *, vmid=1, level=0, n=0, s1_wrong=False):
    """Build a mode-2 response; optionally poison every mode-1 field."""
    fields = dict(
        s2xlate=2,
        s2_entry_tag=vpn,
        s2_entry_vmid=vmid,
        s2_entry_n=n,
        s2_entry_level=level,
    )
    if s1_wrong:
        fields.update(
            s1_entry_tag=(1 << 35) - 1,
            s1_entry_asid=0,
            s1_entry_vmid=0,
            s1_entry_level=2,
            s1_entry_n=1,
            s1_addr_low=7,
            s1_valididx=0,
        )
    return PTWResponse(**fields)


def _handshakes(observations):
    """Return (vpn, s2xlate) for every valid&&ready sampling edge."""
    return [
        (obs.snapshot.vpn, obs.snapshot.s2xlate)
        for obs in observations
        if obs.snapshot.valid == 1 and obs.inputs.ready == 1
    ]


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-FIRST-ATTR")
async def test_alloc_first_attr(uca_ptwfilter_entry_store_env, ut_check):
    """Deduplicate on (vpn, s2xlate) and keep the first request attributes."""
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    a = TLBRequest(vpn=0x12340, s2xlate=0, getGpa=1, fromHwPrefetch=0)
    b = TLBRequest(vpn=0x23450, s2xlate=0, getGpa=0, fromHwPrefetch=1)
    a_dup = TLBRequest(vpn=a.vpn, s2xlate=0, getGpa=0, fromHwPrefetch=1)
    b_dup = TLBRequest(vpn=b.vpn, s2xlate=0, getGpa=1, fromHwPrefetch=0)

    obs = []
    obs.append((await env.offer_request(a, lane=0, ready=1)).observation)
    obs.append((await env.offer_request(b, lane=0, ready=1)).observation)
    obs.append((await env.offer_request(a_dup, lane=0, ready=1)).observation)
    obs.append((await env.offer_request(b_dup, lane=1, ready=1)).observation)

    ut_check(
        "M-ALLOC-FIRST-COUNT",
        expected=(a.key, b.key),
        actual=tuple(_handshakes(obs)),
    )

    ra = await env.send_response(_mode0_response(a.vpn), ready=0)
    rb = await env.send_response(_mode0_response(b.vpn), ready=0)
    ut_check(
        "M-ALLOC-FIRST-GPA",
        expected=(1, 0),
        actual=(
            ra.observation.snapshot.getGpa,
            rb.observation.snapshot.getGpa,
        ),
    )
    ut_check(
        "M-ALLOC-FIRST-PREFETCH",
        expected=(0, 1),
        actual=(
            ra.observation.snapshot.fromHwPrefetch,
            rb.observation.snapshot.fromHwPrefetch,
        ),
    )
    ra_repeat = await env.send_response(_mode0_response(a.vpn), ready=0)
    rb_repeat = await env.send_response(_mode0_response(b.vpn), ready=0)
    assert ra_repeat.returned == 0 and rb_repeat.returned == 0
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-NEW-ALLOC-TIMING")
async def test_issue_new_alloc_timing(uca_ptwfilter_entry_store_env, ut_check):
    """A new allocation is only issued after its allocation edge."""
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    b = TLBRequest(vpn=0x10000, s2xlate=0)
    a = TLBRequest(vpn=0x40000, s2xlate=0)

    obs = []
    obs.append((await env.offer_request(b, lane=0, ready=1)).observation)
    obs.append((await env.offer_request(a, lane=1, ready=1)).observation)
    obs.append(await env.cycle(CycleInputs(ready=1)))
    obs.append(await env.cycle(CycleInputs(ready=1)))

    handshake_cycles = [
        index
        for index, obs_item in enumerate(obs)
        if obs_item.snapshot.valid == 1 and obs_item.inputs.ready == 1
    ]
    ut_check("M-ISSUE-NEW-NEXT", expected=(1, 2), actual=tuple(handshake_cycles))
    ut_check(
        "M-ISSUE-TIMING-SEQ",
        expected=(b.key, a.key),
        actual=tuple(_handshakes(obs)),
    )

    await env.send_response(_mode0_response(b.vpn), ready=0)
    await env.send_response(_mode0_response(a.vpn), ready=0)
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CAP-LANE0-FILL-OVERFLOW")
async def test_cap_lane0_fill_overflow(uca_ptwfilter_entry_store_env, ut_check):
    """Lane 0 holds four keys, suppresses the fifth, and leaves lane 1 usable."""
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    keys = [
        TLBRequest(
            vpn=0x10000 + i * 0x1000,
            s2xlate=0,
            getGpa=i & 1,
            fromHwPrefetch=(i >> 1) & 1,
        )
        for i in range(5)
    ]
    k5 = TLBRequest(vpn=0x60000, s2xlate=0, getGpa=1, fromHwPrefetch=1)

    obs = []
    for key in keys:
        obs.append((await env.offer_request(key, lane=0, ready=0)).observation)
    obs.append((await env.offer_request(k5, lane=1, ready=0)).observation)
    for _ in range(6):
        obs.append(await env.cycle(CycleInputs(ready=1)))

    handshakes = _handshakes(obs)
    group0_keys = [key.key for key in keys[:4]]
    ut_check(
        "M-CAP-L0-ACCEPT",
        expected=tuple(group0_keys),
        actual=tuple(item for item in handshakes if item in group0_keys),
    )
    ut_check(
        "M-CAP-L0-OVERFLOW",
        expected=0,
        actual=handshakes.count(keys[4].key),
    )
    ut_check(
        "M-CAP-L0-ISOLATION",
        expected=tuple(group0_keys) + (k5.key,),
        actual=tuple(handshakes),
    )

    for key in keys[:4] + [k5]:
        await env.send_response(_mode0_response(key.vpn), ready=0)
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-RETURN-MODE0-ASID")
async def test_return_mode0_asid(uca_ptwfilter_entry_store_env, ut_check):
    """Mode-0 ASID matching rejects wrong and high-bit ASID, then hits."""
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    a = TLBRequest(vpn=0x12342, s2xlate=0, getGpa=1, fromHwPrefetch=0)

    obs = [(await env.offer_request(a, lane=0, ready=1)).observation]
    obs.append(await env.cycle(CycleInputs(ready=1)))
    assert _handshakes(obs) == [a.key]

    wrong_low = await env.send_response(_mode0_response(a.vpn, asid=4), ready=0)
    wrong_high = await env.send_response(
        _mode0_response(a.vpn, asid=0x8003), ready=0
    )
    right = await env.send_response(_mode0_response(a.vpn, asid=3), ready=0)
    right_repeat = await env.send_response(_mode0_response(a.vpn, asid=3), ready=0)

    ut_check(
        "M-RETURN-ASID-WRONG",
        expected=(0, 1),
        actual=(
            wrong_low.observation.snapshot.refill,
            right.observation.snapshot.refill,
        ),
    )
    ut_check(
        "M-RETURN-ASID-HIGH",
        expected=0,
        actual=wrong_high.observation.snapshot.refill,
    )
    ut_check(
        "M-RETURN-ASID-OK",
        expected=(1, 1, 0, 0),
        actual=(
            right.observation.snapshot.refill,
            right.observation.snapshot.getGpa,
            right.observation.snapshot.fromHwPrefetch,
            right_repeat.returned,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-STAGE-MODE2-IGNORES-S1")
async def test_stage_mode2_ignores_s1(uca_ptwfilter_entry_store_env, ut_check):
    """Mode-2 matching ignores every wrong stage-1 response field."""
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(hgatp_vmid=1)
    m = TLBRequest(vpn=0x300, s2xlate=2, getGpa=1, fromHwPrefetch=0)

    obs = [(await env.offer_request(m, lane=0, ready=1)).observation]
    obs.append(await env.cycle(CycleInputs(ready=1)))
    assert _handshakes(obs) == [m.key]

    response = _mode2_response(m.vpn, vmid=1, s1_wrong=True)
    first = await env.send_response(response, ready=0)
    repeat = await env.send_response(response, ready=0)

    ut_check(
        "M-STAGE-IGNORE-S1",
        expected=(1, 0),
        actual=(
            first.observation.snapshot.refill,
            repeat.observation.snapshot.refill,
        ),
    )
    ut_check(
        "M-STAGE-IGNORE-ATTR",
        expected=(1, 0),
        actual=(
            first.observation.snapshot.getGpa,
            first.observation.snapshot.fromHwPrefetch,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CLEAR-FLUSH-PENDING-RECOVERY")
async def test_clear_flush_pending_recovery(uca_ptwfilter_entry_store_env, ut_check):
    """Flush keeps the pending request visible before the edge, clears after."""
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    p = TLBRequest(vpn=0x50000, s2xlate=0, getGpa=1, fromHwPrefetch=0)
    n1 = TLBRequest(vpn=0x60000, s2xlate=0, getGpa=0, fromHwPrefetch=1)
    p_new = TLBRequest(vpn=0x50000, s2xlate=0, getGpa=0, fromHwPrefetch=1)

    obs = []
    obs.append((await env.offer_request(p, lane=0, ready=0)).observation)
    flush_obs = await env.cycle(CycleInputs(flush=1))
    obs.append(flush_obs)
    post_obs = await env.cycle(CycleInputs())
    obs.append(post_obs)
    pre_recovery_handshakes = _handshakes(obs)

    obs.append((await env.offer_request(n1, lane=0, ready=1)).observation)
    obs.append(await env.cycle(CycleInputs(ready=1)))

    ut_check(
        "M-CLEAR-FLUSH-PRE",
        expected=(1, p.vpn, p.s2xlate),
        actual=(
            flush_obs.snapshot.valid,
            flush_obs.snapshot.vpn,
            flush_obs.snapshot.s2xlate,
        ),
    )
    ut_check(
        "M-CLEAR-FLUSH-POST",
        expected=(0, 0),
        actual=(
            post_obs.snapshot.valid,
            pre_recovery_handshakes.count(p.key),
        ),
    )

    obs.append((await env.offer_request(p_new, lane=0, ready=1)).observation)
    obs.append(await env.cycle(CycleInputs(ready=1)))
    obs.append(await env.cycle(CycleInputs(ready=1)))
    ut_check(
        "M-CLEAR-FLUSH-RECOVER",
        expected=(n1.key, p_new.key),
        actual=tuple(_handshakes(obs)),
    )

    await env.send_response(_mode0_response(n1.vpn), ready=0)
    await env.send_response(_mode0_response(p_new.vpn), ready=0)
    status = await env.finish()
    assert status["outstanding"] == 0
