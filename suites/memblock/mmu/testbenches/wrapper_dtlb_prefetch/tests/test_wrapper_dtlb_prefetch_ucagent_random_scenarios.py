"""Reproducible constrained-random cases for the active TlbStorageWrapper_3 scenarios.

Each case is marked ``@pytest.mark.random`` and drives the real registered DUT
through the transaction environment.  The random generator is seeded from the
task seed reported by the fixture (``toffee_ut_seed``), which the root fixture
also forwards to the native simulator as ``+verilator+seed+<seed>``.  Expected
values always come from the independent reference model in
``ut_project/env/model.py`` (confirmed component_spec rules) or the fixed
cold/reset contract; no DUT internals or actual outputs are used as answers.

The random cases intentionally vary only dimensions that are already confirmed:
identity (ASID/VMID/global, s2xlate 0/1), subpage valididx/ppn_low, page level
and N flag, sfence timing, same-cycle read/write collisions, write history
visibility, read timing/bubbles and reset timing.  Deferred scenarios without an
independent oracle (S-VICTIM/S-FIELDS/S-MULTIHIT/S-PFCLEAR/S-S2X) are not
randomised here.
"""

from random import Random

import pytest

from suites.memblock.mmu.testbenches.wrapper_dtlb_prefetch.env.ucagent import (
    ExpectedPort,
    ReadRequest,
    SfenceRequest,
    TlbReferenceModel,
    WriteEntry,
)


def leaf_entry(
    tag,
    *,
    ppn=0x1000,
    asid=0,
    vmid=0,
    s2xlate=0,
    n=0,
    valididx=(1,) * 8,
    ppn_low=(0,) * 8,
    perm_g=0,
):
    return WriteEntry(
        s2xlate=s2xlate,
        s1_tag=tag,
        s1_asid=asid,
        s1_vmid=vmid,
        s1_n=n,
        s1_level=0,
        s1_v=1,
        s1_ppn=ppn,
        s1_ppn_low=tuple(ppn_low),
        s1_valididx=tuple(valididx),
        s1_pteidx=(0,) * 8,
        s1_perm_g=perm_g,
        s1_perm_r=1,
        s1_perm_a=1,
        s1_perm_x=1,
    )


def large_entry(tag, level, *, ppn=0x1000, asid=0, vmid=0, s2xlate=0):
    return WriteEntry(
        s2xlate=s2xlate,
        s1_tag=tag,
        s1_asid=asid,
        s1_vmid=vmid,
        s1_n=0,
        s1_level=level,
        s1_v=1,
        s1_ppn=ppn,
        s1_ppn_low=(0,) * 8,
        s1_valididx=(1,) * 8,
        s1_pteidx=(0,) * 8,
        s1_perm_r=1,
        s1_perm_a=1,
        s1_perm_x=1,
    )


def random_ppn_low(rng):
    return tuple(rng.randrange(8) for _ in range(8))


def random_ppn(rng):
    return rng.randrange(1 << 33)


def distinct_tags(rng, count):
    tags = []
    while len(tags) < count:
        tag = rng.randrange(1 << 35)
        if tag not in tags:
            tags.append(tag)
    return tags


def distinct_vpns(rng, count):
    vpns = []
    while len(vpns) < count:
        vpn = rng.randrange(1 << 38)
        if vpn not in vpns:
            vpns.append(vpn)
    return vpns


def task_seed(request):
    return request.config.getoption("toffee_ut_seed")


async def finish_clean(env):
    summary = await env.finish()
    assert summary["outstanding"] == 0
    assert summary["cycles"] == summary["responses"]


@pytest.mark.random
@pytest.mark.scenario("S-COLD")
@pytest.mark.asyncio
async def test_random_cold_start_queries(uca_wrapper_dtlb_prefetch_env, request):
    """Random VPNs, single/three-way concurrent queries and bubbles on an empty table."""
    env = uca_wrapper_dtlb_prefetch_env
    seed = task_seed(request)
    rng = Random(seed)
    print(f"S-COLD random seed={seed}")
    await env.reset()
    for step in range(12):
        mode = rng.choice(("single", "concurrent", "bubble"))
        if mode == "bubble":
            response = await env.cycle()
            print(
                f"S-COLD step={step} bubble observed hit="
                f"{[response.ports[p].hit for p in range(3)]}"
            )
            continue
        if mode == "single":
            port = rng.randrange(3)
            vpn = rng.randrange(1 << 38)
            await env.cycle(
                reads={port: ReadRequest(vpn=vpn)},
                expected={port: ExpectedPort(hit=0)},
                matrix_prefix=f"M-COLD-P{port}",
            )
        else:
            vpns = distinct_vpns(rng, 3)
            await env.cycle(
                reads={port: ReadRequest(vpn=vpns[port]) for port in range(3)},
                expected={port: ExpectedPort(hit=0) for port in range(3)},
                matrix_prefix="M-COLD-CONCURRENT",
            )
    await finish_clean(env)


@pytest.mark.random
@pytest.mark.scenario("S-SECTOR")
@pytest.mark.asyncio
async def test_random_sector_subpages(uca_wrapper_dtlb_prefetch_env, request):
    """Random leaf tag/valididx/ppn_low across all 8 subpages, port rotation and concurrency."""
    env = uca_wrapper_dtlb_prefetch_env
    seed = task_seed(request)
    rng = Random(seed)
    model = TlbReferenceModel()
    print(f"S-SECTOR random seed={seed}")

    await env.reset()
    model.reset()
    asid = rng.randrange(1 << 16)
    env.set_context(satp_asid=asid)
    model.set_context(satp_asid=asid)
    tag = rng.randrange(1 << 35)
    valididx = tuple(rng.randrange(2) for _ in range(8))
    if not any(valididx):
        valididx = (1,) + valididx[1:]
    ppn_low = random_ppn_low(rng)
    ppn = random_ppn(rng)
    print(
        f"S-SECTOR asid={asid:#x} tag={tag:#x} valididx={valididx} "
        f"ppn_low={ppn_low} ppn={ppn:#x}"
    )
    entry = leaf_entry(
        tag, ppn=ppn, asid=asid, valididx=valididx, ppn_low=ppn_low
    )
    await env.cycle(write=entry)
    model.write(entry)
    await env.cycle()

    for subpage in range(8):
        port = rng.randrange(3)
        vpn = (tag << 3) | subpage
        await env.cycle(
            reads={port: ReadRequest(vpn=vpn)},
            expected={port: model.expected_read(vpn)},
            matrix_prefix="M-SECTOR-8SUB",
        )
    wrong_tag = (tag + 1) & ((1 << 35) - 1)
    wrong_vpn = (wrong_tag << 3) | rng.randrange(8)
    port = rng.randrange(3)
    await env.cycle(
        reads={port: ReadRequest(vpn=wrong_vpn)},
        expected={port: model.expected_read(wrong_vpn)},
        matrix_prefix="M-SECTOR-8SUB",
    )

    hit_sub = next(i for i, bit in enumerate(valididx) if bit)
    hit_vpn = (tag << 3) | hit_sub
    for port in range(3):
        await env.cycle(
            reads={port: ReadRequest(vpn=hit_vpn)},
            expected={port: model.expected_read(hit_vpn)},
            matrix_prefix="M-SECTOR-PORT-ROTATE",
        )

    subs = rng.sample(range(8), 3)
    same_reqs = {port: ReadRequest(vpn=(tag << 3) | subs[port]) for port in range(3)}
    await env.cycle(
        reads=same_reqs,
        expected={port: model.expected_read(req.vpn) for port, req in same_reqs.items()},
        matrix_prefix="M-SECTOR-SAME-PAGE",
    )

    tag_b = rng.randrange(1 << 35)
    while tag_b == tag:
        tag_b = rng.randrange(1 << 35)
    entry_b = leaf_entry(
        tag_b,
        ppn=random_ppn(rng),
        asid=asid,
        valididx=(1,) * 8,
        ppn_low=random_ppn_low(rng),
    )
    await env.cycle(write=entry_b)
    model.write(entry_b)
    await env.cycle()
    diff_reqs = {
        0: ReadRequest(vpn=(tag << 3) | rng.randrange(8)),
        1: ReadRequest(vpn=(tag_b << 3) | rng.randrange(8)),
        2: ReadRequest(vpn=(tag << 3) | rng.randrange(8)),
    }
    await env.cycle(
        reads=diff_reqs,
        expected={port: model.expected_read(req.vpn) for port, req in diff_reqs.items()},
        matrix_prefix="M-SECTOR-DIFF-PAGE",
    )
    await finish_clean(env)


@pytest.mark.random
@pytest.mark.scenario("S-ID")
@pytest.mark.asyncio
async def test_random_identity_matching(uca_wrapper_dtlb_prefetch_env, request):
    """Random global/non-global entries with random ASID/VMID and single-field mutations."""
    env = uca_wrapper_dtlb_prefetch_env
    seed = task_seed(request)
    rng = Random(seed)
    model = TlbReferenceModel()
    print(f"S-ID random seed={seed}")

    for s2xlate in rng.sample((0, 1), 2):
        await env.reset()
        model.reset()
        global_flag = rng.randrange(2)
        asid = rng.randrange(1 << 16)
        vmid = rng.randrange(1 << 14)
        tag = rng.randrange(1 << 35)
        ppn = random_ppn(rng)
        ppn_low = random_ppn_low(rng)
        context = {"satp_asid": asid, "vsatp_asid": asid}
        if s2xlate:
            context["hgatp_vmid"] = vmid
        env.set_context(**context)
        model.set_context(**context)
        entry = leaf_entry(
            tag,
            ppn=ppn,
            asid=asid,
            vmid=vmid if s2xlate else 0,
            s2xlate=s2xlate,
            valididx=(1,) * 8,
            ppn_low=ppn_low,
            perm_g=global_flag,
        )
        print(
            f"S-ID s2xlate={s2xlate} global={global_flag} asid={asid:#x} "
            f"vmid={vmid:#x} tag={tag:#x} ppn={ppn:#x}"
        )
        await env.cycle(write=entry)
        model.write(entry)
        await env.cycle()
        vpn = (tag << 3) | rng.randrange(8)
        port = rng.randrange(3)
        initial_id = (
            "M-ID-GLOBAL-ASID-EXEMPT" if global_flag else "M-ID-NONGLOBAL-ASID-RESTORE"
        )
        await env.cycle(
            reads={port: ReadRequest(vpn=vpn, s2xlate=s2xlate)},
            expected={port: model.expected_read(vpn, s2xlate)},
            matrix_prefix=initial_id,
        )
        if s2xlate == 0:
            new_asid = (asid + 1 + rng.randrange(0xFFFF)) & 0xFFFF
            env.set_context(satp_asid=new_asid, vsatp_asid=new_asid)
            model.set_context(satp_asid=new_asid, vsatp_asid=new_asid)
            port = rng.randrange(3)
            mutate_id = (
                "M-ID-GLOBAL-ASID-EXEMPT" if global_flag else "M-ID-NONGLOBAL-ASID-MISS"
            )
            await env.cycle(
                reads={port: ReadRequest(vpn=vpn, s2xlate=0)},
                expected={port: model.expected_read(vpn, 0)},
                matrix_prefix=mutate_id,
            )
            env.set_context(satp_asid=asid, vsatp_asid=asid)
            model.set_context(satp_asid=asid, vsatp_asid=asid)
            port = rng.randrange(3)
            restore_id = (
                "M-ID-GLOBAL-ASID-EXEMPT" if global_flag else "M-ID-NONGLOBAL-ASID-RESTORE"
            )
            await env.cycle(
                reads={port: ReadRequest(vpn=vpn, s2xlate=0)},
                expected={port: model.expected_read(vpn, 0)},
                matrix_prefix=restore_id,
            )
        else:
            new_vmid = (vmid + 1 + rng.randrange(0x3FFF)) & 0x3FFF
            env.set_context(hgatp_vmid=new_vmid)
            model.set_context(hgatp_vmid=new_vmid)
            port = rng.randrange(3)
            mutate_id = (
                "M-ID-GLOBAL-VMID-MISS" if global_flag else "M-ID-NONGLOBAL-VMID-MISS"
            )
            await env.cycle(
                reads={port: ReadRequest(vpn=vpn, s2xlate=1)},
                expected={port: model.expected_read(vpn, 1)},
                matrix_prefix=mutate_id,
            )
            env.set_context(hgatp_vmid=vmid)
            model.set_context(hgatp_vmid=vmid)
            port = rng.randrange(3)
            await env.cycle(
                reads={port: ReadRequest(vpn=vpn, s2xlate=1)},
                expected={port: model.expected_read(vpn, 1)},
                matrix_prefix="M-ID-VMID-RESTORE",
            )
    await finish_clean(env)


@pytest.mark.random
@pytest.mark.scenario("S-PAGE")
@pytest.mark.asyncio
async def test_random_page_levels_and_n(uca_wrapper_dtlb_prefetch_env, request):
    """Random large-page levels, N=0/1 leaf entries and boundary/adjacent queries."""
    env = uca_wrapper_dtlb_prefetch_env
    seed = task_seed(request)
    rng = Random(seed)
    model = TlbReferenceModel()
    print(f"S-PAGE random seed={seed}")

    cases = [(1, 0), (2, 0), (3, 0), (0, 0), (0, 1)]
    rng.shuffle(cases)
    for level, n_flag in cases:
        await env.reset()
        model.reset()
        if level == 0:
            tag = rng.randrange(1 << 35)
            ppn = random_ppn(rng)
            valididx = tuple(rng.randrange(2) for _ in range(8))
            if not any(valididx):
                valididx = (1,) * 8
            ppn_low = random_ppn_low(rng)
            entry = leaf_entry(
                tag, ppn=ppn, n=n_flag, valididx=valididx, ppn_low=ppn_low
            )
            hit_sub = next(i for i, bit in enumerate(valididx) if bit)
            if n_flag == 0:
                hit_vpn = (tag << 3) | hit_sub
            else:
                base = (tag & ~1) << 3
                hit_vpn = base | (rng.randrange(2) << 3) | hit_sub
            print(
                f"S-PAGE level=0 n={n_flag} tag={tag:#x} ppn={ppn:#x} "
                f"valididx={valididx} ppn_low={ppn_low} vpn={hit_vpn:#x}"
            )
            await env.cycle(write=entry)
            model.write(entry)
            await env.cycle()
            if n_flag == 0:
                port = rng.randrange(3)
                await env.cycle(
                    reads={port: ReadRequest(vpn=hit_vpn)},
                    expected={port: model.expected_read(hit_vpn)},
                    matrix_prefix="M-PAGE-L0",
                )
                port = rng.randrange(3)
                await env.cycle(
                    reads={port: ReadRequest(vpn=hit_vpn)},
                    expected={port: model.expected_read(hit_vpn)},
                    matrix_prefix="M-PAGE-N0",
                )
                wrong_tag = (tag + 1 + rng.randrange(1 << 20)) & ((1 << 35) - 1)
                miss_vpn = (wrong_tag << 3) | hit_sub
            else:
                port = rng.randrange(3)
                await env.cycle(
                    reads={port: ReadRequest(vpn=hit_vpn)},
                    expected={port: model.expected_read(hit_vpn)},
                    matrix_prefix="M-PAGE-N1",
                )
                alt_vpn = hit_vpn ^ (1 << 3)
                port = rng.randrange(3)
                await env.cycle(
                    reads={port: ReadRequest(vpn=alt_vpn)},
                    expected={port: model.expected_read(alt_vpn)},
                    matrix_prefix="M-PAGE-N1",
                )
                miss_vpn = hit_vpn ^ (1 << rng.randrange(4, 9))
            port = rng.randrange(3)
            await env.cycle(
                reads={port: ReadRequest(vpn=miss_vpn)},
                expected={port: model.expected_read(miss_vpn)},
                matrix_prefix="M-PAGE-BOUNDARY-MISS",
            )
        else:
            low_bits = {1: 6, 2: 15, 3: 24}[level]
            pages = 1 << (38 - 9 * level)
            page_index = rng.randrange(pages - 1)
            tag = page_index << low_bits
            base = page_index << (9 * level)
            size = 1 << (9 * level)
            ppn = random_ppn(rng)
            entry = large_entry(tag, level, ppn=ppn)
            print(
                f"S-PAGE level={level} tag={tag:#x} base={base:#x} "
                f"size={size:#x} ppn={ppn:#x}"
            )
            await env.cycle(write=entry)
            model.write(entry)
            await env.cycle()
            hit_vpn = base + rng.randrange(size)
            port = rng.randrange(3)
            await env.cycle(
                reads={port: ReadRequest(vpn=hit_vpn)},
                expected={port: model.expected_read(hit_vpn)},
                matrix_prefix=f"M-PAGE-L{level}",
            )
            last_vpn = base + size - 1
            port = rng.randrange(3)
            await env.cycle(
                reads={port: ReadRequest(vpn=last_vpn)},
                expected={port: model.expected_read(last_vpn)},
                matrix_prefix="M-PAGE-LAST-ADJACENT",
            )
            adj_vpn = base + size + rng.randrange(size)
            port = rng.randrange(3)
            await env.cycle(
                reads={port: ReadRequest(vpn=adj_vpn)},
                expected={port: model.expected_read(adj_vpn)},
                matrix_prefix="M-PAGE-BOUNDARY-MISS",
            )
    await finish_clean(env)


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR")
@pytest.mark.asyncio
async def test_random_sfence_clear_recover(uca_wrapper_dtlb_prefetch_env, request):
    """Random entries, ports and sfence timing (separate/same cycle) plus rewrite recovery."""
    env = uca_wrapper_dtlb_prefetch_env
    seed = task_seed(request)
    rng = Random(seed)
    model = TlbReferenceModel()
    print(f"S-CLEAR random seed={seed}")

    for trial in range(2):
        await env.reset()
        model.reset()
        asid = rng.randrange(1 << 16)
        env.set_context(satp_asid=asid)
        model.set_context(satp_asid=asid)
        tag = rng.randrange(1 << 35)
        entry = leaf_entry(
            tag,
            ppn=random_ppn(rng),
            asid=asid,
            valididx=(1,) * 8,
            ppn_low=random_ppn_low(rng),
        )
        await env.cycle(write=entry)
        model.write(entry)
        for _ in range(rng.randrange(3)):
            await env.cycle()
        vpn = (tag << 3) | rng.randrange(8)
        port = rng.randrange(3)
        print(
            f"S-CLEAR trial={trial} asid={asid:#x} tag={tag:#x} vpn={vpn:#x}"
        )
        await env.cycle(
            reads={port: ReadRequest(vpn=vpn)},
            expected={port: model.expected_read(vpn)},
            matrix_prefix="M-CLEAR-BEFORE",
        )
        if rng.randrange(2):
            port = rng.randrange(3)
            await env.cycle(
                reads={port: ReadRequest(vpn=vpn)},
                sfence=SfenceRequest.plain_global(),
                expected={port: model.expected_read(vpn)},
                matrix_prefix="M-CLEAR-SAME-CYCLE",
            )
            model.clear_entries()
        else:
            await env.cycle(sfence=SfenceRequest.plain_global())
            model.clear_entries()
            for _ in range(rng.randrange(2)):
                await env.cycle()
        port = rng.randrange(3)
        await env.cycle(
            reads={port: ReadRequest(vpn=vpn)},
            expected={port: model.expected_read(vpn)},
            matrix_prefix="M-CLEAR-AFTER-MISS",
        )

        await env.reset()
        model.reset()
        env.set_context(satp_asid=asid)
        model.set_context(satp_asid=asid)
        new_tag = rng.randrange(1 << 35)
        new_entry = leaf_entry(
            new_tag,
            ppn=random_ppn(rng),
            asid=asid,
            valididx=(1,) * 8,
            ppn_low=random_ppn_low(rng),
        )
        await env.cycle(write=new_entry)
        model.write(new_entry)
        await env.cycle()
        new_vpn = (new_tag << 3) | rng.randrange(8)
        port = rng.randrange(3)
        await env.cycle(
            reads={port: ReadRequest(vpn=new_vpn)},
            expected={port: model.expected_read(new_vpn)},
            matrix_prefix="M-CLEAR-RECOVER",
        )
    await finish_clean(env)


@pytest.mark.random
@pytest.mark.scenario("S-COLLISION")
@pytest.mark.asyncio
async def test_random_same_cycle_collision(uca_wrapper_dtlb_prefetch_env, request):
    """Random same-way, other-way and cross-port same-cycle read/write collisions."""
    env = uca_wrapper_dtlb_prefetch_env
    seed = task_seed(request)
    rng = Random(seed)
    model = TlbReferenceModel()
    print(f"S-COLLISION random seed={seed}")

    for trial in range(2):
        await env.reset()
        model.reset()
        tag = rng.randrange(1 << 35)
        vpn = (tag << 3) | rng.randrange(8)
        port = rng.randrange(3)
        entry_a = leaf_entry(
            tag, ppn=random_ppn(rng), valididx=(1,) * 8, ppn_low=random_ppn_low(rng)
        )
        entry_b = leaf_entry(
            tag, ppn=random_ppn(rng), valididx=(1,) * 8, ppn_low=random_ppn_low(rng)
        )
        print(
            f"S-COLLISION trial={trial} same-way tag={tag:#x} vpn={vpn:#x} port={port}"
        )
        await env.cycle(write=entry_a)
        model.write(entry_a)
        response = await env.cycle(
            reads={port: ReadRequest(vpn=vpn)},
            write=entry_b,
            expected={port: ExpectedPort(hit=0)},
            matrix_prefix="M-COLLISION-OLD-EXCLUDED",
        )
        env.check(
            "M-COLLISION-NO-BYPASS",
            expected={"hit": 0},
            actual={"hit": response.ports[port].hit},
        )
        model.write_same_way(entry_b)
        port = rng.randrange(3)
        await env.cycle(
            reads={port: ReadRequest(vpn=vpn)},
            expected={port: model.expected_read(vpn)},
            matrix_prefix="M-COLLISION-NEXT-READ",
        )

        await env.reset()
        model.reset()
        tags = distinct_tags(rng, 2)
        vpn_a = (tags[0] << 3) | rng.randrange(8)
        entry_a = leaf_entry(
            tags[0],
            ppn=random_ppn(rng),
            valididx=(1,) * 8,
            ppn_low=random_ppn_low(rng),
        )
        entry_c = leaf_entry(
            tags[1],
            ppn=random_ppn(rng),
            valididx=(1,) * 8,
            ppn_low=random_ppn_low(rng),
        )
        await env.cycle(write=entry_a)
        model.write(entry_a)
        await env.cycle()
        await env.cycle(
            reads={port: ReadRequest(vpn=vpn_a) for port in range(3)},
            write=entry_c,
            expected={port: model.expected_read(vpn_a) for port in range(3)},
            matrix_prefix="M-COLLISION-OTHER-WAY",
        )
        model.write(entry_c)
        await env.cycle()
        vpn_c = (tags[1] << 3) | rng.randrange(8)
        port = rng.randrange(3)
        await env.cycle(
            reads={port: ReadRequest(vpn=vpn_c)},
            expected={port: model.expected_read(vpn_c)},
            matrix_prefix="M-COLLISION-OTHER-WAY",
        )

        await env.reset()
        model.reset()
        tags = distinct_tags(rng, 4)
        entry_a = leaf_entry(
            tags[0],
            ppn=random_ppn(rng),
            valididx=(1,) * 8,
            ppn_low=random_ppn_low(rng),
        )
        entry_c = leaf_entry(
            tags[1],
            ppn=random_ppn(rng),
            valididx=(1,) * 8,
            ppn_low=random_ppn_low(rng),
        )
        entry_d = leaf_entry(
            tags[3],
            ppn=random_ppn(rng),
            valididx=(1,) * 8,
            ppn_low=random_ppn_low(rng),
        )
        await env.cycle(write=entry_a)
        model.write(entry_a)
        await env.cycle()
        await env.cycle(write=entry_c)
        model.write(entry_c)
        await env.cycle()
        vpn_a = (tags[0] << 3) | rng.randrange(8)
        vpn_c = (tags[1] << 3) | rng.randrange(8)
        miss_vpn = (tags[2] << 3) | rng.randrange(8)
        ports = list(range(3))
        rng.shuffle(ports)
        reqs = {
            ports[0]: ReadRequest(vpn=vpn_a),
            ports[1]: ReadRequest(vpn=vpn_c),
            ports[2]: ReadRequest(vpn=miss_vpn),
        }
        await env.cycle(
            reads=reqs,
            write=entry_d,
            expected={port: model.expected_read(req.vpn) for port, req in reqs.items()},
            matrix_prefix="M-COLLISION-CROSS-PORT",
        )
        model.write(entry_d)
    await finish_clean(env)


@pytest.mark.random
@pytest.mark.scenario("S-REPLACE")
@pytest.mark.asyncio
async def test_random_write_history_visibility(uca_wrapper_dtlb_prefetch_env, request):
    """Random spaced/continuous/full-table write histories with last-write visibility."""
    env = uca_wrapper_dtlb_prefetch_env
    seed = task_seed(request)
    rng = Random(seed)
    model = TlbReferenceModel()
    print(f"S-REPLACE random seed={seed}")

    await env.reset()
    model.reset()
    tag = rng.randrange(1 << 35)
    entry = leaf_entry(
        tag, ppn=random_ppn(rng), valididx=(1,) * 8, ppn_low=random_ppn_low(rng)
    )
    await env.cycle(write=entry)
    model.write(entry)
    for _ in range(rng.randrange(1, 4)):
        await env.cycle()
    vpn = (tag << 3) | rng.randrange(8)
    port = rng.randrange(3)
    print(f"S-REPLACE spaced tag={tag:#x} vpn={vpn:#x}")
    await env.cycle(
        reads={port: ReadRequest(vpn=vpn)},
        expected={port: model.expected_read(vpn)},
        matrix_prefix="M-REPLACE-INTERVAL",
    )

    await env.reset()
    model.reset()
    tags = distinct_tags(rng, 2)
    entry_k1 = leaf_entry(
        tags[0], ppn=random_ppn(rng), valididx=(1,) * 8, ppn_low=random_ppn_low(rng)
    )
    entry_k2 = leaf_entry(
        tags[1], ppn=random_ppn(rng), valididx=(1,) * 8, ppn_low=random_ppn_low(rng)
    )
    await env.cycle(write=entry_k1)
    model.write(entry_k1)
    await env.cycle(write=entry_k2)
    model.write(entry_k2)
    await env.cycle()
    await env.cycle()
    vpn_k1 = (tags[0] << 3) | rng.randrange(8)
    vpn_k2 = (tags[1] << 3) | rng.randrange(8)
    port = rng.randrange(3)
    old_response = await env.cycle(reads={port: ReadRequest(vpn=vpn_k1)})
    print(
        "S-REPLACE continuous old-key observation: "
        f"hit={old_response.ports[port].hit} ppn_0={old_response.ports[port].ppn_0:#x}"
    )
    port = rng.randrange(3)
    await env.cycle(
        reads={port: ReadRequest(vpn=vpn_k2)},
        expected={port: model.expected_read(vpn_k2)},
        matrix_prefix="M-REPLACE-CONTINUOUS",
    )

    await env.reset()
    model.reset()
    count = 48 + rng.randrange(1, 13)
    used_tags = set()
    last_tag = None
    print(f"S-REPLACE full-table write count={count}")
    for _ in range(count):
        while True:
            key_tag = rng.randrange(1 << 35)
            if key_tag not in used_tags:
                used_tags.add(key_tag)
                break
        key_entry = leaf_entry(
            key_tag,
            ppn=random_ppn(rng),
            valididx=(1,) * 8,
            ppn_low=random_ppn_low(rng),
        )
        await env.cycle(write=key_entry)
        model.write(key_entry)
        last_tag = key_tag
    await env.cycle()
    await env.cycle()
    vpn_last = (last_tag << 3) | rng.randrange(8)
    port = rng.randrange(3)
    await env.cycle(
        reads={port: ReadRequest(vpn=vpn_last)},
        expected={port: model.expected_read(vpn_last)},
        matrix_prefix="M-REPLACE-FULL",
    )
    await finish_clean(env)


@pytest.mark.random
@pytest.mark.scenario("S-IFACE")
@pytest.mark.asyncio
async def test_random_read_interface_sequences(uca_wrapper_dtlb_prefetch_env, request):
    """Random single/consecutive/bubble request sequences across all read ports."""
    env = uca_wrapper_dtlb_prefetch_env
    seed = task_seed(request)
    rng = Random(seed)
    model = TlbReferenceModel()
    print(f"S-IFACE random seed={seed}")

    await env.reset()
    model.reset()
    tags = distinct_tags(rng, 2)
    entries = [
        leaf_entry(
            tag, ppn=random_ppn(rng), valididx=(1,) * 8, ppn_low=random_ppn_low(rng)
        )
        for tag in tags
    ]
    for entry in entries:
        await env.cycle(write=entry)
        model.write(entry)
        await env.cycle()
    pool = [(tag << 3) | rng.randrange(8) for tag in tags]
    miss_tag = rng.randrange(1 << 35)
    while miss_tag in tags:
        miss_tag = rng.randrange(1 << 35)
    pool.append((miss_tag << 3) | rng.randrange(8))

    output_names = set(env.ports.outputs.keys())
    has_resp_valid_port = any(
        "resp" in name
        and ("valid" in name or "ready" in name or "backpressure" in name)
        for name in output_names
    )
    env.check(
        "M-IFACE-NO-RESP-VALID",
        expected={"resp_valid_port_present": False},
        actual={"resp_valid_port_present": has_resp_valid_port},
    )

    prev_active = False
    prev_was_bubble = False
    for step in range(16):
        if rng.randrange(4) == 0:
            response = await env.cycle()
            print(
                f"S-IFACE step={step} bubble observed hit="
                f"{[response.ports[p].hit for p in range(3)]}"
            )
            prev_active = False
            prev_was_bubble = True
            continue
        ports = rng.sample((0, 1, 2), rng.randrange(1, 4))
        reqs = {port: ReadRequest(vpn=rng.choice(pool)) for port in ports}
        if prev_was_bubble:
            matrix_id = "M-IFACE-BUBBLE"
        elif prev_active:
            matrix_id = "M-IFACE-CONSECUTIVE"
        else:
            matrix_id = "M-IFACE-ONE-CYCLE"
        await env.cycle(
            reads=reqs,
            expected={port: model.expected_read(req.vpn) for port, req in reqs.items()},
            matrix_prefix=matrix_id,
        )
        prev_active = True
        prev_was_bubble = False
    await finish_clean(env)


@pytest.mark.random
@pytest.mark.scenario("S-RESET")
@pytest.mark.asyncio
async def test_random_async_reset_sequences(uca_wrapper_dtlb_prefetch_env, request):
    """Random entries, reset timing and reset-during-request plus rewrite recovery."""
    env = uca_wrapper_dtlb_prefetch_env
    seed = task_seed(request)
    rng = Random(seed)
    model = TlbReferenceModel()
    print(f"S-RESET random seed={seed}")

    for trial in range(2):
        await env.reset()
        model.reset()
        tag = rng.randrange(1 << 35)
        vpn = (tag << 3) | rng.randrange(8)
        entry = leaf_entry(
            tag, ppn=random_ppn(rng), valididx=(1,) * 8, ppn_low=random_ppn_low(rng)
        )
        await env.cycle(write=entry)
        model.write(entry)
        await env.cycle()
        port = rng.randrange(3)
        pre = await env.cycle(reads={port: ReadRequest(vpn=vpn)})
        assert pre.ports[port].hit == 1
        for _ in range(rng.randrange(3)):
            await env.cycle()
        print(f"S-RESET trial={trial} tag={tag:#x} vpn={vpn:#x} port={port}")

        await env.reset()
        model.reset()
        port = rng.randrange(3)
        await env.cycle(
            reads={port: ReadRequest(vpn=vpn)},
            expected={port: model.expected_read(vpn)},
            matrix_prefix="M-RESET-CLEAR",
        )
        miss_tag = rng.randrange(1 << 35)
        while miss_tag == tag:
            miss_tag = rng.randrange(1 << 35)
        miss_vpn = (miss_tag << 3) | rng.randrange(8)
        port = rng.randrange(3)
        response = await env.cycle(reads={port: ReadRequest(vpn=miss_vpn)})
        env.check(
            "M-RESET-PAYLOAD-IGNORE",
            expected={"hit": 0},
            actual={"hit": response.ports[port].hit},
        )

        await env.cycle(write=entry)
        model.write(entry)
        await env.cycle()
        port = rng.randrange(3)
        accepted = await env.issue(reads={port: ReadRequest(vpn=vpn)}, reset=1)
        await env.response(accepted, decode=False)
        model.reset()
        await env.cycle(reset=0, decode=False)
        port = rng.randrange(3)
        post = await env.cycle(reads={port: ReadRequest(vpn=vpn)})
        env.check(
            "M-RESET-NO-CONSUME",
            expected={"accepted_during_reset": False, "post_reset_hit": 0},
            actual={
                "accepted_during_reset": accepted.accepted,
                "post_reset_hit": post.ports[port].hit,
            },
        )

        new_tag = rng.randrange(1 << 35)
        while new_tag == tag:
            new_tag = rng.randrange(1 << 35)
        new_entry = leaf_entry(
            new_tag,
            ppn=random_ppn(rng),
            valididx=(1,) * 8,
            ppn_low=random_ppn_low(rng),
        )
        await env.cycle(write=new_entry)
        model.write(new_entry)
        await env.cycle()
        new_vpn = (new_tag << 3) | rng.randrange(8)
        port = rng.randrange(3)
        await env.cycle(
            reads={port: ReadRequest(vpn=new_vpn)},
            expected={port: model.expected_read(new_vpn)},
            matrix_prefix="M-RESET-REWRITE",
        )
    await finish_clean(env)
