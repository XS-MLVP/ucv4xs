"""Basic real-DUT transaction API test for VecExcpDataMergeModule."""

import pytest

from suites.backend.vec_region.testbenches.exception_merge.transactions import ExceptionTxn, make_regmaps, make_vprf


@pytest.mark.api
@pytest.mark.scenario("S-PARTIAL-ELEMENT")
async def test_basic_partial_element_transaction(exception_merge_env):
    """Run one legal partial element load through the public API and checker."""
    env = exception_merge_env
    txn = ExceptionTxn.from_mapping(
        {
            "vstart": 3,
            "vsew": 1,
            "veew": 1,
            "vlmul": 2,
            "nf": 0,
            "is_stride": False,
            "is_indexed": False,
            "is_whole": False,
            "is_vlm": False,
        }
    )
    regmaps = make_regmaps()
    vprf = make_vprf()

    async with env:
        reset_result = await env.reset()
        assert reset_result["quiet"]
        result = await env.transact(txn, regmaps, vprf)

    assert result.observed.offered
    assert result.observed.accepted
    assert result.observed.completed
    env.finish_transaction(result, "M-ARCH-ELEMENT")
    env.sample_coverage(txn, result, partial_scope="element_boundary")
