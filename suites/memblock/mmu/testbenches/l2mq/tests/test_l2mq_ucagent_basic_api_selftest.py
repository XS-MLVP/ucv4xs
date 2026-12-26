"""Self-checks for the public transaction API and its input validation."""

import pytest

from suites.memblock.mmu.testbenches.l2mq.env.ucagent import Request, SPEC_PORT_WIDTHS


@pytest.mark.selftest
@pytest.mark.envcheck
def test_request_validation_ranges_unknown_and_missing_fields():
    """Request rejects out-of-range values, non-ints and bad mapping keys."""
    valid = Request(vpn=0, s2xlate=0, source=0, is_llptw=0)
    assert valid.as_tuple() == (0, 0, 0, 0)
    Request(vpn=(1 << 38) - 1, s2xlate=3, source=3, is_llptw=1)

    for kwargs in (
        {"vpn": -1},
        {"vpn": 1 << 38},
        {"s2xlate": 4},
        {"source": 4},
        {"is_llptw": 2},
    ):
        with pytest.raises(ValueError):
            Request(**{"vpn": 0, "s2xlate": 0, "source": 0, "is_llptw": 0, **kwargs})

    for kwargs in (
        {"vpn": True},
        {"s2xlate": 1.0},
        {"source": "0"},
        {"is_llptw": None},
    ):
        with pytest.raises(TypeError):
            Request(**{"vpn": 0, "s2xlate": 0, "source": 0, "is_llptw": 0, **kwargs})

    with pytest.raises(TypeError):
        Request(vpn=0, s2xlate=0, source=0, is_llptw=0, unknown_field=1)
    with pytest.raises(TypeError):
        Request(vpn=0, s2xlate=0, source=0)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_public_api_send_accept_response_finish_and_widths(uca_l2mq_env):
    """offer/receive/finish stay distinct and each response records sampled widths."""
    env = uca_l2mq_env
    req = Request(vpn=0x123, s2xlate=1, source=2, is_llptw=1)

    with pytest.raises(TypeError):
        await env.offer({"vpn": 0, "s2xlate": 0, "source": 0, "is_llptw": 0, "bad": 1})
    with pytest.raises(TypeError):
        await env.offer({"vpn": 0, "s2xlate": 0, "source": 0})
    with pytest.raises(ValueError):
        await env.offer(req, out_ready=2)
    with pytest.raises(KeyError):
        await env.cycle(in_valid=0, out_ready=0, flush={"unknown": 1})
    with pytest.raises(TypeError):
        await env.cycle(in_valid=0, out_ready=0, bogus_field=1)

    accepted = await env.offer(req, out_ready=0)
    assert accepted.accepted is True
    assert accepted.delivered is False
    assert accepted.accepted_request.vpn == req.vpn
    assert len(env.model) == 1

    with pytest.raises(AssertionError, match="outstanding"):
        await env.finish()

    response = await env.receive()
    assert response.delivered is True
    assert response.delivered_request.vpn == req.vpn
    assert response.sample_widths == SPEC_PORT_WIDTHS
    assert response.sample_widths == env.expected_widths()
    assert response.expected_state[2][0] == req.vpn

    await env.finish(observe_cycles=1)
    assert len(env.model) == 0
