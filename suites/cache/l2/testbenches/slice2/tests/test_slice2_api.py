"""Real-DUT smoke tests for the public slice2 transaction API."""

import asyncio

import pytest

from suites.cache.l2.testbenches.slice2.transactions import BORE_RESPONSE_SPEC_WIDTHS, BoreRequest


def _minimum_bore_request(array: int) -> BoreRequest:
    """Build the minimum inferred legal write transaction from the contract."""
    return BoreRequest(
        array=array,
        writeen=1,
        be=0xFF,
        addr=0x12,
        indata=0x5A5A_5A5A,
        expected_ack=1,
        expected_outdata=None,
    )


@pytest.mark.asyncio
@pytest.mark.api
@pytest.mark.scenario("SC-MBIST-DIR-DATA")
async def test_api_send_bore_minimum_directory_transaction(slice2_env, ut_check):
    """Accept one Directory transaction, compare its first ack, then settle."""
    request = _minimum_bore_request(0x35)
    async with asyncio.timeout(30):
        await slice2_env.reset(cycles=2)
        response = await slice2_env.send_bore(request)
        status = await slice2_env.finish(timeout_cycles=16, observe_cycles=2)

    assert response.ack == 1
    assert dict(response.sampled_widths) == dict(BORE_RESPONSE_SPEC_WIDTHS)
    ut_check("M-MBIST-DIR-ACK", expected=1, actual=response.ack)
    assert status.bore.checked == 1
    assert status.bore.passed == 1
    assert status.a_to_d.checked == 0


@pytest.mark.asyncio
@pytest.mark.api
@pytest.mark.scenario("SC-MBIST-DIR-DATA")
async def test_api_submit_bore_transfer_is_awaited_and_settled(slice2_env, ut_check):
    """The submit API exposes an awaitable transfer whose response is checked."""
    request = _minimum_bore_request(0x3E)
    async with asyncio.timeout(30):
        await slice2_env.reset(cycles=2)
        transfer = slice2_env.submit_bore(request)
        response = await transfer
        status = await slice2_env.finish(timeout_cycles=16, observe_cycles=2)

    assert response.ack == 1
    assert dict(response.sampled_widths) == dict(BORE_RESPONSE_SPEC_WIDTHS)
    ut_check("M-MBIST-DIR-ACK", expected=1, actual=response.ack)
    assert status.bore.checked == 1
    assert status.bore.passed == 1
    assert status.a_to_d.checked == 0
