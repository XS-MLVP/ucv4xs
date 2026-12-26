"""Interface-contract checks for the public PtwCache transaction API."""

import pytest

from suites.memblock.mmu.testbenches.ptwcache.transactions import (
    AcceptedRequest,
    Request,
    RequestHandle,
    Response,
    Wakeup,
)


def _valid_request_mapping():
    return {
        "vpn": 0x123,
        "s2xlate": 1,
        "source": 2,
        "is_first": True,
        "is_hptw_req": False,
        "hptw_id": 3,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_field_validation():
    request = Request.from_mapping(_valid_request_mapping())
    assert request.vpn == 0x123
    assert request.hptw_id == 3

    extra = _valid_request_mapping()
    extra["unknown_field"] = 1
    with pytest.raises(ValueError, match="unknown"):
        Request.from_mapping(extra)

    with pytest.raises(ValueError, match="missing"):
        Request.from_mapping({"vpn": 1})

    with pytest.raises(ValueError, match="vpn out of range"):
        Request(vpn=1 << 38)
    with pytest.raises(ValueError, match="s2xlate out of range"):
        Request(vpn=0, s2xlate=4)
    with pytest.raises(ValueError, match="is_first must be bool"):
        Request(vpn=0, is_first=1)

    wakeup = {
        "set_index": 1,
        "tag": 2,
        "way_info": 3,
        "pte_index": 4,
        "check_success": True,
        "s2xlate": 0,
    }
    assert Wakeup.from_mapping(wakeup).set_index == 1
    wakeup["extra"] = 0
    with pytest.raises(ValueError, match="unknown"):
        Wakeup.from_mapping(wakeup)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_response_records_sampled_widths(uca_ptwcache_env):
    env = uca_ptwcache_env
    await env.reset()
    snapshot = env.outputs["resp"].sample()
    response = Response.from_snapshot(snapshot)
    assert response.sampled_width("io_resp_bits_req_info_vpn") == 38
    assert response.sampled_width("io_resp_bits_toHptw_ppn") == 36
    assert response.sampled_width("io_resp_bits_toHptw_resp_entry_ppn") == 38
    for name in snapshot.keys():
        assert response.sampled_width(name) == env.port_widths[name]


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_public_transaction_phases(uca_ptwcache_env):
    env = uca_ptwcache_env
    await env.reset()
    request = Request(
        vpn=0x2A5A5,
        s2xlate=1,
        source=2,
        is_first=True,
        is_hptw_req=False,
        hptw_id=0,
    )
    handle = await env.issue_request(request)
    assert isinstance(handle, RequestHandle)
    assert env.accepted_requests == ()
    assert env.outstanding_count == 0

    accepted = await env.wait_accepted(handle, timeout_cycles=10)
    assert isinstance(accepted, AcceptedRequest)
    assert accepted.uid == handle.uid
    assert env.outstanding_count == 1

    response = await env.wait_response(handle, timeout_cycles=20)
    assert response.vpn == request.vpn
    assert response.s2xlate == request.s2xlate
    assert response.source == request.source
    assert response.is_first == 1
    assert response.hit == 0
    assert env.outstanding_count == 0
    assert env.completed_count == 1

    status = await env.finish(timeout_cycles=5, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0}


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_finish_detects_unpaid_response(uca_ptwcache_env):
    env = uca_ptwcache_env
    await env.reset()
    handle = await env.issue_request(Request(vpn=0x11))
    await env.wait_accepted(handle, timeout_cycles=10)
    with pytest.raises(TimeoutError, match="without response"):
        await env.finish()
    await env.wait_response(handle, timeout_cycles=20)
    status = await env.finish(timeout_cycles=5, observe_cycles=1)
    assert status["completed"] == 1
