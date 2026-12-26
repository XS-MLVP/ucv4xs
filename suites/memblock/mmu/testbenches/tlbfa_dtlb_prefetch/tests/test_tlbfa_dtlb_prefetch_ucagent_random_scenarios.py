"""Constrained random tests for TLBFA_3 active scenarios.

Each test derives a deterministic ``random.Random`` stream from the task seed
exposed through ``toffee_ut_seed`` (the same seed is wired to the native
Verilator fixture).  Expected values are computed from the confirmed
component_spec.md contracts and the actual write payloads, never from DUT
internals.  These tests extend the directed coverage with random legal
inputs, histories and concurrent route combinations; they do not replace the
confirmed deferred gaps.
"""

from random import Random

import pytest

from suites.memblock.mmu.testbenches.tlbfa_dtlb_prefetch.env.ucagent import RESPONSE_FIELD_NAMES

PPN_MASK33 = (1 << 33) - 1
VPN_MASK38 = (1 << 38) - 1

PAGE_KINDS = (
    ("level1", 1, 0, 0x200, "M-PAGE-L1"),
    ("level2", 2, 0, 0x40000, "M-PAGE-L2"),
    ("level3", 3, 0, 0x8000000, "M-PAGE-L3"),
    ("n1_level0", 0, 1, 0x10, "M-PAGE-N1"),
)


def _rng(request, label):
    seed = request.config.getoption("toffee_ut_seed")
    print(f"seed={seed} test={label}")
    return seed, Random(f"{seed}:{label}")


def _perm(*, g=0, d=0, a=1, u=0, x=0, w=0, r=1):
    return {"d": d, "a": a, "g": g, "u": u, "x": x, "w": w, "r": r}


def _s1_entry(
    *,
    tag,
    asid=3,
    vmid=0,
    n=0,
    pbmt=0,
    perm=None,
    level=0,
    v=1,
    ppn=0,
    ppn_low=None,
    valididx=None,
    pf=0,
    af=0,
):
    return {
        "entry": {
            "tag": tag,
            "asid": asid,
            "vmid": vmid,
            "n": n,
            "pbmt": pbmt,
            "perm": dict(perm if perm is not None else _perm()),
            "level": level,
            "v": v,
            "ppn": ppn,
        },
        "ppn_low": dict(ppn_low or {}),
        "valididx": dict(valididx or {}),
        "pf": pf,
        "af": af,
    }


def _s1_leaf(
    *,
    vpn,
    ppn_port,
    ppn_low_value,
    asid=3,
    vmid=0,
    pbmt=0,
    perm=None,
    pf=0,
    af=0,
    valid_mask=None,
):
    index = vpn & 7
    if valid_mask is None:
        valid_mask = 1 << index
    ppn_low = {f"ppn_low_{i}": 0 for i in range(8)}
    ppn_low[f"ppn_low_{index}"] = ppn_low_value & 7
    valididx = {f"valididx_{i}": (valid_mask >> i) & 1 for i in range(8)}
    return _s1_entry(
        tag=vpn >> 3,
        asid=asid,
        vmid=vmid,
        n=0,
        pbmt=pbmt,
        perm=perm,
        level=0,
        v=1,
        ppn=ppn_port & PPN_MASK33,
        ppn_low=ppn_low,
        valididx=valididx,
        pf=pf,
        af=af,
    )


def _sector_entry(*, tag, valid_mask, ppn_port, ppn_low_values, **kwargs):
    ppn_low = {f"ppn_low_{i}": int(ppn_low_values[i]) & 7 for i in range(8)}
    valididx = {f"valididx_{i}": (valid_mask >> i) & 1 for i in range(8)}
    return _s1_entry(
        tag=tag,
        ppn=ppn_port & PPN_MASK33,
        ppn_low=ppn_low,
        valididx=valididx,
        **kwargs,
    )


def _expected_response(write_payload, ppn_out=0, *, hit=1):
    s1 = write_payload["bits"]["data"]["s1"]
    s2 = write_payload["bits"]["data"]["s2"]
    expected = {name: 0 for name in RESPONSE_FIELD_NAMES}
    expected["hit"] = int(hit)
    if not hit:
        return expected
    expected["ppn_0"] = int(ppn_out)
    expected["pbmt_0"] = s1["entry"]["pbmt"]
    expected["g_pbmt_0"] = s2["entry"]["pbmt"]
    expected["perm_0_pf"] = s1["pf"]
    expected["perm_0_af"] = s1["af"]
    expected["perm_0_v"] = s1["entry"]["v"]
    for key in ("d", "a", "u", "x", "w", "r"):
        expected[f"perm_0_{key}"] = s1["entry"]["perm"][key]
    expected["g_perm_0_pf"] = s2["gpf"]
    expected["g_perm_0_af"] = s2["gaf"]
    for key in ("d", "a", "x", "w", "r"):
        expected[f"g_perm_0_{key}"] = s2["entry"]["perm"][key]
    return expected


def _page_ppn(ppn_port, vpn, level, n):
    base = (ppn_port & PPN_MASK33) << 3
    if level == 1:
        return (base & ~0x1FF) | (vpn & 0x1FF)
    if level == 2:
        return (base & ~0x3FFFF) | (vpn & 0x3FFFF)
    if level == 3:
        return (base & ~0x7FFFFFF) | (vpn & 0x7FFFFFF)
    if level == 0 and n == 1:
        return (base & ~0xF) | (vpn & 0xF)
    raise ValueError(f"unsupported page kind level={level} n={n}")


@pytest.mark.random
@pytest.mark.scenario("S-SECTOR-SUBPAGE")
@pytest.mark.asyncio
async def test_random_sector_subpage(uca_tlbfa_dtlb_prefetch_env, request):
    """Random leaf tag/valididx/ppn_low and concurrent multi-route subpage queries."""
    env = uca_tlbfa_dtlb_prefetch_env
    _, rng = _rng(request, "sector")
    csr = env.csr_payload(satp_asid=3)
    accepted_total = 0
    for _ in range(6):
        await env.reset()
        way = rng.randrange(48)
        tag = rng.randrange(1 << 35)
        valid_mask = rng.randrange(1, 1 << 8)
        ppn_port = rng.randrange(1 << 33)
        ppn_low = [rng.randrange(8) for _ in range(8)]
        s1 = _sector_entry(
            tag=tag,
            valid_mask=valid_mask,
            ppn_port=ppn_port,
            ppn_low_values=ppn_low,
            asid=3,
        )
        wp = env.write_payload(way, s2xlate=0, s1=s1)
        await env.write(way, s2xlate=0, s1=s1, csr=csr)
        selected = [i for i in range(8) if (valid_mask >> i) & 1]
        unselected = [i for i in range(8) if not (valid_mask >> i) & 1]
        routes = rng.sample([0, 1, 2], rng.randint(1, 3))
        plan = {}
        for route in routes:
            choices = ["selected", "other_tag"]
            if unselected:
                choices.append("unselected")
            kind = rng.choice(choices)
            if kind == "selected":
                sub = rng.choice(selected)
                vpn = (tag << 3) | sub
                hit = 1
                ppn_out = ((ppn_port & PPN_MASK33) << 3) | ppn_low[sub]
            elif kind == "unselected":
                sub = rng.choice(unselected)
                vpn = (tag << 3) | sub
                hit = 0
                ppn_out = 0
            else:
                other_tag = rng.randrange(1 << 35)
                while other_tag == tag:
                    other_tag = rng.randrange(1 << 35)
                vpn = (other_tag << 3) | rng.randrange(8)
                hit = 0
                ppn_out = 0
            plan[route] = (kind, vpn, hit, ppn_out)
        result = await env.cycle(
            reads={r: env.read_request(r, plan[r][1], s2xlate=0) for r in routes},
            csr=csr,
        )
        assert set(result.active_routes) == set(routes)
        for route in sorted(routes):
            kind, vpn, hit, ppn_out = plan[route]
            if len(routes) == 1:
                matrix = "M-SECTOR-SELECTED" if hit else "M-SECTOR-UNSELECTED"
            else:
                matrix = "M-SECTOR-CONCURRENT"
            if hit:
                env.check_response(
                    result,
                    route,
                    _expected_response(wp, ppn_out),
                    matrix_id=matrix,
                )
            else:
                env.compare_values(
                    {"hit": 0},
                    {"hit": result.response(route)["hit"]},
                    matrix_id=matrix,
                )
            accepted_total += 1
    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == accepted_total


@pytest.mark.random
@pytest.mark.scenario("S-ID-ASID-VMID")
@pytest.mark.asyncio
async def test_random_identity_asid_vmid(uca_tlbfa_dtlb_prefetch_env, request):
    """Random ASID/VMID, global flag and mode combinations with mismatch/recover."""
    env = uca_tlbfa_dtlb_prefetch_env
    _, rng = _rng(request, "identity")
    accepted_total = 0
    for _ in range(8):
        await env.reset()
        scope = rng.choice(("non_global", "global"))
        mode = rng.choice(("asid", "vmid"))
        way = rng.randrange(48)
        tag = rng.randrange(1 << 35)
        sub = rng.randrange(8)
        vpn = (tag << 3) | sub
        asid = rng.randrange(1 << 16)
        vmid = rng.randrange(1 << 14)
        ppn_port = rng.randrange(1 << 33)
        ppn_low_value = rng.randrange(8)
        ppn_out = ((ppn_port & PPN_MASK33) << 3) | ppn_low_value
        perm_g = 1 if scope == "global" else 0
        s1 = _s1_leaf(
            vpn=vpn,
            ppn_port=ppn_port,
            ppn_low_value=ppn_low_value,
            asid=asid,
            vmid=vmid,
            perm=_perm(g=perm_g),
        )
        s2xlate = 0 if mode == "asid" else 1
        csr_match = env.csr_payload(
            satp_asid=asid, vsatp_asid=asid, hgatp_vmid=vmid
        )
        wp = env.write_payload(way, s2xlate=s2xlate, s1=s1)
        await env.write(way, s2xlate=s2xlate, s1=s1, csr=csr_match)
        route = rng.randrange(3)
        baseline = await env.read(route, vpn, s2xlate=s2xlate, csr=csr_match)
        env.check_response(baseline, route, _expected_response(wp, ppn_out))
        accepted_total += 1
        if mode == "asid":
            other_asid = rng.randrange(1 << 16)
            while other_asid == asid:
                other_asid = rng.randrange(1 << 16)
            csr_mismatch = env.csr_payload(
                satp_asid=other_asid,
                vsatp_asid=other_asid,
                hgatp_vmid=vmid,
            )
        else:
            other_vmid = rng.randrange(1 << 14)
            while other_vmid == vmid:
                other_vmid = rng.randrange(1 << 14)
            csr_mismatch = env.csr_payload(
                satp_asid=asid,
                vsatp_asid=asid,
                hgatp_vmid=other_vmid,
            )
        mismatch = await env.read(route, vpn, s2xlate=s2xlate, csr=csr_mismatch)
        accepted_total += 1
        if mode == "asid" and scope == "global":
            env.check_response(
                mismatch,
                route,
                _expected_response(wp, ppn_out),
                matrix_id="M-ID-GLOBAL-EXEMPT",
            )
        elif mode == "asid":
            env.compare_values(
                {"hit": 0},
                {"hit": mismatch.response(route)["hit"]},
                matrix_id="M-ID-ASID-MISMATCH",
            )
        else:
            env.compare_values(
                {"hit": 0},
                {"hit": mismatch.response(route)["hit"]},
                matrix_id="M-ID-VMID-MISMATCH",
            )
        recovered = await env.read(route, vpn, s2xlate=s2xlate, csr=csr_match)
        env.check_response(
            recovered,
            route,
            _expected_response(wp, ppn_out),
            matrix_id="M-ID-ASID-RECOVER" if mode == "asid" else "M-ID-VMID-RECOVER",
        )
        accepted_total += 1
    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == accepted_total


@pytest.mark.random
@pytest.mark.scenario("S-PAGE-LEVEL")
@pytest.mark.asyncio
async def test_random_page_level(uca_tlbfa_dtlb_prefetch_env, request):
    """Random aligned page bases, page kinds and inside/boundary/adjacent queries."""
    env = uca_tlbfa_dtlb_prefetch_env
    _, rng = _rng(request, "page")
    csr = env.csr_payload(satp_asid=3)
    accepted_total = 0
    for _ in range(8):
        await env.reset()
        page_kind, level, n, size, hit_matrix = rng.choice(PAGE_KINDS)
        max_page_index = (1 << 38) // size - 2
        base = rng.randrange(0, max_page_index) * size
        ppn_port = rng.randrange(1 << 33)
        way = rng.randrange(48)
        entry = _s1_entry(tag=base >> 3, level=level, n=n, ppn=ppn_port, asid=3)
        wp = env.write_payload(way, s2xlate=0, s1=entry)
        await env.write(way, s2xlate=0, s1=entry, csr=csr)
        low = rng.randrange(size)
        queries = (
            ("inside", base | low, True, hit_matrix),
            ("last_page", base | (size - 1), True, hit_matrix),
            ("adjacent_page", base + size, False, "M-PAGE-BOUNDARY"),
            ("outside", (base | (size - 1)) ^ size, False, "M-PAGE-BOUNDARY"),
        )
        for boundary, vpn, expect_hit, matrix in queries:
            vpn &= VPN_MASK38
            route = rng.randrange(3)
            result = await env.read(route, vpn, s2xlate=0, csr=csr)
            actual = result.response(route)
            accepted_total += 1
            if expect_hit:
                env.check_response(
                    result,
                    route,
                    _expected_response(wp, _page_ppn(ppn_port, vpn, level, n)),
                    matrix_id=matrix,
                )
            else:
                env.compare_values(
                    {"hit": 0}, {"hit": actual["hit"]}, matrix_id=matrix
                )
    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == accepted_total


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-SFENCE")
@pytest.mark.asyncio
async def test_random_sfence_clear(uca_tlbfa_dtlb_prefetch_env, request):
    """Random entries, idle bubbles and routes around ordinary global sfence phases."""
    env = uca_tlbfa_dtlb_prefetch_env
    _, rng = _rng(request, "sfence")
    accepted_total = 0
    for _ in range(4):
        await env.reset()
        asid = rng.randrange(1 << 16)
        csr = env.csr_payload(satp_asid=asid)
        way = rng.randrange(48)
        tag = rng.randrange(1 << 35)
        sub = rng.randrange(8)
        vpn = (tag << 3) | sub
        ppn_port = rng.randrange(1 << 33)
        ppn_low_value = rng.randrange(8)
        ppn_out = ((ppn_port & PPN_MASK33) << 3) | ppn_low_value
        entry = _s1_leaf(
            vpn=vpn,
            ppn_port=ppn_port,
            ppn_low_value=ppn_low_value,
            asid=asid,
        )
        wp = env.write_payload(way, s2xlate=0, s1=entry)
        expected = _expected_response(wp, ppn_out)
        await env.write(way, s2xlate=0, s1=entry, csr=csr)
        pre_route = rng.randrange(3)
        pre = await env.read(pre_route, vpn, s2xlate=0, csr=csr)
        env.check_response(pre, pre_route, expected)
        accepted_total += 1
        await env.idle(cycles=rng.randrange(0, 3))
        await env.fence(rs1=1, rs2=1, hv=0, hg=0, addr=0, id=0, csr=csr)
        after_route = rng.randrange(3)
        after = await env.read(after_route, vpn, s2xlate=0, csr=csr)
        env.compare_values(
            {"hit": 0},
            {"hit": after.response(after_route)["hit"]},
            matrix_id="M-CLEAR-POST-MISS",
        )
        accepted_total += 1
        await env.write(way, s2xlate=0, s1=entry, csr=csr)
        same_route = rng.randrange(3)
        same = await env.cycle(
            reads={same_route: env.read_request(same_route, vpn, s2xlate=0)},
            sfence=env.sfence_payload(rs1=1, rs2=1, hv=0, hg=0, addr=0, id=0),
            csr=csr,
        )
        assert same.active_routes == (same_route,)
        env.check_response(same, same_route, expected, matrix_id="M-CLEAR-SAME-CYCLE")
        accepted_total += 1
        await env.reset()
        await env.write(way, s2xlate=0, s1=entry, csr=csr)
        rewrite_route = rng.randrange(3)
        rewrite = await env.read(rewrite_route, vpn, s2xlate=0, csr=csr)
        env.check_response(rewrite, rewrite_route, expected, matrix_id="M-CLEAR-REWRITE")
        accepted_total += 1
        control_route = rng.randrange(3)
        control = await env.read(control_route, vpn, s2xlate=0, csr=csr)
        env.check_response(control, control_route, expected, matrix_id="M-CLEAR-NO-FENCE")
        accepted_total += 1
    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == accepted_total


@pytest.mark.random
@pytest.mark.scenario("S-COLLISION-SAME")
@pytest.mark.asyncio
async def test_random_collision_same(uca_tlbfa_dtlb_prefetch_env, request):
    """Random same-way and different-way write/read collisions across read routes."""
    env = uca_tlbfa_dtlb_prefetch_env
    _, rng = _rng(request, "collision")
    accepted_total = 0
    for _ in range(4):
        await env.reset()
        asid = rng.randrange(1 << 16)
        csr = env.csr_payload(satp_asid=asid)
        scenario = rng.choice(("same_way", "different_way"))
        if scenario == "same_way":
            way = rng.randrange(48)
            tag_old = rng.randrange(1 << 35)
            tag_new = rng.randrange(1 << 35)
            while tag_new == tag_old:
                tag_new = rng.randrange(1 << 35)
            vpn_old = (tag_old << 3) | rng.randrange(8)
            vpn_new = (tag_new << 3) | rng.randrange(8)
            ppn_old_port = rng.randrange(1 << 33)
            ppn_old_low = rng.randrange(8)
            ppn_new_port = rng.randrange(1 << 33)
            ppn_new_low = rng.randrange(8)
            ppn_old = ((ppn_old_port & PPN_MASK33) << 3) | ppn_old_low
            ppn_new = ((ppn_new_port & PPN_MASK33) << 3) | ppn_new_low
            old_s1 = _s1_leaf(
                vpn=vpn_old,
                ppn_port=ppn_old_port,
                ppn_low_value=ppn_old_low,
                asid=asid,
            )
            new_s1 = _s1_leaf(
                vpn=vpn_new,
                ppn_port=ppn_new_port,
                ppn_low_value=ppn_new_low,
                asid=asid,
            )
            wp_old = env.write_payload(way, s2xlate=0, s1=old_s1)
            wp_new = env.write_payload(way, s2xlate=0, s1=new_s1)
            await env.write(way, s2xlate=0, s1=old_s1, csr=csr)
            baseline = await env.read(0, vpn_old, s2xlate=0, csr=csr)
            env.check_response(baseline, 0, _expected_response(wp_old, ppn_old))
            r_old, r_new = rng.sample([0, 1, 2], 2)
            same = await env.cycle(
                reads={
                    r_old: env.read_request(r_old, vpn_old, s2xlate=0),
                    r_new: env.read_request(r_new, vpn_new, s2xlate=0),
                },
                write=wp_new,
                csr=csr,
            )
            assert set(same.active_routes) == {r_old, r_new}
            env.check_response(
                same,
                r_old,
                _expected_response(wp_new, hit=0),
                matrix_id="M-COLL-SAME-MASK",
            )
            env.check_response(
                same,
                r_new,
                _expected_response(wp_new, hit=0),
                matrix_id="M-COLL-NO-BYPASS",
            )
            next_read = await env.read(r_old, vpn_new, s2xlate=0, csr=csr)
            env.check_response(
                next_read,
                r_old,
                _expected_response(wp_new, ppn_new),
                matrix_id="M-COLL-NEXT-READ",
            )
            env.check_touch(next_read, r_old, {"valid": 1, "bits": way})
            old_after = await env.read(r_new, vpn_old, s2xlate=0, csr=csr)
            env.compare_values(
                {"hit": 0}, {"hit": old_after.response(r_new)["hit"]}
            )
            accepted_total += 5
        else:
            way_old = rng.randrange(48)
            way_other = rng.randrange(48)
            while way_other == way_old:
                way_other = rng.randrange(48)
            way_third = rng.randrange(48)
            while way_third == way_old:
                way_third = rng.randrange(48)
            tag_old = rng.randrange(1 << 35)
            tag_new = rng.randrange(1 << 35)
            while tag_new == tag_old:
                tag_new = rng.randrange(1 << 35)
            tag_third = rng.randrange(1 << 35)
            while tag_third in (tag_old, tag_new):
                tag_third = rng.randrange(1 << 35)
            vpn_old = (tag_old << 3) | rng.randrange(8)
            vpn_new = (tag_new << 3) | rng.randrange(8)
            vpn_third = (tag_third << 3) | rng.randrange(8)
            ppn_old_port = rng.randrange(1 << 33)
            ppn_old_low = rng.randrange(8)
            ppn_old = ((ppn_old_port & PPN_MASK33) << 3) | ppn_old_low
            old_s1 = _s1_leaf(
                vpn=vpn_old,
                ppn_port=ppn_old_port,
                ppn_low_value=ppn_old_low,
                asid=asid,
            )
            new_s1 = _s1_leaf(
                vpn=vpn_new,
                ppn_port=rng.randrange(1 << 33),
                ppn_low_value=rng.randrange(8),
                asid=asid,
            )
            third_s1 = _s1_leaf(
                vpn=vpn_third,
                ppn_port=rng.randrange(1 << 33),
                ppn_low_value=rng.randrange(8),
                asid=asid,
            )
            wp_old = env.write_payload(way_old, s2xlate=0, s1=old_s1)
            wp_third = env.write_payload(way_third, s2xlate=0, s1=third_s1)
            await env.write(way_old, s2xlate=0, s1=old_s1, csr=csr)
            await env.write(way_other, s2xlate=0, s1=new_s1, csr=csr)
            routes = rng.sample([0, 1, 2], rng.randint(1, 3))
            diff = await env.cycle(
                reads={
                    r: env.read_request(r, vpn_old, s2xlate=0) for r in routes
                },
                write=wp_third,
                csr=csr,
            )
            assert set(diff.active_routes) == set(routes)
            matrix = (
                "M-COLL-DIFF-WAY" if len(routes) == 1 else "M-COLL-CROSS-ROUTE"
            )
            for route in sorted(routes):
                env.check_response(
                    diff,
                    route,
                    _expected_response(wp_old, ppn_old),
                    matrix_id=matrix,
                )
            accepted_total += len(routes)
            if len(routes) > 1:
                for route in sorted(routes):
                    follow = await env.read(route, vpn_old, s2xlate=0, csr=csr)
                    env.check_response(
                        follow,
                        route,
                        _expected_response(wp_old, ppn_old),
                    )
                    env.check_touch(
                        follow,
                        route,
                        {"valid": 1, "bits": way_old},
                        matrix_id="M-COLL-CROSS-ROUTE",
                    )
                    accepted_total += 1
    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == accepted_total


@pytest.mark.random
@pytest.mark.scenario("S-WAY-SINGLE")
@pytest.mark.asyncio
async def test_random_way_single(uca_tlbfa_dtlb_prefetch_env, request):
    """Random way indices 0..47 report the matching touch way and response."""
    env = uca_tlbfa_dtlb_prefetch_env
    _, rng = _rng(request, "way_single")
    accepted_total = 0
    for _ in range(8):
        await env.reset()
        asid = rng.randrange(1 << 16)
        csr = env.csr_payload(satp_asid=asid)
        way = rng.randrange(48)
        tag = rng.randrange(1 << 35)
        sub = rng.randrange(8)
        vpn = (tag << 3) | sub
        ppn_port = rng.randrange(1 << 33)
        ppn_low_value = rng.randrange(8)
        ppn_out = ((ppn_port & PPN_MASK33) << 3) | ppn_low_value
        s1 = _s1_leaf(
            vpn=vpn,
            ppn_port=ppn_port,
            ppn_low_value=ppn_low_value,
            asid=asid,
        )
        wp = env.write_payload(way, s2xlate=0, s1=s1)
        await env.write(way, s2xlate=0, s1=s1, csr=csr)
        route = rng.randrange(3)
        result = await env.read(route, vpn, s2xlate=0, csr=csr)
        matrix = "M-WAY-FIRST" if way == 0 else "M-WAY-LAST" if way == 47 else None
        env.check_response(
            result, route, _expected_response(wp, ppn_out), matrix_id=matrix
        )
        env.check_touch(
            result, route, {"valid": 1, "bits": way}, matrix_id=matrix
        )
        accepted_total += 1
    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == accepted_total


@pytest.mark.random
@pytest.mark.scenario("S-WAY-DOUBLE")
@pytest.mark.asyncio
async def test_random_way_double(uca_tlbfa_dtlb_prefetch_env, request):
    """Random distinct way pairs with duplicate tags assert multiHit without choosing one."""
    env = uca_tlbfa_dtlb_prefetch_env
    _, rng = _rng(request, "way_double")
    accepted_total = 0
    for _ in range(6):
        await env.reset()
        asid = rng.randrange(1 << 16)
        csr = env.csr_payload(satp_asid=asid)
        way_a, way_b = rng.sample(range(48), 2)
        tag = rng.randrange(1 << 35)
        sub = rng.randrange(8)
        vpn = (tag << 3) | sub
        ppn_a_port = rng.randrange(1, 1 << 33)
        ppn_a_low = rng.randrange(8)
        ppn_a = ((ppn_a_port & PPN_MASK33) << 3) | ppn_a_low
        ppn_b_port = rng.randrange(1, 1 << 33)
        ppn_b_low = rng.randrange(8)
        ppn_b = ((ppn_b_port & PPN_MASK33) << 3) | ppn_b_low
        while ppn_b == ppn_a:
            ppn_b_port = rng.randrange(1, 1 << 33)
            ppn_b_low = rng.randrange(8)
            ppn_b = ((ppn_b_port & PPN_MASK33) << 3) | ppn_b_low
        s1_a = _s1_leaf(
            vpn=vpn,
            ppn_port=ppn_a_port,
            ppn_low_value=ppn_a_low,
            asid=asid,
        )
        s1_b = _s1_leaf(
            vpn=vpn,
            ppn_port=ppn_b_port,
            ppn_low_value=ppn_b_low,
            asid=asid,
        )
        await env.write(way_a, s2xlate=0, s1=s1_a, csr=csr)
        await env.write(way_b, s2xlate=0, s1=s1_b, csr=csr)
        route = rng.randrange(3)
        result = await env.read(route, vpn, s2xlate=0, csr=csr)
        actual = result.response(route)
        multi_hit = result.multi_hit()
        env.compare_values(
            {"hit": 0, "multiHit": 1},
            {"hit": actual["hit"], "multiHit": multi_hit},
            matrix_id="M-WAY-DOUBLE-CONFLICT",
        )
        assert actual["hit"] == 0
        assert multi_hit == 1
        assert actual["ppn_0"] not in (ppn_a, ppn_b)
        accepted_total += 1
    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == accepted_total


@pytest.mark.random
@pytest.mark.scenario("S-RESP-FIELDS")
@pytest.mark.asyncio
async def test_random_response_fields(uca_tlbfa_dtlb_prefetch_env, request):
    """Random s1/s2 payload fields across random concurrent read-route subsets."""
    env = uca_tlbfa_dtlb_prefetch_env
    _, rng = _rng(request, "response")
    accepted_total = 0
    for _ in range(6):
        await env.reset()
        scope = rng.choice(("s1", "s2"))
        way = rng.randrange(48)
        route_subset = rng.sample([0, 1, 2], rng.randint(1, 3))
        if scope == "s1":
            asid = rng.randrange(1 << 16)
            csr = env.csr_payload(satp_asid=asid)
            tag = rng.randrange(1 << 35)
            sub = rng.randrange(8)
            vpn = (tag << 3) | sub
            ppn_port = rng.randrange(1 << 33)
            ppn_low_value = rng.randrange(8)
            ppn_out = ((ppn_port & PPN_MASK33) << 3) | ppn_low_value
            pbmt = rng.randrange(4)
            pf = rng.randrange(2)
            af = rng.randrange(2)
            perm = {key: rng.randrange(2) for key in ("d", "a", "u", "x", "w", "r")}
            perm["g"] = 0
            s1 = _s1_leaf(
                vpn=vpn,
                ppn_port=ppn_port,
                ppn_low_value=ppn_low_value,
                asid=asid,
                pbmt=pbmt,
                perm=perm,
                pf=pf,
                af=af,
            )
            wp = env.write_payload(way, s2xlate=0, s1=s1)
            await env.write(way, s2xlate=0, s1=s1, csr=csr)
            expected = _expected_response(wp, ppn_out)
            read_s2xlate = 0
            field_matrix = "M-RESP-S1-FIELDS"
        else:
            vmid = rng.randrange(1 << 14)
            csr = env.csr_payload(hgatp_vmid=vmid)
            vpn = rng.randrange(1 << 38)
            ppn = rng.randrange(1 << 33)
            pbmt = rng.randrange(4)
            gpf = rng.randrange(2)
            gaf = rng.randrange(2)
            perm = {key: rng.randrange(2) for key in ("d", "a", "x", "w", "r")}
            s2 = {
                "entry": {
                    "tag": vpn,
                    "vmid": vmid,
                    "n": 0,
                    "pbmt": pbmt,
                    "ppn": ppn,
                    "perm": perm,
                    "level": 0,
                },
                "gpf": gpf,
                "gaf": gaf,
            }
            wp = env.write_payload(way, s2xlate=2, s2=s2)
            await env.write(way, s2xlate=2, s2=s2, csr=csr)
            expected = _expected_response(wp, ppn)
            read_s2xlate = 2
            field_matrix = "M-RESP-S2-FIELDS"
        result = await env.cycle(
            reads={
                r: env.read_request(r, vpn, s2xlate=read_s2xlate)
                for r in route_subset
            },
            csr=csr,
        )
        assert set(result.active_routes) == set(route_subset)
        for route in sorted(route_subset):
            matrix = field_matrix if route == 0 else "M-RESP-PER-ROUTE"
            env.check_response(result, route, expected, matrix_id=matrix)
            accepted_total += 1
    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == accepted_total
