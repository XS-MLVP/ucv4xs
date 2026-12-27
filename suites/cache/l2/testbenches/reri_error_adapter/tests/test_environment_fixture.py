"""Real-DUT environment fixture checks."""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.reri_error_adapter.transactions import TlExpectedResponse, TlRequest, TlTransactionPhase


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_fixture_observes_real_tl_cycle(reri_error_adapter_env):
    request = TlRequest(
        opcode=4,
        size=2,
        source=5,
        address=0,
        mask=0xFF,
        data=0,
        d_ready=1,
    )
    expected = TlExpectedResponse(
        opcode=1,
        size=2,
        source=5,
        data=0x86F,
    )

    observation = await reri_error_adapter_env.offer_tl(
        request,
        expected_response=expected,
        timeout_cycles=4,
    )

    assert observation.accepted
    assert observation.response_observed
    assert observation.completed
    assert observation.settled
    assert observation.phase is TlTransactionPhase.COMPLETED
    assert observation.response is not None
    assert observation.completed_response == observation.response
    assert observation.response.source == 5
    assert reri_error_adapter_env.status.offered == 1
    assert reri_error_adapter_env.status.accepted == 1
    assert reri_error_adapter_env.status.completed == 1
    assert reri_error_adapter_env.status.outstanding == 0
    assert reri_error_adapter_env.status.checked_responses == 1
    assert len(reri_error_adapter_env.reset_history) == 2
    assert len(reri_error_adapter_env.history) == 3
