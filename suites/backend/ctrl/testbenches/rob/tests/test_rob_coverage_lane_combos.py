"""Coverage supplement for legal enqueue lane subsets.

The specification permits any subset of ``enq.request[0..7]`` to be valid in the
same cycle.  The existing deterministic scenarios drive either one lane at a
time or all eight lanes, so the intermediate lane-arbitration combinations of
the generated enqueue mux are not exercised.  Each parameter here is an
independent legal history: the selected lanes present distinct in-order
``robIdx`` identities while every unselected lane stays idle, the global accept
is compared against the documented threshold model, and each accepted identity
is settled through its first in-order commit window.
"""

import pytest

from suites.backend.ctrl.testbenches.rob.checker import expected_accept, expected_commit_sequence
from suites.backend.ctrl.testbenches.rob.transactions import CsrControl, EnqRequest, Writeback

LANE_SUBSETS = (
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),
    (4, 5),
    (5, 6),
    (6, 7),
    (0, 7),
    (0, 3),
    (2, 7),
    (0, 2, 4),
    (1, 3, 5, 7),
)


def _ftq_for(rob_idx: int) -> int:
    return (rob_idx * 5 + 3) % 64


def _requests(lanes):
    requests = []
    for offset, lane in enumerate(lanes):
        requests.append(
            EnqRequest(
                lane=lane,
                rob_idx=offset,
                first_uop=1,
                ftq_ptr=_ftq_for(offset),
                former_num_wb=1,
            )
        )
    return requests


async def _settle_all(env, requests):
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(1)
    for request in requests:
        await env.complete(
            Writeback(rob_idx=request.rob_idx, lane=0, is_former=1)
        )
    await env.drive_csr(CsrControl(critical_error_state=0))
    await env.settle()


@pytest.mark.api
@pytest.mark.scenario("ENQ-ACCEPT-MULTI")
@pytest.mark.parametrize("lanes", LANE_SUBSETS, ids=lambda lanes: "lanes_" + "_".join(map(str, lanes)))
async def test_lane_subset_accept_and_commit(rob__env, lanes):
    """Drive a legal lane subset and settle every accepted identity in order."""
    env = rob__env
    await env.reset()
    requests = _requests(lanes)
    accept = await env.offer_multi(requests)
    env.checker.check_accept(
        expected=expected_accept(entry_count=0),
        actual=accept,
    )

    await _settle_all(env, requests)
    commit = await env.wait_commit(timeout_cycles=40)
    expected = expected_commit_sequence(
        rob_indices=[request.rob_idx for request in requests],
        ftq_indices=[request.ftq_ptr for request in requests],
    )
    env.checker.check_commit_identity(expected=expected, actual=commit)
    env.retire_commit(commit)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": len(requests),
        "accepted": len(requests),
        "completed": len(requests),
        "committed": len(requests),
        "outstanding": 0,
    }
