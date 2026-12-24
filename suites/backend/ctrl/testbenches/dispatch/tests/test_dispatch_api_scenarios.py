"""Real-DUT `@pytest.mark.api` scenarios for the Dispatch transaction API.

These cases drive the stable `env.tx` surface (issue / accept / response /
finish) against the registered native Dispatch DUT.  They are functional
scenario tests, not environment self-checks: the stimulus is a legal rename
offer and the compared value is the DUT's own ROB enqueue request at the
acceptance edge.

Scenario association and independent oracle:

* `S-ACC-READY-NORMAL` / `S-ROB-VALID`: ACC-READY and ROB-VALID
  (`ut_project/docs/spec/design/Dispatch.md`) define acceptance as the
  same-edge `valid && ready` and the ROB request as `req_valid_n ==
  firedVec_n`.  For one presented lane the expected `io_enqRob_req_n_valid`
  map is therefore built here, in the test, from the request lane alone:
  1 on the presented lane and 0 on every other lane.  No DUT output is read to
  construct that map, and it is not edited to match an observed value.
* `S-ACC-BACKPRESSURE` / `S-ACC-HOLD`: while `io_enqRob_canAccept == 0`
  the lane must stay valid but not ready, no accept may be counted, and no
  ROB enqueue valid may appear; releasing `canAccept` must produce the single
  accepted edge and its ROB request.
"""

import pytest

from suites.backend.ctrl.testbenches.dispatch.env import build_request


def _expected_rob_valid(lanes, presented_lane):
    """Spec-derived ROB-VALID map: only the presented lane may fire."""

    return {
        f"io_enqRob_req_{lane}_valid": 1 if lane == presented_lane else 0
        for lane in lanes
    }


def _assert_only_lane_presented(snapshot, lanes, presented_lane):
    """The API presents exactly one lane; every other lane must be idle."""

    for lane in lanes:
        expected_valid = 1 if lane == presented_lane else 0
        assert snapshot.from_rename_valid(lane) == expected_valid, (
            f"lane {lane} io_fromRename_valid differs from the presented lane "
            f"{presented_lane}"
        )


@pytest.mark.api
@pytest.mark.scenario("S-ACC-READY-NORMAL")
@pytest.mark.scenario("S-ROB-VALID")
async def test_api_each_lane_accepts_and_returns_its_rob_request(dispatch__env):
    """Every legal lane accepts once and answers with its own ROB-VALID.

    ACC-READY: acceptance is the same edge where io_fromRename_<lane>_valid
    and io_fromRename_<lane>_ready are both 1 (confirmed requirement).
    ROB-VALID: at that acceptance snapshot io_enqRob_req_<lane>_valid is 1 and
    every other lane's request valid is 0.  The expected map below is written
    from the request lane and the confirmed property, never from the DUT.
    """

    env = dispatch__env
    await env.reset()
    assert env.lanes == tuple(range(8)), (
        f"confirmed legal lane domain is 0..7, DUT exports {env.lanes}"
    )

    lanes = env.lanes
    tx = env.tx
    # Explicit legal peer state: ROB reports space, so acceptance is possible.
    env.set_peers({"io_enqRob_canAccept": 1})

    for lane in lanes:
        uid = 0x100 + lane
        request = build_request({"uid": uid, "lane": lane, "fu_type": 0})
        issued = await tx.issue(request)
        assert issued.request is request
        _assert_only_lane_presented(issued.snapshot, lanes, lane)
        assert env.ledger()["offered"] == lane + 1
        assert env.ledger()["accepted"] == lane

        accepted = await tx.accept(issued)
        assert accepted.request.lane == lane
        assert accepted.tick >= issued.tick
        assert accepted.snapshot.accepted_lane(lane) is True
        assert accepted.snapshot.from_rename_valid(lane) == 1
        assert accepted.snapshot.rename_ready(lane) == 1

        response = tx.response(accepted)
        expected = _expected_rob_valid(lanes, lane)
        # The API receipt must carry that same independent map...
        assert dict(response.expected) == expected
        # ...and the DUT answer at the acceptance edge must equal it.
        assert dict(response.observed) == expected

        ledger = env.ledger()
        assert ledger["offered"] == lane + 1
        assert ledger["accepted"] == lane + 1
        assert ledger["offered_not_accepted"] == 0

    settled = await tx.finish()
    expected_uids = tuple(0x100 + lane for lane in lanes)
    assert settled.accepted_uids == expected_uids
    assert dict(settled.ledger)["offered"] == len(lanes)
    assert dict(settled.ledger)["accepted"] == len(lanes)
    assert dict(settled.ledger)["offered_not_accepted"] == 0
    # Settlement is an audit: no later offer/accept may appear.
    assert env.ledger() == dict(settled.ledger)


@pytest.mark.api
@pytest.mark.scenario("S-ACC-BACKPRESSURE")
@pytest.mark.scenario("S-ACC-HOLD")
@pytest.mark.scenario("S-ROB-VALID")
async def test_api_backpressure_holds_one_offer_then_releases(dispatch__env):
    """A held offer must not fire or enqueue until canAccept is released.

    S-ACC-BACKPRESSURE: a valid lane with ready == 0 must not be counted as
    fired, and the next released edge must accept exactly that lane.
    S-ACC-HOLD: the presentation is held for the wait window without an extra
    acceptance.  ROB-VALID: no fired lane means io_enqRob_req_*_valid is 0 on
    every wait cycle.
    """

    env = dispatch__env
    await env.reset()
    lanes = env.lanes
    lane = 2
    uid = 0x240
    tx = env.tx
    env.set_peers({"io_enqRob_canAccept": 0})

    issued = await tx.issue(build_request({"uid": uid, "lane": lane, "fu_type": 0}))
    assert issued.snapshot.from_rename_valid(lane) == 1
    assert issued.snapshot.rename_ready(lane) == 0
    assert issued.snapshot.accepted_lane(lane) is False
    assert issued.accepted_at_issue is False
    # issue only presents: the offer is outstanding, never a claimed accept.
    ledger = env.ledger()
    assert ledger["offered"] == 1
    assert ledger["accepted"] == 0
    assert ledger["offered_not_accepted"] == 1

    # Two wait cycles under backpressure: valid stays, ready stays 0, and no
    # ROB request may be produced for any lane.
    for snapshot in await env.idle(2):
        assert snapshot.from_rename_valid(lane) == 1
        assert snapshot.rename_ready(lane) == 0
        assert snapshot.accepted_lane(lane) is False
        for other in lanes:
            assert snapshot.get(f"io_enqRob_req_{other}_valid") == 0, (
                f"lane {other} produced a ROB request while lane {lane} was "
                "not accepted"
            )
        assert env.ledger()["accepted"] == 0

    # Release the confirmed ROB capacity gate and settle the same offer.
    env.set_peers({"io_enqRob_canAccept": 1})
    accepted = await tx.accept(issued)
    assert accepted.snapshot.accepted_lane(lane) is True
    assert accepted.snapshot.from_rename_valid(lane) == 1
    assert accepted.snapshot.rename_ready(lane) == 1

    response = tx.response(accepted)
    expected = _expected_rob_valid(lanes, lane)
    assert dict(response.expected) == expected
    assert dict(response.observed) == expected

    settled = await tx.finish()
    assert settled.accepted_uids == (uid,)
    assert dict(settled.ledger)["offered"] == 1
    assert dict(settled.ledger)["accepted"] == 1
    assert dict(settled.ledger)["offered_not_accepted"] == 0
    assert env.ledger() == dict(settled.ledger)
