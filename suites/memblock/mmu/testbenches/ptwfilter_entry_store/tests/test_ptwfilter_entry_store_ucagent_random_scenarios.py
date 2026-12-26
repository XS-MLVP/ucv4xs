"""Constrained-random real-DUT scenarios for PTWFilterEntry_2.

Each test draws legal inputs from the task seed (``toffee_ut_seed``), drives
them through the public transaction API on the real native DUT, and reuses
the confirmed-contract matrix units (``ut_check``) together with the
environment's per-cycle independent model comparison.

Deferred requirements without an independent oracle (mode 1/3 parent
matching, level/n formula details, no-match attribute gating, same-cycle
dual-lane duplicate priority and same-cycle flush/new-key priority) are
deliberately not exercised here.
"""

from random import Random

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_entry_store.env.ucagent import CycleInputs, PTWResponse, TLBRequest


def _seed(request):
    return request.config.getoption("toffee_ut_seed")


def _mode0(vpn, *, asid, tag_xor=0, perm_g=0, valididx=None, level=0, n=0):
    if valididx is None:
        valididx = 1 << (vpn & 7)
    return PTWResponse(
        s2xlate=0,
        s1_entry_tag=((vpn >> 3) ^ tag_xor) & ((1 << 35) - 1),
        s1_entry_asid=asid,
        s1_entry_perm_g=perm_g,
        s1_entry_level=level,
        s1_entry_n=n,
        s1_valididx=valididx,
    )


def _mode2(vpn, *, vmid, tag=None, level=0, n=0):
    if tag is None:
        tag = vpn
    return PTWResponse(
        s2xlate=2,
        s2_entry_tag=tag,
        s2_entry_vmid=vmid,
        s2_entry_level=level,
        s2_entry_n=n,
    )


def _random_vpns(rng, count, *, max_value=1 << 38):
    values = []
    seen = set()
    while len(values) < count:
        value = rng.randrange(0, max_value)
        if value not in seen:
            seen.add(value)
            values.append(value)
    return values


def _request(rng, vpn, s2xlate=0):
    return TLBRequest(
        vpn=vpn,
        s2xlate=s2xlate,
        getGpa=rng.randint(0, 1),
        fromHwPrefetch=rng.randint(0, 1),
    )


def _inverted(request):
    return TLBRequest(
        vpn=request.vpn,
        s2xlate=request.s2xlate,
        getGpa=1 - request.getGpa,
        fromHwPrefetch=1 - request.fromHwPrefetch,
    )


def _handshakes(observations):
    return [
        (obs.snapshot.vpn, obs.snapshot.s2xlate)
        for obs in observations
        if obs.snapshot.valid == 1 and obs.inputs.ready == 1
    ]


async def _settle(env):
    for entry in list(env.outstanding()):
        if entry.s2xlate == 0:
            outcome = await env.send_response(
                _mode0(entry.vpn, asid=env.csr["satp_asid"]), ready=0
            )
        elif entry.s2xlate == 2:
            outcome = await env.send_response(
                _mode2(entry.vpn, vmid=env.csr["hgatp_vmid"]), ready=0
            )
        else:
            raise AssertionError(
                f"unexpected s2xlate in model table: {entry.s2xlate}"
            )
        assert outcome.returned == 1
    status = await env.finish()
    assert status["outstanding"] == 0
    return status


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-FIRST-ATTR")
async def test_random_alloc_first_attr(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random keys/lanes/attrs: dedup keeps first attrs and issues once."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    keys = [_request(rng, vpn) for vpn in _random_vpns(rng, 3)]
    print(f"seed={seed} asid={asid:#x} keys={[k for k in keys]}")

    await env.reset()
    env.set_csr(satp_asid=asid)
    obs = []
    for key in keys:
        lane = rng.randint(0, 1)
        obs.append((await env.offer_request(key, lane=lane, ready=1)).observation)
        dup = _inverted(key)
        obs.append(
            (await env.offer_request(dup, lane=1 - lane, ready=1)).observation
        )
    ut_check(
        "M-ALLOC-FIRST-COUNT",
        expected=tuple(k.key for k in keys),
        actual=tuple(_handshakes(obs)),
    )

    outcomes = []
    for key in keys:
        outcomes.append(
            await env.send_response(_mode0(key.vpn, asid=asid), ready=0)
        )
    ut_check(
        "M-ALLOC-FIRST-GPA",
        expected=tuple(k.getGpa for k in keys),
        actual=tuple(o.observation.snapshot.getGpa for o in outcomes),
    )
    ut_check(
        "M-ALLOC-FIRST-PREFETCH",
        expected=tuple(k.fromHwPrefetch for k in keys),
        actual=tuple(o.observation.snapshot.fromHwPrefetch for o in outcomes),
    )
    repeats = [
        await env.send_response(_mode0(key.vpn, asid=asid), ready=0)
        for key in keys
    ]
    assert all(r.returned == 0 for r in repeats)
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-SAME-LANE-DUP")
async def test_random_alloc_same_lane_dup(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random key/lane/attrs: same-lane duplicate adds no entry."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    lane = rng.randint(0, 1)
    first = _request(rng, _random_vpns(rng, 1)[0])
    dup = _inverted(first)
    print(f"seed={seed} asid={asid:#x} lane={lane} key={first.key}")

    await env.reset()
    env.set_csr(satp_asid=asid)
    obs = []
    first_out = await env.offer_request(first, lane=lane, ready=0)
    obs.append(first_out.observation)
    assert first_out.accepted and not first_out.duplicate
    dup_out = await env.offer_request(dup, lane=lane, ready=0)
    obs.append(dup_out.observation)
    assert dup_out.duplicate and not dup_out.accepted
    for _ in range(3):
        obs.append(await env.cycle(CycleInputs(ready=1)))

    ut_check(
        "M-ALLOC-SAME-LANE",
        expected=(first.key,),
        actual=tuple(_handshakes(obs)),
    )
    assert obs[-1].snapshot.valid == 0
    response = await env.send_response(_mode0(first.vpn, asid=asid), ready=0)
    assert response.returned == 1
    assert response.observation.snapshot.getGpa == first.getGpa
    assert response.observation.snapshot.fromHwPrefetch == first.fromHwPrefetch
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-CROSS-LANE-DUP")
async def test_random_alloc_cross_lane_dup(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random keys: cross-lane duplicate is deduplicated in both directions."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    vpns = _random_vpns(rng, 2)
    a = _request(rng, vpns[0])
    b = _request(rng, vpns[1])
    print(f"seed={seed} asid={asid:#x} a={a.key} b={b.key}")

    await env.reset()
    env.set_csr(satp_asid=asid)
    obs = []
    obs.append((await env.offer_request(a, lane=0, ready=0)).observation)
    dup1 = await env.offer_request(_inverted(a), lane=1, ready=0)
    obs.append(dup1.observation)
    assert dup1.duplicate and not dup1.accepted
    for _ in range(3):
        obs.append(await env.cycle(CycleInputs(ready=1)))
    ut_check(
        "M-ALLOC-CROSS-L1DUP",
        expected=(a.key,),
        actual=tuple(_handshakes(obs)),
    )
    await env.send_response(_mode0(a.vpn, asid=asid), ready=0)

    await env.reset()
    obs2 = []
    obs2.append((await env.offer_request(b, lane=1, ready=0)).observation)
    dup2 = await env.offer_request(_inverted(b), lane=0, ready=0)
    obs2.append(dup2.observation)
    assert dup2.duplicate and not dup2.accepted
    for _ in range(3):
        obs2.append(await env.cycle(CycleInputs(ready=1)))
    ut_check(
        "M-ALLOC-CROSS-L0DUP",
        expected=(b.key,),
        actual=tuple(_handshakes(obs2)),
    )
    await env.send_response(_mode0(b.vpn, asid=asid), ready=0)
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-SAME-PAGE-DIFF-MODE")
async def test_random_alloc_same_page_diff_mode(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random vpn: same page in mode 0 and mode 2 stays two entries."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    vmid = rng.randint(1, 0x3FFF)
    vpn = _random_vpns(rng, 1)[0]
    a0 = _request(rng, vpn, 0)
    a2 = _request(rng, vpn, 2)
    print(f"seed={seed} asid={asid:#x} vmid={vmid:#x} vpn={vpn:#x}")

    await env.reset()
    env.set_csr(satp_asid=asid, hgatp_vmid=vmid)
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

    r0 = await env.send_response(_mode0(a0.vpn, asid=asid), ready=0)
    r2 = await env.send_response(_mode2(a2.vpn, vmid=vmid), ready=0)
    r0_repeat = await env.send_response(_mode0(a0.vpn, asid=asid), ready=0)
    r2_repeat = await env.send_response(_mode2(a2.vpn, vmid=vmid), ready=0)
    ut_check(
        "M-ALLOC-DIFFMODE-RELEASE",
        expected=(
            1,
            a0.getGpa,
            a0.fromHwPrefetch,
            1,
            a2.getGpa,
            a2.fromHwPrefetch,
            0,
            0,
        ),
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


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-VPN-HIGHBIT")
async def test_random_alloc_vpn_highbit(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random low bits: keys differing only in vpn[37] are not merged."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    base = rng.randrange(0, 1 << 37)
    x = _request(rng, base)
    y = _request(rng, base | (1 << 37))
    if rng.randint(0, 1):
        x, y = y, x
    print(f"seed={seed} asid={asid:#x} x={x.key} y={y.key}")

    await env.reset()
    env.set_csr(satp_asid=asid)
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
    await env.send_response(_mode0(x.vpn, asid=asid), ready=0)
    await env.send_response(_mode0(y.vpn, asid=asid), ready=0)
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-CAP-LANE0-FILL-OVERFLOW")
async def test_random_cap_lane0_fill_overflow(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random keys: lane 0 accepts four, suppresses the fifth, isolates lane 1."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    keys = [_request(rng, vpn) for vpn in _random_vpns(rng, 6)]
    lane0_keys = keys[:5]
    l5 = keys[5]
    print(f"seed={seed} asid={asid:#x} keys={[k.key for k in keys]}")

    await env.reset()
    env.set_csr(satp_asid=asid)
    obs = []
    for key in lane0_keys:
        obs.append((await env.offer_request(key, lane=0, ready=0)).observation)
    obs.append((await env.offer_request(l5, lane=1, ready=0)).observation)
    for _ in range(6):
        obs.append(await env.cycle(CycleInputs(ready=1)))

    handshakes = _handshakes(obs)
    group0_keys = [key.key for key in lane0_keys[:4]]
    ut_check(
        "M-CAP-L0-ACCEPT",
        expected=tuple(group0_keys),
        actual=tuple(item for item in handshakes if item in group0_keys),
    )
    ut_check(
        "M-CAP-L0-OVERFLOW",
        expected=0,
        actual=handshakes.count(lane0_keys[4].key),
    )
    ut_check(
        "M-CAP-L0-ISOLATION",
        expected=tuple(group0_keys) + (l5.key,),
        actual=tuple(handshakes),
    )
    await _settle(env)


@pytest.mark.random
@pytest.mark.scenario("S-CAP-LANE1-FILL-OVERFLOW")
async def test_random_cap_lane1_fill_overflow(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random keys: lane 1 accepts four, suppresses the fifth, isolates lane 0."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    keys = [_request(rng, vpn) for vpn in _random_vpns(rng, 6)]
    lane1_keys = keys[:5]
    l5 = keys[5]
    print(f"seed={seed} asid={asid:#x} keys={[k.key for k in keys]}")

    await env.reset()
    env.set_csr(satp_asid=asid)
    obs = []
    for key in lane1_keys:
        obs.append((await env.offer_request(key, lane=1, ready=0)).observation)
    obs.append((await env.offer_request(l5, lane=0, ready=0)).observation)
    for _ in range(6):
        obs.append(await env.cycle(CycleInputs(ready=1)))

    handshakes = _handshakes(obs)
    group1_keys = [key.key for key in lane1_keys[:4]]
    ut_check(
        "M-CAP-L1-ACCEPT",
        expected=tuple(group1_keys),
        actual=tuple(item for item in handshakes if item in group1_keys),
    )
    ut_check(
        "M-CAP-L1-OVERFLOW",
        expected=0,
        actual=handshakes.count(lane1_keys[4].key),
    )
    ut_check(
        "M-CAP-L1-ISOLATION",
        expected=(l5.key,) + tuple(group1_keys),
        actual=tuple(handshakes),
    )
    await _settle(env)


@pytest.mark.random
@pytest.mark.scenario("S-CAP-LOWEST-FREE")
async def test_random_cap_lowest_free(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random keys: E and F reuse the two lowest freed slots in slot order."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    a, b, c, d, e, f = [
        _request(rng, vpn) for vpn in _random_vpns(rng, 6)
    ]
    print(f"seed={seed} asid={asid:#x} keys={[k.key for k in (a, b, c, d, e, f)]}")

    await env.reset()
    env.set_csr(satp_asid=asid)
    for key in (a, b, c, d):
        await env.offer_request(key, lane=0, ready=0)
    ra = await env.send_response(_mode0(a.vpn, asid=asid), ready=0)
    rb = await env.send_response(_mode0(b.vpn, asid=asid), ready=0)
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
    await _settle(env)


@pytest.mark.random
@pytest.mark.scenario("S-CAP-SAME-CYCLE-RELEASE-RETRY")
async def test_random_cap_same_cycle_release_retry(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random keys: same-cycle release suppresses E; next-cycle retry accepts."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    a, b, c, d, e = [
        _request(rng, vpn) for vpn in _random_vpns(rng, 5)
    ]
    print(f"seed={seed} asid={asid:#x} keys={[k.key for k in (a, b, c, d, e)]}")

    await env.reset()
    env.set_csr(satp_asid=asid)
    for key in (a, b, c, d):
        await env.offer_request(key, lane=0, ready=0)

    same_cycle = await env.send_response(
        _mode0(a.vpn, asid=asid), ready=0, req0=e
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
    await _settle(env)


@pytest.mark.random
@pytest.mark.scenario("S-ISSUE-WAIT-RESELECT")
async def test_random_issue_wait_reselect(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random keys and wait length: lower slot reselects the candidate."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    vpns = _random_vpns(rng, 2)
    a = _request(rng, vpns[0])
    b = _request(rng, vpns[1])
    extra_wait = rng.randint(1, 3)
    print(f"seed={seed} asid={asid:#x} a={a.key} b={b.key} wait={extra_wait}")

    await env.reset()
    env.set_csr(satp_asid=asid)
    oa = await env.offer_request(a, lane=1, ready=0)
    ob = await env.offer_request(b, lane=0, ready=0)
    wait_obs = [ob.observation]
    for _ in range(extra_wait):
        wait_obs.append(await env.cycle(CycleInputs(ready=0)))
    assert oa.observation.snapshot.valid == 0

    drain = []
    for _ in range(4):
        drain.append(await env.cycle(CycleInputs(ready=1)))
    ut_check(
        "M-ISSUE-WAIT-NOHS",
        expected=((1,) * len(wait_obs), 0),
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
            (
                wait_obs[1].snapshot.valid,
                wait_obs[1].snapshot.vpn,
                wait_obs[1].snapshot.s2xlate,
            ),
        ),
    )
    ut_check(
        "M-ISSUE-ORDER-BA",
        expected=((b.key, a.key), 0),
        actual=(tuple(_handshakes(drain)), drain[-1].snapshot.valid),
    )
    await _settle(env)


@pytest.mark.random
@pytest.mark.scenario("S-ISSUE-NEW-ALLOC-TIMING")
async def test_random_issue_new_alloc_timing(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random keys and lanes: allocation edge precedes the first handshake."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    vpns = _random_vpns(rng, 2)
    first = _request(rng, vpns[0])
    second = _request(rng, vpns[1])
    first_lane = rng.randint(0, 1)
    second_lane = rng.randint(0, 1)
    print(
        f"seed={seed} asid={asid:#x} first={first.key} lane={first_lane} "
        f"second={second.key} lane={second_lane}"
    )

    await env.reset()
    env.set_csr(satp_asid=asid)
    obs = []
    obs.append(
        (await env.offer_request(first, lane=first_lane, ready=1)).observation
    )
    obs.append(
        (await env.offer_request(second, lane=second_lane, ready=1)).observation
    )
    obs.append(await env.cycle(CycleInputs(ready=1)))
    obs.append(await env.cycle(CycleInputs(ready=1)))
    handshake_cycles = [
        index
        for index, obs_item in enumerate(obs)
        if obs_item.snapshot.valid == 1 and obs_item.inputs.ready == 1
    ]
    ut_check(
        "M-ISSUE-NEW-NEXT",
        expected=(1, 2),
        actual=tuple(handshake_cycles),
    )
    ut_check(
        "M-ISSUE-TIMING-SEQ",
        expected=(first.key, second.key),
        actual=tuple(_handshakes(obs)),
    )
    await _settle(env)


@pytest.mark.random
@pytest.mark.scenario("S-ISSUE-DUP-WHILE-UNRETURNED")
async def test_random_issue_dup_while_unreturned(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random key and duplicate count: unreturned duplicate never reissues."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    a = _request(rng, _random_vpns(rng, 1)[0])
    dup_count = rng.randint(1, 3)
    print(f"seed={seed} asid={asid:#x} key={a.key} dups={dup_count}")

    await env.reset()
    env.set_csr(satp_asid=asid)
    obs = []
    obs.append((await env.offer_request(a, lane=0, ready=1)).observation)
    first_issue = await env.cycle(CycleInputs(ready=1))
    obs.append(first_issue)
    assert first_issue.snapshot.valid == 1 and first_issue.snapshot.vpn == a.vpn

    dup_obs = []
    for _ in range(dup_count):
        dup = _inverted(a) if rng.randint(0, 1) else a
        dup_out = await env.offer_request(dup, lane=rng.randint(0, 1), ready=1)
        dup_obs.append(dup_out.observation)
        assert dup_out.duplicate and not dup_out.accepted
    dup_obs.append(await env.cycle(CycleInputs(ready=1)))
    ut_check(
        "M-ISSUE-DUP-NORETURN",
        expected=((a.key,), (0,) * len(dup_obs)),
        actual=(
            tuple(_handshakes(obs + dup_obs)),
            tuple(obs_item.snapshot.valid for obs_item in dup_obs),
        ),
    )
    settled = await env.send_response(_mode0(a.vpn, asid=asid), ready=0)
    assert settled.returned == 1
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-RETURN-MODE0-ASID")
async def test_random_return_mode0_asid(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random ASID/key: wrong low/high ASID miss, correct ASID hits and releases."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0xFFFF)
    a = _request(rng, _random_vpns(rng, 1)[0])
    wrong_low = asid ^ rng.randint(1, 0x7FFF)
    wrong_high = asid ^ 0x8000
    print(
        f"seed={seed} asid={asid:#x} wrong_low={wrong_low:#x} "
        f"wrong_high={wrong_high:#x} key={a.key}"
    )

    await env.reset()
    env.set_csr(satp_asid=asid)
    obs = []
    obs.append((await env.offer_request(a, lane=0, ready=1)).observation)
    handshake = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake)
    assert handshake.snapshot.valid == 1 and handshake.snapshot.vpn == a.vpn

    wrong_low_out = await env.send_response(
        _mode0(a.vpn, asid=wrong_low), ready=0
    )
    wrong_high_out = await env.send_response(
        _mode0(a.vpn, asid=wrong_high), ready=0
    )
    right_out = await env.send_response(_mode0(a.vpn, asid=asid), ready=0)
    right_repeat = await env.send_response(_mode0(a.vpn, asid=asid), ready=0)
    ut_check(
        "M-RETURN-ASID-WRONG",
        expected=(0, 1),
        actual=(wrong_low_out.returned, right_out.returned),
    )
    ut_check(
        "M-RETURN-ASID-HIGH",
        expected=0,
        actual=wrong_high_out.returned,
    )
    ut_check(
        "M-RETURN-ASID-OK",
        expected=(1, a.getGpa, a.fromHwPrefetch, 0),
        actual=(
            right_out.returned,
            right_out.observation.snapshot.getGpa,
            right_out.observation.snapshot.fromHwPrefetch,
            right_repeat.returned,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-RETURN-MODE0-GLOBAL")
async def test_random_return_mode0_global(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random ASID/key: perm_g=1 exempts a wrong ASID and releases the entry."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0xFFFF)
    g = _request(rng, _random_vpns(rng, 1)[0])
    wrong_asid = asid ^ rng.randint(1, 0xFFFF)
    print(f"seed={seed} asid={asid:#x} wrong_asid={wrong_asid:#x} key={g.key}")

    await env.reset()
    env.set_csr(satp_asid=asid)
    obs = []
    obs.append((await env.offer_request(g, lane=0, ready=1)).observation)
    handshake = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake)
    assert handshake.snapshot.valid == 1 and handshake.snapshot.vpn == g.vpn

    response = _mode0(g.vpn, asid=wrong_asid, perm_g=1)
    first = await env.send_response(response, ready=0)
    repeat = await env.send_response(response, ready=0)
    ut_check(
        "M-RETURN-GLOBAL",
        expected=(1, g.getGpa, g.fromHwPrefetch, 0),
        actual=(
            first.returned,
            first.observation.snapshot.getGpa,
            first.observation.snapshot.fromHwPrefetch,
            repeat.returned,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-RETURN-MODE0-TAG-LEVEL0")
async def test_random_return_mode0_tag_level0(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random key and tag flips: every tag interval is compared."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    t = _request(rng, _random_vpns(rng, 1)[0])
    bits = [
        rng.randint(24, 34),
        rng.randint(15, 23),
        rng.randint(6, 14),
        rng.randint(0, 5),
    ]
    print(f"seed={seed} asid={asid:#x} key={t.key} flip_bits={bits}")

    await env.reset()
    env.set_csr(satp_asid=asid)
    obs = []
    obs.append((await env.offer_request(t, lane=0, ready=1)).observation)
    handshake = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake)
    assert handshake.snapshot.valid == 1 and handshake.snapshot.vpn == t.vpn

    negatives = []
    for bit in bits:
        negatives.append(
            await env.send_response(
                _mode0(t.vpn, asid=asid, tag_xor=(1 << bit)), ready=0
            )
        )
    positive = await env.send_response(_mode0(t.vpn, asid=asid), ready=0)
    positive_repeat = await env.send_response(
        _mode0(t.vpn, asid=asid), ready=0
    )
    ut_check(
        "M-RETURN-TAG-WRONG",
        expected=(0, 0, 0, 0),
        actual=tuple(outcome.returned for outcome in negatives),
    )
    ut_check(
        "M-RETURN-TAG-OK",
        expected=(1, t.getGpa, t.fromHwPrefetch, 0),
        actual=(
            positive.returned,
            positive.observation.snapshot.getGpa,
            positive.observation.snapshot.fromHwPrefetch,
            positive_repeat.returned,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-RETURN-MODE0-VALIDIDX")
async def test_random_return_mode0_valididx(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random vpn[2:0]: neighbor valididx bits miss; target bit hits."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    target = rng.randint(0, 7)
    vpn = (rng.randrange(0, 1 << 35) << 3) | target
    v = _request(rng, vpn)
    neighbor_mask = 0xFF ^ (1 << target)
    print(
        f"seed={seed} asid={asid:#x} key={v.key} target={target} "
        f"neighbors={neighbor_mask:#x}"
    )

    await env.reset()
    env.set_csr(satp_asid=asid)
    obs = []
    obs.append((await env.offer_request(v, lane=0, ready=1)).observation)
    handshake = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake)
    assert handshake.snapshot.valid == 1 and handshake.snapshot.vpn == v.vpn

    negative = await env.send_response(
        _mode0(v.vpn, asid=asid, valididx=neighbor_mask), ready=0
    )
    positive_response = _mode0(v.vpn, asid=asid, valididx=1 << target)
    positive = await env.send_response(positive_response, ready=0)
    repeat = await env.send_response(positive_response, ready=0)
    ut_check(
        "M-RETURN-VIDX-NEIGHBOR",
        expected=0,
        actual=negative.returned,
    )
    ut_check(
        "M-RETURN-VIDX-OK",
        expected=(1, v.getGpa, v.fromHwPrefetch, 0),
        actual=(
            positive.returned,
            positive.observation.snapshot.getGpa,
            positive.observation.snapshot.fromHwPrefetch,
            repeat.returned,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-RETURN-RELEASE-UNSENT-RETRY")
async def test_random_return_release_unsent_retry(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random key/attrs: unsent entry releases; reissue takes new attrs."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    u = _request(rng, _random_vpns(rng, 1)[0])
    u_new = _inverted(u)
    print(f"seed={seed} asid={asid:#x} key={u.key} new_attrs={u_new}")

    await env.reset()
    env.set_csr(satp_asid=asid)
    await env.offer_request(u, lane=0, ready=0)
    released = await env.send_response(_mode0(u.vpn, asid=asid), ready=0)
    post_release = await env.cycle(CycleInputs(ready=0))
    pulse = await env.cycle(CycleInputs(ready=1))
    ut_check(
        "M-RETURN-UNSENT-RELEASE",
        expected=(1, u.getGpa, u.fromHwPrefetch),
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
    new_resp = await env.send_response(_mode0(u.vpn, asid=asid), ready=0)
    new_resp_repeat = await env.send_response(
        _mode0(u.vpn, asid=asid), ready=0
    )
    ut_check(
        "M-RETURN-REISSUE",
        expected=((u.key,), 1, u_new.getGpa, u_new.fromHwPrefetch, 0),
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


@pytest.mark.random
@pytest.mark.scenario("S-RETURN-RELEASE-AT-EDGE")
async def test_random_return_release_at_edge(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random key/attrs: matching edge releases; adjacent repeat misses."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    r = _request(rng, _random_vpns(rng, 1)[0])
    print(f"seed={seed} asid={asid:#x} key={r.key}")

    await env.reset()
    env.set_csr(satp_asid=asid)
    obs = []
    obs.append((await env.offer_request(r, lane=0, ready=1)).observation)
    handshake = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake)
    assert handshake.snapshot.valid == 1 and handshake.snapshot.vpn == r.vpn

    response = _mode0(r.vpn, asid=asid)
    first = await env.send_response(response, ready=0)
    second = await env.send_response(response, ready=0)
    ut_check(
        "M-RETURN-EDGE-REFILL",
        expected=(1, r.getGpa, r.fromHwPrefetch),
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


@pytest.mark.random
@pytest.mark.scenario("S-STAGE-MODE2-IGNORES-S1")
async def test_random_stage_mode2_ignores_s1(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random key/VMID: poisoned stage-1 fields do not affect mode-2 hit."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    vmid = rng.randint(1, 0x3FFF)
    m = _request(rng, _random_vpns(rng, 1)[0], 2)
    s1_tag = rng.randrange(0, 1 << 35)
    s1_asid = rng.randrange(0, 1 << 16)
    s1_vmid = (vmid + 1) & 0x3FFF
    s1_level = rng.randint(0, 3)
    s1_n = rng.randint(0, 1)
    s1_addr_low = rng.randint(0, 7)
    s1_valididx = rng.randint(0, 255)
    print(
        f"seed={seed} vmid={vmid:#x} key={m.key} s1_tag={s1_tag:#x} "
        f"s1_asid={s1_asid:#x} s1_vmid={s1_vmid:#x} s1_level={s1_level} "
        f"s1_n={s1_n} addr_low={s1_addr_low} valididx={s1_valididx:#x}"
    )

    await env.reset()
    env.set_csr(hgatp_vmid=vmid)
    obs = []
    obs.append((await env.offer_request(m, lane=0, ready=1)).observation)
    handshake = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake)
    assert handshake.snapshot.valid == 1 and handshake.snapshot.vpn == m.vpn

    response = PTWResponse(
        s2xlate=2,
        s2_entry_tag=m.vpn,
        s2_entry_vmid=vmid,
        s2_entry_level=0,
        s2_entry_n=0,
        s1_entry_tag=s1_tag,
        s1_entry_asid=s1_asid,
        s1_entry_vmid=s1_vmid,
        s1_entry_level=s1_level,
        s1_entry_n=s1_n,
        s1_addr_low=s1_addr_low,
        s1_valididx=s1_valididx,
    )
    first = await env.send_response(response, ready=0)
    repeat = await env.send_response(response, ready=0)
    ut_check(
        "M-STAGE-IGNORE-S1",
        expected=(1, 0),
        actual=(first.returned, repeat.returned),
    )
    ut_check(
        "M-STAGE-IGNORE-ATTR",
        expected=(m.getGpa, m.fromHwPrefetch),
        actual=(
            first.observation.snapshot.getGpa,
            first.observation.snapshot.fromHwPrefetch,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-STAGE-MODE2-S2-TAG-MISMATCH")
async def test_random_stage_mode2_s2_tag_mismatch(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random key and tag flips: every secondary tag interval is compared."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    vmid = rng.randint(1, 0x3FFF)
    m2 = _request(rng, _random_vpns(rng, 1)[0], 2)
    bits = [
        rng.randint(27, 37),
        rng.randint(18, 26),
        rng.randint(9, 17),
        rng.randint(0, 8),
    ]
    print(f"seed={seed} vmid={vmid:#x} key={m2.key} flip_bits={bits}")

    await env.reset()
    env.set_csr(hgatp_vmid=vmid)
    obs = []
    obs.append((await env.offer_request(m2, lane=0, ready=1)).observation)
    handshake = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake)
    assert handshake.snapshot.valid == 1 and handshake.snapshot.vpn == m2.vpn

    negatives = []
    for bit in bits:
        negatives.append(
            await env.send_response(
                _mode2(m2.vpn, vmid=vmid, tag=m2.vpn ^ (1 << bit), level=0),
                ready=0,
            )
        )
    positive = await env.send_response(_mode2(m2.vpn, vmid=vmid), ready=0)
    positive_repeat = await env.send_response(
        _mode2(m2.vpn, vmid=vmid), ready=0
    )
    ut_check(
        "M-STAGE-S2TAG-MISMATCH",
        expected=(0, 0, 0, 0),
        actual=tuple(outcome.returned for outcome in negatives),
    )
    ut_check(
        "M-STAGE-S2TAG-OK",
        expected=(1, m2.getGpa, m2.fromHwPrefetch, 0),
        actual=(
            positive.returned,
            positive.observation.snapshot.getGpa,
            positive.observation.snapshot.fromHwPrefetch,
            positive_repeat.returned,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-STAGE-MODE2-VMID-MISMATCH")
async def test_random_stage_mode2_vmid_mismatch(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random key/VMID: wrong VMID misses; restored VMID hits and releases."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    vmid = rng.randint(1, 0x3FFF)
    m3 = _request(rng, _random_vpns(rng, 1)[0], 2)
    wrong_vmid = (vmid + rng.randint(1, 0x3FFF)) & 0x3FFF
    if wrong_vmid == vmid:
        wrong_vmid = (vmid + 1) & 0x3FFF
    print(
        f"seed={seed} vmid={vmid:#x} wrong_vmid={wrong_vmid:#x} key={m3.key}"
    )

    await env.reset()
    env.set_csr(hgatp_vmid=vmid)
    obs = []
    obs.append((await env.offer_request(m3, lane=0, ready=1)).observation)
    handshake = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake)
    assert handshake.snapshot.valid == 1 and handshake.snapshot.vpn == m3.vpn

    wrong = await env.send_response(_mode2(m3.vpn, vmid=wrong_vmid), ready=0)
    right = await env.send_response(_mode2(m3.vpn, vmid=vmid), ready=0)
    right_repeat = await env.send_response(
        _mode2(m3.vpn, vmid=vmid), ready=0
    )
    ut_check(
        "M-STAGE-VMID-MISMATCH",
        expected=0,
        actual=wrong.returned,
    )
    ut_check(
        "M-STAGE-VMID-OK",
        expected=(1, m3.getGpa, m3.fromHwPrefetch, 0),
        actual=(
            right.returned,
            right.observation.snapshot.getGpa,
            right.observation.snapshot.fromHwPrefetch,
            right_repeat.returned,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-STAGE-MULTIHIT-LOWEST")
async def test_random_stage_multihit_lowest(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random keys: a mode-2 level-2 response hits two slots, lowest attr wins."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    vmid = rng.randint(1, 0x3FFF)
    asid = rng.randint(1, 0x7FFF)
    vpns = _random_vpns(rng, 3, max_value=1 << 18)
    n = _request(rng, vpns[0], 0)
    a = TLBRequest(
        vpn=vpns[1], s2xlate=2, getGpa=1, fromHwPrefetch=0
    )
    b_attrs = [(0, 0), (0, 1), (1, 1)]
    b_gpa, b_pref = b_attrs[rng.randrange(0, len(b_attrs))]
    b = TLBRequest(vpn=vpns[2], s2xlate=2, getGpa=b_gpa, fromHwPrefetch=b_pref)
    print(
        f"seed={seed} vmid={vmid:#x} asid={asid:#x} n={n.key} a={a} b={b}"
    )

    await env.reset()
    env.set_csr(hgatp_vmid=vmid, satp_asid=asid)
    for key in (n, a, b):
        await env.offer_request(key, lane=0, ready=0)

    response2 = _mode2(0, vmid=vmid, tag=0, level=2, n=0)
    first = await env.send_response(response2, ready=0)
    assert first.returned == 1
    repeat = await env.send_response(response2, ready=0)
    final = await env.send_response(_mode0(n.vpn, asid=asid), ready=0)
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
        expected=(0, 1, n.getGpa, n.fromHwPrefetch),
        actual=(
            repeat.returned,
            final.returned,
            final.observation.snapshot.getGpa,
            final.observation.snapshot.fromHwPrefetch,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-FLUSH-PENDING-RECOVERY")
async def test_random_clear_flush_pending_recovery(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random keys: flush shows pending before edge, clears, then recovers."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    vpns = _random_vpns(rng, 2)
    p = _request(rng, vpns[0])
    n1 = _request(rng, vpns[1])
    p_new = _inverted(p)
    print(f"seed={seed} asid={asid:#x} p={p.key} n1={n1.key}")

    await env.reset()
    env.set_csr(satp_asid=asid)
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
    await _settle(env)


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-FLUSH-SENT-AND-PENDING")
async def test_random_clear_flush_sent_and_pending(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random keys: flush clears both sent and pending entries."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    vpns = _random_vpns(rng, 2)
    a1 = _request(rng, vpns[0])
    b1 = _request(rng, vpns[1])
    print(f"seed={seed} asid={asid:#x} a1={a1.key} b1={b1.key}")

    await env.reset()
    env.set_csr(satp_asid=asid)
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

    old_resp = await env.send_response(_mode0(a1.vpn, asid=asid), ready=0)
    obs.append(old_resp.observation)
    post_flush_obs = []
    post_flush_obs.append(
        (await env.offer_request(a1, lane=0, ready=1)).observation
    )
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
        actual=sum(
            1
            for hs in _handshakes(obs + post_flush_obs)
            if hs == b1.key
        ),
    )
    ut_check(
        "M-CLEAR-FLUSH-RESENT",
        expected=(a1.key,),
        actual=tuple(_handshakes(post_flush_obs)),
    )
    await _settle(env)


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-RESET-BETWEEN-EDGES")
async def test_random_clear_reset_between_edges(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random keys/hold: async reset between edges clears valid immediately."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    vpns = _random_vpns(rng, 2)
    p2 = _request(rng, vpns[0])
    n2 = _request(rng, vpns[1])
    hold_cycles = rng.randint(1, 2)
    print(
        f"seed={seed} asid={asid:#x} p2={p2.key} n2={n2.key} "
        f"hold={hold_cycles}"
    )

    await env.reset()
    env.set_csr(satp_asid=asid)
    obs = []
    obs.append((await env.offer_request(p2, lane=0, ready=0)).observation)
    pre_reset = await env.cycle(CycleInputs(ready=0))
    obs.append(pre_reset)
    assert pre_reset.snapshot.valid == 1 and pre_reset.snapshot.vpn == p2.vpn

    async_reset = await env.cycle(CycleInputs(reset=1, ready=0))
    obs.append(async_reset)
    for _ in range(hold_cycles):
        obs.append(await env.cycle(CycleInputs(reset=1, ready=0)))
    release_idle = await env.cycle(CycleInputs(reset=0, ready=0))
    obs.append(release_idle)
    idle_obs = await env.cycle(CycleInputs(ready=0))
    obs.append(idle_obs)

    post_reset_obs = []
    post_reset_obs.append(
        (await env.offer_request(n2, lane=0, ready=1)).observation
    )
    for _ in range(3):
        post_reset_obs.append(await env.cycle(CycleInputs(ready=1)))
    ut_check(
        "M-CLEAR-RST-ASYNC",
        expected=(0, 0),
        actual=(
            async_reset.snapshot.valid,
            sum(
                1
                for hs in _handshakes(obs + post_reset_obs)
                if hs == p2.key
            ),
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
    await _settle(env)


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-RESET-SENT")
async def test_random_clear_reset_sent(uca_ptwfilter_entry_store_env, ut_check, request):
    """Random key/attrs: async reset clears a sent entry and allows reissue."""
    env = uca_ptwfilter_entry_store_env
    seed = _seed(request)
    rng = Random(seed)
    asid = rng.randint(1, 0x7FFF)
    a2 = _request(rng, _random_vpns(rng, 1)[0])
    a2_new = _inverted(a2)
    hold_cycles = rng.randint(1, 2)
    print(
        f"seed={seed} asid={asid:#x} key={a2.key} new_attrs={a2_new} "
        f"hold={hold_cycles}"
    )

    await env.reset()
    env.set_csr(satp_asid=asid)
    obs = []
    obs.append((await env.offer_request(a2, lane=0, ready=1)).observation)
    handshake_a2 = await env.cycle(CycleInputs(ready=1))
    obs.append(handshake_a2)
    assert handshake_a2.snapshot.valid == 1 and handshake_a2.snapshot.vpn == a2.vpn

    async_reset = await env.cycle(CycleInputs(reset=1, ready=1))
    obs.append(async_reset)
    for _ in range(hold_cycles):
        obs.append(await env.cycle(CycleInputs(reset=1, ready=1)))
    release_idle = await env.cycle(CycleInputs(reset=0, ready=0))
    obs.append(release_idle)
    assert release_idle.snapshot.valid == 0

    old_resp = await env.send_response(_mode0(a2.vpn, asid=asid), ready=0)
    obs.append(old_resp.observation)
    post_reset_obs = []
    post_reset_obs.append(
        (await env.offer_request(a2_new, lane=0, ready=1)).observation
    )
    for _ in range(3):
        post_reset_obs.append(await env.cycle(CycleInputs(ready=1)))
    ut_check(
        "M-CLEAR-RST-SENT",
        expected=(0, 0),
        actual=(async_reset.snapshot.valid, old_resp.returned),
    )
    new_resp = await env.send_response(_mode0(a2.vpn, asid=asid), ready=0)
    ut_check(
        "M-CLEAR-RST-REISSUE",
        expected=((a2.key,), 1, a2_new.getGpa, a2_new.fromHwPrefetch),
        actual=(
            tuple(_handshakes(post_reset_obs)),
            new_resp.returned,
            new_resp.observation.snapshot.getGpa,
            new_resp.observation.snapshot.fromHwPrefetch,
        ),
    )
    status = await env.finish()
    assert status["outstanding"] == 0
