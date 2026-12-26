"""Basic transaction-API functional cases on the real TLB_3 DUT.

Each case drives real inputs through the public transaction API
(offer/accept/response/finish), compares the first response snapshot against
the independent direct-translation oracle in ``transactions.py`` and settles
every accepted obligation in a bounded idle observation window.
"""

import pytest
from toffee import Scoreboard

from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.checker import result_port_names
from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.transactions import (
    LANES,
    Config,
    Query,
    expected_direct_result,
)


def _check_spec_widths(lane, snapshot, expected):
    ports = result_port_names(lane)
    for field, spec_width in expected.spec_widths.items():
        port = ports[field]
        actual_width = snapshot.sampled_width(port)
        Scoreboard(f"API-SPEC-WIDTH-{field}").check(
            expected=spec_width, actual=actual_width
        )


def compare_direct_snapshot(ut_check, queries, snapshot, *, protect_mode=0):
    """Compare one direct-translation response cycle against the independent oracle."""
    by_lane = {query.lane: query for query in queries}
    for lane in LANES:
        query = by_lane.get(lane)
        expected = expected_direct_result(query, protect_mode=protect_mode)
        result = snapshot.result(lane)
        protect = snapshot.protect(lane)
        walk = snapshot.walk(lane)

        ut_check(
            "M-PIPE-LANE-VALID",
            expected={"lane": lane, "valid": expected.valid},
            actual={"lane": lane, "valid": result.valid},
        )
        ut_check(
            "M-PIPE-PROTECT-VALID",
            expected={"lane": lane, "valid": expected.protect_valid},
            actual={"lane": lane, "valid": protect.valid},
        )
        ut_check(
            "M-PIPE-PROTECT-MODE",
            expected={"lane": lane, "mode": expected.protect_mode},
            actual={"lane": lane, "mode": protect.mode},
        )
        Scoreboard("API-WALK-IDLE").check(
            expected={"lane": lane, "valid": expected.walk_valid},
            actual={"lane": lane, "valid": walk.valid},
        )
        if query is None:
            continue

        ut_check(
            "M-PIPE-LANE-ADDR",
            expected={"lane": lane, "paddr": expected.paddr},
            actual={"lane": lane, "paddr": result.paddr},
        )
        ut_check(
            "M-DATA-DIRECT-PADDR",
            expected={"lane": lane, "paddr": expected.paddr, "pbmt": expected.pbmt},
            actual={"lane": lane, "paddr": result.paddr, "pbmt": result.pbmt},
        )
        ut_check(
            "M-DATA-DIRECT-NOEXCP",
            expected={
                "lane": lane,
                "miss": expected.miss,
                "gpf_ld": expected.gpf_ld,
                "pf_ld": expected.pf_ld,
                "af_ld": expected.af_ld,
            },
            actual={
                "lane": lane,
                "miss": result.miss,
                "gpf_ld": result.gpf_ld,
                "pf_ld": result.pf_ld,
                "af_ld": result.af_ld,
            },
        )
        direct_observed = int(
            result.paddr == (query.vaddr & ((1 << 48) - 1))
            and result.pbmt == 0
            and result.miss == 0
        )
        ut_check(
            "M-DATA-DIRECT-ENABLE",
            expected={"lane": lane, "translation_enabled": 0},
            actual={"lane": lane, "translation_enabled": 1 - direct_observed},
        )
        _check_spec_widths(lane, snapshot, expected)

    if not queries:
        for lane in LANES:
            ut_check(
                "M-PIPE-EMPTY-PAYLOAD",
                expected={"lane": lane, "valid": 0, "protect_valid": 0},
                actual={
                    "lane": lane,
                    "valid": snapshot.result(lane).valid,
                    "protect_valid": snapshot.protect(lane).valid,
                },
            )


@pytest.mark.api
@pytest.mark.scenario("S-PIPE-SAMPLE")
@pytest.mark.scenario("S-DATA-DIRECT")
async def test_basic_api_single_query_roundtrip(uca_dtlb_prefetch_env, ut_check):
    """Walk one offered/accepted query to its first response and bounded finish."""
    env = uca_dtlb_prefetch_env
    await env.reset(Config())
    query = Query(lane=1, vaddr=0x0003_FFFF_FFFF_F123)
    offer = env.offer_query(query.lane, query.vaddr, query.from_hw_prefetch)
    assert env.agent.ledger["offered"] == [0, 1, 0]
    assert env.agent.ledger["accepted"] == [0, 0, 0]
    assert env.agent.pending_offers == (offer,)

    batch = await env.accept(offer)
    assert batch.accepted_cycle == env.edge_count
    assert env.agent.ledger["accepted"] == [0, 1, 0]
    assert env.agent.ledger["completed"] == [0, 0, 0]
    assert env.agent.outstanding == [0, 1, 0]

    responses = env.response(batch)
    assert len(responses) == 1
    record = responses[0]
    assert record.query == query
    assert record.lane == 1
    compare_direct_snapshot(ut_check, (query,), record.snapshot)
    assert env.agent.ledger["completed"] == [0, 1, 0]
    assert env.agent.outstanding == [0, 0, 0]
    assert env.response(batch) == responses

    await env.finish(observe_cycles=2)


@pytest.mark.api
@pytest.mark.scenario("S-PIPE-SAMPLE")
@pytest.mark.scenario("S-DATA-DIRECT")
async def test_basic_api_lane_valid_vectors_and_empty(uca_dtlb_prefetch_env, ut_check):
    """Cover all eight lane valid vectors, continuous beats and empty cycles."""
    env = uca_dtlb_prefetch_env
    await env.reset(Config())

    for mask in range(8):
        queries = tuple(
            Query(lane=lane, vaddr=0x0000_0000_0010_0000 + lane * 0x1000 + mask * 8)
            for lane in LANES
            if mask & (1 << lane)
        )
        snapshot = await env.step(queries=queries)
        compare_direct_snapshot(ut_check, queries, snapshot)

    sequence = (
        (
            Query(lane=0, vaddr=0x0000_0000_0000_1000),
            Query(lane=1, vaddr=0x0000_0000_0000_2004),
            Query(lane=2, vaddr=0x0000_0000_0000_3FFC),
        ),
        (
            Query(lane=0, vaddr=0x0000_0000_0000_4008),
            Query(lane=2, vaddr=0x0000_0000_0000_5ABC),
        ),
        (),
        (Query(lane=1, vaddr=0x0000_0000_0000_6DEF, from_hw_prefetch=1),),
    )
    for queries in sequence:
        snapshot = await env.step(queries=queries)
        compare_direct_snapshot(ut_check, queries, snapshot)

    await env.finish(observe_cycles=2)


@pytest.mark.api
@pytest.mark.scenario("S-PIPE-SAMPLE")
@pytest.mark.scenario("S-DATA-DIRECT")
@pytest.mark.parametrize(
    "cfg, protect_mode",
    [
        pytest.param(
            Config(io_csr_satp_mode=8, io_csr_priv_dmode=3),
            3,
            id="dmode3-satp8",
        ),
        pytest.param(
            Config(io_csr_satp_mode=7, io_csr_priv_dmode=0),
            0,
            id="satp7-dmode0",
        ),
        pytest.param(
            Config(
                io_csr_priv_virt=1,
                io_csr_vsatp_mode=0,
                io_csr_hgatp_mode=7,
                io_csr_priv_dmode=1,
            ),
            1,
            id="virt-vsatp0-hgatp7-dmode1",
        ),
    ],
)
async def test_basic_api_direct_translation_disabled(uca_dtlb_prefetch_env, ut_check, cfg, protect_mode):
    """Translation-disabled configurations return the direct low-48-bit address."""
    env = uca_dtlb_prefetch_env
    await env.reset(cfg)
    queries = (
        Query(lane=0, vaddr=0x0000_0000_0000_0000),
        Query(lane=1, vaddr=0x0003_FFFF_FFFF_FABC, from_hw_prefetch=1),
        Query(lane=2, vaddr=0x0000_0000_0000_0FFC),
    )
    snapshot = await env.step(queries=queries)
    compare_direct_snapshot(
        ut_check, queries, snapshot, protect_mode=protect_mode
    )
    await env.finish(observe_cycles=2)


@pytest.mark.api
@pytest.mark.scenario("S-PIPE-SAMPLE")
@pytest.mark.scenario("S-DATA-MISS")
async def test_basic_api_translation_miss_response(uca_dtlb_prefetch_env, ut_check):
    """Enabled translation on an empty table returns valid miss without success claim."""
    env = uca_dtlb_prefetch_env
    await env.reset(Config(io_csr_satp_mode=8, io_csr_priv_dmode=0))
    queries = (
        Query(lane=0, vaddr=0x0000_0000_0012_3000),
        Query(lane=2, vaddr=0x0000_0000_0045_6004),
    )
    snapshot = await env.step(queries=queries)
    by_lane = {query.lane: query for query in queries}
    for lane in LANES:
        query = by_lane.get(lane)
        result = snapshot.result(lane)
        protect = snapshot.protect(lane)
        expected_valid = 1 if query is not None else 0
        ut_check(
            "M-PIPE-LANE-VALID",
            expected={"lane": lane, "valid": expected_valid},
            actual={"lane": lane, "valid": result.valid},
        )
        ut_check(
            "M-PIPE-PROTECT-VALID",
            expected={"lane": lane, "valid": expected_valid},
            actual={"lane": lane, "valid": protect.valid},
        )
        ut_check(
            "M-PIPE-PROTECT-MODE",
            expected={"lane": lane, "mode": 0},
            actual={"lane": lane, "mode": protect.mode},
        )
        if query is not None:
            ut_check(
                "M-PIPE-VALID-MISS",
                expected={"lane": lane, "valid": 1, "miss": 1},
                actual={"lane": lane, "valid": result.valid, "miss": result.miss},
            )
            ut_check(
                "M-DATA-MISS-FLAG",
                expected={"lane": lane, "valid": 1, "miss": 1},
                actual={"lane": lane, "valid": result.valid, "miss": result.miss},
            )
    await env.finish(observe_cycles=2)
