"""Basic transaction-API functional tests on the real TlbStorageWrapper_1 DUT.

Every node drives a legal transaction through the public four-event API
(issue_request -> wait_accept -> wait_response -> finish), compares the
contract-specified first response against independent expected values through
ut_check, and settles all obligations with a bounded finish.  Expected values
come only from TlbStorageWrapper_1/component_spec.md (CK-COLD, CK-SECTOR);
they are never derived from observed DUT output.
"""

import pytest

from suites.memblock.mmu.testbenches.wrapper_dtlb_load import coverage
from suites.memblock.mmu.testbenches.wrapper_dtlb_load.env.ucagent import (
    EXPECTED_EMPTY_TABLE_MISS,
    MINIMAL_WRITE_ENTRY,
    READ_PORTS,
    empty_table_expectation,
    minimal_read_request,
)

SECTOR_HIT_VPN = 0x12342
SECTOR_UNSET_SUBPAGE_VPN = 0x12343
SECOND_ENTRY_VPN = 0x12442
SECOND_ENTRY_TAG = 0x2488
SECOND_ENTRY_PPN = 0x45670 >> 3
SECOND_ENTRY_PPN_LOW_2 = 3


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


@pytest.mark.api
@pytest.mark.scenario("S-COLD-PERPORT")
@pytest.mark.asyncio
async def test_api_cold_perport_read_misses(uca_wrapper_dtlb_load_env, ut_check):
    """Empty table after reset: each read port alone returns hit=0."""
    env = uca_wrapper_dtlb_load_env
    await env.reset()
    for port in range(READ_PORTS):
        handle, acceptance, response = await _one_beat(
            env, reads=minimal_read_request(port=port, vpn=0x12340 + port)
        )
        assert acceptance.active_ports == (port,)
        assert response.ports == (port,)
        env.check_response(
            "M-COLD-PERPORT", response, {port: dict(EXPECTED_EMPTY_TABLE_MISS)}
        )


@pytest.mark.api
@pytest.mark.scenario("S-COLD-4PORT")
@pytest.mark.asyncio
async def test_api_cold_four_ports_concurrent(uca_wrapper_dtlb_load_env, ut_check):
    """Empty table after reset: four concurrent ports all return hit=0."""
    env = uca_wrapper_dtlb_load_env
    await env.reset()
    reads = {
        port: {"vpn": 0x20000 + port, "s2xlate": 0, "fromHwPrefetch": 0}
        for port in range(READ_PORTS)
    }
    handle, acceptance, response = await _one_beat(env, reads=reads)
    assert acceptance.request_mask == 0b1111
    assert acceptance.active_ports == (0, 1, 2, 3)
    assert response.ports == (0, 1, 2, 3)
    env.check_response(
        "M-COLD-4PORT", response, empty_table_expectation(range(READ_PORTS))
    )


@pytest.mark.api
@pytest.mark.scenario("S-COLD-BUBBLE")
@pytest.mark.asyncio
async def test_api_cold_bubble_is_not_consumed(uca_wrapper_dtlb_load_env, ut_check):
    """A valid read, a bubble beat and a resumed valid read settle cleanly."""
    env = uca_wrapper_dtlb_load_env
    await env.reset()
    _, _, first = await _one_beat(env, reads=minimal_read_request(port=0))
    assert first.ports == (0,)
    env.check_response("M-COLD-BUBBLE", first, {0: dict(EXPECTED_EMPTY_TABLE_MISS)})

    _, bubble_acceptance, bubble = await _one_beat(env, reads=None)
    assert bubble_acceptance.request_mask == 0
    assert bubble_acceptance.active_ports == ()
    assert bubble.ports == ()

    _, _, second = await _one_beat(env, reads=minimal_read_request(port=1))
    assert second.ports == (1,)
    env.check_response("M-COLD-BUBBLE", second, {1: dict(EXPECTED_EMPTY_TABLE_MISS)})

    valid_requests = 2
    consumable = [r for r in (first, second) if r.ports]
    ut_check(
        "M-COLD-BUBBLE",
        expected=(valid_requests, 0),
        actual=(len(consumable), len(bubble.ports)),
    )


@pytest.mark.api
@pytest.mark.scenario("S-SECTOR-POS")
@pytest.mark.asyncio
async def test_api_sector_positive_and_port_rotate(uca_wrapper_dtlb_load_env, ut_check):
    """CK-SECTOR positive entry: subpage 2 hits on every rotated read port."""
    env = uca_wrapper_dtlb_load_env
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(MINIMAL_WRITE_ENTRY)
    observed = []
    for port in range(READ_PORTS):
        handle, acceptance, response = await _one_beat(
            env,
            reads={
                port: {
                    "vpn": SECTOR_HIT_VPN,
                    "s2xlate": 0,
                    "fromHwPrefetch": 0,
                }
            },
        )
        assert acceptance.active_ports == (port,)
        coverage.sample_sector(
            port, SECTOR_HIT_VPN & 0x7, "single", "valid_subpage", response.hit(port)
        )
        env.check_response(
            "M-SECTOR-HIT-PPN",
            response,
            {port: {"hit": 1, "ppn_0": 0x34565}},
        )
        observed.append((port, response.hit(port), response.field(port, "ppn_0")))
    ut_check(
        "M-SECTOR-PORT-ROTATE",
        expected=[(port, 1, 0x34565) for port in range(READ_PORTS)],
        actual=observed,
    )


@pytest.mark.api
@pytest.mark.scenario("S-SECTOR-NEG-SUBPAGE")
@pytest.mark.asyncio
async def test_api_sector_unset_subpage_misses(uca_wrapper_dtlb_load_env, ut_check):
    """CK-SECTOR negative control: querying unset subpage 3 returns hit=0."""
    env = uca_wrapper_dtlb_load_env
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(MINIMAL_WRITE_ENTRY)
    handle, acceptance, response = await _one_beat(
        env,
        reads={
            0: {
                "vpn": SECTOR_UNSET_SUBPAGE_VPN,
                "s2xlate": 0,
                "fromHwPrefetch": 0,
            }
        },
    )
    assert acceptance.active_ports == (0,)
    coverage.sample_sector(
        0,
        SECTOR_UNSET_SUBPAGE_VPN & 0x7,
        "single",
        "unset_subpage",
        response.hit(0),
    )
    env.check_response("M-SECTOR-MISS-SUBPAGE", response, {0: {"hit": 0}})


@pytest.mark.api
@pytest.mark.scenario("S-SECTOR-NEG-VALIDIDX")
@pytest.mark.asyncio
async def test_api_sector_cleared_valididx_misses(uca_wrapper_dtlb_load_env, ut_check):
    """CK-SECTOR negative control: clearing valididx bit 2 makes subpage 2 miss."""
    env = uca_wrapper_dtlb_load_env
    entry = dict(MINIMAL_WRITE_ENTRY)
    entry["s1_valididx_2"] = 0
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(entry)
    handle, acceptance, response = await _one_beat(
        env,
        reads={
            0: {
                "vpn": SECTOR_HIT_VPN,
                "s2xlate": 0,
                "fromHwPrefetch": 0,
            }
        },
    )
    assert acceptance.active_ports == (0,)
    coverage.sample_sector(
        0, SECTOR_HIT_VPN & 0x7, "single", "valididx_cleared", response.hit(0)
    )
    env.check_response("M-SECTOR-MISS-VALIDIDX", response, {0: {"hit": 0}})


@pytest.mark.api
@pytest.mark.scenario("S-SECTOR-8SUB")
@pytest.mark.asyncio
async def test_api_sector_eight_subpages(uca_wrapper_dtlb_load_env, ut_check):
    """CK-SECTOR coverage: all 8 valid subpages select their own ppn_low."""
    env = uca_wrapper_dtlb_load_env
    entry = {
        "s2xlate": 0,
        "s1_entry_tag": 0x2468,
        "s1_entry_asid": 3,
        "s1_entry_level": 0,
        "s1_entry_v": 1,
        "s1_entry_perm_r": 1,
        "s1_entry_perm_a": 1,
        "s1_entry_ppn": 0x34560 >> 3,
    }
    for subpage in range(8):
        entry[f"s1_valididx_{subpage}"] = 1
        entry[f"s1_ppn_low_{subpage}"] = subpage
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(entry)
    for subpage in range(8):
        port = subpage % READ_PORTS
        handle, acceptance, response = await _one_beat(
            env,
            reads={
                port: {
                    "vpn": 0x12340 + subpage,
                    "s2xlate": 0,
                    "fromHwPrefetch": 0,
                }
            },
        )
        assert acceptance.active_ports == (port,)
        coverage.sample_sector(
            port, subpage, "single", "valid_subpage", response.hit(port)
        )
        env.check_response(
            "M-SECTOR-8SUB",
            response,
            {port: {"hit": 1, "ppn_0": 0x34560 | subpage}},
        )


@pytest.mark.api
@pytest.mark.scenario("S-SECTOR-SAMEPAGE")
@pytest.mark.asyncio
async def test_api_sector_four_ports_same_page(uca_wrapper_dtlb_load_env, ut_check):
    """CK-SECTOR concurrency: four ports query the same valid subpage."""
    env = uca_wrapper_dtlb_load_env
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(MINIMAL_WRITE_ENTRY)
    reads = {
        port: {"vpn": SECTOR_HIT_VPN, "s2xlate": 0, "fromHwPrefetch": 0}
        for port in range(READ_PORTS)
    }
    handle, acceptance, response = await _one_beat(env, reads=reads)
    assert acceptance.active_ports == (0, 1, 2, 3)
    for port in range(READ_PORTS):
        coverage.sample_sector(
            port,
            SECTOR_HIT_VPN & 0x7,
            "same_page_4port",
            "valid_subpage",
            response.hit(port),
        )
    env.check_response(
        "M-SECTOR-SAMEPAGE",
        response,
        {port: {"hit": 1, "ppn_0": 0x34565} for port in range(READ_PORTS)},
    )


@pytest.mark.api
@pytest.mark.scenario("S-SECTOR-DIFFPAGE")
@pytest.mark.asyncio
async def test_api_sector_four_ports_different_pages(uca_wrapper_dtlb_load_env, ut_check):
    """CK-SECTOR concurrency: mixed hit/miss per port with no cross-talk."""
    env = uca_wrapper_dtlb_load_env
    second_entry = {
        "s2xlate": 0,
        "s1_entry_tag": SECOND_ENTRY_TAG,
        "s1_entry_asid": 3,
        "s1_entry_level": 0,
        "s1_entry_v": 1,
        "s1_entry_perm_r": 1,
        "s1_entry_perm_a": 1,
        "s1_entry_ppn": SECOND_ENTRY_PPN,
        "s1_valididx_2": 1,
        "s1_ppn_low_2": SECOND_ENTRY_PPN_LOW_2,
    }
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(MINIMAL_WRITE_ENTRY)
    await _one_beat(env, reads=None)
    await env.write(second_entry)
    reads = {
        0: {"vpn": SECTOR_HIT_VPN, "s2xlate": 0, "fromHwPrefetch": 0},
        1: {"vpn": SECTOR_UNSET_SUBPAGE_VPN, "s2xlate": 0, "fromHwPrefetch": 0},
        2: {"vpn": 0x12352, "s2xlate": 0, "fromHwPrefetch": 0},
        3: {"vpn": SECOND_ENTRY_VPN, "s2xlate": 0, "fromHwPrefetch": 0},
    }
    handle, acceptance, response = await _one_beat(env, reads=reads)
    assert acceptance.active_ports == (0, 1, 2, 3)
    sector_cases = {
        0: "valid_subpage",
        1: "unset_subpage",
        2: "unwritten_page",
        3: "valid_subpage",
    }
    for port, request in reads.items():
        coverage.sample_sector(
            port,
            request["vpn"] & 0x7,
            "diff_page_4port",
            sector_cases[port],
            response.hit(port),
        )
    expected = {
        0: {"hit": 1, "ppn_0": 0x34565},
        1: {"hit": 0},
        2: {"hit": 0},
        3: {"hit": 1, "ppn_0": (SECOND_ENTRY_PPN << 3) | SECOND_ENTRY_PPN_LOW_2},
    }
    env.check_response("M-SECTOR-DIFFPAGE", response, expected)
