"""Exercise the native RXRSP transaction API with fixed leaf bit patterns.

The I2 and H1-H3 vectors come from docs/spec/verification/rxrsp.md.
They characterize the leaf. CHI admission and full transaction identity
ownership remain OPEN in docs/spec/design/rxrsp.md.
"""

import asyncio
from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.rxrsp.transactions import RxrspRequest


_A = RxrspRequest(
    valid=1, src_id=0x415, txn_id=0x9C3, opcode=0x10,
    resp_err=1, resp=4, db_id=0xA69, pcrd_type=8, trace_tag=0,
)
_B = RxrspRequest(
    valid=1, src_id=0x26A, txn_id=0x16E, opcode=0x0F,
    resp_err=2, resp=1, db_id=0x356, pcrd_type=7, trace_tag=1,
)
_A_INVALID = replace(_A, valid=0)
_B_INVALID = replace(_B, valid=0)


async def _check_history(env, rxrsp_model, requests):
    obligations = tuple(rxrsp_model.plan(request) for request in requests)
    assert all(item.expected is not None for item in obligations), (
        "each request must have a fixed response before the first submission"
    )

    responses = {}
    # Wall-clock guard for a stalled transaction. The environment owns evaluation.
    async with asyncio.timeout(5):
        for item in obligations:
            response = await env.transact(item.drive.request, expected=item.expected)
            rxrsp_model.check(item, response)
            if item.repeat_of is not None:
                assert response == responses[item.repeat_of]
            responses[item.drive.position] = response

    ledger = env.finish()
    submitted = len(obligations)
    assert ledger.planned == ledger.driven == ledger.observed == ledger.settled == submitted + 1
    assert ledger.sampled == ledger.response_checks == submitted
    assert ledger.response_failures == 0
    rxrsp_model.finish(obligations, observed_positions=tuple(responses))
    return tuple(responses.values())


@pytest.mark.api
@pytest.mark.scenario("RXRSP-S-TXNID-VIEW")
async def test_txnid_high_bit_preserves_the_visible_response(rxrsp_env, rxrsp_rxrsp_model):
    """I2 changes only TxnID bit 8 and settles both complete requests."""
    base = replace(_A, txn_id=0x05A)
    high_bit = replace(base, txn_id=0x15A)

    first, second = await _check_history(rxrsp_env, rxrsp_rxrsp_model, (base, high_bit))

    assert first == second


@pytest.mark.api
@pytest.mark.scenario("RXRSP-S-VALID-LEVEL")
@pytest.mark.parametrize(
    "requests",
    [
        pytest.param((_A_INVALID, _A, _A_INVALID), id="H1-valid-transitions"),
        pytest.param(
            (_A_INVALID, _A_INVALID, _B_INVALID, _A_INVALID),
            id="H2-valid-low",
        ),
        pytest.param((_A, _A, _B, _A), id="H3-valid-high"),
    ],
)
async def test_first_stable_response_for_fixed_history(rxrsp_env, rxrsp_rxrsp_model, requests):
    """Compare all fields at each position, including repeated and invalid inputs."""
    await _check_history(rxrsp_env, rxrsp_rxrsp_model, requests)
