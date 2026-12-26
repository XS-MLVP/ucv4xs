"""Basic real-DUT transaction API scenarios for TLBFA_2.

These cases exercise the complete issue -> accept -> first response ->
independent comparison -> bounded finish path through the transaction API.
Expected values come from the confirmed rules in
``TLBFA_2/component_spec.md`` and the verification specification matrix.
"""

import pytest

from suites.memblock.mmu.testbenches.tlbfa_dtlb_store.coverage import (
    sample_cold_bubble,
    sample_cold_query,
    sample_sector,
)
from suites.memblock.mmu.testbenches.tlbfa_dtlb_store.env.ucagent import (
    expected_cold_read,
    expected_sector_leaf_read,
    minimal_read_request,
    minimal_sector_write_entry,
)


def _assert_response(env, point_id, expected, response):
    env.check_response(point_id, expected=expected, response=response)


@pytest.mark.asyncio
@pytest.mark.api
@pytest.mark.scenario("S-COLD-MISS")
async def test_cold_miss_basic_transaction(uca_tlbfa_dtlb_store_env):
    """Empty table: per-port and dual-port queries miss at the first response."""
    env = uca_tlbfa_dtlb_store_env
    await env.reset()

    port0 = env.issue_read(0, minimal_read_request(0x1234))
    await env.accept(port0, timeout_cycles=1)
    resp0 = await env.receive(port0, timeout_cycles=1)
    sample_cold_query("port0_only", resp0.hit, resp0.multi_hit)
    _assert_response(env, "M-COLD-PERWAY", expected_cold_read(), resp0)

    port1 = env.issue_read(1, minimal_read_request(0x5678))
    await env.accept(port1, timeout_cycles=1)
    resp1 = await env.receive(port1, timeout_cycles=1)
    sample_cold_query("port1_only", resp1.hit, resp1.multi_hit)
    _assert_response(env, "M-COLD-PERWAY", expected_cold_read(), resp1)

    dual0 = env.issue_read(0, minimal_read_request(0x2000))
    dual1 = env.issue_read(1, minimal_read_request(0x3000))
    await env.accept(dual0, timeout_cycles=1)
    assert dual1.accepted
    dual_resp0 = await env.receive(dual0, timeout_cycles=1)
    dual_resp1 = await env.receive(dual1, timeout_cycles=1)
    sample_cold_query("dual_port", dual_resp0.hit, dual_resp0.multi_hit)
    sample_cold_query("dual_port", dual_resp1.hit, dual_resp1.multi_hit)
    env.check(
        "M-COLD-NOTRANSL",
        expected=(0, 0, 0),
        actual=(
            dual_resp0.hit,
            dual_resp1.hit,
            max(dual_resp0.multi_hit, dual_resp1.multi_hit),
        ),
    )
    _assert_response(env, "M-COLD-NOTRANSL", expected_cold_read(), dual_resp0)
    _assert_response(env, "M-COLD-NOTRANSL", expected_cold_read(), dual_resp1)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.delivered == report.responded == report.accepted == 4


@pytest.mark.asyncio
@pytest.mark.api
@pytest.mark.scenario("S-COLD-BUBBLE")
async def test_cold_bubble_does_not_consume_retained_response(uca_tlbfa_dtlb_store_env):
    """A req_valid=0 bubble after a cold query is not consumed as a new response."""
    env = uca_tlbfa_dtlb_store_env
    await env.reset()

    handle = env.issue_read(0, minimal_read_request(0x2345))
    await env.accept(handle, timeout_cycles=1)
    response = await env.receive(handle, timeout_cycles=1)
    _assert_response(env, "M-COLD-BUBBLE", expected_cold_read(), response)

    bubble = await env.tick()
    sample_cold_bubble()
    assert bubble.req_valid == (False, False)
    assert all(not rsp.valid for rsp in bubble.responses)

    after = env.issue_read(0, minimal_read_request(0x3456))
    await env.accept(after, timeout_cycles=1)
    after_resp = await env.receive(after, timeout_cycles=1)
    _assert_response(env, "M-COLD-BUBBLE", expected_cold_read(), after_resp)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 2


@pytest.mark.asyncio
@pytest.mark.api
@pytest.mark.scenario("S-SECTOR-8SUB")
async def test_sector_written_entry_rotates_eight_subpages(uca_tlbfa_dtlb_store_env):
    """Write one 4 KiB leaf entry, then query all eight subpages on both ports."""
    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)

    write = env.issue_write(minimal_sector_write_entry(way=0))
    assert write.state == "issued" and not write.accepted
    await env.accept(write, timeout_cycles=1)
    assert write.state == "accepted"

    results = []
    for port in (0, 1):
        for subpage in range(8):
            vpn = 0x12340 + subpage
            handle = env.issue_read(port, minimal_read_request(vpn))
            await env.accept(handle, timeout_cycles=1)
            response = await env.receive(handle, timeout_cycles=1)
            expected = expected_sector_leaf_read(vpn)
            point_id = "M-SECTOR-HIT" if expected["hit"] else "M-SECTOR-MISS"
            sample_sector(
                subpage,
                response.hit,
                port,
                "single",
                response.ppn if response.hit else 0,
            )
            _assert_response(env, point_id, expected, response)
            _assert_response(env, "M-SECTOR-PPORTS", expected, response)
            results.append(
                (
                    port,
                    response.hit,
                    None if response.hit != 1 else response.ppn,
                )
            )

    expected_results = [
        (port, 1 if subpage == 2 else 0, 0x34565 if subpage == 2 else None)
        for port in (0, 1)
        for subpage in range(8)
    ]
    env.check("M-SECTOR-PPORTS", expected=expected_results, actual=results)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 17
    assert report.delivered == 16
