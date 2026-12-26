"""Executable scenario cases for all active TlbStorageWrapper_3 scenarios.

Each case drives legal inputs through the real DUT environment, compares the
next-cycle response against the independent reference model from
``ut_project/env/model.py`` (derived from the confirmed component spec), and
closes its accepted-cycle obligation via ``finish``.  ``S-COLD`` and
``S-SECTOR`` keep their original ``test_basic_api.py`` implementations; the
additional cases here complete the remaining planned matrix cells and coverage
for those two scenarios.
"""

import pytest

from suites.memblock.mmu.testbenches.wrapper_dtlb_prefetch.env.ucagent import (
    ExpectedPort,
    ReadRequest,
    SfenceRequest,
    SPEC_INPUT_PORTS,
    TlbReferenceModel,
    WriteEntry,
    minimal_leaf_write,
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
    pteidx=(0,) * 8,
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
        s1_pteidx=tuple(pteidx),
        s1_perm_g=perm_g,
        s1_perm_r=1,
        s1_perm_a=1,
        s1_perm_x=1,
    )


def large_entry(
    tag,
    level,
    *,
    ppn=0x1000,
    asid=0,
    vmid=0,
    s2xlate=0,
    perm_g=0,
):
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
        s1_perm_g=perm_g,
        s1_perm_r=1,
        s1_perm_a=1,
        s1_perm_x=1,
    )


def configure(env, model, **kwargs):
    env.set_context(**kwargs)
    model.set_context(**kwargs)


async def write_entry(env, model, entry, *, idle=0, same_way=False):
    await env.cycle(write=entry)
    if same_way:
        model.write_same_way(entry)
    else:
        model.write(entry)
    for _ in range(idle):
        await env.cycle()


async def read_checked(env, model, port, vpn, matrix_id, *, s2xlate=0, expected=None):
    if expected is None:
        expected = model.expected_read(vpn, s2xlate)
    return await env.cycle(
        reads={port: ReadRequest(vpn=vpn, s2xlate=s2xlate)},
        expected={port: expected},
        matrix_prefix=matrix_id,
    )


async def finish_clean(env):
    summary = await env.finish()
    assert summary["outstanding"] == 0
    assert summary["cycles"] == summary["responses"]


@pytest.mark.scenario("S-ID")
@pytest.mark.asyncio
async def test_scenario_template_id_match(uca_wrapper_dtlb_prefetch_env):
    """S-ID: identity matching across global/non-global and ASID/VMID."""
    env = uca_wrapper_dtlb_prefetch_env
    model = TlbReferenceModel()

    await env.reset()
    model.reset()
    configure(env, model, satp_asid=5, vsatp_asid=5)
    tag = 0x2468
    entry = leaf_entry(
        tag,
        ppn=0x1000,
        asid=5,
        valididx=(0, 0, 1, 0, 0, 0, 0, 0),
        ppn_low=(0, 0, 5, 0, 0, 0, 0, 0),
    )
    await write_entry(env, model, entry, idle=1)
    vpn = (tag << 3) | 2
    await read_checked(env, model, 0, vpn, "M-ID-NONGLOBAL-ASID-RESTORE")
    env.coverage.sample_identity(0, 0, 0, 1, 0, 0)
    configure(env, model, satp_asid=6)
    await read_checked(env, model, 1, vpn, "M-ID-NONGLOBAL-ASID-MISS")
    env.coverage.sample_identity(1, 0, 0, 0, 0, 1)
    configure(env, model, satp_asid=5)
    await read_checked(env, model, 2, vpn, "M-ID-NONGLOBAL-ASID-RESTORE")
    env.coverage.sample_identity(2, 0, 0, 1, 0, 0)

    await env.reset()
    model.reset()
    configure(env, model, satp_asid=5, vsatp_asid=5)
    tag_g = 0x2469
    entry_g = leaf_entry(
        tag_g,
        ppn=0x1200,
        asid=5,
        perm_g=1,
        valididx=(0, 0, 1, 0, 0, 0, 0, 0),
        ppn_low=(0, 0, 6, 0, 0, 0, 0, 0),
    )
    await write_entry(env, model, entry_g, idle=1)
    vpn_g = (tag_g << 3) | 2
    await read_checked(env, model, 0, vpn_g, "M-ID-GLOBAL-ASID-EXEMPT")
    configure(env, model, satp_asid=9)
    await read_checked(env, model, 1, vpn_g, "M-ID-GLOBAL-ASID-EXEMPT")
    env.coverage.sample_identity(1, 1, 0, 1, 0, 4)

    await env.reset()
    model.reset()
    configure(env, model, satp_asid=7, vsatp_asid=7, hgatp_vmid=0x12)
    tag_v = 0x2470
    entry_v = leaf_entry(
        tag_v,
        ppn=0x1400,
        asid=7,
        vmid=0x12,
        s2xlate=1,
        valididx=(0, 0, 1, 0, 0, 0, 0, 0),
        ppn_low=(0, 0, 7, 0, 0, 0, 0, 0),
    )
    await write_entry(env, model, entry_v, idle=1)
    vpn_v = (tag_v << 3) | 2
    await read_checked(env, model, 0, vpn_v, "M-ID-VMID-RESTORE", s2xlate=1)
    env.coverage.sample_identity(0, 0, 1, 1, 1, 2)
    configure(env, model, hgatp_vmid=0x13)
    await read_checked(env, model, 1, vpn_v, "M-ID-NONGLOBAL-VMID-MISS", s2xlate=1)
    env.coverage.sample_identity(1, 0, 1, 0, 1, 3)
    configure(env, model, hgatp_vmid=0x12)
    await read_checked(env, model, 2, vpn_v, "M-ID-VMID-RESTORE", s2xlate=1)
    env.coverage.sample_identity(2, 0, 1, 1, 1, 2)

    await env.reset()
    model.reset()
    configure(env, model, satp_asid=7, vsatp_asid=7, hgatp_vmid=0x12)
    tag_gv = 0x2471
    entry_gv = leaf_entry(
        tag_gv,
        ppn=0x1600,
        asid=7,
        vmid=0x12,
        s2xlate=1,
        perm_g=1,
        valididx=(0, 0, 1, 0, 0, 0, 0, 0),
        ppn_low=(0, 0, 1, 0, 0, 0, 0, 0),
    )
    await write_entry(env, model, entry_gv, idle=1)
    vpn_gv = (tag_gv << 3) | 2
    await read_checked(env, model, 0, vpn_gv, "M-ID-VMID-RESTORE", s2xlate=1)
    env.coverage.sample_identity(0, 1, 1, 1, 1, 5)
    configure(env, model, hgatp_vmid=0x13)
    await read_checked(env, model, 1, vpn_gv, "M-ID-GLOBAL-VMID-MISS", s2xlate=1)
    env.coverage.sample_identity(1, 1, 1, 0, 1, 6)
    configure(env, model, hgatp_vmid=0x12)
    await read_checked(env, model, 2, vpn_gv, "M-ID-VMID-RESTORE", s2xlate=1)
    env.coverage.sample_identity(2, 1, 1, 1, 1, 5)

    await finish_clean(env)


@pytest.mark.scenario("S-PAGE")
@pytest.mark.asyncio
async def test_scenario_template_page_size_and_n(uca_wrapper_dtlb_prefetch_env):
    """S-PAGE: large-page levels, N flag and boundary/adjacent-page behavior."""
    env = uca_wrapper_dtlb_prefetch_env
    model = TlbReferenceModel()

    bases = {1: 0x40000, 2: 0x400000, 3: 0x8000000}
    sizes = {1: 0x200, 2: 0x40000, 3: 0x8000000}
    inside_offsets = {1: 0x135, 2: 0x12345, 3: 0x1234567}
    inside_bins = {1: 2, 2: 4, 3: 6}
    outside_bins = {1: 3, 2: 5, 3: 7}

    for level in (1, 2, 3):
        base = bases[level]
        size = sizes[level]
        ppn = 0x1200 + level
        await env.reset()
        model.reset()
        entry = large_entry(base >> 3, level, ppn=ppn)
        await write_entry(env, model, entry, idle=1)
        port_in = (level - 1) % 3
        vpn_in = base + inside_offsets[level]
        await read_checked(env, model, port_in, vpn_in, f"M-PAGE-L{level}")
        env.coverage.sample_page(
            port_in, level, 0, inside_bins[level], 0
        )
        vpn_out = base + size + (1 << (level + 1))
        port_out = (level % 3)
        await read_checked(env, model, port_out, vpn_out, "M-PAGE-BOUNDARY-MISS")
        env.coverage.sample_page(
            port_out, level, 0, outside_bins[level], 0
        )
        vpn_last = base + size - 1
        port_last = (level + 1) % 3
        await read_checked(env, model, port_last, vpn_last, "M-PAGE-LAST-ADJACENT")
        env.coverage.sample_page(
            port_last, level, 0, inside_bins[level], 1
        )
        vpn_adj = base + size
        port_adj = (level + 2) % 3
        await read_checked(env, model, port_adj, vpn_adj, "M-PAGE-LAST-ADJACENT")
        env.coverage.sample_page(
            port_adj, level, 0, outside_bins[level], 4
        )
        vpn_next_last = base + 2 * size - 1
        await read_checked(
            env, model, port_out, vpn_next_last, "M-PAGE-BOUNDARY-MISS"
        )
        env.coverage.sample_page(
            port_out, level, 0, outside_bins[level], 2
        )

        adj_base = base + size
        adj_entry = large_entry(adj_base >> 3, level, ppn=ppn + 0x10)
        await env.reset()
        model.reset()
        await write_entry(env, model, adj_entry, idle=1)
        await read_checked(
            env, model, port_in, adj_base, "M-PAGE-LAST-ADJACENT"
        )
        env.coverage.sample_page(
            port_in, level, 0, inside_bins[level], 3
        )

    await env.reset()
    model.reset()
    tag = 0x2468
    ppn_low = (1, 2, 3, 4, 5, 6, 7, 0)
    entry_n0 = leaf_entry(
        tag, ppn=0x1000, n=0, valididx=(1,) * 8, ppn_low=ppn_low
    )
    await write_entry(env, model, entry_n0, idle=1)
    vpn_n0 = (tag << 3) | 5
    await read_checked(env, model, 0, vpn_n0, "M-PAGE-L0")
    env.coverage.sample_page(0, 0, 0, 0, 0)
    await read_checked(env, model, 1, vpn_n0, "M-PAGE-N0")
    env.coverage.sample_page(1, 0, 0, 0, 0)
    vpn_wrong = ((tag + 1) << 3) | 5
    await read_checked(env, model, 2, vpn_wrong, "M-PAGE-BOUNDARY-MISS")
    env.coverage.sample_page(2, 0, 0, 1, 0)

    await env.reset()
    model.reset()
    entry_n1 = leaf_entry(
        tag, ppn=0x1000, n=1, valididx=(1,) * 8, ppn_low=(0,) * 8
    )
    await write_entry(env, model, entry_n1, idle=1)
    vpn_n1 = (tag << 3) | (1 << 3) | 5
    await read_checked(env, model, 0, vpn_n1, "M-PAGE-N1")
    env.coverage.sample_page(0, 0, 1, 0, 0)
    vpn_n1_other = (tag << 3) | 5
    await read_checked(env, model, 1, vpn_n1_other, "M-PAGE-N1")
    env.coverage.sample_page(1, 0, 1, 0, 0)
    vpn_n1_miss = vpn_n1 ^ (1 << 4)
    await read_checked(env, model, 2, vpn_n1_miss, "M-PAGE-BOUNDARY-MISS")
    env.coverage.sample_page(2, 0, 1, 1, 0)

    await finish_clean(env)


@pytest.mark.scenario("S-CLEAR")
@pytest.mark.asyncio
async def test_scenario_template_sfence_clear_and_recover(uca_wrapper_dtlb_prefetch_env):
    """S-CLEAR: plain global sfence invalidation and rewrite recovery."""
    env = uca_wrapper_dtlb_prefetch_env
    model = TlbReferenceModel()
    entry = minimal_leaf_write()
    vpn = 0x12342

    await env.reset()
    model.reset()
    configure(env, model, satp_asid=3)
    await write_entry(env, model, entry, idle=1)
    await read_checked(env, model, 0, vpn, "M-CLEAR-BEFORE")
    env.coverage.sample_clear(0, 0)

    await env.cycle(sfence=SfenceRequest.plain_global())
    model.clear_entries()
    await read_checked(env, model, 1, vpn, "M-CLEAR-AFTER-MISS")
    env.coverage.sample_clear(1, 1)

    await env.reset()
    model.reset()
    configure(env, model, satp_asid=3)
    await write_entry(env, model, entry, idle=1)
    expected_before = model.expected_read(vpn)
    await env.cycle(
        reads={2: ReadRequest(vpn=vpn)},
        sfence=SfenceRequest.plain_global(),
        expected={2: expected_before},
        matrix_prefix="M-CLEAR-SAME-CYCLE",
    )
    model.clear_entries()
    env.coverage.sample_clear(2, 2)
    await read_checked(env, model, 0, vpn, "M-CLEAR-AFTER-MISS")

    await env.reset()
    model.reset()
    configure(env, model, satp_asid=3)
    await write_entry(env, model, entry, idle=1)
    await read_checked(env, model, 1, vpn, "M-CLEAR-RECOVER")
    env.coverage.sample_clear(1, 3)

    await finish_clean(env)


@pytest.mark.scenario("S-COLLISION")
@pytest.mark.asyncio
async def test_scenario_template_same_cycle_write_read(uca_wrapper_dtlb_prefetch_env):
    """S-COLLISION: same-cycle write/read timing, no bypass, cross-port isolation."""
    env = uca_wrapper_dtlb_prefetch_env
    model = TlbReferenceModel()
    tag = 0x2468
    vpn = (tag << 3) | 2

    for port in (0, 1, 2):
        await env.reset()
        model.reset()
        entry_a = leaf_entry(
            tag,
            ppn=0x1000,
            valididx=(1,) * 8,
            ppn_low=(0, 0, 3, 0, 0, 0, 0, 0),
        )
        await write_entry(env, model, entry_a, idle=0)
        entry_b = leaf_entry(
            tag,
            ppn=0x2000,
            valididx=(1,) * 8,
            ppn_low=(0, 0, 6, 0, 0, 0, 0, 0),
        )
        resp = await env.cycle(
            reads={port: ReadRequest(vpn=vpn)},
            write=entry_b,
            expected={port: ExpectedPort(hit=0)},
            matrix_prefix="M-COLLISION-OLD-EXCLUDED",
        )
        env.coverage.sample_collision(port, 0)
        env.check(
            "M-COLLISION-NO-BYPASS",
            expected={"hit": 0},
            actual={"hit": resp.ports[port].hit},
        )
        model.write_same_way(entry_b)
        await read_checked(env, model, port, vpn, "M-COLLISION-NEXT-READ")
        env.coverage.sample_collision(port, 1)

    await env.reset()
    model.reset()
    tag_a = 0x2468
    vpn_a = (tag_a << 3) | 2
    entry_a = leaf_entry(
        tag_a,
        ppn=0x1000,
        valididx=(1,) * 8,
        ppn_low=(0, 0, 3, 0, 0, 0, 0, 0),
    )
    await write_entry(env, model, entry_a, idle=1)
    tag_c = 0x2469
    vpn_c = (tag_c << 3) | 1
    entry_c = leaf_entry(
        tag_c,
        ppn=0x2000,
        valididx=(1,) * 8,
        ppn_low=(0, 0, 6, 0, 0, 0, 0, 0),
    )
    await env.cycle(
        reads={
            0: ReadRequest(vpn=vpn_a),
            1: ReadRequest(vpn=vpn_a),
            2: ReadRequest(vpn=vpn_a),
        },
        write=entry_c,
        expected={port: model.expected_read(vpn_a) for port in (0, 1, 2)},
        matrix_prefix="M-COLLISION-OTHER-WAY",
    )
    model.write(entry_c)
    for port in (0, 1, 2):
        env.coverage.sample_collision(port, 2)

    await env.cycle()
    tag_d = 0x246A
    entry_d = leaf_entry(
        tag_d,
        ppn=0x3000,
        valididx=(1,) * 8,
        ppn_low=(0, 0, 1, 0, 0, 0, 0, 0),
    )
    miss_vpn = (0x7777 << 3) | 2
    reqs = {
        0: ReadRequest(vpn=vpn_a),
        1: ReadRequest(vpn=vpn_c),
        2: ReadRequest(vpn=miss_vpn),
    }
    await env.cycle(
        reads=reqs,
        write=entry_d,
        expected={port: model.expected_read(req.vpn) for port, req in reqs.items()},
        matrix_prefix="M-COLLISION-CROSS-PORT",
    )
    model.write(entry_d)
    for port in (0, 1, 2):
        env.coverage.sample_collision(port, 3)

    await finish_clean(env)


@pytest.mark.scenario("S-REPLACE")
@pytest.mark.asyncio
async def test_scenario_template_write_history_visibility(uca_wrapper_dtlb_prefetch_env):
    """S-REPLACE: write visibility for spaced, continuous and full-table writes."""
    env = uca_wrapper_dtlb_prefetch_env
    model = TlbReferenceModel()

    await env.reset()
    model.reset()
    tag = 0x2468
    vpn = (tag << 3) | 2
    entry = leaf_entry(
        tag,
        ppn=0x1000,
        valididx=(1,) * 8,
        ppn_low=(0, 0, 5, 0, 0, 0, 0, 0),
    )
    await write_entry(env, model, entry, idle=2)
    await read_checked(env, model, 0, vpn, "M-REPLACE-INTERVAL")
    env.coverage.sample_replace(0, 0, 1)

    await env.reset()
    model.reset()
    entry_k1 = leaf_entry(0x3000, ppn=0x2000, valididx=(1,) * 8)
    entry_k2 = leaf_entry(0x3001, ppn=0x2100, valididx=(1,) * 8)
    await env.cycle(write=entry_k1)
    model.write(entry_k1)
    await env.cycle(write=entry_k2)
    model.write(entry_k2)
    await env.cycle()
    await env.cycle()
    vpn_k1 = (0x3000 << 3) | 1
    vpn_k2 = (0x3001 << 3) | 1
    old_resp = await env.cycle(reads={0: ReadRequest(vpn=vpn_k1)})
    print(
        "S-REPLACE continuous-write old-key observation: "
        f"hit={old_resp.ports[0].hit} ppn_0={old_resp.ports[0].ppn_0:#x}"
    )
    await read_checked(env, model, 1, vpn_k2, "M-REPLACE-CONTINUOUS")
    env.coverage.sample_replace(1, 1, 1)

    await env.reset()
    model.reset()
    last_tag = None
    for index in range(120):
        key_tag = 0x4000 + index
        key_entry = leaf_entry(
            key_tag, ppn=0x3000 + index, valididx=(1,) * 8
        )
        await env.cycle(write=key_entry)
        model.write(key_entry)
        last_tag = key_tag
    await env.cycle()
    await env.cycle()
    vpn_last = (last_tag << 3) | 1
    await read_checked(env, model, 2, vpn_last, "M-REPLACE-FULL")
    env.coverage.sample_replace(2, 2, 1)

    await finish_clean(env)


@pytest.mark.scenario("S-REPLACE")
@pytest.mark.asyncio
async def test_scenario_template_replacement_tree_paths(uca_wrapper_dtlb_prefetch_env):
    """S-REPLACE: full-table write history with varied legal payloads."""
    env = uca_wrapper_dtlb_prefetch_env
    model = TlbReferenceModel()

    await env.reset()
    model.reset()

    def mix(index, salt):
        x = (
            index * 0x9E3779B97F4A7C15 + salt * 0xBF58476D1CE4E5B9
        ) & 0xFFFFFFFFFFFFFFFF
        x ^= x >> 30
        x = (x * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
        x ^= x >> 27
        x = (x * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
        x ^= x >> 31
        return x

    used_tag_keys = set()
    for index in range(768):
        level = (mix(index, 0x95) >> 19) & 3
        align_bits = {0: 0, 1: 6, 2: 15, 3: 24}[level]
        align_mask = (1 << align_bits) - 1 if align_bits else 0
        align_step = (1 << align_bits) if align_bits else 1
        tag = mix(index, 0x11) & ((1 << 35) - 1)
        if align_mask:
            tag &= ~align_mask
        if tag == 0:
            tag = align_step
        while tag in used_tag_keys or (tag >> 1) in used_tag_keys:
            tag = (tag + align_step) & ((1 << 35) - 1)
            if tag == 0:
                tag = align_step
        used_tag_keys.add(tag)
        used_tag_keys.add(tag >> 1)
        valididx = tuple(
            (mix(index, 0x20 + sub) >> 7) & 1 for sub in range(8)
        )
        key_s2xlate = (mix(index, 0x91) >> 17) & 3
        key_entry = WriteEntry(
            s2xlate=key_s2xlate,
            s1_tag=tag,
            s1_asid=mix(index, 0x32) & 0xFFFF,
            s1_vmid=mix(index, 0x33) & 0x3FFF,
            s1_n=((mix(index, 0x34) >> 5) & 1) if level == 0 else 0,
            s1_pbmt=(mix(index, 0x35) >> 5) & 3,
            s1_perm_d=(mix(index, 0x36) >> 5) & 1,
            s1_perm_a=(mix(index, 0x37) >> 5) & 1,
            s1_perm_g=(mix(index, 0x38) >> 5) & 1,
            s1_perm_u=(mix(index, 0x39) >> 5) & 1,
            s1_perm_x=(mix(index, 0x3A) >> 5) & 1,
            s1_perm_w=(mix(index, 0x3B) >> 5) & 1,
            s1_perm_r=(mix(index, 0x3C) >> 5) & 1,
            s1_level=level,
            s1_v=(mix(index, 0x3D) >> 5) & 1,
            s1_ppn=mix(index, 0x31) & ((1 << 41) - 1),
            s1_ppn_low=tuple(
                (mix(index, 0x40 + sub) >> 9) & 7 for sub in range(8)
            ),
            s1_valididx=valididx,
            s1_pteidx=tuple(
                (mix(index, 0x50 + sub) >> 11) & 1 for sub in range(8)
            ),
            s1_pf=(mix(index, 0x60) >> 13) & 1,
            s1_af=(mix(index, 0x61) >> 13) & 1,
            s2_tag=mix(index, 0x70) & ((1 << 38) - 1),
            s2_vmid=mix(index, 0x71) & 0x3FFF,
            s2_n=(mix(index, 0x72) >> 13) & 1,
            s2_pbmt=(mix(index, 0x73) >> 13) & 3,
            s2_ppn=mix(index, 0x74) & ((1 << 38) - 1),
            s2_perm_d=(mix(index, 0x80) >> 13) & 1,
            s2_perm_a=(mix(index, 0x81) >> 13) & 1,
            s2_perm_x=(mix(index, 0x82) >> 13) & 1,
            s2_perm_w=(mix(index, 0x83) >> 13) & 1,
            s2_perm_r=(mix(index, 0x84) >> 13) & 1,
            s2_level=(mix(index, 0x85) >> 13) & 3,
            s2_gpf=(mix(index, 0x86) >> 13) & 1,
            s2_gaf=(mix(index, 0x87) >> 13) & 1,
            from_hw_prefetch=(mix(index, 0x90) >> 13) & 1,
        )
        await env.cycle(write=key_entry)
        model.write(key_entry)
        sub = next(
            (offset for offset, enabled in enumerate(valididx) if enabled), 0
        )
        port = index % 3
        await env.cycle(
            reads={
                port: ReadRequest(
                    vpn=(tag << 3) | sub, s2xlate=key_s2xlate
                )
            }
        )

    await env.cycle(
        write=WriteEntry(
            s2xlate=3,
            s1_tag=0x6F00,
            s1_asid=0,
            s1_vmid=0,
            s1_n=0,
            s1_pbmt=0,
            s1_perm_d=0,
            s1_perm_a=0,
            s1_perm_g=0,
            s1_perm_u=0,
            s1_perm_x=0,
            s1_perm_w=0,
            s1_perm_r=0,
            s1_level=0,
            s1_v=0,
            s1_ppn=0,
            s1_ppn_low=(0,) * 8,
            s1_valididx=(0,) * 8,
            s1_pteidx=(0,) * 8,
            s1_pf=0,
            s1_af=0,
            s2_tag=0,
            s2_vmid=0,
            s2_n=0,
            s2_pbmt=0,
            s2_ppn=0,
            s2_perm_d=0,
            s2_perm_a=0,
            s2_perm_x=0,
            s2_perm_w=0,
            s2_perm_r=0,
            s2_level=0,
            s2_gpf=1,
            s2_gaf=0,
            from_hw_prefetch=0,
        )
    )

    await env.cycle(sfence=SfenceRequest.plain_global())
    model.clear_entries()
    await env.cycle()

    last_tag = 0x7000
    while last_tag in used_tag_keys or (last_tag >> 1) in used_tag_keys:
        last_tag += 1
    last_entry = leaf_entry(
        last_tag,
        ppn=0x12345,
        valididx=(1,) * 8,
        ppn_low=(1, 2, 3, 4, 5, 6, 7, 0),
    )
    await env.write(last_entry)
    model.write(last_entry)
    await env.cycle()
    await env.cycle()
    vpn_last = (last_tag << 3) | 1
    await read_checked(env, model, 2, vpn_last, "M-REPLACE-FULL")
    env.coverage.sample_replace(2, 2, 1)

    toggle_inputs = [
        (name, width)
        for name, width in SPEC_INPUT_PORTS.items()
        if name not in ("clock", "reset") and not name.endswith("_valid")
    ]
    for pattern in (0, 1, 0, 1):
        extra = {
            name: ((1 << width) - 1) if pattern else 0
            for name, width in toggle_inputs
        }
        await env.cycle(extra=extra)

    await finish_clean(env)


@pytest.mark.scenario("S-IFACE")
@pytest.mark.asyncio
async def test_scenario_template_read_interface_timing(uca_wrapper_dtlb_prefetch_env):
    """S-IFACE: fixed one-cycle read pairing, consecutive requests and bubbles."""
    env = uca_wrapper_dtlb_prefetch_env
    model = TlbReferenceModel()
    await env.reset()
    model.reset()
    tag_a = 0x2468
    tag_b = 0x2469
    vpn_a = (tag_a << 3) | 2
    vpn_b = (tag_b << 3) | 2
    entry_a = leaf_entry(tag_a, ppn=0x1000, valididx=(1,) * 8)
    entry_b = leaf_entry(tag_b, ppn=0x2000, valididx=(1,) * 8)
    await write_entry(env, model, entry_a, idle=1)
    await write_entry(env, model, entry_b, idle=1)

    output_names = set(env.ports.outputs.keys())
    has_resp_valid_port = any(
        "resp" in name
        and ("valid" in name or "ready" in name or "backpressure" in name)
        for name in output_names
    )

    for port in (0, 1, 2):
        await read_checked(env, model, port, vpn_a, "M-IFACE-ONE-CYCLE")
        env.coverage.sample_iface(port, 0)

        await read_checked(env, model, port, vpn_a, "M-IFACE-CONSECUTIVE")
        await read_checked(env, model, port, vpn_b, "M-IFACE-CONSECUTIVE")
        env.coverage.sample_iface(port, 1)

        await read_checked(env, model, port, vpn_a, "M-IFACE-ONE-CYCLE")
        bubble = await env.cycle()
        print(
            f"M-IFACE-NO-RESP-VALID port={port} observed bubble hit={bubble.ports[port].hit}"
        )
        env.check(
            "M-IFACE-NO-RESP-VALID",
            expected={"resp_valid_port_present": False},
            actual={"resp_valid_port_present": has_resp_valid_port},
        )
        env.coverage.sample_iface(port, 2)
        await read_checked(env, model, port, vpn_b, "M-IFACE-BUBBLE")

    await finish_clean(env)


@pytest.mark.scenario("S-RESET")
@pytest.mark.asyncio
async def test_scenario_template_async_reset(uca_wrapper_dtlb_prefetch_env):
    """S-RESET: high-active async reset clears entries and blocks consumption."""
    env = uca_wrapper_dtlb_prefetch_env
    model = TlbReferenceModel()
    tag = 0x2468
    vpn = (tag << 3) | 2
    entry = leaf_entry(
        tag,
        ppn=0x1000,
        valididx=(0, 0, 1, 0, 0, 0, 0, 0),
        ppn_low=(0, 0, 5, 0, 0, 0, 0, 0),
    )

    await env.reset()
    model.reset()
    await write_entry(env, model, entry, idle=1)
    pre = await env.cycle(reads={0: ReadRequest(vpn=vpn)})
    assert pre.ports[0].hit == 1

    await env.reset()
    model.reset()
    await read_checked(env, model, 0, vpn, "M-RESET-CLEAR")
    env.coverage.sample_reset(0, 0)

    miss_vpn = ((tag + 1) << 3) | 2
    resp = await env.cycle(reads={1: ReadRequest(vpn=miss_vpn)})
    env.check(
        "M-RESET-PAYLOAD-IGNORE",
        expected={"hit": 0},
        actual={"hit": resp.ports[1].hit},
    )
    env.coverage.sample_reset(1, 3)

    await env.reset()
    model.reset()
    await write_entry(env, model, entry, idle=1)
    acc = await env.issue(reads={2: ReadRequest(vpn=vpn)}, reset=1)
    await env.response(acc, decode=False)
    model.reset()
    await env.cycle(reset=0, decode=False)
    resp = await env.cycle(reads={2: ReadRequest(vpn=vpn)})
    env.check(
        "M-RESET-NO-CONSUME",
        expected={"accepted_during_reset": False, "post_reset_hit": 0},
        actual={
            "accepted_during_reset": acc.accepted,
            "post_reset_hit": resp.ports[2].hit,
        },
    )
    env.coverage.sample_reset(2, 1)

    await write_entry(env, model, entry, idle=1)
    await read_checked(env, model, 2, vpn, "M-RESET-REWRITE")
    env.coverage.sample_reset(2, 2)

    await finish_clean(env)


@pytest.mark.scenario("S-COLD")
@pytest.mark.asyncio
async def test_scenario_cold_bubble_and_control(uca_wrapper_dtlb_prefetch_env):
    """S-COLD extension: bubble non-consumption and pre-hit reset control."""
    env = uca_wrapper_dtlb_prefetch_env
    model = TlbReferenceModel()
    await env.reset()
    model.reset()
    for port in (0, 1, 2):
        await read_checked(
            env, model, port, 0x12340 + port * 8, f"M-COLD-P{port}"
        )
        env.coverage.sample_cold(port, port)
    reqs = {
        0: ReadRequest(vpn=0x12340),
        1: ReadRequest(vpn=0x12348),
        2: ReadRequest(vpn=0x12350),
    }
    await env.cycle(
        reads=reqs,
        expected={port: model.expected_read(req.vpn) for port, req in reqs.items()},
        matrix_prefix="M-COLD-CONCURRENT",
    )
    for port in (0, 1, 2):
        env.coverage.sample_cold(port, 3)

    tag = 0x2468
    vpn = (tag << 3) | 2
    entry = leaf_entry(
        tag,
        ppn=0x1000,
        valididx=(0, 0, 1, 0, 0, 0, 0, 0),
        ppn_low=(0, 0, 5, 0, 0, 0, 0, 0),
    )
    await env.reset()
    model.reset()
    await write_entry(env, model, entry, idle=1)
    pre = await env.cycle(reads={0: ReadRequest(vpn=vpn)})
    assert pre.ports[0].hit == 1
    await env.reset()
    model.reset()
    await read_checked(env, model, 0, vpn, "M-COLD-CONTROL")
    env.coverage.sample_cold(0, 5)

    await env.reset()
    model.reset()
    await write_entry(env, model, entry, idle=1)
    pre2 = await env.cycle(reads={1: ReadRequest(vpn=vpn)})
    assert pre2.ports[1].hit == 1
    bubble = await env.cycle()
    print(f"M-COLD-BUBBLE observed bubble hit={bubble.ports[1].hit}")
    await read_checked(env, model, 1, vpn, "M-COLD-BUBBLE")
    env.coverage.sample_cold(1, 4)

    await finish_clean(env)


@pytest.mark.scenario("S-SECTOR")
@pytest.mark.asyncio
async def test_scenario_sector_subpages_and_concurrency(uca_wrapper_dtlb_prefetch_env):
    """S-SECTOR extension: 8 subpages, port rotation and same/diff-page concurrency."""
    env = uca_wrapper_dtlb_prefetch_env
    model = TlbReferenceModel()
    tag = 0x2468
    ppn_low = (1, 2, 3, 4, 5, 6, 7, 0)

    await env.reset()
    model.reset()
    configure(env, model, satp_asid=3)
    entry_all = leaf_entry(
        tag,
        ppn=0x1000,
        asid=3,
        valididx=(1,) * 8,
        ppn_low=ppn_low,
    )
    await write_entry(env, model, entry_all, idle=1)
    for subpage in range(8):
        port = subpage % 3
        vpn = (tag << 3) | subpage
        await read_checked(env, model, port, vpn, "M-SECTOR-8SUB")
        env.coverage.sample_sector(port, subpage, 1, 0)

    await env.reset()
    model.reset()
    configure(env, model, satp_asid=3)
    entry_two = leaf_entry(
        tag,
        ppn=0x1000,
        asid=3,
        valididx=(0, 0, 1, 0, 0, 0, 0, 0),
        ppn_low=ppn_low,
    )
    await write_entry(env, model, entry_two, idle=1)
    for subpage in (0, 1, 3, 4, 5, 6, 7):
        port = subpage % 3
        vpn = (tag << 3) | subpage
        await read_checked(env, model, port, vpn, "M-SECTOR-8SUB")
        env.coverage.sample_sector(port, subpage, 0, 0)
    vpn_wrong_tag = ((tag + 1) << 3) | 2
    await read_checked(env, model, 2, vpn_wrong_tag, "M-SECTOR-8SUB")
    env.coverage.sample_sector(2, 2, 0, 0)

    await env.reset()
    model.reset()
    configure(env, model, satp_asid=3)
    entry_min = minimal_leaf_write()
    await write_entry(env, model, entry_min, idle=1)
    for port in (0, 1, 2):
        await read_checked(env, model, port, 0x12342, "M-SECTOR-PORT-ROTATE")
        env.coverage.sample_sector(port, 2, 1, 0)
    for hit_port, miss_port in ((0, 1), (1, 2), (2, 0)):
        reqs = {
            hit_port: ReadRequest(vpn=0x12342),
            miss_port: ReadRequest(vpn=0x12343),
        }
        await env.cycle(
            reads=reqs,
            expected={
                port: model.expected_read(req.vpn) for port, req in reqs.items()
            },
            matrix_prefix="M-SECTOR-HIT",
        )
        env.coverage.sample_sector(hit_port, 2, 1, 1)
        env.coverage.sample_sector(miss_port, 3, 0, 1)

    await env.reset()
    model.reset()
    configure(env, model, satp_asid=3)
    await write_entry(env, model, entry_all, idle=1)
    same_reqs = {
        0: ReadRequest(vpn=(tag << 3) | 0),
        1: ReadRequest(vpn=(tag << 3) | 2),
        2: ReadRequest(vpn=(tag << 3) | 5),
    }
    await env.cycle(
        reads=same_reqs,
        expected={
            port: model.expected_read(req.vpn) for port, req in same_reqs.items()
        },
        matrix_prefix="M-SECTOR-SAME-PAGE",
    )
    for port, req in same_reqs.items():
        env.coverage.sample_sector(port, req.vpn & 7, 1, 1)

    await env.reset()
    model.reset()
    configure(env, model, satp_asid=3)
    tag_b = 0x2469
    entry_a = leaf_entry(
        tag,
        ppn=0x1000,
        asid=3,
        valididx=(1,) * 8,
        ppn_low=ppn_low,
    )
    entry_b = leaf_entry(
        tag_b,
        ppn=0x2000,
        asid=3,
        valididx=(1,) * 8,
        ppn_low=(0,) * 8,
    )
    await write_entry(env, model, entry_a, idle=1)
    await write_entry(env, model, entry_b, idle=1)
    diff_reqs = {
        0: ReadRequest(vpn=(tag << 3) | 0),
        1: ReadRequest(vpn=(tag_b << 3) | 1),
        2: ReadRequest(vpn=(tag << 3) | 2),
    }
    await env.cycle(
        reads=diff_reqs,
        expected={
            port: model.expected_read(req.vpn) for port, req in diff_reqs.items()
        },
        matrix_prefix="M-SECTOR-DIFF-PAGE",
    )
    for port, req in diff_reqs.items():
        env.coverage.sample_sector(port, req.vpn & 7, 1, 2)

    await finish_clean(env)
