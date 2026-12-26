"""Basic transaction API tests on the real TLBFA_3 DUT."""

import pytest

from suites.memblock.mmu.testbenches.tlbfa_dtlb_prefetch.env.ucagent import RESPONSE_FIELD_NAMES


def _leaf_entry(
    *,
    tag=0x2468,
    asid=3,
    vmid=0,
    n=0,
    pbmt=0,
    perm=None,
    perm_g=0,
    level=0,
    v=1,
    ppn=0x34560 >> 3,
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
        "ppn_low": dict(ppn_low or {"ppn_low_2": 5}),
        "valididx": dict(valididx or {"valididx_2": 1}),
        "pf": pf,
        "af": af,
    }


def _response(*, hit=1, ppn=0, pbmt=0, g_pbmt=0, perm=None, g_perm=None):
    expected = {name: 0 for name in RESPONSE_FIELD_NAMES}
    expected["hit"] = int(hit)
    expected["ppn_0"] = int(ppn)
    expected["pbmt_0"] = int(pbmt)
    expected["g_pbmt_0"] = int(g_pbmt)
    for key, value in (perm or {}).items():
        expected[f"perm_0_{key}"] = int(value)
    for key, value in (g_perm or {}).items():
        expected[f"g_perm_0_{key}"] = int(value)
    return expected


@pytest.mark.api
@pytest.mark.scenario("S-COLD-EMPTY")
@pytest.mark.asyncio
async def test_api_cold_empty_read_miss(uca_tlbfa_dtlb_prefetch_env):
    """Empty table after reset misses per route and concurrently; bubbles stay unconsumed."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr = env.csr_payload(satp_asid=3)
    for route, vpn in enumerate((0x12340, 0x12348, 0x12350)):
        result = await env.read(route, vpn, csr=csr)
        assert result.active_routes == (route,)
        assert result.accepted_event is not None
        actual = result.response(route)
        env.sample_coverage(
            "CK-COLD",
            route_mode=f"route{route}",
            observed_hit=actual["hit"],
        )
        env.compare_values(
            {"hit": 0},
            {"hit": actual["hit"]},
            matrix_id="M-COLD-PER-ROUTE",
        )
    concurrent = await env.cycle(
        reads={
            0: env.read_request(0, 0x12340),
            1: env.read_request(1, 0x12348),
            2: env.read_request(2, 0x12350),
        },
        csr=csr,
    )
    assert concurrent.active_routes == (0, 1, 2)
    for route in (0, 1, 2):
        actual = concurrent.response(route)
        env.sample_coverage(
            "CK-COLD",
            route_mode="all_three_concurrent",
            observed_hit=actual["hit"],
        )
        env.compare_values(
            {"hit": 0},
            {"hit": actual["hit"]},
            matrix_id="M-COLD-CONCURRENT",
        )
    before = (env.ledger["accepted"], env.ledger["completed"])
    steps = await env.idle(cycles=2)
    after = (env.ledger["accepted"], env.ledger["completed"])
    env.compare_values(
        {"bubble_completed": 0, "accepted_delta": 0, "completed_delta": 0},
        {
            "bubble_completed": sum(1 for step in steps if step.completed is not None),
            "accepted_delta": after[0] - before[0],
            "completed_delta": after[1] - before[1],
        },
        matrix_id="M-COLD-BUBBLE",
    )
    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == 6
    assert status["per_route"][0]["completed"] == 2
    assert status["per_route"][1]["completed"] == 2
    assert status["per_route"][2]["completed"] == 2


@pytest.mark.api
@pytest.mark.scenario("S-SECTOR-SUBPAGE")
@pytest.mark.asyncio
async def test_api_sector_selected_and_unselected(uca_tlbfa_dtlb_prefetch_env):
    """Write a 4KiB leaf then query selected and unselected subpages on the real DUT."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr = env.csr_payload(satp_asid=3)
    write_cycle = await env.write(0, s2xlate=0, s1=_leaf_entry(), csr=csr)
    assert write_cycle.active_routes == ()
    selected = await env.read(0, 0x12342, s2xlate=0, csr=csr)
    assert selected.active_routes == (0,)
    assert selected.request.read_req[0]["bits"]["vpn"] == 0x12342
    selected_actual = selected.response(0)
    env.sample_coverage(
        "CK-SECTOR",
        subpage=2,
        sector_case="selected_subpage",
        read_route=0,
        traffic_pattern="single_route",
        observed_hit=selected_actual["hit"],
    )
    env.check_response(
        selected,
        0,
        _response(ppn=0x34565, perm={"v": 1, "a": 1, "r": 1}),
        matrix_id="M-SECTOR-SELECTED",
    )
    unselected = await env.read(0, 0x12343, s2xlate=0, csr=csr)
    assert unselected.active_routes == (0,)
    unselected_actual = unselected.response(0)
    env.sample_coverage(
        "CK-SECTOR",
        subpage=3,
        sector_case="unselected_subpage",
        read_route=0,
        traffic_pattern="single_route",
        observed_hit=unselected_actual["hit"],
    )
    env.compare_values(
        {"hit": 0},
        {"hit": unselected_actual["hit"]},
        matrix_id="M-SECTOR-UNSELECTED",
    )
    other = await env.read(0, 0x12348, s2xlate=0, csr=csr)
    assert other.active_routes == (0,)
    other_actual = other.response(0)
    env.sample_coverage(
        "CK-SECTOR",
        subpage=0,
        sector_case="other_vpn",
        read_route=0,
        traffic_pattern="single_route",
        observed_hit=other_actual["hit"],
    )
    env.compare_values(
        {"hit": 0},
        {"hit": other_actual["hit"]},
        matrix_id="M-SECTOR-UNSELECTED",
    )
    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == 3


@pytest.mark.api
@pytest.mark.scenario("S-ID-ASID-VMID")
@pytest.mark.asyncio
async def test_api_identity_asid_match_mismatch_recover(uca_tlbfa_dtlb_prefetch_env):
    """ASID matches and mismatches a non-global entry; a global entry ignores ASID."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr_match = env.csr_payload(satp_asid=3)
    csr_other = env.csr_payload(satp_asid=4)
    await env.write(0, s2xlate=0, s1=_leaf_entry(), csr=csr_match)
    baseline = await env.read(0, 0x12342, s2xlate=0, csr=csr_match)
    baseline_actual = baseline.response(0)
    env.sample_coverage(
        "CK-ID",
        entry_scope="non_global",
        identity_field="asid",
        control_phase="baseline_match",
        observed_hit=baseline_actual["hit"],
    )
    env.check_response(
        baseline,
        0,
        _response(ppn=0x34565, perm={"v": 1, "a": 1, "r": 1}),
    )
    mismatch = await env.read(0, 0x12342, s2xlate=0, csr=csr_other)
    mismatch_actual = mismatch.response(0)
    env.sample_coverage(
        "CK-ID",
        entry_scope="non_global",
        identity_field="asid",
        control_phase="single_field_mismatch",
        observed_hit=mismatch_actual["hit"],
    )
    env.compare_values(
        {"hit": 0},
        {"hit": mismatch_actual["hit"]},
        matrix_id="M-ID-ASID-MISMATCH",
    )
    recovered = await env.read(0, 0x12342, s2xlate=0, csr=csr_match)
    recovered_actual = recovered.response(0)
    env.sample_coverage(
        "CK-ID",
        entry_scope="non_global",
        identity_field="asid",
        control_phase="recovered_match",
        observed_hit=recovered_actual["hit"],
    )
    env.check_response(
        recovered,
        0,
        _response(ppn=0x34565, perm={"v": 1, "a": 1, "r": 1}),
        matrix_id="M-ID-ASID-RECOVER",
    )
    global_entry = _leaf_entry(
        tag=0x2469,
        ppn=0x50000 >> 3,
        ppn_low={"ppn_low_2": 3},
        perm_g=1,
    )
    await env.write(1, s2xlate=0, s1=global_entry, csr=csr_match)
    global_read = await env.read(0, 0x1234A, s2xlate=0, csr=csr_other)
    global_actual = global_read.response(0)
    env.sample_coverage(
        "CK-ID",
        entry_scope="global",
        identity_field="asid",
        control_phase="global_asid_exempt",
        observed_hit=global_actual["hit"],
    )
    env.check_response(
        global_read,
        0,
        _response(ppn=0x50003, perm={"v": 1, "a": 1, "r": 1}),
        matrix_id="M-ID-GLOBAL-EXEMPT",
    )
    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == 4


@pytest.mark.api
@pytest.mark.scenario("S-CLEAR-SFENCE")
@pytest.mark.asyncio
async def test_api_sfence_clear_recover_and_controls(uca_tlbfa_dtlb_prefetch_env):
    """Ordinary global sfence clears non-S2 entries; same-cycle read uses pre-clear history."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr = env.csr_payload(satp_asid=3)
    entry = _leaf_entry()
    expected = _response(ppn=0x34565, perm={"v": 1, "a": 1, "r": 1})
    await env.write(0, s2xlate=0, s1=entry, csr=csr)
    pre = await env.read(0, 0x12342, s2xlate=0, csr=csr)
    pre_actual = pre.response(0)
    env.sample_coverage(
        "CK-CLEAR",
        clear_event="pre_hit",
        sfence_profile="no_sfence",
        observed_hit=pre_actual["hit"],
    )
    env.check_response(pre, 0, expected)
    await env.fence(rs1=1, rs2=1, hv=0, hg=0, addr=0, id=0, csr=csr)
    after = await env.read(0, 0x12342, s2xlate=0, csr=csr)
    after_actual = after.response(0)
    env.sample_coverage(
        "CK-CLEAR",
        clear_event="after_sfence_miss",
        sfence_profile="ordinary_global",
        observed_hit=after_actual["hit"],
    )
    env.compare_values(
        {"hit": 0},
        {"hit": after_actual["hit"]},
        matrix_id="M-CLEAR-POST-MISS",
    )
    await env.write(0, s2xlate=0, s1=entry, csr=csr)
    same_cycle = await env.cycle(
        reads={0: env.read_request(0, 0x12342)},
        sfence=env.sfence_payload(rs1=1, rs2=1, hv=0, hg=0, addr=0, id=0),
        csr=csr,
    )
    assert same_cycle.active_routes == (0,)
    same_actual = same_cycle.response(0)
    env.sample_coverage(
        "CK-CLEAR",
        clear_event="same_cycle_read",
        sfence_profile="ordinary_global",
        observed_hit=same_actual["hit"],
    )
    env.check_response(same_cycle, 0, expected, matrix_id="M-CLEAR-SAME-CYCLE")
    await env.reset()
    await env.write(0, s2xlate=0, s1=entry, csr=csr)
    rewrite = await env.read(0, 0x12342, s2xlate=0, csr=csr)
    rewrite_actual = rewrite.response(0)
    env.sample_coverage(
        "CK-CLEAR",
        clear_event="rewrite_after_reset_hit",
        sfence_profile="no_sfence",
        observed_hit=rewrite_actual["hit"],
    )
    env.check_response(rewrite, 0, expected, matrix_id="M-CLEAR-REWRITE")
    control = await env.read(0, 0x12342, s2xlate=0, csr=csr)
    control_actual = control.response(0)
    env.sample_coverage(
        "CK-CLEAR",
        clear_event="no_fence_control_hit",
        sfence_profile="no_sfence",
        observed_hit=control_actual["hit"],
    )
    env.check_response(control, 0, expected, matrix_id="M-CLEAR-NO-FENCE")
    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == 5


@pytest.mark.api
@pytest.mark.scenario("S-SECTOR-SUBPAGE")
@pytest.mark.asyncio
async def test_api_sector_all_subpages_and_concurrent(uca_tlbfa_dtlb_prefetch_env):
    """Rotate all 8 subpages across all read routes and run same/cross-page concurrent queries."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr = env.csr_payload(satp_asid=3)
    await env.write(0, s2xlate=0, s1=_leaf_entry(), csr=csr)
    expected_hit = _response(ppn=0x34565, perm={"v": 1, "a": 1, "r": 1})

    for subpage in range(8):
        route = subpage % 3
        vpn = 0x12340 | subpage
        result = await env.read(route, vpn, s2xlate=0, csr=csr)
        assert result.active_routes == (route,)
        actual = result.response(route)
        sector_case = "selected_subpage" if subpage == 2 else "unselected_subpage"
        env.sample_coverage(
            "CK-SECTOR",
            subpage=subpage,
            sector_case=sector_case,
            read_route=route,
            traffic_pattern="single_route",
            observed_hit=actual["hit"],
        )
        if subpage == 2:
            env.check_response(result, route, expected_hit, matrix_id="M-SECTOR-ALL8")
        else:
            env.compare_values({"hit": 0}, {"hit": actual["hit"]}, matrix_id="M-SECTOR-ALL8")

    same_page = await env.cycle(
        reads={
            0: env.read_request(0, 0x12342),
            1: env.read_request(1, 0x12342),
            2: env.read_request(2, 0x12342),
        },
        csr=csr,
    )
    assert same_page.active_routes == (0, 1, 2)
    for route in (0, 1, 2):
        actual = same_page.response(route)
        env.sample_coverage(
            "CK-SECTOR",
            subpage=2,
            sector_case="selected_subpage",
            read_route=route,
            traffic_pattern="same_page_concurrent",
            observed_hit=actual["hit"],
        )
        env.check_response(same_page, route, expected_hit, matrix_id="M-SECTOR-CONCURRENT")

    cross_page = await env.cycle(
        reads={
            0: env.read_request(0, 0x12342),
            1: env.read_request(1, 0x12348),
            2: env.read_request(2, 0x12343),
        },
        csr=csr,
    )
    assert cross_page.active_routes == (0, 1, 2)
    hit_actual = cross_page.response(0)
    env.sample_coverage(
        "CK-SECTOR",
        subpage=2,
        sector_case="selected_subpage",
        read_route=0,
        traffic_pattern="cross_page_concurrent",
        observed_hit=hit_actual["hit"],
    )
    env.check_response(cross_page, 0, expected_hit, matrix_id="M-SECTOR-CONCURRENT")
    other_actual = cross_page.response(1)
    env.sample_coverage(
        "CK-SECTOR",
        subpage=0,
        sector_case="other_vpn",
        read_route=1,
        traffic_pattern="cross_page_concurrent",
        observed_hit=other_actual["hit"],
    )
    env.compare_values({"hit": 0}, {"hit": other_actual["hit"]}, matrix_id="M-SECTOR-CONCURRENT")
    unselected_actual = cross_page.response(2)
    env.sample_coverage(
        "CK-SECTOR",
        subpage=3,
        sector_case="unselected_subpage",
        read_route=2,
        traffic_pattern="cross_page_concurrent",
        observed_hit=unselected_actual["hit"],
    )
    env.compare_values(
        {"hit": 0}, {"hit": unselected_actual["hit"]}, matrix_id="M-SECTOR-CONCURRENT"
    )

    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == 14


@pytest.mark.api
@pytest.mark.scenario("S-ID-ASID-VMID")
@pytest.mark.asyncio
async def test_api_identity_vmid_match_mismatch_recover(uca_tlbfa_dtlb_prefetch_env):
    """Nonzero virtual mode checks VMID for both non-global and global entries."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr_match = env.csr_payload(vsatp_asid=3, hgatp_vmid=5)
    csr_mismatch = env.csr_payload(vsatp_asid=3, hgatp_vmid=6)
    non_global = _leaf_entry(tag=0x2468, asid=3, vmid=5, perm_g=0)
    global_entry = _leaf_entry(
        tag=0x2469,
        asid=3,
        vmid=5,
        perm_g=1,
        ppn=0x50000 >> 3,
        ppn_low={"ppn_low_2": 3},
    )
    await env.write(0, s2xlate=1, s1=non_global, csr=csr_match)
    await env.write(1, s2xlate=1, s1=global_entry, csr=csr_match)
    expected_non_global = _response(ppn=0x34565, perm={"v": 1, "a": 1, "r": 1})
    expected_global = _response(ppn=0x50003, perm={"v": 1, "a": 1, "r": 1})

    cases = (
        ("non_global", 0x12342, expected_non_global, "M-ID-VMID-RECOVER"),
        ("global", 0x1234A, expected_global, "M-ID-VMID-RECOVER"),
    )
    for scope, vpn, expected, recover_matrix in cases:
        baseline = await env.read(0, vpn, s2xlate=1, csr=csr_match)
        baseline_actual = baseline.response(0)
        env.sample_coverage(
            "CK-ID",
            entry_scope=scope,
            identity_field="vmid",
            control_phase="baseline_match",
            observed_hit=baseline_actual["hit"],
        )
        env.check_response(baseline, 0, expected)
        mismatch = await env.read(0, vpn, s2xlate=1, csr=csr_mismatch)
        mismatch_actual = mismatch.response(0)
        env.sample_coverage(
            "CK-ID",
            entry_scope=scope,
            identity_field="vmid",
            control_phase="single_field_mismatch",
            observed_hit=mismatch_actual["hit"],
        )
        env.compare_values(
            {"hit": 0}, {"hit": mismatch_actual["hit"]}, matrix_id="M-ID-VMID-MISMATCH"
        )
        recovered = await env.read(0, vpn, s2xlate=1, csr=csr_match)
        recovered_actual = recovered.response(0)
        env.sample_coverage(
            "CK-ID",
            entry_scope=scope,
            identity_field="vmid",
            control_phase="recovered_match",
            observed_hit=recovered_actual["hit"],
        )
        env.check_response(recovered, 0, expected, matrix_id=recover_matrix)

    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == 6
