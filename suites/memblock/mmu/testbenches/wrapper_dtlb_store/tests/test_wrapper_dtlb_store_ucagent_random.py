"""Constrained-random real-DUT tests for TlbStorageWrapper_2.

Every random test derives its inputs from the task seed exposed by the native
fixture (``+verilator+seed+<seed>``) and compares the fixed next-cycle response
against the independent specification oracle.  Only confirmed behavior is
checked; deferred/open scenarios and gap units receive no fabricated expectation.
"""

import random

import pytest


def _rng(request, tag):
    seed = request.config.getoption("toffee_ut_seed")
    return seed, random.Random(f"{seed}:{tag}")


def _entry(
    *,
    tag,
    ppn,
    valididx=0xFF,
    ppn_low=None,
    asid=3,
    vmid=0,
    perm_g=0,
    level=0,
    n=0,
    v=1,
):
    if ppn_low is None:
        ppn_low = {idx: 0 for idx in range(8)}
    return {
        "tag": tag,
        "asid": asid,
        "vmid": vmid,
        "v": v,
        "level": level,
        "n": n,
        "perm_g": perm_g,
        "perm_r": 1,
        "perm_a": 1,
        "ppn": ppn,
        "valididx": valididx,
        "ppn_low": ppn_low,
    }


def _random_low(rng):
    return {idx: rng.randrange(0, 8) for idx in range(8)}


def _actual(response):
    return {
        "hit": response.hit,
        "ppn_0": response.ppn_0,
        "perm_0": dict(response.perm_0),
    }


def _expected_full(expected):
    return {
        "hit": expected["hit"],
        "ppn_0": expected["ppn_0"],
        "perm_0": dict(expected["perm_0"]),
    }


def _check_pair(env, cell_id, exp0, exp1, res):
    r0 = env.response(res, 0)
    r1 = env.response(res, 1)
    env.check(
        cell_id,
        expected={
            "lane0": {"hit": exp0["hit"], "ppn_0": exp0["ppn_0"]},
            "lane1": {"hit": exp1["hit"], "ppn_0": exp1["ppn_0"]},
        },
        actual={
            "lane0": {"hit": r0.hit, "ppn_0": r0.ppn_0},
            "lane1": {"hit": r1.hit, "ppn_0": r1.ppn_0},
        },
    )
    return r0, r1


@pytest.mark.random
@pytest.mark.scenario("S-SECTOR-BASIC")
async def test_random_sector_basic(uca_wrapper_dtlb_store_env, request):
    env = uca_wrapper_dtlb_store_env
    seed, rng = _rng(request, "S-SECTOR-BASIC")
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    for iteration in range(3):
        await env.reset()
        tag = rng.randrange(0, 1 << 35)
        mask = rng.randrange(1, 255)
        ppn = rng.randrange(0, 1 << 33)
        ppn_low = _random_low(rng)
        valid_bits = [idx for idx in range(8) if (mask >> idx) & 1]
        invalid_bits = [idx for idx in range(8) if not ((mask >> idx) & 1)]
        idx_hit = rng.choice(valid_bits)
        idx_miss = rng.choice(invalid_bits)
        await env.write(
            s1=_entry(tag=tag, ppn=ppn, valididx=mask, ppn_low=ppn_low)
        )
        await env.idle(1)

        vpn_hit = (tag << 3) | idx_hit
        expected = env.predict(vpn=vpn_hit)
        response = await env.read(0, vpn=vpn_hit)
        env.check("M-SECTOR-HIT-R0", expected=expected["hit"],
                  actual=response.hit)
        env.check("M-SECTOR-PPN-R0", expected=expected["ppn_0"],
                  actual=response.ppn_0)
        env.check("M-SECTOR-PERM-R0", expected=expected["perm_0"],
                  actual=dict(response.perm_0))
        print(
            f"seed={seed} iter={iteration} sector tag={tag:#x} mask={mask:#x} "
            f"idx_hit={idx_hit} vpn={vpn_hit:#x} ppn={response.ppn_0:#x}"
        )

        vpn_miss = (tag << 3) | idx_miss
        exp_miss = env.predict(vpn=vpn_miss)
        resp_miss = await env.read(0, vpn=vpn_miss)
        env.check("M-SECTOR-SUBPAGE3-MISS", expected=exp_miss["hit"],
                  actual=resp_miss.hit)

        tag_bad = tag ^ 1
        vpn_tag = (tag_bad << 3) | idx_hit
        exp_tag = env.predict(vpn=vpn_tag)
        resp_tag = await env.read(0, vpn=vpn_tag)
        env.check("M-SECTOR-TAG-MISS", expected=exp_tag["hit"],
                  actual=resp_tag.hit)
        assert env.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-SECTOR-PORTS-CONC")
async def test_random_sector_ports_conc(uca_wrapper_dtlb_store_env, request):
    env = uca_wrapper_dtlb_store_env
    seed, rng = _rng(request, "S-SECTOR-PORTS-CONC")
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    for iteration in range(3):
        await env.reset()
        tag = rng.randrange(0, 1 << 35)
        mask = rng.randrange(1, 255)
        ppn = rng.randrange(0, 1 << 33)
        ppn_low = _random_low(rng)
        valid_bits = [idx for idx in range(8) if (mask >> idx) & 1]
        invalid_bits = [idx for idx in range(8) if not ((mask >> idx) & 1)]
        idx_hit = rng.choice(valid_bits)
        idx_miss = rng.choice(invalid_bits)
        await env.write(
            s1=_entry(tag=tag, ppn=ppn, valididx=mask, ppn_low=ppn_low)
        )
        await env.idle(1)

        vpn_hit = (tag << 3) | idx_hit
        vpn_miss = (tag << 3) | idx_miss
        vpn_other = ((tag ^ 1) << 3) | idx_hit

        exp_r1 = env.predict(vpn=vpn_hit)
        r1 = await env.read(1, vpn=vpn_hit)
        env.check("M-SECTOR-R1-HIT", expected=_expected_full(exp_r1),
                  actual=_actual(r1))

        if rng.randrange(2):
            req0, req1 = {"vpn": vpn_hit}, {"vpn": vpn_miss}
        else:
            req0, req1 = {"vpn": vpn_miss}, {"vpn": vpn_hit}
        exp0 = env.predict(vpn=req0["vpn"])
        exp1 = env.predict(vpn=req1["vpn"])
        same = await env.read_pair(request0=req0, request1=req1)
        assert same.requested == frozenset({0, 1})
        _check_pair(env, "M-SECTOR-SAMEPAGE-CONC", exp0, exp1, same)

        if rng.randrange(2):
            req0, req1 = {"vpn": vpn_hit}, {"vpn": vpn_other}
        else:
            req0, req1 = {"vpn": vpn_other}, {"vpn": vpn_hit}
        exp0 = env.predict(vpn=req0["vpn"])
        exp1 = env.predict(vpn=req1["vpn"])
        cross = await env.read_pair(request0=req0, request1=req1)
        assert cross.requested == frozenset({0, 1})
        _check_pair(env, "M-SECTOR-CROSSPAGE-CONC", exp0, exp1, cross)
        print(
            f"seed={seed} iter={iteration} conc tag={tag:#x} mask={mask:#x} "
            f"hit={vpn_hit:#x} miss={vpn_miss:#x} other={vpn_other:#x}"
        )
        assert env.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-ID-ASID")
async def test_random_id_asid(uca_wrapper_dtlb_store_env, request):
    env = uca_wrapper_dtlb_store_env
    seed, rng = _rng(request, "S-ID-ASID")
    for iteration in range(3):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        asid2 = (asid + rng.randrange(1, 1 << 16)) & 0xFFFF
        tag = rng.randrange(0, 1 << 35)
        idx = rng.randrange(8)
        vpn = (tag << 3) | idx
        ppn = rng.randrange(0, 1 << 33)
        ppn_low = _random_low(rng)
        env.configure_csr(satp_asid=asid, hgatp_vmid=0)
        await env.write(
            s1=_entry(tag=tag, ppn=ppn, ppn_low=ppn_low, asid=asid, vmid=0,
                      perm_g=0)
        )
        await env.idle(1)

        exp_hit = env.predict(vpn=vpn)
        resp_hit = await env.read(0, vpn=vpn)
        env.check("M-ID-ASID-HIT", expected=exp_hit["hit"],
                  actual=resp_hit.hit)

        env.configure_csr(satp_asid=asid2)
        exp_miss = env.predict(vpn=vpn)
        resp_miss = await env.read(0, vpn=vpn)
        env.check("M-ID-ASID-MISS", expected=exp_miss["hit"],
                  actual=resp_miss.hit)

        env.configure_csr(satp_asid=asid)
        exp_restore = env.predict(vpn=vpn)
        resp_restore = await env.read(0, vpn=vpn)
        env.check("M-ID-ASID-RESTORE", expected=exp_restore["hit"],
                  actual=resp_restore.hit)
        print(
            f"seed={seed} iter={iteration} asid={asid:#x} change={asid2:#x} "
            f"hits={resp_hit.hit}/{resp_miss.hit}/{resp_restore.hit}"
        )
        assert env.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-ID-VMID")
async def test_random_id_vmid(uca_wrapper_dtlb_store_env, request):
    env = uca_wrapper_dtlb_store_env
    seed, rng = _rng(request, "S-ID-VMID")
    for iteration in range(3):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        vmid = rng.randrange(1, 1 << 14)
        vmid2 = rng.randrange(1, 1 << 14)
        while vmid2 == vmid:
            vmid2 = rng.randrange(1, 1 << 14)
        tag = rng.randrange(0, 1 << 35)
        idx = rng.randrange(8)
        vpn = (tag << 3) | idx
        ppn = rng.randrange(0, 1 << 33)
        ppn_low = _random_low(rng)
        env.configure_csr(satp_asid=asid, vsatp_asid=asid, hgatp_vmid=vmid)
        await env.write(
            s1=_entry(tag=tag, ppn=ppn, ppn_low=ppn_low, asid=asid,
                      vmid=vmid, perm_g=0),
            s2xlate=1,
        )
        await env.idle(1)

        exp_init = env.predict(vpn=vpn, s2xlate=1)
        resp_init = await env.read(0, vpn=vpn, s2xlate=1)
        assert resp_init.hit == exp_init["hit"] == 1

        env.configure_csr(hgatp_vmid=vmid2)
        exp_miss = env.predict(vpn=vpn, s2xlate=1)
        resp_miss = await env.read(0, vpn=vpn, s2xlate=1)
        env.check("M-ID-VMID-MISS", expected=exp_miss["hit"],
                  actual=resp_miss.hit)

        env.configure_csr(hgatp_vmid=vmid)
        exp_restore = env.predict(vpn=vpn, s2xlate=1)
        resp_restore = await env.read(0, vpn=vpn, s2xlate=1)
        env.check("M-ID-VMID-RESTORE", expected=exp_restore["hit"],
                  actual=resp_restore.hit)
        print(
            f"seed={seed} iter={iteration} vmid={vmid:#x} change={vmid2:#x} "
            f"hits={resp_init.hit}/{resp_miss.hit}/{resp_restore.hit}"
        )
        assert env.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-ID-GLOBAL")
async def test_random_id_global(uca_wrapper_dtlb_store_env, request):
    env = uca_wrapper_dtlb_store_env
    seed, rng = _rng(request, "S-ID-GLOBAL")
    for iteration in range(3):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        asid2 = (asid + rng.randrange(1, 1 << 16)) & 0xFFFF
        vmid = rng.randrange(1, 1 << 14)
        vmid2 = rng.randrange(1, 1 << 14)
        while vmid2 == vmid:
            vmid2 = rng.randrange(1, 1 << 14)
        tag = rng.randrange(0, 1 << 35)
        idx = rng.randrange(8)
        vpn = (tag << 3) | idx
        ppn = rng.randrange(0, 1 << 33)
        ppn_low = _random_low(rng)
        env.configure_csr(satp_asid=asid, vsatp_asid=asid, hgatp_vmid=vmid)
        await env.write(
            s1=_entry(tag=tag, ppn=ppn, ppn_low=ppn_low, asid=asid,
                      vmid=vmid, perm_g=1),
            s2xlate=1,
        )
        await env.idle(1)

        exp_init = env.predict(vpn=vpn, s2xlate=1)
        resp_init = await env.read(0, vpn=vpn, s2xlate=1)
        assert resp_init.hit == exp_init["hit"] == 1

        env.configure_csr(vsatp_asid=asid2)
        exp_asid = env.predict(vpn=vpn, s2xlate=1)
        resp_asid = await env.read(0, vpn=vpn, s2xlate=1)
        env.check("M-ID-GLOBAL-ASID", expected=exp_asid["hit"],
                  actual=resp_asid.hit)

        env.configure_csr(vsatp_asid=asid)
        exp_asid_r = env.predict(vpn=vpn, s2xlate=1)
        resp_asid_r = await env.read(0, vpn=vpn, s2xlate=1)
        env.check("M-ID-GLOBAL-ASID", expected=exp_asid_r["hit"],
                  actual=resp_asid_r.hit)

        env.configure_csr(hgatp_vmid=vmid2)
        exp_vmid = env.predict(vpn=vpn, s2xlate=1)
        resp_vmid = await env.read(0, vpn=vpn, s2xlate=1)
        env.check("M-ID-GLOBAL-VMID-MISS", expected=exp_vmid["hit"],
                  actual=resp_vmid.hit)

        env.configure_csr(hgatp_vmid=vmid)
        exp_vmid_r = env.predict(vpn=vpn, s2xlate=1)
        resp_vmid_r = await env.read(0, vpn=vpn, s2xlate=1)
        env.check("M-ID-GLOBAL-VMID-RESTORE", expected=exp_vmid_r["hit"],
                  actual=resp_vmid_r.hit)
        print(
            f"seed={seed} iter={iteration} asid={asid:#x}->{asid2:#x} "
            f"vmid={vmid:#x}->{vmid2:#x} hits="
            f"{resp_init.hit}/{resp_asid.hit}/{resp_asid_r.hit}/"
            f"{resp_vmid.hit}/{resp_vmid_r.hit}"
        )
        assert env.outstanding == 0


async def _run_random_page(env, rng, *, level, n_flag):
    if level == 0 and n_flag == 0:
        tag = rng.randrange(0, (1 << 35) - 1)
        first_vpn = tag << 3
        mid_vpn = (tag << 3) | rng.randrange(0, 8)
        last_vpn = (tag << 3) | 7
        adjacent_vpn = (tag + 1) << 3
        cells = ("M-PAGE-L0-HIT", "M-PAGE-L0-PPN", "M-PAGE-L0-BOUNDARY")
    elif level == 0 and n_flag == 1:
        region_index = rng.randrange(0, (1 << 34) - 1)
        region_base = region_index << 4
        tag = region_index << 1
        first_vpn = region_base
        mid_vpn = region_base + rng.randrange(0, 16)
        last_vpn = region_base + 15
        adjacent_vpn = region_base + 16
        cells = ("M-PAGE-N1-PPN", "M-PAGE-N1-PPN", "M-PAGE-N1-BOUNDARY")
    elif level == 1:
        region_index = rng.randrange(0, (1 << 29) - 1)
        region_base = region_index << 9
        tag = region_base >> 3
        first_vpn = region_base
        mid_vpn = region_base + rng.randrange(0, 1 << 9)
        last_vpn = region_base + (1 << 9) - 1
        adjacent_vpn = region_base + (1 << 9)
        cells = ("M-PAGE-L1-HIT", "M-PAGE-L1-PPN", "M-PAGE-L1-BOUNDARY")
    elif level == 2:
        region_index = rng.randrange(0, (1 << 20) - 1)
        region_base = region_index << 18
        tag = region_base >> 3
        first_vpn = region_base
        mid_vpn = region_base + rng.randrange(0, 1 << 18)
        last_vpn = region_base + (1 << 18) - 1
        adjacent_vpn = region_base + (1 << 18)
        cells = ("M-PAGE-L2-HIT", "M-PAGE-L2-PPN", "M-PAGE-L2-BOUNDARY")
    elif level == 3:
        region_index = rng.randrange(0, (1 << 11) - 1)
        region_base = region_index << 27
        tag = region_base >> 3
        first_vpn = region_base
        mid_vpn = region_base + rng.randrange(0, 1 << 27)
        last_vpn = region_base + (1 << 27) - 1
        adjacent_vpn = region_base + (1 << 27)
        cells = ("M-PAGE-L3-HIT", "M-PAGE-L3-PPN", "M-PAGE-L3-BOUNDARY")
    else:
        raise AssertionError(f"unsupported page level={level} n={n_flag}")

    ppn = rng.randrange(0, 1 << 33)
    if level == 0 and n_flag == 0:
        ppn_low = _random_low(rng)
    else:
        ppn_low = {idx: 0 for idx in range(8)}
    await env.write(
        s1=_entry(tag=tag, ppn=ppn, valididx=0xFF, ppn_low=ppn_low,
                  level=level, n=n_flag)
    )
    await env.idle(1)

    hit_cell, ppn_cell, boundary_cell = cells
    last_resp = None
    last_exp = None
    for vpn in (first_vpn, mid_vpn, last_vpn):
        exp = env.predict(vpn=vpn)
        resp = await env.read(0, vpn=vpn)
        env.check(hit_cell, expected=exp["hit"], actual=resp.hit)
        env.check(ppn_cell, expected=exp["ppn_0"], actual=resp.ppn_0)
        last_resp = resp
        last_exp = exp

    exp_adj = env.predict(vpn=adjacent_vpn)
    resp_adj = await env.read(0, vpn=adjacent_vpn)
    env.check(
        boundary_cell,
        expected={"last_hit": last_exp["hit"], "adjacent_hit": exp_adj["hit"]},
        actual={"last_hit": last_resp.hit, "adjacent_hit": resp_adj.hit},
    )
    print(
        f"page level={level} n={n_flag} tag={tag:#x} ppn={ppn:#x} "
        f"first={first_vpn:#x} last={last_vpn:#x} adj={adjacent_vpn:#x} "
        f"last_hit={last_resp.hit} adj_hit={resp_adj.hit}"
    )
    assert env.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-PAGE-L0")
async def test_random_page_l0(uca_wrapper_dtlb_store_env, request):
    env = uca_wrapper_dtlb_store_env
    seed, rng = _rng(request, "S-PAGE-L0")
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    for iteration in range(3):
        await env.reset()
        print(f"seed={seed} iter={iteration} S-PAGE-L0")
        await _run_random_page(env, rng, level=0, n_flag=0)


@pytest.mark.random
@pytest.mark.scenario("S-PAGE-L1")
async def test_random_page_l1(uca_wrapper_dtlb_store_env, request):
    env = uca_wrapper_dtlb_store_env
    seed, rng = _rng(request, "S-PAGE-L1")
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    for iteration in range(3):
        await env.reset()
        print(f"seed={seed} iter={iteration} S-PAGE-L1")
        await _run_random_page(env, rng, level=1, n_flag=0)


@pytest.mark.random
@pytest.mark.scenario("S-PAGE-L2")
async def test_random_page_l2(uca_wrapper_dtlb_store_env, request):
    env = uca_wrapper_dtlb_store_env
    seed, rng = _rng(request, "S-PAGE-L2")
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    for iteration in range(3):
        await env.reset()
        print(f"seed={seed} iter={iteration} S-PAGE-L2")
        await _run_random_page(env, rng, level=2, n_flag=0)


@pytest.mark.random
@pytest.mark.scenario("S-PAGE-L3")
async def test_random_page_l3(uca_wrapper_dtlb_store_env, request):
    env = uca_wrapper_dtlb_store_env
    seed, rng = _rng(request, "S-PAGE-L3")
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    for iteration in range(3):
        await env.reset()
        print(f"seed={seed} iter={iteration} S-PAGE-L3")
        await _run_random_page(env, rng, level=3, n_flag=0)


@pytest.mark.random
@pytest.mark.scenario("S-PAGE-N1")
async def test_random_page_n1(uca_wrapper_dtlb_store_env, request):
    env = uca_wrapper_dtlb_store_env
    seed, rng = _rng(request, "S-PAGE-N1")
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    for iteration in range(3):
        await env.reset()
        print(f"seed={seed} iter={iteration} S-PAGE-N1")
        await _run_random_page(env, rng, level=0, n_flag=1)


@pytest.mark.random
@pytest.mark.scenario("S-COLLISION-SAME")
async def test_random_collision_same(uca_wrapper_dtlb_store_env, request):
    env = uca_wrapper_dtlb_store_env
    seed, rng = _rng(request, "S-COLLISION-SAME")
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    for iteration in range(3):
        await env.reset()
        tag_a = rng.randrange(0, (1 << 35) - 1)
        tag_b = rng.randrange(0, 1 << 35)
        while tag_b == tag_a:
            tag_b = rng.randrange(0, 1 << 35)
        idx_a = rng.randrange(8)
        idx_b = rng.randrange(8)
        ppn_a = rng.randrange(0, 1 << 33)
        ppn_b = rng.randrange(0, 1 << 33)
        low_a = _random_low(rng)
        low_b = _random_low(rng)
        vpn_a = (tag_a << 3) | idx_a
        vpn_b = (tag_b << 3) | idx_b
        entry_a = _entry(tag=tag_a, ppn=ppn_a, valididx=0xFF, ppn_low=low_a)
        entry_b = _entry(tag=tag_b, ppn=ppn_b, valididx=0xFF, ppn_low=low_b)
        await env.write(s1=entry_a)
        collision = await env.cycle(
            read0={"vpn": vpn_a},
            read1={"vpn": vpn_b},
            write={"s1": entry_b},
        )
        assert collision.requested == frozenset({0, 1})
        old_resp = env.response(collision, 0)
        new_resp = env.response(collision, 1)
        env.check("M-COLL-SAME-OLD-MISS", expected=0, actual=old_resp.hit)
        env.check("M-COLL-NEW-NO-BYPASS", expected=0, actual=new_resp.hit)

        exp_b = env.predict(vpn=vpn_b)
        next_resp = await env.read(0, vpn=vpn_b)
        env.check("M-COLL-NEXT-READ", expected=_expected_full(exp_b),
                  actual=_actual(next_resp))
        print(
            f"seed={seed} iter={iteration} old={vpn_a:#x} new={vpn_b:#x} "
            f"same_hits={old_resp.hit}/{new_resp.hit} next={next_resp.hit}"
        )
        assert env.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-COLLISION-OTHER")
async def test_random_collision_other(uca_wrapper_dtlb_store_env, request):
    env = uca_wrapper_dtlb_store_env
    seed, rng = _rng(request, "S-COLLISION-OTHER")
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    for iteration in range(2):
        await env.reset()
        tag_a, tag_b, tag_c, tag_d = rng.sample(range(0, 1 << 20), 4)
        idx_a = rng.randrange(8)
        idx_b = rng.randrange(8)
        idx_c = rng.randrange(8)
        idx_d = rng.randrange(8)
        ppn_a = rng.randrange(0, 1 << 33)
        ppn_b = rng.randrange(0, 1 << 33)
        ppn_c = rng.randrange(0, 1 << 33)
        ppn_d = rng.randrange(0, 1 << 33)
        low_a = _random_low(rng)
        low_b = _random_low(rng)
        vpn_a = (tag_a << 3) | idx_a
        vpn_b = (tag_b << 3) | idx_b
        vpn_c = (tag_c << 3) | idx_c
        vpn_d = (tag_d << 3) | idx_d
        tag_m1 = (1 << 20) + rng.randrange(0, 1 << 10)
        tag_m2 = (1 << 20) + (1 << 10) + rng.randrange(0, 1 << 10)
        vpn_m1 = (tag_m1 << 3) | rng.randrange(8)
        vpn_m2 = (tag_m2 << 3) | rng.randrange(8)

        await env.write(
            s1=_entry(tag=tag_a, ppn=ppn_a, valididx=0xFF, ppn_low=low_a)
        )
        await env.idle(1)
        await env.write(
            s1=_entry(tag=tag_b, ppn=ppn_b, valididx=0xFF, ppn_low=low_b)
        )
        await env.idle(1)

        if rng.randrange(2):
            req0, req1 = {"vpn": vpn_a}, {"vpn": vpn_m1}
        else:
            req0, req1 = {"vpn": vpn_m1}, {"vpn": vpn_b}
        exp0 = env.predict(vpn=req0["vpn"])
        exp1 = env.predict(vpn=req1["vpn"])
        res = await env.read_pair(request0=req0, request1=req1)
        assert res.requested == frozenset({0, 1})
        _check_pair(env, "M-COLL-CROSSPORT", exp0, exp1, res)

        if rng.randrange(2):
            req0, req1 = {"vpn": vpn_b}, {"vpn": vpn_m2}
        else:
            req0, req1 = {"vpn": vpn_m2}, {"vpn": vpn_a}
        exp0 = env.predict(vpn=req0["vpn"])
        exp1 = env.predict(vpn=req1["vpn"])
        res = await env.read_pair(request0=req0, request1=req1)
        assert res.requested == frozenset({0, 1})
        _check_pair(env, "M-COLL-CROSSPORT", exp0, exp1, res)

        exp0 = env.predict(vpn=vpn_c)
        exp1 = env.predict(vpn=vpn_m1)
        res_c = await env.cycle(
            read0={"vpn": vpn_c},
            read1={"vpn": vpn_m1},
            write={
                "s1": _entry(
                    tag=tag_c, ppn=ppn_c, valididx=0xFF,
                    ppn_low={idx: 0 for idx in range(8)},
                )
            },
        )
        _check_pair(env, "M-COLL-TWO-PORT", exp0, exp1, res_c)

        exp0 = env.predict(vpn=vpn_m2)
        exp1 = env.predict(vpn=vpn_d)
        res_d = await env.cycle(
            read0={"vpn": vpn_m2},
            read1={"vpn": vpn_d},
            write={
                "s1": _entry(
                    tag=tag_d, ppn=ppn_d, valididx=0xFF,
                    ppn_low={idx: 0 for idx in range(8)},
                )
            },
        )
        _check_pair(env, "M-COLL-TWO-PORT", exp0, exp1, res_d)
        print(
            f"seed={seed} iter={iteration} A={vpn_a:#x} B={vpn_b:#x} "
            f"m1={vpn_m1:#x} m2={vpn_m2:#x} C={vpn_c:#x} D={vpn_d:#x}"
        )
        assert env.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-REPLACE-SEQUENCE")
async def test_random_replace_sequence(uca_wrapper_dtlb_store_env, request):
    env = uca_wrapper_dtlb_store_env
    seed, rng = _rng(request, "S-REPLACE-SEQUENCE")
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    for iteration in range(2):
        await env.reset()
        tag_a, tag_b, tag_c = rng.sample(range(0, 1 << 20), 3)
        idx_a = rng.randrange(8)
        idx_b = rng.randrange(8)
        idx_c = rng.randrange(8)
        vpn_a = (tag_a << 3) | idx_a
        vpn_b = (tag_b << 3) | idx_b
        vpn_c = (tag_c << 3) | idx_c
        ppn_a = rng.randrange(0, 1 << 33)
        ppn_b = rng.randrange(0, 1 << 33)
        ppn_c = rng.randrange(0, 1 << 33)
        low_a = _random_low(rng)
        low_b = _random_low(rng)
        low_c = _random_low(rng)

        await env.write(
            s1=_entry(tag=tag_a, ppn=ppn_a, valididx=0xFF, ppn_low=low_a)
        )
        await env.idle(2)
        exp_a = env.predict(vpn=vpn_a)
        resp_a = await env.read(0, vpn=vpn_a)
        env.check(
            "M-REPLACE-INTERVAL-A",
            expected={"hit": exp_a["hit"], "ppn_0": exp_a["ppn_0"]},
            actual={"hit": resp_a.hit, "ppn_0": resp_a.ppn_0},
        )

        await env.write(
            s1=_entry(tag=tag_b, ppn=ppn_b, valididx=0xFF, ppn_low=low_b)
        )
        await env.write(
            s1=_entry(tag=tag_c, ppn=ppn_c, valididx=0xFF, ppn_low=low_c)
        )
        await env.idle(2)
        resp_b = await env.read(0, vpn=vpn_b)
        print(
            f"seed={seed} iter={iteration} earlier_key_B_hit={resp_b.hit} "
            "(gap observation, no preset expectation)"
        )
        exp_c = env.predict(vpn=vpn_c)
        resp_c = await env.read(0, vpn=vpn_c)
        env.check("M-REPLACE-CONSEC-LAST-C", expected=_expected_full(exp_c),
                  actual=_actual(resp_c))
        print(
            f"seed={seed} iter={iteration} A={vpn_a:#x} B={vpn_b:#x} "
            f"C={vpn_c:#x} A_hit={resp_a.hit} C_hit={resp_c.hit}"
        )
        assert env.outstanding == 0
