"""Basic transaction-API functional cases on the real LLPTW DUT."""

import pytest

from suites.memblock.mmu.testbenches.llptw.env.ucagent import (
    SPEC_PORT_WIDTHS,
    EntryRequest,
    direct_pmp_addr,
    expected_direct_result,
    minimal_legal_request,
)

CFS_PRIMARY = (1, 0, 1, 0, 0, 0, 0, 0)
CFS_SECONDARY = (0, 1, 0, 1, 0, 0, 0, 0)


def _assert_result_contract(request, slot, response, *, pmp_fault=False):
    expected = expected_direct_result(request, slot, pmp_fault=pmp_fault)
    assert response["kind"] == "response"
    assert response["slot"] == slot
    assert response["expected"] == expected
    assert response["missing_bits"] == {}
    for name, value in expected.items():
        assert response["sampled_widths"][name] == SPEC_PORT_WIDTHS[name]
        assert response["snapshot"][name].as_int() == value


def _pmp_decisions(env):
    return [event.pmp_decision for event in env.history if event.pmp_decision is not None]


@pytest.mark.api
@pytest.mark.scenario("S-SLOT-ALLOC-OUT")
@pytest.mark.scenario("S-READ-DIRECT-AF")
async def test_api_direct_read_basic_transaction(uca_llptw_env, ut_check):
    env = uca_llptw_env
    await env.reset()
    request = minimal_legal_request(vpn=0x1A5, ppn=0x2000, cfs=CFS_PRIMARY)

    offer = env.offer_entry(request)
    assert offer["kind"] == "offer"
    assert offer["accepted"] is False
    cycle_before = env.cycle

    accepted = await env.wait_accepted(timeout_cycles=20)
    assert accepted["kind"] == "accepted"
    assert accepted["slot"] == 0
    assert accepted["edge"] == cycle_before + 1

    response = await env.wait_response(timeout_cycles=30)
    _assert_result_contract(request, 0, response)
    assert len(env.result_records) == 1

    decisions = _pmp_decisions(env)
    assert len(decisions) == 1
    assert decisions[0]["expected_addr"] == direct_pmp_addr(request)
    assert decisions[0]["observed_addr"] == direct_pmp_addr(request)
    assert decisions[0]["fault"] is False

    assert len(env.mem_req_records) == 1
    assert env.mem_req_records[0]["addr"] == direct_pmp_addr(request)
    assert env.mem_req_records[0]["id"] == 0
    ut_check(
        "M-READ-DIRECT-FAULT",
        expected={"af": 0, "mem_reads": 1},
        actual={
            "af": response["snapshot"]["io_out_bits_af"].as_int(),
            "mem_reads": len(env.mem_req_records),
        },
    )

    summary = await env.finish(timeout_cycles=20)
    assert summary["kind"] == "finished"
    assert summary["outstanding_slots"] == []
    assert summary["results"] == 1
    assert len(env.result_records) == 1
    assert env.coverage_errors == []


@pytest.mark.api
@pytest.mark.scenario("S-READ-DIRECT-AF")
@pytest.mark.parametrize(
    "policy,s2xlate",
    [((1, 0), 0), ((0, 1), 1)],
    ids=["ld-reject", "mmio-reject"],
)
async def test_api_direct_read_pmp_fault(uca_llptw_env, ut_check, policy, s2xlate):
    env = uca_llptw_env
    await env.reset()
    env.pmp0_policy = lambda addr, resp=policy: resp
    request = EntryRequest(
        vpn=0x1A0, s2xlate=s2xlate, source=0, ppn=0x2400, cfs=CFS_PRIMARY
    )

    accepted = await env.submit_entry(request, timeout_cycles=20)
    assert accepted["kind"] == "accepted"
    assert accepted["slot"] == 0

    response = await env.wait_response(timeout_cycles=30)
    _assert_result_contract(request, 0, response, pmp_fault=True)

    assert env.mem_req_records == []
    decisions = _pmp_decisions(env)
    assert len(decisions) == 1
    assert decisions[0]["fault"] is True
    assert decisions[0]["observed_addr"] == direct_pmp_addr(request)
    ut_check(
        "M-READ-DIRECT-FAULT",
        expected={"af": 1, "mem_reads": 0},
        actual={
            "af": response["snapshot"]["io_out_bits_af"].as_int(),
            "mem_reads": len(env.mem_req_records),
        },
    )

    summary = await env.finish(timeout_cycles=20)
    assert summary["outstanding_slots"] == []
    assert summary["results"] == 1
    assert len(env.result_records) == 1


@pytest.mark.api
@pytest.mark.scenario("S-SLOT-ALLOC-OUT")
async def test_api_result_backpressure_and_slot_order(uca_llptw_env, ut_check):
    env = uca_llptw_env
    await env.reset()
    env.out_ready = 0
    first = minimal_legal_request(vpn=0x1A5, ppn=0x2000, cfs=CFS_PRIMARY)
    second = EntryRequest(
        vpn=0x2C0, s2xlate=1, source=1, ppn=0x3000, cfs=CFS_SECONDARY
    )

    accepted_first = await env.submit_entry(first, timeout_cycles=20)
    assert accepted_first["slot"] == 0
    accepted_second = await env.submit_entry(second, timeout_cycles=20)
    assert accepted_second["slot"] == 1

    for _ in range(20):
        if all(
            slot in env.slots and env.slots[slot].expected_result is not None
            for slot in (0, 1)
        ):
            break
        await env.tick()
    await env.tick()

    assert len(env.result_records) == 0
    assert any(event.result_backpressured for event in env.history)
    ut_check(
        "M-SLOT-BACKPRESS",
        expected={"results_while_backpressured": 0, "outstanding": [0, 1]},
        actual={
            "results_while_backpressured": len(env.result_records),
            "outstanding": sorted(env.slots),
        },
    )

    env.out_ready = 1
    response_first = await env.wait_response(timeout_cycles=10)
    response_second = await env.wait_response(timeout_cycles=10)
    assert response_first["slot"] == 0
    assert response_second["slot"] == 1
    _assert_result_contract(first, 0, response_first)
    _assert_result_contract(second, 1, response_second)

    summary = await env.finish(timeout_cycles=20)
    assert summary["kind"] == "finished"
    assert summary["outstanding_slots"] == []
    assert summary["results"] == 2
    assert env.result_records == [response_first, response_second]
    assert env.coverage_errors == []


@pytest.mark.api
@pytest.mark.scenario("S-READ-DIRECT-AF")
@pytest.mark.parametrize(
    "policy,s2xlate",
    [
        ((0, 0), 0),
        ((0, 0), 1),
        ((1, 0), 0),
        ((1, 0), 1),
        ((0, 1), 0),
        ((0, 1), 1),
        ((1, 1), 0),
        ((1, 1), 1),
    ],
    ids=[
        "ok-m0",
        "ok-m1",
        "ld-m0",
        "ld-m1",
        "mmio-m0",
        "mmio-m1",
        "both-m0",
        "both-m1",
    ],
)
async def test_api_direct_read_pmp_matrix(uca_llptw_env, ut_check, policy, s2xlate):
    env = uca_llptw_env
    await env.reset()
    env.pmp0_policy = lambda addr, resp=policy: resp
    request = EntryRequest(
        vpn=0x1A0, s2xlate=s2xlate, source=0, ppn=0x2400, cfs=CFS_PRIMARY
    )
    fault = bool(policy[0] or policy[1])
    accepted = await env.submit_entry(request, timeout_cycles=20)
    assert accepted["kind"] == "accepted"
    assert accepted["slot"] == 0
    response = await env.wait_response(timeout_cycles=30)
    _assert_result_contract(request, 0, response, pmp_fault=fault)
    decisions = _pmp_decisions(env)
    assert len(decisions) == 1
    assert decisions[0]["fault"] is fault
    assert decisions[0]["observed_addr"] == direct_pmp_addr(request)
    ut_check(
        "M-READ-DIRECT-FAULT",
        expected={"policy": policy, "af": 1 if fault else 0, "mem_reads": 0 if fault else 1},
        actual={
            "policy": policy,
            "af": response["snapshot"]["io_out_bits_af"].as_int(),
            "mem_reads": len(env.mem_req_records),
        },
    )
    summary = await env.finish(timeout_cycles=20)
    assert summary["outstanding_slots"] == []
    assert summary["results"] == 1


@pytest.mark.api
@pytest.mark.scenario("S-SLOT-ALLOC-OUT")
async def test_api_alloc_release_all_six_slots(uca_llptw_env, ut_check):
    env = uca_llptw_env
    await env.reset()
    env.out_ready = 0
    env.mem_ready = 0
    env.auto_mem = True
    env.mem_response_delay = 1
    requests = [
        minimal_legal_request(
            vpn=0x100 + index * 0x10,
            ppn=0x2000 + index * 0x100,
        )
        for index in range(6)
    ]
    for index, request in enumerate(requests):
        accepted = await env.submit_entry(request, timeout_cycles=20)
        assert accepted["slot"] == index
    env.mem_ready = 1
    env.out_ready = 1
    released = []
    for _ in range(6):
        response = await env.wait_response(timeout_cycles=80)
        slot = response["slot"]
        expected = expected_direct_result(requests[slot], slot)
        for name, value in expected.items():
            assert response["snapshot"][name].as_int() == value
        released.append(slot)
    ut_check(
        "M-SLOT-RESULT",
        expected={"released": [0, 1, 2, 3, 4, 5], "results": 6},
        actual={"released": sorted(released), "results": len(env.result_records)},
    )
    summary = await env.finish(timeout_cycles=20)
    assert summary["outstanding_slots"] == []
    assert sorted(released) == [0, 1, 2, 3, 4, 5]
    assert env.coverage_errors == []
