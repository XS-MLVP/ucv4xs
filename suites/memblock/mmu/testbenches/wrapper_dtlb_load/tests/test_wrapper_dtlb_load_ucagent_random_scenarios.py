"""Constrained-random scenario tests on the real TlbStorageWrapper_1 DUT.

Each node derives its RNG stream deterministically from the task seed and the
exact pytest node id, drives legal transactions through the public four-event
API (issue_request -> wait_accept -> wait_response -> finish), and compares the
first response against independent expected values derived only from
TlbStorageWrapper_1/component_spec.md (CK-COLD/CK-SECTOR/CK-ID/CK-PAGE/
CK-CLEAR/CK-COLLISION/CK-REPLACE) and the verification specification model
rules.  Expected values are never derived from observed DUT output, and each
node reuses the matrix unit (M-*) matching its scenario.
"""

import random
import zlib

import pytest

from suites.memblock.mmu.testbenches.wrapper_dtlb_load import coverage
from suites.memblock.mmu.testbenches.wrapper_dtlb_load.env.ucagent import READ_PORTS


@pytest.fixture
def rng(request):
    """Deterministic stream keyed by the task seed and the exact node name."""
    seed = int(request.config.getoption("toffee_ut_seed"))
    stream = seed * 1_000_003 + zlib.crc32(request.node.name.encode("utf-8"))
    return random.Random(stream)


async def _one_beat(env, *, reads=None, write=None, sfence=None, reset=0):
    """Issue one input beat, accept it, consume its response and settle."""
    handle = await env.issue_request(
        reads=reads, write=write, sfence=sfence, reset=reset
    )
    assert handle.state == "issued"
    acceptance = await env.wait_accept(handle)
    assert acceptance.active_ports == handle.active_ports
    response = await env.wait_response(handle)
    report = await env.finish()
    assert report.outstanding_issued == 0
    assert report.outstanding_accepted == 0
    return handle, acceptance, response


def _read(vpn, *, s2xlate=0, from_hw_prefetch=0):
    return {"vpn": vpn, "s2xlate": s2xlate, "fromHwPrefetch": from_hw_prefetch}


def _other_16(value, rng):
    delta = rng.randrange(1, 1 << 16)
    return (value + delta) & 0xFFFF


def _other_14(value, rng):
    delta = rng.randrange(1, 1 << 14)
    return (value + delta) & 0x3FFF


def _random_tag(rng):
    return rng.getrandbits(35)


def _distinct_tags(rng, count):
    tags = set()
    while len(tags) < count:
        tags.add(rng.getrandbits(35))
    result = list(tags)
    rng.shuffle(result)
    return result


def _random_ppn_base(rng):
    return rng.randrange(0, 1 << 33) << 3


def _random_ppn_low(rng):
    return [rng.randrange(8) for _ in range(8)]


def _leaf_entry(
    tag,
    *,
    asid,
    ppn_base,
    valididx_mask,
    ppn_low,
    vmid=0,
    perm_g=0,
    s2xlate=0,
):
    entry = {
        "s2xlate": s2xlate,
        "s1_entry_tag": tag,
        "s1_entry_asid": asid,
        "s1_entry_vmid": vmid,
        "s1_entry_level": 0,
        "s1_entry_n": 0,
        "s1_entry_v": 1,
        "s1_entry_perm_r": 1,
        "s1_entry_perm_a": 1,
        "s1_entry_perm_g": perm_g,
        "s1_entry_ppn": ppn_base >> 3,
    }
    for k in range(8):
        entry[f"s1_valididx_{k}"] = (valididx_mask >> k) & 1
        entry[f"s1_ppn_low_{k}"] = ppn_low[k]
    return entry


def _superpage_entry(tag, *, level, asid, ppn_base, n=0):
    entry = {
        "s2xlate": 0,
        "s1_entry_tag": tag,
        "s1_entry_asid": asid,
        "s1_entry_vmid": 0,
        "s1_entry_level": level,
        "s1_entry_n": n,
        "s1_entry_v": 1,
        "s1_entry_perm_r": 1,
        "s1_entry_perm_a": 1,
        "s1_entry_ppn": ppn_base >> 3,
    }
    for k in range(8):
        entry[f"s1_valididx_{k}"] = 1
    return entry


@pytest.mark.random
@pytest.mark.scenario("S-SECTOR-POS")
@pytest.mark.asyncio
async def test_random_sector_pos(uca_wrapper_dtlb_load_env, ut_check, rng):
    """Random leaf entry values rotate across all four read ports."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(3):
        asid = rng.getrandbits(16)
        tag = _random_tag(rng)
        ppn_base = _random_ppn_base(rng)
        ppn_low = _random_ppn_low(rng)
        subpage = rng.randrange(8)
        entry = _leaf_entry(
            tag,
            asid=asid,
            ppn_base=ppn_base,
            valididx_mask=1 << subpage,
            ppn_low=ppn_low,
        )
        vpn = (tag << 3) | subpage
        expected_ppn = ppn_base | ppn_low[subpage]
        env.set_context(satp_asid=asid)
        await env.reset()
        await env.write(entry)
        observed = []
        for port in range(READ_PORTS):
            _, _, response = await _one_beat(env, reads={port: _read(vpn)})
            env.check_response(
                "M-SECTOR-HIT-PPN",
                response,
                {port: {"hit": 1, "ppn_0": expected_ppn}},
            )
            coverage.sample_sector(
                port, subpage, "single", "valid_subpage", response.hit(port)
            )
            observed.append((port, response.hit(port), response.field(port, "ppn_0")))
        ut_check(
            "M-SECTOR-PORT-ROTATE",
            expected=[(port, 1, expected_ppn) for port in range(READ_PORTS)],
            actual=observed,
        )


@pytest.mark.random
@pytest.mark.scenario("S-SECTOR-NEG-SUBPAGE")
@pytest.mark.asyncio
async def test_random_sector_unset_subpage(uca_wrapper_dtlb_load_env, rng):
    """Random partially-valid entry queried on an unset subpage misses."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(4):
        asid = rng.getrandbits(16)
        tag = _random_tag(rng)
        ppn_base = _random_ppn_base(rng)
        ppn_low = _random_ppn_low(rng)
        mask = rng.randrange(1, 255)
        unset = [k for k in range(8) if not (mask >> k) & 1]
        subpage = rng.choice(unset)
        entry = _leaf_entry(
            tag,
            asid=asid,
            ppn_base=ppn_base,
            valididx_mask=mask,
            ppn_low=ppn_low,
        )
        vpn = (tag << 3) | subpage
        port = rng.randrange(READ_PORTS)
        env.set_context(satp_asid=asid)
        await env.reset()
        await env.write(entry)
        _, _, response = await _one_beat(env, reads={port: _read(vpn)})
        env.check_response("M-SECTOR-MISS-SUBPAGE", response, {port: {"hit": 0}})
        coverage.sample_sector(
            port, subpage, "single", "unset_subpage", response.hit(port)
        )


@pytest.mark.random
@pytest.mark.scenario("S-SECTOR-NEG-VALIDIDX")
@pytest.mark.asyncio
async def test_random_sector_cleared_valididx(uca_wrapper_dtlb_load_env, rng):
    """Random entry with one valididx bit cleared misses that subpage."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(4):
        asid = rng.getrandbits(16)
        tag = _random_tag(rng)
        ppn_base = _random_ppn_base(rng)
        ppn_low = _random_ppn_low(rng)
        cleared = rng.randrange(8)
        mask = 0xFF ^ (1 << cleared)
        entry = _leaf_entry(
            tag,
            asid=asid,
            ppn_base=ppn_base,
            valididx_mask=mask,
            ppn_low=ppn_low,
        )
        vpn = (tag << 3) | cleared
        port = rng.randrange(READ_PORTS)
        env.set_context(satp_asid=asid)
        await env.reset()
        await env.write(entry)
        _, _, response = await _one_beat(env, reads={port: _read(vpn)})
        env.check_response("M-SECTOR-MISS-VALIDIDX", response, {port: {"hit": 0}})
        coverage.sample_sector(
            port, cleared, "single", "valididx_cleared", response.hit(port)
        )


@pytest.mark.random
@pytest.mark.scenario("S-SECTOR-8SUB")
@pytest.mark.asyncio
async def test_random_sector_eight_subpages(uca_wrapper_dtlb_load_env, rng):
    """Random ppn_low mapping across all eight subpages in shuffled order."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(2):
        asid = rng.getrandbits(16)
        tag = _random_tag(rng)
        ppn_base = _random_ppn_base(rng)
        ppn_low = _random_ppn_low(rng)
        entry = _leaf_entry(
            tag,
            asid=asid,
            ppn_base=ppn_base,
            valididx_mask=0xFF,
            ppn_low=ppn_low,
        )
        env.set_context(satp_asid=asid)
        await env.reset()
        await env.write(entry)
        order = list(range(8))
        rng.shuffle(order)
        for subpage in order:
            port = rng.randrange(READ_PORTS)
            vpn = (tag << 3) | subpage
            expected_ppn = ppn_base | ppn_low[subpage]
            _, _, response = await _one_beat(env, reads={port: _read(vpn)})
            env.check_response(
                "M-SECTOR-8SUB",
                response,
                {port: {"hit": 1, "ppn_0": expected_ppn}},
            )
            coverage.sample_sector(
                port, subpage, "single", "valid_subpage", response.hit(port)
            )


@pytest.mark.random
@pytest.mark.scenario("S-SECTOR-SAMEPAGE")
@pytest.mark.asyncio
async def test_random_sector_same_page_4port(uca_wrapper_dtlb_load_env, rng):
    """Random entry queried by all four ports concurrently on one subpage."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(3):
        asid = rng.getrandbits(16)
        tag = _random_tag(rng)
        ppn_base = _random_ppn_base(rng)
        ppn_low = _random_ppn_low(rng)
        subpage = rng.randrange(8)
        entry = _leaf_entry(
            tag,
            asid=asid,
            ppn_base=ppn_base,
            valididx_mask=1 << subpage,
            ppn_low=ppn_low,
        )
        vpn = (tag << 3) | subpage
        expected_ppn = ppn_base | ppn_low[subpage]
        env.set_context(satp_asid=asid)
        await env.reset()
        await env.write(entry)
        reads = {port: _read(vpn) for port in range(READ_PORTS)}
        _, _, response = await _one_beat(env, reads=reads)
        for port in range(READ_PORTS):
            coverage.sample_sector(
                port, subpage, "same_page_4port", "valid_subpage", response.hit(port)
            )
        env.check_response(
            "M-SECTOR-SAMEPAGE",
            response,
            {port: {"hit": 1, "ppn_0": expected_ppn} for port in range(READ_PORTS)},
        )


@pytest.mark.random
@pytest.mark.scenario("S-SECTOR-DIFFPAGE")
@pytest.mark.asyncio
async def test_random_sector_diff_page_4port(uca_wrapper_dtlb_load_env, rng):
    """Random four-port mix of hit/unset-subpage/unwritten categories."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(4):
        asid = rng.getrandbits(16)
        tag_a, tag_b = _distinct_tags(rng, 2)
        ppn_base_a = _random_ppn_base(rng)
        ppn_base_b = _random_ppn_base(rng)
        ppn_low_a = _random_ppn_low(rng)
        ppn_low_b = _random_ppn_low(rng)
        mask_a = rng.randrange(1, 255)
        mask_b = rng.randrange(1, 256)
        valid_a = [k for k in range(8) if (mask_a >> k) & 1]
        unset_a = [k for k in range(8) if not (mask_a >> k) & 1]
        valid_b = [k for k in range(8) if (mask_b >> k) & 1]
        entry_a = _leaf_entry(
            tag_a,
            asid=asid,
            ppn_base=ppn_base_a,
            valididx_mask=mask_a,
            ppn_low=ppn_low_a,
        )
        entry_b = _leaf_entry(
            tag_b,
            asid=asid,
            ppn_base=ppn_base_b,
            valididx_mask=mask_b,
            ppn_low=ppn_low_b,
        )
        env.set_context(satp_asid=asid)
        await env.reset()
        await env.write(entry_a)
        await _one_beat(env, reads=None)
        await env.write(entry_b)

        sub_hit_a = rng.choice(valid_a)
        sub_unset_a = rng.choice(unset_a)
        sub_hit_b = rng.choice(valid_b)
        unwritten_tag = _random_tag(rng)
        while unwritten_tag in (tag_a, tag_b):
            unwritten_tag = _random_tag(rng)
        unwritten_subpage = rng.randrange(8)

        categories = ["hit_a", "unset_a", "unwritten", "hit_b"]
        rng.shuffle(categories)
        reads = {}
        expected = {}
        case_for_port = {}
        for port, category in enumerate(categories):
            if category == "hit_a":
                vpn = (tag_a << 3) | sub_hit_a
                expected[port] = {
                    "hit": 1,
                    "ppn_0": ppn_base_a | ppn_low_a[sub_hit_a],
                }
                case_for_port[port] = "valid_subpage"
            elif category == "unset_a":
                vpn = (tag_a << 3) | sub_unset_a
                expected[port] = {"hit": 0}
                case_for_port[port] = "unset_subpage"
            elif category == "unwritten":
                vpn = (unwritten_tag << 3) | unwritten_subpage
                expected[port] = {"hit": 0}
                case_for_port[port] = "unwritten_page"
            else:
                vpn = (tag_b << 3) | sub_hit_b
                expected[port] = {
                    "hit": 1,
                    "ppn_0": ppn_base_b | ppn_low_b[sub_hit_b],
                }
                case_for_port[port] = "valid_subpage"
            reads[port] = _read(vpn)
        _, _, response = await _one_beat(env, reads=reads)
        for port in range(READ_PORTS):
            coverage.sample_sector(
                port,
                reads[port]["vpn"] & 0x7,
                "diff_page_4port",
                case_for_port[port],
                response.hit(port),
            )
        env.check_response("M-SECTOR-DIFFPAGE", response, expected)


@pytest.mark.random
@pytest.mark.scenario("S-ID-ASID")
@pytest.mark.asyncio
async def test_random_id_asid(uca_wrapper_dtlb_load_env, ut_check, rng):
    """Random 16-bit ASID and entry values: match, single change, restore."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(3):
        asid = rng.getrandbits(16)
        other_asid = _other_16(asid, rng)
        tag = _random_tag(rng)
        ppn_base = _random_ppn_base(rng)
        ppn_low = _random_ppn_low(rng)
        subpage = rng.randrange(8)
        entry = _leaf_entry(
            tag,
            asid=asid,
            ppn_base=ppn_base,
            valididx_mask=1 << subpage,
            ppn_low=ppn_low,
        )
        vpn = (tag << 3) | subpage
        expected_ppn = ppn_base | ppn_low[subpage]
        env.set_context(satp_asid=asid)
        await env.reset()
        await env.write(entry)

        port_hit = rng.randrange(READ_PORTS)
        _, _, r_hit = await _one_beat(env, reads={port_hit: _read(vpn)})
        assert r_hit.hit(port_hit) == 1
        assert r_hit.field(port_hit, "ppn_0") == expected_ppn
        coverage.sample_id("non_global_asid_hit", r_hit.hit(port_hit))

        env.set_context(satp_asid=other_asid)
        port_miss = rng.randrange(READ_PORTS)
        _, _, r_miss = await _one_beat(env, reads={port_miss: _read(vpn)})
        env.check_response("M-ID-ASID-MISS", r_miss, {port_miss: {"hit": 0}})
        coverage.sample_id("non_global_asid_miss", r_miss.hit(port_miss))

        env.set_context(satp_asid=asid)
        port_restore = rng.randrange(READ_PORTS)
        _, _, r_restore = await _one_beat(env, reads={port_restore: _read(vpn)})
        env.check_response(
            "M-ID-ASID-RESTORE",
            r_restore,
            {port_restore: {"hit": 1, "ppn_0": expected_ppn}},
        )
        coverage.sample_id("non_global_asid_restore", r_restore.hit(port_restore))


@pytest.mark.random
@pytest.mark.scenario("S-ID-VMID")
@pytest.mark.asyncio
async def test_random_id_vmid(uca_wrapper_dtlb_load_env, rng):
    """Random 14-bit VMID/ASID and entry values: match, change, restore."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(3):
        vsatp_asid = rng.getrandbits(16)
        vmid = rng.getrandbits(14)
        other_vmid = _other_14(vmid, rng)
        tag = _random_tag(rng)
        ppn_base = _random_ppn_base(rng)
        ppn_low = _random_ppn_low(rng)
        subpage = rng.randrange(8)
        entry = _leaf_entry(
            tag,
            asid=vsatp_asid,
            vmid=vmid,
            s2xlate=1,
            ppn_base=ppn_base,
            valididx_mask=1 << subpage,
            ppn_low=ppn_low,
        )
        vpn = (tag << 3) | subpage
        expected_ppn = ppn_base | ppn_low[subpage]
        env.set_context(vsatp_asid=vsatp_asid, hgatp_vmid=vmid)
        await env.reset()
        await env.write(entry)

        port_hit = rng.randrange(READ_PORTS)
        _, _, r_hit = await _one_beat(
            env, reads={port_hit: _read(vpn, s2xlate=1)}
        )
        assert r_hit.hit(port_hit) == 1
        assert r_hit.field(port_hit, "ppn_0") == expected_ppn
        coverage.sample_id("non_global_vmid_hit", r_hit.hit(port_hit))

        env.set_context(hgatp_vmid=other_vmid)
        port_miss = rng.randrange(READ_PORTS)
        _, _, r_miss = await _one_beat(
            env, reads={port_miss: _read(vpn, s2xlate=1)}
        )
        env.check_response("M-ID-VMID-MISS", r_miss, {port_miss: {"hit": 0}})
        coverage.sample_id("non_global_vmid_miss", r_miss.hit(port_miss))

        env.set_context(hgatp_vmid=vmid)
        port_restore = rng.randrange(READ_PORTS)
        _, _, r_restore = await _one_beat(
            env, reads={port_restore: _read(vpn, s2xlate=1)}
        )
        env.check_response(
            "M-ID-VMID-RESTORE",
            r_restore,
            {port_restore: {"hit": 1, "ppn_0": expected_ppn}},
        )
        coverage.sample_id("non_global_vmid_restore", r_restore.hit(port_restore))


@pytest.mark.random
@pytest.mark.scenario("S-ID-GLOBAL")
@pytest.mark.asyncio
async def test_random_id_global(uca_wrapper_dtlb_load_env, rng):
    """Random global entries: ASID exempt, non-zero mode VMID checked."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(3):
        asid = rng.getrandbits(16)
        other_asid = _other_16(asid, rng)
        tag = _random_tag(rng)
        ppn_base = _random_ppn_base(rng)
        ppn_low = _random_ppn_low(rng)
        subpage = rng.randrange(8)
        entry_g = _leaf_entry(
            tag,
            asid=asid,
            perm_g=1,
            ppn_base=ppn_base,
            valididx_mask=1 << subpage,
            ppn_low=ppn_low,
        )
        vpn = (tag << 3) | subpage
        expected_ppn = ppn_base | ppn_low[subpage]
        env.set_context(satp_asid=asid)
        await env.reset()
        await env.write(entry_g)
        port_hit = rng.randrange(READ_PORTS)
        _, _, r_hit = await _one_beat(env, reads={port_hit: _read(vpn)})
        assert r_hit.hit(port_hit) == 1
        assert r_hit.field(port_hit, "ppn_0") == expected_ppn

        env.set_context(satp_asid=other_asid)
        port_exempt = rng.randrange(READ_PORTS)
        _, _, r_exempt = await _one_beat(env, reads={port_exempt: _read(vpn)})
        env.check_response(
            "M-ID-GLOBAL-ASID-EXEMPT",
            r_exempt,
            {port_exempt: {"hit": 1, "ppn_0": expected_ppn}},
        )
        coverage.sample_id("global_asid_exempt_hit", r_exempt.hit(port_exempt))

    for _ in range(3):
        vsatp_asid = rng.getrandbits(16)
        vmid = rng.getrandbits(14)
        other_vmid = _other_14(vmid, rng)
        tag = _random_tag(rng)
        ppn_base = _random_ppn_base(rng)
        ppn_low = _random_ppn_low(rng)
        subpage = rng.randrange(8)
        entry_g2 = _leaf_entry(
            tag,
            asid=vsatp_asid,
            vmid=vmid,
            perm_g=1,
            s2xlate=1,
            ppn_base=ppn_base,
            valididx_mask=1 << subpage,
            ppn_low=ppn_low,
        )
        vpn = (tag << 3) | subpage
        expected_ppn = ppn_base | ppn_low[subpage]
        env.set_context(vsatp_asid=vsatp_asid, hgatp_vmid=vmid)
        await env.reset()
        await env.write(entry_g2)
        port_hit = rng.randrange(READ_PORTS)
        _, _, r_hit = await _one_beat(
            env, reads={port_hit: _read(vpn, s2xlate=1)}
        )
        assert r_hit.hit(port_hit) == 1
        assert r_hit.field(port_hit, "ppn_0") == expected_ppn
        coverage.sample_id("global_vmid_hit", r_hit.hit(port_hit))

        env.set_context(hgatp_vmid=other_vmid)
        port_miss = rng.randrange(READ_PORTS)
        _, _, r_miss = await _one_beat(
            env, reads={port_miss: _read(vpn, s2xlate=1)}
        )
        env.check_response("M-ID-GLOBAL-VMID-CHECK", r_miss, {port_miss: {"hit": 0}})
        coverage.sample_id("global_vmid_miss", r_miss.hit(port_miss))

        env.set_context(hgatp_vmid=vmid)
        port_restore = rng.randrange(READ_PORTS)
        _, _, r_restore = await _one_beat(
            env, reads={port_restore: _read(vpn, s2xlate=1)}
        )
        assert r_restore.hit(port_restore) == 1
        assert r_restore.field(port_restore, "ppn_0") == expected_ppn
        coverage.sample_id("global_vmid_restore", r_restore.hit(port_restore))


@pytest.mark.random
@pytest.mark.scenario("S-PAGE-L1")
@pytest.mark.asyncio
async def test_random_page_l1(uca_wrapper_dtlb_load_env, rng):
    """Random aligned level-1 superpage: in-page, last page, adjacent miss."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(2):
        asid = rng.getrandbits(16)
        vpn_index = rng.randrange(1, (1 << 29) - 1)
        ppn_index = rng.randrange(1, (1 << 27) - 1)
        base_vpn = vpn_index << 9
        base_ppn = ppn_index << 9
        entry = _superpage_entry(
            base_vpn >> 3, level=1, asid=asid, ppn_base=base_ppn
        )
        env.set_context(satp_asid=asid)
        await env.reset()
        await env.write(entry)

        offset_in = rng.randrange(1, 0x200)
        vpn_in = base_vpn | offset_in
        port_in = rng.randrange(READ_PORTS)
        _, _, r_in = await _one_beat(env, reads={port_in: _read(vpn_in)})
        env.check_response(
            "M-PAGE-L1-HIT",
            r_in,
            {port_in: {"hit": 1, "ppn_0": base_ppn | offset_in}},
        )
        coverage.sample_page("l1_in", r_in.hit(port_in))

        vpn_last = base_vpn | 0x1FF
        port_last = rng.randrange(READ_PORTS)
        _, _, r_last = await _one_beat(env, reads={port_last: _read(vpn_last)})
        env.check_response(
            "M-PAGE-L1-LAST",
            r_last,
            {port_last: {"hit": 1, "ppn_0": base_ppn | 0x1FF}},
        )
        coverage.sample_page("l1_last", r_last.hit(port_last))

        vpn_adj = base_vpn + (1 << 9)
        port_adj = rng.randrange(READ_PORTS)
        _, _, r_adj = await _one_beat(env, reads={port_adj: _read(vpn_adj)})
        env.check_response("M-PAGE-L1-ADJ", r_adj, {port_adj: {"hit": 0}})
        coverage.sample_page("l1_adj", r_adj.hit(port_adj))


@pytest.mark.random
@pytest.mark.scenario("S-PAGE-L2")
@pytest.mark.asyncio
async def test_random_page_l2(uca_wrapper_dtlb_load_env, rng):
    """Random aligned level-2 superpage: in-page, last page, adjacent miss."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(2):
        asid = rng.getrandbits(16)
        vpn_index = rng.randrange(1, (1 << 20) - 1)
        ppn_index = rng.randrange(1, (1 << 18) - 1)
        base_vpn = vpn_index << 18
        base_ppn = ppn_index << 18
        entry = _superpage_entry(
            base_vpn >> 3, level=2, asid=asid, ppn_base=base_ppn
        )
        env.set_context(satp_asid=asid)
        await env.reset()
        await env.write(entry)

        offset_in = rng.randrange(1, 1 << 18)
        vpn_in = base_vpn | offset_in
        port_in = rng.randrange(READ_PORTS)
        _, _, r_in = await _one_beat(env, reads={port_in: _read(vpn_in)})
        env.check_response(
            "M-PAGE-L2-HIT",
            r_in,
            {port_in: {"hit": 1, "ppn_0": base_ppn | offset_in}},
        )
        coverage.sample_page("l2_in", r_in.hit(port_in))

        vpn_last = base_vpn | 0x3FFFF
        port_last = rng.randrange(READ_PORTS)
        _, _, r_last = await _one_beat(env, reads={port_last: _read(vpn_last)})
        env.check_response(
            "M-PAGE-L2-LAST",
            r_last,
            {port_last: {"hit": 1, "ppn_0": base_ppn | 0x3FFFF}},
        )
        coverage.sample_page("l2_last", r_last.hit(port_last))

        vpn_adj = base_vpn + (1 << 18)
        port_adj = rng.randrange(READ_PORTS)
        _, _, r_adj = await _one_beat(env, reads={port_adj: _read(vpn_adj)})
        env.check_response("M-PAGE-L2-ADJ", r_adj, {port_adj: {"hit": 0}})
        coverage.sample_page("l2_adj", r_adj.hit(port_adj))


@pytest.mark.random
@pytest.mark.scenario("S-PAGE-L3")
@pytest.mark.asyncio
async def test_random_page_l3(uca_wrapper_dtlb_load_env, rng):
    """Random aligned level-3 superpage: in-page, last page, adjacent miss."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(2):
        asid = rng.getrandbits(16)
        vpn_index = rng.randrange(1, 2045)
        ppn_index = rng.randrange(1, 511)
        base_vpn = vpn_index << 27
        base_ppn = ppn_index << 27
        entry = _superpage_entry(
            base_vpn >> 3, level=3, asid=asid, ppn_base=base_ppn
        )
        env.set_context(satp_asid=asid)
        await env.reset()
        await env.write(entry)

        offset_in = rng.randrange(1, 1 << 27)
        vpn_in = base_vpn | offset_in
        port_in = rng.randrange(READ_PORTS)
        _, _, r_in = await _one_beat(env, reads={port_in: _read(vpn_in)})
        env.check_response(
            "M-PAGE-L3-HIT",
            r_in,
            {port_in: {"hit": 1, "ppn_0": base_ppn | offset_in}},
        )
        coverage.sample_page("l3_in", r_in.hit(port_in))

        vpn_last = base_vpn | 0x7FFFFFF
        port_last = rng.randrange(READ_PORTS)
        _, _, r_last = await _one_beat(env, reads={port_last: _read(vpn_last)})
        env.check_response(
            "M-PAGE-L3-LAST",
            r_last,
            {port_last: {"hit": 1, "ppn_0": base_ppn | 0x7FFFFFF}},
        )
        coverage.sample_page("l3_last", r_last.hit(port_last))

        vpn_adj = base_vpn + (1 << 27)
        port_adj = rng.randrange(READ_PORTS)
        _, _, r_adj = await _one_beat(env, reads={port_adj: _read(vpn_adj)})
        env.check_response("M-PAGE-L3-ADJ", r_adj, {port_adj: {"hit": 0}})
        coverage.sample_page("l3_adj", r_adj.hit(port_adj))


@pytest.mark.random
@pytest.mark.scenario("S-PAGE-N1")
@pytest.mark.asyncio
async def test_random_page_n1(uca_wrapper_dtlb_load_env, rng):
    """Random N=1 zero-level: low four-bit replacement and bit-4 boundary."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(3):
        asid = rng.getrandbits(16)
        vpn_index = rng.randrange(1, (1 << 33) - 1)
        ppn_index = rng.randrange(1, (1 << 32) - 1)
        base_vpn = vpn_index << 5
        base_ppn = ppn_index << 4
        entry = _superpage_entry(
            base_vpn >> 3, level=0, asid=asid, ppn_base=base_ppn, n=1
        )
        env.set_context(satp_asid=asid)
        await env.reset()
        await env.write(entry)

        offset_in = rng.randrange(0, 16)
        vpn_in = base_vpn | offset_in
        port_in = rng.randrange(READ_PORTS)
        _, _, r_in = await _one_beat(env, reads={port_in: _read(vpn_in)})
        env.check_response(
            "M-PAGE-N1-HIT",
            r_in,
            {port_in: {"hit": 1, "ppn_0": base_ppn | offset_in}},
        )
        coverage.sample_page("n1_in", r_in.hit(port_in))

        vpn_adj = base_vpn | 0x10
        port_adj = rng.randrange(READ_PORTS)
        _, _, r_adj = await _one_beat(env, reads={port_adj: _read(vpn_adj)})
        env.check_response("M-PAGE-N1-ADJ", r_adj, {port_adj: {"hit": 0}})
        coverage.sample_page("n1_adj", r_adj.hit(port_adj))


@pytest.mark.random
@pytest.mark.scenario("S-COLLISION-NOBYPASS")
@pytest.mark.asyncio
async def test_random_collision_nobypass(uca_wrapper_dtlb_load_env, rng):
    """Random key: same-edge write/read no bypass, next read sees new key."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(3):
        asid = rng.getrandbits(16)
        tag = _random_tag(rng)
        ppn_base = _random_ppn_base(rng)
        ppn_low = _random_ppn_low(rng)
        subpage = rng.randrange(8)
        entry_b = _leaf_entry(
            tag,
            asid=asid,
            ppn_base=ppn_base,
            valididx_mask=1 << subpage,
            ppn_low=ppn_low,
        )
        vpn_b = (tag << 3) | subpage
        expected_ppn = ppn_base | ppn_low[subpage]
        env.set_context(satp_asid=asid)
        await env.reset()
        port_coll = rng.randrange(READ_PORTS)
        _, _, r_coll = await _one_beat(
            env, reads={port_coll: _read(vpn_b)}, write=entry_b
        )
        env.check_response(
            "M-COLLISION-NOBYPASS", r_coll, {port_coll: {"hit": 0}}
        )
        coverage.sample_collision("nobypass_new_miss", r_coll.hit(port_coll))

        port_next = rng.randrange(READ_PORTS)
        _, _, r_next = await _one_beat(env, reads={port_next: _read(vpn_b)})
        env.check_response(
            "M-COLLISION-NEXT-NEW",
            r_next,
            {port_next: {"hit": 1, "ppn_0": expected_ppn}},
        )
        coverage.sample_collision("next_new_visible", r_next.hit(port_next))


@pytest.mark.random
@pytest.mark.scenario("S-COLLISION-SAME")
@pytest.mark.asyncio
async def test_random_collision_same(uca_wrapper_dtlb_load_env, rng):
    """Random keys: same-way collision excludes old target, next read hits B."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(3):
        asid = rng.getrandbits(16)
        tag_a, tag_b = _distinct_tags(rng, 2)
        ppn_base_a = _random_ppn_base(rng)
        ppn_base_b = _random_ppn_base(rng)
        ppn_low_a = _random_ppn_low(rng)
        ppn_low_b = _random_ppn_low(rng)
        sub_a = rng.randrange(8)
        sub_b = rng.randrange(8)
        entry_a = _leaf_entry(
            tag_a,
            asid=asid,
            ppn_base=ppn_base_a,
            valididx_mask=1 << sub_a,
            ppn_low=ppn_low_a,
        )
        entry_b = _leaf_entry(
            tag_b,
            asid=asid,
            ppn_base=ppn_base_b,
            valididx_mask=1 << sub_b,
            ppn_low=ppn_low_b,
        )
        vpn_a = (tag_a << 3) | sub_a
        vpn_b = (tag_b << 3) | sub_b
        expected_ppn_b = ppn_base_b | ppn_low_b[sub_b]
        env.set_context(satp_asid=asid)
        await env.reset()
        await env.write(entry_a)

        port_coll = rng.randrange(READ_PORTS)
        _, _, r_coll = await _one_beat(
            env, reads={port_coll: _read(vpn_a)}, write=entry_b
        )
        env.check_response("M-COLLISION-OLDMASK", r_coll, {port_coll: {"hit": 0}})
        coverage.sample_collision("sameway_old_excluded", r_coll.hit(port_coll))

        port_next = rng.randrange(READ_PORTS)
        _, _, r_next = await _one_beat(env, reads={port_next: _read(vpn_b)})
        env.check_response(
            "M-COLLISION-SAME-NEXT-NEW",
            r_next,
            {port_next: {"hit": 1, "ppn_0": expected_ppn_b}},
        )
        coverage.sample_collision("next_new_visible", r_next.hit(port_next))


@pytest.mark.random
@pytest.mark.scenario("S-COLLISION-CROSS")
@pytest.mark.asyncio
async def test_random_collision_cross(uca_wrapper_dtlb_load_env, rng):
    """Random keys/ports: different-way collision preserves A and C hits."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(3):
        asid = rng.getrandbits(16)
        tag_a, tag_b, tag_c = _distinct_tags(rng, 3)
        ppn_base_a = _random_ppn_base(rng)
        ppn_base_b = _random_ppn_base(rng)
        ppn_base_c = _random_ppn_base(rng)
        ppn_low_a = _random_ppn_low(rng)
        ppn_low_b = _random_ppn_low(rng)
        ppn_low_c = _random_ppn_low(rng)
        sub_a = rng.randrange(8)
        sub_b = rng.randrange(8)
        sub_c = rng.randrange(8)
        entry_a = _leaf_entry(
            tag_a,
            asid=asid,
            ppn_base=ppn_base_a,
            valididx_mask=1 << sub_a,
            ppn_low=ppn_low_a,
        )
        entry_b = _leaf_entry(
            tag_b,
            asid=asid,
            ppn_base=ppn_base_b,
            valididx_mask=1 << sub_b,
            ppn_low=ppn_low_b,
        )
        entry_c = _leaf_entry(
            tag_c,
            asid=asid,
            ppn_base=ppn_base_c,
            valididx_mask=1 << sub_c,
            ppn_low=ppn_low_c,
        )
        vpn_a = (tag_a << 3) | sub_a
        vpn_b = (tag_b << 3) | sub_b
        vpn_c = (tag_c << 3) | sub_c
        expected_ppn_a = ppn_base_a | ppn_low_a[sub_a]
        expected_ppn_b = ppn_base_b | ppn_low_b[sub_b]
        expected_ppn_c = ppn_base_c | ppn_low_c[sub_c]
        env.set_context(satp_asid=asid)
        await env.reset()
        await env.write(entry_a)
        await _one_beat(env, reads=None)
        await env.write(entry_c)
        await _one_beat(env, reads=None)

        port_a, port_c = rng.sample(range(READ_PORTS), 2)
        reads = {port_a: _read(vpn_a), port_c: _read(vpn_c)}
        _, _, r_coll = await _one_beat(env, reads=reads, write=entry_b)
        env.check_response(
            "M-COLLISION-DIFFWAY",
            r_coll,
            {port_a: {"hit": 1, "ppn_0": expected_ppn_a}},
        )
        env.check_response(
            "M-COLLISION-CROSSPORT",
            r_coll,
            {port_c: {"hit": 1, "ppn_0": expected_ppn_c}},
        )
        coverage.sample_collision("diffway_old_hit", r_coll.hit(port_a))
        coverage.sample_collision("crossport_other_hit", r_coll.hit(port_c))

        port_next = rng.randrange(READ_PORTS)
        _, _, r_next = await _one_beat(env, reads={port_next: _read(vpn_b)})
        env.check_response(
            "M-COLLISION-DIFFWAY",
            r_next,
            {port_next: {"hit": 1, "ppn_0": expected_ppn_b}},
        )
        coverage.sample_collision("next_new_visible", r_next.hit(port_next))


@pytest.mark.random
@pytest.mark.scenario("S-REPLACE-INTERVAL")
@pytest.mark.asyncio
async def test_random_replace_interval(uca_wrapper_dtlb_load_env, rng):
    """Random keys/gaps: spaced writes A then B both reread as hits."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(2):
        asid = rng.getrandbits(16)
        tag_a, tag_b = _distinct_tags(rng, 2)
        ppn_base_a = _random_ppn_base(rng)
        ppn_base_b = _random_ppn_base(rng)
        ppn_low_a = _random_ppn_low(rng)
        ppn_low_b = _random_ppn_low(rng)
        sub_a = rng.randrange(8)
        sub_b = rng.randrange(8)
        entry_a = _leaf_entry(
            tag_a,
            asid=asid,
            ppn_base=ppn_base_a,
            valididx_mask=1 << sub_a,
            ppn_low=ppn_low_a,
        )
        entry_b = _leaf_entry(
            tag_b,
            asid=asid,
            ppn_base=ppn_base_b,
            valididx_mask=1 << sub_b,
            ppn_low=ppn_low_b,
        )
        vpn_a = (tag_a << 3) | sub_a
        vpn_b = (tag_b << 3) | sub_b
        expected_ppn_a = ppn_base_a | ppn_low_a[sub_a]
        expected_ppn_b = ppn_base_b | ppn_low_b[sub_b]
        env.set_context(satp_asid=asid)
        await env.reset()

        await env.write(entry_a)
        for _ in range(rng.randrange(1, 4)):
            await _one_beat(env, reads=None)
        port_a = rng.randrange(READ_PORTS)
        _, _, r_a = await _one_beat(env, reads={port_a: _read(vpn_a)})
        env.check_response(
            "M-REPLACE-INTERVAL-A",
            r_a,
            {port_a: {"hit": 1, "ppn_0": expected_ppn_a}},
        )
        coverage.sample_replace("interval_a_hit", "spaced", r_a.hit(port_a))

        await env.write(entry_b)
        for _ in range(rng.randrange(1, 4)):
            await _one_beat(env, reads=None)
        port_b = rng.randrange(READ_PORTS)
        _, _, r_b = await _one_beat(env, reads={port_b: _read(vpn_b)})
        env.check_response(
            "M-REPLACE-INTERVAL-B",
            r_b,
            {port_b: {"hit": 1, "ppn_0": expected_ppn_b}},
        )
        coverage.sample_replace("interval_b_hit", "spaced", r_b.hit(port_b))

        port_coex = rng.randrange(READ_PORTS)
        _, _, r_coex = await _one_beat(env, reads={port_coex: _read(vpn_a)})
        _ = r_coex.hit(port_coex)


@pytest.mark.random
@pytest.mark.scenario("S-REPLACE-CONSEC")
@pytest.mark.asyncio
async def test_random_replace_consecutive(uca_wrapper_dtlb_load_env, rng):
    """Random consecutive write chain: last written key is always queryable."""
    env = uca_wrapper_dtlb_load_env
    for _ in range(2):
        asid = rng.getrandbits(16)
        count = rng.randrange(2, 5)
        tags = _distinct_tags(rng, count)
        keys = []
        for tag in tags:
            ppn_base = _random_ppn_base(rng)
            ppn_low = _random_ppn_low(rng)
            subpage = rng.randrange(8)
            entry = _leaf_entry(
                tag,
                asid=asid,
                ppn_base=ppn_base,
                valididx_mask=1 << subpage,
                ppn_low=ppn_low,
            )
            vpn = (tag << 3) | subpage
            expected_ppn = ppn_base | ppn_low[subpage]
            keys.append((entry, vpn, expected_ppn))
        env.set_context(satp_asid=asid)
        await env.reset()
        for entry, _, _ in keys:
            await env.write(entry)
        for _ in range(rng.randrange(1, 4)):
            await _one_beat(env, reads=None)

        for entry, vpn, _ in keys[:-1]:
            port_old = rng.randrange(READ_PORTS)
            _, _, r_old = await _one_beat(env, reads={port_old: _read(vpn)})
            _ = r_old.hit(port_old)

        _, last_vpn, expected_last_ppn = keys[-1]
        port_last = rng.randrange(READ_PORTS)
        _, _, r_last = await _one_beat(env, reads={port_last: _read(last_vpn)})
        env.check_response(
            "M-REPLACE-CONSEC-LAST",
            r_last,
            {port_last: {"hit": 1, "ppn_0": expected_last_ppn}},
        )
        coverage.sample_replace("consec_last_hit", "consecutive", r_last.hit(port_last))


@pytest.mark.random
@pytest.mark.scenario("S-REPLACE-FULL")
@pytest.mark.asyncio
async def test_random_replace_full_table(uca_wrapper_dtlb_load_env, rng):
    """Random 48-entry fill and replacement writes; last written key queryable."""
    env = uca_wrapper_dtlb_load_env
    asid = rng.getrandbits(16)
    extra = rng.randrange(1, 4)
    tags = _distinct_tags(rng, 48 + extra)
    keys = []
    for tag in tags:
        ppn_base = _random_ppn_base(rng)
        ppn_low = _random_ppn_low(rng)
        subpage = rng.randrange(8)
        entry = _leaf_entry(
            tag,
            asid=asid,
            ppn_base=ppn_base,
            valididx_mask=1 << subpage,
            ppn_low=ppn_low,
        )
        vpn = (tag << 3) | subpage
        expected_ppn = ppn_base | ppn_low[subpage]
        keys.append((entry, vpn, expected_ppn))

    env.set_context(satp_asid=asid)
    await env.reset()
    for entry, _, _ in keys[:48]:
        await env.write(entry)
        await _one_beat(env, reads=None)

    _, vpn_fill, expected_fill_ppn = keys[47]
    port_fill = rng.randrange(READ_PORTS)
    _, _, r_fill = await _one_beat(env, reads={port_fill: _read(vpn_fill)})
    env.check_response(
        "M-REPLACE-FULL-LAST",
        r_fill,
        {port_fill: {"hit": 1, "ppn_0": expected_fill_ppn}},
    )
    coverage.sample_replace("full_fill_48", "spaced", r_fill.hit(port_fill))

    for entry, vpn_i, expected_i in keys[48:]:
        await env.write(entry)
        await _one_beat(env, reads=None)
        port_i = rng.randrange(READ_PORTS)
        _, _, r_i = await _one_beat(env, reads={port_i: _read(vpn_i)})
        env.check_response(
            "M-REPLACE-FULL-LAST",
            r_i,
            {port_i: {"hit": 1, "ppn_0": expected_i}},
        )
        coverage.sample_replace("full_last_hit", "spaced", r_i.hit(port_i))
