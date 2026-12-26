"""Environment self-checks for the Bitmap ToffeeUT testbench.

These checks validate only the binding, driver, monitor and comparison chain.
They do not replace DUT functional scenarios and carry no functional coverage
credit.
"""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.bitmap.env.ucagent import (
    BitmapChecker,
    BitmapDriver,
    DriverClaimError,
    ExpectedResponse,
    ReqRequest,
    independent_fault_response,
    independent_pmp_addr,
    independent_q,
    minimal_legal_request,
)


BASE = 0x0000_1234_5678_9ABC


def independent_q(request: ReqRequest) -> int:
    if request.level == 0:
        if request.n:
            return (request.bmppn & ~0xF) | (request.vpn & 0xF)
        return request.bmppn
    low = {1: 9, 2: 18, 3: 27}[request.level]
    mask = (1 << low) - 1
    return (request.bmppn & ~mask) | (request.vpn & mask)


def independent_pmp_addr(base: int, q: int) -> int:
    return (((base & ((1 << 42) - 1)) << 6) + ((q >> 6) << 3)) & ((1 << 48) - 1)


def response_events(cycles):
    return [cycle["response"] for cycle in cycles if cycle["response"] is not None]


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_port_widths(uca_bitmap_env):
    env = uca_bitmap_env
    env.check_port_widths()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_controlled_width_and_high_bit_comparison():
    checker = BitmapChecker()
    full = {
        "refill_data": (1 << 63) | 0x55,
        "wakeup_tag": (1 << 37) | 0x1,
        "resp_id": 7,
    }
    checker.compare(full, dict(full))
    with pytest.raises(ScoreboardMismatch, match="refill_data"):
        checker.compare(full, {**full, "refill_data": full["refill_data"] ^ (1 << 63)})
    with pytest.raises(ScoreboardMismatch, match="wakeup_tag"):
        checker.compare(full, {**full, "wakeup_tag": full["wakeup_tag"] ^ (1 << 37)})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_comparison_chain_pairs():
    checker = BitmapChecker()
    first = {"id": 1, "cf": 0, "cfs": 0x00}
    second = {"id": 2, "cf": 1, "cfs": 0xFF}
    expected = [first, second]

    checker.compare(expected, [dict(first), dict(second)])
    with pytest.raises(ScoreboardMismatch):
        checker.compare(expected, [dict(second), dict(first)])
    with pytest.raises(ScoreboardMismatch):
        checker.compare(expected, [dict(first), dict(first)])
    with pytest.raises(ScoreboardMismatch):
        checker.compare(expected, [dict(first)])
    with pytest.raises(ScoreboardMismatch):
        checker.compare(expected, [dict(first), {**second, "cf": 0}])
    with pytest.raises(ScoreboardMismatch):
        checker.compare(expected, [dict(first), {**second, "cfs": 0xFE}])

    with_gaps_a = [
        {"response": None},
        {"response": dict(first)},
        {"response": None},
        {"response": dict(second)},
    ]
    with_gaps_b = [
        {"response": dict(first)},
        {"response": dict(second)},
    ]
    checker.compare(expected, response_events(with_gaps_a))
    checker.compare(expected, response_events(with_gaps_b))
    swapped = [
        {"response": dict(second)},
        {"response": None},
        {"response": dict(first)},
    ]
    with pytest.raises(ScoreboardMismatch):
        checker.compare(expected, response_events(swapped))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_driver_claim_and_boundaries(uca_bitmap_env):
    env = uca_bitmap_env
    second = BitmapDriver(env.inputs)
    with pytest.raises(DriverClaimError):
        second.claim()
    with pytest.raises(KeyError):
        env.driver.set_fields("req", not_a_field=1)
    with pytest.raises(ValueError):
        env.driver.set_fields("req", id=8)
    with pytest.raises(ValueError):
        env.set_mem_masks(0x100)
    with pytest.raises(ValueError):
        ReqRequest(id=0, bmppn=0, vpn=0, level=4)
    with pytest.raises(ValueError):
        env.set_cache_resp(order=0x100)
    with pytest.raises(ValueError):
        env.set_cache_resp(cfs=0x100)
    with pytest.raises(ValueError):
        env.set_pmp(ld=2)
    with pytest.raises(ValueError):
        env.set_mem_resp(resp_id=16)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_api_validation():
    request = minimal_legal_request(id=3, bmppn=0x12, vpn=0x34)
    assert request.level == 0
    parsed = ReqRequest.from_mapping({"id": 3, "bmppn": 0x12, "vpn": 0x34})
    assert parsed == request
    with pytest.raises(KeyError):
        ReqRequest.from_mapping({"id": 3, "bmppn": 0, "vpn": 0, "unknown": 1})
    with pytest.raises(ValueError):
        ReqRequest.from_mapping({"id": 3, "bmppn": 0})
    with pytest.raises(ValueError):
        ReqRequest.from_mapping(
            {"id": 3, "bmppn": 0, "vpn": 0, "level": 0}, require_all=True
        )
    with pytest.raises(ValueError):
        ReqRequest(id=8, bmppn=0, vpn=0)
    with pytest.raises(TypeError):
        ReqRequest(id=True, bmppn=0, vpn=0)

    expected = independent_fault_response(request)
    assert expected.as_fields() == {"id": 3, "cf": 1, "cfs": 0xFF}
    assert expected.widths() == {"id": 3, "cf": 1, "cfs": 8}
    with pytest.raises(ValueError):
        ExpectedResponse(id=0, cf=2, cfs=0)
    with pytest.raises(ValueError):
        ExpectedResponse(id=8, cf=0, cfs=0)
    with pytest.raises(KeyError):
        ExpectedResponse.from_mapping({"id": 0, "cf": 0, "cfs": 0, "extra": 1})
    with pytest.raises(ValueError):
        ExpectedResponse.from_mapping({"id": 0, "cf": 0})


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_fault_flow(uca_bitmap_env):
    env = uca_bitmap_env
    await env.reset()
    env.set_base(BASE)
    env.set_mem_masks(0)
    env.set_wakeup_ready(1)
    request = minimal_legal_request(
        id=6,
        bmppn=0x12345,
        vpn=0xABC,
        level=0,
        way_info=3,
        hptw_bypassed=1,
        s2xlate=1,
    )
    offer = env.send_request(request)
    assert offer.accepted is False
    accepted = await env.wait_accepted(offer)
    assert accepted.accepted is True
    env.compare({"req_ready": 1}, {"req_ready": accepted.pre.req_ready})
    q = independent_q(request)
    env.compare(
        {"pmp_addr": independent_pmp_addr(BASE, q)},
        {"pmp_addr": accepted.post.pmp_addr},
    )
    env.set_pmp(ld=1, mmio=0)
    await env.step()
    env.set_pmp(ld=0, mmio=0)
    response = await env.receive_response()
    env.check_response("M-PMP-LD", independent_fault_response(request), response)
    report = await env.finish()
    assert report.accepted == 1
    assert report.completed == 1
    assert report.idle is True


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_pmp_fault_transaction(uca_bitmap_env):
    env = uca_bitmap_env
    await env.reset()
    env.set_base(BASE)
    env.set_mem_masks(0)
    env.set_resp_ready(0)
    env.set_wakeup_ready(1)

    request = ReqRequest(
        id=5,
        bmppn=0x0000_12345,
        vpn=0x2ABCD,
        level=0,
        way_info=0x9,
        hptw_bypassed=1,
        s2xlate=1,
        n=0,
    )
    accepted = await env.offer_request(request)
    env.compare({"req_ready": 1}, {"req_ready": accepted.pre.req_ready})

    q = independent_q(request)
    env.compare(
        {"pmp_addr": independent_pmp_addr(BASE, q)},
        {"pmp_addr": accepted.post.pmp_addr},
    )

    env.set_pmp(ld=1, mmio=0)
    fault = await env.step()
    env.set_pmp(ld=0, mmio=0)
    env.compare({"resp_valid": 1}, {"resp_valid": fault.post.resp_valid})
    env.compare({"id": request.id, "cf": 1, "cfs": 0xFF}, fault.post.response_fields())
    env.compare({"wakeup_valid": 0}, {"wakeup_valid": fault.post.wakeup_valid})
    env.compare(
        {"refill_valid": 1, "tag": q, "data": 0},
        {
            "refill_valid": fault.post.refill_valid,
            "tag": fault.post.refill_tag,
            "data": fault.post.refill_data,
        },
    )

    good = fault.post.response_fields()
    for field, wrong in (
        ("id", (request.id + 1) & 7),
        ("cf", 0),
        ("cfs", 0xFE),
    ):
        bad = {**good, field: wrong}
        with pytest.raises(ScoreboardMismatch, match=field):
            env.compare(good, bad)

    env.set_resp_ready(1)
    consumed = await env.step()
    env.set_resp_ready(0)
    env.compare({"resp_valid": 1}, {"resp_valid": consumed.pre.resp_valid})
    env.compare({"resp_valid": 0}, {"resp_valid": consumed.post.resp_valid})
