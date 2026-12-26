"""Basic API functional test: one real DUT transaction for S-ADMIT-PAYLOAD.

Scenario: S-ADMIT-PAYLOAD (docs/spec/verification/ExceptionInfoGen.md section 6.1).
Primary matrix cell: M-ADMIT-PAYLOAD-PASS.
Completion obligations referenced by the scenario handoff:
M-ADMIT-LATENCY-FIXED and M-ADMIT-NO-SIDE-EFFECT.
Basis: inferred (no independent ExceptionInfoGen behavior contract was provided
at task start; documents={}).  Expected values are hand-calculated from the
documented pass-through/address-extension rules, not read from DUT state.
"""

from __future__ import annotations

import pytest

from ut_project.transactions import Csr, Request, RobPtr


@pytest.mark.api
@pytest.mark.scenario("S-ADMIT-PAYLOAD")
@pytest.mark.asyncio
async def test_basic_api(env, ut_check):
    """Drive one legal request and check acceptance, first response, completion."""
    await env.reset()

    # All-zero CSR is a legal encoding; vaNeedExt=0 makes vaddr a full 64-bit
    # pass-through so the hand-calculated expected output is unambiguous.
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
    expected_tuple = (0x1122334455667788, 0x8877665544332211, 1)

    # Events 1 and 2: issue the validated request and observe acceptance at T1.
    handle = env.issue_request(request, csr=csr)
    acceptance = await env.wait_accepted(handle)
    assert acceptance.accepted is True
    assert acceptance.reason == "sampled_admitted"
    assert acceptance.accepted_cycle == acceptance.edge_cycle

    # Latency obligation: T2 is one idle edge after acceptance and must not yet
    # expose the request payload (the pipeline output arrives at T3).
    t2 = await env.idle(1)
    assert t2.as_tuple() == (0, 0, 0)
    ut_check(
        "M-ADMIT-LATENCY-FIXED",
        expected={"early_response": False, "t2_output": (0, 0, 0)},
        actual={
            "early_response": t2.as_tuple() == expected_tuple,
            "t2_output": t2.as_tuple(),
        },
    )

    # Event 3: first contract response at T3 (accepted edge + 2).  wait_response
    # compares the sampled output against the independent model on the response
    # edge and checks the following observe cycles for stability.
    response = await env.wait_response(handle, observe_cycles=2)
    assert response.response_cycle == acceptance.accepted_cycle + 2
    assert response.latency_cycles == 2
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
    ut_check(
        "M-ADMIT-PAYLOAD-PASS",
        expected=expected_tuple,
        actual=response.actual.as_tuple(),
    )
    # No side effects / hold obligation: after the response edge the exported
    # fields stay at the selected payload across the bounded observation window.
    assert response.observed_stable is True
    assert all(snap.as_tuple() == expected_tuple for snap in response.observed)
    ut_check(
        "M-ADMIT-NO-SIDE-EFFECT",
        expected=[expected_tuple] * len(response.observed),
        actual=[snap.as_tuple() for snap in response.observed],
    )

    # Event 4: bounded completion with no outstanding requests/responses.
    status = await env.finish()
    assert status["completed"] is True
    assert status["outstanding"] == 0
    assert status["issued"] == 1
    assert status["accepted"] == 1
    assert status["rejected"] == 0
    assert status["responded"] == 1
    assert status["compared"] >= 1
