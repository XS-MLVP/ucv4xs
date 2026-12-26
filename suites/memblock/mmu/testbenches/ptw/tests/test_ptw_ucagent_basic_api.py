"""Basic real-DUT API transaction test for PTW.

Drives the minimal legal mode-0 leaf transaction through the public
transaction API (offer/accept/response/finish), checks the independent
spec-derived expectation, and verifies single-outstanding acceptance and
bounded completion.
"""

import pytest

from suites.memblock.mmu.testbenches.ptw.transactions import (
    PtwRequest,
    minimal_mode0_leaf_expectation,
)


def _trace_at(env, edge):
    matches = [entry for entry in env.trace if entry["edge"] == edge]
    assert len(matches) == 1, f"expected exactly one trace entry for edge {edge}"
    return matches[0]


def _response_projection(response):
    return {
        "source": response.source,
        "entries": response.entries,
        "pteidx": response.pteidx,
        "not_super": response.not_super,
    }


def _fault_projection(response):
    return {
        "af": [entry["af"] for entry in response.entries],
        "pf": [entry["pf"] for entry in response.entries],
        "cf": [entry["cf"] for entry in response.entries],
    }


def _level_projection(response):
    return {"levels": [entry["level"] for entry in response.entries]}


def _idle_projection(snapshot):
    return {
        "req_ready": snapshot["io_req_ready"].as_int(),
        "resp_valid": snapshot["io_resp_valid"].as_int(),
        "ll_valid": snapshot["io_llptw_valid"].as_int(),
    }


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario(
    "S-ACCEPT-ONE-SEQUENCE",
    "S-WALK-ADDR-LEVEL",
    "S-RESULT-ASSEMBLE-GEN",
    "S-RESULT-RESP-VALID",
)
async def test_basic_mode0_leaf_api_transaction(uca_ptw_env, ut_check):
    """Run the minimal mode-0 leaf request and its independent expectation."""
    env = uca_ptw_env
    expectation = minimal_mode0_leaf_expectation()
    request_a = expectation["request"]
    request_b = PtwRequest(vpn=request_a.vpn, s2xlate=0, source=2)
    pte = expectation["pte"]
    expected_mem_addr = expectation["mem_addr"]
    expected_response = expectation["response"]
    expected_entries = expected_response["entries"]
    expected_pteidx = expected_response["pteidx"]
    expected_not_super = expected_response["not_super"]

    await env.reset()
    idle_initial = env.last_pre
    assert env.output_value("io_req_ready") == 1
    assert env.output_value("io_resp_valid") == 0
    env.mem.set_read_fn(lambda addr: pte)
    env.set_csr(**expectation["csr"])

    offer_a = env.offer_request(request_a)
    assert offer_a.uid == 1
    accept_a = await env.wait_accepted(timeout_cycles=20)
    assert accept_a.request is request_a
    assert accept_a.accept_edge == offer_a.offer_edge
    assert env.req_accepts == [accept_a]
    assert env.pending_request is None
    assert len(env.outstanding) == 1

    ut_check(
        "M-ACCEPT-ONE-01",
        expected={
            "accept_count": 1,
            "uid": offer_a.uid,
            "source": request_a.source,
            "s2xlate": request_a.s2xlate,
            "vpn": request_a.vpn,
            "accept_edge": offer_a.offer_edge,
        },
        actual={
            "accept_count": len(env.req_accepts),
            "uid": accept_a.uid,
            "source": accept_a.request.source,
            "s2xlate": accept_a.request.s2xlate,
            "vpn": accept_a.request.vpn,
            "accept_edge": accept_a.accept_edge,
        },
    )

    # Present a second legal request while the first transaction is occupied.
    offer_b = env.offer_request(request_b)
    assert offer_b.uid == 2
    assert env.pending_offer is offer_b

    response_a = await env.receive_response(timeout_cycles=60)
    resp_edge_a = response_a.sampled_edge
    assert resp_edge_a is not None and resp_edge_a > accept_a.accept_edge
    assert env.pending_offer is offer_b
    assert len(env.req_accepts) == 1

    occupied_ready = [
        entry["req_ready"]
        for entry in env.trace
        if accept_a.accept_edge < entry["edge"] <= resp_edge_a
    ]
    assert occupied_ready, "expected at least one occupied cycle before response"
    ut_check(
        "M-ACCEPT-ONE-02",
        expected={
            "occupied_req_ready": 0,
            "accepted_during_occupancy": 0,
        },
        actual={
            "occupied_req_ready": max(occupied_ready),
            "accepted_during_occupancy": len(env.req_accepts) - 1,
        },
    )

    mem_a = env.mem_requests[0]
    mem_resp_a = env.mem_responses[0]
    assert len(env.mem_requests) == 1

    ut_check(
        "M-WALK-ADDR-01",
        expected={"mem_addr": expected_mem_addr},
        actual={"mem_addr": mem_a["addr"]},
    )
    mem_edge_a_trace = _trace_at(env, mem_a["edge"])
    ut_check(
        "M-WALK-ADDR-02",
        expected={"pmp_addr": expected_mem_addr, "mem_addr": expected_mem_addr},
        actual={
            "pmp_addr": mem_edge_a_trace["pmp_addr"],
            "mem_addr": mem_edge_a_trace["mem_addr"],
        },
    )
    expected_projection_a = {
        "source": 1,
        "entries": expected_entries,
        "pteidx": expected_pteidx,
        "not_super": expected_not_super,
    }
    ut_check(
        "M-ASSEMBLE-04",
        expected=expected_projection_a,
        actual=_response_projection(response_a),
    )
    expected_faults = {"af": [0] * 8, "pf": [0] * 8, "cf": [0] * 8}
    ut_check(
        "M-ASSEMBLE-05",
        expected=expected_faults,
        actual=_fault_projection(response_a),
    )
    ut_check(
        "M-ASSEMBLE-06",
        expected={"levels": [2] * 8},
        actual=_level_projection(response_a),
    )
    ut_check(
        "M-ASSEMBLE-10",
        expected={"h_requests": 0},
        actual={"h_requests": len(env.h_requests)},
    )
    ut_check(
        "M-RESP-VALID-05",
        expected={"resp_after_leaf_return": True},
        actual={"resp_after_leaf_return": resp_edge_a > mem_resp_a["edge"]},
    )
    assert response_a.sampled_widths == expectation["spec_widths"]
    assert env.response_width_mismatches(response_a) == {}

    accept_b = await env.wait_accepted(timeout_cycles=20)
    assert accept_b.uid == offer_b.uid
    assert accept_b.accept_edge == resp_edge_a + 1
    assert len(env.req_accepts) == 2
    assert len(env.outstanding) == 1

    accept_edge_a_trace = _trace_at(env, accept_a.accept_edge)
    resp_edge_a_trace = _trace_at(env, resp_edge_a)
    ut_check(
        "M-ACCEPT-ONE-03",
        expected={
            "response_after_accept": True,
            "no_response_on_accept_edge": True,
            "no_accept_on_response_edge": True,
            "next_accept_after_consume": True,
        },
        actual={
            "response_after_accept": resp_edge_a > accept_a.accept_edge,
            "no_response_on_accept_edge": accept_edge_a_trace["resp_valid"] == 0,
            "no_accept_on_response_edge": resp_edge_a_trace["req_ready"] == 0,
            "next_accept_after_consume": accept_b.accept_edge == resp_edge_a + 1,
        },
    )

    response_b = await env.receive_response(timeout_cycles=60)
    resp_edge_b = response_b.sampled_edge
    assert resp_edge_b is not None and resp_edge_b > accept_b.accept_edge
    assert len(env.mem_requests) == 2
    assert len(env.mem_responses) == 2
    mem_b = env.mem_requests[1]
    mem_resp_b = env.mem_responses[1]

    ut_check(
        "M-WALK-ADDR-01",
        expected={"mem_addr": expected_mem_addr},
        actual={"mem_addr": mem_b["addr"]},
    )
    ut_check(
        "M-ASSEMBLE-04",
        expected={
            "source": 2,
            "entries": expected_entries,
            "pteidx": expected_pteidx,
            "not_super": expected_not_super,
        },
        actual=_response_projection(response_b),
    )
    ut_check(
        "M-ASSEMBLE-05",
        expected=expected_faults,
        actual=_fault_projection(response_b),
    )
    ut_check(
        "M-ASSEMBLE-06",
        expected={"levels": [2] * 8},
        actual=_level_projection(response_b),
    )
    ut_check(
        "M-RESP-VALID-05",
        expected={"resp_after_leaf_return": True},
        actual={"resp_after_leaf_return": resp_edge_b > mem_resp_b["edge"]},
    )
    assert response_b.sampled_widths == expectation["spec_widths"]
    assert env.response_width_mismatches(response_b) == {}
    assert len(env.ll_transfers) == 0

    await env.step(1)
    ut_check(
        "M-ACCEPT-ONE-04",
        expected={
            "req_ready_after_a_consume": 1,
            "req_ready_after_b_consume": 1,
            "a_responses": 1,
            "b_responses": 1,
        },
        actual={
            "req_ready_after_a_consume": _trace_at(env, accept_b.accept_edge)["req_ready"],
            "req_ready_after_b_consume": _trace_at(env, resp_edge_b + 1)["req_ready"],
            "a_responses": sum(
                1 for item in env.responses if item["response"].source == 1
            ),
            "b_responses": sum(
                1 for item in env.responses if item["response"].source == 2
            ),
        },
    )
    ut_check(
        "M-RESP-VALID-02",
        expected={
            "identities": [
                {"source": 1, "s2xlate": 0},
                {"source": 2, "s2xlate": 0},
            ],
            "response_count": 2,
        },
        actual={
            "identities": [
                {
                    "source": item["response"].source,
                    "s2xlate": item["response"].s2xlate,
                }
                for item in env.responses
            ],
            "response_count": len(env.responses),
        },
    )
    ut_check(
        "M-RESP-VALID-06",
        expected={
            "req_ready_next_cycle_after_a": 1,
            "req_ready_next_cycle_after_b": 1,
            "duplicate_responses": 0,
        },
        actual={
            "req_ready_next_cycle_after_a": _trace_at(env, accept_b.accept_edge)[
                "req_ready"
            ],
            "req_ready_next_cycle_after_b": _trace_at(env, resp_edge_b + 1)[
                "req_ready"
            ],
            "duplicate_responses": len(env.responses)
            - len(
                {
                    (item["response"].source, item["response"].s2xlate)
                    for item in env.responses
                }
            ),
        },
    )

    await env.finish(observe_cycles=2)
    idle_final = env.last_pre
    ut_check(
        "M-RESP-VALID-03",
        expected={
            "initial": {"req_ready": 1, "resp_valid": 0, "ll_valid": 0},
            "final": {"req_ready": 1, "resp_valid": 0, "ll_valid": 0},
        },
        actual={
            "initial": _idle_projection(idle_initial),
            "final": _idle_projection(idle_final),
        },
    )
