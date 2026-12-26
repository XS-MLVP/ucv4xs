"""Basic functional transactions on the real PtwCache DUT through the public API."""

import pytest

from suites.memblock.mmu.testbenches.ptwcache.coverage import sample_flow_order
from suites.memblock.mmu.testbenches.ptwcache.transactions import AcceptedRequest, Request, RequestHandle


def _miss_expected(request):
    return {
        "vpn": request.vpn,
        "s2xlate": request.s2xlate,
        "source": request.source,
        "is_first": int(request.is_first),
        "isHptwReq": int(request.is_hptw_req),
        "toHptw_id": request.hptw_id,
        "hit": 0,
        "prefetch": 0,
        "bypassed": 0,
        "toFsm_l1Hit": 0,
        "toFsm_l2Hit": 0,
        "toFsm_l3Hit": 0,
        "toFsm_stage1Hit": 0,
        "toFsm_bitmapCheck_jmp_bitmap_check": 0,
        "toHptw_bypassed": 0,
    }


def _miss_actual(response):
    return {
        "vpn": response.vpn,
        "s2xlate": response.s2xlate,
        "source": response.source,
        "is_first": response.is_first,
        "isHptwReq": response.isHptwReq,
        "toHptw_id": response.toHptw_id,
        "hit": response.hit,
        "prefetch": response.prefetch,
        "bypassed": response.bypassed,
        "toFsm_l1Hit": response.toFsm_l1Hit,
        "toFsm_l2Hit": response.toFsm_l2Hit,
        "toFsm_l3Hit": response.toFsm_l3Hit,
        "toFsm_stage1Hit": response.toFsm_stage1Hit,
        "toFsm_bitmapCheck_jmp_bitmap_check": response.toFsm_bitmapCheck_jmp_bitmap_check,
        "toHptw_bypassed": response.toHptw_bypassed,
    }


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-MISS")
async def test_api_basic_miss_transaction(uca_ptwcache_env, ut_check):
    """Run one legal miss request through issue, accept, first response and finish."""
    env = uca_ptwcache_env
    await env.reset()
    request = Request(
        vpn=0x12_3456_789A,
        s2xlate=2,
        source=2,
        is_first=True,
        is_hptw_req=False,
        hptw_id=5,
    )
    handle = await env.issue_request(request)
    assert isinstance(handle, RequestHandle)
    assert env.issued_count == 1
    assert env.outstanding_count == 0

    accepted = await env.wait_accepted(handle, timeout_cycles=10)
    assert isinstance(accepted, AcceptedRequest)
    assert accepted.uid == handle.uid
    assert accepted.request == request
    assert env.outstanding_count == 1
    assert env.completed_count == 0

    response = await env.wait_response(handle, timeout_cycles=20)
    ut_check(
        "M-ROUTE-MISS",
        expected=_miss_expected(request),
        actual=_miss_actual(response),
    )
    assert env.outstanding_count == 0
    assert env.completed_count == 1

    status = await env.finish(timeout_cycles=5, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0}


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario("S-ORDER-BASIC")
async def test_api_basic_ordered_two_requests(uca_ptwcache_env, ut_check):
    """Accept two distinct requests and compare both miss responses in order."""
    env = uca_ptwcache_env
    await env.reset()
    requests = [
        Request(
            vpn=0x111,
            s2xlate=0,
            source=1,
            is_first=False,
            is_hptw_req=False,
            hptw_id=3,
        ),
        Request(
            vpn=0x222,
            s2xlate=1,
            source=2,
            is_first=True,
            is_hptw_req=False,
            hptw_id=6,
        ),
    ]
    handles = []
    for request in requests:
        handle = await env.issue_request(request)
        handles.append(handle)
    accepted = [
        await env.wait_accepted(handle, timeout_cycles=20) for handle in handles
    ]
    assert [item.request for item in accepted] == requests
    assert env.outstanding_count == 2

    responses = [
        await env.wait_response(handle, timeout_cycles=20) for handle in handles
    ]
    expected = [
        (
            request.vpn,
            request.s2xlate,
            request.source,
            int(request.is_first),
            request.hptw_id,
            0,
        )
        for request in requests
    ]
    actual = [
        (
            response.vpn,
            response.s2xlate,
            response.source,
            response.is_first,
            response.toHptw_id,
            response.hit,
        )
        for response in responses
    ]
    ut_check("M-ORDER-SEQ", expected=expected, actual=actual)
    assert env.outstanding_count == 0
    assert env.completed_count == 2

    status = await env.finish(timeout_cycles=5, observe_cycles=2)
    assert status == {"accepted": 2, "completed": 2, "outstanding": 0}
    sample_flow_order(
        q_latency=-1,
        accepted_sequence=2 if len(actual) == 2 else -1,
        r_hold_valid=-1,
        r_hold_identity=-1,
        full_window_block=-1,
        same_cycle_swap=-1,
        drain_no_loss=1 if status["completed"] == 2 else -1,
    )
