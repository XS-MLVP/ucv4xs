"""Constrained-random scenario verification against the real TLBFA_1 DUT.

Each node draws its stimulus from the task-provided seed so a targeted run and
a full run can be reconciled.  Every response is compared against the
independent checker model in ``suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.checker`` using the same
``ut_check`` matrix unit as the corresponding directed scenario; no coverage
bin values are sampled here because the formal coverage bins are fixed to the
directed equivalence classes.
"""

from __future__ import annotations

from random import Random

import pytest

from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.checker import leaf_entry_from_write
from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.transactions import ReadRequest, SfenceRequest, WriteRequest


def _tag(vpn: int) -> int:
    return vpn >> 3


def _leaf(
    way_idx: int,
    vpn: int,
    *,
    asid: int = 0,
    vmid: int = 0,
    s2xlate: int = 0,
    level: int = 0,
    n: int = 0,
    ppn: int = 0x34560 >> 3,
    ppn_low: tuple[int, ...] = (1, 2, 5, 4, 6, 7, 0, 3),
    valididx: int = 0xFF,
    pteidx: int = 0,
    perm_g: int = 0,
    pbmt: int = 1,
    g_pbmt: int = 2,
) -> WriteRequest:
    return WriteRequest(
        way_idx=way_idx,
        s2xlate=s2xlate,
        s1_tag=_tag(vpn),
        s1_asid=asid,
        s1_vmid=vmid,
        s1_level=level,
        s1_n=n,
        s1_ppn=ppn,
        s1_ppn_low=tuple(ppn_low),
        s1_valididx=valididx,
        s1_pteidx=pteidx,
        s1_v=1,
        s1_perm_r=1,
        s1_perm_w=1,
        s1_perm_x=0,
        s1_perm_a=1,
        s1_perm_d=1,
        s1_perm_u=1,
        s1_perm_g=perm_g,
        s1_pf=0,
        s1_af=1,
        s1_pbmt=pbmt,
        s2_pbmt=g_pbmt,
        s2_gpf=1,
        s2_gaf=0,
        s2_perm_d=1,
        s2_perm_a=1,
        s2_perm_x=0,
        s2_perm_w=0,
        s2_perm_r=1,
    )


def _seed_of(request) -> int:
    return int(request.config.getoption("toffee_ut_seed"))


def _distinct_tags(rng: Random, count: int) -> list[int]:
    tags: list[int] = []
    while len(tags) < count:
        candidate = rng.randrange(1 << 35)
        if candidate not in tags:
            tags.append(candidate)
    return tags


def _random_ppn_low(rng: Random) -> tuple[int, ...]:
    return tuple(rng.sample(range(8), 8))


def _random_leaf(
    rng: Random,
    way_idx: int,
    vpn: int,
    *,
    asid: int = 0,
    vmid: int = 0,
    s2xlate: int = 0,
    level: int = 0,
    n: int = 0,
    ppn_low: tuple[int, ...] | None = None,
    valididx: int = 0xFF,
    perm_g: int = 0,
) -> WriteRequest:
    return _leaf(
        way_idx,
        vpn,
        asid=asid,
        vmid=vmid,
        s2xlate=s2xlate,
        level=level,
        n=n,
        ppn=rng.randrange(1 << 33),
        ppn_low=_random_ppn_low(rng) if ppn_low is None else ppn_low,
        valididx=valididx,
        perm_g=perm_g,
        pbmt=rng.randrange(4),
        g_pbmt=rng.randrange(4),
    )


async def _check_read(env, entries, request, matrix_id, expected_hit, label=""):
    expected = env.expected_for(entries, request)
    assert expected["hit"] == expected_hit, (
        f"{label} lane={request.lane} vpn={request.vpn:#x} "
        f"expected_hit={expected_hit} model={expected}"
    )
    observation = await env.read(request)
    env.check_observation(matrix_id, observation, request.lane, expected)
    return observation


@pytest.mark.random
@pytest.mark.scenario("S-RESP-BUBBLE")
@pytest.mark.asyncio
async def test_random_resp_bubble(uca_tlbfa_dtlb_load_env, request):
    """Random hit/miss request subsets interspersed with idle bubble cycles."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    await env.reset()
    tag = rng.randrange(1 << 20)
    sub = rng.randrange(8)
    hit_vpn = (tag << 3) | sub
    miss_vpn = ((tag ^ 0x1FFFF) << 3) | sub
    write = _random_leaf(rng, rng.randrange(48), hit_vpn)
    await env.write_entry(write)
    entries = [leaf_entry_from_write(write)]
    kinds = ["request", "bubble"] + [
        rng.choice(["request", "bubble"]) for _ in range(6)
    ]
    rng.shuffle(kinds)
    request_cycles = 0
    bubble_cycles = 0
    for kind in kinds:
        if kind == "bubble":
            observation = await env.step_cycle()
            assert observation.request_lanes == ()
            for lane in range(4):
                with pytest.raises(KeyError):
                    observation.response(lane)
            bubble_cycles += 1
            continue
        lanes = [lane for lane in range(4) if rng.randrange(2)]
        if not lanes:
            lanes = [rng.randrange(4)]
        requests = [
            ReadRequest(
                lane=lane,
                vpn=(hit_vpn if rng.randrange(2) else miss_vpn),
            )
            for lane in lanes
        ]
        txs = env.issue_read_many(requests)
        batch = await env.accept()
        assert batch.read_lanes == tuple(sorted(lanes))
        responses = await env.receive_many(txs)
        for req, response in zip(requests, responses):
            env.check_response(
                "M-RESP-BUBBLE",
                req.lane,
                response,
                env.expected_for(entries, req),
            )
        request_cycles += 1
    assert request_cycles > 0 and bubble_cycles > 0
    print(
        f"seed={seed} S-RESP-BUBBLE hit_vpn={hit_vpn:#x} "
        f"miss_vpn={miss_vpn:#x} request_cycles={request_cycles} "
        f"bubble_cycles={bubble_cycles}"
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-RESET-CLEAR")
@pytest.mark.asyncio
async def test_random_reset_clear(uca_tlbfa_dtlb_load_env, request):
    """Populate random ways/VPNs, confirm hits, reset, confirm every VPN misses."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    await env.reset()
    count = rng.randrange(3, 7)
    ways = rng.sample(range(48), count)
    tags = _distinct_tags(rng, count)
    records = []
    for way, tag in zip(ways, tags):
        vpn = (tag << 3) | rng.randrange(8)
        write = _random_leaf(rng, way, vpn)
        await env.write_entry(write)
        records.append((write, vpn))
    entries = [leaf_entry_from_write(write) for write, _ in records]
    for index, (_, vpn) in enumerate(records):
        req = ReadRequest(lane=index % 4, vpn=vpn)
        await _check_read(env, entries, req, "M-RESET-CLEAR", 1, "baseline")
    await env.reset()
    for index, (_, vpn) in enumerate(records):
        req = ReadRequest(lane=index % 4, vpn=vpn)
        await _check_read(env, [], req, "M-RESET-CLEAR", 0, "after_reset")
    print(
        f"seed={seed} S-RESET-CLEAR ways={ways} "
        f"vpns={[hex(vpn) for _, vpn in records]}"
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-RESET-REWRITE")
@pytest.mark.asyncio
async def test_random_reset_rewrite(uca_tlbfa_dtlb_load_env, request):
    """Reset then rewrite a fresh random entry; old item must not leak."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    old_tag, new_tag = _distinct_tags(rng, 2)
    old_vpn = (old_tag << 3) | rng.randrange(8)
    new_vpn = (new_tag << 3) | rng.randrange(8)
    old_way, new_way = rng.sample(range(48), 2)
    await env.reset()
    old_write = _random_leaf(rng, old_way, old_vpn)
    await env.write_entry(old_write)
    baseline = ReadRequest(lane=0, vpn=old_vpn)
    baseline_obs = await env.read(baseline)
    assert baseline_obs.response(0)["hit"] == 1
    await env.reset()
    await _check_read(
        env,
        [],
        ReadRequest(lane=0, vpn=old_vpn),
        "M-RESET-REWRITE",
        0,
        "miss_before_write",
    )
    new_write = _random_leaf(rng, new_way, new_vpn)
    await env.write_entry(new_write)
    new_entries = [leaf_entry_from_write(new_write)]
    await _check_read(
        env,
        new_entries,
        ReadRequest(lane=1, vpn=new_vpn),
        "M-RESET-REWRITE",
        1,
        "rewrite_new",
    )
    await _check_read(
        env,
        new_entries,
        ReadRequest(lane=2, vpn=old_vpn),
        "M-RESET-REWRITE",
        0,
        "rewrite_old",
    )
    print(
        f"seed={seed} S-RESET-REWRITE old_way={old_way} old_vpn={old_vpn:#x} "
        f"new_way={new_way} new_vpn={new_vpn:#x}"
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-SECTOR-8SUB")
@pytest.mark.asyncio
async def test_random_sector_8sub(uca_tlbfa_dtlb_load_env, request):
    """Two random valididx bitmaps and ppn_low tables across all 8 subpages."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    for trial in range(2):
        await env.reset()
        way = rng.randrange(48)
        page_base = rng.randrange(1 << 35) << 3
        valididx = rng.randrange(1, 256)
        asid = rng.randrange(1 << 16)
        ppn_low = _random_ppn_low(rng)
        env.set_csr(satp_asid=asid)
        write = _random_leaf(
            rng,
            way,
            page_base,
            asid=asid,
            ppn_low=ppn_low,
            valididx=valididx,
        )
        await env.write_entry(write)
        entries = [leaf_entry_from_write(write)]
        for subpage in range(8):
            lane = rng.randrange(4)
            request = ReadRequest(lane=lane, vpn=page_base | subpage)
            selected = (valididx >> subpage) & 1
            expected = env.expected_for(entries, request)
            assert expected["hit"] == selected
            observation = await env.read(request)
            env.check_observation(
                "M-SECTOR-8SUB-HIT", observation, lane, expected
            )
            if selected:
                env.check_observation(
                    "M-SECTOR-PPN-SELECT", observation, lane, expected
                )
        print(
            f"seed={seed} S-SECTOR-8SUB trial={trial} way={way} "
            f"page_base={page_base:#x} valididx={valididx:#04x} "
            f"ppn_low={ppn_low}"
        )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-SECTOR-CONCURRENT")
@pytest.mark.asyncio
async def test_random_sector_concurrent(uca_tlbfa_dtlb_load_env, request):
    """Random same-page and cross-page two-lane concurrent queries."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    await env.reset()
    way = rng.randrange(48)
    page_base = rng.randrange(1 << 35) << 3
    page_tag = page_base >> 3
    valididx = rng.randrange(1, 255)
    asid = rng.randrange(1 << 16)
    env.set_csr(satp_asid=asid)
    write = _random_leaf(
        rng,
        way,
        page_base,
        asid=asid,
        ppn_low=_random_ppn_low(rng),
        valididx=valididx,
    )
    await env.write_entry(write)
    entries = [leaf_entry_from_write(write)]
    selected_bits = [bit for bit in range(8) if (valididx >> bit) & 1]
    unselected_bits = [bit for bit in range(8) if not ((valididx >> bit) & 1)]
    assert selected_bits and unselected_bits
    counts = {"samepage": 0, "diffpage": 0}
    for iteration in range(4):
        lanes = sorted(rng.sample(range(4), 2))
        selected = rng.choice(selected_bits)
        other_tag = (page_tag + 1 + rng.randrange((1 << 35) - 1)) % (1 << 35)
        if rng.randrange(2) == 0:
            mode = "samepage"
            unselected = rng.choice(unselected_bits)
            if rng.randrange(2):
                sel_lane, other_lane = lanes[0], lanes[1]
            else:
                sel_lane, other_lane = lanes[1], lanes[0]
            requests = [
                ReadRequest(lane=sel_lane, vpn=page_base | selected),
                ReadRequest(lane=other_lane, vpn=page_base | unselected),
            ]
            matrix_id = "M-SECTOR-SAMEPAGE-CONC"
        else:
            mode = "diffpage"
            other_subpage = rng.randrange(8)
            other_vpn = (other_tag << 3) | other_subpage
            if rng.randrange(2):
                sel_lane, other_lane = lanes[0], lanes[1]
            else:
                sel_lane, other_lane = lanes[1], lanes[0]
            requests = [
                ReadRequest(lane=sel_lane, vpn=page_base | selected),
                ReadRequest(lane=other_lane, vpn=other_vpn),
            ]
            matrix_id = "M-SECTOR-DIFFPAGE-CONC"
        txs = env.issue_read_many(requests)
        batch = await env.accept()
        assert batch.read_lanes == tuple(lanes)
        responses = await env.receive_many(txs)
        selected_expected = env.expected_for(entries, requests[0])
        assert selected_expected["hit"] == 1
        env.check_response(
            matrix_id, sel_lane, responses[0], selected_expected
        )
        env.check_response(matrix_id, other_lane, responses[1], {"hit": 0})
        counts[mode] += 1
    print(
        f"seed={seed} S-SECTOR-CONCURRENT valididx={valididx:#04x} "
        f"counts={counts}"
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-ID-ASID")
@pytest.mark.asyncio
async def test_random_id_asid(uca_tlbfa_dtlb_load_env, request):
    """Random non-global ASID match, single change, restore."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    for trial in range(2):
        await env.reset()
        tag = rng.randrange(1 << 30)
        vpn = (tag << 3) | rng.randrange(8)
        asid = rng.randrange(1, 1 << 16)
        other_asid = (asid + rng.randrange(1, (1 << 16) - 1)) & 0xFFFF
        assert other_asid != asid
        way = rng.randrange(48)
        env.set_csr(satp_asid=asid, vsatp_asid=rng.randrange(1 << 16), hgatp_vmid=0)
        write = _random_leaf(rng, way, vpn, asid=asid)
        await env.write_entry(write)
        entries = [leaf_entry_from_write(write)]
        await _check_read(
            env, entries, ReadRequest(lane=0, vpn=vpn),
            "M-ID-ASID-MATCH", 1, "asid_match",
        )
        env.set_csr(satp_asid=other_asid)
        await _check_read(
            env, entries, ReadRequest(lane=1, vpn=vpn),
            "M-ID-ASID-MISMATCH", 0, "asid_mismatch",
        )
        env.set_csr(satp_asid=asid)
        await _check_read(
            env, entries, ReadRequest(lane=2, vpn=vpn),
            "M-ID-ASID-RESTORE", 1, "asid_restore",
        )
        print(
            f"seed={seed} S-ID-ASID trial={trial} asid={asid} "
            f"other_asid={other_asid} vpn={vpn:#x}"
        )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-ID-GLOBAL")
@pytest.mark.asyncio
async def test_random_id_global(uca_tlbfa_dtlb_load_env, request):
    """Random global entry queried with matching and different ASIDs."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    for trial in range(2):
        await env.reset()
        tag = rng.randrange(1 << 30)
        vpn = (tag << 3) | rng.randrange(8)
        asid = rng.randrange(1, 1 << 16)
        other_asid = (asid + rng.randrange(1, (1 << 16) - 1)) & 0xFFFF
        env.set_csr(satp_asid=asid, vsatp_asid=0, hgatp_vmid=0)
        write = _random_leaf(
            rng, rng.randrange(48), vpn, asid=asid, perm_g=1
        )
        await env.write_entry(write)
        entries = [leaf_entry_from_write(write)]
        await _check_read(
            env, entries, ReadRequest(lane=0, vpn=vpn),
            "M-ID-GLOBAL-ASID", 1, "global_asid_match",
        )
        env.set_csr(satp_asid=other_asid)
        await _check_read(
            env, entries, ReadRequest(lane=1, vpn=vpn),
            "M-ID-GLOBAL-ASID", 1, "global_asid_other",
        )
        print(
            f"seed={seed} S-ID-GLOBAL trial={trial} asid={asid} "
            f"other_asid={other_asid} vpn={vpn:#x}"
        )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-ID-VMID")
@pytest.mark.asyncio
async def test_random_id_vmid(uca_tlbfa_dtlb_load_env, request):
    """Random mode-1 VMID matching for non-global and global entries."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    for trial in range(2):
        await env.reset()
        tags = _distinct_tags(rng, 2)
        vpn_non_global = (tags[0] << 3) | rng.randrange(8)
        vpn_global = (tags[1] << 3) | rng.randrange(8)
        asid = rng.randrange(1, 1 << 16)
        vmid = rng.randrange(1 << 14)
        other_vmid = (vmid + rng.randrange(1, (1 << 14) - 1)) & 0x3FFF
        assert other_vmid != vmid
        way_non_global, way_global = rng.sample(range(48), 2)
        env.set_csr(satp_asid=asid, vsatp_asid=asid, hgatp_vmid=vmid)
        write_non_global = _random_leaf(
            rng, way_non_global, vpn_non_global,
            asid=asid, vmid=vmid, s2xlate=1, perm_g=0,
        )
        write_global = _random_leaf(
            rng, way_global, vpn_global,
            asid=asid, vmid=vmid, s2xlate=1, perm_g=1,
        )
        await env.write_entry(write_non_global)
        await env.write_entry(write_global)
        entries = [
            leaf_entry_from_write(write_non_global),
            leaf_entry_from_write(write_global),
        ]
        await _check_read(
            env, entries,
            ReadRequest(lane=0, vpn=vpn_non_global, s2xlate=1),
            "M-ID-VMID-MATCH", 1, "non_global_vmid_match",
        )
        env.set_csr(hgatp_vmid=other_vmid)
        await _check_read(
            env, entries,
            ReadRequest(lane=1, vpn=vpn_non_global, s2xlate=1),
            "M-ID-VMID-MISMATCH", 0, "non_global_vmid_mismatch",
        )
        env.set_csr(hgatp_vmid=vmid)
        await _check_read(
            env, entries,
            ReadRequest(lane=2, vpn=vpn_non_global, s2xlate=1),
            "M-ID-VMID-MATCH", 1, "non_global_vmid_restore",
        )
        await _check_read(
            env, entries,
            ReadRequest(lane=0, vpn=vpn_global, s2xlate=1),
            "M-ID-GLOBAL-VMID", 1, "global_vmid_match",
        )
        env.set_csr(hgatp_vmid=other_vmid)
        await _check_read(
            env, entries,
            ReadRequest(lane=1, vpn=vpn_global, s2xlate=1),
            "M-ID-GLOBAL-VMID", 0, "global_vmid_mismatch",
        )
        print(
            f"seed={seed} S-ID-VMID trial={trial} asid={asid} vmid={vmid} "
            f"other_vmid={other_vmid} vpn_nong={vpn_non_global:#x} "
            f"vpn_glob={vpn_global:#x}"
        )
    await env.finish(timeout_cycles=2, observe_cycles=1)


async def _random_page_case(env, rng, request, label, *, level, shift):
    seed = _seed_of(request)
    region = 1 << shift
    max_blocks = (1 << 38) // region - 1
    await env.reset()
    way = rng.randrange(48)
    base = rng.randrange(max_blocks) << shift
    ppn_low = _random_ppn_low(rng)
    write = _random_leaf(
        rng, way, base, level=level, n=(1 if label == "N" else 0),
        ppn_low=ppn_low, valididx=0xFF,
    )
    await env.write_entry(write)
    entries = [leaf_entry_from_write(write)]
    if label == "N":
        matrix_hit = "M-PAGE-N-HIT"
        matrix_ppn = "M-PAGE-N-PPN"
        matrix_last = "M-PAGE-N-LAST"
        matrix_adj = "M-PAGE-N-ADJ"
    else:
        matrix_hit = f"M-PAGE-{label}-HIT"
        matrix_ppn = f"M-PAGE-{label}-PPN"
        matrix_last = f"M-PAGE-{label}-LAST"
        matrix_adj = f"M-PAGE-{label}-ADJ"
    middle = base + rng.randrange(1, region - 1)
    last = base + region - 1
    adjacent = base + region
    steps = [
        (base, matrix_hit, 1, "base"),
        (middle, matrix_ppn, 1, "middle"),
        (last, matrix_last, 1, "last"),
        (adjacent, matrix_adj, 0, "adjacent"),
    ]
    if label == "N":
        intra = base + rng.randrange(1, region - 1)
        steps.append((intra, matrix_hit, 1, "intra"))
    for vpn, matrix_id, hit, boundary in steps:
        lane = rng.randrange(4)
        request_obj = ReadRequest(lane=lane, vpn=vpn)
        await _check_read(
            env, entries, request_obj, matrix_id, hit,
            f"page_{label}_{boundary}",
        )
    print(
        f"seed={seed} S-PAGE-{label} way={way} base={base:#x} "
        f"middle={middle:#x} last={last:#x} adjacent={adjacent:#x} "
        f"ppn_low={ppn_low}"
    )


@pytest.mark.random
@pytest.mark.scenario("S-PAGE-L1")
@pytest.mark.asyncio
async def test_random_page_l1(uca_tlbfa_dtlb_load_env, request):
    """Random aligned level-1 base, interior, last and adjacent page queries."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    await _random_page_case(env, rng, request, "L1", level=1, shift=9)
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-PAGE-L2")
@pytest.mark.asyncio
async def test_random_page_l2(uca_tlbfa_dtlb_load_env, request):
    """Random aligned level-2 base, interior, last and adjacent page queries."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    await _random_page_case(env, rng, request, "L2", level=2, shift=18)
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-PAGE-L3")
@pytest.mark.asyncio
async def test_random_page_l3(uca_tlbfa_dtlb_load_env, request):
    """Random aligned level-3 base, interior, last and adjacent page queries."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    await _random_page_case(env, rng, request, "L3", level=3, shift=27)
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-PAGE-N")
@pytest.mark.asyncio
async def test_random_page_n(uca_tlbfa_dtlb_load_env, request):
    """Random N=1 group base, interior, last, adjacent and intra queries."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    await _random_page_case(env, rng, request, "N", level=0, shift=4)
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-REWRITE")
@pytest.mark.asyncio
async def test_random_clear_rewrite(uca_tlbfa_dtlb_load_env, request):
    """Fence random old entry, reset, rewrite a fresh random entry."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    for trial in range(2):
        await env.reset()
        old_tag, new_tag = _distinct_tags(rng, 2)
        old_vpn = (old_tag << 3) | rng.randrange(8)
        new_vpn = (new_tag << 3) | rng.randrange(8)
        old_way, new_way = rng.sample(range(48), 2)
        old_write = _random_leaf(rng, old_way, old_vpn)
        await env.write_entry(old_write)
        sfence_tx = env.issue_sfence(SfenceRequest())
        sfence_batch = await env.accept()
        assert sfence_batch.sfence_accepted is True
        assert sfence_tx.accepted_cycle == sfence_batch.cycle
        miss_req = ReadRequest(lane=0, vpn=old_vpn)
        miss_obs = await env.read(miss_req)
        assert miss_obs.response(0)["hit"] == 0
        await env.reset()
        new_write = _random_leaf(rng, new_way, new_vpn)
        await env.write_entry(new_write)
        entries = [leaf_entry_from_write(new_write)]
        await _check_read(
            env, entries, ReadRequest(lane=1, vpn=new_vpn),
            "M-CLEAR-REWRITE-HIT", 1, "clear_rewrite_hit",
        )
        print(
            f"seed={seed} S-CLEAR-REWRITE trial={trial} old_vpn={old_vpn:#x} "
            f"new_vpn={new_vpn:#x} new_way={new_way}"
        )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-COLLISION-SAMEWAY")
@pytest.mark.asyncio
async def test_random_collision_sameway(uca_tlbfa_dtlb_load_env, request):
    """Random same-way old/new write collision with concurrent old/new reads."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    await env.reset()
    way = rng.randrange(48)
    old_tag, new_tag = _distinct_tags(rng, 2)
    sub = rng.randrange(8)
    old_vpn = (old_tag << 3) | sub
    new_vpn = (new_tag << 3) | sub
    old_write = _random_leaf(rng, way, old_vpn)
    new_write = _random_leaf(rng, way, new_vpn)
    await env.write_entry(old_write)
    baseline_req = ReadRequest(lane=rng.randrange(4), vpn=old_vpn)
    baseline_obs = await env.read(baseline_req)
    assert baseline_obs.response(baseline_req.lane)["hit"] == 1
    old_lane, new_lane = rng.sample(range(4), 2)
    old_req = ReadRequest(lane=old_lane, vpn=old_vpn)
    new_req = ReadRequest(lane=new_lane, vpn=new_vpn)
    old_tx = env.issue_read(old_req)
    new_tx = env.issue_read(new_req)
    write_tx = env.issue_write(new_write)
    batch = await env.accept()
    assert batch.write_accepted is True
    assert batch.read_lanes == tuple(sorted((old_lane, new_lane)))
    assert write_tx.accepted_cycle == batch.cycle
    old_response = await env.receive(old_tx)
    new_response = await env.receive(new_tx)
    env.check_response(
        "M-COLLISION-OLD-EXCLUDED", old_lane, old_response, {"hit": 0}
    )
    env.check_response(
        "M-COLLISION-NO-BYPASS", new_lane, new_response, {"hit": 0}
    )
    entries = [leaf_entry_from_write(new_write)]
    next_new_req = ReadRequest(lane=rng.randrange(4), vpn=new_vpn)
    await _check_read(
        env, entries, next_new_req, "M-COLLISION-NEXT-NEW", 1, "next_new"
    )
    next_old_req = ReadRequest(lane=rng.randrange(4), vpn=old_vpn)
    await _check_read(
        env, entries, next_old_req, "M-COLLISION-NEXT-OLD", 0, "next_old"
    )
    print(
        f"seed={seed} S-COLLISION-SAMEWAY way={way} old_vpn={old_vpn:#x} "
        f"new_vpn={new_vpn:#x} lanes={old_lane},{new_lane}"
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-COLLISION-DIFFWAY")
@pytest.mark.asyncio
async def test_random_collision_diffway(uca_tlbfa_dtlb_load_env, request):
    """Random different-way write must not disturb the concurrent old read."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    await env.reset()
    way_old, way_new = rng.sample(range(48), 2)
    old_tag, new_tag = _distinct_tags(rng, 2)
    old_vpn = (old_tag << 3) | rng.randrange(8)
    new_vpn = (new_tag << 3) | rng.randrange(8)
    old_write = _random_leaf(rng, way_old, old_vpn)
    new_write = _random_leaf(rng, way_new, new_vpn)
    await env.write_entry(old_write)
    entries = [
        leaf_entry_from_write(old_write),
        leaf_entry_from_write(new_write),
    ]
    lane = rng.randrange(4)
    same_edge_req = ReadRequest(lane=lane, vpn=old_vpn)
    same_edge_tx = env.issue_read(same_edge_req)
    write_tx = env.issue_write(new_write)
    batch = await env.accept()
    assert batch.write_accepted is True
    assert batch.read_lanes == (lane,)
    assert write_tx.accepted_cycle == batch.cycle
    same_edge_response = await env.receive(same_edge_tx)
    same_edge_expected = env.expected_for(entries, same_edge_req)
    assert same_edge_expected["hit"] == 1
    env.check_response(
        "M-COLLISION-DIFFWAY",
        lane,
        same_edge_response,
        same_edge_expected,
    )
    await _check_read(
        env, entries, ReadRequest(lane=rng.randrange(4), vpn=old_vpn),
        "M-COLLISION-DIFFWAY", 1, "after_old",
    )
    await _check_read(
        env, entries, ReadRequest(lane=rng.randrange(4), vpn=new_vpn),
        "M-COLLISION-DIFFWAY", 1, "after_new",
    )
    print(
        f"seed={seed} S-COLLISION-DIFFWAY ways={way_old},{way_new} "
        f"old_vpn={old_vpn:#x} new_vpn={new_vpn:#x}"
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-COLLISION-CROSSLANE")
@pytest.mark.asyncio
async def test_random_collision_crosslane(uca_tlbfa_dtlb_load_env, request):
    """Random lane-role permutation for the four-lane mixed collision beat."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    await env.reset()
    way_target, way_other = rng.sample(range(48), 2)
    old_tag, new_tag, other_tag, miss_tag = _distinct_tags(rng, 4)
    old_vpn = (old_tag << 3) | rng.randrange(8)
    new_vpn = (new_tag << 3) | rng.randrange(8)
    other_vpn = (other_tag << 3) | rng.randrange(8)
    miss_vpn = (miss_tag << 3) | rng.randrange(8)
    old_write = _random_leaf(rng, way_target, old_vpn)
    other_write = _random_leaf(rng, way_other, other_vpn)
    new_write = _random_leaf(rng, way_target, new_vpn)
    await env.write_entry(old_write)
    await env.write_entry(other_write)
    pre_entries = [
        leaf_entry_from_write(old_write),
        leaf_entry_from_write(other_write),
    ]
    post_entries = [
        leaf_entry_from_write(new_write),
        leaf_entry_from_write(other_write),
    ]
    roles = ["old", "new", "other", "miss"]
    lanes = [0, 1, 2, 3]
    rng.shuffle(lanes)
    role_lane = dict(zip(roles, lanes))
    role_vpn = {
        "old": old_vpn,
        "new": new_vpn,
        "other": other_vpn,
        "miss": miss_vpn,
    }
    requests = [
        ReadRequest(lane=role_lane[role], vpn=role_vpn[role])
        for role in roles
    ]
    txs = env.issue_read_many(requests)
    write_tx = env.issue_write(new_write)
    batch = await env.accept()
    assert batch.write_accepted is True
    assert batch.read_lanes == (0, 1, 2, 3)
    assert write_tx.accepted_cycle == batch.cycle
    responses = await env.receive_many(txs)
    for role, response in zip(roles, responses):
        lane = role_lane[role]
        if role in ("old", "new", "miss"):
            expected = {"hit": 0}
        else:
            expected = env.expected_for(pre_entries, requests[2])
            assert expected["hit"] == 1
        env.check_response(
            "M-COLLISION-CROSSLANE", lane, response, expected
        )
    await _check_read(
        env,
        post_entries,
        ReadRequest(lane=rng.randrange(4), vpn=new_vpn),
        "M-COLLISION-CROSSLANE",
        1,
        "next_new",
    )
    await _check_read(
        env,
        post_entries,
        ReadRequest(lane=rng.randrange(4), vpn=other_vpn),
        "M-COLLISION-CROSSLANE",
        1,
        "next_other",
    )
    print(
        f"seed={seed} S-COLLISION-CROSSLANE ways={way_target},{way_other} "
        f"role_lane={role_lane} old_vpn={old_vpn:#x} "
        f"new_vpn={new_vpn:#x} other_vpn={other_vpn:#x}"
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-WAY-ENCODE")
@pytest.mark.asyncio
async def test_random_way_encode(uca_tlbfa_dtlb_load_env, request):
    """Random way indices must echo through touch bits and hit fields."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    for trial in range(2):
        await env.reset()
        way = rng.randrange(48)
        tag = rng.randrange(1 << 30)
        vpn = (tag << 3) | rng.randrange(8)
        write = _random_leaf(rng, way, vpn)
        await env.write_entry(write)
        entries = [leaf_entry_from_write(write)]
        for lane in range(4):
            request_obj = ReadRequest(lane=lane, vpn=vpn)
            expected = env.expected_for(entries, request_obj)
            assert expected["hit"] == 1
            observation = await env.read(request_obj)
            response = observation.response(lane)
            touch = observation.touch[lane]
            combined_actual = dict(response.values())
            combined_actual["touch_valid"] = touch["valid"]
            combined_actual["touch_bits"] = touch["bits"]
            combined_expected = dict(expected)
            combined_expected["touch_valid"] = 1
            combined_expected["touch_bits"] = way
            env.check_response(
                "M-WAY-TOUCH-ALLANES",
                lane,
                combined_actual,
                combined_expected,
            )
        print(
            f"seed={seed} S-WAY-ENCODE trial={trial} way={way} "
            f"vpn={vpn:#x}"
        )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-WAY-DOUBLE")
@pytest.mark.asyncio
async def test_random_way_double(uca_tlbfa_dtlb_load_env, request):
    """Random duplicate way pair: suppress, bubble, rewrite fresh entry."""
    env = uca_tlbfa_dtlb_load_env
    seed = _seed_of(request)
    rng = Random(seed)
    await env.reset()
    way_a, way_b = rng.sample(range(48), 2)
    dup_tag = rng.randrange(1 << 30)
    dup_vpn = (dup_tag << 3) | rng.randrange(8)
    duplicate = _random_leaf(rng, way_a, dup_vpn)
    await env.write_entry(duplicate)
    await env.write_entry(_random_leaf(rng, way_b, dup_vpn))
    lane = rng.randrange(4)
    double_request = ReadRequest(lane=lane, vpn=dup_vpn)
    double_obs = await env.read(double_request)
    double_response = double_obs.response(lane)
    combined_actual = dict(double_response.values())
    combined_actual["multi_hit"] = double_obs.multi_hit
    env.check_response(
        "M-WAY-DOUBLE-NO-VALID",
        lane,
        combined_actual,
        {"hit": 0, "multi_hit": 1},
    )
    bubble = await env.step_cycle()
    assert bubble.request_lanes == ()
    new_tag = rng.randrange(1 << 30)
    while new_tag == dup_tag:
        new_tag = rng.randrange(1 << 30)
    new_vpn = (new_tag << 3) | rng.randrange(8)
    free_ways = [candidate for candidate in range(48) if candidate not in (way_a, way_b)]
    new_way = rng.choice(free_ways)
    new_write = _random_leaf(rng, new_way, new_vpn)
    await env.write_entry(new_write)
    entries = [leaf_entry_from_write(new_write)]
    rewrite_lane = rng.randrange(4)
    rewrite_request = ReadRequest(lane=rewrite_lane, vpn=new_vpn)
    rewrite_expected = env.expected_for(entries, rewrite_request)
    assert rewrite_expected["hit"] == 1
    rewrite_obs = await env.read(rewrite_request)
    rewrite_response = rewrite_obs.response(rewrite_lane)
    rewrite_touch = rewrite_obs.touch[rewrite_lane]
    combined_actual = dict(rewrite_response.values())
    combined_actual["touch_valid"] = rewrite_touch["valid"]
    combined_actual["touch_bits"] = rewrite_touch["bits"]
    combined_expected = dict(rewrite_expected)
    combined_expected["touch_valid"] = 1
    combined_expected["touch_bits"] = new_way
    env.check_response(
        "M-WAY-REWRITE-RECOVERY",
        rewrite_lane,
        combined_actual,
        combined_expected,
    )
    print(
        f"seed={seed} S-WAY-DOUBLE ways={way_a},{way_b} "
        f"dup_vpn={dup_vpn:#x} new_way={new_way} new_vpn={new_vpn:#x}"
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)
