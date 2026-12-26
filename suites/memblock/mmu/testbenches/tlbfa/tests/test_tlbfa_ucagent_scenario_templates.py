"""Pytest scenario implementations for active TLBFA verification scenarios.

Each test declares its real scenario ID from
``ut_project/docs/spec/verification/TLBFA.md`` and drives legal
preconditions/requests through the public transaction environment, comparing
responses against the independent specification-derived expected results via
``ut_check`` on the planned matrix units.
"""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.transactions import (
    Context,
    FillRequest,
    LookupRequest,
    SfenceRequest,
)

TAG_MASK = (1 << 35) - 1


def _tag(vpn: int) -> int:
    return (vpn >> 3) & TAG_MASK


def _ctx(mode: int, *, asid: int = 0, vmid: int = 0, **changes) -> Context:
    """Build a context whose relevant match fields match one entry."""
    if mode == 0:
        return Context(
            satp_asid=asid,
            vsatp_asid=(asid ^ 0x1555) & 0xFFFF,
            hgatp_vmid=(vmid ^ 0x2AAA) & 0xFFFF,
            **changes,
        )
    if mode == 2:
        return Context(
            satp_asid=(asid ^ 0x0F0F) & 0xFFFF,
            vsatp_asid=(asid ^ 0x5555) & 0xFFFF,
            hgatp_vmid=vmid,
            **changes,
        )
    return Context(
        satp_asid=(asid ^ 0x0AAA) & 0xFFFF,
        vsatp_asid=asid,
        hgatp_vmid=vmid,
        **changes,
    )


def _fill_req(way: int, mode: int, vpn: int, **overrides) -> FillRequest:
    """Build a legal fill whose stored tag/sub-entry matches ``vpn``."""
    tag = _tag(vpn)
    sub = vpn & 0x7
    fields = {
        "wayIdx": way,
        "s2xlate": mode,
        "valid": 1,
        "s1_entry_tag": tag,
        "s1_entry_asid": 0,
        "s1_entry_vmid": 0,
        "s1_entry_n": 0,
        "s1_entry_pbmt": 0,
        "s1_entry_perm_d": 0,
        "s1_entry_perm_a": 0,
        "s1_entry_perm_g": 0,
        "s1_entry_perm_u": 0,
        "s1_entry_perm_x": 1,
        "s1_entry_perm_w": 1,
        "s1_entry_perm_r": 1,
        "s1_entry_level": 0,
        "s1_entry_v": 1,
        "s1_entry_ppn": 0,
        "s1_ppn_low": (0, 0, 0, 0, 0, 0, 0, 0),
        "s1_valididx": 1 << sub,
        "s1_pteidx": 1 << sub,
        "s1_pf": 0,
        "s1_af": 0,
        "s2_entry_tag": ((tag << 3) | sub) & ((1 << 38) - 1),
        "s2_entry_vmid": 0,
        "s2_entry_n": 0,
        "s2_entry_pbmt": 0,
        "s2_entry_ppn": 0,
        "s2_entry_perm_d": 0,
        "s2_entry_perm_a": 0,
        "s2_entry_perm_x": 0,
        "s2_entry_perm_w": 0,
        "s2_entry_perm_r": 0,
        "s2_entry_level": 0,
        "s2_gpf": 0,
        "s2_gaf": 0,
        "fromHwPrefetch": 0,
    }
    fields.update(overrides)
    return FillRequest(**fields)


async def _fill(env, way: int, mode: int, vpn: int, **overrides):
    req = _fill_req(way, mode, vpn, **overrides)
    return await env.cycle(fill=req, context=Context(), pf_clear=0)


async def _probe(
    env,
    vpn: int,
    mode: int,
    *,
    asid: int = 0,
    vmid: int = 0,
    context: Context | None = None,
    pf_clear: int = 0,
    units: dict[str, str] | None = None,
    **ctx_changes,
):
    if context is None:
        context = _ctx(mode, asid=asid, vmid=vmid, **ctx_changes)
    return await env.lookup(
        vpn,
        mode,
        context=context,
        pf_clear=pf_clear,
        units=units,
    )


def _mode0_ppn(s1_entry_ppn: int, s1_ppn_low, vpn: int) -> int:
    body = s1_entry_ppn & ((1 << 33) - 1)
    return (body << 3) | s1_ppn_low[vpn & 0x7]


@pytest.mark.scenario("S-FILL-MODE0")
async def test_fill_mode0_no_write(uca_tlbfa_env, ut_check):
    """S-FILL-MODE0 M-MODE0-NOWRITE: mode-0 fill writes only its target way."""
    env = uca_tlbfa_env
    vpn_a = 0x40010
    vpn_b = 0x40020
    low_a = (0, 1, 2, 3, 4, 5, 6, 7)
    low_b = (7, 6, 5, 4, 3, 2, 1, 0)
    low_new = (1, 2, 3, 4, 5, 6, 7, 0)
    await _fill(env, 11, 0, vpn_a, s1_entry_asid=0x21, s1_entry_ppn=0x111, s1_ppn_low=low_a)
    await _fill(env, 12, 0, vpn_b, s1_entry_asid=0x22, s1_entry_ppn=0x222, s1_ppn_low=low_b)
    await _fill(env, 11, 0, vpn_a, s1_entry_asid=0x23, s1_entry_ppn=0x333, s1_ppn_low=low_new)

    unit = "M-MODE0-NOWRITE"
    obs_b = await _probe(
        env, vpn_b, 0, asid=0x22, units={"read": unit, "ppn": unit}
    )
    assert obs_b.hit == 1
    assert obs_b.ppn == _mode0_ppn(0x222, low_b, vpn_b)

    obs_old = await _probe(env, vpn_a, 0, asid=0x21, units={"read": unit})
    assert obs_old.hit == 0

    obs_new = await _probe(
        env, vpn_a, 0, asid=0x23, units={"read": unit, "ppn": unit}
    )
    assert obs_new.hit == 1
    assert obs_new.ppn == _mode0_ppn(0x333, low_new, vpn_a)
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-FILL-MODE1")
async def test_fill_mode1(uca_tlbfa_env, ut_check):
    """S-FILL-MODE1: mode-1 match, virtual-ASID miss and VMID high-bit miss."""
    env = uca_tlbfa_env
    vpn = 0x50040
    sub = vpn & 0x7
    body = 0x1234567
    low = (0, 1, 2, 3, 4, 5, 6, 7)
    asid = 0x1234
    vmid = 0x2A
    fill_req = _fill_req(
        7,
        1,
        vpn,
        s1_entry_asid=asid,
        s1_entry_vmid=vmid,
        s1_entry_ppn=(0x5A << 33) | body,
        s1_ppn_low=low,
        s1_entry_pbmt=2,
        s2_entry_pbmt=1,
        s1_entry_perm_d=1,
        s1_entry_perm_a=1,
        s1_entry_perm_u=1,
        s1_entry_perm_x=0,
        s1_entry_perm_w=1,
        s1_entry_perm_r=1,
        s2_entry_perm_d=1,
        s2_entry_perm_a=1,
        s2_entry_perm_x=1,
        s2_entry_perm_w=0,
        s2_entry_perm_r=1,
    )
    await env.cycle(fill=fill_req, context=Context(), pf_clear=0)
    expected_ppn = (body << 3) | low[sub]

    match = await _probe(
        env,
        vpn,
        1,
        asid=asid,
        vmid=vmid,
        units={"read": "M-MODE1-MATCH", "payload": "M-MODE1-MATCH", "ppn": "M-MODE1-MATCH"},
    )
    assert match.hit == 1 and match.multi_hit == 0
    assert match.ppn == expected_ppn
    assert match.actual["s2xlate"] == 1
    assert match.actual["pbmt"] == 2 and match.actual["g_pbmt"] == 1
    assert match.actual["perm_d"] == 1 and match.actual["perm_u"] == 1
    assert match.actual["g_perm_x"] == 1 and match.actual["g_perm_w"] == 0

    asid_ctx = Context(satp_asid=asid, vsatp_asid=asid ^ 0x1, hgatp_vmid=vmid)
    asid_miss = await _probe(
        env, vpn, 1, context=asid_ctx, units={"read": "M-MODE1-ASID-MISS"}
    )
    assert asid_miss.hit == 0 and asid_miss.multi_hit == 0

    vmid_ctx = Context(
        satp_asid=asid ^ 0x2, vsatp_asid=asid, hgatp_vmid=vmid | (0b11 << 14)
    )
    vmid_miss = await _probe(
        env, vpn, 1, context=vmid_ctx, units={"read": "M-MODE1-VMID-EXT"}
    )
    assert vmid_miss.hit == 0 and vmid_miss.multi_hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


def _vpn(prefix: int, low: int = 0) -> int:
    return ((prefix & 0x7) << 35) | (low & ((1 << 35) - 1))


def _transformed_ppn(s2_ppn: int, s2_tag: int, s2_level: int, s2_n: int) -> int:
    base = s2_ppn & ((1 << 36) - 1)
    if s2_level == 1:
        return (base & ~0x1FF) | (s2_tag & 0x1FF)
    if s2_level == 2:
        return (base & ~0x3FFFF) | (s2_tag & 0x3FFFF)
    if s2_level == 3:
        return (base & ~0x7FFFFFF) | (s2_tag & 0x7FFFFFF)
    if s2_n == 1:
        return (base & ~0xF) | (s2_tag & 0xF)
    return base


def _expected_ppn(level: int, n: int, transformed: int, ppn_low, vpn: int) -> int:
    if level == 0:
        if n:
            return (transformed & ~0xF) | (vpn & 0xF)
        return (transformed & ~0x7) | (ppn_low[vpn & 0x7] & 0x7)
    if level == 1:
        return (transformed & ~0x1FF) | (vpn & 0x1FF)
    if level == 2:
        return (transformed & ~0x3FFFF) | (vpn & 0x3FFFF)
    if level == 3:
        return (transformed & ~0x7FFFFFF) | (vpn & 0x7FFFFFF)
    return transformed


def _mode01_expected_ppn(s1_entry_ppn: int, level: int, n: int, ppn_low, vpn: int) -> int:
    transformed = (s1_entry_ppn & ((1 << 33) - 1)) << 3
    return _expected_ppn(level, n, transformed, ppn_low, vpn)


def _mode23_expected_ppn(s2_entry_ppn, s2_entry_tag, level, n, vpn) -> int:
    transformed = _transformed_ppn(s2_entry_ppn, s2_entry_tag, level, n)
    low = (transformed & 0x7,) * 8
    return _expected_ppn(level, n, transformed, low, vpn)


def _mode3_expected(
    *,
    s1_level,
    s2_level,
    s1_n,
    s2_n,
    s1_pf=0,
    s1_af=0,
    s2_gpf=0,
    s2_gaf=0,
    s1_v=1,
    s1_rwx=1,
    s2_entry_ppn=0,
    s2_entry_tag=0,
    vpn=0,
):
    s1_rwx_v = bool(s1_v and s1_rwx)
    s2_fault = bool(s2_gpf or s2_gaf)
    if s1_pf or s1_af or (s2_fault and not s1_rwx_v):
        level = s1_level
    else:
        level = min(s1_level, s2_level)
    n = int(bool(
        (s1_n & s2_n)
        | (s1_n & int(s2_level != 0))
        | (s2_n & int(s1_level != 0))
    ))
    transformed = _transformed_ppn(s2_entry_ppn, s2_entry_tag, s2_level, s2_n)
    low = (transformed & 0x7,) * 8
    return level, n, _expected_ppn(level, n, transformed, low, vpn)


@pytest.mark.scenario("S-FILL-MODE2")
async def test_fill_mode2(uca_tlbfa_env, ut_check):
    """M-MODE2-TRANSFORM: mode-2 stores s2 tag/vmid/level/N and s2 PPN body."""
    env = uca_tlbfa_env
    unit = "M-MODE2-TRANSFORM"
    low = (0, 1, 2, 3, 4, 5, 6, 7)

    vpn0 = _vpn(1, 0x40)
    tag0 = vpn0 >> 3
    s2_tag0 = (tag0 << 3) | (vpn0 & 0x7)
    base0 = 0x0ABCDE0
    await _fill(
        env, 0, 2, vpn0,
        s1_entry_tag=0x1, s1_entry_level=3, s1_entry_n=1,
        s1_entry_ppn=0x1FFFFFFFFFF, s1_ppn_low=low,
        s1_entry_asid=0x77, s1_entry_vmid=0x33,
        s2_entry_tag=s2_tag0, s2_entry_vmid=0x12,
        s2_entry_level=1, s2_entry_n=0, s2_entry_ppn=base0,
    )
    obs0 = await _probe(env, vpn0, 2, vmid=0x12, units={"read": unit, "payload": unit, "ppn": unit})
    assert obs0.hit == 1 and obs0.multi_hit == 0
    assert obs0.ppn == _mode23_expected_ppn(base0, s2_tag0, 1, 0, vpn0)

    vpn1 = _vpn(2, 0x50)
    tag1 = vpn1 >> 3
    s2_tag1 = (tag1 << 3) | (vpn1 & 0x7)
    base1 = 0x1234500
    await _fill(
        env, 1, 2, vpn1,
        s1_entry_tag=0x2, s1_entry_level=0, s1_entry_n=0,
        s1_entry_ppn=0x0, s1_entry_asid=0x88,
        s2_entry_tag=s2_tag1, s2_entry_vmid=0x13,
        s2_entry_level=2, s2_entry_n=0, s2_entry_ppn=base1,
    )
    obs1 = await _probe(env, vpn1, 2, vmid=0x13, units={"read": unit, "payload": unit, "ppn": unit})
    assert obs1.hit == 1
    assert obs1.ppn == _mode23_expected_ppn(base1, s2_tag1, 2, 0, vpn1)

    vpn2 = _vpn(3, 0x1A)
    tag2 = vpn2 >> 3
    s2_tag2 = (tag2 << 3) | (vpn2 & 0x7)
    base2 = 0x2222225
    await _fill(
        env, 2, 2, vpn2,
        s1_entry_tag=0x3, s1_entry_level=3, s1_entry_n=1,
        s1_entry_asid=0x99,
        s2_entry_tag=s2_tag2, s2_entry_vmid=0x14,
        s2_entry_level=0, s2_entry_n=1, s2_entry_ppn=base2,
    )
    obs2 = await _probe(env, vpn2, 2, vmid=0x14, units={"read": unit, "payload": unit, "ppn": unit})
    assert obs2.hit == 1
    assert obs2.ppn == _mode23_expected_ppn(base2, s2_tag2, 0, 1, vpn2)

    vpn3 = _vpn(4, 0x60)
    tag3 = vpn3 >> 3
    s2_tag3 = (tag3 << 3) | (vpn3 & 0x7)
    base3 = 0x30000000
    await _fill(
        env, 3, 2, vpn3,
        s1_entry_tag=0x4, s1_entry_level=1, s1_entry_n=0,
        s1_entry_asid=0xAA,
        s2_entry_tag=s2_tag3, s2_entry_vmid=0x15,
        s2_entry_level=3, s2_entry_n=0, s2_entry_ppn=base3,
    )
    obs3 = await _probe(env, vpn3, 2, vmid=0x15, units={"read": unit, "payload": unit, "ppn": unit})
    assert obs3.hit == 1
    assert obs3.ppn == _mode23_expected_ppn(base3, s2_tag3, 3, 0, vpn3)
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-FILL-MODE2")
async def test_fill_mode2_subentry(uca_tlbfa_env, ut_check):
    """M-MODE2-SUBENTRY: s2 tag low bits generate onehot valididx and pteidx."""
    env = uca_tlbfa_env
    unit = "M-MODE2-SUBENTRY"
    base_vpn = _vpn(1, 0x40)
    tag = base_vpn >> 3
    vpn_sub3 = (tag << 3) | 3
    s2_tag3 = (tag << 3) | 3
    await _fill(
        env, 0, 2, vpn_sub3,
        s2_entry_tag=s2_tag3, s2_entry_vmid=0x12,
        s2_entry_level=0, s2_entry_n=0, s2_entry_ppn=0x3456,
    )
    hit = await _probe(
        env, vpn_sub3, 2, vmid=0x12,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert hit.hit == 1
    assert hit.ppn == _mode23_expected_ppn(0x3456, s2_tag3, 0, 0, vpn_sub3)
    miss = await _probe(env, (tag << 3) | 4, 2, vmid=0x12, units={"read": unit})
    assert miss.hit == 0

    vpn2 = _vpn(2, 0x50)
    tag2 = vpn2 >> 3
    s2_tag2 = (tag2 << 3) | 2
    await _fill(
        env, 1, 2, vpn2,
        s2_entry_tag=s2_tag2, s2_entry_vmid=0x13,
        s2_entry_level=1, s2_entry_n=0, s2_entry_ppn=0x6789,
    )
    vpn2_sub6 = (vpn2 & ~0x7) | 6
    super_hit = await _probe(
        env, vpn2_sub6, 2, vmid=0x13,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert super_hit.hit == 1
    assert super_hit.ppn == _mode23_expected_ppn(0x6789, s2_tag2, 1, 0, vpn2_sub6)

    # Remaining level-0 sub-entry indices: the stored s2 tag low bits must
    # select the only valid sub-entry and reject any other sub-entry.
    for idx, sub in enumerate((0, 1, 4, 5, 6, 7)):
        way = 2 + idx
        vpn_sub = _vpn(3, 0x100 + idx * 0x40 + sub)
        tag_sub = vpn_sub >> 3
        s2_tag_sub = (tag_sub << 3) | sub
        body_sub = 0x10000 + idx * 0x111
        await _fill(
            env, way, 2, vpn_sub,
            s2_entry_tag=s2_tag_sub, s2_entry_vmid=0x20 + idx,
            s2_entry_level=0, s2_entry_n=0, s2_entry_ppn=body_sub,
        )
        hit_sub = await _probe(
            env, vpn_sub, 2, vmid=0x20 + idx,
            units={"read": unit, "payload": unit, "ppn": unit},
        )
        assert hit_sub.hit == 1
        assert hit_sub.ppn == _mode23_expected_ppn(body_sub, s2_tag_sub, 0, 0, vpn_sub)
        miss_sub = await _probe(
            env, (tag_sub << 3) | ((sub + 1) & 0x7), 2, vmid=0x20 + idx,
            units={"read": unit},
        )
        assert miss_sub.hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-FILL-MODE2")
async def test_fill_mode2_asid_skip(uca_tlbfa_env, ut_check):
    """M-MODE2-ASID-SKIP: mode 2 skips ASID but still compares VMID."""
    env = uca_tlbfa_env
    unit = "M-MODE2-ASID-SKIP"
    vpn = _vpn(1, 0x40)
    tag = vpn >> 3
    s2_tag = (tag << 3) | (vpn & 0x7)
    base = 0x1111
    await _fill(
        env, 0, 2, vpn,
        s1_entry_asid=0xAAAA, s2_entry_vmid=0x12,
        s2_entry_tag=s2_tag, s2_entry_level=1, s2_entry_n=0,
        s2_entry_ppn=base,
    )
    hit = await _probe(
        env, vpn, 2,
        context=Context(satp_asid=0x1111, vsatp_asid=0x2222, hgatp_vmid=0x12),
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert hit.hit == 1
    assert hit.ppn == _mode23_expected_ppn(base, s2_tag, 1, 0, vpn)
    wrong_vmid = await _probe(
        env, vpn, 2,
        context=Context(satp_asid=0x1111, vsatp_asid=0x2222, hgatp_vmid=0x13),
        units={"read": unit},
    )
    assert wrong_vmid.hit == 0
    high_vmid = await _probe(
        env, vpn, 2,
        context=Context(satp_asid=0x1111, vsatp_asid=0x2222, hgatp_vmid=0x12 | (0b11 << 14)),
        units={"read": unit},
    )
    assert high_vmid.hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-FILL-MODE2")
async def test_fill_mode2_ppn_high(uca_tlbfa_env, ut_check):
    """M-MODE2-PPN-HIGH: s2_entry_ppn[37:36] does not change the result."""
    env = uca_tlbfa_env
    unit = "M-MODE2-PPN-HIGH"
    body = 0x1234567
    vpn0 = _vpn(1, 0x40)
    tag0 = vpn0 >> 3
    s2_tag0 = (tag0 << 3) | (vpn0 & 0x7)
    await _fill(
        env, 0, 2, vpn0,
        s2_entry_tag=s2_tag0, s2_entry_vmid=0x12,
        s2_entry_level=1, s2_entry_n=0,
        s2_entry_ppn=(0b11 << 36) | body,
    )
    vpn1 = _vpn(2, 0x40)
    tag1 = vpn1 >> 3
    s2_tag1 = (tag1 << 3) | (vpn1 & 0x7)
    await _fill(
        env, 1, 2, vpn1,
        s2_entry_tag=s2_tag1, s2_entry_vmid=0x12,
        s2_entry_level=1, s2_entry_n=0, s2_entry_ppn=body,
    )
    obs0 = await _probe(env, vpn0, 2, vmid=0x12, units={"read": unit, "payload": unit, "ppn": unit})
    obs1 = await _probe(env, vpn1, 2, vmid=0x12, units={"read": unit, "payload": unit, "ppn": unit})
    assert obs0.hit == 1 and obs1.hit == 1
    assert obs0.ppn == obs1.ppn
    assert obs0.ppn == _mode23_expected_ppn(body, s2_tag0, 1, 0, vpn0)
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-FILL-MODE3")
async def test_fill_mode3_inner_level(uca_tlbfa_env, ut_check):
    """M-MODE3-INNER-LEVEL: min level and s1 PF/AF/s2 fault overrides."""
    env = uca_tlbfa_env
    unit = "M-MODE3-INNER-LEVEL"

    vpn0 = _vpn(1, 0x40)
    tag0 = vpn0 >> 3
    s2_tag0 = (tag0 << 3) | (vpn0 & 0x7)
    base0 = 0x1234567
    await _fill(
        env, 0, 3, vpn0,
        s1_entry_tag=tag0, s1_entry_asid=0x10, s1_entry_vmid=0x20,
        s1_entry_level=2, s2_entry_level=0, s1_entry_n=0, s2_entry_n=0,
        s1_entry_v=1, s1_entry_perm_r=1, s1_entry_perm_w=1, s1_entry_perm_x=1,
        s1_valididx=0xFF, s1_pteidx=0xFF,
        s2_entry_tag=s2_tag0, s2_entry_ppn=base0,
    )
    _, _, exp0 = _mode3_expected(
        s1_level=2, s2_level=0, s1_n=0, s2_n=0, s1_v=1, s1_rwx=1,
        s2_entry_ppn=base0, s2_entry_tag=s2_tag0, vpn=vpn0,
    )
    obs0 = await _probe(
        env, vpn0, 3, asid=0x10, vmid=0x20,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs0.hit == 1 and obs0.ppn == exp0
    bad0 = await _probe(env, vpn0 ^ (1 << 9), 3, asid=0x10, vmid=0x20, units={"read": unit})
    assert bad0.hit == 0

    vpn1 = _vpn(2, 0x50)
    tag1 = vpn1 >> 3
    s2_tag1 = (tag1 << 3) | (vpn1 & 0x7)
    base1 = 0x2234567
    await _fill(
        env, 1, 3, vpn1,
        s1_entry_tag=tag1, s1_entry_asid=0x11, s1_entry_vmid=0x21,
        s1_entry_level=2, s2_entry_level=0, s1_entry_n=0, s2_entry_n=0,
        s1_entry_v=1, s1_entry_perm_r=1, s1_entry_perm_w=1, s1_entry_perm_x=1,
        s1_pf=1, s1_af=0, s1_valididx=0xFF, s1_pteidx=0xFF,
        s2_entry_tag=s2_tag1, s2_entry_ppn=base1,
    )
    _, _, exp1 = _mode3_expected(
        s1_level=2, s2_level=0, s1_n=0, s2_n=0, s1_pf=1, s1_v=1, s1_rwx=1,
        s2_entry_ppn=base1, s2_entry_tag=s2_tag1, vpn=vpn1,
    )
    obs1 = await _probe(
        env, vpn1, 3, asid=0x11, vmid=0x21,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs1.hit == 1 and obs1.ppn == exp1
    alt1 = vpn1 ^ (1 << 9)
    _, _, exp1b = _mode3_expected(
        s1_level=2, s2_level=0, s1_n=0, s2_n=0, s1_pf=1, s1_v=1, s1_rwx=1,
        s2_entry_ppn=base1, s2_entry_tag=s2_tag1, vpn=alt1,
    )
    alt_obs1 = await _probe(
        env, alt1, 3, asid=0x11, vmid=0x21,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert alt_obs1.hit == 1 and alt_obs1.ppn == exp1b

    vpn2 = _vpn(3, 0x60)
    tag2 = vpn2 >> 3
    s2_tag2 = (tag2 << 3) | (vpn2 & 0x7)
    base2 = 0x3234567
    await _fill(
        env, 2, 3, vpn2,
        s1_entry_tag=tag2, s1_entry_asid=0x12, s1_entry_vmid=0x22,
        s1_entry_level=3, s2_entry_level=0, s1_entry_n=0, s2_entry_n=0,
        s1_entry_v=1, s1_entry_perm_r=1, s1_entry_perm_w=1, s1_entry_perm_x=1,
        s1_pf=0, s1_af=1, s1_valididx=0xFF, s1_pteidx=0xFF,
        s2_entry_tag=s2_tag2, s2_entry_ppn=base2,
    )
    _, _, exp2 = _mode3_expected(
        s1_level=3, s2_level=0, s1_n=0, s2_n=0, s1_af=1, s1_v=1, s1_rwx=1,
        s2_entry_ppn=base2, s2_entry_tag=s2_tag2, vpn=vpn2,
    )
    obs2 = await _probe(
        env, vpn2, 3, asid=0x12, vmid=0x22,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs2.hit == 1 and obs2.ppn == exp2
    alt2 = vpn2 ^ (1 << 18)
    _, _, exp2b = _mode3_expected(
        s1_level=3, s2_level=0, s1_n=0, s2_n=0, s1_af=1, s1_v=1, s1_rwx=1,
        s2_entry_ppn=base2, s2_entry_tag=s2_tag2, vpn=alt2,
    )
    alt_obs2 = await _probe(
        env, alt2, 3, asid=0x12, vmid=0x22,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert alt_obs2.hit == 1 and alt_obs2.ppn == exp2b

    vpn3 = _vpn(4, 0x70)
    tag3 = vpn3 >> 3
    s2_tag3 = (tag3 << 3) | (vpn3 & 0x7)
    base3 = 0x4234567
    await _fill(
        env, 3, 3, vpn3,
        s1_entry_tag=tag3, s1_entry_asid=0x13, s1_entry_vmid=0x23,
        s1_entry_level=2, s2_entry_level=0, s1_entry_n=0, s2_entry_n=0,
        s1_entry_v=0, s1_entry_perm_r=0, s1_entry_perm_w=0, s1_entry_perm_x=0,
        s1_pf=0, s1_af=0, s2_gpf=1, s2_gaf=0,
        s1_valididx=0xFF, s1_pteidx=0xFF,
        s2_entry_tag=s2_tag3, s2_entry_ppn=base3,
    )
    _, _, exp3 = _mode3_expected(
        s1_level=2, s2_level=0, s1_n=0, s2_n=0, s2_gpf=1,
        s1_v=0, s1_rwx=0, s2_entry_ppn=base3, s2_entry_tag=s2_tag3, vpn=vpn3,
    )
    obs3 = await _probe(
        env, vpn3, 3, asid=0x13, vmid=0x23,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs3.hit == 1 and obs3.ppn == exp3
    alt3 = vpn3 ^ (1 << 9)
    _, _, exp3b = _mode3_expected(
        s1_level=2, s2_level=0, s1_n=0, s2_n=0, s2_gpf=1,
        s1_v=0, s1_rwx=0, s2_entry_ppn=base3, s2_entry_tag=s2_tag3, vpn=alt3,
    )
    alt_obs3 = await _probe(
        env, alt3, 3, asid=0x13, vmid=0x23,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert alt_obs3.hit == 1 and alt_obs3.ppn == exp3b
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-FILL-MODE3")
async def test_fill_mode3_n_combine(uca_tlbfa_env, ut_check):
    """M-MODE3-N-COMBINE: stored N combines both stages and their levels."""
    env = uca_tlbfa_env
    unit = "M-MODE3-N-COMBINE"

    vpn0 = _vpn(1, 0x1A)
    tag0 = vpn0 >> 3
    s2_tag0 = (tag0 << 3) | (vpn0 & 0x7)
    base0 = 0x1111110
    await _fill(
        env, 0, 3, vpn0,
        s1_entry_tag=tag0, s1_entry_asid=0x10, s1_entry_vmid=0x30,
        s1_entry_level=0, s2_entry_level=1, s1_entry_n=1, s2_entry_n=0,
        s1_entry_v=1, s1_entry_perm_r=1, s1_entry_perm_w=1, s1_entry_perm_x=1,
        s1_valididx=0, s1_pteidx=0,
        s2_entry_tag=s2_tag0, s2_entry_ppn=base0,
    )
    _, _, exp0 = _mode3_expected(
        s1_level=0, s2_level=1, s1_n=1, s2_n=0, s1_v=1, s1_rwx=1,
        s2_entry_ppn=base0, s2_entry_tag=s2_tag0, vpn=vpn0,
    )
    obs0 = await _probe(
        env, vpn0, 3, asid=0x10, vmid=0x30,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs0.hit == 1 and obs0.ppn == exp0
    alt0 = (vpn0 & ~0xF) | 0x5
    _, _, exp0b = _mode3_expected(
        s1_level=0, s2_level=1, s1_n=1, s2_n=0, s1_v=1, s1_rwx=1,
        s2_entry_ppn=base0, s2_entry_tag=s2_tag0, vpn=alt0,
    )
    alt_obs0 = await _probe(
        env, alt0, 3, asid=0x10, vmid=0x30,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert alt_obs0.hit == 1 and alt_obs0.ppn == exp0b

    vpn1 = _vpn(2, 0x40)
    tag1 = vpn1 >> 3
    s2_tag1 = (tag1 << 3) | (vpn1 & 0x7)
    base1 = 0x2222220
    await _fill(
        env, 1, 3, vpn1,
        s1_entry_tag=tag1, s1_entry_asid=0x11, s1_entry_vmid=0x31,
        s1_entry_level=0, s2_entry_level=0, s1_entry_n=1, s2_entry_n=0,
        s1_entry_v=1, s1_entry_perm_r=1, s1_entry_perm_w=1, s1_entry_perm_x=1,
        s1_valididx=1 << (vpn1 & 0x7), s1_pteidx=1 << (vpn1 & 0x7),
        s2_entry_tag=s2_tag1, s2_entry_ppn=base1,
    )
    _, _, exp1 = _mode3_expected(
        s1_level=0, s2_level=0, s1_n=1, s2_n=0, s1_v=1, s1_rwx=1,
        s2_entry_ppn=base1, s2_entry_tag=s2_tag1, vpn=vpn1,
    )
    obs1 = await _probe(
        env, vpn1, 3, asid=0x11, vmid=0x31,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs1.hit == 1 and obs1.ppn == exp1
    miss1 = await _probe(env, vpn1 | 1, 3, asid=0x11, vmid=0x31, units={"read": unit})
    assert miss1.hit == 0

    vpn2 = _vpn(3, 0x50)
    tag2 = vpn2 >> 3
    s2_tag2 = (tag2 << 3) | (vpn2 & 0x7)
    base2 = 0x3333330
    await _fill(
        env, 2, 3, vpn2,
        s1_entry_tag=tag2, s1_entry_asid=0x12, s1_entry_vmid=0x32,
        s1_entry_level=1, s2_entry_level=0, s1_entry_n=0, s2_entry_n=1,
        s1_entry_v=1, s1_entry_perm_r=1, s1_entry_perm_w=1, s1_entry_perm_x=1,
        s1_valididx=0, s1_pteidx=0,
        s2_entry_tag=s2_tag2, s2_entry_ppn=base2,
    )
    _, _, exp2 = _mode3_expected(
        s1_level=1, s2_level=0, s1_n=0, s2_n=1, s1_v=1, s1_rwx=1,
        s2_entry_ppn=base2, s2_entry_tag=s2_tag2, vpn=vpn2,
    )
    obs2 = await _probe(
        env, vpn2, 3, asid=0x12, vmid=0x32,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs2.hit == 1 and obs2.ppn == exp2
    alt2 = (vpn2 & ~0xF) | 0x9
    _, _, exp2b = _mode3_expected(
        s1_level=1, s2_level=0, s1_n=0, s2_n=1, s1_v=1, s1_rwx=1,
        s2_entry_ppn=base2, s2_entry_tag=s2_tag2, vpn=alt2,
    )
    alt_obs2 = await _probe(
        env, alt2, 3, asid=0x12, vmid=0x32,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert alt_obs2.hit == 1 and alt_obs2.ppn == exp2b

    vpn3 = _vpn(4, 0x60)
    tag3 = vpn3 >> 3
    s2_tag3 = (tag3 << 3) | (vpn3 & 0x7)
    base3 = 0x4444440
    await _fill(
        env, 3, 3, vpn3,
        s1_entry_tag=tag3, s1_entry_asid=0x13, s1_entry_vmid=0x33,
        s1_entry_level=1, s2_entry_level=1, s1_entry_n=1, s2_entry_n=1,
        s1_entry_v=1, s1_entry_perm_r=1, s1_entry_perm_w=1, s1_entry_perm_x=1,
        s1_valididx=0, s1_pteidx=0,
        s2_entry_tag=s2_tag3, s2_entry_ppn=base3,
    )
    _, _, exp3 = _mode3_expected(
        s1_level=1, s2_level=1, s1_n=1, s2_n=1, s1_v=1, s1_rwx=1,
        s2_entry_ppn=base3, s2_entry_tag=s2_tag3, vpn=vpn3,
    )
    obs3 = await _probe(
        env, vpn3, 3, asid=0x13, vmid=0x33,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs3.hit == 1 and obs3.ppn == exp3
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-FILL-MODE3")
async def test_fill_mode3_ppn_s2level(uca_tlbfa_env, ut_check):
    """M-MODE3-PPN-S2LEVEL: mode-3 PPN replacement uses s2 level/N."""
    env = uca_tlbfa_env
    unit = "M-MODE3-PPN-S2LEVEL"

    vpn0 = _vpn(1, 0x40)
    tag0 = vpn0 >> 3
    s2_tag0 = 0x155
    base0 = 0x1234000
    await _fill(
        env, 0, 3, vpn0,
        s1_entry_tag=tag0, s1_entry_asid=0x10, s1_entry_vmid=0x40,
        s1_entry_level=0, s2_entry_level=1, s1_entry_n=0, s2_entry_n=0,
        s1_entry_v=1, s1_entry_perm_r=1, s1_entry_perm_w=1, s1_entry_perm_x=1,
        s1_valididx=1 << (vpn0 & 0x7), s1_pteidx=1 << (vpn0 & 0x7),
        s2_entry_tag=s2_tag0, s2_entry_ppn=base0,
    )
    _, _, exp0 = _mode3_expected(
        s1_level=0, s2_level=1, s1_n=0, s2_n=0, s1_v=1, s1_rwx=1,
        s2_entry_ppn=base0, s2_entry_tag=s2_tag0, vpn=vpn0,
    )
    assert (exp0 & 0x1FF) == (s2_tag0 & 0x1FF)
    obs0 = await _probe(
        env, vpn0, 3, asid=0x10, vmid=0x40,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs0.hit == 1 and obs0.ppn == exp0

    vpn1 = _vpn(2, 0x50)
    tag1 = vpn1 >> 3
    s2_tag1 = 0x2A5A5
    base1 = 0x4000000
    await _fill(
        env, 1, 3, vpn1,
        s1_entry_tag=tag1, s1_entry_asid=0x11, s1_entry_vmid=0x41,
        s1_entry_level=1, s2_entry_level=2, s1_entry_n=0, s2_entry_n=0,
        s1_entry_v=1, s1_entry_perm_r=1, s1_entry_perm_w=1, s1_entry_perm_x=1,
        s1_valididx=0xFF, s1_pteidx=0xFF,
        s2_entry_tag=s2_tag1, s2_entry_ppn=base1,
    )
    _, _, exp1 = _mode3_expected(
        s1_level=1, s2_level=2, s1_n=0, s2_n=0, s1_v=1, s1_rwx=1,
        s2_entry_ppn=base1, s2_entry_tag=s2_tag1, vpn=vpn1,
    )
    assert (exp1 & 0x1FF) == (vpn1 & 0x1FF)
    assert ((exp1 >> 9) & 0x1FF) != 0
    obs1 = await _probe(
        env, vpn1, 3, asid=0x11, vmid=0x41,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs1.hit == 1 and obs1.ppn == exp1
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-FILL-MODE3")
async def test_fill_mode3_match_asid(uca_tlbfa_env, ut_check):
    """M-MODE3-MATCH-ASID: mode 3 matches s1 tag with vsatp ASID and VMID."""
    env = uca_tlbfa_env
    unit = "M-MODE3-MATCH-ASID"
    vpn = _vpn(1, 0x40)
    tag = vpn >> 3
    sub = vpn & 0x7
    tag_s2 = tag ^ (1 << 32)
    s2_tag = (tag_s2 << 3) | sub
    vpn_s2 = (tag_s2 << 3) | sub
    await _fill(
        env, 0, 3, vpn,
        s1_entry_tag=tag, s1_entry_asid=0x44, s1_entry_vmid=0x55,
        s1_entry_level=1, s2_entry_level=1, s1_entry_n=0, s2_entry_n=0,
        s1_entry_v=1, s1_entry_perm_r=1, s1_entry_perm_w=1, s1_entry_perm_x=1,
        s1_valididx=0xFF, s1_pteidx=0xFF,
        s2_entry_tag=s2_tag, s2_entry_ppn=0x999,
    )
    _, _, exp = _mode3_expected(
        s1_level=1, s2_level=1, s1_n=0, s2_n=0, s1_v=1, s1_rwx=1,
        s2_entry_ppn=0x999, s2_entry_tag=s2_tag, vpn=vpn,
    )
    hit = await _probe(
        env, vpn, 3,
        context=Context(vsatp_asid=0x44, satp_asid=0x77, hgatp_vmid=0x55),
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert hit.hit == 1 and hit.ppn == exp
    wrong_asid = await _probe(
        env, vpn, 3,
        context=Context(vsatp_asid=0x45, satp_asid=0x44, hgatp_vmid=0x55),
        units={"read": unit},
    )
    assert wrong_asid.hit == 0
    high_vmid = await _probe(
        env, vpn, 3,
        context=Context(vsatp_asid=0x44, satp_asid=0x44, hgatp_vmid=0x55 | (1 << 14)),
        units={"read": unit},
    )
    assert high_vmid.hit == 0
    wrong_vmid = await _probe(
        env, vpn, 3,
        context=Context(vsatp_asid=0x44, satp_asid=0x44, hgatp_vmid=0x56),
        units={"read": unit},
    )
    assert wrong_vmid.hit == 0
    wrong_tag = await _probe(
        env, vpn_s2, 3,
        context=Context(vsatp_asid=0x44, satp_asid=0x44, hgatp_vmid=0x55),
        units={"read": unit},
    )
    assert wrong_tag.hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-INPUT-SAMPLE")
async def test_input_sample_read(uca_tlbfa_env, ut_check):
    """M-INPUT-SAMPLE-READ: consecutive valid reads return per-edge results."""
    env = uca_tlbfa_env
    unit = "M-INPUT-SAMPLE-READ"
    vpn_a = _vpn(1, 0x40)
    vpn_b = _vpn(2, 0x50)
    low_a = (0, 1, 2, 3, 4, 5, 6, 7)
    low_b = (7, 6, 5, 4, 3, 2, 1, 0)
    await _fill(env, 5, 0, vpn_a, s1_entry_asid=0x10, s1_entry_ppn=0x111, s1_ppn_low=low_a)
    await _fill(
        env, 6, 1, vpn_b, s1_entry_asid=0x20, s1_entry_vmid=0x3,
        s1_entry_ppn=0x222, s1_ppn_low=low_b,
    )
    ctx_a = _ctx(0, asid=0x10)
    ctx_b = _ctx(1, asid=0x20, vmid=0x3)
    first = await _probe(
        env, vpn_a, 0, context=ctx_a,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert first.hit == 1 and first.multi_hit == 0
    assert first.ppn == _mode01_expected_ppn(0x111, 0, 0, low_a, vpn_a)
    second = await _probe(
        env, vpn_b, 1, context=ctx_b,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert second.hit == 1 and second.multi_hit == 0
    assert second.ppn == _mode01_expected_ppn(0x222, 0, 0, low_b, vpn_b)
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-INPUT-SAMPLE")
async def test_input_sample_idle(uca_tlbfa_env, ut_check):
    """M-INPUT-SAMPLE-IDLE: idle and read-invalid cycles add no new response."""
    env = uca_tlbfa_env
    unit = "M-INPUT-SAMPLE-IDLE"
    vpn = _vpn(3, 0x60)
    asid = 0x30
    low = (1, 2, 3, 4, 5, 6, 7, 0)
    await _fill(env, 8, 0, vpn, s1_entry_asid=asid, s1_entry_ppn=0x333, s1_ppn_low=low)
    hit_obs = await _probe(env, vpn, 0, asid=asid, units={"read": "M-INPUT-SAMPLE-READ"})
    assert hit_obs.hit == 1
    idle = await env.cycle(units={"read": unit, "touch": unit})
    assert idle.multi_hit == 0 and idle.touch_valid == 0
    invalid = await env.cycle(
        lookup=LookupRequest(valid=0, vpn=vpn, s2xlate=0),
        context=_ctx(0, asid=asid),
        units={"read": unit, "touch": unit},
    )
    assert invalid.multi_hit == 0 and invalid.touch_valid == 0
    ut_check(unit, expected=0, actual=invalid.multi_hit)
    after = await env.cycle(units={"read": unit, "touch": unit})
    assert after.multi_hit == 0 and after.touch_valid == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-INPUT-SAMPLE")
async def test_input_sample_context(uca_tlbfa_env, ut_check):
    """M-INPUT-SAMPLE-CONTEXT: realtime context applies to each edge."""
    env = uca_tlbfa_env
    unit = "M-INPUT-SAMPLE-CONTEXT"
    vpn0 = _vpn(4, 0x70)
    vpn1 = _vpn(5, 0x80)
    low = (0, 1, 2, 3, 4, 5, 6, 7)
    await _fill(env, 9, 0, vpn0, s1_entry_asid=0x40, s1_entry_ppn=0x444, s1_ppn_low=low)
    await _fill(
        env, 10, 1, vpn1, s1_entry_asid=0x50, s1_entry_vmid=0x7,
        s1_entry_ppn=0x555, s1_ppn_low=low,
    )
    hit0 = await _probe(
        env, vpn0, 0,
        context=Context(satp_asid=0x40, vsatp_asid=0x1, hgatp_vmid=0x1),
        units={"read": unit, "payload": unit},
    )
    assert hit0.hit == 1
    miss0 = await _probe(
        env, vpn0, 0,
        context=Context(satp_asid=0x41, vsatp_asid=0x40, hgatp_vmid=0x0),
        units={"read": unit},
    )
    assert miss0.hit == 0
    hit1 = await _probe(
        env, vpn1, 1,
        context=Context(satp_asid=0x50, vsatp_asid=0x50, hgatp_vmid=0x7),
        units={"read": unit, "payload": unit},
    )
    assert hit1.hit == 1
    miss1 = await _probe(
        env, vpn1, 1,
        context=Context(satp_asid=0x50, vsatp_asid=0x51, hgatp_vmid=0x7),
        units={"read": unit},
    )
    assert miss1.hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-INPUT-SAMPLE")
async def test_input_sample_fillsfence(uca_tlbfa_env, ut_check):
    """M-INPUT-SAMPLE-FILLSFENCE: fill and sfence act only on valid edges."""
    env = uca_tlbfa_env
    unit = "M-INPUT-SAMPLE-FILLSFENCE"
    vpn_a = _vpn(6, 0x90)
    vpn_b = _vpn(7, 0xA0)
    asid = 0x60
    low = (2, 3, 4, 5, 6, 7, 0, 1)
    empty_fill = _fill_req(
        20, 0, vpn_a, s1_entry_asid=asid, s1_entry_ppn=0x666,
        s1_ppn_low=low, valid=0,
    )
    await env.cycle(fill=empty_fill, context=Context(), pf_clear=0, units={"touch": unit})
    miss = await _probe(env, vpn_a, 0, asid=asid, units={"read": unit})
    assert miss.hit == 0
    fill_cycle = await env.cycle(
        fill=_fill_req(20, 0, vpn_a, s1_entry_asid=asid, s1_entry_ppn=0x666, s1_ppn_low=low),
        context=Context(),
        pf_clear=0,
        units={"touch": unit},
    )
    assert fill_cycle.touch_valid == 1 and fill_cycle.touch_bits == 20
    hit = await _probe(
        env, vpn_a, 0, asid=asid,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert hit.hit == 1
    assert hit.ppn == _mode01_expected_ppn(0x666, 0, 0, low, vpn_a)
    await _fill(env, 21, 0, vpn_b, s1_entry_asid=asid ^ 1, s1_entry_ppn=0x777, s1_ppn_low=low)
    fence_cycle = await env.cycle(
        sfence=SfenceRequest(valid=1, hg=0, hv=0, rs1=1, rs2=0, addr=0, id=asid),
        context=Context(),
        pf_clear=0,
    )
    assert fence_cycle.touch_valid == 0
    cleared = await _probe(env, vpn_a, 0, asid=asid, units={"read": unit})
    kept = await _probe(env, vpn_b, 0, asid=asid ^ 1, units={"read": unit, "payload": unit})
    assert cleared.hit == 0 and kept.hit == 1
    await env.cycle(
        sfence=SfenceRequest(valid=0, hg=1, hv=1, rs1=1, rs2=0, addr=0, id=asid ^ 1),
        context=Context(),
        pf_clear=0,
    )
    still = await _probe(env, vpn_b, 0, asid=asid ^ 1, units={"read": unit})
    assert still.hit == 1

    # Single edge with lookup, fill and fence all valid: the same-edge read is
    # not masked by the fence, the fence clears the old way, the write does not
    # validate an old-invalid way, and the write touch wins the notification.
    vpn_c = _vpn(1, 0xB0)
    asid_c = 0x61
    combined = await env.cycle(
        fill=_fill_req(
            22, 0, vpn_c, s1_entry_asid=asid_c, s1_entry_ppn=0x888, s1_ppn_low=low,
        ),
        lookup=LookupRequest(valid=1, vpn=vpn_b, s2xlate=0),
        sfence=SfenceRequest(valid=1, hg=0, hv=0, rs1=1, rs2=0, addr=0, id=asid ^ 1),
        context=_ctx(0, asid=asid ^ 1),
        pf_clear=0,
        units={"read": unit, "payload": unit, "ppn": unit, "touch": unit},
    )
    assert combined.hit == 1 and combined.multi_hit == 0
    assert combined.ppn == _mode01_expected_ppn(0x777, 0, 0, low, vpn_b)
    assert combined.touch_valid == 1 and combined.touch_bits == 22
    cleared_b = await _probe(env, vpn_b, 0, asid=asid ^ 1, units={"read": unit})
    new_c = await _probe(env, vpn_c, 0, asid=asid_c, units={"read": unit})
    assert cleared_b.hit == 0 and new_c.hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-MATCH-CONTEXT")
async def test_match_context_asid(uca_tlbfa_env, ut_check):
    """M-MATCH-CONTEXT-ASID: main/virtual ASID, global skip and mode-2 skip."""
    env = uca_tlbfa_env
    unit = "M-MATCH-CONTEXT-ASID"
    vpn0 = _vpn(1, 0x100)
    vpn_g0 = _vpn(3, 0x120)
    vpn1 = _vpn(4, 0x130)
    vpn_g1 = _vpn(5, 0x140)
    vpn2 = _vpn(6, 0x150)
    vpn3 = _vpn(7, 0x160)
    await _fill(env, 0, 0, vpn0, s1_entry_asid=0x10)
    await _fill(env, 1, 0, vpn_g0, s1_entry_asid=0x12, s1_entry_perm_g=1)
    await _fill(env, 2, 1, vpn1, s1_entry_asid=0x20, s1_entry_vmid=5)
    await _fill(env, 3, 1, vpn_g1, s1_entry_asid=0x21, s1_entry_vmid=5, s1_entry_perm_g=1)
    await _fill(env, 4, 2, vpn2, s1_entry_asid=0x99, s2_entry_vmid=5)
    await _fill(env, 5, 3, vpn3, s1_entry_asid=0x30, s1_entry_vmid=6)

    obs = await _probe(
        env, vpn0, 0,
        context=Context(satp_asid=0x10, vsatp_asid=0x999, hgatp_vmid=0x999),
        units={"read": unit, "payload": unit},
    )
    assert obs.hit == 1
    obs = await _probe(
        env, vpn0, 0,
        context=Context(satp_asid=0x11, vsatp_asid=0x10, hgatp_vmid=0x0),
        units={"read": unit},
    )
    assert obs.hit == 0
    obs = await _probe(
        env, vpn_g0, 0,
        context=Context(satp_asid=0x99, vsatp_asid=0x99, hgatp_vmid=0x0),
        units={"read": unit, "payload": unit},
    )
    assert obs.hit == 1
    obs = await _probe(
        env, vpn1, 1,
        context=Context(satp_asid=0x77, vsatp_asid=0x20, hgatp_vmid=5),
        units={"read": unit, "payload": unit},
    )
    assert obs.hit == 1
    obs = await _probe(
        env, vpn1, 1,
        context=Context(satp_asid=0x20, vsatp_asid=0x21, hgatp_vmid=5),
        units={"read": unit},
    )
    assert obs.hit == 0
    obs = await _probe(
        env, vpn_g1, 1,
        context=Context(satp_asid=0x99, vsatp_asid=0x99, hgatp_vmid=5),
        units={"read": unit, "payload": unit},
    )
    assert obs.hit == 1
    obs = await _probe(
        env, vpn2, 2,
        context=Context(satp_asid=0x11, vsatp_asid=0x22, hgatp_vmid=5),
        units={"read": unit, "payload": unit},
    )
    assert obs.hit == 1
    obs = await _probe(
        env, vpn3, 3,
        context=Context(satp_asid=0x77, vsatp_asid=0x30, hgatp_vmid=6),
        units={"read": unit, "payload": unit},
    )
    assert obs.hit == 1
    obs = await _probe(
        env, vpn3, 3,
        context=Context(satp_asid=0x30, vsatp_asid=0x31, hgatp_vmid=6),
        units={"read": unit},
    )
    assert obs.hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-MATCH-CONTEXT")
async def test_match_context_vmid(uca_tlbfa_env, ut_check):
    """M-MATCH-CONTEXT-VMID: mode-0 skips VMID; non-zero modes zero-extend."""
    env = uca_tlbfa_env
    unit = "M-MATCH-CONTEXT-VMID"
    vpn0 = _vpn(1, 0x100)
    vpn1 = _vpn(2, 0x110)
    vpn2 = _vpn(3, 0x120)
    vpn3 = _vpn(4, 0x130)
    await _fill(env, 0, 0, vpn0, s1_entry_asid=0x10)
    await _fill(env, 1, 1, vpn1, s1_entry_asid=0x20, s1_entry_vmid=5)
    await _fill(env, 2, 2, vpn2, s2_entry_vmid=5)
    await _fill(env, 3, 3, vpn3, s1_entry_asid=0x30, s1_entry_vmid=6)

    obs = await _probe(
        env, vpn0, 0,
        context=Context(satp_asid=0x10, hgatp_vmid=0xFFFF),
        units={"read": unit, "payload": unit},
    )
    assert obs.hit == 1
    for vmid, expected in ((5, 1), (6, 0), (5 | (0b11 << 14), 0)):
        obs = await _probe(
            env, vpn1, 1,
            context=Context(vsatp_asid=0x20, hgatp_vmid=vmid),
            units={"read": unit, "payload": unit} if expected else {"read": unit},
        )
        assert obs.hit == expected
    for vmid, expected in ((5, 1), (6, 0), (5 | (0b11 << 14), 0)):
        obs = await _probe(
            env, vpn2, 2,
            context=Context(satp_asid=0x1, vsatp_asid=0x2, hgatp_vmid=vmid),
            units={"read": unit, "payload": unit} if expected else {"read": unit},
        )
        assert obs.hit == expected
    for vmid, expected in ((6, 1), (5, 0)):
        obs = await _probe(
            env, vpn3, 3,
            context=Context(vsatp_asid=0x30, hgatp_vmid=vmid),
            units={"read": unit, "payload": unit} if expected else {"read": unit},
        )
        assert obs.hit == expected
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-MATCH-CONTEXT")
async def test_match_context_switch(uca_tlbfa_env, ut_check):
    """M-MATCH-CONTEXT-SWITCH: adjacent reads switch context without crosstalk."""
    env = uca_tlbfa_env
    unit = "M-MATCH-CONTEXT-SWITCH"
    vpn_s = _vpn(1, 0x200)
    low_a = (0, 1, 2, 3, 4, 5, 6, 7)
    low_b = (7, 6, 5, 4, 3, 2, 1, 0)
    await _fill(env, 0, 0, vpn_s, s1_entry_asid=0x40, s1_entry_ppn=0x111, s1_ppn_low=low_a)
    await _fill(env, 1, 0, vpn_s, s1_entry_asid=0x41, s1_entry_ppn=0x222, s1_ppn_low=low_b)
    exp_a = _mode01_expected_ppn(0x111, 0, 0, low_a, vpn_s)
    exp_b = _mode01_expected_ppn(0x222, 0, 0, low_b, vpn_s)
    obs = await _probe(env, vpn_s, 0, asid=0x40, units={"read": unit, "payload": unit, "ppn": unit})
    assert obs.hit == 1 and obs.ppn == exp_a
    obs = await _probe(env, vpn_s, 0, asid=0x41, units={"read": unit, "payload": unit, "ppn": unit})
    assert obs.hit == 1 and obs.ppn == exp_b
    obs = await _probe(env, vpn_s, 0, asid=0x42, units={"read": unit})
    assert obs.hit == 0
    obs = await _probe(env, vpn_s, 0, asid=0x40, units={"read": unit, "payload": unit, "ppn": unit})
    assert obs.hit == 1 and obs.ppn == exp_a

    vpn2 = _vpn(2, 0x210)
    low_c = (1, 0, 2, 3, 4, 5, 6, 7)
    low_d = (2, 1, 0, 3, 4, 5, 6, 7)
    await _fill(env, 2, 1, vpn2, s1_entry_asid=0x50, s1_entry_vmid=5, s1_entry_ppn=0x333, s1_ppn_low=low_c)
    await _fill(env, 3, 1, vpn2, s1_entry_asid=0x50, s1_entry_vmid=6, s1_entry_ppn=0x444, s1_ppn_low=low_d)
    exp_c = _mode01_expected_ppn(0x333, 0, 0, low_c, vpn2)
    exp_d = _mode01_expected_ppn(0x444, 0, 0, low_d, vpn2)
    obs = await _probe(
        env, vpn2, 1,
        context=Context(vsatp_asid=0x50, hgatp_vmid=5),
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs.hit == 1 and obs.ppn == exp_c
    obs = await _probe(
        env, vpn2, 1,
        context=Context(vsatp_asid=0x50, hgatp_vmid=6),
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs.hit == 1 and obs.ppn == exp_d
    obs = await _probe(
        env, vpn2, 1,
        context=Context(vsatp_asid=0x50, hgatp_vmid=7),
        units={"read": unit},
    )
    assert obs.hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-MATCH-SUBENTRY")
async def test_match_subentry_valid(uca_tlbfa_env, ut_check):
    """M-MATCH-SUBENTRY-VALID: subentry bitmap and superpage/N all-valid."""
    env = uca_tlbfa_env
    unit = "M-MATCH-SUBENTRY-VALID"
    low = (0, 1, 2, 3, 4, 5, 6, 7)
    body = 0x123
    base = _vpn(1, 0x100)
    await _fill(
        env, 0, 0, base,
        s1_entry_asid=0x10, s1_entry_ppn=body, s1_ppn_low=low,
        s1_valididx=1 << 3, s1_pteidx=0,
    )
    miss0 = await _probe(env, base, 0, asid=0x10, units={"read": unit})
    assert miss0.hit == 0
    vpn_sub3 = base | 3
    hit3 = await _probe(
        env, vpn_sub3, 0, asid=0x10,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert hit3.hit == 1
    assert hit3.ppn == _mode01_expected_ppn(body, 0, 0, low, vpn_sub3)

    vpn2 = _vpn(2, 0x110)
    await _fill(
        env, 1, 0, vpn2,
        s1_entry_asid=0x10, s1_entry_level=1,
        s1_entry_ppn=body, s1_ppn_low=low,
        s1_valididx=0, s1_pteidx=0,
    )
    hit_super = await _probe(
        env, vpn2 | 7, 0, asid=0x10,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert hit_super.hit == 1
    assert hit_super.ppn == _mode01_expected_ppn(body, 1, 0, low, vpn2 | 7)

    vpn3 = _vpn(3, 0x120)
    await _fill(
        env, 2, 0, vpn3,
        s1_entry_asid=0x10, s1_entry_n=1,
        s1_entry_ppn=body, s1_ppn_low=low,
        s1_valididx=0, s1_pteidx=0,
    )
    hit_n = await _probe(
        env, vpn3 | 5, 0, asid=0x10,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert hit_n.hit == 1
    assert hit_n.ppn == _mode01_expected_ppn(body, 0, 1, low, vpn3 | 5)
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-MATCH-SUBENTRY")
async def test_match_subentry_pteidx(uca_tlbfa_env, ut_check):
    """M-MATCH-PTEIDX: mode 2/3 level-0 non-N requires matching pteidx bit."""
    env = uca_tlbfa_env
    unit = "M-MATCH-PTEIDX"
    base = _vpn(1, 0x100)
    tag = base >> 3
    s2_tag = (tag << 3) | (base & 0x7)
    await _fill(
        env, 0, 3, base,
        s1_entry_tag=tag, s1_entry_asid=0x20, s1_entry_vmid=3,
        s1_entry_level=0, s2_entry_level=0, s1_entry_n=0, s2_entry_n=0,
        s1_entry_v=1, s1_entry_perm_r=1, s1_entry_perm_w=1, s1_entry_perm_x=1,
        s1_valididx=0xFF, s1_pteidx=1 << (base & 0x7),
        s2_entry_tag=s2_tag, s2_entry_ppn=0x456,
    )
    _, _, exp = _mode3_expected(
        s1_level=0, s2_level=0, s1_n=0, s2_n=0, s1_v=1, s1_rwx=1,
        s2_entry_ppn=0x456, s2_entry_tag=s2_tag, vpn=base,
    )
    hit = await _probe(
        env, base, 3, asid=0x20, vmid=3,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert hit.hit == 1 and hit.ppn == exp
    for sub in (1, 2):
        miss = await _probe(
            env, (base & ~0x7) | sub, 3, asid=0x20, vmid=3, units={"read": unit}
        )
        assert miss.hit == 0

    base2 = _vpn(2, 0x110)
    vpn2 = (base2 & ~0x7) | 2
    tag2 = vpn2 >> 3
    s2_tag2 = (tag2 << 3) | 2
    await _fill(
        env, 1, 2, vpn2,
        s2_entry_tag=s2_tag2, s2_entry_vmid=4,
        s2_entry_level=0, s2_entry_n=0, s2_entry_ppn=0x789,
    )
    hit2 = await _probe(
        env, vpn2, 2, vmid=4,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert hit2.hit == 1
    assert hit2.ppn == _mode23_expected_ppn(0x789, s2_tag2, 0, 0, vpn2)
    miss2 = await _probe(
        env, (base2 & ~0x7) | 3, 2, vmid=4, units={"read": unit}
    )
    assert miss2.hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-MATCH-SUBENTRY")
async def test_match_subentry_level_width(uca_tlbfa_env, ut_check):
    """M-MATCH-LEVEL-WIDTH: graded tag width and zero-level N boundary bit."""
    env = uca_tlbfa_env
    unit = "M-MATCH-LEVEL-WIDTH"
    low = (0, 1, 2, 3, 4, 5, 6, 7)
    body = 0x123
    cases = [
        (0, 0, _vpn(1, 0x100), 0x111, [(0, 1), (8, 0), (3, 0)]),
        (0, 1, _vpn(2, 0x100), 0x222, [(0, 1), (3, 1), (4, 0)]),
        (1, 0, _vpn(3, 0x100), 0x333, [(0, 1), (8, 1), (9, 0)]),
        (2, 0, _vpn(4, 0x100), 0x444, [(0, 1), (17, 1), (18, 0)]),
        (3, 0, _vpn(5, 0x100), 0x555, [(0, 1), (26, 1), (27, 0)]),
    ]
    for idx, (level, n, vpn, body_i, checks) in enumerate(cases):
        await _fill(
            env, idx, 0, vpn,
            s1_entry_asid=0x10, s1_entry_level=level, s1_entry_n=n,
            s1_entry_ppn=body_i, s1_ppn_low=low,
            s1_valididx=0xFF, s1_pteidx=0xFF,
        )
        for bit, expected_hit in checks:
            query = vpn if bit == 0 else vpn ^ (1 << bit)
            units = (
                {"read": unit, "payload": unit, "ppn": unit}
                if expected_hit
                else {"read": unit}
            )
            obs = await _probe(env, query, 0, asid=0x10, units=units)
            assert obs.hit == expected_hit, (level, n, bit, query)
            if expected_hit:
                assert obs.ppn == _mode01_expected_ppn(body_i, level, n, low, query)
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-MATCH-REJECT-CONFLICT")
async def test_match_sameway_mask(uca_tlbfa_env, ut_check):
    """M-MATCH-SAMEWAY-MASK: same-edge write way excluded, no bypass."""
    env = uca_tlbfa_env
    unit = "M-MATCH-SAMEWAY-MASK"
    low = (0, 1, 2, 3, 4, 5, 6, 7)
    vpn_old = _vpn(1, 0x100)
    vpn_new = _vpn(1, 0x110)
    vpn_new2 = _vpn(1, 0x120)
    await _fill(env, 0, 0, vpn_old, s1_entry_asid=0x10, s1_entry_ppn=0x111, s1_ppn_low=low)
    ctx = _ctx(0, asid=0x10)

    bypass = await env.cycle(
        fill=_fill_req(0, 0, vpn_new, s1_entry_asid=0x10, s1_entry_ppn=0x222, s1_ppn_low=low),
        lookup=LookupRequest(valid=1, vpn=vpn_new, s2xlate=0),
        context=ctx,
        pf_clear=0,
        units={"read": unit},
    )
    assert bypass.hit == 0 and bypass.multi_hit == 0

    old_excluded = await env.cycle(
        fill=_fill_req(0, 0, vpn_new2, s1_entry_asid=0x10, s1_entry_ppn=0x333, s1_ppn_low=low),
        lookup=LookupRequest(valid=1, vpn=vpn_new, s2xlate=0),
        context=ctx,
        pf_clear=0,
        units={"read": unit},
    )
    assert old_excluded.hit == 0 and old_excluded.multi_hit == 0

    old_probe = await _probe(env, vpn_new, 0, asid=0x10, units={"read": unit})
    assert old_probe.hit == 0
    new_probe = await _probe(
        env, vpn_new2, 0, asid=0x10,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert new_probe.hit == 1
    assert new_probe.ppn == _mode01_expected_ppn(0x333, 0, 0, low, vpn_new2)
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-MATCH-REJECT-CONFLICT")
async def test_match_multihit(uca_tlbfa_env, ut_check):
    """M-MATCH-MULTIHIT: two matching ways set conflict and clear hit."""
    env = uca_tlbfa_env
    unit = "M-MATCH-MULTIHIT"
    low = (0, 1, 2, 3, 4, 5, 6, 7)
    vpn = _vpn(1, 0x100)
    await _fill(env, 0, 0, vpn, s1_entry_asid=0x10, s1_entry_ppn=0x111, s1_ppn_low=low, s1_valididx=1)
    await _fill(env, 1, 0, vpn, s1_entry_asid=0x10, s1_entry_ppn=0x222, s1_ppn_low=low, s1_valididx=1)
    conflict = await _probe(env, vpn, 0, asid=0x10, units={"read": unit})
    assert conflict.multi_hit == 1 and conflict.hit == 0
    idle0 = await env.cycle(units={"read": unit, "touch": unit})
    assert idle0.multi_hit == 0 and idle0.touch_valid == 0

    # Mode 1 multihit: two ways matching virtual ASID and VMID.
    vpn1 = _vpn(2, 0x110)
    await _fill(
        env, 2, 1, vpn1, s1_entry_asid=0x20, s1_entry_vmid=0x3,
        s1_entry_ppn=0x333, s1_ppn_low=low, s1_valididx=1,
    )
    await _fill(
        env, 3, 1, vpn1, s1_entry_asid=0x20, s1_entry_vmid=0x3,
        s1_entry_ppn=0x444, s1_ppn_low=low, s1_valididx=1,
    )
    conflict1 = await _probe(env, vpn1, 1, asid=0x20, vmid=0x3, units={"read": unit})
    assert conflict1.multi_hit == 1 and conflict1.hit == 0
    idle1 = await env.cycle(units={"read": unit, "touch": unit})
    assert idle1.multi_hit == 0 and idle1.touch_valid == 0

    # Mode 2 multihit: two ways matching s2 tag and VMID.
    vpn2 = _vpn(3, 0x120)
    tag2 = vpn2 >> 3
    s2_tag2 = (tag2 << 3) | (vpn2 & 0x7)
    await _fill(
        env, 4, 2, vpn2, s2_entry_tag=s2_tag2, s2_entry_vmid=0x4,
        s2_entry_level=0, s2_entry_n=0, s2_entry_ppn=0x555,
    )
    await _fill(
        env, 5, 2, vpn2, s2_entry_tag=s2_tag2, s2_entry_vmid=0x4,
        s2_entry_level=0, s2_entry_n=0, s2_entry_ppn=0x666,
    )
    conflict2 = await _probe(env, vpn2, 2, vmid=0x4, units={"read": unit})
    assert conflict2.multi_hit == 1 and conflict2.hit == 0
    idle2 = await env.cycle(units={"read": unit, "touch": unit})
    assert idle2.multi_hit == 0 and idle2.touch_valid == 0

    # Mode 3 multihit: two ways matching s1 tag, virtual ASID and VMID.
    vpn3 = _vpn(4, 0x130)
    tag3 = vpn3 >> 3
    s2_tag3 = (tag3 << 3) | (vpn3 & 0x7)
    await _fill(
        env, 6, 3, vpn3, s1_entry_asid=0x30, s1_entry_vmid=0x5,
        s1_entry_level=0, s2_entry_level=0,
        s2_entry_tag=s2_tag3, s2_entry_ppn=0x777,
    )
    await _fill(
        env, 7, 3, vpn3, s1_entry_asid=0x30, s1_entry_vmid=0x5,
        s1_entry_level=0, s2_entry_level=0,
        s2_entry_tag=s2_tag3, s2_entry_ppn=0x888,
    )
    conflict3 = await _probe(env, vpn3, 3, asid=0x30, vmid=0x5, units={"read": unit})
    assert conflict3.multi_hit == 1 and conflict3.hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-MATCH-REJECT-CONFLICT")
async def test_match_conflict_next(uca_tlbfa_env, ut_check):
    """M-MATCH-CONFLICT-NEXT: post-conflict query checks H against M."""
    env = uca_tlbfa_env
    unit = "M-MATCH-CONFLICT-NEXT"
    low = (0, 1, 2, 3, 4, 5, 6, 7)
    vpn = _vpn(1, 0x100)
    await _fill(
        env, 0, 0, vpn, s1_entry_asid=0x10,
        s1_entry_ppn=0x111, s1_ppn_low=low, s1_valididx=0b11,
    )
    await _fill(
        env, 1, 0, vpn, s1_entry_asid=0x10,
        s1_entry_ppn=0x222, s1_ppn_low=low, s1_valididx=0b01,
    )
    q1 = await _probe(env, vpn, 0, asid=0x10, units={"read": unit})
    assert q1.multi_hit == 1 and q1.hit == 0
    q2 = await _probe(env, vpn | 1, 0, asid=0x10, units={"read": unit})
    assert q2.hit == 0 and q2.multi_hit == 0
    q3 = await _probe(env, vpn | 1, 0, asid=0x10, units={"read": unit})
    assert q3.hit == 0 and q3.multi_hit == 0

    vpn2 = _vpn(2, 0x110)
    await _fill(
        env, 10, 0, vpn2, s1_entry_asid=0x20,
        s1_entry_ppn=0x333, s1_ppn_low=low, s1_valididx=1,
    )
    await _fill(
        env, 11, 0, vpn2, s1_entry_asid=0x20,
        s1_entry_ppn=0x444, s1_ppn_low=low, s1_valididx=1,
    )
    c1 = await _probe(env, vpn2, 0, asid=0x20, units={"read": unit})
    assert c1.multi_hit == 1 and c1.hit == 0
    idle = await env.cycle(units={"read": unit, "touch": unit})
    assert idle.multi_hit == 0 and idle.touch_valid == 0
    after = await _probe(env, vpn2, 0, asid=0x20, units={"read": unit})
    assert after.hit == 0 and after.multi_hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-MATCH-REJECT-CONFLICT")
async def test_match_reject(uca_tlbfa_env, ut_check):
    """M-MATCH-REJECT: F/M rejection and empty selection never return a hit."""
    env = uca_tlbfa_env
    unit = "M-MATCH-REJECT"
    low = (0, 1, 2, 3, 4, 5, 6, 7)

    vpn_a = _vpn(1, 0x100)
    await _fill(
        env, 20, 0, vpn_a, s1_entry_asid=0x30,
        s1_entry_ppn=0x111, s1_ppn_low=low,
        s1_pf=1, fromHwPrefetch=1,
    )
    rej_hw = await _probe(env, vpn_a, 0, asid=0x30, units={"read": unit})
    assert rej_hw.hit == 0 and rej_hw.multi_hit == 0

    vpn_b = _vpn(2, 0x110)
    await _fill(
        env, 21, 0, vpn_b, s1_entry_asid=0x31,
        s1_entry_ppn=0x222, s1_ppn_low=low,
        s1_pf=1, fromHwPrefetch=0,
    )
    rej_refresh = await _probe(
        env, vpn_b, 0,
        context=Context(satp_asid=0x31, pfRefresh_enable=1),
        pf_clear=1,
        units={"read": unit},
    )
    assert rej_refresh.hit == 0 and rej_refresh.multi_hit == 0

    empty = await _probe(env, _vpn(3, 0x120), 0, asid=0x32, units={"read": unit})
    assert empty.hit == 0 and empty.multi_hit == 0

    vpn_d = _vpn(4, 0x130)
    await _fill(
        env, 30, 0, vpn_d, s1_entry_asid=0x33,
        s1_entry_ppn=0x333, s1_ppn_low=low, s1_valididx=0b11,
    )
    await _fill(
        env, 31, 0, vpn_d, s1_entry_asid=0x33,
        s1_entry_ppn=0x444, s1_ppn_low=low, s1_valididx=0b01,
    )
    conflict = await _probe(env, vpn_d, 0, asid=0x33, units={"read": unit})
    assert conflict.multi_hit == 1 and conflict.hit == 0
    rej_m = await _probe(env, vpn_d | 1, 0, asid=0x33, units={"read": unit})
    assert rej_m.hit == 0 and rej_m.multi_hit == 0

    # Mode 3 fault entry with prefetch source is rejected by F.
    vpn_e = _vpn(5, 0x140)
    tag_e = vpn_e >> 3
    s2_tag_e = (tag_e << 3) | (vpn_e & 0x7)
    await _fill(
        env, 40, 3, vpn_e,
        s1_entry_asid=0x34, s1_entry_vmid=0x9,
        s1_entry_level=0, s2_entry_level=0,
        s2_entry_tag=s2_tag_e, s2_entry_ppn=0x555,
        s2_gpf=1, fromHwPrefetch=1,
    )
    rej_mode3 = await _probe(env, vpn_e, 3, asid=0x34, vmid=0x9, units={"read": unit})
    assert rej_mode3.hit == 0 and rej_mode3.multi_hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-PPN-ATTR")
async def test_ppn_concat(uca_tlbfa_env, ut_check):
    """M-PPN-CONCAT: level/N PPN concatenation and VPN low-bit override."""
    env = uca_tlbfa_env
    unit = "M-PPN-CONCAT"
    low = (0, 1, 2, 3, 4, 5, 6, 7)
    cases = [
        (0, 0, 0, _vpn(1, 0x200), 0x1234567),
        (1, 0, 1, _vpn(2, 0x210), 0x7654321),
        (2, 1, 0, _vpn(3, 0x220), 0x1ABCDEF),
        (3, 2, 0, _vpn(4, 0x230), 0x2BCDEF1),
        (4, 3, 0, _vpn(5, 0x240), 0x3CDEF12),
    ]
    for way, level, n, vpn, body in cases:
        await _fill(
            env, way, 0, vpn,
            s1_entry_asid=0x10, s1_entry_level=level, s1_entry_n=n,
            s1_entry_ppn=body, s1_ppn_low=low,
            s1_valididx=0xFF, s1_pteidx=0xFF,
        )
        obs = await _probe(
            env, vpn, 0, asid=0x10,
            units={"read": unit, "payload": unit, "ppn": unit},
        )
        assert obs.hit == 1
        assert obs.ppn == _mode01_expected_ppn(body, level, n, low, vpn)
    base = _vpn(1, 0x200)
    sub_obs = []
    for sub in (1, 5, 7):
        q = (base & ~0x7) | sub
        obs = await _probe(
            env, q, 0, asid=0x10,
            units={"read": unit, "payload": unit, "ppn": unit},
        )
        assert obs.hit == 1
        assert obs.ppn == _mode01_expected_ppn(0x1234567, 0, 0, low, q)
        sub_obs.append(obs.ppn)
    assert len(set(sub_obs)) == 3
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-PPN-ATTR")
async def test_ppn_attr(uca_tlbfa_env, ut_check):
    """M-PPN-ATTR: pbmt/g_pbmt/perm/g_perm/s2xlate output fields."""
    env = uca_tlbfa_env
    unit = "M-PPN-ATTR"
    low = (0, 1, 2, 3, 4, 5, 6, 7)

    vpn0 = _vpn(1, 0x300)
    await _fill(
        env, 0, 0, vpn0,
        s1_entry_asid=0x10, s1_entry_ppn=0x111, s1_ppn_low=low,
        s1_entry_pbmt=1, s2_entry_pbmt=2,
        s1_entry_v=1, s1_entry_perm_d=0, s1_entry_perm_a=1,
        s1_entry_perm_g=0, s1_entry_perm_u=0, s1_entry_perm_x=1,
        s1_entry_perm_w=0, s1_entry_perm_r=1,
        s1_pf=1, s1_af=0, s2_gpf=0, s2_gaf=1,
        s2_entry_perm_d=1, s2_entry_perm_a=0, s2_entry_perm_x=0,
        s2_entry_perm_w=1, s2_entry_perm_r=0,
    )
    obs0 = await _probe(
        env, vpn0, 0, asid=0x10,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs0.hit == 1
    exp0 = {
        "pbmt": 1, "g_pbmt": 2,
        "perm_pf": 1, "perm_af": 0, "perm_v": 1, "perm_d": 0,
        "perm_a": 1, "perm_u": 0, "perm_x": 1, "perm_w": 0, "perm_r": 1,
        "g_perm_pf": 0, "g_perm_af": 1, "g_perm_d": 1, "g_perm_a": 0,
        "g_perm_x": 0, "g_perm_w": 1, "g_perm_r": 0, "s2xlate": 0,
    }
    for field, value in exp0.items():
        assert obs0.actual[field] == value, field

    vpn1 = _vpn(2, 0x310)
    await _fill(
        env, 1, 1, vpn1,
        s1_entry_asid=0x20, s1_entry_vmid=3,
        s1_entry_ppn=0x222, s1_ppn_low=low,
        s1_entry_pbmt=2, s2_entry_pbmt=0,
        s1_entry_v=1, s1_entry_perm_d=1, s1_entry_perm_a=0,
        s1_entry_perm_g=0, s1_entry_perm_u=1, s1_entry_perm_x=0,
        s1_entry_perm_w=1, s1_entry_perm_r=0,
        s1_pf=0, s1_af=1, s2_gpf=0, s2_gaf=0,
        s2_entry_perm_d=0, s2_entry_perm_a=1, s2_entry_perm_x=1,
        s2_entry_perm_w=0, s2_entry_perm_r=1,
    )
    obs1 = await _probe(
        env, vpn1, 1, asid=0x20, vmid=3,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs1.hit == 1
    exp1 = {
        "pbmt": 2, "g_pbmt": 0,
        "perm_pf": 0, "perm_af": 1, "perm_v": 1, "perm_d": 1,
        "perm_a": 0, "perm_u": 1, "perm_x": 0, "perm_w": 1, "perm_r": 0,
        "g_perm_pf": 0, "g_perm_af": 0, "g_perm_d": 0, "g_perm_a": 1,
        "g_perm_x": 1, "g_perm_w": 0, "g_perm_r": 1, "s2xlate": 1,
    }
    for field, value in exp1.items():
        assert obs1.actual[field] == value, field

    vpn2 = _vpn(3, 0x320)
    await _fill(
        env, 2, 2, vpn2,
        s1_entry_asid=0x99, s2_entry_vmid=4,
        s2_entry_ppn=0x333,
        s1_entry_pbmt=3, s2_entry_pbmt=1,
        s1_entry_v=1, s1_entry_perm_d=0, s1_entry_perm_a=0,
        s1_entry_perm_g=0, s1_entry_perm_u=1, s1_entry_perm_x=1,
        s1_entry_perm_w=0, s1_entry_perm_r=0,
        s1_pf=0, s1_af=0, s2_gpf=0, s2_gaf=1,
        s2_entry_perm_d=1, s2_entry_perm_a=1, s2_entry_perm_x=0,
        s2_entry_perm_w=0, s2_entry_perm_r=1,
    )
    obs2 = await _probe(
        env, vpn2, 2, context=Context(satp_asid=0x55, vsatp_asid=0x66, hgatp_vmid=4),
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs2.hit == 1
    exp2 = {
        "pbmt": 3, "g_pbmt": 1,
        "perm_pf": 0, "perm_af": 0, "perm_v": 1, "perm_d": 0,
        "perm_a": 0, "perm_u": 1, "perm_x": 1, "perm_w": 0, "perm_r": 0,
        "g_perm_pf": 0, "g_perm_af": 1, "g_perm_d": 1, "g_perm_a": 1,
        "g_perm_x": 0, "g_perm_w": 0, "g_perm_r": 1, "s2xlate": 2,
    }
    for field, value in exp2.items():
        assert obs2.actual[field] == value, field

    vpn3 = _vpn(4, 0x330)
    await _fill(
        env, 3, 3, vpn3,
        s1_entry_asid=0x30, s1_entry_vmid=5,
        s1_entry_level=1, s2_entry_level=1,
        s1_entry_ppn=0x444, s2_entry_ppn=0x555,
        s1_entry_pbmt=0, s2_entry_pbmt=3,
        s1_entry_v=1, s1_entry_perm_d=1, s1_entry_perm_a=0,
        s1_entry_perm_g=0, s1_entry_perm_u=0, s1_entry_perm_x=1,
        s1_entry_perm_w=1, s1_entry_perm_r=0,
        s1_pf=0, s1_af=1, s2_gpf=0, s2_gaf=0,
        s2_entry_perm_d=0, s2_entry_perm_a=1, s2_entry_perm_x=1,
        s2_entry_perm_w=0, s2_entry_perm_r=1,
    )
    obs3 = await _probe(
        env, vpn3, 3, asid=0x30, vmid=5,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert obs3.hit == 1
    exp3 = {
        "pbmt": 0, "g_pbmt": 3,
        "perm_pf": 0, "perm_af": 1, "perm_v": 1, "perm_d": 1,
        "perm_a": 0, "perm_u": 0, "perm_x": 1, "perm_w": 1, "perm_r": 0,
        "g_perm_pf": 0, "g_perm_af": 0, "g_perm_d": 0, "g_perm_a": 1,
        "g_perm_x": 1, "g_perm_w": 0, "g_perm_r": 1, "s2xlate": 3,
    }
    for field, value in exp3.items():
        assert obs3.actual[field] == value, field
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-TOUCH-RACE")
async def test_touch_read(uca_tlbfa_env, ut_check):
    """M-TOUCH-READ: read hit encodes way, no re-notify, miss silent."""
    env = uca_tlbfa_env
    unit = "M-TOUCH-READ"
    vpn = _vpn(1, 0x100)
    low = (0, 1, 2, 3, 4, 5, 6, 7)
    await _fill(env, 10, 0, vpn, s1_entry_asid=0x10, s1_entry_ppn=0x111, s1_ppn_low=low)
    hit = await _probe(env, vpn, 0, asid=0x10, units={"read": unit, "touch": unit})
    assert hit.hit == 1 and hit.touch_valid == 1 and hit.touch_bits == 10
    idle = await env.cycle(units={"touch": unit})
    assert idle.touch_valid == 0
    miss = await _probe(
        env, _vpn(1, 0x180), 0, asid=0x10, units={"read": unit, "touch": unit}
    )
    assert miss.hit == 0 and miss.touch_valid == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-TOUCH-RACE")
async def test_touch_write_invalid(uca_tlbfa_env, ut_check):
    """M-TOUCH-WRITE-INVALID: write-invalid produces no touch and masks nothing."""
    env = uca_tlbfa_env
    unit = "M-TOUCH-WRITE-INVALID"
    vpn = _vpn(1, 0x100)
    low = (0, 1, 2, 3, 4, 5, 6, 7)
    await _fill(env, 10, 0, vpn, s1_entry_asid=0x10, s1_entry_ppn=0x111, s1_ppn_low=low)
    inv_fill = _fill_req(
        10, 0, _vpn(1, 0x180),
        s1_entry_asid=0x99, s1_entry_ppn=0x999, s1_ppn_low=low, valid=0,
    )
    obs0 = await env.cycle(
        fill=inv_fill, context=Context(), pf_clear=0, units={"touch": unit}
    )
    assert obs0.touch_valid == 0
    obs1 = await env.cycle(
        fill=inv_fill,
        lookup=LookupRequest(valid=1, vpn=vpn, s2xlate=0),
        context=_ctx(0, asid=0x10),
        pf_clear=0,
        units={"read": unit, "touch": unit},
    )
    assert obs1.hit == 1 and obs1.touch_valid == 1 and obs1.touch_bits == 10
    assert obs1.ppn == _mode01_expected_ppn(0x111, 0, 0, low, vpn)
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-TOUCH-RACE")
async def test_touch_sameway(uca_tlbfa_env, ut_check):
    """M-TOUCH-SAMEWAY: same-way write masks read hit and updates the way."""
    env = uca_tlbfa_env
    unit = "M-TOUCH-SAMEWAY"
    vpn_a = _vpn(1, 0x100)
    vpn_new = _vpn(1, 0x110)
    low_a = (0, 1, 2, 3, 4, 5, 6, 7)
    low_b = (7, 6, 5, 4, 3, 2, 1, 0)
    await _fill(env, 10, 0, vpn_a, s1_entry_asid=0x10, s1_entry_ppn=0x111, s1_ppn_low=low_a)
    obs = await env.cycle(
        fill=_fill_req(10, 0, vpn_new, s1_entry_asid=0x10, s1_entry_ppn=0x222, s1_ppn_low=low_b),
        lookup=LookupRequest(valid=1, vpn=vpn_a, s2xlate=0),
        context=_ctx(0, asid=0x10),
        pf_clear=0,
        units={"read": unit, "touch": unit},
    )
    assert obs.hit == 0 and obs.multi_hit == 0
    assert obs.touch_valid == 1 and obs.touch_bits == 10
    old = await _probe(env, vpn_a, 0, asid=0x10, units={"read": unit})
    assert old.hit == 0
    new = await _probe(
        env, vpn_new, 0, asid=0x10,
        units={"read": unit, "payload": unit, "ppn": unit},
    )
    assert new.hit == 1
    assert new.ppn == _mode01_expected_ppn(0x222, 0, 0, low_b, vpn_new)
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-TOUCH-RACE")
async def test_touch_write_prio(uca_tlbfa_env, ut_check):
    """M-TOUCH-WRITE-PRIO: concurrent write touch wins over read hit touch."""
    env = uca_tlbfa_env
    unit = "M-TOUCH-WRITE-PRIO"
    vpn_a = _vpn(1, 0x100)
    vpn_b = _vpn(2, 0x110)
    low_a = (0, 1, 2, 3, 4, 5, 6, 7)
    low_b = (7, 6, 5, 4, 3, 2, 1, 0)
    await _fill(env, 10, 0, vpn_a, s1_entry_asid=0x10, s1_entry_ppn=0x111, s1_ppn_low=low_a)
    await _fill(env, 20, 0, vpn_b, s1_entry_asid=0x10, s1_entry_ppn=0x222, s1_ppn_low=low_b)
    vpn_new = _vpn(2, 0x120)
    obs = await env.cycle(
        fill=_fill_req(20, 0, vpn_new, s1_entry_asid=0x10, s1_entry_ppn=0x333, s1_ppn_low=low_a),
        lookup=LookupRequest(valid=1, vpn=vpn_a, s2xlate=0),
        context=_ctx(0, asid=0x10),
        pf_clear=0,
        units={"read": unit, "touch": unit, "ppn": unit},
    )
    assert obs.hit == 1
    assert obs.ppn == _mode01_expected_ppn(0x111, 0, 0, low_a, vpn_a)
    assert obs.touch_valid == 1 and obs.touch_bits == 20
    vpn_c = _vpn(3, 0x130)
    obs2 = await env.cycle(
        fill=_fill_req(30, 0, vpn_c, s1_entry_asid=0x10, s1_entry_ppn=0x444, s1_ppn_low=low_a),
        context=Context(),
        pf_clear=0,
        units={"read": unit, "touch": unit},
    )
    assert obs2.multi_hit == 0
    assert obs2.touch_valid == 1 and obs2.touch_bits == 30
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-TOUCH-OOB")
async def test_touch_oob_notify(uca_tlbfa_env, ut_check):
    """M-TOUCH-OOB-NOTIFY: out-of-range writes still notify the raw 6-bit way."""
    env = uca_tlbfa_env
    unit = "M-TOUCH-OOB-NOTIFY"
    vpn = _vpn(1, 0x100)
    low = (0, 1, 2, 3, 4, 5, 6, 7)
    await _fill(env, 0, 0, vpn, s1_entry_asid=0x10, s1_entry_ppn=0x111, s1_ppn_low=low)
    oob48 = _fill_req(
        48, 0, _vpn(1, 0x180),
        s1_entry_asid=0x55, s1_entry_ppn=0x222, s1_ppn_low=low,
        allow_oob_way=True,
    )
    obs48 = await env.cycle(
        fill=oob48, context=Context(), pf_clear=0,
        units={"read": unit, "touch": unit},
    )
    assert obs48.multi_hit == 0
    assert obs48.touch_valid == 1 and obs48.touch_bits == 48
    oob63 = _fill_req(
        63, 0, _vpn(1, 0x190),
        s1_entry_asid=0x55, s1_entry_ppn=0x333, s1_ppn_low=low,
        allow_oob_way=True,
    )
    obs63 = await env.cycle(
        fill=oob63,
        lookup=LookupRequest(valid=1, vpn=vpn, s2xlate=0),
        context=_ctx(0, asid=0x10),
        pf_clear=0,
        units={"read": unit, "touch": unit, "ppn": unit},
    )
    assert obs63.hit == 1
    assert obs63.ppn == _mode01_expected_ppn(0x111, 0, 0, low, vpn)
    assert obs63.touch_valid == 1 and obs63.touch_bits == 63
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-TOUCH-OOB")
async def test_touch_oob_nowrite(uca_tlbfa_env, ut_check):
    """M-TOUCH-OOB-NOWRITE: out-of-range writes modify none of the 48 ways."""
    env = uca_tlbfa_env
    unit = "M-TOUCH-OOB-NOWRITE"
    asid = 0x40
    low = (0, 1, 2, 3, 4, 5, 6, 7)
    for way in range(48):
        vpn = (way + 1) << 3
        await _fill(
            env, way, 0, vpn,
            s1_entry_asid=asid, s1_entry_ppn=0x1000 + way, s1_ppn_low=low,
        )
    for oob in (48, 63):
        oob_req = _fill_req(
            oob, 0, _vpn(1, 0x200 + oob),
            s1_entry_asid=0x55, s1_entry_ppn=0x777, s1_ppn_low=low,
            allow_oob_way=True,
        )
        obs = await env.cycle(
            fill=oob_req, context=Context(), pf_clear=0, units={"touch": unit}
        )
        assert obs.touch_valid == 1 and obs.touch_bits == oob
    for way in range(48):
        vpn = (way + 1) << 3
        expected = _mode01_expected_ppn(0x1000 + way, 0, 0, low, vpn)
        obs = await _probe(env, vpn, 0, asid=asid, units={"read": unit})
        assert obs.hit == 1
        assert obs.ppn == expected
    for oob in (48, 63):
        miss = await _probe(
            env, _vpn(1, 0x200 + oob), 0, asid=0x55, units={"read": unit}
        )
        assert miss.hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-CLEAR-FAULT-REJECT")
async def test_clear_fault_reject(uca_tlbfa_env, ut_check):
    """S-CLEAR-FAULT-REJECT: D definition, prefetch reject and refresh-off."""
    # D-DEF group (ways 0..5)
    env = uca_tlbfa_env
    d_specs = [
        (0, 0x10000, 0, 0x0A, 0, {"s1_pf": 1, "fromHwPrefetch": 1}, 0),
        (1, 0x10010, 0, 0x0B, 0, {"s1_af": 1, "fromHwPrefetch": 1}, 1),
        (2, 0x10020, 2, 0x22, 0x5, {"s2_gpf": 1, "fromHwPrefetch": 1}, 0),
        (3, 0x10030, 2, 0x23, 0x5, {"s1_pf": 1, "fromHwPrefetch": 1}, 1),
        (4, 0x10040, 1, 0x33, 0x6, {"s2_gpf": 1, "fromHwPrefetch": 1}, 1),
        (5, 0x10050, 2, 0x24, 0x7, {"s2_gaf": 1, "fromHwPrefetch": 1}, 1),
    ]
    for way, vpn, mode, asid, vmid, extra, _ in d_specs:
        kwargs = dict(extra)
        kwargs["s1_entry_asid"] = asid
        if mode in (1, 3):
            kwargs["s1_entry_vmid"] = vmid
        if mode == 2:
            kwargs["s2_entry_vmid"] = vmid
        await _fill(env, way, mode, vpn, **kwargs)

    hits = []
    for way, vpn, mode, asid, vmid, _extra, _exp in d_specs:
        obs = await _probe(
            env,
            vpn,
            mode,
            asid=asid,
            vmid=vmid,
            pf_clear=1,
            units={"read": "M-CLEAR-D-DEF"},
        )
        hits.append(obs.hit)
    assert hits == [0, 1, 0, 1, 1, 1]

    # F-PREFETCH group (ways 10,11): refresh off, prefetch PF still rejects.
    await _fill(env, 10, 0, 0x11000, s1_entry_asid=0x40, s1_pf=1, fromHwPrefetch=1)
    await _fill(
        env,
        11,
        2,
        0x11010,
        s1_entry_asid=0x41,
        s2_entry_vmid=0x8,
        s2_gpf=1,
        fromHwPrefetch=1,
    )
    p0 = await _probe(
        env, 0x11000, 0, asid=0x40, units={"read": "M-CLEAR-F-PREFETCH"}
    )
    p1 = await _probe(
        env, 0x11010, 2, asid=0x41, vmid=0x8, units={"read": "M-CLEAR-F-PREFETCH"}
    )
    assert [p0.hit, p1.hit] == [0, 0]

    # F-REFRESH-OFF group (ways 20,21): refresh off, pfClear has no effect.
    await _fill(env, 20, 0, 0x12000, s1_entry_asid=0x50, s1_pf=1, fromHwPrefetch=0)
    await _fill(
        env,
        21,
        2,
        0x12010,
        s1_entry_asid=0x51,
        s2_entry_vmid=0x9,
        s2_gpf=1,
        fromHwPrefetch=0,
    )
    r0 = await _probe(
        env, 0x12000, 0, asid=0x50, pf_clear=1, units={"read": "M-CLEAR-F-REFRESH-OFF"}
    )
    r1 = await _probe(
        env,
        0x12010,
        2,
        asid=0x51,
        vmid=0x9,
        pf_clear=1,
        units={"read": "M-CLEAR-F-REFRESH-OFF"},
    )
    r0b = await _probe(
        env, 0x12000, 0, asid=0x50, pf_clear=0, units={"read": "M-CLEAR-F-REFRESH-OFF"}
    )
    r1b = await _probe(
        env,
        0x12010,
        2,
        asid=0x51,
        vmid=0x9,
        pf_clear=0,
        units={"read": "M-CLEAR-F-REFRESH-OFF"},
    )
    assert [r0.hit, r1.hit, r0b.hit, r1b.hit] == [1, 1, 1, 1]
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-CLEAR-FAULT-REJECT")
async def test_clear_fault_mode23_af_refresh_low(uca_tlbfa_env, ut_check):
    """S-CLEAR-FAULT-REJECT: AF-only is not D; mode2/3 s2_gpf is D; refresh low."""
    env = uca_tlbfa_env
    unit_d = "M-CLEAR-D-DEF"

    # AF-only entries: no PF anywhere yet, so D must stay empty and AF alone
    # neither rejects a hit nor gets cleared by refresh.
    vpn_af0 = 0x10000
    asid_af0 = 0x10
    await _fill(env, 0, 0, vpn_af0, s1_entry_asid=asid_af0, s1_af=1, fromHwPrefetch=0)
    vpn_af1 = _vpn(1, 0x40)
    tag_af1 = vpn_af1 >> 3
    s2_tag_af1 = (tag_af1 << 3) | (vpn_af1 & 0x7)
    await _fill(
        env, 1, 2, vpn_af1,
        s2_entry_tag=s2_tag_af1, s2_entry_vmid=0x7,
        s2_entry_level=0, s2_entry_n=0, s2_entry_ppn=0x222,
        s2_gaf=1, fromHwPrefetch=0,
    )

    af0 = await _probe(
        env, vpn_af0, 0,
        context=Context(satp_asid=asid_af0, pfRefresh_enable=1),
        pf_clear=0,
        units={"read": unit_d, "payload": unit_d, "ppn": unit_d},
    )
    assert af0.hit == 1 and af0.multi_hit == 0
    assert af0.ppn == _mode01_expected_ppn(0, 0, 0, (0,) * 8, vpn_af0)

    af1 = await _probe(
        env, vpn_af1, 2,
        context=Context(hgatp_vmid=0x7, pfRefresh_enable=1),
        pf_clear=1,
        units={"read": unit_d, "payload": unit_d, "ppn": unit_d},
    )
    assert af1.hit == 1 and af1.multi_hit == 0
    assert af1.ppn == _mode23_expected_ppn(0x222, s2_tag_af1, 0, 0, vpn_af1)

    # Mode 2 s2_gpf defines D; without F the hit still returns, refresh enabled
    # with pfClear low must not clear or reject, refresh high rejects and clears.
    vpn_d2 = _vpn(2, 0x50)
    tag_d2 = vpn_d2 >> 3
    s2_tag_d2 = (tag_d2 << 3) | (vpn_d2 & 0x7)
    await _fill(
        env, 2, 2, vpn_d2,
        s2_entry_tag=s2_tag_d2, s2_entry_vmid=0x5,
        s2_entry_level=0, s2_entry_n=0, s2_entry_ppn=0x333,
        s2_gpf=1, fromHwPrefetch=0,
    )
    d2_plain = await _probe(
        env, vpn_d2, 2, context=Context(hgatp_vmid=0x5),
        units={"read": unit_d, "payload": unit_d, "ppn": unit_d},
    )
    assert d2_plain.hit == 1
    assert d2_plain.ppn == _mode23_expected_ppn(0x333, s2_tag_d2, 0, 0, vpn_d2)
    d2_low = await _probe(
        env, vpn_d2, 2,
        context=Context(hgatp_vmid=0x5, pfRefresh_enable=1),
        pf_clear=0,
        units={"read": unit_d, "payload": unit_d, "ppn": unit_d},
    )
    assert d2_low.hit == 1
    assert d2_low.ppn == _mode23_expected_ppn(0x333, s2_tag_d2, 0, 0, vpn_d2)
    d2_high = await _probe(
        env, vpn_d2, 2,
        context=Context(hgatp_vmid=0x5, pfRefresh_enable=1),
        pf_clear=1,
        units={"read": unit_d},
    )
    assert d2_high.hit == 0 and d2_high.multi_hit == 0

    # Mode 3 s2_gpf with prefetch source is rejected by F even with refresh off.
    vpn_d3 = _vpn(3, 0x60)
    tag_d3 = vpn_d3 >> 3
    s2_tag_d3 = (tag_d3 << 3) | (vpn_d3 & 0x7)
    await _fill(
        env, 3, 3, vpn_d3,
        s1_entry_asid=0x11, s1_entry_vmid=0x6,
        s1_entry_level=0, s2_entry_level=0,
        s2_entry_tag=s2_tag_d3, s2_entry_ppn=0x444,
        s2_gpf=1, fromHwPrefetch=1,
    )
    d3_rej = await _probe(
        env, vpn_d3, 3, asid=0x11, vmid=0x6,
        units={"read": "M-CLEAR-F-PREFETCH"},
    )
    assert d3_rej.hit == 0 and d3_rej.multi_hit == 0

    # Control mode 3 entry without fault is not rejected by F.
    vpn_ctl = _vpn(4, 0x70)
    tag_ctl = vpn_ctl >> 3
    s2_tag_ctl = (tag_ctl << 3) | (vpn_ctl & 0x7)
    await _fill(
        env, 4, 3, vpn_ctl,
        s1_entry_asid=0x12, s1_entry_vmid=0x8,
        s1_entry_level=0, s2_entry_level=0,
        s2_entry_tag=s2_tag_ctl, s2_entry_ppn=0x555,
    )
    ctl = await _probe(
        env, vpn_ctl, 3, asid=0x12, vmid=0x8,
        units={
            "read": "M-CLEAR-F-PREFETCH",
            "payload": "M-CLEAR-F-PREFETCH",
            "ppn": "M-CLEAR-F-PREFETCH",
        },
    )
    assert ctl.hit == 1 and ctl.multi_hit == 0
    assert ctl.ppn == _mode23_expected_ppn(0x555, s2_tag_ctl, 0, 0, vpn_ctl)

    # AF entries stay valid after D refresh and prefetch activity.
    af0_after = await _probe(env, vpn_af0, 0, asid=asid_af0, units={"read": unit_d})
    af1_after = await _probe(env, vpn_af1, 2, vmid=0x7, units={"read": unit_d})
    assert af0_after.hit == 1 and af1_after.hit == 1
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-CLEAR-FAULT-REFRESH")
async def test_clear_fault_refresh(uca_tlbfa_env, ut_check):
    """S-CLEAR-FAULT-REFRESH: all-D refresh clear, write protection, probes."""
    # Group A: all D sources/modes plus AF and control.
    env = uca_tlbfa_env
    specs = [
        (0, 0x20000, 0, 0x10, 0, {"s1_pf": 1}),
        (1, 0x20010, 1, 0x11, 0x3, {"s1_pf": 1}),
        (2, 0x20020, 2, 0x12, 0x4, {"s2_gpf": 1}),
        (3, 0x20030, 3, 0x13, 0x5, {"s2_gpf": 1}),
        (4, 0x20040, 0, 0x14, 0, {"s1_af": 1}),
        (5, 0x20050, 0, 0x15, 0, {}),
        (6, 0x20060, 1, 0x16, 0x3, {"s1_pf": 1, "fromHwPrefetch": 1}),
    ]
    for way, vpn, mode, asid, vmid, extra in specs:
        kwargs = dict(extra)
        kwargs["s1_entry_asid"] = asid
        if mode in (1, 3):
            kwargs["s1_entry_vmid"] = vmid
        if mode == 2:
            kwargs["s2_entry_vmid"] = vmid
        await _fill(env, way, mode, vpn, **kwargs)

    clear_ctx = _ctx(1, asid=0x16, vmid=0x3, pfRefresh_enable=1)
    same_edge = await _probe(
        env,
        0x20060,
        1,
        context=clear_ctx,
        pf_clear=1,
        units={"read": "M-CLEAR-REFRESH-CLEAR"},
    )
    assert same_edge.hit == 0 and same_edge.multi_hit == 0

    expected_hits = [0, 0, 0, 0, 1, 1, 0]
    actual_hits = []
    for idx, (way, vpn, mode, asid, vmid, _extra) in enumerate(specs):
        unit = (
            "M-CLEAR-REFRESH-CLEAR" if idx in (0, 2) else "M-CLEAR-REFRESH-READ"
        )
        obs = await _probe(
            env,
            vpn,
            mode,
            asid=asid,
            vmid=vmid,
            pf_clear=0,
            units={"read": unit},
        )
        actual_hits.append(obs.hit)
    assert actual_hits == expected_hits

    # Group B: same-way write protects ordinary clear and updates written way.
    await _fill(env, 10, 0, 0x21000, s1_entry_asid=0x20, s1_pf=1, fromHwPrefetch=0)
    await _fill(env, 11, 0, 0x21010, s1_entry_asid=0x21, s1_pf=1, fromHwPrefetch=0)
    await _fill(env, 12, 0, 0x21020, s1_entry_asid=0x22, s1_af=1)
    await _fill(env, 13, 0, 0x21030, s1_entry_asid=0x23)

    new_vpn = 0x21040
    new_low = (3, 2, 1, 0, 7, 6, 5, 4)
    new_ppn_body = 0xABCDE
    new_req = _fill_req(
        10,
        0,
        new_vpn,
        s1_entry_asid=0x30,
        s1_entry_ppn=new_ppn_body,
        s1_ppn_low=new_low,
    )
    clear_ctx = Context(pfRefresh_enable=1)
    await env.cycle(fill=new_req, context=clear_ctx, pf_clear=1)
    expected_new_ppn = _mode0_ppn(new_ppn_body, new_low, new_vpn)

    unit = "M-CLEAR-REFRESH-WRITE"
    obs_new = await _probe(
        env, new_vpn, 0, asid=0x30, units={"read": unit, "ppn": unit}
    )
    obs_old = await _probe(env, 0x21000, 0, asid=0x20, units={"read": unit})
    obs_clr = await _probe(env, 0x21010, 0, asid=0x21, units={"read": unit})
    obs_af = await _probe(env, 0x21020, 0, asid=0x22, units={"read": unit})
    obs_ctl = await _probe(env, 0x21030, 0, asid=0x23, units={"read": unit})
    assert obs_new.hit == 1 and obs_new.ppn == expected_new_ppn
    assert [obs_old.hit, obs_clr.hit, obs_af.hit, obs_ctl.hit] == [0, 0, 1, 1]
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-CLEAR-FENCE-HG")
async def test_clear_fence_hg(uca_tlbfa_env, ut_check):
    """S-CLEAR-FENCE-HG: HG range/rs2 and HG priority over HV/normal."""
    # Range rs2=0, id=1 (ways 0..4)
    env = uca_tlbfa_env
    range0 = [
        (0, 0x30000, 0, 0x10, 0, {}),
        (1, 0x30010, 1, 0x11, 1, {}),
        (2, 0x30020, 1, 0x12, 2, {}),
        (3, 0x30030, 2, 0x13, 1, {}),
        (4, 0x30040, 3, 0x14, 2, {}),
    ]
    for way, vpn, mode, asid, vmid, extra in range0:
        kwargs = dict(extra)
        kwargs["s1_entry_asid"] = asid
        if mode in (1, 3):
            kwargs["s1_entry_vmid"] = vmid
        if mode == 2:
            kwargs["s2_entry_vmid"] = vmid
        await _fill(env, way, mode, vpn, **kwargs)
    fence = SfenceRequest(valid=1, hg=1, hv=0, rs1=0, rs2=0, addr=0, id=1)
    await env.cycle(sfence=fence, context=Context(), pf_clear=0)
    hits0 = []
    for way, vpn, mode, asid, vmid, _ in range0:
        obs = await _probe(
            env,
            vpn,
            mode,
            asid=asid,
            vmid=vmid,
            units={"read": "M-CLEAR-HG-RANGE", "payload": "M-CLEAR-HG-RANGE"},
        )
        hits0.append(obs.hit)
    assert hits0 == [1, 0, 1, 0, 1]

    # Range rs2=1 (ways 10..14): all non-zero modes cleared, id ignored.
    range1 = [
        (10, 0x31000, 0, 0x20, 0, {}),
        (11, 0x31010, 1, 0x21, 1, {}),
        (12, 0x31020, 1, 0x22, 2, {}),
        (13, 0x31030, 2, 0x23, 1, {}),
        (14, 0x31040, 3, 0x24, 2, {}),
    ]
    for way, vpn, mode, asid, vmid, extra in range1:
        kwargs = dict(extra)
        kwargs["s1_entry_asid"] = asid
        if mode in (1, 3):
            kwargs["s1_entry_vmid"] = vmid
        if mode == 2:
            kwargs["s2_entry_vmid"] = vmid
        await _fill(env, way, mode, vpn, **kwargs)
    fence1 = SfenceRequest(valid=1, hg=1, hv=0, rs1=0, rs2=1, addr=0, id=0x4001)
    await env.cycle(sfence=fence1, context=Context(), pf_clear=0)
    hits1 = []
    for way, vpn, mode, asid, vmid, _ in range1:
        obs = await _probe(
            env,
            vpn,
            mode,
            asid=asid,
            vmid=vmid,
            units={"read": "M-CLEAR-HG-RANGE", "payload": "M-CLEAR-HG-RANGE"},
        )
        hits1.append(obs.hit)
    assert hits1 == [1, 0, 0, 0, 0]

    # Priority HG over HV/normal (ways 20..22)
    await _fill(env, 20, 0, 0x32000, s1_entry_asid=0x01)
    await _fill(
        env, 21, 1, 0x32010, s1_entry_asid=0x77, s1_entry_vmid=1, s1_entry_perm_g=1
    )
    await _fill(env, 22, 1, 0x32020, s1_entry_asid=0x01, s1_entry_vmid=2)
    prio_fence = SfenceRequest(valid=1, hg=1, hv=1, rs1=1, rs2=0, addr=0, id=1)
    await env.cycle(
        sfence=prio_fence, context=Context(hgatp_vmid=2), pf_clear=0
    )
    obs20 = await _probe(
        env, 0x32000, 0, asid=0x01, units={"read": "M-CLEAR-HG-PRIO"}
    )
    obs21 = await _probe(
        env, 0x32010, 1, asid=0x77, vmid=1, units={"read": "M-CLEAR-HG-PRIO"}
    )
    obs22 = await _probe(
        env, 0x32020, 1, asid=0x01, vmid=2, units={"read": "M-CLEAR-HG-PRIO"}
    )
    assert [obs20.hit, obs21.hit, obs22.hit] == [1, 0, 1]
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-CLEAR-FENCE-HV")
async def test_clear_fence_hv(uca_tlbfa_env, ut_check):
    """S-CLEAR-FENCE-HV: current-VMID range, rs2 filter, preserve controls."""
    env = uca_tlbfa_env
    pattern = [
        (0, 0x40000, 1, 0x10, 5, 0),
        (1, 0x40010, 1, 0x11, 5, 0),
        (2, 0x40020, 1, 0x10, 5, 1),
        (3, 0x40030, 1, 0x10, 6, 0),
        (4, 0x40040, 2, 0x10, 5, 0),
        (5, 0x40050, 2, 0x99, 5, 0),
        (6, 0x40060, 0, 0x10, 5, 0),
    ]
    range_unit = "M-CLEAR-HV-RANGE"
    preserve_unit = "M-CLEAR-HV-PRESERVE"

    # rs2=0 group (ways 0..6)
    for way, vpn, mode, asid, vmid, perm_g in pattern:
        kwargs = {"s1_entry_asid": asid, "s1_entry_perm_g": perm_g}
        if mode in (1, 3):
            kwargs["s1_entry_vmid"] = vmid
        if mode == 2:
            kwargs["s2_entry_vmid"] = vmid
        await _fill(env, way, mode, vpn, **kwargs)
    fence0 = SfenceRequest(valid=1, hg=0, hv=1, rs1=0, rs2=0, addr=0, id=0x10)
    await env.cycle(sfence=fence0, context=Context(hgatp_vmid=5), pf_clear=0)
    expected0 = [0, 1, 1, 1, 0, 1, 1]
    hits0 = []
    for idx, (way, vpn, mode, asid, vmid, _pg) in enumerate(pattern):
        unit = range_unit if expected0[idx] == 0 else preserve_unit
        obs = await _probe(
            env,
            vpn,
            mode,
            asid=asid,
            vmid=vmid,
            units={"read": unit, "payload": unit},
        )
        hits0.append(obs.hit)
    assert hits0 == expected0

    # rs2=1 group (ways 10..16): ASID and global bit unrestricted.
    pattern1 = [
        (10, 0x41000, 1, 0x20, 5, 0),
        (11, 0x41010, 1, 0x21, 5, 0),
        (12, 0x41020, 1, 0x20, 5, 1),
        (13, 0x41030, 1, 0x20, 6, 0),
        (14, 0x41040, 2, 0x20, 5, 0),
        (15, 0x41050, 2, 0xA9, 5, 0),
        (16, 0x41060, 0, 0x20, 5, 0),
    ]
    for way, vpn, mode, asid, vmid, perm_g in pattern1:
        kwargs = {"s1_entry_asid": asid, "s1_entry_perm_g": perm_g}
        if mode in (1, 3):
            kwargs["s1_entry_vmid"] = vmid
        if mode == 2:
            kwargs["s2_entry_vmid"] = vmid
        await _fill(env, way, mode, vpn, **kwargs)
    fence1 = SfenceRequest(valid=1, hg=0, hv=1, rs1=0, rs2=1, addr=0, id=0)
    await env.cycle(sfence=fence1, context=Context(hgatp_vmid=5), pf_clear=0)
    expected1 = [0, 0, 0, 1, 0, 0, 1]
    hits1 = []
    for idx, (way, vpn, mode, asid, vmid, _pg) in enumerate(pattern1):
        unit = range_unit if expected1[idx] == 0 else preserve_unit
        obs = await _probe(
            env,
            vpn,
            mode,
            asid=asid,
            vmid=vmid,
            units={"read": unit, "payload": unit},
        )
        hits1.append(obs.hit)
    assert hits1 == expected1
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-CLEAR-FENCE-NORMAL")
async def test_clear_fence_normal(uca_tlbfa_env, ut_check):
    """S-CLEAR-FENCE-NORMAL: ignore-address branches, address form and rs2."""
    # rs1=1 ignore-address branch (ways 0..3)
    env = uca_tlbfa_env
    await _fill(env, 0, 0, 0x50000, s1_entry_asid=0x10)
    await _fill(env, 1, 0, 0x50010, s1_entry_asid=0x11)
    await _fill(env, 2, 0, 0x50020, s1_entry_asid=0x10, s1_entry_perm_g=1)
    await _fill(env, 3, 1, 0x50030, s1_entry_asid=0x10, s1_entry_vmid=2)
    await env.cycle(
        sfence=SfenceRequest(valid=1, hg=0, hv=0, rs1=1, rs2=0, addr=0, id=0x10),
        context=Context(),
        pf_clear=0,
    )
    obs = [
        await _probe(env, 0x50000, 0, asid=0x10, units={"read": "M-CLEAR-NORMAL-IGNORE"}),
        await _probe(env, 0x50010, 0, asid=0x11, units={"read": "M-CLEAR-NORMAL-IGNORE"}),
        await _probe(env, 0x50020, 0, asid=0x10, units={"read": "M-CLEAR-NORMAL-IGNORE"}),
        await _probe(env, 0x50030, 1, asid=0x10, vmid=2, units={"read": "M-CLEAR-NORMAL-IGNORE"}),
    ]
    assert [o.hit for o in obs] == [0, 1, 1, 1]

    # RS2 rs2=0 group (ways 4..7) using rs1 branch
    for idx, (asid, perm_g) in enumerate(
        [(0x60, 0), (0x61, 0), (0x60, 1), (0x61, 1)]
    ):
        await _fill(env, 4 + idx, 0, 0x50400 + idx * 0x10, s1_entry_asid=asid, s1_entry_perm_g=perm_g)
    await env.cycle(
        sfence=SfenceRequest(valid=1, hg=0, hv=0, rs1=1, rs2=0, addr=0, id=0x60),
        context=Context(),
        pf_clear=0,
    )
    rs2_0_hits = []
    for idx in range(4):
        o = await _probe(
            env,
            0x50400 + idx * 0x10,
            0,
            asid=0x60 if idx in (0, 2) else 0x61,
            units={"read": "M-CLEAR-NORMAL-RS2"},
        )
        rs2_0_hits.append(o.hit)
    assert rs2_0_hits == [0, 1, 1, 1]

    # fenceVirt=1 ignore-address branch (ways 8..11)
    await _fill(env, 8, 1, 0x51000, s1_entry_asid=0x20, s1_entry_vmid=5)
    await _fill(env, 9, 2, 0x51010, s1_entry_asid=0x20, s2_entry_vmid=5)
    await _fill(env, 10, 1, 0x51020, s1_entry_asid=0x20, s1_entry_vmid=6)
    await _fill(env, 11, 0, 0x51030, s1_entry_asid=0x20)
    await env.cycle(
        sfence=SfenceRequest(valid=1, hg=0, hv=0, rs1=0, rs2=0, addr=0, id=0x20),
        context=Context(priv_fenceVirt=1, hgatp_vmid=5),
        pf_clear=0,
    )
    fv_hits = []
    for way, vpn, mode, asid, vmid in [
        (8, 0x51000, 1, 0x20, 5),
        (9, 0x51010, 2, 0x20, 5),
        (10, 0x51020, 1, 0x20, 6),
        (11, 0x51030, 0, 0x20, 0),
    ]:
        o = await _probe(
            env,
            vpn,
            mode,
            asid=asid,
            vmid=vmid,
            units={"read": "M-CLEAR-NORMAL-IGNORE"},
        )
        fv_hits.append(o.hit)
    assert fv_hits == [0, 0, 1, 1]

    # RS2 rs2=1 group (ways 12..15): unrestricted ASID/global.
    for idx, (asid, perm_g) in enumerate(
        [(0x70, 0), (0x71, 0), (0x70, 1), (0x71, 1)]
    ):
        await _fill(env, 12 + idx, 0, 0x51400 + idx * 0x10, s1_entry_asid=asid, s1_entry_perm_g=perm_g)
    await env.cycle(
        sfence=SfenceRequest(valid=1, hg=0, hv=0, rs1=1, rs2=1, addr=0, id=0x70),
        context=Context(),
        pf_clear=0,
    )
    rs2_1_hits = []
    for idx in range(4):
        o = await _probe(
            env,
            0x51400 + idx * 0x10,
            0,
            asid=0x70 if idx in (0, 2) else 0x71,
            units={"read": "M-CLEAR-NORMAL-RS2"},
        )
        rs2_1_hits.append(o.hit)
    assert rs2_1_hits == [0, 0, 0, 0]

    # BME&~CMODE ignore branch (ways 16..19)
    await _fill(env, 16, 0, 0x52000, s1_entry_asid=0x30)
    await _fill(env, 17, 0, 0x52010, s1_entry_asid=0x31)
    await _fill(env, 18, 0, 0x52020, s1_entry_asid=0x30, s1_entry_perm_g=1)
    await _fill(env, 19, 1, 0x52030, s1_entry_asid=0x30, s1_entry_vmid=1)
    await env.cycle(
        sfence=SfenceRequest(valid=1, hg=0, hv=0, rs1=0, rs2=0, addr=0, id=0x30),
        context=Context(mbmc_BME=1, mbmc_CMODE=0),
        pf_clear=0,
    )
    bme_hits = []
    for vpn, mode, asid, vmid in [
        (0x52000, 0, 0x30, 0),
        (0x52010, 0, 0x31, 0),
        (0x52020, 0, 0x30, 0),
        (0x52030, 1, 0x30, 1),
    ]:
        o = await _probe(
            env, vpn, mode, asid=asid, vmid=vmid, units={"read": "M-CLEAR-NORMAL-IGNORE"}
        )
        bme_hits.append(o.hit)
    assert bme_hits == [0, 1, 1, 1]

    # Address form, rs2=1, low12=0xABC (ways 20..24)
    target = 0x12345
    addr_abc = (target << 12) | 0xABC
    entries = [
        (20, target, 0, 0x40, 0, 0, {}),
        (21, target, 1, 0x41, 6, 0, {}),
        (22, target, 2, 0x40, 7, 1, {}),
        (23, target ^ (1 << 3), 0, 0x40, 0, 0, {}),
        (24, target, 0, 0x40, 0, 0, {"s1_valididx": 1 << (((target & 7) + 1) & 7)}),
    ]
    for way, vpn, mode, asid, vmid, perm_g, extra in entries:
        kwargs = dict(extra)
        kwargs["s1_entry_asid"] = asid
        kwargs["s1_entry_perm_g"] = perm_g
        if mode in (1, 3):
            kwargs["s1_entry_vmid"] = vmid
        if mode == 2:
            kwargs["s2_entry_vmid"] = vmid
        await _fill(env, way, mode, vpn, **kwargs)
    await env.cycle(
        sfence=SfenceRequest(valid=1, hg=0, hv=0, rs1=0, rs2=1, addr=addr_abc, id=0),
        context=Context(),
        pf_clear=0,
    )
    addr_hits = []
    for way, vpn, mode, asid, vmid, _pg, _extra in entries:
        probe_vpn = vpn
        if "s1_valididx" in _extra:
            valid_bit = _extra["s1_valididx"].bit_length() - 1
            probe_vpn = (vpn & ~0x7) | valid_bit
        o = await _probe(
            env, probe_vpn, mode, asid=asid, vmid=vmid,
            units={"read": "M-CLEAR-NORMAL-ADDR"},
        )
        addr_hits.append(o.hit)
    assert addr_hits == [0, 0, 0, 1, 1]

    # Same address form with low12=0x000 (ways 25..29) -> identical result.
    target2 = target ^ (1 << 20)
    entries2 = [
        (25, target2, 0, 0x40, 0, 0, {}),
        (26, target2, 1, 0x41, 6, 0, {}),
        (27, target2, 2, 0x40, 7, 1, {}),
        (28, target2 ^ (1 << 3), 0, 0x40, 0, 0, {}),
        (29, target2, 0, 0x40, 0, 0, {"s1_valididx": 1 << (((target2 & 7) + 1) & 7)}),
    ]
    for way, vpn, mode, asid, vmid, perm_g, extra in entries2:
        kwargs = dict(extra)
        kwargs["s1_entry_asid"] = asid
        kwargs["s1_entry_perm_g"] = perm_g
        if mode in (1, 3):
            kwargs["s1_entry_vmid"] = vmid
        if mode == 2:
            kwargs["s2_entry_vmid"] = vmid
        await _fill(env, way, mode, vpn, **kwargs)
    await env.cycle(
        sfence=SfenceRequest(valid=1, hg=0, hv=0, rs1=0, rs2=1, addr=(target2 << 12), id=0),
        context=Context(),
        pf_clear=0,
    )
    addr2_hits = []
    for idx, (way, vpn, mode, asid, vmid, _pg, _extra) in enumerate(entries2):
        probe_vpn = vpn
        if "s1_valididx" in _extra:
            valid_bit = _extra["s1_valididx"].bit_length() - 1
            probe_vpn = (vpn & ~0x7) | valid_bit
        o = await _probe(
            env, probe_vpn, mode, asid=asid, vmid=vmid,
            units={"read": "M-CLEAR-NORMAL-ADDR"},
        )
        addr2_hits.append(o.hit)
    assert addr2_hits == [0, 0, 0, 1, 1]

    # Address high-bit mismatch preserves both ways 30,31.
    await _fill(env, 30, 0, 0x53000, s1_entry_asid=0x50)
    await _fill(env, 31, 0, 0x53010, s1_entry_asid=0x50)
    await env.cycle(
        sfence=SfenceRequest(
            valid=1, hg=0, hv=0, rs1=0, rs2=1, addr=(0x53000 ^ (1 << 27)) << 12, id=0
        ),
        context=Context(),
        pf_clear=0,
    )
    a30 = await _probe(env, 0x53000, 0, asid=0x50, units={"read": "M-CLEAR-NORMAL-ADDR"})
    a31 = await _probe(env, 0x53010, 0, asid=0x50, units={"read": "M-CLEAR-NORMAL-ADDR"})
    assert [a30.hit, a31.hit] == [1, 1]

    # BME=1 with CMODE=1 does not ignore address (ways 32,33).
    await _fill(env, 32, 0, 0x54000, s1_entry_asid=0x60)
    await _fill(env, 33, 1, 0x54010, s1_entry_asid=0x60, s1_entry_vmid=1)
    await env.cycle(
        sfence=SfenceRequest(valid=1, hg=0, hv=0, rs1=0, rs2=1, addr=0, id=0),
        context=Context(mbmc_BME=1, mbmc_CMODE=1),
        pf_clear=0,
    )
    c32 = await _probe(env, 0x54000, 0, asid=0x60, units={"read": "M-CLEAR-NORMAL-IGNORE"})
    c33 = await _probe(env, 0x54010, 1, asid=0x60, vmid=1, units={"read": "M-CLEAR-NORMAL-IGNORE"})
    assert [c32.hit, c33.hit] == [1, 1]
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-CLEAR-FENCE-WRITE")
async def test_clear_fence_write(uca_tlbfa_env, ut_check):
    """S-CLEAR-FENCE-WRITE: fence+write validity, invalid fence, F reject."""
    env = uca_tlbfa_env
    unit_wv = "M-CLEAR-FENCE-WRITE-VALID"
    # Same-way write to an old-invalid way while a valid fence is active.
    new_vpn0 = 0x60000
    await env.cycle(
        fill=_fill_req(0, 0, new_vpn0, s1_entry_asid=0x10),
        sfence=SfenceRequest(valid=1, hg=0, hv=0, rs1=1, rs2=0, addr=0, id=0x10),
        context=Context(),
        pf_clear=0,
    )
    obs0 = await _probe(env, new_vpn0, 0, asid=0x10, units={"read": unit_wv})
    assert obs0.hit == 0

    # Same-way write to an old-valid way selected by fence.
    await _fill(env, 1, 0, 0x60010, s1_entry_asid=0x11)
    new_vpn1 = 0x60020
    await env.cycle(
        fill=_fill_req(1, 0, new_vpn1, s1_entry_asid=0x12),
        sfence=SfenceRequest(valid=1, hg=0, hv=0, rs1=1, rs2=0, addr=0, id=0x11),
        context=Context(),
        pf_clear=0,
    )
    obs1a = await _probe(env, 0x60010, 0, asid=0x11, units={"read": unit_wv})
    obs1b = await _probe(env, new_vpn1, 0, asid=0x12, units={"read": unit_wv})
    assert [obs1a.hit, obs1b.hit] == [0, 0]

    # Fence does not mask a same-edge read; entries are cleared after the edge.
    await _fill(env, 3, 0, 0x60030, s1_entry_asid=0x13)
    same = await _probe(
        env,
        0x60030,
        0,
        asid=0x13,
        units={"read": unit_wv},
    )
    assert same.hit == 1
    # Separate edge: fence selects way3 while reading it.
    # Re-fill way3 first, then apply fence+read on the same edge.
    await _fill(env, 3, 0, 0x60030, s1_entry_asid=0x13)
    edge = await env.cycle(
        lookup=LookupRequest(valid=1, vpn=0x60030, s2xlate=0),
        sfence=SfenceRequest(valid=1, hg=0, hv=0, rs1=1, rs2=0, addr=0, id=0x13),
        context=_ctx(0, asid=0x13),
        pf_clear=0,
        units={"read": unit_wv},
    )
    assert edge.hit == 1
    after = await _probe(env, 0x60030, 0, asid=0x13, units={"read": unit_wv})
    assert after.hit == 0

    # Invalid fence with non-zero control fields has no side effects (ways 10,11).
    await _fill(env, 10, 0, 0x61000, s1_entry_asid=0x20)
    inv_fence = SfenceRequest(
        valid=0, hg=1, hv=1, rs1=1, rs2=0, addr=0xFFFFFF << 12, id=0x55
    )
    await env.cycle(
        fill=_fill_req(11, 0, 0x61010, s1_entry_asid=0x21),
        sfence=inv_fence,
        context=Context(),
        pf_clear=0,
    )
    inv_unit = "M-CLEAR-FENCE-INVALID"
    i10 = await _probe(env, 0x61000, 0, asid=0x20, units={"read": inv_unit})
    i11 = await _probe(env, 0x61010, 0, asid=0x21, units={"read": inv_unit})
    assert [i10.hit, i11.hit] == [1, 1]

    # Fault refresh rejects same-edge result through F (ways 20,21).
    await _fill(env, 20, 0, 0x62000, s1_entry_asid=0x30, s1_pf=1, fromHwPrefetch=0)
    await _fill(env, 21, 0, 0x62010, s1_entry_asid=0x31)
    rej_unit = "M-CLEAR-REFRESH-READ-REJECT"
    fault_edge = await env.cycle(
        lookup=LookupRequest(valid=1, vpn=0x62000, s2xlate=0),
        context=Context(pfRefresh_enable=1),
        pf_clear=1,
        units={"read": rej_unit},
    )
    ctl_edge = await env.cycle(
        lookup=LookupRequest(valid=1, vpn=0x62010, s2xlate=0),
        context=_ctx(0, asid=0x31, pfRefresh_enable=1),
        pf_clear=1,
        units={"read": rej_unit},
    )
    assert fault_edge.hit == 0 and ctl_edge.hit == 1
    f_after = await _probe(env, 0x62000, 0, asid=0x30, units={"read": rej_unit})
    c_after = await _probe(env, 0x62010, 0, asid=0x31, units={"read": rej_unit})
    assert [f_after.hit, c_after.hit] == [0, 1]
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-CLEAR-MULTIHIT")
async def test_clear_multihit(uca_tlbfa_env, ut_check):
    """S-CLEAR-MULTIHIT: conflict clear, same-way write, preserve control."""
    # Group A: adjacent query checks H∩M, later probes miss, control preserved.
    env = uca_tlbfa_env
    await _fill(env, 0, 0, 0x70000, s1_entry_asid=0x10)
    await _fill(env, 1, 0, 0x70000, s1_entry_asid=0x10)
    await _fill(env, 2, 0, 0x70010, s1_entry_asid=0x11)
    conflict = await _probe(
        env, 0x70000, 0, asid=0x10, units={"read": "M-CLEAR-MULTIHIT-CLEAR"}
    )
    assert conflict.multi_hit == 1 and conflict.hit == 0
    adjacent = await _probe(
        env, 0x70000, 0, asid=0x10, units={"read": "M-CLEAR-MULTIHIT-CLEAR"}
    )
    assert adjacent.multi_hit == 0 and adjacent.hit == 0
    after0 = await _probe(
        env, 0x70000, 0, asid=0x10, units={"read": "M-CLEAR-MULTIHIT-CLEAR"}
    )
    assert after0.multi_hit == 0 and after0.hit == 0
    control = await _probe(
        env, 0x70010, 0, asid=0x11, units={"read": "M-CLEAR-MULTIHIT-PRESERVE", "payload": "M-CLEAR-MULTIHIT-PRESERVE"}
    )
    assert control.hit == 1

    # Group B: same-way write cannot block multi-hit clear (ways 10,11).
    await _fill(env, 10, 0, 0x71000, s1_entry_asid=0x20)
    await _fill(env, 11, 0, 0x71000, s1_entry_asid=0x20)
    conflict_b = await _probe(
        env, 0x71000, 0, asid=0x20, units={"read": "M-CLEAR-MULTIHIT-CLEAR"}
    )
    assert conflict_b.multi_hit == 1 and conflict_b.hit == 0
    new_vpn = 0x71020
    await env.cycle(
        fill=_fill_req(10, 0, new_vpn, s1_entry_asid=0x21),
        context=Context(),
        pf_clear=0,
    )
    obs_new = await _probe(
        env, new_vpn, 0, asid=0x21, units={"read": "M-CLEAR-MULTIHIT-WRITE"}
    )
    obs_old10 = await _probe(
        env, 0x71000, 0, asid=0x20, units={"read": "M-CLEAR-MULTIHIT-WRITE"}
    )
    assert [obs_new.hit, obs_old10.hit] == [0, 0]

    # Group C: third-way write during conflict clear updates its data (ways 20..23).
    await _fill(env, 20, 0, 0x72000, s1_entry_asid=0x30)
    await _fill(env, 21, 0, 0x72000, s1_entry_asid=0x30)
    await _fill(env, 22, 0, 0x72010, s1_entry_asid=0x31)
    conflict_c = await _probe(
        env, 0x72000, 0, asid=0x30, units={"read": "M-CLEAR-MULTIHIT-CLEAR"}
    )
    assert conflict_c.multi_hit == 1 and conflict_c.hit == 0
    third_vpn = 0x72030
    third_low = (2, 3, 4, 5, 6, 7, 0, 1)
    await env.cycle(
        fill=_fill_req(23, 0, third_vpn, s1_entry_asid=0x32, s1_entry_ppn=0x22222, s1_ppn_low=third_low),
        context=Context(),
        pf_clear=0,
    )
    obs3 = await _probe(
        env, third_vpn, 0, asid=0x32, units={"read": "M-CLEAR-MULTIHIT-WRITE", "ppn": "M-CLEAR-MULTIHIT-WRITE"}
    )
    assert obs3.hit == 1
    assert obs3.ppn == _mode0_ppn(0x22222, third_low, third_vpn)
    c20 = await _probe(env, 0x72000, 0, asid=0x30, units={"read": "M-CLEAR-MULTIHIT-CLEAR"})
    c22 = await _probe(env, 0x72010, 0, asid=0x31, units={"read": "M-CLEAR-MULTIHIT-PRESERVE"})
    assert c20.hit == 0 and c22.hit == 1
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-CLEAR-RESET")
async def test_clear_reset(uca_tlbfa_env, ut_check):
    """S-CLEAR-RESET: async reset clears all 48 valid bits; refill recovers."""
    env = uca_tlbfa_env
    asid = 0x40
    vpns = [((way + 1) << 3) for way in range(48)]
    for way, vpn in enumerate(vpns):
        await _fill(
            env,
            way,
            0,
            vpn,
            s1_entry_asid=asid,
            s1_entry_ppn=0x1000 + way,
            s1_ppn_low=(0, 1, 2, 3, 4, 5, 6, 7),
        )
    pre = await _probe(
        env, vpns[0], 0, asid=asid, units={"read": "M-CLEAR-RESET-VALID"}
    )
    assert pre.hit == 1
    await env.reset()
    post_hits = []
    for vpn in vpns:
        obs = await _probe(
            env, vpn, 0, asid=asid, units={"read": "M-CLEAR-RESET-VALID"}
        )
        post_hits.append(obs.hit)
    assert post_hits == [0] * 48

    new_vpn = 0x60077
    new_low = (5, 4, 3, 2, 1, 0, 7, 6)
    refill = _fill_req(
        47,
        0,
        new_vpn,
        s1_entry_asid=0x41,
        s1_entry_ppn=0x1ABCDE,
        s1_ppn_low=new_low,
    )
    fill_obs = await env.cycle(fill=refill, context=Context(), pf_clear=0)
    assert fill_obs.touch_valid == 1 and fill_obs.touch_bits == 47
    rec = await _probe(
        env,
        new_vpn,
        0,
        asid=0x41,
        units={
            "read": "M-CLEAR-RESET-RECOVER",
            "payload": "M-CLEAR-RESET-RECOVER",
            "ppn": "M-CLEAR-RESET-RECOVER",
        },
    )
    assert rec.hit == 1
    assert rec.ppn == _mode0_ppn(0x1ABCDE, new_low, new_vpn)
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.scenario("S-FILL-MODE0")
async def test_fill_all_ways_patterns(uca_tlbfa_env, ut_check):
    """S-FILL-MODE0: legal fills toggle every stored way bit both directions.

    Legal way indices 0..47 are driven through complementary payloads and
    modes so every stored register bit sees both 0->1 and 1->0 transitions.
    Every cycle is compared against the independent reference model; the
    matching multi-hit and fault-refresh cycles also exercise the derived
    48-bit vectors, and the final mode-0 probes check readback against the
    fixed-answer PPN formula.
    """
    env = uca_tlbfa_env
    zero_kwargs = {"s2xlate": 0, "valid": 1}
    all_ones_kwargs = {
        "s2xlate": 3,
        "valid": 1,
        "s1_entry_tag": (1 << 35) - 1,
        "s1_entry_asid": (1 << 16) - 1,
        "s1_entry_vmid": (1 << 14) - 1,
        "s1_entry_n": 1,
        "s1_entry_pbmt": 3,
        "s1_entry_perm_d": 1,
        "s1_entry_perm_a": 1,
        "s1_entry_perm_g": 1,
        "s1_entry_perm_u": 1,
        "s1_entry_perm_x": 1,
        "s1_entry_perm_w": 1,
        "s1_entry_perm_r": 1,
        "s1_entry_level": 3,
        "s1_entry_v": 1,
        "s1_entry_ppn": (1 << 41) - 1,
        "s1_ppn_low": (7,) * 8,
        "s1_valididx": 0xFF,
        "s1_pteidx": 0xFF,
        "s1_pf": 1,
        "s1_af": 1,
        "s2_entry_tag": (1 << 38) - 1,
        "s2_entry_vmid": (1 << 14) - 1,
        "s2_entry_n": 1,
        "s2_entry_pbmt": 3,
        "s2_entry_ppn": (1 << 38) - 1,
        "s2_entry_perm_d": 1,
        "s2_entry_perm_a": 1,
        "s2_entry_perm_x": 1,
        "s2_entry_perm_w": 1,
        "s2_entry_perm_r": 1,
        "s2_entry_level": 3,
        "s2_gpf": 1,
        "s2_gaf": 1,
        "fromHwPrefetch": 1,
    }

    async def fill_all(fill_kwargs):
        for way in range(48):
            await env.cycle(
                fill=FillRequest(wayIdx=way, **fill_kwargs),
                context=Context(),
                pf_clear=0,
            )

    await fill_all(zero_kwargs)
    a_miss = await env.lookup(0, 0, context=Context(), pf_clear=0)
    assert a_miss.hit == 0 and a_miss.multi_hit == 0

    await fill_all(all_ones_kwargs)
    all_ones_vpn = ((1 << 35) - 1) << 3
    b_ctx = Context(vsatp_asid=(1 << 16) - 1, hgatp_vmid=(1 << 14) - 1)
    b_nonmatch = await env.lookup(0, 3, context=b_ctx, pf_clear=0)
    assert b_nonmatch.hit == 0 and b_nonmatch.multi_hit == 0
    b_conflict = await env.lookup(all_ones_vpn, 3, context=b_ctx, pf_clear=0)
    assert b_conflict.multi_hit == 1 and b_conflict.hit == 0
    t1_ctx = Context(
        vsatp_asid=(1 << 16) - 1,
        hgatp_vmid=(1 << 14) - 1,
        pfRefresh_enable=1,
    )
    t1_obs = await env.lookup(0, 3, context=t1_ctx, pf_clear=1)
    assert t1_obs.hit == 0 and t1_obs.multi_hit == 0
    t2_obs = await env.lookup(0, 3, context=b_ctx, pf_clear=0)
    assert t2_obs.hit == 0 and t2_obs.multi_hit == 0

    await fill_all({"s2xlate": 2, "valid": 1})
    await fill_all({**all_ones_kwargs, "s2xlate": 1})
    await fill_all(zero_kwargs)

    vpn = 0x40010
    low = (0, 1, 2, 3, 4, 5, 6, 7)
    await env.cycle(
        fill=FillRequest(
            wayIdx=0,
            s2xlate=0,
            valid=1,
            s1_entry_tag=_tag(vpn),
            s1_entry_asid=0x21,
            s1_entry_ppn=0x111,
            s1_ppn_low=low,
            s1_entry_v=1,
            s1_entry_perm_r=1,
            s1_entry_perm_w=1,
            s1_entry_perm_x=1,
            s1_valididx=1 << (vpn & 0x7),
            s1_pteidx=1 << (vpn & 0x7),
        ),
        context=Context(),
        pf_clear=0,
    )
    hit_obs = await _probe(
        env,
        vpn,
        0,
        asid=0x21,
        units={
            "read": "M-MODE0-HIT",
            "payload": "M-MODE0-PPNLOW",
            "ppn": "M-MODE0-PPNLOW",
        },
    )
    assert hit_obs.hit == 1 and hit_obs.multi_hit == 0
    assert hit_obs.ppn == _mode0_ppn(0x111, low, vpn)
    miss_obs = await _probe(
        env,
        0x40020,
        0,
        asid=0x21,
        units={"read": "M-MODE0-NOWRITE"},
    )
    assert miss_obs.hit == 0 and miss_obs.multi_hit == 0
    await env.finish(observe_cycles=1, timeout_cycles=4)
