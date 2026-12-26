"""Basic real-DUT transaction API test for TLB_1 (scenario S-VALID-LANE).

Runs one complete basic query through the public transaction API:
issue (``env.offer``) -> accepted -> contract n+1 first response ->
independent comparison -> bounded finish.  A follow-up idle cycle checks that
the response is not held, and a bundle-cancelled control distinguishes
"issued" from "accepted".
"""

import pytest


def _resp_valid_map(record):
    return {
        f"lane{lane}_resp_valid": record.outputs[
            f"io_requestor_{lane}_resp_valid"
        ].as_int()
        for lane in (0, 1, 2, 3)
    }


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario("S-VALID-LANE")
async def test_basic_query_transaction(uca_dtlb_load_env, ut_check):
    """One legal query is accepted, returns its n+1 response, and settles."""
    # CK-ENV startup precondition (S-VALID-STARTUP): reset + two idle cycles.
    env = uca_dtlb_load_env
    reset = await env.reset()
    assert reset["startup_satisfied"] is True
    assert reset["async_valid"] == [0, 0, 0, 0]
    assert reset["startup_valid"] == []

    # Issue one basic query on lane 0 and record its acceptance.
    offer = await env.offer({
        "lane": 0,
        "vaddr": 0x1234,
        "fullva": 0x1234,
        "cmd": 0,
    })
    assert offer.issued is True
    assert offer.accepted is True
    assert offer.cancelled is False
    assert offer.cycle_index == env.index - 1

    # Contract first response: sampled at the n+1 record, no extra cycle.
    index_before = env.index
    response = env.response(offer)
    assert env.index == index_before
    assert response.cycle_index == offer.cycle_index

    # Independent P-ISSUE expectation: valid & ~bundle_kill on one lane only.
    expected_valid = {
        f"lane{lane}_resp_valid": (1 if lane == offer.lane else 0)
        for lane in (0, 1, 2, 3)
    }
    ut_check(
        "M-VALID-SINGLE",
        expected=expected_valid,
        actual=_resp_valid_map(offer.record),
    )

    # Independent lane Result comparison with specification width retained.
    result = env.compare_response(
        response, env.expected_response_for(offer), unit="API-BASIC-RESP"
    )
    assert result["compared"] == ["resp_valid"]
    env.check_response_widths(response)

    # Next idle cycle must not retain the previous response.
    idle = await env.step()
    ut_check(
        "M-VALID-IDLE",
        expected={f"lane{lane}_resp_valid": 0 for lane in (0, 1, 2, 3)},
        actual=_resp_valid_map(idle),
    )

    # Bundle-cancel control: issued but not accepted, so no response.
    cancelled = await env.offer({
        "lane": 1,
        "vaddr": 0x2222,
        "fullva": 0x2222,
        "cmd": 0,
        "kill": 1,
    })
    assert cancelled.issued is True
    assert cancelled.accepted is False
    assert cancelled.cancelled is True
    cancelled_response = env.response(cancelled)
    env.compare_response(
        cancelled_response, {"resp_valid": 0}, unit="API-BASIC-CANCEL"
    )

    # Four parallel lanes each produce their own n+1 valid response.
    four = await env.offer_many([
        {"lane": 0, "vaddr": 0x3000, "fullva": 0x3000, "cmd": 0},
        {"lane": 1, "vaddr": 0x4000, "fullva": 0x4000, "cmd": 0},
        {"lane": 2, "vaddr": 0x5000, "fullva": 0x5000, "cmd": 0},
        {"lane": 3, "vaddr": 0x6000, "fullva": 0x6000, "cmd": 0},
    ])
    rec4 = four[0].record
    ut_check(
        "M-VALID-FOUR",
        expected={f"lane{lane}_resp_valid": 1 for lane in (0, 1, 2, 3)},
        actual=_resp_valid_map(rec4),
    )

    # Two consecutive valid cycles on lane 0 each produce an independent
    # response (no merging or lost cycle).
    o1 = await env.offer({
        "lane": 0, "vaddr": 0x7000, "fullva": 0x7000, "cmd": 0})
    o2 = await env.offer({
        "lane": 0, "vaddr": 0x8000, "fullva": 0x8000, "cmd": 0})
    lane0_only = {
        f"lane{lane}_resp_valid": (1 if lane == 0 else 0)
        for lane in (0, 1, 2, 3)
    }
    ut_check(
        "M-VALID-CONT",
        expected={"cycle0": lane0_only, "cycle1": lane0_only},
        actual={
            "cycle0": _resp_valid_map(o1.record),
            "cycle1": _resp_valid_map(o2.record),
        },
    )

    # Bounded finish: accepted obligations settled, no residual responses.
    status = await env.finish(observe_cycles=2)
    assert status["settled"] is True
