"""Basic transaction-API scenarios on the real registered DUT.

Each case drives legal requests through the environment transaction API
(``issue`` -> ``response`` -> ``finish``), checks the first response cycle
against an independent expectation derived from the confirmed component spec,
and verifies that no accepted transaction is left outstanding.
"""

import pytest

from suites.memblock.mmu.testbenches.wrapper_dtlb_prefetch.env.ucagent import (
    ReadRequest,
    SECTOR_HIT_VPN,
    SECTOR_LEAF_ASID,
    SECTOR_MISS_VPN,
    expected_cold_response,
    expected_minimal_leaf,
    minimal_leaf_write,
)


@pytest.mark.api
@pytest.mark.scenario("S-COLD")
@pytest.mark.asyncio
async def test_basic_cold_query_api(uca_wrapper_dtlb_prefetch_env):
    """Cold queries on every read port and three-way concurrent query miss."""
    env = uca_wrapper_dtlb_prefetch_env
    await env.reset()

    for port in (0, 1, 2):
        accepted = await env.issue(
            reads={port: ReadRequest(vpn=0x12340 + port)}
        )
        assert accepted.accepted is True
        assert accepted.read_ports == (port,)
        response = await env.response(
            accepted,
            expected={port: expected_cold_response()},
            matrix_prefix=f"M-COLD-P{port}.",
        )
        assert response.tick == accepted.tick

    concurrent = await env.issue(
        reads={
            0: ReadRequest(vpn=0x12340),
            1: ReadRequest(vpn=0x12348),
            2: ReadRequest(vpn=0x12350),
        }
    )
    assert concurrent.accepted is True
    assert concurrent.read_ports == (0, 1, 2)
    concurrent_response = await env.response(
        concurrent,
        expected={
            0: expected_cold_response(),
            1: expected_cold_response(),
            2: expected_cold_response(),
        },
        matrix_prefix="M-COLD-CONCURRENT.",
    )
    assert concurrent_response.tick == concurrent.tick

    summary = await env.finish()
    assert summary["outstanding"] == 0
    assert summary["cycles"] == summary["responses"]


@pytest.mark.api
@pytest.mark.scenario("S-SECTOR")
@pytest.mark.asyncio
async def test_basic_leaf_write_and_read_api(uca_wrapper_dtlb_prefetch_env):
    """Write one 4 KiB leaf entry, then check a hitting and a missing subpage."""
    env = uca_wrapper_dtlb_prefetch_env
    await env.reset()
    env.set_context(satp_asid=SECTOR_LEAF_ASID)

    entry = minimal_leaf_write()
    write_accepted = await env.issue(write=entry)
    assert write_accepted.accepted is True
    assert write_accepted.write == entry
    await env.response(write_accepted)

    idle_accepted = await env.issue()
    await env.response(idle_accepted)

    hit_accepted = await env.issue(reads={0: ReadRequest(vpn=SECTOR_HIT_VPN)})
    assert hit_accepted.accepted is True
    hit_response = await env.response(
        hit_accepted,
        expected={0: expected_minimal_leaf(SECTOR_HIT_VPN)},
        matrix_prefix="M-SECTOR-HIT.",
    )
    assert hit_response.tick == hit_accepted.tick

    miss_accepted = await env.issue(reads={1: ReadRequest(vpn=SECTOR_MISS_VPN)})
    assert miss_accepted.accepted is True
    miss_response = await env.response(
        miss_accepted,
        expected={1: expected_minimal_leaf(SECTOR_MISS_VPN)},
        matrix_prefix="M-SECTOR-MISS.",
    )
    assert miss_response.tick == miss_accepted.tick

    summary = await env.finish()
    assert summary["outstanding"] == 0
    assert summary["cycles"] == summary["responses"]
