"""Basic transaction API functional test against the real Rob DUT.

Each case drives one legal enqueue request only through ``RobEnv``'s transaction
methods (``reset``, ``offer``, ``complete``, ``receive_commit``, ``finish``); it
never touches physical pins or advances the clock itself.  The acceptance
snapshot and the first commit response are compared against independent
expectations built from the offered request history, and ``finish`` settles the
per-identity obligations without auto-completing or resetting.

The comparison masks the commit response to the confirmed identity fields
(``isCommit``, the slot valid mask and the ROB index of each valid slot).  The
enqueue ``ftqPtr`` to commit ``ftqIdx`` encoding is not independently confirmed
(``OPEN-SPEC-001``), so it is recorded for diagnostics but not asserted here.
The ``is_empty`` value is sampled in the steady empty state after reset; the
registered-output latency of back-to-back enqueues is left to the planned
``EMPTY-VALID-GATE`` scenario rather than over-constrained here.
"""

import pytest

from suites.backend.ctrl.testbenches.rob.checker import expected_accept, expected_commit
from suites.backend.ctrl.testbenches.rob.transactions import EnqRequest, Writeback


@pytest.mark.api
@pytest.mark.scenario("ENQ-ACCEPT-SINGLE", "COMMIT-SINGLE")
@pytest.mark.parametrize("ftq_ptr", [0, 5, 63])
async def test_basic_api_single_entry(rob__env, ftq_ptr):
    """One legal entry: check acceptance, then its first commit and settlement."""
    env = rob__env
    await env.reset()

    request = EnqRequest(
        lane=0,
        rob_idx=0,
        first_uop=1,
        ftq_ptr=ftq_ptr,
        former_num_wb=1,
    )
    accept = await env.offer(request)
    env.checker.check_accept(
        expected=expected_accept(entry_count=0),
        actual=accept,
    )

    await env.complete(Writeback(rob_idx=request.rob_idx, lane=0, is_former=1))
    commit = await env.receive_commit()
    expected = expected_commit(rob_idx=request.rob_idx, ftq_idx=request.ftq_ptr)
    env.checker.check_commit_identity(expected=expected, actual=commit)
    slot, rob_idx, _ = commit.first_valid()
    assert slot == 0
    assert rob_idx == expected.rob_idx[0]
    print(f"first commit snapshot: {commit.as_dict()}")

    result = await env.finish(timeout_cycles=40, observe_cycles=2)
    assert result == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "committed": 1,
        "outstanding": 0,
    }
