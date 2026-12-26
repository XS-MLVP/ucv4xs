"""Cross-way sweep tests that exercise every legal way and datapath field.

These tests broaden the directed scenarios across all 48 legal ways, all four
read lanes, all eight 4 KiB subpages, the large-page/N configurations, and the
confirmed mode-0/mode-1 identifier paths.  Every response is checked against the
independent checker model in ``suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.checker`` on the real DUT.
"""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.checker import leaf_entry_from_write
from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.transactions import ReadRequest, SfenceRequest, WriteRequest

FULL_35 = (1 << 35) - 1
FULL_38 = (1 << 38) - 1
FULL_41 = (1 << 41) - 1
LANES = 4
WAYS = 48


def _raw_tag(way: int, phase: str) -> int:
    if phase == "A":
        return ((way + 1) << 24) & FULL_35
    top = (~(way + 1)) & 0x7FF
    return ((top << 24) | 0xFFFFFF) & FULL_35


def _tag_for(level: int, n: int, raw: int) -> int:
    if level == 0 and n == 0:
        return raw
    if level == 0 and n == 1:
        return raw & ~1
    if level == 1:
        return raw & ~0x3F
    if level == 2:
        return raw & ~0x7FFF
    if level == 3:
        return raw & ~0xFFFFFF
    raise ValueError(f"unsupported level/n {level}/{n}")


def _vpn_for(way: int, phase: str) -> int:
    return (_raw_tag(way, phase) << 3) | (way % 8)


def _pattern_write(
    way: int,
    *,
    level: int,
    n: int,
    mode: int,
    phase: str,
    from_hw_prefetch: int = 0,
) -> WriteRequest:
    ones = phase == "A"
    value = 1 if ones else 0
    raw = _raw_tag(way, phase)
    tag = _tag_for(level, n, raw)
    ppn_low = tuple(7 if ones else 0 for _ in range(8))
    return WriteRequest(
        way_idx=way,
        s2xlate=mode,
        from_hw_prefetch=from_hw_prefetch,
        s1_tag=tag,
        s1_asid=0xFFFF if ones else 0,
        s1_vmid=0x3FFF if ones else 0,
        s1_n=n,
        s1_pbmt=3 if ones else 0,
        s1_perm_d=value,
        s1_perm_a=value,
        s1_perm_g=value,
        s1_perm_u=value,
        s1_perm_x=value,
        s1_perm_w=value,
        s1_perm_r=value,
        s1_level=level,
        s1_v=value,
        s1_ppn=FULL_41 if ones else 0,
        s1_pf=value,
        s1_af=value,
        s1_ppn_low=ppn_low,
        s1_valididx=0xFF if ones else 0x00,
        s1_pteidx=0xFF if ones else 0x00,
        s2_tag=FULL_38 if ones else 0,
        s2_vmid=0x3FFF if ones else 0,
        s2_n=value,
        s2_pbmt=3 if ones else 0,
        s2_ppn=FULL_38 if ones else 0,
        s2_perm_d=value,
        s2_perm_a=value,
        s2_perm_x=value,
        s2_perm_w=value,
        s2_perm_r=value,
        s2_level=3 if ones else 0,
        s2_gpf=value,
        s2_gaf=value,
    )


def _set_phase_csr(env, *, phase: str) -> None:
    ones = phase == "A"
    env.set_csr(
        satp_asid=0xFFFF if ones else 0,
        vsatp_asid=0xFFFF if ones else 0,
        hgatp_vmid=0x3FFF if ones else 0,
    )


async def _read_all_ways(
    env,
    entries,
    *,
    phase: str,
    mode: int,
    hit_matrix: str,
    miss_matrix: str,
    expected_hit: int,
    rotations: int,
    request_prefetch: int = 0,
) -> None:
    for rotation in range(rotations):
        for base in range(0, WAYS, LANES):
            requests = []
            for index in range(LANES):
                way = base + index
                lane = (index + rotation) % LANES
                requests.append(
                    ReadRequest(
                        lane=lane,
                        vpn=_vpn_for(way, phase),
                        s2xlate=mode,
                        from_hw_prefetch=request_prefetch,
                    )
                )
            observation = await env.read_many(requests)
            assert observation.multi_hit == 0
            for request in requests:
                expected = env.expected_for(entries, request)
                assert expected["hit"] == expected_hit, (
                    f"phase={phase} mode={mode} lane={request.lane} "
                    f"vpn={request.vpn:#x} expected_hit={expected_hit} "
                    f"model={expected}"
                )
                matrix_id = hit_matrix if expected_hit else miss_matrix
                env.check_observation(matrix_id, observation, request.lane, expected)


async def _sweep_config(
    env,
    *,
    level: int,
    n: int,
    mode: int,
    hit_matrix: str,
    miss_matrix: str,
) -> None:
    await env.reset()
    expected_miss = 1 if (level != 0 or n == 1) else 0
    for phase, rotations, expected_hit in (
        ("B", 1, expected_miss),
        ("A", 4, 1),
        ("B", 1, expected_miss),
    ):
        _set_phase_csr(env, phase=phase)
        writes = []
        for way in range(WAYS):
            write = _pattern_write(
                way,
                level=level,
                n=n,
                mode=mode,
                phase=phase,
                from_hw_prefetch=1 if (mode == 1 and phase == "B") else 0,
            )
            await env.write_entry(write)
            writes.append(write)
        entries = [leaf_entry_from_write(write) for write in writes]
        await _read_all_ways(
            env,
            entries,
            phase=phase,
            mode=mode,
            hit_matrix=hit_matrix,
            miss_matrix=miss_matrix,
            expected_hit=expected_hit,
            rotations=rotations,
            request_prefetch=1 if mode == 1 else 0,
        )
    await env.reset()
    await env.finish(timeout_cycles=2, observe_cycles=2)


@pytest.mark.scenario("S-SECTOR-8SUB")
@pytest.mark.scenario("S-SECTOR-LEAF")
@pytest.mark.asyncio
async def test_coverage_all_ways_leaf(uca_tlbfa_dtlb_load_env):
    """Sweep all 48 ways, 8 subpages, and 4 lanes for 4 KiB leaf entries."""
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    env.set_csr(
        satp_asid=0xFFFF,
        vsatp_asid=0xFFFF,
        hgatp_vmid=0xFFFF,
        mbmc_BME=1,
        mbmc_CMODE=1,
        priv_fenceVirt=1,
        pfRefresh_enable=1,
        pf_clear=1,
    )
    idle = await env.step_cycle()
    assert idle.request_lanes == ()
    env.set_csr(
        satp_asid=0,
        vsatp_asid=0,
        hgatp_vmid=0,
        mbmc_BME=0,
        mbmc_CMODE=0,
        priv_fenceVirt=0,
        pfRefresh_enable=0,
        pf_clear=0,
    )
    idle = await env.step_cycle()
    assert idle.request_lanes == ()
    await _sweep_config(
        env,
        level=0,
        n=0,
        mode=0,
        hit_matrix="M-SECTOR-FIELDS",
        miss_matrix="M-SECTOR-MISS-UNSEL",
    )
    _set_phase_csr(env, phase="A")
    trailer = [
        _pattern_write(way, level=3, n=1, mode=1, phase="A")
        for way in range(WAYS)
    ]
    for write in trailer:
        await env.write_entry(write)
    _set_phase_csr(env, phase="B")
    restore = [
        _pattern_write(way, level=0, n=0, mode=0, phase="B")
        for way in range(WAYS)
    ]
    for write in restore:
        await env.write_entry(write)
    entries = [leaf_entry_from_write(write) for write in restore]
    await _read_all_ways(
        env,
        entries,
        phase="B",
        mode=0,
        hit_matrix="M-SECTOR-FIELDS",
        miss_matrix="M-SECTOR-MISS-UNSEL",
        expected_hit=0,
        rotations=1,
    )
    await env.finish(timeout_cycles=2, observe_cycles=2)


@pytest.mark.scenario("S-PAGE-N")
@pytest.mark.asyncio
async def test_coverage_all_ways_n(uca_tlbfa_dtlb_load_env):
    """Sweep all 48 ways and 4 lanes for N=1 zero-level entries."""
    env = uca_tlbfa_dtlb_load_env
    await _sweep_config(
        env,
        level=0,
        n=1,
        mode=0,
        hit_matrix="M-PAGE-N-PPN",
        miss_matrix="M-PAGE-N-ADJ",
    )


@pytest.mark.scenario("S-PAGE-L1")
@pytest.mark.asyncio
async def test_coverage_all_ways_level1(uca_tlbfa_dtlb_load_env):
    """Sweep all 48 ways and 4 lanes for level-1 large pages."""
    env = uca_tlbfa_dtlb_load_env
    await _sweep_config(
        env,
        level=1,
        n=0,
        mode=0,
        hit_matrix="M-PAGE-L1-PPN",
        miss_matrix="M-PAGE-L1-ADJ",
    )


@pytest.mark.scenario("S-PAGE-L2")
@pytest.mark.asyncio
async def test_coverage_all_ways_level2(uca_tlbfa_dtlb_load_env):
    """Sweep all 48 ways and 4 lanes for level-2 large pages."""
    env = uca_tlbfa_dtlb_load_env
    await _sweep_config(
        env,
        level=2,
        n=0,
        mode=0,
        hit_matrix="M-PAGE-L2-PPN",
        miss_matrix="M-PAGE-L2-ADJ",
    )


@pytest.mark.scenario("S-PAGE-L3")
@pytest.mark.asyncio
async def test_coverage_all_ways_level3(uca_tlbfa_dtlb_load_env):
    """Sweep all 48 ways and 4 lanes for level-3 large pages."""
    env = uca_tlbfa_dtlb_load_env
    await _sweep_config(
        env,
        level=3,
        n=0,
        mode=0,
        hit_matrix="M-PAGE-L3-PPN",
        miss_matrix="M-PAGE-L3-ADJ",
    )


@pytest.mark.scenario("S-ID-VMID")
@pytest.mark.asyncio
async def test_coverage_all_ways_mode1(uca_tlbfa_dtlb_load_env):
    """Sweep all 48 ways and 4 lanes for mode-1 (VMID) leaf entries."""
    env = uca_tlbfa_dtlb_load_env
    await _sweep_config(
        env,
        level=0,
        n=0,
        mode=1,
        hit_matrix="M-ID-VMID-MATCH",
        miss_matrix="M-ID-VMID-MISMATCH",
    )


@pytest.mark.scenario("S-CLEAR-FENCE")
@pytest.mark.asyncio
async def test_coverage_global_sfence_addr_id_bits(uca_tlbfa_dtlb_load_env):
    """Drive nonzero global-sfence addr/id fields and verify clear semantics."""
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    write = _pattern_write(0, level=0, n=0, mode=0, phase="A")
    entries = [leaf_entry_from_write(write)]
    await env.write_entry(write)
    request = ReadRequest(lane=0, vpn=_vpn_for(0, "A"))
    expected = env.expected_for(entries, request)
    assert expected["hit"] == 1
    observation = await env.read(request)
    env.check_observation("M-CLEAR-PRE-HIT", observation, 0, expected)

    fence_ones = SfenceRequest(
        rs1=1, rs2=1, addr=(1 << 50) - 1, id=0xFFFF, hv=0, hg=0
    )
    observation = await env.step_cycle(sfence=fence_ones)
    assert observation.request_lanes == ()
    miss = await env.read(request)
    env.check_observation("M-CLEAR-POST-MISS", miss, 0, {"hit": 0})

    await env.write_entry(write)
    fence_zero = SfenceRequest(rs1=1, rs2=1, addr=0, id=0, hv=0, hg=0)
    observation = await env.step_cycle(sfence=fence_zero)
    assert observation.request_lanes == ()
    miss = await env.read(request)
    env.check_observation("M-CLEAR-POST-MISS", miss, 0, {"hit": 0})

    idle_ones = SfenceRequest(
        valid=0,
        rs1=1,
        rs2=1,
        addr=(1 << 50) - 1,
        id=0xFFFF,
        hv=1,
        hg=1,
    )
    observation = await env.step_cycle(sfence=idle_ones)
    assert observation.request_lanes == ()
    observation = await env.step_cycle(
        sfence=SfenceRequest(
            valid=0, rs1=0, rs2=0, addr=0, id=0, hv=0, hg=0
        )
    )
    assert observation.request_lanes == ()
    await env.finish(timeout_cycles=2, observe_cycles=2)


@pytest.mark.scenario("S-S2MATCH-MODE")
@pytest.mark.uncertain(
    reason=(
        "REQ-S2MATCH gap: mode-2/3 write path is RTL characterization only; "
        "mode-3 inner_level false arm is exercised for native coverage"
    ),
    reference="ut_project/docs/spec/verification/TLBFA_1.md#S-S2MATCH-MODE",
)
@pytest.mark.asyncio
async def test_coverage_mode3_write_path(uca_tlbfa_dtlb_load_env):
    """Characterize mode-3 writes across all ways and restore mode 0."""
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    _set_phase_csr(env, phase="B")
    for way in range(WAYS):
        await env.write_entry(_pattern_write(way, level=0, n=0, mode=0, phase="B"))
    for way in range(WAYS):
        await env.write_entry(_pattern_write(way, level=0, n=0, mode=3, phase="B"))
    restore = [
        _pattern_write(way, level=0, n=0, mode=0, phase="B")
        for way in range(WAYS)
    ]
    for write in restore:
        await env.write_entry(write)
    final_write = _pattern_write(0, level=0, n=0, mode=0, phase="A")
    await env.write_entry(final_write)
    entries = [leaf_entry_from_write(final_write)]
    _set_phase_csr(env, phase="A")
    request = ReadRequest(lane=0, vpn=_vpn_for(0, "A"))
    expected = env.expected_for(entries, request)
    assert expected["hit"] == 1
    observation = await env.read(request)
    assert observation.response(0)["hit"] == 1
    await env.finish(timeout_cycles=2, observe_cycles=2)
