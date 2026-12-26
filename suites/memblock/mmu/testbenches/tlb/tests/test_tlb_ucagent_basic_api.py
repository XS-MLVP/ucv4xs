"""Basic transaction API functional tests on the real TLB DUT.

Each case walks the full chain: offer a validated query, accept it on the
real rising edge, read the contract's first response (the t+1 result bus),
compare it against a specification-precision independent expectation, and
settle all obligations with a bounded finish.
"""

import pytest

from suites.memblock.mmu.testbenches.tlb.env.ucagent import (
    MINIMAL_LEGAL_CONFIG,
    TlbEnvError,
    minimal_legal_expectation,
    minimal_legal_query,
)


@pytest.mark.api
@pytest.mark.scenario("S-ENV-SAMPLE")
async def test_basic_api_minimal_legal_transaction(uca_tlb_env, ut_check):
    """One bare translation-disabled fetch completes the whole API chain."""
    env = uca_tlb_env
    await env.reset(config=MINIMAL_LEGAL_CONFIG)
    query = minimal_legal_query()
    expectation = minimal_legal_expectation(query)

    tx = env.submit_query({"vaddr": query.vaddr, "fullva": query.fullva})
    assert tx.state == "offered"
    assert tx.offered and not tx.accepted and tx.response is None
    offered_cycle = tx.offered_cycle

    record = await env.wait_response(tx)
    assert tx.accepted, "req_valid=1 with reset=0 must be accepted at the edge"
    assert tx.response is record
    assert tx.accepted_cycle == offered_cycle + 1
    assert tx.response_cycle == tx.accepted_cycle
    assert record.req_valid is True
    assert tx.state == "responded"

    actual = env.compare(expectation, record)
    ut_check("M-ENV-SINGLE", expected=expectation.values, actual=actual)
    assert tx.compared

    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True
    assert tx.finished and tx.state == "finished" and not tx.outstanding


@pytest.mark.api
@pytest.mark.scenario("S-PRE-MODE")
async def test_basic_api_bare_translation_disabled_boundaries(uca_tlb_env, ut_check):
    """Bare legal fetches across the 48-bit physical boundary match vaddr[47:0]."""
    env = uca_tlb_env
    await env.reset(config=MINIMAL_LEGAL_CONFIG)
    for vaddr in (
        0x0000_0000_0000,
        0x0000_0000_0FFF,
        0x0000_1234_5678,
        0x0000_8000_0000_0000,
        0x0000_FFFF_FFFF_FFFF,
    ):
        query = minimal_legal_query(vaddr)
        expectation = minimal_legal_expectation(query)
        tx = env.offer_query(query)
        record = await env.wait_response(tx)
        assert tx.accepted
        assert tx.accepted_cycle == tx.offered_cycle + 1
        assert tx.response_cycle == tx.accepted_cycle
        actual = env.compare(expectation, record)
        ut_check("M-PRE-NOTRANS", expected=expectation.values, actual=actual)
    await env.finish(timeout_cycles=0, observe_cycles=0)


@pytest.mark.api
@pytest.mark.scenario("S-ENV-SAMPLE")
async def test_basic_api_accepted_edge_and_bounded_finish(uca_tlb_env, ut_check):
    """Invalid cycles add no obligation; an accepted query settles via finish."""
    env = uca_tlb_env
    await env.reset(config=MINIMAL_LEGAL_CONFIG)
    idle = await env.idle_cycle()
    assert idle.req_valid is False
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True

    query = minimal_legal_query(0x0000_0000_2000)
    expectation = minimal_legal_expectation(query)
    tx = env.offer_query(query)
    with pytest.raises(TlbEnvError, match="not yet accepted"):
        await env.finish(timeout_cycles=0, observe_cycles=0)

    record = await env.wait_response(tx)
    assert tx.accepted
    assert tx.accepted_cycle == tx.offered_cycle + 1
    assert tx.response_cycle == tx.accepted_cycle
    actual = env.compare(expectation, record)
    ut_check("M-ENV-SINGLE", expected=expectation.values, actual=actual)
    await env.finish(timeout_cycles=0, observe_cycles=0)
    assert tx.finished
