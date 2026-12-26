"""Environment self-checks with known correct and single-error samples.

These tests validate the sampling/comparison chain itself.  They do not claim
DUT functional coverage or replace the later scenario tests.
"""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.ptwfilter_entry_prefetch.checker import compare_cycle_outputs, compare_port_widths
from suites.memblock.mmu.testbenches.ptwfilter_entry_prefetch.model import ExpectedCycle
from suites.memblock.mmu.testbenches.ptwfilter_entry_prefetch.env.ucagent.transactions import (
    Csr,
    CycleInputs,
    CycleOutputs,
    Response,
    TlbRequest,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_comparator_known_samples():
    """Accept the independently known hit sample and reject single deviations."""
    expected = ExpectedCycle(
        ptw_req_valid=1,
        ptw_req_vpn=0x12340,
        ptw_req_s2xlate=0,
        refill=1,
        getGpa=1,
        fromHwPrefetch=0,
        issue_slot=0,
        issue_vpn=0x12340,
        issue_s2xlate=0,
        matched_slots=(0,),
        allocations=(),
    )
    actual = CycleOutputs(
        ptw_req_valid=1,
        ptw_req_vpn=0x12340,
        ptw_req_s2xlate=0,
        refill=1,
        getGpa=1,
        fromHwPrefetch=0,
    )
    exp, act = compare_cycle_outputs(expected, actual)
    assert exp["io_ptw_req_0_bits_vpn"] == 0x12340
    assert act["io_getGpa"] == 1

    mutations = [
        (replace(actual, ptw_req_valid=0), "io_ptw_req_0_valid"),
        (replace(actual, ptw_req_vpn=0x12341), "io_ptw_req_0_bits_vpn"),
        (replace(actual, ptw_req_s2xlate=1), "io_ptw_req_0_bits_s2xlate"),
        (replace(actual, refill=0), "io_refill"),
        (replace(actual, getGpa=0), "io_getGpa"),
        (replace(actual, fromHwPrefetch=1), "io_fromHwPrefetch"),
    ]
    for wrong, field_name in mutations:
        with pytest.raises(ScoreboardMismatch) as excinfo:
            compare_cycle_outputs(expected, wrong)
        assert field_name in str(excinfo.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_comparator_unconstrained_fields_allowed():
    """Bits are don't-care when valid=0; miss attribute flags stay unobserved."""
    expected = ExpectedCycle(
        ptw_req_valid=0,
        ptw_req_vpn=None,
        ptw_req_s2xlate=None,
        refill=0,
        getGpa=None,
        fromHwPrefetch=None,
        issue_slot=None,
        issue_vpn=None,
        issue_s2xlate=None,
        matched_slots=(),
        allocations=(),
    )
    actual = CycleOutputs(
        ptw_req_valid=0,
        ptw_req_vpn=0x3FFFFFFFFFF,
        ptw_req_s2xlate=3,
        refill=0,
        getGpa=1,
        fromHwPrefetch=1,
    )
    compare_cycle_outputs(expected, actual)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_width_comparator():
    """Accept the specification width and report a single clipped output."""
    expected = {"io_ptw_req_0_bits_vpn": 38, "io_refill": 1}
    actual = {"io_ptw_req_0_bits_vpn": 38, "io_refill": 1}
    compare_port_widths(expected, actual)
    with pytest.raises(ScoreboardMismatch) as excinfo:
        compare_port_widths(
            expected, {"io_ptw_req_0_bits_vpn": 32, "io_refill": 1}
        )
    assert "io_ptw_req_0_bits_vpn" in str(excinfo.value)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_known_correct_transaction_and_derived_negatives(uca_ptwfilter_entry_prefetch_env):
    """Run one known transaction on the real DUT and mutate its snapshot."""
    env = uca_ptwfilter_entry_prefetch_env
    csr = Csr(satp_asid=3)
    request_a = TlbRequest(
        valid=1, vpn=0x12340, s2xlate=0, getGpa=1, fromHwPrefetch=0
    )
    response_a = Response(
        valid=1,
        s2xlate=0,
        s1_entry_tag=0x12340 >> 3,
        s1_entry_asid=3,
        s1_entry_level=0,
        s1_valididx=1 << 0,
    )

    await env.reset()
    env.check_widths()

    r_alloc = await env.step(CycleInputs(csr=csr, tlb_req_0=request_a))
    assert r_alloc.actual.ptw_req_valid == 0

    r_candidate = await env.step(CycleInputs(csr=csr))
    assert r_candidate.actual.ptw_req_valid == 1
    assert r_candidate.actual.ptw_req_vpn == 0x12340
    assert r_candidate.actual.ptw_req_s2xlate == 0

    r_issue = await env.step(CycleInputs(csr=csr, ready=1))
    assert r_issue.issue_fired
    assert r_issue.issued_key == (0x12340, 0)

    r_response = await env.step(CycleInputs(csr=csr, response=response_a))
    assert r_response.actual.ptw_req_valid == 0
    assert r_response.actual.refill == 1
    assert r_response.actual.getGpa == 1
    assert r_response.actual.fromHwPrefetch == 0

    r_realloc = await env.step(CycleInputs(csr=csr, tlb_req_0=request_a))
    assert r_realloc.actual.ptw_req_valid == 0
    r_reissue = await env.step(CycleInputs(csr=csr, ready=1))
    assert r_reissue.issue_fired
    assert r_reissue.issued_key == (0x12340, 0)

    with pytest.raises(ScoreboardMismatch) as excinfo:
        compare_cycle_outputs(
            r_candidate.expected,
            replace(r_candidate.actual, ptw_req_vpn=0x12341),
        )
    assert "io_ptw_req_0_bits_vpn" in str(excinfo.value)

    with pytest.raises(ScoreboardMismatch) as excinfo:
        compare_cycle_outputs(
            r_response.expected, replace(r_response.actual, refill=0)
        )
    assert "io_refill" in str(excinfo.value)

    with pytest.raises(ScoreboardMismatch) as excinfo:
        compare_cycle_outputs(
            r_response.expected, replace(r_response.actual, getGpa=0)
        )
    assert "io_getGpa" in str(excinfo.value)

    recorded = []
    env.coverage_sampler = recorded.append
    try:
        r_hook = await env.step(CycleInputs(csr=csr))
    finally:
        env.coverage_sampler = None
    assert recorded == [r_hook]
