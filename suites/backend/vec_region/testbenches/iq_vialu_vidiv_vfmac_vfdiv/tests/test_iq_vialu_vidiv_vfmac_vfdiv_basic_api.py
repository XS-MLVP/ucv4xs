"""Basic transaction-API self-check for IssueQueueVialuVidivVfmacVfdiv.

These cases exercise the *environment API* against the real native DUT: the
strict request validation (unknown/missing fields, width and enumeration,
duplicate drive), the difference between a request and its acceptance, and the
difference between a combinational issue event, a response event and finishing.
They are marked ``api`` + ``selftest`` and do not claim functional scenario or
coverage credit; the exhaustive S-* scenarios are implemented later.

The independent expectation is derived only from the enqueue request (uop
identity, capacity formula) and the published R-ENQ-PAYLOAD mapping; it is never
read back from the DUT.
"""

import pytest

from suites.backend.vec_region.testbenches.iq_vialu_vidiv_vfmac_vfdiv.env import PortMapError
from suites.backend.vec_region.testbenches.iq_vialu_vidiv_vfmac_vfdiv.env.checker import CheckerError

pytestmark = [
    pytest.mark.api,
    pytest.mark.selftest,
    pytest.mark.toffee_functional_coverage(False),
]


def _entry(env, **overrides):
    baseline = {
        "fuType": 0x0,
        "opcode": 0x21,
        "robIdx_flag": 0,
        "robIdx_value": 5,
        "robIdx_isFormer": 0,
        "uopIdx": 2,
        "psrc_0": 11,
        "psrc_1": 12,
        "psrc_2": 13,
        "pdest": 9,
        "pdestV0": 3,
        "latency": 1,
        "srcType_0": 1,
        "srcType_1": 2,
        "srcType_2": 4,
        "selImm": 7,
        "imm": 0x1F,
    }
    baseline.update(overrides)
    return env.make_entry(**baseline)


async def _wait_issue(env, observation=None, limit=12):
    """Read the first real combinational issue event at or after a snapshot.

    An issue is a one-cycle combinational event: the entry is marked issued at
    the very edge whose snapshot is already returned by the enqueue/response
    call, so the caller must check that snapshot before advancing again.
    """
    if observation is None:
        observation = await env.idle()
    for _ in range(limit):
        if observation.issue_valid == 1:
            return observation
        observation = await env.idle()
    raise AssertionError("entry never reached out_deq_0_valid")


async def test_api_legal_single_enqueue_issue_response_finish(iq_vialu_vidiv_vfmac_vfdiv__env):
    """Legal control: request, acceptance, issue, response and finish differ."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    reset = await env.reset()
    env.checker.expect_reset_empty(reset)
    env.checker.expect_capacity_signals(reset, 0)

    entry = _entry(env)
    outcome = await env.enqueue_transaction(entry0=entry)
    # Request was validated; acceptance is only the occupancy transition.
    assert outcome.valid_num_before == 0
    assert outcome.valid_num_after == 1
    assert outcome.occupancy_delta == 1

    issued = await _wait_issue(env, outcome.post)
    env.checker.expect_issue_from_entry(issued, entry)
    # Issue is a combinational event, not completion: the entry is still
    # occupied on the very snapshot that carries out_deq_0_valid.
    env.checker.expect_capacity_signals(issued, 1)

    # Response (next edge, is0) deletes it; finish only closes the execution,
    # it does not fabricate a response or advance the clock.
    cleared = await env.respond(is0_success=1)
    env.checker.expect_capacity_signals(cleared, 0)
    env.checker.expect_no_issue(cleared)


async def test_api_finish_closes_single_owner(iq_vialu_vidiv_vfmac_vfdiv__native_dut):
    """``finish`` closes the Execution when opened in the same async context."""
    native_dut = iq_vialu_vidiv_vfmac_vfdiv__native_dut
    from suites.backend.vec_region.testbenches.iq_vialu_vidiv_vfmac_vfdiv.env import IssueQueueEnv

    environment = IssueQueueEnv(native_dut)
    await environment.start()
    assert environment.execution is not None
    try:
        await environment.reset()
    finally:
        await environment.finish()
    assert environment.execution is None
    # The DUT itself is released by the owning native_dut fixture.


async def test_api_request_without_acceptance_under_reset(iq_vialu_vidiv_vfmac_vfdiv__env):
    """A driven enqueue request blocked by reset is not an accepted entry."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _entry(env, robIdx_value=17)
    request = env.build_enqueue_request(entry0=entry)
    request["clock_reset__reset"] = 1

    result = await env.step_result(request)
    assert result.pre.valid_num == 0
    assert result.post.valid_num == 0
    env.checker.expect_no_issue(result.post)
    env.checker.expect_capacity_signals(result.post, 0)

    # The same request is accepted once reset is released.
    accepted = await env.enqueue_transaction(entry0=entry)
    assert accepted.occupancy_delta == 1


async def test_api_dual_enqueue_identities_do_not_swap(iq_vialu_vidiv_vfmac_vfdiv__env):
    """Two same-edge enqueues keep their own identities through to issue."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    first = _entry(env, robIdx_value=3, uopIdx=1, pdest=4, opcode=0x31)
    second = _entry(env, robIdx_value=9, uopIdx=5, pdest=6, opcode=0x41)

    outcome = await env.enqueue_transaction(entry0=first, entry1=second)
    assert outcome.valid_num_before == 0
    assert outcome.valid_num_after == 2

    entries = [first, second]
    issued = await _wait_issue(env, outcome.post)
    matched = [i for i, candidate in enumerate(entries)
               if env.checker.issue_matches_entry(issued, candidate)]
    assert len(matched) == 1, "issue identity must match exactly one enqueue"
    remaining = 1 - matched[0]

    # Delete the first entry with an is0 success on the next edge.  The second
    # entry may already become the combinational issue candidate on that same
    # edge, so its event lives in the pre-apply snapshot of the response.
    cleared = await env.respond_transaction(is0_success=1)
    env.checker.expect_capacity_signals(cleared.post, 1)

    remaining_issue = None
    for snapshot in (cleared.pre, cleared.post):
        if snapshot.issue_valid == 1:
            remaining_issue = snapshot
            break
    if remaining_issue is None:
        remaining_issue = await _wait_issue(env)
    env.checker.expect_issue_from_entry(remaining_issue, entries[remaining])


async def test_api_rejects_unknown_missing_and_out_of_range_fields(iq_vialu_vidiv_vfmac_vfdiv__env):
    """The request boundary rejects bad input before any pin is driven."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()

    with pytest.raises(PortMapError):
        env.make_entry(no_such_field=1)
    with pytest.raises(PortMapError):
        env.make_entry(opcode=0x1000)  # 13 bits cannot fit a 12-bit pin
    with pytest.raises(PortMapError):
        env.make_entry(srcState_0=2)  # 1-bit pin

    complete = _entry(env)
    missing = dict(complete)
    del missing["opcode"]
    with pytest.raises(PortMapError):
        await env.enqueue(entry0=missing)

    unknown = dict(complete)
    unknown["bogus_payload"] = 1
    with pytest.raises(PortMapError):
        await env.enqueue(entry0=unknown)

    with pytest.raises(PortMapError):
        await env.enqueue()  # no channel requested

    with pytest.raises(PortMapError):
        env.entry_request(2, complete)

    with pytest.raises(PortMapError):
        await env.cycle({"flush__robIdx_value": 1 << 8})


async def test_api_rejects_illegal_enums_and_duplicate_drive(iq_vialu_vidiv_vfmac_vfdiv__env):
    """Illegal channel/source names and repeated field drives are hard errors."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()

    with pytest.raises(PortMapError):
        await env.flush(level=2)
    with pytest.raises(PortMapError):
        await env.flush(robIdx_flag=2)

    with pytest.raises(PortMapError):
        await env.wakeup("zz", 0, 1)
    with pytest.raises(PortMapError):
        await env.wakeup("gp", 9, 1)  # gp has 9 entries: 0..8
    with pytest.raises(PortMapError):
        await env.wakeup("vl", 1, 1)  # vl has one entry: 0
    with pytest.raises(PortMapError):
        env.build_wakeup_request("gp", 0, 1 << 8)  # pdest is 8 bits
    with pytest.raises(PortMapError):
        env.build_wakeup_request(
            "gp", 0, 1, other={"wakeup_gp__wakeup0__wen": 1}
        )


async def test_api_issue_event_carries_independent_identity(iq_vialu_vidiv_vfmac_vfdiv__env):
    """A real issue event exposes the enqueue identity through the API."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    await env.reset()
    entry = _entry(env, robIdx_value=0xA5, psrc_0=0x33, pdest=0x44)
    outcome = await env.enqueue_transaction(entry0=entry)
    assert outcome.issue.valid in (0, 1)

    issued = await _wait_issue(env, outcome.post)
    event = issued.issue_event()
    assert event.valid == 1
    assert event.field("robIdx_value") == 0xA5
    assert event.field("psrc_0") == 0x33
    assert event.field("pdest") == 0x44
    env.checker.expect_issue_from_entry(issued, entry)

    # A single wrong derived field is still rejected by the same comparator.
    with pytest.raises(CheckerError):
        env.checker.expect_issue_identity(issued, {"pdest": 0x44 + 1})
