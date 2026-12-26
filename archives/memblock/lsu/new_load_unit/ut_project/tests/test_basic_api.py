"""Real-DUT basic transaction API functional cases for NewLoadUnit.

These cases drive the implemented environment transaction API (reset / emit /
accept / receive / finish) against the registered native NewLoadUnit.  They
never touch physical pins directly and never call Execution/step inside a test
body.  Independent expected values come from the input-history identity fields
(robIdx / lqIdx / pdest); bounded settlement verifies per-UID conservation and
rejects extra or duplicate writebacks.
"""

import pytest

from transactions import LdinRequest, WRITEBACK_CHANNEL_FLAGS


pytestmark = pytest.mark.api


def _assert_active_identity(event, request):
    """Compare every active writeback channel against the input identity."""
    ridx = (request.robIdx_flag, request.robIdx_value, request.robIdx_isFormer)
    assert event.has_completion, "expected a writeback completion event"
    assert event.identity == ridx, (
        f"writeback identity {event.identity} != input identity {ridx}"
    )
    if event.ldout_toRob_valid:
        assert event.fields["io_ldout_toRob_bits_robIdx_flag"] == request.robIdx_flag
        assert event.fields["io_ldout_toRob_bits_robIdx_value"] == request.robIdx_value
        assert (
            event.fields["io_ldout_toRob_bits_robIdx_isFormer"]
            == request.robIdx_isFormer
        )
    if event.vldout_toRob_valid:
        assert event.fields["io_vldout_toRob_bits_robIdx_flag"] == request.robIdx_flag
        assert event.fields["io_vldout_toRob_bits_robIdx_value"] == request.robIdx_value
        assert (
            event.fields["io_vldout_toRob_bits_robIdx_isFormer"]
            == request.robIdx_isFormer
        )
    if event.lqWrite_valid:
        assert event.fields["io_lqWrite_bits_uop_robIdx_value"] == request.robIdx_value
        assert event.fields["io_lqWrite_bits_uop_lqIdx_flag"] == request.lqIdx_flag
        assert event.fields["io_lqWrite_bits_uop_lqIdx_value"] == request.lqIdx_value
        assert event.fields["io_lqWrite_bits_uop_pdest"] == request.pdest
    if event.exceptionInfo_valid:
        assert (
            event.fields["io_exceptionInfo_bits_robIdx_value"]
            == request.robIdx_value
        )
    if event.intRf_valid:
        assert event.fields["io_ldout_toIntRf_bits_pdest"] == request.pdest
    if event.fpRf_valid:
        assert event.fields["io_ldout_toFpRf_bits_pdest"] == request.pdest
    if event.vldout_toVecRf_valid or event.vldout_toV0Rf_valid:
        assert event.fields["io_vldout_pdest"] == request.pdest


@pytest.mark.scenario("S-RST-01-POR")
async def test_api_reset_release_clears_control_valids(env):
    """Reset API releases cleanly and exports no residual valid response."""
    await env.reset(2)
    snapshot = env.last_snapshot
    assert snapshot is not None
    assert snapshot.require_known("reset") == 0
    for name in WRITEBACK_CHANNEL_FLAGS:
        assert snapshot.require_known(name) == 0, (
            f"{name} not clear after reset release at tick {snapshot.tick}"
        )
    assert env.ledger.summary() == {
        "offered": 0,
        "accepted": 0,
        "completed": 0,
        "cancelled": 0,
        "outstanding": 0,
    }


@pytest.mark.scenario("S-WB-01-SCALAR")
async def test_api_scalar_load_identity_and_bounded_completion(env):
    """Emit/accept/receive/finish settles one scalar load against input history."""
    await env.reset(2)
    request = LdinRequest.scalar_load(
        uid=1, robIdx_value=5, pdest=3, lqIdx_value=2
    )

    handle = env.emit(request)
    assert handle.accepted is False
    assert env.ledger.entry(1).accepted_tick is None
    assert env.ledger.summary() == {
        "offered": 1,
        "accepted": 0,
        "completed": 0,
        "cancelled": 0,
        "outstanding": 0,
    }

    accept_event = await env.accept(handle)
    assert handle.accepted is True
    assert env.ledger.entry(1).accepted_tick == accept_event.tick
    assert env.ledger.outstanding_uids() == [1]

    response = await env.receive(timeout_cycles=20)
    assert response.tick > accept_event.tick
    _assert_active_identity(response, request)
    assert env.ledger.entry(1).completed is True
    assert env.ledger.entry(1).response_count == 1
    assert env.checker.checked_count >= 1
    assert env.checker.passed_count == env.checker.checked_count
    assert env.checker.scoreboard.status.failed == 0

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "cancelled": 0,
        "outstanding": 0,
    }
    assert env.checker.unexpected_events == []
    assert env.ledger.entry(1).response_count == 1


@pytest.mark.scenario("S-WB-01-SCALAR")
async def test_api_two_distinct_identities_no_extra_responses(env):
    """Two distinct accepted loads each complete exactly once in order."""
    await env.reset(2)
    requests = [
        LdinRequest.scalar_load(
            uid=1, robIdx_value=11, pdest=5, lqIdx_value=1, src_0=0x1000, imm=0
        ),
        LdinRequest.scalar_load(
            uid=2, robIdx_value=12, pdest=6, lqIdx_value=2, src_0=0x2000, imm=4
        ),
    ]
    accepted_ticks = []
    for request in requests:
        accept_event = await env.offer(request)
        accepted_ticks.append(accept_event.tick)
        response = await env.receive(timeout_cycles=20)
        assert response.tick > accept_event.tick
        _assert_active_identity(response, request)
        assert env.ledger.entry(request.uid).completed is True

    assert accepted_ticks[1] > accepted_ticks[0]
    assert env.ledger.completed_uids() == [1, 2]
    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary == {
        "offered": 2,
        "accepted": 2,
        "completed": 2,
        "cancelled": 0,
        "outstanding": 0,
    }
    assert env.checker.unexpected_events == []
    assert [entry.response_count for entry in env.ledger.entries.values()] == [1, 1]


@pytest.mark.scenario("S-WB-01-FP")
async def test_api_fp_load_identity_and_bounded_completion(env):
    """Floating-point scalar load uses the same bounded completion API."""
    await env.reset(2)
    request = LdinRequest.scalar_load(
        uid=1,
        robIdx_value=9,
        pdest=6,
        lqIdx_value=4,
        fpWen=1,
    )
    handle = env.emit(request)
    assert env.ledger.entry(1).accepted is False
    accept_event = await env.accept(handle)
    response = await env.receive(timeout_cycles=20)
    assert response.tick > accept_event.tick
    _assert_active_identity(response, request)
    assert env.checker.checked_count >= 1
    assert env.checker.passed_count == env.checker.checked_count
    assert env.checker.scoreboard.status.failed == 0
    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "cancelled": 0,
        "outstanding": 0,
    }
    assert env.checker.unexpected_events == []
