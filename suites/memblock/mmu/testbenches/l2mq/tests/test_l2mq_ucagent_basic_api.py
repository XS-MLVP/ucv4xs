"""Basic transaction API functional test on the real compiled DUT."""

import pytest

from suites.memblock.mmu.testbenches.l2mq.env.ucagent import Request, SPEC_PORT_WIDTHS


@pytest.mark.api
@pytest.mark.scenario("DATA-FIELDS")
@pytest.mark.asyncio
async def test_basic_transaction_real_dut(uca_l2mq_env):
    """Send one request, read the contract's first response, compare, finish.

    Expected results come only from the independent ``ReferenceQueue`` fed by
    port acceptance events and the confirmed component_spec P-FIFO contract
    (not from DUT internals). The pre-edge ready/valid/head snapshot is
    compared at the sampling point of every cycle through ``ut_check`` for the
    DATA-FIELDS matrix cells. The empty queue must not bypass combinationally,
    so the first valid head appears only on the edge after acceptance. The
    case ends only after the accepted entry is delivered, the reference queue
    is empty, and additional observe cycles show no residual entry.
    """
    env = uca_l2mq_env
    await env.reset(hold_cycles=2)
    env.check_widths()
    env.check_spec_widths()

    req = Request(vpn=0x12345, s2xlate=1, source=2, is_llptw=1)

    # Empty queue pre-edge: ready=1, valid=0, no head (no combinational bypass).
    accepted = await env.offer(req, out_ready=0, check_id="M-DATA-READY-VALID")
    assert accepted.accepted is True
    assert accepted.delivered is False
    assert accepted.accepted_request.vpn == req.vpn
    assert len(env.model) == 1

    # Next rising edge: the first response must be the accepted head with the
    # contract's zeroed HPTW fields, checked against the independent FIFO.
    response = await env.receive(check_id="M-DATA-HEAD-FIELDS")
    assert response.delivered is True
    assert response.delivered_request.vpn == req.vpn
    assert response.delivered_request.s2xlate == req.s2xlate
    assert response.delivered_request.source == req.source
    assert response.delivered_request.is_llptw == req.is_llptw
    assert response.expected_state == (
        1,
        1,
        (req.vpn, req.s2xlate, req.source, 0, req.is_llptw, 0),
    )
    assert response.sample_widths == SPEC_PORT_WIDTHS
    assert response.sample_widths == env.expected_widths()

    # Bounded completion: accepted item delivered and no residual entry.
    await env.finish(timeout_cycles=8, observe_cycles=2)
    assert len(env.model) == 0
