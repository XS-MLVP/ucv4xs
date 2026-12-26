"""Way-sweep coverage tests for the real TLBFA_3 DUT.

The 48-entry fully associative table accepts legal writes for every way 0..47.
These tests write every way with three alternating payloads so each stored
entry bit is driven through both 0->1 and 1->0 transitions, and each written
entry is compared against an independently derived expectation:

* W1 (all-ones, level=3, n=1, s2xlate=1) hits on its aligned VPN from every
  read route; the PPN is computed with the confirmed large-page low-27-bit
  replacement rule and all response permission/pbmt fields come from the
  write payload.
* W0/W2 (all-zero, level=0, n=0, valididx=0, s2xlate=0) miss because no
  subpage is enabled.
* A final ordinary global sfence clears the non-S2 entries and a follow-up
  read must miss.

Expected values come only from component_spec.md contracts and the actual
write payloads, never from DUT internals.
"""

import pytest

from suites.memblock.mmu.testbenches.tlbfa_dtlb_prefetch.env.ucagent import RESPONSE_FIELD_NAMES

MASK33 = (1 << 33) - 1
MASK35 = (1 << 35) - 1
MASK38 = (1 << 38) - 1
PPN_ONES = MASK33
ALL_ONES_ASID = (1 << 16) - 1
ALL_ONES_VMID = (1 << 14) - 1


def _tag_pair(way):
    tag_zero = ((way + 1) << 24) | 0x12345
    tag_one = MASK35 ^ tag_zero
    return tag_zero, tag_one


def _s1_zero(tag):
    return {
        "entry": {
            "tag": tag,
            "asid": 0,
            "vmid": 0,
            "n": 0,
            "pbmt": 0,
            "perm": {"d": 0, "a": 0, "g": 0, "u": 0, "x": 0, "w": 0, "r": 0},
            "level": 0,
            "v": 0,
            "ppn": 0,
        },
        "ppn_low": {f"ppn_low_{i}": 0 for i in range(8)},
        "valididx": {f"valididx_{i}": 0 for i in range(8)},
        "pteidx": {f"pteidx_{i}": 0 for i in range(8)},
        "pf": 0,
        "af": 0,
    }


def _s1_ones(tag):
    return {
        "entry": {
            "tag": tag,
            "asid": ALL_ONES_ASID,
            "vmid": ALL_ONES_VMID,
            "n": 1,
            "pbmt": 3,
            "perm": {"d": 1, "a": 1, "g": 1, "u": 1, "x": 1, "w": 1, "r": 1},
            "level": 3,
            "v": 1,
            "ppn": PPN_ONES,
        },
        "ppn_low": {f"ppn_low_{i}": 7 for i in range(8)},
        "valididx": {f"valididx_{i}": 1 for i in range(8)},
        "pteidx": {f"pteidx_{i}": 1 for i in range(8)},
        "pf": 1,
        "af": 1,
    }


def _s2_zero():
    return {
        "entry": {
            "tag": 0,
            "vmid": 0,
            "n": 0,
            "pbmt": 0,
            "ppn": 0,
            "perm": {"d": 0, "a": 0, "x": 0, "w": 0, "r": 0},
            "level": 0,
        },
        "gpf": 0,
        "gaf": 0,
    }


def _s2_ones():
    return {
        "entry": {
            "tag": MASK38,
            "vmid": ALL_ONES_VMID,
            "n": 1,
            "pbmt": 3,
            "ppn": MASK38,
            "perm": {"d": 1, "a": 1, "x": 1, "w": 1, "r": 1},
            "level": 3,
        },
        "gpf": 1,
        "gaf": 1,
    }


def _page_ppn(ppn_port, vpn, level):
    base = (ppn_port & MASK33) << 3
    if level == 3:
        return (base & ~0x7FFFFFF) | (vpn & 0x7FFFFFF)
    raise ValueError(f"unsupported page level={level}")


def _expected_ones_response(write_payload, ppn_out):
    s1 = write_payload["bits"]["data"]["s1"]
    s2 = write_payload["bits"]["data"]["s2"]
    expected = {name: 0 for name in RESPONSE_FIELD_NAMES}
    expected["hit"] = 1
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


@pytest.mark.api
@pytest.mark.scenario("S-WAY-SINGLE")
@pytest.mark.asyncio
async def test_way_sweep_all_48_entries_toggle_and_check(uca_tlbfa_dtlb_prefetch_env):
    """Write all 48 ways with alternating payloads and check each hit/miss."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr_zero = env.csr_payload(satp_asid=0)
    csr_ones = env.csr_payload(
        satp_asid=ALL_ONES_ASID,
        vsatp_asid=ALL_ONES_ASID,
        hgatp_vmid=ALL_ONES_VMID,
    )
    reads = 0
    for way in range(48):
        tag_zero, tag_one = _tag_pair(way)
        subpage = way & 7
        vpn_zero = ((tag_zero << 3) | subpage) & MASK38
        vpn_one = ((tag_one << 3) | subpage) & MASK38

        wp_one = env.write_payload(
            way, s2xlate=1, s1=_s1_ones(tag_one), s2=_s2_ones()
        )

        await env.write(way, s2xlate=0, s1=_s1_zero(tag_zero), s2=_s2_zero(), csr=csr_zero)
        await env.write(
            way, s2xlate=1, s1=_s1_ones(tag_one), s2=_s2_ones(), csr=csr_ones
        )

        expected_ppn = _page_ppn(PPN_ONES, vpn_one, 3)
        expected_hit = _expected_ones_response(wp_one, expected_ppn)
        for route in range(3):
            hit_result = await env.read(route, vpn_one, s2xlate=1, csr=csr_ones)
            env.check_response(
                hit_result,
                route,
                expected_hit,
                matrix_id="M-WAY-FIRST" if way == 0 else None,
            )
            reads += 1

        await env.write(way, s2xlate=0, s1=_s1_zero(tag_zero), s2=_s2_zero(), csr=csr_zero)
        for route in range(3):
            miss_result = await env.read(route, vpn_zero, s2xlate=0, csr=csr_zero)
            env.compare_values(
                {"hit": 0},
                {"hit": miss_result.response(route)["hit"]},
            )
            reads += 1

    # Ordinary global sfence clears all non-S2 entries; the rewritten entry must miss.
    await env.fence(rs1=1, rs2=1, hv=0, hg=0, addr=0, id=0, csr=csr_zero)
    tag_zero0, _ = _tag_pair(0)
    vpn_zero0 = ((tag_zero0 << 3) | 0) & MASK38
    after_clear = await env.read(0, vpn_zero0, s2xlate=0, csr=csr_zero)
    env.compare_values(
        {"hit": 0},
        {"hit": after_clear.response(0)["hit"]},
    )
    reads += 1

    status = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] == reads
