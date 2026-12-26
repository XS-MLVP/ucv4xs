"""Basic public transaction API validation on one active minimal scenario.

Scenario: S-RAR-RECORD-QUERY-HIT (checkpoint CK-RAR)
Matrix cell: M-RAR-MISS-NONUKE

Public entry: LoadQueueEnvironment.send_request -> receive_response -> finish.
Legal input: one rarNukeQuery_req lane 0 request with req_valid=1 and a valid
robIdx/paddr/lqIdx/dataValid/nc payload on a freshly reset queue (no record
exists for that paddr/identity).
Independent oracle: the independent input history contains no matching record,
so M-RAR-MISS-NONUKE requires resp_valid=1 and resp_bits_nuke=0, and the
scenario completion requires exactly one response within the bounded window.
Requirement basis remains inferred/open per FC-RAR; this test records the real
result of the public API path without claiming confirmed upstream specs.
"""

from __future__ import annotations

import pytest


def _rar_query():
    return {
        "req_valid": 1,
        "req_bits_robIdx_flag": 0,
        "req_bits_robIdx_value": 0,
        "req_bits_robIdx_isFormer": 0,
        "req_bits_paddr": 0x1000,
        "req_bits_lqIdx_flag": 0,
        "req_bits_lqIdx_value": 0,
        "req_bits_dataValid": 0,
        "req_bits_nc": 0,
        "revokeLastCycle": 0,
        "revokeLastLastCycle": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("S-RAR-RECORD-QUERY-HIT")
@pytest.mark.asyncio
async def test_basic_api(env, ut_check):
    """Run one legal query through the public transaction API and check it."""
    await env.reset()
    env.check_widths(strict=True)

    accepted = await env.send_request(
        "rarNukeQuery_req", _rar_query(), lane=0, timeout_cycles=2
    )
    assert accepted.acceptance.accepted is True
    assert accepted.acceptance.handshake == "valid_ready"
    assert accepted.acceptance.ready_value == 1
    assert accepted.response_view == "rarNukeQuery_resp_0"

    response = await env.receive_response(accepted, timeout_cycles=4)
    assert response.view == "rarNukeQuery_resp_0"
    assert response.sampled_widths == {"resp_valid": 1, "resp_bits_nuke": 1}
    assert response.spec_widths == {
        "resp_valid": env.spec_widths("rarNukeQuery_resp_0")["resp_valid"],
        "resp_bits_nuke": env.spec_widths("rarNukeQuery_resp_0")[
            "resp_bits_nuke"
        ],
    }
    env.check_response(
        ut_check,
        "M-RAR-MISS-NONUKE",
        response,
        {"resp_valid": 1, "resp_bits_nuke": 0},
    )
    env.sample_coverage(
        "rar_query",
        {
            "query_response": "miss_nonnuke",
            "query_batch": 1,
            "query_lane": 0,
            "wrap_state": "normal",
        },
    )
    await env.finish(timeout_cycles=4, observe_cycles=2)
