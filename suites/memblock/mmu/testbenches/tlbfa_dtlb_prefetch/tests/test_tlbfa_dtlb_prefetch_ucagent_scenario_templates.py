"""Executable scenario tests for TLBFA_3 active scenarios.

Each test is tagged with its real scenario ID from
ut_project/docs/spec/verification/TLBFA_3.md and drives the real DUT through the
shared transaction environment. Expected values come from the confirmed
component_spec.md contracts (large-page low-bit replacement, write/read masking
phase, way touch report, multi-hit conflict, response payload fields), not from
DUT internals. Every accepted request is compared on its valid response beat and
settled exactly once.
"""

import pytest

from suites.memblock.mmu.testbenches.tlbfa_dtlb_prefetch.env.ucagent import RESPONSE_FIELD_NAMES


def _s1_entry(
    *,
    tag,
    asid=3,
    vmid=0,
    n=0,
    pbmt=0,
    perm_g=0,
    perm=None,
    level=0,
    v=1,
    ppn=0,
    ppn_low=None,
    valididx=None,
    pf=0,
    af=0,
):
    perm_bits = {"d": 0, "a": 1, "g": perm_g, "u": 0, "x": 0, "w": 0, "r": 1}
    if perm:
        perm_bits.update(perm)
    return {
        "entry": {
            "tag": tag,
            "asid": asid,
            "vmid": vmid,
            "n": n,
            "pbmt": pbmt,
            "perm": perm_bits,
            "level": level,
            "v": v,
            "ppn": ppn,
        },
        "ppn_low": dict(ppn_low or {}),
        "valididx": dict(valididx or {}),
        "pf": pf,
        "af": af,
    }


def _s2_entry(
    *,
    tag,
    vmid=0,
    n=0,
    pbmt=0,
    ppn=0,
    perm=None,
    level=0,
    gpf=0,
    gaf=0,
):
    perm_bits = {"d": 0, "a": 0, "x": 0, "w": 0, "r": 0}
    if perm:
        perm_bits.update(perm)
    return {
        "entry": {
            "tag": tag,
            "vmid": vmid,
            "n": n,
            "pbmt": pbmt,
            "ppn": ppn,
            "perm": perm_bits,
            "level": level,
        },
        "gpf": gpf,
        "gaf": gaf,
    }


def _leaf_s1(
    vpn,
    ppn_out,
    *,
    asid=3,
    vmid=0,
    perm_g=0,
    pbmt=0,
    perm=None,
    pf=0,
    af=0,
):
    index = vpn & 7
    return _s1_entry(
        tag=vpn >> 3,
        asid=asid,
        vmid=vmid,
        n=0,
        pbmt=pbmt,
        perm_g=perm_g,
        perm=perm,
        level=0,
        v=1,
        ppn=(ppn_out >> 3) & ((1 << 33) - 1),
        ppn_low={f"ppn_low_{index}": ppn_out & 7},
        valididx={f"valididx_{index}": 1},
        pf=pf,
        af=af,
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
    base = (ppn_port & ((1 << 33) - 1)) << 3
    if level == 1:
        return (base & ~0x1FF) | (vpn & 0x1FF)
    if level == 2:
        return (base & ~0x3FFFF) | (vpn & 0x3FFFF)
    if level == 3:
        return (base & ~0x7FFFFFF) | (vpn & 0x7FFFFFF)
    if level == 0 and n == 1:
        return (base & ~0xF) | (vpn & 0xF)
    raise ValueError(f"unsupported page kind level={level} n={n}")


@pytest.mark.scenario("S-PAGE-LEVEL")
@pytest.mark.asyncio
async def test_scene_page_level_template(uca_tlbfa_dtlb_prefetch_env):
    """Large-page level 1/2/3 and N=1 alignment against the confirmed low-bit contract."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr = env.csr_payload(satp_asid=3)
    ppn_large = 0x123456789
    ppn_n1 = 0x0ABCDEF0

    async def query_and_check(
        page_kind,
        boundary,
        vpn,
        route,
        expect_hit,
        ppn_port,
        level,
        n,
        matrix_id,
        write_payload,
    ):
        result = await env.read(route, vpn, s2xlate=0, csr=csr)
        actual = result.response(route)
        env.sample_coverage(
            "CK-PAGE",
            page_kind=page_kind,
            boundary=boundary,
            observed_hit=actual["hit"],
        )
        if expect_hit:
            env.check_response(
                result,
                route,
                _expected_response(write_payload, _page_ppn(ppn_port, vpn, level, n)),
                matrix_id=matrix_id,
            )
        else:
            env.compare_values(
                {"hit": 0},
                {"hit": actual["hit"]},
                matrix_id=matrix_id,
            )

    # level 1: low 9 bits of PPN come from the read VPN
    base1 = 0x12000
    entry1 = _s1_entry(tag=base1 >> 3, level=1, n=0, ppn=ppn_large)
    await env.reset()
    await env.write(0, s2xlate=0, s1=entry1, csr=csr)
    wp1 = env.write_payload(0, s2xlate=0, s1=entry1)
    await query_and_check(
        "level1", "inside", base1 | 0x123, 0, True, ppn_large, 1, 0, "M-PAGE-L1", wp1
    )
    await query_and_check(
        "level1", "last_page", base1 | 0x1FF, 0, True, ppn_large, 1, 0, "M-PAGE-L1", wp1
    )
    await query_and_check(
        "level1",
        "adjacent_page",
        base1 + 0x200,
        0,
        False,
        ppn_large,
        1,
        0,
        "M-PAGE-BOUNDARY",
        wp1,
    )
    await query_and_check(
        "level1",
        "outside",
        (base1 | 0x1FF) ^ (1 << 9),
        0,
        False,
        ppn_large,
        1,
        0,
        "M-PAGE-BOUNDARY",
        wp1,
    )

    # level 2: low 18 bits of PPN come from the read VPN
    base2 = 0x40000
    entry2 = _s1_entry(tag=base2 >> 3, level=2, n=0, ppn=ppn_large)
    await env.reset()
    await env.write(0, s2xlate=0, s1=entry2, csr=csr)
    wp2 = env.write_payload(0, s2xlate=0, s1=entry2)
    await query_and_check(
        "level2", "inside", base2 | 0x12345, 0, True, ppn_large, 2, 0, "M-PAGE-L2", wp2
    )
    await query_and_check(
        "level2", "last_page", base2 | 0x3FFFF, 0, True, ppn_large, 2, 0, "M-PAGE-L2", wp2
    )
    await query_and_check(
        "level2",
        "adjacent_page",
        base2 + 0x40000,
        0,
        False,
        ppn_large,
        2,
        0,
        "M-PAGE-BOUNDARY",
        wp2,
    )
    await query_and_check(
        "level2",
        "outside",
        (base2 | 0x3FFFF) ^ (1 << 18),
        0,
        False,
        ppn_large,
        2,
        0,
        "M-PAGE-BOUNDARY",
        wp2,
    )

    # level 3: low 27 bits of PPN come from the read VPN
    base3 = 0x8000000
    entry3 = _s1_entry(tag=base3 >> 3, level=3, n=0, ppn=ppn_large)
    await env.reset()
    await env.write(0, s2xlate=0, s1=entry3, csr=csr)
    wp3 = env.write_payload(0, s2xlate=0, s1=entry3)
    await query_and_check(
        "level3", "inside", base3 | 0x1234567, 0, True, ppn_large, 3, 0, "M-PAGE-L3", wp3
    )
    await query_and_check(
        "level3", "last_page", base3 | 0x7FFFFFF, 0, True, ppn_large, 3, 0, "M-PAGE-L3", wp3
    )
    await query_and_check(
        "level3",
        "adjacent_page",
        base3 + 0x8000000,
        0,
        False,
        ppn_large,
        3,
        0,
        "M-PAGE-BOUNDARY",
        wp3,
    )
    await query_and_check(
        "level3",
        "outside",
        (base3 | 0x7FFFFFF) ^ (1 << 27),
        0,
        False,
        ppn_large,
        3,
        0,
        "M-PAGE-BOUNDARY",
        wp3,
    )

    # N=1 level 0: low 4 bits of PPN come from the read VPN
    base_n1 = 0x12340
    entry_n1 = _s1_entry(tag=base_n1 >> 3, level=0, n=1, ppn=ppn_n1)
    await env.reset()
    await env.write(0, s2xlate=0, s1=entry_n1, csr=csr)
    wpn1 = env.write_payload(0, s2xlate=0, s1=entry_n1)
    await query_and_check(
        "n1_level0", "inside", base_n1 | 0x5, 0, True, ppn_n1, 0, 1, "M-PAGE-N1", wpn1
    )
    await query_and_check(
        "n1_level0", "inside", base_n1 | 0xA, 1, True, ppn_n1, 0, 1, "M-PAGE-N1", wpn1
    )
    await query_and_check(
        "n1_level0", "last_page", base_n1 | 0xF, 2, True, ppn_n1, 0, 1, "M-PAGE-N1", wpn1
    )
    await query_and_check(
        "n1_level0",
        "adjacent_page",
        base_n1 + 0x10,
        0,
        False,
        ppn_n1,
        0,
        1,
        "M-PAGE-BOUNDARY",
        wpn1,
    )
    await query_and_check(
        "n1_level0",
        "outside",
        (base_n1 | 0xF) ^ (1 << 4),
        0,
        False,
        ppn_n1,
        0,
        1,
        "M-PAGE-BOUNDARY",
        wpn1,
    )

    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == 17


@pytest.mark.scenario("S-COLLISION-SAME")
@pytest.mark.asyncio
async def test_scene_collision_same_template(uca_tlbfa_dtlb_prefetch_env):
    """Same-cycle write/read exclusion, no bypass, next read, different way, cross route and controls."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr = env.csr_payload(satp_asid=3)
    vpn_old, ppn_old = 0x12342, 0x34565
    vpn_new, ppn_new = 0x1234A, 0x50003
    vpn_b, ppn_b = 0x12352, 0x60007
    old_s1 = _leaf_s1(vpn_old, ppn_old)
    new_s1 = _leaf_s1(vpn_new, ppn_new)
    b_s1 = _leaf_s1(vpn_b, ppn_b)

    # A: same-way collision excludes old target and does not bypass the new value
    await env.reset()
    wp_old = env.write_payload(4, s2xlate=0, s1=old_s1)
    await env.write(4, s2xlate=0, s1=old_s1, csr=csr)
    baseline = await env.read(0, vpn_old, s2xlate=0, csr=csr)
    env.check_response(baseline, 0, _expected_response(wp_old, ppn_old))
    wp_new = env.write_payload(4, s2xlate=0, s1=new_s1)
    same = await env.cycle(
        reads={0: env.read_request(0, vpn_old), 1: env.read_request(1, vpn_new)},
        write=wp_new,
        csr=csr,
    )
    assert same.active_routes == (0, 1)
    old_actual = same.response(0)
    env.sample_coverage(
        "CK-COLLISION",
        collision_event="same_way_old_excluded",
        way_relation="same_way",
        read_route=0,
        control_kind="normal",
        observed_hit=old_actual["hit"],
    )
    env.check_response(same, 0, _expected_response(wp_new, hit=0), matrix_id="M-COLL-SAME-MASK")
    new_actual = same.response(1)
    env.sample_coverage(
        "CK-COLLISION",
        collision_event="same_way_new_not_bypassed",
        way_relation="same_way",
        read_route=1,
        control_kind="normal",
        observed_hit=new_actual["hit"],
    )
    env.check_response(same, 1, _expected_response(wp_new, hit=0), matrix_id="M-COLL-NO-BYPASS")
    next_read = await env.read(0, vpn_new, s2xlate=0, csr=csr)
    next_actual = next_read.response(0)
    env.sample_coverage(
        "CK-COLLISION",
        collision_event="next_read_new_value",
        way_relation="same_way",
        read_route=0,
        control_kind="normal",
        observed_hit=next_actual["hit"],
    )
    env.check_response(next_read, 0, _expected_response(wp_new, ppn_new), matrix_id="M-COLL-NEXT-READ")
    env.check_touch(next_read, 0, {"valid": 1, "bits": 4})
    old_after = await env.read(0, vpn_old, s2xlate=0, csr=csr)
    env.compare_values({"hit": 0}, {"hit": old_after.response(0)["hit"]})

    # B: different-way same-cycle write/read does not interfere
    await env.reset()
    wp_x = env.write_payload(7, s2xlate=0, s1=old_s1)
    await env.write(7, s2xlate=0, s1=old_s1, csr=csr)
    base_x = await env.read(0, vpn_old, s2xlate=0, csr=csr)
    env.check_response(base_x, 0, _expected_response(wp_x, ppn_old))
    wp_y = env.write_payload(8, s2xlate=0, s1=new_s1)
    diff = await env.cycle(
        reads={0: env.read_request(0, vpn_old)},
        write=wp_y,
        csr=csr,
    )
    diff_actual = diff.response(0)
    env.sample_coverage(
        "CK-COLLISION",
        collision_event="different_way_unaffected",
        way_relation="different_way",
        read_route=0,
        control_kind="normal",
        observed_hit=diff_actual["hit"],
    )
    env.check_response(diff, 0, _expected_response(wp_x, ppn_old), matrix_id="M-COLL-DIFF-WAY")
    y_read = await env.read(0, vpn_new, s2xlate=0, csr=csr)
    env.check_response(y_read, 0, _expected_response(wp_y, ppn_new))

    # C: cross-route reads during a write keep hits and later touch intact
    await env.reset()
    wp_z = env.write_payload(6, s2xlate=0, s1=old_s1)
    await env.write(6, s2xlate=0, s1=old_s1, csr=csr)
    wp_w = env.write_payload(9, s2xlate=0, s1=new_s1)
    cross = await env.cycle(
        reads={
            0: env.read_request(0, vpn_old),
            1: env.read_request(1, vpn_old),
            2: env.read_request(2, vpn_old),
        },
        write=wp_w,
        csr=csr,
    )
    assert cross.active_routes == (0, 1, 2)
    for route in (0, 1, 2):
        actual = cross.response(route)
        env.sample_coverage(
            "CK-COLLISION",
            collision_event="cross_route_unaffected",
            way_relation="cross_route",
            read_route=route,
            control_kind="normal",
            observed_hit=actual["hit"],
        )
        env.check_response(
            cross, route, _expected_response(wp_z, ppn_old), matrix_id="M-COLL-CROSS-ROUTE"
        )
    for route in (0, 1, 2):
        follow = await env.read(route, vpn_old, s2xlate=0, csr=csr)
        env.check_response(follow, route, _expected_response(wp_z, ppn_old))
        env.check_touch(follow, route, {"valid": 1, "bits": 6}, matrix_id="M-COLL-CROSS-ROUTE")

    # D1: only the written way changed (4 -> 5) releases masking of the old target
    await env.reset()
    await env.write(4, s2xlate=0, s1=old_s1, csr=csr)
    base_d1 = await env.read(0, vpn_old, s2xlate=0, csr=csr)
    env.check_response(base_d1, 0, _expected_response(wp_old, ppn_old))
    wp_new5 = env.write_payload(5, s2xlate=0, s1=new_s1)
    d1 = await env.cycle(
        reads={0: env.read_request(0, vpn_old)},
        write=wp_new5,
        csr=csr,
    )
    d1_actual = d1.response(0)
    env.sample_coverage(
        "CK-COLLISION",
        collision_event="different_way_unaffected",
        way_relation="different_way",
        read_route=0,
        control_kind="single_field_negative_control",
        observed_hit=d1_actual["hit"],
    )
    env.check_response(d1, 0, _expected_response(wp_old, ppn_old), matrix_id="M-COLL-NEG-CTRL")

    # D2: only the same-cycle read target changed (way 4 -> way 6) changes the compared object
    await env.reset()
    await env.write(4, s2xlate=0, s1=old_s1, csr=csr)
    wp_b = env.write_payload(6, s2xlate=0, s1=b_s1)
    await env.write(6, s2xlate=0, s1=b_s1, csr=csr)
    d2 = await env.cycle(
        reads={0: env.read_request(0, vpn_b)},
        write=wp_new,
        csr=csr,
    )
    d2_actual = d2.response(0)
    env.sample_coverage(
        "CK-COLLISION",
        collision_event="different_way_unaffected",
        way_relation="different_way",
        read_route=0,
        control_kind="single_field_negative_control",
        observed_hit=d2_actual["hit"],
    )
    env.check_response(d2, 0, _expected_response(wp_b, ppn_b), matrix_id="M-COLL-NEG-CTRL")

    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == 17


@pytest.mark.scenario("S-WAY-SINGLE")
@pytest.mark.asyncio
async def test_scene_way_single_template(uca_tlbfa_dtlb_prefetch_env):
    """Single-hit touch reports way 0 and way 47; a write-way-only control moves the report."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr = env.csr_payload(satp_asid=3)
    vpn0, ppn0 = 0x12342, 0x34565
    vpn47, ppn47 = 0x1234A, 0x50003
    s1_0 = _leaf_s1(vpn0, ppn0)
    s1_47 = _leaf_s1(vpn47, ppn47)

    # way 0 positive
    await env.reset()
    wp0 = env.write_payload(0, s2xlate=0, s1=s1_0)
    await env.write(0, s2xlate=0, s1=s1_0, csr=csr)
    r0 = await env.read(0, vpn0, s2xlate=0, csr=csr)
    a0 = r0.response(0)
    env.sample_coverage(
        "CK-WAY",
        way_class="way0",
        hit_kind="single_hit",
        touch_way="way0",
        multi_hit="asserted" if r0.multi_hit() else "clear",
        control_kind="normal",
        observed_hit=a0["hit"],
    )
    env.check_response(r0, 0, _expected_response(wp0, ppn0), matrix_id="M-WAY-FIRST")
    env.check_touch(r0, 0, {"valid": 1, "bits": 0}, matrix_id="M-WAY-FIRST")

    # way 47 positive
    await env.reset()
    wp47 = env.write_payload(47, s2xlate=0, s1=s1_47)
    await env.write(47, s2xlate=0, s1=s1_47, csr=csr)
    r47 = await env.read(0, vpn47, s2xlate=0, csr=csr)
    a47 = r47.response(0)
    env.sample_coverage(
        "CK-WAY",
        way_class="way47",
        hit_kind="single_hit",
        touch_way="way47",
        multi_hit="asserted" if r47.multi_hit() else "clear",
        control_kind="normal",
        observed_hit=a47["hit"],
    )
    env.check_response(r47, 0, _expected_response(wp47, ppn47), matrix_id="M-WAY-LAST")
    env.check_touch(r47, 0, {"valid": 1, "bits": 47}, matrix_id="M-WAY-LAST")

    # negative control: only the written wayIdx changed (47 -> 0)
    await env.reset()
    wp_neg = env.write_payload(0, s2xlate=0, s1=s1_47)
    await env.write(0, s2xlate=0, s1=s1_47, csr=csr)
    rneg = await env.read(0, vpn47, s2xlate=0, csr=csr)
    aneg = rneg.response(0)
    env.sample_coverage(
        "CK-WAY",
        way_class="way0",
        hit_kind="single_hit",
        touch_way="way0",
        multi_hit="asserted" if rneg.multi_hit() else "clear",
        control_kind="write_way_changed",
        observed_hit=aneg["hit"],
    )
    env.check_response(rneg, 0, _expected_response(wp_neg, ppn47), matrix_id="M-WAY-WAY-NEG")
    env.check_touch(rneg, 0, {"valid": 1, "bits": 0}, matrix_id="M-WAY-WAY-NEG")
    assert rneg.touch(0)["bits"] != 47

    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == 3


@pytest.mark.scenario("S-WAY-DOUBLE")
@pytest.mark.asyncio
async def test_scene_way_double_template(uca_tlbfa_dtlb_prefetch_env):
    """Duplicate-tag double hit asserts multiHit and must not return either way's translation."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr = env.csr_payload(satp_asid=3)
    vpn = 0x12342
    ppn_a, ppn_b = 0x10000, 0x02000
    s1_a = _leaf_s1(vpn, ppn_a)
    s1_b = _leaf_s1(vpn, ppn_b)
    await env.reset()
    await env.write(3, s2xlate=0, s1=s1_a, csr=csr)
    await env.write(10, s2xlate=0, s1=s1_b, csr=csr)
    result = await env.read(0, vpn, s2xlate=0, csr=csr)
    actual = result.response(0)
    multi_hit = result.multi_hit()
    env.sample_coverage(
        "CK-WAY",
        way_class="multiple_ways",
        hit_kind="double_hit",
        touch_way="other",
        multi_hit="asserted" if multi_hit else "clear",
        control_kind="normal",
        observed_hit=actual["hit"],
    )
    env.compare_values(
        {"hit": 0, "multiHit": 1},
        {"hit": actual["hit"], "multiHit": multi_hit},
        matrix_id="M-WAY-DOUBLE-CONFLICT",
    )
    assert actual["hit"] == 0
    assert multi_hit == 1
    assert actual["ppn_0"] not in (ppn_a, ppn_b)
    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == 1


@pytest.mark.scenario("S-RESP-FIELDS")
@pytest.mark.asyncio
async def test_scene_resp_fields_template(uca_tlbfa_dtlb_prefetch_env):
    """s1/s2 response payload fields per route, with single-field pbmt negative controls."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr_s1 = env.csr_payload(satp_asid=3)
    csr_s2 = env.csr_payload(hgatp_vmid=7)
    vpn_s1, ppn_s1 = 0x12342, 0x34565
    s1_perm = {"d": 1, "a": 1, "g": 0, "u": 1, "x": 1, "w": 1, "r": 1}
    s1_pos = _leaf_s1(vpn_s1, ppn_s1, pbmt=2, perm=s1_perm, pf=1, af=1)
    wp_s1_pos = env.write_payload(0, s2xlate=0, s1=s1_pos)
    await env.write(0, s2xlate=0, s1=s1_pos, csr=csr_s1)
    exp_s1_pos = _expected_response(wp_s1_pos, ppn_s1)
    for route in (0, 1, 2):
        result = await env.read(route, vpn_s1, s2xlate=0, csr=csr_s1)
        actual = result.response(route)
        families = ("ppn", "s1_pbmt", "s1_perm") if route == 0 else ("ppn",)
        for family in families:
            env.sample_coverage(
                "CK-RESP",
                entry_scope="s1",
                read_route=route,
                verification_kind="positive",
                field_family=family,
                observed_hit=actual["hit"],
            )
        env.check_response(
            result,
            route,
            exp_s1_pos,
            matrix_id="M-RESP-S1-FIELDS" if route == 0 else "M-RESP-PER-ROUTE",
        )

    s1_neg = _leaf_s1(vpn_s1, ppn_s1, pbmt=1, perm=s1_perm, pf=1, af=1)
    wp_s1_neg = env.write_payload(0, s2xlate=0, s1=s1_neg)
    await env.write(0, s2xlate=0, s1=s1_neg, csr=csr_s1)
    exp_s1_neg = _expected_response(wp_s1_neg, ppn_s1)
    assert {k for k in exp_s1_pos if exp_s1_pos[k] != exp_s1_neg[k]} == {"pbmt_0"}
    neg1 = await env.read(0, vpn_s1, s2xlate=0, csr=csr_s1)
    neg1_actual = neg1.response(0)
    env.sample_coverage(
        "CK-RESP",
        entry_scope="s1",
        read_route=0,
        verification_kind="single_field_negative_control",
        field_family="s1_pbmt",
        observed_hit=neg1_actual["hit"],
    )
    env.check_response(neg1, 0, exp_s1_neg, matrix_id="M-RESP-FIELD-NEG")

    vpn_s2, ppn_s2 = 0x12345, 0x123456789
    s2_perm = {"d": 1, "a": 1, "x": 1, "w": 0, "r": 1}
    s2_pos = _s2_entry(
        tag=vpn_s2,
        vmid=7,
        n=0,
        pbmt=1,
        ppn=ppn_s2,
        perm=s2_perm,
        level=0,
        gpf=1,
        gaf=1,
    )
    wp_s2_pos = env.write_payload(2, s2xlate=2, s2=s2_pos)
    await env.write(2, s2xlate=2, s2=s2_pos, csr=csr_s2)
    exp_s2_pos = _expected_response(wp_s2_pos, ppn_s2)
    for route in (0, 1, 2):
        result = await env.read(route, vpn_s2, s2xlate=2, csr=csr_s2)
        actual = result.response(route)
        families = ("ppn", "s2_g_pbmt", "s2_g_perm") if route == 0 else ("ppn",)
        for family in families:
            env.sample_coverage(
                "CK-RESP",
                entry_scope="s2",
                read_route=route,
                verification_kind="positive",
                field_family=family,
                observed_hit=actual["hit"],
            )
        env.check_response(
            result,
            route,
            exp_s2_pos,
            matrix_id="M-RESP-S2-FIELDS" if route == 0 else "M-RESP-PER-ROUTE",
        )

    s2_neg = _s2_entry(
        tag=vpn_s2,
        vmid=7,
        n=0,
        pbmt=2,
        ppn=ppn_s2,
        perm=s2_perm,
        level=0,
        gpf=1,
        gaf=1,
    )
    wp_s2_neg = env.write_payload(2, s2xlate=2, s2=s2_neg)
    await env.write(2, s2xlate=2, s2=s2_neg, csr=csr_s2)
    exp_s2_neg = _expected_response(wp_s2_neg, ppn_s2)
    assert {k for k in exp_s2_pos if exp_s2_pos[k] != exp_s2_neg[k]} == {"g_pbmt_0"}
    neg2 = await env.read(0, vpn_s2, s2xlate=2, csr=csr_s2)
    neg2_actual = neg2.response(0)
    env.sample_coverage(
        "CK-RESP",
        entry_scope="s2",
        read_route=0,
        verification_kind="single_field_negative_control",
        field_family="s2_g_pbmt",
        observed_hit=neg2_actual["hit"],
    )
    env.check_response(neg2, 0, exp_s2_neg, matrix_id="M-RESP-FIELD-NEG")

    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == 8
