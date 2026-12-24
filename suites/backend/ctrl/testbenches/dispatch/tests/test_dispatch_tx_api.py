"""Minimal legal-transaction coverage for the stable Dispatch transaction API.

These are facility self-checks for the API contract, not full functional credit:
one spec-legal single-lane uop is issued, accepted, answered and settled; caller
fields outside the confirmed legal domain are rejected before any pin is
written; and finish refuses to hide an unaccepted offer.  The multi-cycle,
multi-lane S-ACC-READY-NORMAL scenario is not claimed here.

Expected values come from the confirmed contracts, never from a DUT read:
acceptance is the same-edge valid && ready definition (ACC-READY), and the
accepted uop's ROB enqueue answer is io_enqRob_req_n_valid == firedVec
(ROB-VALID).  The expected map is built from the caller's lane only.
"""

import pytest

from suites.backend.ctrl.testbenches.dispatch.env import (
    DispatchEnvError,
    TransactionRequest,
    TransactionRequestError,
    build_request,
)


def _first_lane(env):
    assert env.lanes, "environment exposes no real rename lane"
    return env.lanes[0]


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_issue_accept_response_finish_minimal_legal(dispatch__env):
    """One legal uop: issue is presentation only; accept/response/finish settle."""

    env = dispatch__env
    await env.reset()
    lane = _first_lane(env)
    tx = env.tx
    assert tx is env.tx, "the transaction surface must be stable per environment"

    # Explicit legal peer state: acceptance needs the downstream ROB to report
    # space.  Default levels are backpressure, not a DUT failure.
    env.set_peers({"io_enqRob_canAccept": 1})

    request = build_request({"uid": 0x40, "lane": lane, "fu_type": 0})
    assert request.lane in env.lanes

    issued = await tx.issue(request)
    # issue boundary: the payload is presented; no acceptance is claimed yet.
    assert issued.request is request
    assert issued.snapshot.from_rename_valid(lane) == 1
    assert issued.accepted_at_issue == issued.snapshot.accepted_lane(lane)
    assert env.ledger()["offered"] == 1
    assert env.ledger()["accepted"] == 0

    accepted = await tx.accept(issued)
    # accept boundary: the returned snapshot is exactly the valid && ready edge.
    assert accepted.request is request
    assert accepted.snapshot.accepted_lane(lane) is True
    assert accepted.tick >= issued.tick
    ledger = env.ledger()
    assert ledger["accepted"] == 1
    assert ledger["offered_not_accepted"] == 0

    response = tx.response(accepted)
    # Independent expected: derived from the request lane only, never the DUT.
    assert response.expected[f"io_enqRob_req_{lane}_valid"] == 1
    for other in env.lanes:
        if other != lane:
            assert response.expected[f"io_enqRob_req_{other}_valid"] == 0
    # Observed answer at the acceptance edge must equal the oracle map.
    assert response.observed[f"io_enqRob_req_{lane}_valid"] == 1

    settled = await tx.finish()
    assert settled.accepted_uids == (0x40,)
    assert settled.ledger["offered"] == 1
    assert settled.ledger["accepted"] == 1
    assert settled.ledger["offered_not_accepted"] == 0

    # finish boundary: no extra offer/accept may appear after settlement.
    assert env.ledger() == dict(settled.ledger)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_illegal_caller_fields_rejected_before_any_pin_write(dispatch__env):
    """Unknown/missing/out-of-domain fields raise; nothing is zero-filled."""

    env = dispatch__env
    before = dict(env.ledger())
    illegal = [
        ({"uid": 1, "lane": 0, "fuType": 0}, "fuType"),          # unknown key
        ({"uid": 1, "fu_type": 0}, "lane"),                      # missing key
        ({"lane": 0, "fu_type": 0}, "uid"),                      # missing key
        ({"uid": 1, "lane": 8, "fu_type": 0}, "lane"),           # only 8 lanes
        ({"uid": 1, "lane": -1, "fu_type": 0}, "lane"),
        ({"uid": 1, "lane": 0, "fu_type": -1}, "fu_type"),
        ({"uid": 1, "lane": 0, "fu_type": 1 << 32}, "fu_type"),  # 32-bit cap
        ({"uid": -1, "lane": 0, "fu_type": 0}, "uid"),
        ({"uid": True, "lane": 0, "fu_type": 0}, "uid"),         # bool is not int
        ({"uid": 1.0, "lane": 0, "fu_type": 0}, "uid"),
        ({"uid": 1, "lane": 0, "fu_type": "0"}, "fu_type"),
    ]
    for fields, field_name in illegal:
        with pytest.raises(TransactionRequestError) as caught:
            build_request(fields)
        assert field_name in str(caught.value), (fields, str(caught.value))

    # No rejected request may have reached the driver or the ledger.
    assert env.ledger() == before
    assert env.ledger()["offered"] == 0
    assert env.ledger()["accepted"] == 0

    # Boundary values inside the confirmed domain are legal in the builder;
    # building a request does not drive the DUT.
    legal = build_request(
        {"uid": (1 << 63) - 1, "lane": 7, "fu_type": (1 << 32) - 1}
    )
    assert legal.lane == 7
    assert legal.fu_type == (1 << 32) - 1
    assert TransactionRequest(uid=0, lane=0, fu_type=0).lane == 0

    # Direct construction is validated too, not only the mapping path.
    with pytest.raises(TransactionRequestError):
        TransactionRequest(uid=0, lane=8, fu_type=0)

    settled = await env.tx.finish()
    assert settled.ledger["offered"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_finish_refuses_unaccepted_issue(dispatch__env):
    """An issued offer is an obligation; finish must not clear or hide it."""

    env = dispatch__env
    await env.reset()
    lane = _first_lane(env)
    tx = env.tx
    env.set_peers({"io_enqRob_canAccept": 1})

    issued = await tx.issue({"uid": 0x50, "lane": lane, "fu_type": 0})
    assert env.ledger()["offered"] == 1
    # issue alone never records acceptance, even when the edge already fires.
    assert env.ledger()["accepted"] == 0

    with pytest.raises(DispatchEnvError) as outstanding:
        await tx.finish()
    assert "0x50" in str(outstanding.value) or "80" in str(outstanding.value), (
        f"finish diagnostic must name the unaccepted uid; got: {outstanding.value}"
    )
    # The refusal must not have cleared the offer.
    assert env.ledger()["offered"] == 1

    accepted = await tx.accept(issued)
    assert accepted.snapshot.accepted_lane(lane) is True
    settled = await tx.finish()
    assert settled.ledger["offered_not_accepted"] == 0
    assert settled.accepted_uids == (0x50,)
