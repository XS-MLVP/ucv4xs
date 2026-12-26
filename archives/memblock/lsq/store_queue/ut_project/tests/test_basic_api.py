"""Minimal public transaction API check on the real StoreQueue DUT.

Scenario S-FWD-PIPE-TIMING (CK-FWD-PIPE, matrix M-FWD-PIPE-PHASE and
M-FWD-MATCH-NOHIT): one legal forward query on lane 0 after reset.  The queue is
empty, so no older store can match and every forwardMask byte must be zero.
The independent expectation is the fixed two-cycle pipeline contract and the
empty-queue no-match rule, not a value read back from the DUT.
"""

import pytest


FORWARD_LANE = 0
FORWARD_REQUEST = {
    "lane": FORWARD_LANE,
    "vaddr": 0x1000,
    "sq_idx": 0,
    "sq_first": 0,
    "sq_second": 0,
    "size": 2,
    "paddr": 0x1000,
    "load_wait_bit": 0,
    "load_wait_strict": 0,
    "wait_sq_idx": 0,
    "wait_first": 0,
    "wait_second": 0,
    "s1_kill": 0,
}


def _no_match_mask_records():
    return {
        f"forward.lane{FORWARD_LANE}.s2Resp.bits.forwardMask.byte{byte}": (1, 0)
        for byte in range(16)
    }


@pytest.mark.api
@pytest.mark.scenario("S-FWD-PIPE-TIMING")
@pytest.mark.asyncio
async def test_basic_api_forward_pipe_timing(env):
    """One legal transaction: send, accept, response and finish are separate."""
    await env.reset(high_cycles=2, release_cycles=1)

    handle = await env.send_request("forward", dict(FORWARD_REQUEST))
    assert handle.issued and not handle.accepted

    accepted = await env.wait_accepted(handle, timeout_cycles=4)
    assert handle.accepted and not handle.response_observed

    response = await env.wait_response(handle, timeout_cycles=8)
    assert handle.response_observed and not handle.finished

    observations = await env.finish(handle, timeout_cycles=8, observe_cycles=2)
    assert handle.finished

    valid_path = f"forward.lane{FORWARD_LANE}.s2Resp.valid"
    env.compare_field_records("M-FWD-PIPE-PHASE", accepted, {valid_path: (1, 0)})
    env.compare_field_records(
        "M-FWD-PIPE-PHASE", response.stage_snapshot, {valid_path: (1, 0)}
    )
    env.compare_field_records(
        "M-FWD-PIPE-PHASE", response.response_snapshot, {valid_path: (1, 1)}
    )
    env.compare_field_records(
        "M-FWD-PIPE-PHASE", observations[-1], {valid_path: (1, 0)}
    )
    env.compare_response(
        "M-FWD-PIPE-PHASE", response, _no_match_mask_records()
    )
    assert response.width(valid_path) == 1

    # Record only bins directly evidenced by the comparisons above; the other
    # points use a non-matching sentinel so this transaction claims no hit there.
    env.sample_coverage(
        "FG-FORWARD",
        {
            "fwd_pipe_timing": "two_cycle_response",
            "fwd_pipe_kill": "not_observed",
            "fwd_match_select": "no_match_no_hit",
            "fwd_match_special": "not_observed",
            "fwd_out_bytes": "not_observed",
            "fwd_out_invalid": "not_observed",
        },
    )
