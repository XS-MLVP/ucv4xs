"""Constrained random scenario tests for TLBFA_2 active scenarios.

Each case derives its random inputs from the task seed exposed by the root
fixture (``toffee_ut_seed``), prints the seed and generated inputs, drives legal
port transactions through the real DUT, and compares the observed response with
the independent oracle computed from the accepted input history (never from DUT
internal state).
"""

from dataclasses import replace
from random import Random

import pytest

from suites.memblock.mmu.testbenches.tlbfa_dtlb_store.env.ucagent import (
    SfenceEvent,
    expected_ppn_for_entry,
    expected_read_from_history,
    minimal_read_request,
    minimal_sector_write_entry,
)


def _seed(request):
    return request.config.getoption("toffee_ut_seed")


def _expected(env, entries, vpn, *, req_s2xlate=0, exclude_ways=()):
    return expected_read_from_history(
        entries,
        vpn,
        req_s2xlate=req_s2xlate,
        satp_asid=env.context.satp_asid,
        vsatp_asid=env.context.vsatp_asid,
        hgatp_vmid=env.context.hgatp_vmid,
        exclude_ways=exclude_ways,
    )


def _single_valididx(sub):
    return tuple(1 if i == sub else 0 for i in range(8))


def _leaf_entry(
    rng,
    way,
    tag,
    asid,
    *,
    valididx,
    ppn_low=None,
    entry_ppn=None,
    **overrides,
):
    if ppn_low is None:
        ppn_low = tuple(rng.randrange(0, 8) for _ in range(8))
    if entry_ppn is None:
        entry_ppn = rng.randrange(1, 1 << 33)
    return replace(
        minimal_sector_write_entry(way=way),
        s1_tag=tag,
        s1_asid=asid,
        s1_ppn=entry_ppn,
        s1_ppn_low=tuple(ppn_low),
        s1_valididx=tuple(valididx),
        **overrides,
    )


def _superpage_entry(way, level, base_vpn, entry_ppn, ppn_low, *, asid):
    return replace(
        minimal_sector_write_entry(way=way),
        s1_tag=base_vpn >> 3,
        s1_asid=asid,
        s1_level=level,
        s1_ppn=entry_ppn,
        s1_ppn_low=tuple(ppn_low),
        s1_valididx=(1,) * 8,
    )


def _n1_entry(way, base_vpn, entry_ppn, ppn_low, *, asid):
    return replace(
        minimal_sector_write_entry(way=way),
        s1_tag=base_vpn >> 3,
        s1_asid=asid,
        s1_level=0,
        s1_n=1,
        s1_ppn=entry_ppn,
        s1_ppn_low=tuple(ppn_low),
        s1_valididx=(1,) * 8,
    )


def _global_sfence():
    return SfenceEvent(rs1=1, rs2=1, addr=0, id=0, hv=0, hg=0, valid=1)


async def _write(env, entry):
    handle = env.issue_write(entry)
    await env.accept(handle, timeout_cycles=1)
    return handle


async def _read(env, port, vpn, *, s2xlate=0):
    handle = env.issue_read(port, minimal_read_request(vpn, s2xlate=s2xlate))
    await env.accept(handle, timeout_cycles=1)
    return await env.receive(handle, timeout_cycles=1)


def _full_response_expectation(entry, vpn):
    return {
        "hit": 1,
        "ppn": expected_ppn_for_entry(entry, vpn),
        "pbmt": entry.s1_pbmt,
        "g_pbmt": entry.s2_pbmt,
        "perm.pf": entry.s1_pf,
        "perm.af": entry.s1_af,
        "perm.v": entry.s1_v,
        "perm.d": entry.s1_perm_d,
        "perm.a": entry.s1_perm_a,
        "perm.u": entry.s1_perm_u,
        "perm.x": entry.s1_perm_x,
        "perm.w": entry.s1_perm_w,
        "perm.r": entry.s1_perm_r,
        "g_perm.pf": entry.s2_gpf,
        "g_perm.af": entry.s2_gaf,
        "g_perm.d": entry.s2_perm_d,
        "g_perm.a": entry.s2_perm_a,
        "g_perm.x": entry.s2_perm_x,
        "g_perm.w": entry.s2_perm_w,
        "g_perm.r": entry.s2_perm_r,
        "s2xlate": entry.s2xlate,
        "multi_hit": 0,
    }


def _distinct_tags(rng, count):
    tags = []
    while len(tags) < count:
        tag = rng.randrange(0, 1 << 35)
        if tag not in tags:
            tags.append(tag)
    return tags


async def _finish_clean(env):
    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    return report


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-SECTOR-8SUB")
async def test_random_sector_leaf_subpage_matrix(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    for sample in range(2):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        env.set_context(satp_asid=asid)
        tag, other_tag = _distinct_tags(rng, 2)
        mask = rng.randrange(1, 256)
        valididx = tuple((mask >> i) & 1 for i in range(8))
        way = rng.randrange(0, 48)
        entry = _leaf_entry(rng, way, tag, asid, valididx=valididx)
        match_vpns = [(tag << 3) | sub for sub in range(8)]
        other_vpns = [(other_tag << 3) | rng.randrange(0, 8) for _ in range(2)]
        print(
            f"seed={seed} sample={sample} way={way} tag={tag:#x} asid={asid:#x} "
            f"valididx={valididx} entry_ppn={entry.s1_ppn:#x} "
            f"ppn_low={entry.s1_ppn_low}"
        )
        await _write(env, entry)
        entries = [entry]
        actual = []
        expected_rows = []
        for vpn in match_vpns + other_vpns:
            for port in (0, 1):
                response = await _read(env, port, vpn)
                expected = _expected(env, entries, vpn)
                point_id = "M-SECTOR-HIT" if expected["hit"] else "M-SECTOR-MISS"
                env.check_response(point_id, expected=expected, response=response)
                actual.append(
                    (
                        port,
                        vpn & 7,
                        response.hit,
                        response.ppn if response.hit else None,
                    )
                )
                expected_rows.append(
                    (port, vpn & 7, expected["hit"], expected.get("ppn"))
                )
        env.check("M-SECTOR-PPORTS", expected=expected_rows, actual=actual)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-SECTOR-SAMEPAGE")
async def test_random_sector_samepage_dual_port(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    for sample in range(2):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        env.set_context(satp_asid=asid)
        tag = rng.randrange(0, 1 << 35)
        mask = rng.randrange(1, 256)
        valididx = tuple((mask >> i) & 1 for i in range(8))
        valid_subs = [i for i in range(8) if valididx[i]]
        sub_a = rng.choice(valid_subs)
        sub_b = rng.randrange(0, 8)
        if sub_b == sub_a:
            sub_b = (sub_b + 1) & 7
        way = rng.randrange(0, 48)
        entry = _leaf_entry(rng, way, tag, asid, valididx=valididx)
        vpn_a = (tag << 3) | sub_a
        vpn_b = (tag << 3) | sub_b
        match_port = rng.randrange(2)
        vpns = [None, None]
        vpns[match_port] = vpn_a
        vpns[1 - match_port] = vpn_b
        print(
            f"seed={seed} sample={sample} way={way} tag={tag:#x} "
            f"match_port={match_port} vpn_a={vpn_a:#x} vpn_b={vpn_b:#x} "
            f"valididx={valididx}"
        )
        await _write(env, entry)
        entries = [entry]
        handle0 = env.issue_read(0, minimal_read_request(vpns[0]))
        handle1 = env.issue_read(1, minimal_read_request(vpns[1]))
        await env.accept(handle0, timeout_cycles=1)
        assert handle1.accepted
        response0 = await env.receive(handle0, timeout_cycles=1)
        response1 = await env.receive(handle1, timeout_cycles=1)
        for port, response, vpn in ((0, response0, vpns[0]), (1, response1, vpns[1])):
            expected = _expected(env, entries, vpn)
            env.check_response("M-SECTOR-SAME", expected=expected, response=response)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-SECTOR-DIFFPAGE")
async def test_random_sector_diffpage_dual_port(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    for sample in range(2):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        env.set_context(satp_asid=asid)
        tag, other_tag = _distinct_tags(rng, 2)
        sub = rng.randrange(0, 8)
        other_sub = rng.randrange(0, 8)
        way = rng.randrange(0, 48)
        entry = _leaf_entry(rng, way, tag, asid, valididx=_single_valididx(sub))
        match_vpn = (tag << 3) | sub
        other_vpn = (other_tag << 3) | other_sub
        match_port = rng.randrange(2)
        vpns = [None, None]
        vpns[match_port] = match_vpn
        vpns[1 - match_port] = other_vpn
        print(
            f"seed={seed} sample={sample} way={way} tag={tag:#x} "
            f"other_tag={other_tag:#x} match_port={match_port} "
            f"match_vpn={match_vpn:#x} other_vpn={other_vpn:#x}"
        )
        await _write(env, entry)
        entries = [entry]
        handle0 = env.issue_read(0, minimal_read_request(vpns[0]))
        handle1 = env.issue_read(1, minimal_read_request(vpns[1]))
        await env.accept(handle0, timeout_cycles=1)
        assert handle1.accepted
        response0 = await env.receive(handle0, timeout_cycles=1)
        response1 = await env.receive(handle1, timeout_cycles=1)
        for port, response, vpn in ((0, response0, vpns[0]), (1, response1, vpns[1])):
            expected = _expected(env, entries, vpn)
            env.check_response("M-SECTOR-DIFF", expected=expected, response=response)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-ID-ASID")
@pytest.mark.scenario("S-ID-VMID")
@pytest.mark.scenario("S-ID-GLOBAL")
async def test_random_identity_context_controls(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    asid = rng.randrange(0, 1 << 16)
    other_asid = asid ^ (1 << rng.randrange(0, 16))
    vmid = rng.randrange(0, 1 << 14)
    other_vmid = rng.randrange(0, 1 << 14)
    while other_vmid == vmid:
        other_vmid = rng.randrange(0, 1 << 14)
    env.set_context(satp_asid=asid, vsatp_asid=asid, hgatp_vmid=vmid)
    tags = _distinct_tags(rng, 4)
    subs = [rng.randrange(0, 8) for _ in range(4)]
    ways = rng.sample(range(48), 4)
    entry_ng0 = _leaf_entry(
        rng, ways[0], tags[0], asid, valididx=_single_valididx(subs[0])
    )
    entry_g0 = _leaf_entry(
        rng,
        ways[1],
        tags[1],
        other_asid,
        valididx=_single_valididx(subs[1]),
        s1_perm_g=1,
    )
    entry_ng1 = _leaf_entry(
        rng,
        ways[2],
        tags[2],
        asid,
        valididx=_single_valididx(subs[2]),
        s2xlate=1,
        s1_vmid=vmid,
    )
    entry_g1 = _leaf_entry(
        rng,
        ways[3],
        tags[3],
        other_asid,
        valididx=_single_valididx(subs[3]),
        s2xlate=1,
        s1_vmid=vmid,
        s1_perm_g=1,
    )
    entries = [entry_ng0, entry_g0, entry_ng1, entry_g1]
    vpns = [(tags[i] << 3) | subs[i] for i in range(4)]
    print(
        f"seed={seed} asid={asid:#x} other_asid={other_asid:#x} "
        f"vmid={vmid:#x} other_vmid={other_vmid:#x} vpns={[hex(v) for v in vpns]}"
    )
    for entry in entries:
        await _write(env, entry)

    for index, s2xlate in ((0, 0), (1, 0), (2, 1), (3, 1)):
        response = await _read(env, index % 2, vpns[index], s2xlate=s2xlate)
        expected = _expected(env, entries, vpns[index], req_s2xlate=s2xlate)
        assert expected["hit"] == 1
        assert response.hit == 1 and response.ppn == expected["ppn"]

    env.set_context(satp_asid=other_asid)
    response = await _read(env, 0, vpns[0])
    expected = _expected(env, entries, vpns[0])
    env.check_response("M-ID-ASID-MISS", expected=expected, response=response)

    response = await _read(env, 1, vpns[1])
    expected = _expected(env, entries, vpns[1])
    env.check_response("M-ID-GLOBAL-ASID", expected=expected, response=response)

    env.set_context(satp_asid=asid)
    response = await _read(env, 0, vpns[0])
    expected = _expected(env, entries, vpns[0])
    env.check_response("M-ID-ASID-RESTORE", expected=expected, response=response)

    env.set_context(hgatp_vmid=other_vmid)
    response = await _read(env, 0, vpns[2], s2xlate=1)
    expected = _expected(env, entries, vpns[2], req_s2xlate=1)
    env.check_response("M-ID-VMID-MISS", expected=expected, response=response)

    response = await _read(env, 1, vpns[3], s2xlate=1)
    expected = _expected(env, entries, vpns[3], req_s2xlate=1)
    env.check_response("M-ID-GLOBAL-VMID", expected=expected, response=response)

    env.set_context(hgatp_vmid=vmid)
    response = await _read(env, 0, vpns[2], s2xlate=1)
    expected = _expected(env, entries, vpns[2], req_s2xlate=1)
    env.check_response("M-ID-VMID-RESTORE", expected=expected, response=response)

    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-PAGE-L1-L2-L3")
async def test_random_superpage_region_queries(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    shift_by_level = {1: 9, 2: 18, 3: 27}
    point_by_level = {1: "M-PAGE-L1", 2: "M-PAGE-L2", 3: "M-PAGE-L3"}
    for sample, level in enumerate((1, 2, 3)):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        env.set_context(satp_asid=asid)
        shift = shift_by_level[level]
        block_count = 1 << (38 - shift)
        base_vpn = rng.randrange(0, block_count - 1) << shift
        inside_vpn = base_vpn | rng.randrange(0, 1 << shift)
        last_vpn = base_vpn | ((1 << shift) - 1)
        outside_vpn = base_vpn + (1 << shift)
        ppn_low = tuple(rng.randrange(0, 8) for _ in range(8))
        entry_ppn = rng.randrange(1, 1 << 33)
        way = rng.randrange(0, 48)
        entry = _superpage_entry(
            way, level, base_vpn, entry_ppn, ppn_low, asid=asid
        )
        print(
            f"seed={seed} sample={sample} level={level} way={way} "
            f"base_vpn={base_vpn:#x} inside={inside_vpn:#x} "
            f"last={last_vpn:#x} outside={outside_vpn:#x} "
            f"entry_ppn={entry_ppn:#x}"
        )
        await _write(env, entry)
        entries = [entry]
        for vpn, point in (
            (inside_vpn, point_by_level[level]),
            (last_vpn, "M-PAGE-LAST"),
            (outside_vpn, "M-PAGE-OUT"),
        ):
            response = await _read(env, rng.randrange(2), vpn)
            expected = _expected(env, entries, vpn)
            env.check_response(point, expected=expected, response=response)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-PAGE-N1")
async def test_random_n1_region_queries(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    for sample in range(2):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        env.set_context(satp_asid=asid)
        base_vpn = rng.randrange(0, 1 << 24) << 4
        inside_vpn = base_vpn | rng.randrange(0, 16)
        outside_vpn = base_vpn + 0x10
        ppn_low = tuple(rng.randrange(0, 8) for _ in range(8))
        entry_ppn = rng.randrange(1, 1 << 33)
        way = rng.randrange(0, 48)
        entry = _n1_entry(way, base_vpn, entry_ppn, ppn_low, asid=asid)
        print(
            f"seed={seed} sample={sample} way={way} base_vpn={base_vpn:#x} "
            f"inside={inside_vpn:#x} outside={outside_vpn:#x} "
            f"entry_ppn={entry_ppn:#x}"
        )
        await _write(env, entry)
        entries = [entry]
        for port, vpn in ((0, inside_vpn), (1, outside_vpn)):
            response = await _read(env, port, vpn)
            expected = _expected(env, entries, vpn)
            env.check_response("M-PAGE-N1", expected=expected, response=response)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-RESP-HIT")
async def test_random_hit_response_fields_and_timing(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    for sample in range(2):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        env.set_context(satp_asid=asid)
        tag = rng.randrange(0, 1 << 35)
        sub = rng.randrange(0, 8)
        way = rng.randrange(0, 48)
        entry = _leaf_entry(
            rng,
            way,
            tag,
            asid,
            valididx=_single_valididx(sub),
            s1_pbmt=rng.randrange(0, 4),
            s1_pf=rng.randrange(0, 2),
            s1_af=rng.randrange(0, 2),
            s1_perm_d=rng.randrange(0, 2),
            s1_perm_u=rng.randrange(0, 2),
            s1_perm_x=rng.randrange(0, 2),
            s1_perm_w=rng.randrange(0, 2),
            s2_pbmt=rng.randrange(0, 4),
            s2_gpf=rng.randrange(0, 2),
            s2_gaf=rng.randrange(0, 2),
            s2_perm_d=rng.randrange(0, 2),
            s2_perm_a=rng.randrange(0, 2),
            s2_perm_x=rng.randrange(0, 2),
            s2_perm_w=rng.randrange(0, 2),
            s2_perm_r=rng.randrange(0, 2),
        )
        vpn = (tag << 3) | sub
        expected = _full_response_expectation(entry, vpn)
        assert expected["hit"] == 1
        print(
            f"seed={seed} sample={sample} way={way} vpn={vpn:#x} "
            f"asid={asid:#x} s1_pbmt={entry.s1_pbmt} s2_pbmt={entry.s2_pbmt} "
            f"perm=({entry.s1_perm_d},{entry.s1_perm_a},{entry.s1_perm_u},"
            f"{entry.s1_perm_x},{entry.s1_perm_w},{entry.s1_perm_r})"
        )
        write_handle = env.issue_write(entry)
        write_cycle = await env.tick()
        assert write_handle.accepted
        assert write_cycle.req_valid == (False, False)
        assert all(not r.valid for r in write_cycle.responses)

        port = rng.randrange(2)
        handle = env.issue_read(port, minimal_read_request(vpn))
        read_cycle = await env.tick()
        assert handle.accepted and handle.responded
        response = await env.receive(handle, timeout_cycles=1)
        assert read_cycle.req_valid == (port == 0, port == 1)
        bubble = await env.tick()
        assert bubble.req_valid == (False, False)
        assert all(not r.valid for r in bubble.responses)
        env.check(
            "M-RESP-HITTIMING",
            expected=(0, 1, 0),
            actual=(
                int(any(r.valid for r in write_cycle.responses)),
                int(any(r.valid for r in read_cycle.responses)),
                int(any(r.valid for r in bubble.responses)),
            ),
        )
        env.check_response("M-RESP-DATA", expected=expected, response=response)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-RESP-BUBBLE")
async def test_random_bubble_history_between_queries(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    asid = rng.randrange(0, 1 << 16)
    env.set_context(satp_asid=asid)
    tags = _distinct_tags(rng, 3)
    subs = [rng.randrange(0, 8) for _ in range(2)]
    ways = rng.sample(range(48), 2)
    entries = [
        _leaf_entry(
            rng, ways[index], tags[index], asid, valididx=_single_valididx(subs[index])
        )
        for index in range(2)
    ]
    vpns = [(tags[index] << 3) | subs[index] for index in range(2)]
    miss_vpn = (tags[2] << 3) | rng.randrange(0, 8)
    print(f"seed={seed} vpns={[hex(v) for v in vpns]} miss_vpn={miss_vpn:#x}")
    for entry in entries:
        await _write(env, entry)
    for _ in range(3):
        port = rng.randrange(2)
        vpn = rng.choice([vpns[0], vpns[1], miss_vpn])
        response = await _read(env, port, vpn)
        expected = _expected(env, entries, vpn)
        env.check_response("M-RESP-BUBBLE", expected=expected, response=response)
        bubbles = rng.randrange(1, 4)
        for _ in range(bubbles):
            bubble = await env.tick()
            env.check(
                "M-RESP-BUBBLE",
                expected=(0, 0, 0),
                actual=(
                    int(bubble.req_valid[0]),
                    int(bubble.req_valid[1]),
                    int(any(r.valid for r in bubble.responses)),
                ),
            )
            assert bubble.req_valid == (False, False)
            assert all(not r.valid for r in bubble.responses)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-RESP-CONFLICT")
async def test_random_conflict_response(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    for sample in range(2):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        env.set_context(satp_asid=asid)
        tag = rng.randrange(0, 1 << 35)
        sub = rng.randrange(0, 8)
        valididx = _single_valididx(sub)
        ways = rng.sample(range(48), 2)
        ppn_a = rng.randrange(1, 1 << 33)
        ppn_b = rng.randrange(1, 1 << 33)
        while ppn_b == ppn_a:
            ppn_b = rng.randrange(1, 1 << 33)
        low_a = tuple(rng.randrange(0, 8) for _ in range(8))
        low_b = tuple(rng.randrange(0, 8) for _ in range(8))
        entry_a = _leaf_entry(
            rng,
            ways[0],
            tag,
            asid,
            valididx=valididx,
            entry_ppn=ppn_a,
            ppn_low=low_a,
        )
        entry_b = _leaf_entry(
            rng,
            ways[1],
            tag,
            asid,
            valididx=valididx,
            entry_ppn=ppn_b,
            ppn_low=low_b,
        )
        vpn = (tag << 3) | sub
        ppn_a_expected = expected_ppn_for_entry(entry_a, vpn)
        ppn_b_expected = expected_ppn_for_entry(entry_b, vpn)
        assert ppn_a_expected != ppn_b_expected
        print(
            f"seed={seed} sample={sample} tag={tag:#x} ways={ways} "
            f"ppn_a={ppn_a_expected:#x} ppn_b={ppn_b_expected:#x}"
        )
        await _write(env, entry_a)
        await _write(env, entry_b)
        entries = [entry_a, entry_b]
        port = rng.randrange(2)
        response = await _read(env, port, vpn)
        expected = _expected(env, entries, vpn)
        assert expected == {"hit": 0, "multi_hit": 1}
        env.check(
            "M-RESP-CONFLICT",
            expected=(0, 1, 0),
            actual=(
                response.hit,
                response.multi_hit,
                int(response.ppn in (ppn_a_expected, ppn_b_expected)),
            ),
        )
        env.check_response("M-RESP-CONFLICT", expected=expected, response=response)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-COLLISION-SAME")
async def test_random_same_way_collision(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    for sample in range(2):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        env.set_context(satp_asid=asid)
        way = rng.randrange(0, 48)
        tags = _distinct_tags(rng, 2)
        subs = [rng.randrange(0, 8) for _ in range(2)]
        old_entry = _leaf_entry(
            rng, way, tags[0], asid, valididx=_single_valididx(subs[0])
        )
        new_entry = _leaf_entry(
            rng, way, tags[1], asid, valididx=_single_valididx(subs[1])
        )
        old_vpn = (tags[0] << 3) | subs[0]
        new_vpn = (tags[1] << 3) | subs[1]
        print(
            f"seed={seed} sample={sample} way={way} "
            f"old_vpn={old_vpn:#x} new_vpn={new_vpn:#x}"
        )
        await _write(env, old_entry)
        response = await _read(env, rng.randrange(2), old_vpn)
        expected = _expected(env, [old_entry], old_vpn)
        assert expected["hit"] == 1
        assert response.hit == 1 and response.ppn == expected["ppn"]

        port = rng.randrange(2)
        write_handle = env.issue_write(new_entry)
        read_handle = env.issue_read(port, minimal_read_request(old_vpn))
        await env.accept(read_handle, timeout_cycles=1)
        assert write_handle.accepted
        response = await env.receive(read_handle, timeout_cycles=1)
        expected = _expected(env, [old_entry], old_vpn, exclude_ways=(way,))
        assert expected == {"hit": 0, "multi_hit": 0}
        env.check_response("M-COLLISION-SAME", expected=expected, response=response)
        assert response.ppn not in (
            expected_ppn_for_entry(old_entry, old_vpn),
            expected_ppn_for_entry(new_entry, new_vpn),
        )

        response = await _read(env, rng.randrange(2), new_vpn)
        expected = _expected(env, [new_entry], new_vpn)
        assert expected["hit"] == 1
        env.check_response("M-COLLISION-NEXT", expected=expected, response=response)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-COLLISION-CROSS")
async def test_random_cross_way_collision(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    for sample in range(2):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        env.set_context(satp_asid=asid)
        way_a, way_b = rng.sample(range(48), 2)
        tags = _distinct_tags(rng, 3)
        subs = [rng.randrange(0, 8) for _ in range(3)]
        entry_a = _leaf_entry(
            rng, way_a, tags[0], asid, valididx=_single_valididx(subs[0])
        )
        entry_b = _leaf_entry(
            rng, way_b, tags[1], asid, valididx=_single_valididx(subs[1])
        )
        entry_c = _leaf_entry(
            rng, way_b, tags[2], asid, valididx=_single_valididx(subs[2])
        )
        vpn_a = (tags[0] << 3) | subs[0]
        vpn_c = (tags[2] << 3) | subs[2]
        print(
            f"seed={seed} sample={sample} way_a={way_a} way_b={way_b} "
            f"vpn_a={vpn_a:#x} vpn_c={vpn_c:#x}"
        )
        await _write(env, entry_a)
        await _write(env, entry_b)
        port = rng.randrange(2)
        write_c = env.issue_write(entry_c)
        read_a = env.issue_read(port, minimal_read_request(vpn_a))
        await env.accept(read_a, timeout_cycles=1)
        assert write_c.accepted
        response = await env.receive(read_a, timeout_cycles=1)
        expected = _expected(
            env, [entry_a, entry_b], vpn_a, exclude_ways=(way_b,)
        )
        assert expected["hit"] == 1
        env.check_response("M-COLLISION-CROSS", expected=expected, response=response)

        response = await _read(env, rng.randrange(2), vpn_c)
        expected = _expected(env, [entry_a, entry_c], vpn_c)
        assert expected["hit"] == 1
        env.check_response("M-COLLISION-CROSS", expected=expected, response=response)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-SEPARATE")
async def test_random_global_sfence_clear_and_recover(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    for sample in range(2):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        env.set_context(satp_asid=asid)
        ways = rng.sample(range(48), 2)
        tags = _distinct_tags(rng, 2)
        subs = [rng.randrange(0, 8) for _ in range(2)]
        entries = [
            _leaf_entry(
                rng, ways[i], tags[i], asid, valididx=_single_valididx(subs[i])
            )
            for i in range(2)
        ]
        vpns = [(tags[i] << 3) | subs[i] for i in range(2)]
        print(
            f"seed={seed} sample={sample} ways={ways} "
            f"vpns={[hex(v) for v in vpns]}"
        )
        for entry in entries:
            await _write(env, entry)
        pre = await _read(env, rng.randrange(2), vpns[0])
        expected = _expected(env, entries, vpns[0])
        assert expected["hit"] == 1
        assert pre.hit == 1 and pre.ppn == expected["ppn"]

        sfence_handle = env.issue_sfence(_global_sfence())
        await env.accept(sfence_handle, timeout_cycles=1)
        assert sfence_handle.accepted
        for vpn in vpns:
            response = await _read(env, rng.randrange(2), vpn)
            expected = _expected(env, [], vpn)
            assert expected == {"hit": 0, "multi_hit": 0}
            env.check_response("M-CLEAR-MISS", expected=expected, response=response)

        await env.reset()
        env.set_context(satp_asid=asid)
        chosen = rng.randrange(2)
        await _write(env, entries[chosen])
        response = await _read(env, rng.randrange(2), vpns[chosen])
        expected = _expected(env, [entries[chosen]], vpns[chosen])
        assert expected["hit"] == 1
        env.check_response("M-CLEAR-RECOVER", expected=expected, response=response)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-SAME")
async def test_random_same_edge_read_and_sfence(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    for sample in range(2):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        env.set_context(satp_asid=asid)
        tag = rng.randrange(0, 1 << 35)
        sub = rng.randrange(0, 8)
        way = rng.randrange(0, 48)
        entry = _leaf_entry(rng, way, tag, asid, valididx=_single_valididx(sub))
        vpn = (tag << 3) | sub
        print(f"seed={seed} sample={sample} way={way} vpn={vpn:#x}")
        await _write(env, entry)
        pre = await _read(env, rng.randrange(2), vpn)
        expected = _expected(env, [entry], vpn)
        assert expected["hit"] == 1
        assert pre.hit == 1 and pre.ppn == expected["ppn"]

        port = rng.randrange(2)
        sfence_handle = env.issue_sfence(_global_sfence())
        read_handle = env.issue_read(port, minimal_read_request(vpn))
        await env.accept(read_handle, timeout_cycles=1)
        assert sfence_handle.accepted
        response = await env.receive(read_handle, timeout_cycles=1)
        expected = _expected(env, [entry], vpn)
        env.check_response("M-CLEAR-SAME-HIST", expected=expected, response=response)

        response = await _read(env, rng.randrange(2), vpn)
        expected = _expected(env, [], vpn)
        env.check_response("M-CLEAR-SAME-AFTER", expected=expected, response=response)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-WAY-BOUNDARY")
async def test_random_way_addressing_and_touch(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    ways = [0, 47, rng.randrange(0, 48)]
    rng.shuffle(ways)
    seen = set()
    for way in ways:
        if way in seen:
            continue
        seen.add(way)
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        env.set_context(satp_asid=asid)
        tag = rng.randrange(0, 1 << 35)
        sub = rng.randrange(0, 8)
        entry = _leaf_entry(rng, way, tag, asid, valididx=_single_valididx(sub))
        vpn = (tag << 3) | sub
        print(f"seed={seed} way={way} vpn={vpn:#x} asid={asid:#x}")
        await _write(env, entry)
        response = await _read(env, rng.randrange(2), vpn)
        expected = _expected(env, [entry], vpn)
        assert expected["hit"] == 1
        if way == 0:
            env.check_response("M-WAY-0", expected=expected, response=response)
            env.check_response(
                "M-WAY-TOUCH0",
                expected={"touch_valid": 1, "touch_way": 0},
                response=response,
            )
        elif way == 47:
            env.check_response("M-WAY-47", expected=expected, response=response)
            env.check_response(
                "M-WAY-TOUCH47",
                expected={"touch_valid": 1, "touch_way": 47},
                response=response,
            )
        else:
            env.local_check(
                "CK-WAY-RANDOM",
                expected=(1, expected["ppn"], 1, way),
                actual=(
                    response.hit,
                    response.ppn,
                    response.touch_valid,
                    response.touch_way,
                ),
            )

        miss_tag = tag + 1 if tag < (1 << 35) - 1 else tag - 1
        miss_vpn = (miss_tag << 3) | sub
        miss = await _read(env, rng.randrange(2), miss_vpn)
        expected_miss = _expected(env, [entry], miss_vpn)
        assert expected_miss["hit"] == 0
        assert miss.hit == 0 and miss.touch_valid == 0
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-MULTIHIT-DUP")
async def test_random_duplicate_label_multihit(uca_tlbfa_dtlb_store_env, request):
    env = uca_tlbfa_dtlb_store_env
    seed = _seed(request)
    rng = Random(seed)
    for sample in range(2):
        await env.reset()
        asid = rng.randrange(0, 1 << 16)
        env.set_context(satp_asid=asid)
        tag = rng.randrange(0, 1 << 35)
        sub = rng.randrange(0, 8)
        valididx = _single_valididx(sub)
        ways = rng.sample(range(48), 2)
        ppn_a = rng.randrange(1, 1 << 33)
        ppn_b = rng.randrange(1, 1 << 33)
        while ppn_b == ppn_a:
            ppn_b = rng.randrange(1, 1 << 33)
        low_a = tuple(rng.randrange(0, 8) for _ in range(8))
        low_b = tuple(rng.randrange(0, 8) for _ in range(8))
        entry_a = _leaf_entry(
            rng,
            ways[0],
            tag,
            asid,
            valididx=valididx,
            entry_ppn=ppn_a,
            ppn_low=low_a,
        )
        entry_b = _leaf_entry(
            rng,
            ways[1],
            tag,
            asid,
            valididx=valididx,
            entry_ppn=ppn_b,
            ppn_low=low_b,
        )
        vpn = (tag << 3) | sub
        ppn_a_expected = expected_ppn_for_entry(entry_a, vpn)
        ppn_b_expected = expected_ppn_for_entry(entry_b, vpn)
        assert ppn_a_expected != ppn_b_expected
        print(
            f"seed={seed} sample={sample} tag={tag:#x} ways={ways} "
            f"ppn_a={ppn_a_expected:#x} ppn_b={ppn_b_expected:#x}"
        )
        await _write(env, entry_a)
        await _write(env, entry_b)
        entries = [entry_a, entry_b]
        port = rng.randrange(2)
        response = await _read(env, port, vpn)
        expected = _expected(env, entries, vpn)
        assert expected == {"hit": 0, "multi_hit": 1}
        env.check_response(
            "M-MULTIHIT-FLAG", expected={"multi_hit": 1}, response=response
        )
        env.check_response("M-MULTIHIT-HIT0", expected={"hit": 0}, response=response)
        env.check(
            "M-MULTIHIT-NOTRANSL",
            expected=0,
            actual=int(response.ppn in (ppn_a_expected, ppn_b_expected)),
        )
    await _finish_clean(env)
