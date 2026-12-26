"""Scenario tests for TlbStorageWrapper_2.

Each active scenario from docs/spec/verification/TlbStorageWrapper_2.md has one
pytest entry below, except S-SECTOR-BASIC which is implemented in
tests/test_basic_api.py.  The current batch implements the cold, ID, clear and
collision scenarios against the real DUT; the remaining active scenarios still
carry explicit "Not implemented" placeholders until their batch is processed.
"""

import pytest


def _sector_entry(**overrides):
    entry = {
        "tag": 0x2468,
        "asid": 3,
        "vmid": 0,
        "v": 1,
        "level": 0,
        "n": 0,
        "perm_g": 0,
        "perm_r": 1,
        "perm_a": 1,
        "ppn": 0x34560 >> 3,
        "valididx": 1 << 2,
        "ppn_low": {2: 5},
    }
    entry.update(overrides)
    return entry


def _check_response_fields(env, cell_id, expected, response,
                           fields=("hit", "ppn_0", "perm_0")):
    exp = {name: expected[name] for name in fields}
    act = {}
    for name in fields:
        value = getattr(response, name)
        act[name] = dict(value) if isinstance(value, dict) else value
    env.check(cell_id, expected=exp, actual=act)


async def _run_page_scenario(env, *, level_code, n_flag_code, s1, first_vpn,
                             middle_vpn, last_vpn, adjacent_vpn,
                             hit_cell, ppn_cell, boundary_cell):
    await env.write(s1=s1)
    await env.idle(1)

    exp_first = env.predict(vpn=first_vpn)
    resp_first = await env.read(0, vpn=first_vpn)
    env.check(hit_cell, expected=exp_first["hit"], actual=resp_first.hit)
    env.check(ppn_cell, expected=exp_first["ppn_0"], actual=resp_first.ppn_0)
    env.coverage.sample_page(
        level=level_code, n_flag=n_flag_code, position="first",
        hit=resp_first.hit,
    )

    exp_mid = env.predict(vpn=middle_vpn)
    resp_mid = await env.read(0, vpn=middle_vpn)
    env.check(hit_cell, expected=exp_mid["hit"], actual=resp_mid.hit)
    env.check(ppn_cell, expected=exp_mid["ppn_0"], actual=resp_mid.ppn_0)
    env.coverage.sample_page(
        level=level_code, n_flag=n_flag_code, position="middle",
        hit=resp_mid.hit,
    )

    exp_last = env.predict(vpn=last_vpn)
    resp_last = await env.read(0, vpn=last_vpn)
    env.check(hit_cell, expected=exp_last["hit"], actual=resp_last.hit)
    env.check(ppn_cell, expected=exp_last["ppn_0"], actual=resp_last.ppn_0)
    env.coverage.sample_page(
        level=level_code, n_flag=n_flag_code, position="last",
        hit=resp_last.hit,
    )

    exp_adj = env.predict(vpn=adjacent_vpn)
    resp_adj = await env.read(0, vpn=adjacent_vpn)
    env.check(
        boundary_cell,
        expected={"last_hit": exp_last["hit"], "adjacent_hit": exp_adj["hit"]},
        actual={"last_hit": resp_last.hit, "adjacent_hit": resp_adj.hit},
    )
    env.coverage.sample_page(
        level=level_code, n_flag=n_flag_code, position="adjacent_outside",
        hit=resp_adj.hit,
    )


@pytest.mark.scenario("S-COLD-RESET-EMPTY")
async def test_cold_reset_empty(uca_wrapper_dtlb_store_env):
    """S-COLD-RESET-EMPTY (M-COLD-R0-MISS, M-COLD-R1-MISS, M-COLD-CONCURRENT).

    Stimulus: after reset release, query the empty table on lane 0 only, lane 1
    only, and both lanes together with two distinct VPNs while write stays idle.
    Expected: on the fixed next cycle each participating lane returns hit=0 with
    no cross-lane crosstalk; the non-requested lane has no response attribution.
    Completion: sample and compare each participating lane on the next cycle,
    confirm every consumed response follows a req_valid=1 edge, and finish with
    outstanding == 0.
    """
    env = uca_wrapper_dtlb_store_env
    vpn0 = 0x12340
    vpn1 = 0x12344

    exp0 = env.predict(vpn=vpn0)
    res0 = await env.read_pair(request0={"vpn": vpn0}, request1=None)
    assert res0.requested == frozenset({0})
    with pytest.raises(KeyError):
        res0.response(1)
    resp0 = env.response(res0, 0)
    env.check("M-COLD-R0-MISS", expected=exp0["hit"], actual=resp0.hit)
    env.coverage.sample_cold(
        read_accepted=True, request_pattern="r0_only", observed_outcome="miss"
    )

    exp1 = env.predict(vpn=vpn1)
    res1 = await env.read_pair(request0=None, request1={"vpn": vpn1})
    assert res1.requested == frozenset({1})
    with pytest.raises(KeyError):
        res1.response(0)
    resp1 = env.response(res1, 1)
    env.check("M-COLD-R1-MISS", expected=exp1["hit"], actual=resp1.hit)
    env.coverage.sample_cold(
        read_accepted=True, request_pattern="r1_only", observed_outcome="miss"
    )

    expc0 = env.predict(vpn=vpn0)
    expc1 = env.predict(vpn=vpn1)
    resc = await env.read_pair(request0={"vpn": vpn0}, request1={"vpn": vpn1})
    assert resc.requested == frozenset({0, 1})
    res0c = env.response(resc, 0)
    res1c = env.response(resc, 1)
    env.check(
        "M-COLD-CONCURRENT",
        expected={"lane0": expc0["hit"], "lane1": expc1["hit"]},
        actual={"lane0": res0c.hit, "lane1": res1c.hit},
    )
    env.coverage.sample_cold(
        read_accepted=True, request_pattern="both_ports", observed_outcome="miss"
    )

    assert env.outstanding == 0


@pytest.mark.scenario("S-COLD-BUBBLE")
async def test_cold_bubble(uca_wrapper_dtlb_store_env):
    """S-COLD-BUBBLE (M-COLD-BUBBLE-IGNORE, M-COLD-AFTER-BUBBLE).

    Stimulus: write a legal leaf entry and confirm a hit; then drive a bubble
    edge with req_valid=0 on both lanes while keeping other inputs idle; on the
    following edge issue a fresh VPN request.
    Expected: the bubble's retained response level is not consumed as a valid
    response, and the next request's response belongs only to that request.
    Completion: classify each next-cycle snapshot by the previous req_valid
    history, compare the fresh request result, and finish with outstanding == 0.
    """
    env = uca_wrapper_dtlb_store_env
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await env.write(s1=_sector_entry())
    await env.idle(1)

    hit_res = await env.read_pair(request0={"vpn": 0x12342}, request1=None)
    hit_resp = env.response(hit_res, 0)
    expected_hit = env.predict(vpn=0x12342)
    assert hit_resp.hit == expected_hit["hit"] == 1

    bubble = await env.read_pair(
        request0={"valid": 0, "vpn": 0x12342},
        request1={"valid": 0, "vpn": 0x12342},
    )
    raw_retained = bubble.observed[0].hit
    print(
        f"bubble observation: tick={bubble.tick} "
        f"requested={sorted(bubble.requested)} raw_lane0_hit={raw_retained}"
    )
    env.check(
        "M-COLD-BUBBLE-IGNORE",
        expected={"requested": [], "consumed_responses": 0},
        actual={
            "requested": sorted(bubble.requested),
            "consumed_responses": len(bubble.responses),
        },
    )
    env.coverage.sample_cold(read_accepted=False, bubble_kind="bubble_after_hit")

    fresh_vpn = 0x12343
    expected_fresh = env.predict(vpn=fresh_vpn)
    fresh_res = await env.read_pair(request0={"vpn": fresh_vpn}, request1=None)
    assert fresh_res.requested == frozenset({0})
    with pytest.raises(KeyError):
        fresh_res.response(1)
    fresh_resp = env.response(fresh_res, 0)
    env.check(
        "M-COLD-AFTER-BUBBLE",
        expected=expected_fresh["hit"],
        actual=fresh_resp.hit,
    )
    env.coverage.sample_cold(
        read_accepted=True,
        request_pattern="r0_only",
        observed_outcome="miss",
        bubble_kind="read_after_bubble",
    )
    assert env.outstanding == 0


@pytest.mark.scenario("S-SECTOR-SUBPAGES")
async def test_sector_subpages(uca_wrapper_dtlb_store_env):
    """S-SECTOR-SUBPAGES (M-SECTOR-8-SELECT, M-SECTOR-8-PPNLOW).

    Stimulus: reset, write one 4KiB leaf with valididx_0..7 all 1 and distinct
    ppn_low_0..7 values (including 0 and 7); after an idle cycle query
    vpn=0x12340..0x12347 while rotating read lanes.
    Expected: each subpage query returns hit=1 on the next cycle and ppn_0 low
    3 bits equal that subpage's ppn_low with the high bits from the entry ppn.
    Completion: compare all 8 next-cycle responses for hit and ppn_low mapping
    with no omission, duplication or misindexing, then finish cleanly.
    """
    env = uca_wrapper_dtlb_store_env
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await env.write(
        s1=_sector_entry(
            tag=0x2468,
            valididx=0xFF,
            ppn_low={idx: idx for idx in range(8)},
        )
    )
    await env.idle(1)
    for idx in range(8):
        vpn = 0x12340 + idx
        lane = idx % 2
        exp = env.predict(vpn=vpn)
        resp = await env.read(lane, vpn=vpn)
        env.check("M-SECTOR-8-SELECT", expected=exp["hit"], actual=resp.hit)
        env.check("M-SECTOR-8-PPNLOW", expected=exp["ppn_0"], actual=resp.ppn_0)
        env.coverage.sample_sector(
            read_port=f"r{lane}",
            subpage_index=idx,
            request_class="valid_subpage",
            hit=resp.hit,
            concurrency="single_port",
            ppn_low=resp.ppn_0 & 0x7,
            perm_vra="vra_all_set" if (
                resp.perm_0["v"] == 1 and resp.perm_0["r"] == 1
                and resp.perm_0["a"] == 1
            ) else "other",
        )
    assert env.outstanding == 0


@pytest.mark.scenario("S-SECTOR-PORTS-CONC")
async def test_sector_ports_conc(uca_wrapper_dtlb_store_env):
    """S-SECTOR-PORTS-CONC (M-SECTOR-R1-HIT, M-SECTOR-SAMEPAGE-CONC,
    M-SECTOR-CROSSPAGE-CONC).

    Stimulus: after the CK-SECTOR leaf entry exists, query the hit VPN on lane 1
    alone; then drive both read lanes on the same edge for the same page
    (valid 0x12342 vs invalid 0x12343) and for different pages (hit page vs
    mismatching tag).
    Expected: lane 1 hit matches lane 0 PPN/fields; same-page concurrent lane 0
    hits and lane 1 misses; cross-page results follow each lane's own VPN with
    no crosstalk.
    Completion: compare each lane on the next cycle, verify per-lane attribution
    and no contamination, and finish with all requests consumed.
    """
    env = uca_wrapper_dtlb_store_env
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await env.write(s1=_sector_entry())
    await env.idle(1)

    exp_r1 = env.predict(vpn=0x12342)
    r1 = await env.read(1, vpn=0x12342)
    env.check(
        "M-SECTOR-R1-HIT",
        expected={
            "hit": exp_r1["hit"],
            "ppn_0": exp_r1["ppn_0"],
            "perm_0": exp_r1["perm_0"],
        },
        actual={
            "hit": r1.hit,
            "ppn_0": r1.ppn_0,
            "perm_0": dict(r1.perm_0),
        },
    )
    env.coverage.sample_sector(
        read_port="r1", subpage_index=2, request_class="valid_subpage",
        hit=r1.hit, concurrency="single_port",
        ppn_low=r1.ppn_0 & 0x7,
        perm_vra="vra_all_set" if (
            r1.perm_0["v"] == 1 and r1.perm_0["r"] == 1 and r1.perm_0["a"] == 1
        ) else "other",
    )

    exp_sp0 = env.predict(vpn=0x12342)
    exp_sp1 = env.predict(vpn=0x12343)
    sp = await env.read_pair(
        request0={"vpn": 0x12342}, request1={"vpn": 0x12343}
    )
    assert sp.requested == frozenset({0, 1})
    sp0 = env.response(sp, 0)
    sp1 = env.response(sp, 1)
    env.check(
        "M-SECTOR-SAMEPAGE-CONC",
        expected={
            "lane0": {"hit": exp_sp0["hit"], "ppn_0": exp_sp0["ppn_0"]},
            "lane1": {"hit": exp_sp1["hit"], "ppn_0": exp_sp1["ppn_0"]},
        },
        actual={
            "lane0": {"hit": sp0.hit, "ppn_0": sp0.ppn_0},
            "lane1": {"hit": sp1.hit, "ppn_0": sp1.ppn_0},
        },
    )
    env.coverage.sample_sector(
        read_port="r0", subpage_index=2, request_class="valid_subpage",
        hit=sp0.hit, concurrency="same_page_concurrent",
        ppn_low=sp0.ppn_0 & 0x7, perm_vra="vra_all_set",
    )
    env.coverage.sample_sector(
        read_port="r1", subpage_index=3, request_class="invalid_subpage",
        hit=sp1.hit, concurrency="same_page_concurrent",
    )

    exp_cp0 = env.predict(vpn=0x12342)
    exp_cp1 = env.predict(vpn=0x1234A)
    cp = await env.read_pair(
        request0={"vpn": 0x12342}, request1={"vpn": 0x1234A}
    )
    assert cp.requested == frozenset({0, 1})
    cp0 = env.response(cp, 0)
    cp1 = env.response(cp, 1)
    env.check(
        "M-SECTOR-CROSSPAGE-CONC",
        expected={
            "lane0": {"hit": exp_cp0["hit"], "ppn_0": exp_cp0["ppn_0"]},
            "lane1": {"hit": exp_cp1["hit"], "ppn_0": exp_cp1["ppn_0"]},
        },
        actual={
            "lane0": {"hit": cp0.hit, "ppn_0": cp0.ppn_0},
            "lane1": {"hit": cp1.hit, "ppn_0": cp1.ppn_0},
        },
    )
    env.coverage.sample_sector(
        read_port="r0", subpage_index=2, request_class="valid_subpage",
        hit=cp0.hit, concurrency="cross_page_concurrent",
        ppn_low=cp0.ppn_0 & 0x7, perm_vra="vra_all_set",
    )
    env.coverage.sample_sector(
        read_port="r1", subpage_index=2, request_class="tag_mismatch",
        hit=cp1.hit, concurrency="cross_page_concurrent",
    )
    assert env.outstanding == 0


@pytest.mark.scenario("S-ID-ASID")
async def test_id_asid(uca_wrapper_dtlb_store_env):
    """S-ID-ASID (M-ID-ASID-HIT, M-ID-ASID-MISS, M-ID-ASID-RESTORE).

    Stimulus: reset and write a non-global leaf (perm_g=0) with asid=3 and
    matching CSR/VMID; query to confirm hit; change only CSR satp_asid to 4 and
    query again; restore satp_asid=3 and query again.
    Expected: next-cycle hit=1 for ASID=3, hit=0 after the ASID change, and
    hit=1 again after restore, with no extra responses.
    Completion: compare all three next-cycle hits, confirming the single-field
    ASID change and restore produce observable differences, then finish cleanly.
    """
    env = uca_wrapper_dtlb_store_env
    vpn = 0x12342
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await env.write(s1=_sector_entry(asid=3, vmid=0, perm_g=0))
    await env.idle(1)

    exp_hit = env.predict(vpn=vpn)
    resp_hit = await env.read(0, vpn=vpn)
    env.check("M-ID-ASID-HIT", expected=exp_hit["hit"], actual=resp_hit.hit)
    env.coverage.sample_id_scope(
        scope="nonglobal", identity_field="asid", step="initial", hit=resp_hit.hit
    )

    env.configure_csr(satp_asid=4)
    exp_miss = env.predict(vpn=vpn)
    resp_miss = await env.read(0, vpn=vpn)
    env.check("M-ID-ASID-MISS", expected=exp_miss["hit"], actual=resp_miss.hit)
    env.coverage.sample_id_scope(
        scope="nonglobal", identity_field="asid", step="change", hit=resp_miss.hit
    )

    env.configure_csr(satp_asid=3)
    exp_restore = env.predict(vpn=vpn)
    resp_restore = await env.read(0, vpn=vpn)
    env.check(
        "M-ID-ASID-RESTORE", expected=exp_restore["hit"], actual=resp_restore.hit
    )
    env.coverage.sample_id_scope(
        scope="nonglobal", identity_field="asid", step="restore", hit=resp_restore.hit
    )
    assert env.outstanding == 0


@pytest.mark.scenario("S-ID-VMID")
async def test_id_vmid(uca_wrapper_dtlb_store_env):
    """S-ID-VMID (M-ID-VMID-MISS, M-ID-VMID-RESTORE).

    Stimulus: reset and write a non-global leaf with non-zero vmid=v and
    matching ASID; in the virtual-mode context (request s2xlate=1 so VMID
    participates) query to confirm hit; change only CSR hgatp_vmid to v' and
    query; restore vmid=v and query.
    Expected: hit=1 with v, hit=0 with v', hit=1 after restore on the next cycle
    of each query.
    Completion: compare all three next-cycle hits, confirming VMID changes alone
    cause the observable miss and restore, then finish cleanly.
    """
    env = uca_wrapper_dtlb_store_env
    vpn = 0x12342
    vmid = 5
    env.configure_csr(satp_asid=3, vsatp_asid=3, hgatp_vmid=vmid)
    await env.write(s1=_sector_entry(asid=3, vmid=vmid, perm_g=0), s2xlate=1)
    await env.idle(1)

    exp_init = env.predict(vpn=vpn, s2xlate=1)
    resp_init = await env.read(0, vpn=vpn, s2xlate=1)
    assert resp_init.hit == exp_init["hit"] == 1
    env.coverage.sample_id_scope(
        scope="nonglobal", identity_field="vmid", step="initial", hit=resp_init.hit
    )

    env.configure_csr(hgatp_vmid=6)
    exp_miss = env.predict(vpn=vpn, s2xlate=1)
    resp_miss = await env.read(0, vpn=vpn, s2xlate=1)
    env.check("M-ID-VMID-MISS", expected=exp_miss["hit"], actual=resp_miss.hit)
    env.coverage.sample_id_scope(
        scope="nonglobal", identity_field="vmid", step="change", hit=resp_miss.hit
    )

    env.configure_csr(hgatp_vmid=vmid)
    exp_restore = env.predict(vpn=vpn, s2xlate=1)
    resp_restore = await env.read(0, vpn=vpn, s2xlate=1)
    env.check(
        "M-ID-VMID-RESTORE", expected=exp_restore["hit"], actual=resp_restore.hit
    )
    env.coverage.sample_id_scope(
        scope="nonglobal", identity_field="vmid", step="restore", hit=resp_restore.hit
    )
    assert env.outstanding == 0


@pytest.mark.scenario("S-ID-GLOBAL")
async def test_id_global(uca_wrapper_dtlb_store_env):
    """S-ID-GLOBAL (M-ID-GLOBAL-ASID, M-ID-GLOBAL-VMID-MISS,
    M-ID-GLOBAL-VMID-RESTORE).

    Stimulus: reset and write a global leaf (perm_g=1) with asid=3 and non-zero
    vmid=v; confirm hit; in the virtual-mode context (request s2xlate=1) change
    only CSR vsatp_asid to 4 then restore 3; change only CSR hgatp_vmid to v'
    then restore v.
    Expected: global entry still hits after the ASID change (ASID exempt), but
    misses after the VMID change and hits again after VMID restore.
    Completion: compare each next-cycle hit for the ASID and VMID change/restore
    steps, showing both the exemption and the VMID check, then finish cleanly.
    """
    env = uca_wrapper_dtlb_store_env
    vpn = 0x12342
    vmid = 5
    env.configure_csr(satp_asid=3, vsatp_asid=3, hgatp_vmid=vmid)
    await env.write(s1=_sector_entry(asid=3, vmid=vmid, perm_g=1), s2xlate=1)
    await env.idle(1)

    exp_init = env.predict(vpn=vpn, s2xlate=1)
    resp_init = await env.read(0, vpn=vpn, s2xlate=1)
    assert resp_init.hit == exp_init["hit"] == 1
    env.coverage.sample_id_scope(
        scope="global", identity_field="asid", step="initial", hit=resp_init.hit
    )
    env.coverage.sample_id_scope(
        scope="global", identity_field="vmid", step="initial", hit=resp_init.hit
    )

    env.configure_csr(vsatp_asid=4)
    exp_asid_change = env.predict(vpn=vpn, s2xlate=1)
    resp_asid_change = await env.read(0, vpn=vpn, s2xlate=1)
    env.check(
        "M-ID-GLOBAL-ASID",
        expected=exp_asid_change["hit"],
        actual=resp_asid_change.hit,
    )
    env.coverage.sample_id_scope(
        scope="global", identity_field="asid", step="change", hit=resp_asid_change.hit
    )

    env.configure_csr(vsatp_asid=3)
    exp_asid_restore = env.predict(vpn=vpn, s2xlate=1)
    resp_asid_restore = await env.read(0, vpn=vpn, s2xlate=1)
    env.check(
        "M-ID-GLOBAL-ASID",
        expected=exp_asid_restore["hit"],
        actual=resp_asid_restore.hit,
    )
    env.coverage.sample_id_scope(
        scope="global", identity_field="asid", step="restore", hit=resp_asid_restore.hit
    )

    env.configure_csr(hgatp_vmid=6)
    exp_vmid_miss = env.predict(vpn=vpn, s2xlate=1)
    resp_vmid_miss = await env.read(0, vpn=vpn, s2xlate=1)
    env.check(
        "M-ID-GLOBAL-VMID-MISS",
        expected=exp_vmid_miss["hit"],
        actual=resp_vmid_miss.hit,
    )
    env.coverage.sample_id_scope(
        scope="global", identity_field="vmid", step="change", hit=resp_vmid_miss.hit
    )

    env.configure_csr(hgatp_vmid=vmid)
    exp_vmid_restore = env.predict(vpn=vpn, s2xlate=1)
    resp_vmid_restore = await env.read(0, vpn=vpn, s2xlate=1)
    env.check(
        "M-ID-GLOBAL-VMID-RESTORE",
        expected=exp_vmid_restore["hit"],
        actual=resp_vmid_restore.hit,
    )
    env.coverage.sample_id_scope(
        scope="global", identity_field="vmid", step="restore", hit=resp_vmid_restore.hit
    )
    assert env.outstanding == 0


@pytest.mark.scenario("S-PAGE-L0")
async def test_page_l0(uca_wrapper_dtlb_store_env):
    """S-PAGE-L0 (M-PAGE-L0-HIT, M-PAGE-L0-PPN, M-PAGE-L0-BOUNDARY).

    Stimulus: reset and write a level=0, n=0 4KiB leaf with valididx all 1;
    query the first and last pages of the aligned range, then the adjacent next
    4KiB page with tag+1.
    Expected: in-range queries return hit=1 with ppn_0 composed from the entry
    ppn and selected ppn_low; the adjacent page misses due to tag mismatch.
    Completion: compare hit and PPN on the next cycle of each query, covering
    the level0 last-page and adjacent-page boundary, then finish cleanly.
    """
    env = uca_wrapper_dtlb_store_env
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await _run_page_scenario(
        env,
        level_code="L0",
        n_flag_code="n0",
        s1=_sector_entry(
            level=0,
            n=0,
            tag=0x2468,
            valididx=0xFF,
            ppn=0x34560 >> 3,
            ppn_low={idx: idx for idx in range(8)},
        ),
        first_vpn=0x12340,
        middle_vpn=0x12343,
        last_vpn=0x12347,
        adjacent_vpn=0x12348,
        hit_cell="M-PAGE-L0-HIT",
        ppn_cell="M-PAGE-L0-PPN",
        boundary_cell="M-PAGE-L0-BOUNDARY",
    )
    assert env.outstanding == 0


@pytest.mark.scenario("S-PAGE-L1")
async def test_page_l1(uca_wrapper_dtlb_store_env):
    """S-PAGE-L1 (M-PAGE-L1-HIT, M-PAGE-L1-PPN, M-PAGE-L1-BOUNDARY).

    Stimulus: reset and write a level=1 2MiB aligned large-page leaf with
    valididx all 1; query offset 0, middle and last pages of the aligned range,
    then the adjacent out-of-boundary VPN with tag+1.
    Expected: in-range queries return hit=1 with ppn_0 low 9 bits from the read
    VPN and high bits from the entry ppn; the out-of-range VPN misses.
    Completion: compare hit and ppn_0 low 9 bits on each next cycle, confirming
    the last page hits and the adjacent page misses, then finish cleanly.
    """
    env = uca_wrapper_dtlb_store_env
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await _run_page_scenario(
        env,
        level_code="L1",
        n_flag_code="n0",
        s1=_sector_entry(
            level=1,
            n=0,
            tag=0x2000,
            valididx=0xFF,
            ppn=0x10000,
            ppn_low={idx: 0 for idx in range(8)},
        ),
        first_vpn=0x10000,
        middle_vpn=0x10100,
        last_vpn=0x101FF,
        adjacent_vpn=0x10200,
        hit_cell="M-PAGE-L1-HIT",
        ppn_cell="M-PAGE-L1-PPN",
        boundary_cell="M-PAGE-L1-BOUNDARY",
    )
    assert env.outstanding == 0


@pytest.mark.scenario("S-PAGE-L2")
async def test_page_l2(uca_wrapper_dtlb_store_env):
    """S-PAGE-L2 (M-PAGE-L2-HIT, M-PAGE-L2-PPN, M-PAGE-L2-BOUNDARY).

    Stimulus: reset and write a level=2 1GiB aligned large-page leaf with
    valididx all 1; query offset 0, middle and last pages of the aligned range,
    then the adjacent out-of-boundary VPN with tag+1.
    Expected: in-range queries return hit=1 with ppn_0 low 18 bits from the read
    VPN and high bits from the entry ppn; the out-of-range VPN misses.
    Completion: compare hit and ppn_0 low 18 bits on each next cycle, confirming
    the last page hits and the adjacent page misses, then finish cleanly.
    """
    env = uca_wrapper_dtlb_store_env
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await _run_page_scenario(
        env,
        level_code="L2",
        n_flag_code="n0",
        s1=_sector_entry(
            level=2,
            n=0,
            tag=0x8000,
            valididx=0xFF,
            ppn=0x20000,
            ppn_low={idx: 0 for idx in range(8)},
        ),
        first_vpn=0x40000,
        middle_vpn=0x60000,
        last_vpn=0x7FFFF,
        adjacent_vpn=0x80000,
        hit_cell="M-PAGE-L2-HIT",
        ppn_cell="M-PAGE-L2-PPN",
        boundary_cell="M-PAGE-L2-BOUNDARY",
    )
    assert env.outstanding == 0


@pytest.mark.scenario("S-PAGE-L3")
async def test_page_l3(uca_wrapper_dtlb_store_env):
    """S-PAGE-L3 (M-PAGE-L3-HIT, M-PAGE-L3-PPN, M-PAGE-L3-BOUNDARY).

    Stimulus: reset and write a level=3 512GiB aligned large-page leaf with
    valididx all 1; query offset 0, middle and last pages of the aligned range,
    then the adjacent out-of-boundary VPN with tag+1.
    Expected: in-range queries return hit=1 with ppn_0 low 27 bits from the read
    VPN and high bits from the entry ppn; the out-of-range VPN misses.
    Completion: compare hit and ppn_0 low 27 bits on each next cycle, confirming
    the last page hits and the adjacent page misses, then finish cleanly.
    """
    env = uca_wrapper_dtlb_store_env
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await _run_page_scenario(
        env,
        level_code="L3",
        n_flag_code="n0",
        s1=_sector_entry(
            level=3,
            n=0,
            tag=0x1000000,
            valididx=0xFF,
            ppn=0x08000000,
            ppn_low={idx: 0 for idx in range(8)},
        ),
        first_vpn=0x08000000,
        middle_vpn=0x0C000000,
        last_vpn=0x0FFFFFFF,
        adjacent_vpn=0x10000000,
        hit_cell="M-PAGE-L3-HIT",
        ppn_cell="M-PAGE-L3-PPN",
        boundary_cell="M-PAGE-L3-BOUNDARY",
    )
    assert env.outstanding == 0


@pytest.mark.scenario("S-PAGE-N1")
async def test_page_n1(uca_wrapper_dtlb_store_env):
    """S-PAGE-N1 (M-PAGE-N1-PPN, M-PAGE-N1-BOUNDARY).

    Stimulus: reset and write a level=0, entry_n=1 aligned leaf with valididx
    all 1 and a distinguishable entry ppn low 4 bits; query multiple VPNs in the
    aligned range covering different low-4-bit values, then the adjacent
    out-of-range VPN.
    Expected: in-range queries return hit=1 with ppn_0 low 4 bits replaced from
    the read VPN and the other bits from the entry ppn; the adjacent VPN misses.
    Completion: compare hit and ppn_0 low 4-bit replacement for each value and
    the boundary miss on the next cycle, then finish cleanly.
    """
    env = uca_wrapper_dtlb_store_env
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await _run_page_scenario(
        env,
        level_code="L0",
        n_flag_code="n1",
        s1=_sector_entry(
            level=0,
            n=1,
            tag=0x2468,
            valididx=0xFF,
            ppn=(0x34560 >> 3) + 1,
            ppn_low={idx: 0 for idx in range(8)},
        ),
        first_vpn=0x12340,
        middle_vpn=0x12348,
        last_vpn=0x1234F,
        adjacent_vpn=0x12350,
        hit_cell="M-PAGE-N1-PPN",
        ppn_cell="M-PAGE-N1-PPN",
        boundary_cell="M-PAGE-N1-BOUNDARY",
    )
    assert env.outstanding == 0


@pytest.mark.scenario("S-CLEAR-FENCE")
async def test_clear_fence(uca_wrapper_dtlb_store_env):
    """S-CLEAR-FENCE (M-CLEAR-POST-MISS).

    Stimulus: reset, write a leaf and confirm a real hit; then on an edge with
    no read request drive ordinary global sfence (valid=1, rs1=1, rs2=1, hv=0,
    hg=0); on the next edge issue a new read for the original VPN.
    Expected: the post-sfence read returns hit=0 on its next cycle and does not
    deliver the old entry fields.
    Completion: compare hit 1 before the flush and hit 0 after it, confirm no
    stale field delivery, and finish with all queries consumed.
    """
    env = uca_wrapper_dtlb_store_env
    vpn = 0x12342
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await env.write(s1=_sector_entry())
    await env.idle(1)

    exp_pre = env.predict(vpn=vpn)
    pre = await env.read(0, vpn=vpn)
    assert pre.hit == exp_pre["hit"] == 1
    env.coverage.sample_clear(event="read", clear_case="pre_fence", hit=pre.hit)

    await env.sfence(rs1=1, rs2=1, hv=0, hg=0)
    env.coverage.sample_clear(event="fence", fence_kind="ordinary_global")

    exp_post = env.predict(vpn=vpn)
    post = await env.read(0, vpn=vpn)
    _check_response_fields(env, "M-CLEAR-POST-MISS", exp_post, post)
    env.coverage.sample_clear(
        event="read", clear_case="post_fence_read", hit=post.hit
    )
    assert env.outstanding == 0


@pytest.mark.scenario("S-CLEAR-ORDER")
async def test_clear_order(uca_wrapper_dtlb_store_env):
    """S-CLEAR-ORDER (M-CLEAR-PRIOR-HIT; M-CLEAR-SAME-CYCLE is a gap unit).

    Stimulus: with a hit leaf present, sample a read for the old key on the edge
    before an ordinary global sfence so its response is consumed on the sfence
    edge; also issue a fresh read after the sfence; additionally sample the
    documented same-edge sfence+read observation.
    Expected: the prior-sampled old read returns hit=1 on the next cycle, the
    post-sfence new read returns hit=0; the same-edge read is recorded as a gap
    without a preset expectation until an independent source confirms it.
    Completion: compare (a) and (b) at the fixed next cycle, record the (c)
    sampled edge and observation without counting it as pass, and finish cleanly.
    """
    env = uca_wrapper_dtlb_store_env
    vpn = 0x12342
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await env.write(s1=_sector_entry())
    await env.idle(1)

    exp_pre = env.predict(vpn=vpn)
    pre = await env.read(0, vpn=vpn)
    assert pre.hit == exp_pre["hit"] == 1
    env.coverage.sample_clear(event="read", clear_case="pre_fence", hit=pre.hit)

    exp_prior = env.predict(vpn=vpn)
    prior_res = await env.read_pair(request0={"vpn": vpn}, request1=None)
    prior = env.response(prior_res, 0)
    env.check("M-CLEAR-PRIOR-HIT", expected=exp_prior["hit"], actual=prior.hit)
    env.coverage.sample_clear(
        event="read", clear_case="prior_read_before_fence", hit=prior.hit
    )

    await env.sfence(rs1=1, rs2=1, hv=0, hg=0)
    env.coverage.sample_clear(event="fence", fence_kind="ordinary_global")

    exp_post = env.predict(vpn=vpn)
    post = await env.read(0, vpn=vpn)
    assert post.hit == exp_post["hit"] == 0
    env.coverage.sample_clear(
        event="read", clear_case="post_fence_read", hit=post.hit
    )

    await env.write(s1=_sector_entry())
    await env.idle(1)
    pre_c = await env.read(0, vpn=vpn)
    assert pre_c.hit == 1
    same_res = await env.sfence(
        rs1=1, rs2=1, hv=0, hg=0, read0={"vpn": vpn}
    )
    assert same_res.requested == frozenset({0})
    same_resp = env.response(same_res, 0)
    print(
        "M-CLEAR-SAME-CYCLE gap observation (no preset expectation): "
        f"tick={same_res.tick} old_key_hit={same_resp.hit} "
        f"ppn_0={same_resp.ppn_0:#x}"
    )
    env.coverage.sample_clear(
        event="fence",
        fence_kind="ordinary_global",
        unconfirmed_case="same_cycle_read_fence",
    )
    assert env.outstanding == 0


@pytest.mark.scenario("S-CLEAR-RECOVERY")
async def test_clear_recovery(uca_wrapper_dtlb_store_env):
    """S-CLEAR-RECOVERY (M-CLEAR-RECOVERY-HIT, M-CLEAR-RESET-HIT).

    Stimulus: after an ordinary global sfence, (a) without reset rewrite the
    same leaf or a new key and query after an idle cycle; (b) apply reset,
    release it, rewrite the same leaf and query after an idle cycle.
    Expected: both post-rewrite queries return hit=1 on the next cycle with the
    newly written PPN and fields.
    Completion: compare hit and fields after each rewrite, confirming recovery
    without stale responses being treated as new, then finish cleanly.
    """
    env = uca_wrapper_dtlb_store_env
    vpn = 0x12342
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await env.write(s1=_sector_entry())
    await env.idle(1)
    pre = await env.read(0, vpn=vpn)
    assert pre.hit == 1

    await env.sfence(rs1=1, rs2=1, hv=0, hg=0)
    env.coverage.sample_clear(event="fence", fence_kind="ordinary_global")

    await env.write(s1=_sector_entry())
    await env.idle(1)
    exp_a = env.predict(vpn=vpn)
    resp_a = await env.read(0, vpn=vpn)
    _check_response_fields(env, "M-CLEAR-RECOVERY-HIT", exp_a, resp_a)
    env.coverage.sample_clear(
        event="read", clear_case="rewrite_no_reset", hit=resp_a.hit
    )

    await env.reset()
    await env.write(s1=_sector_entry())
    await env.idle(1)
    exp_b = env.predict(vpn=vpn)
    resp_b = await env.read(0, vpn=vpn)
    _check_response_fields(env, "M-CLEAR-RESET-HIT", exp_b, resp_b)
    env.coverage.sample_clear(
        event="read", clear_case="rewrite_after_reset", hit=resp_b.hit
    )
    assert env.outstanding == 0


@pytest.mark.scenario("S-COLLISION-SAME")
async def test_collision_same(uca_wrapper_dtlb_store_env):
    """S-COLLISION-SAME (M-COLL-SAME-OLD-MISS, M-COLL-NEW-NO-BYPASS,
    M-COLL-NEXT-READ).

    Stimulus: reset and write old leaf A, then on the immediately following edge
    write new entry B while querying the old key on lane 0 and the new key on
    lane 1; on a later edge query new key B alone.
    Expected: the same-edge old-key query returns hit=0 on the next cycle (old
    target excluded) and the same-edge new-key query returns hit=0 (no bypass);
    the next standalone query for B returns hit=1 with B PPN/fields.
    Completion: compare the three next-cycle responses, confirm the first two
    miss and the later read consumes the new value, then finish cleanly.
    """
    env = uca_wrapper_dtlb_store_env
    vpn_a = 0x12342
    vpn_b = (0x2469 << 3) | 2  # 0x1234A
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await env.write(s1=_sector_entry())
    await env.idle(1)
    pre = await env.read(0, vpn=vpn_a)
    assert pre.hit == 1

    await env.reset()
    entry_a = _sector_entry()
    entry_b = _sector_entry(
        tag=0x2469,
        ppn=0x50000 >> 3,
        ppn_low={2: 6},
        perm_x=1,
    )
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
    env.coverage.sample_collision(collision_case="same_cycle_old", hit=old_resp.hit)
    env.coverage.sample_collision(collision_case="same_cycle_new", hit=new_resp.hit)

    exp_b = env.predict(vpn=vpn_b)
    next_resp = await env.read(0, vpn=vpn_b)
    _check_response_fields(env, "M-COLL-NEXT-READ", exp_b, next_resp)
    env.coverage.sample_collision(collision_case="next_read_new", hit=next_resp.hit)
    assert env.outstanding == 0


@pytest.mark.scenario("S-COLLISION-OTHER")
async def test_collision_other(uca_wrapper_dtlb_store_env):
    """S-COLLISION-OTHER (M-COLL-CROSSPORT, M-COLL-TWO-PORT; M-COLL-DIFFWAY-OLD-HIT
    is a gap unit).

    Stimulus: after old entry A exists, (a) observe the same-edge write to a
    different way while querying old key A (dependent on the open replacement
    tree model); (b) drive both read lanes on the same edge with different VPNs
    including same-edge write-related items, rotating lane combinations.
    Expected: (b) each lane returns hit/fields from its own VPN with no
    cross-lane crosstalk; (a) is recorded as a gap unless an independent
    replacement model establishes the different-way precondition.
    Completion: compare both lanes per cycle for (b), record the (a) feasibility
    and gap status, and finish with all requests consumed.
    """
    env = uca_wrapper_dtlb_store_env
    vpn_a = 0x12342
    vpn_b = (0x2469 << 3) | 2  # 0x1234A
    vpn_c = (0x246A << 3) | 2  # 0x12352
    vpn_d = (0x246B << 3) | 2  # 0x1235A
    miss1 = 0x20000
    miss2 = 0x20008
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await env.write(s1=_sector_entry())
    await env.idle(1)
    await env.write(
        s1=_sector_entry(tag=0x2469, ppn=0x50000 >> 3, ppn_low={2: 6}, perm_x=1)
    )
    await env.idle(1)

    exp_a = env.predict(vpn=vpn_a)
    exp_miss1 = env.predict(vpn=miss1)
    res1 = await env.read_pair(request0={"vpn": vpn_a}, request1={"vpn": miss1})
    assert res1.requested == frozenset({0, 1})
    r1_0 = env.response(res1, 0)
    r1_1 = env.response(res1, 1)
    env.check(
        "M-COLL-CROSSPORT",
        expected={
            "lane0": {"hit": exp_a["hit"], "ppn_0": exp_a["ppn_0"]},
            "lane1": {"hit": exp_miss1["hit"], "ppn_0": exp_miss1["ppn_0"]},
        },
        actual={
            "lane0": {"hit": r1_0.hit, "ppn_0": r1_0.ppn_0},
            "lane1": {"hit": r1_1.hit, "ppn_0": r1_1.ppn_0},
        },
    )
    env.coverage.sample_collision(collision_case="cross_port_hit", hit=r1_0.hit)
    env.coverage.sample_collision(collision_case="cross_port_miss", hit=r1_1.hit)
    env.coverage.sample_collision(collision_case="two_port_r0", hit=r1_0.hit)
    env.coverage.sample_collision(collision_case="two_port_r1", hit=r1_1.hit)

    exp_b = env.predict(vpn=vpn_b)
    exp_miss2 = env.predict(vpn=miss2)
    res2 = await env.read_pair(request0={"vpn": miss2}, request1={"vpn": vpn_b})
    assert res2.requested == frozenset({0, 1})
    r2_0 = env.response(res2, 0)
    r2_1 = env.response(res2, 1)
    env.check(
        "M-COLL-CROSSPORT",
        expected={
            "lane0": {"hit": exp_miss2["hit"], "ppn_0": exp_miss2["ppn_0"]},
            "lane1": {"hit": exp_b["hit"], "ppn_0": exp_b["ppn_0"]},
        },
        actual={
            "lane0": {"hit": r2_0.hit, "ppn_0": r2_0.ppn_0},
            "lane1": {"hit": r2_1.hit, "ppn_0": r2_1.ppn_0},
        },
    )
    env.coverage.sample_collision(collision_case="cross_port_hit", hit=r2_1.hit)
    env.coverage.sample_collision(collision_case="cross_port_miss", hit=r2_0.hit)
    env.coverage.sample_collision(collision_case="two_port_r0", hit=r2_0.hit)
    env.coverage.sample_collision(collision_case="two_port_r1", hit=r2_1.hit)

    exp_c = env.predict(vpn=vpn_c)
    exp_miss3 = env.predict(vpn=miss1)
    res3 = await env.cycle(
        read0={"vpn": vpn_c},
        read1={"vpn": miss1},
        write={"s1": _sector_entry(tag=0x246A, ppn=0x60000 >> 3, ppn_low={2: 7})},
    )
    r3_0 = env.response(res3, 0)
    r3_1 = env.response(res3, 1)
    env.check(
        "M-COLL-TWO-PORT",
        expected={
            "lane0": {"hit": exp_c["hit"], "ppn_0": exp_c["ppn_0"]},
            "lane1": {"hit": exp_miss3["hit"], "ppn_0": exp_miss3["ppn_0"]},
        },
        actual={
            "lane0": {"hit": r3_0.hit, "ppn_0": r3_0.ppn_0},
            "lane1": {"hit": r3_1.hit, "ppn_0": r3_1.ppn_0},
        },
    )
    env.coverage.sample_collision(collision_case="two_port_r0", hit=r3_0.hit)
    env.coverage.sample_collision(collision_case="two_port_r1", hit=r3_1.hit)

    exp_d = env.predict(vpn=vpn_d)
    exp_miss4 = env.predict(vpn=miss2)
    res4 = await env.cycle(
        read0={"vpn": miss2},
        read1={"vpn": vpn_d},
        write={"s1": _sector_entry(tag=0x246B, ppn=0x70000 >> 3, ppn_low={2: 4})},
    )
    r4_0 = env.response(res4, 0)
    r4_1 = env.response(res4, 1)
    env.check(
        "M-COLL-TWO-PORT",
        expected={
            "lane0": {"hit": exp_miss4["hit"], "ppn_0": exp_miss4["ppn_0"]},
            "lane1": {"hit": exp_d["hit"], "ppn_0": exp_d["ppn_0"]},
        },
        actual={
            "lane0": {"hit": r4_0.hit, "ppn_0": r4_0.ppn_0},
            "lane1": {"hit": r4_1.hit, "ppn_0": r4_1.ppn_0},
        },
    )
    env.coverage.sample_collision(collision_case="two_port_r0", hit=r4_0.hit)
    env.coverage.sample_collision(collision_case="two_port_r1", hit=r4_1.hit)

    print(
        "M-COLL-DIFFWAY-OLD-HIT gap: external wayIdx is not drivable and the "
        "different-way precondition depends on the open FC-REPLACE-VICTIM tree "
        "model; recorded as gap without a preset expectation"
    )
    env.coverage.sample_collision(unconfirmed_case="different_way_old")
    assert env.outstanding == 0


@pytest.mark.scenario("S-REPLACE-SEQUENCE")
async def test_replace_sequence(uca_wrapper_dtlb_store_env):
    """S-REPLACE-SEQUENCE (M-REPLACE-INTERVAL-A, M-REPLACE-CONSEC-LAST-C;
    M-REPLACE-CONSEC-B-COMBO and M-REPLACE-FULL-TABLE are gap units).

    Stimulus: reset, (a) write leaf A through io_w_valid, idle, and requery A;
    (b) write independent keys B and C on two adjacent edges, idle, then requery
    B and C; (c) record full-table replacement combinations after 48 ways are
    filled, without assuming an unconfirmed victim order.
    Expected: interval-written A hits; the last legal consecutive write C hits
    with its own fields; earlier key B survival and full-table order have no
    independent expectation and stay gap units.
    Completion: compare next-cycle hit/fields for A and C, record the B and
    full-table combinations with gap status, and finish with all writes/reads
    accounted for.
    """
    env = uca_wrapper_dtlb_store_env
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    vpn_a = 0x12342
    vpn_b = (0x2469 << 3) | 2
    vpn_c = (0x246A << 3) | 2

    await env.write(s1=_sector_entry())
    env.coverage.sample_replace_write("interval")
    await env.idle(2)
    exp_a = env.predict(vpn=vpn_a)
    resp_a = await env.read(0, vpn=vpn_a)
    env.check(
        "M-REPLACE-INTERVAL-A",
        expected={"hit": exp_a["hit"], "ppn_0": exp_a["ppn_0"]},
        actual={"hit": resp_a.hit, "ppn_0": resp_a.ppn_0},
    )
    env.coverage.sample_replace_read(requery_role="interval_key", hit=resp_a.hit)

    entry_b = _sector_entry(
        tag=0x2469, ppn=0x50000 >> 3, ppn_low={2: 6}, perm_x=1
    )
    entry_c = _sector_entry(
        tag=0x246A, ppn=0x60000 >> 3, ppn_low={2: 7}, perm_w=1
    )
    await env.write(s1=entry_b)
    await env.write(s1=entry_c)
    env.coverage.sample_replace_write("consecutive")
    await env.idle(2)
    resp_b = await env.read(0, vpn=vpn_b)
    print(
        "M-REPLACE-CONSEC-B-COMBO gap observation (no preset expectation): "
        f"earlier_key_B_hit={resp_b.hit}"
    )
    env.coverage.sample_replace_read(requery_role="earlier_key", hit=resp_b.hit)
    exp_c = env.predict(vpn=vpn_c)
    resp_c = await env.read(0, vpn=vpn_c)
    _check_response_fields(env, "M-REPLACE-CONSEC-LAST-C", exp_c, resp_c)
    env.coverage.sample_replace_read(requery_role="last_legal_write", hit=resp_c.hit)

    await env.reset()
    for idx in range(48):
        tag = 0x3000 + idx
        await env.write(
            s1=_sector_entry(
                tag=tag,
                ppn=0x10000 + idx,
                valididx=0xFF,
                ppn_low={sub: 0 for sub in range(8)},
            )
        )
        await env.idle(1)
    env.coverage.sample_replace_write("full_table")
    post_full_key = 0x4000
    await env.write(
        s1=_sector_entry(
            tag=post_full_key,
            ppn=0x20000,
            valididx=0xFF,
            ppn_low={sub: 0 for sub in range(8)},
        )
    )
    await env.idle(1)
    post_vpn = post_full_key << 3
    old_vpn = 0x3000 << 3
    post_resp = await env.read(0, vpn=post_vpn)
    old_resp = await env.read(0, vpn=old_vpn)
    print(
        "M-REPLACE-FULL-TABLE gap observation (no preset expectation): "
        f"post_full_write_key_hit={post_resp.hit} "
        f"first_filled_key_hit={old_resp.hit}"
    )
    env.coverage.sample_replace_read(requery_role="earlier_key", hit=old_resp.hit)
    assert env.outstanding == 0
