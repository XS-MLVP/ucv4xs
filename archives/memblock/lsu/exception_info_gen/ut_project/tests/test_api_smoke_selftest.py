"""Smoke self-checks for the four-event transaction API and validation.

Marked selftest/envcheck so results do not count as DUT functional coverage;
the S-ADMIT-PAYLOAD functional node belongs to the basic API test stage.
"""

from __future__ import annotations

import pytest

from ut_project.transactions import Csr, CycleInput, Request, RobPtr


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_validation_unknown_missing_ranges():
    """Explicit unknown/missing field and legal-range validation."""
    with pytest.raises(ValueError, match="unknown field"):
        RobPtr.from_mapping({"value": 1, "bogus": 2})
    with pytest.raises(ValueError, match="missing required field"):
        Request.from_mapping({"exceptionVec": 8})
    with pytest.raises(ValueError, match="missing required field"):
        Request(port=0, robIdx=RobPtr(), exceptionVec=8, vaddr=0, valid=1)
    with pytest.raises(ValueError, match="exceptionVec"):
        Request(
            port=0,
            robIdx=RobPtr(),
            exceptionVec=1 << 2,
            vaddr=0,
            vaNeedExt=0,
            isHyper=0,
            gpaddr=0,
            isForVSnonLeafPTE=0,
        )
    with pytest.raises(ValueError, match="constant"):
        Request(
            port=5,
            robIdx=RobPtr(),
            exceptionVec=1 << 7,
            vaddr=0,
            vaNeedExt=1,
            isHyper=0,
            gpaddr=1,
            isForVSnonLeafPTE=0,
        )
    with pytest.raises(ValueError, match="unsigned 64-bit"):
        Request(
            port=0,
            robIdx=RobPtr(),
            exceptionVec=8,
            vaddr=1 << 64,
            vaNeedExt=0,
            isHyper=0,
            gpaddr=0,
            isForVSnonLeafPTE=0,
        )
    with pytest.raises(ValueError, match="duplicate request port"):
        CycleInput(
            requests=(Request(port=0, valid=0), Request(port=0, valid=0))
        )


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_four_event_api_smoke(env):
    """Exercise issue_request -> wait_accepted -> wait_response -> finish."""
    await env.reset()
    csr = Csr()
    request = Request(
        port=0,
        robIdx=RobPtr(flag=0, value=10, isFormer=0),
        exceptionVec=1 << 3,
        vaddr=0x1122334455667788,
        vaNeedExt=0,
        isHyper=0,
        gpaddr=0x8877665544332211,
        isForVSnonLeafPTE=1,
    )
    handle = env.issue_request(request, csr=csr)
    assert handle.request is request
    assert handle.port == 0
    acceptance = await env.wait_accepted(handle)
    assert acceptance.accepted is True
    assert acceptance.reason == "sampled_admitted"
    assert acceptance.accepted_cycle == acceptance.edge_cycle
    response = await env.wait_response(handle, observe_cycles=1)
    expected_tuple = (0x1122334455667788, 0x8877665544332211, 1)
    assert response.actual.as_tuple() == expected_tuple
    assert response.expected is not None
    assert response.expected.as_tuple() == expected_tuple
    assert response.sampled_widths == {
        "vaddr": 64,
        "gpaddr": 64,
        "isForVSnonLeafPTE": 1,
    }
    assert response.spec_widths == {
        "vaddr": 64,
        "gpaddr": 64,
        "isForVSnonLeafPTE": 1,
    }
    assert response.response_cycle == acceptance.accepted_cycle + 2
    assert response.latency_cycles == 2
    assert response.observed_stable is True
    assert len(response.observed) == 1
    assert response.observed[0].as_tuple() == expected_tuple
    status = await env.finish()
    assert status["completed"] is True
    assert status["outstanding"] == 0
    assert status["issued"] == 1
    assert status["accepted"] == 1
    assert status["responded"] == 1
