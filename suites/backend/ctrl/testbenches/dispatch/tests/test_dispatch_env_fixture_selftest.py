"""Positive/negative self-checks for the Dispatch environment facility.

These tests exercise the *facility*: same-edge sampling, the acceptance
definition (uop valid && ready on one edge), the caller-supplied comparison
chain and the bounded completion/audit path.  They are marked selftest and
envcheck and are not DUT functional credit.

Positive control: reset -> real idle snapshots -> real leaf read -> legal
offer accepted -> ledger increments -> finish audit.

Negative control: sampling is first proven to work, then one deliberately wrong
expected value is injected into the real DispatchChecker and must be recognised
at the comparison point; a missing leaf must raise DispatchEnvError instead of
being silently defaulted to zero.
"""

import pytest

from suites.backend.ctrl.testbenches.dispatch.env import (
    DispatchAcceptance,
    DispatchChecker,
    DispatchEnvError,
    DispatchOffer,
)


def _lane(env):
    lanes = env.lanes
    assert lanes, "environment exposes no real rename lane"
    return lanes[0]


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_positive_sampling_acceptance_and_finish(dispatch__env):
    """Legal control: sampling, acceptance evaluation, comparison and audit."""

    env = dispatch__env
    lane = _lane(env)
    await env.reset()

    before = env.ledger()
    assert before["offered"] == 0
    assert before["accepted"] == 0

    snapshots = await env.idle(2)
    assert len(snapshots) == 2
    first, second = snapshots
    assert second.tick > first.tick, "each idle edge yields a new snapshot tick"

    # Known real leaves of the acceptance handshake.
    valid = second.get(f"io_fromRename_{lane}_valid")
    ready = second.get(f"io_fromRename_{lane}_ready")
    assert valid in (0, 1)
    assert ready in (0, 1)
    # accepted_lane must be exactly the same-edge conjunction, not a guess.
    assert second.accepted_lane(lane) == bool(valid and ready)
    # Idle is the environment's guarantee that no uop valid is presented.
    for other in env.lanes:
        assert second.get(f"io_fromRename_{other}_valid") == 0
    assert second.accepted_lane(lane) is False

    # A reachable legal offer: request built by the caller, not from the DUT.
    # Acceptance also needs the real downstream ROB to report space; that is a
    # standing peer input the environment must let the test drive explicitly.
    env.set_peers({"io_enqRob_canAccept": 1})
    request = DispatchOffer(uid=0x40, lane=lane, fu_type=0)
    observed = await env.offer(uid=request.uid, lane=request.lane,
                               fu_type=request.fu_type, max_cycles=32)
    assert observed.accepted is True
    assert observed.tick > second.tick
    assert observed.snapshot.accepted_lane(lane) is True
    # Real comparison chain: expected identity comes from the caller request.
    env.checker.check_acceptance(request, observed)

    after = env.ledger()
    assert after["offered"] == before["offered"] + 1
    assert after["accepted"] == before["accepted"] + 1
    assert after["offered_not_accepted"] == 0

    final = await env.finish(observe_cycles=1)
    assert final["offered"] == 1
    assert final["accepted"] == 1
    assert final["offered_not_accepted"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_negative_single_error_recognised_at_comparison_point(dispatch__env):
    """One injected error per check; each must fail at its promised point."""

    env = dispatch__env
    lane = _lane(env)
    await env.reset()
    snap = (await env.idle(1))[0]

    # Sampling is proven to work *before* any error is injected, so a later
    # exception cannot be excused as a setup/connection failure.
    real_ready = snap.get(f"io_fromRename_{lane}_ready")
    assert real_ready in (0, 1)
    assert snap.values, "same-edge snapshot must contain real leaves"

    checker = DispatchChecker("dispatch.envcheck")

    # 1) Single wrong field: 0xDEAD can never equal a 1-bit ready leaf.
    injected_field = f"io_fromRename_{lane}_ready"
    with pytest.raises(Exception) as field_error:
        checker.check_fields(
            expected={injected_field: 0xDEAD},
            actual=snap.values,
        )
    err = field_error.value
    assert not isinstance(err, DispatchEnvError), (
        "a wrong expected value must fail in the comparison, not in env setup"
    )
    assert not isinstance(err, (TypeError, KeyError, AttributeError, NameError))
    message = f"{type(err).__name__}: {err}"
    assert injected_field in message or "57005" in message or "0xDEAD" in message.upper(), (
        f"mismatch must name the injected field/value; got: {message}"
    )

    # 2) Single wrong identity: observed uid differs from the offered one.
    offer = DispatchOffer(uid=0x41, lane=lane, fu_type=0)
    wrong = DispatchAcceptance(
        uid=0x42,
        lane=lane,
        fu_type=0,
        accepted=True,
        tick=snap.tick,
        snapshot=snap,
    )
    with pytest.raises(Exception) as identity_error:
        checker.check_acceptance(offer, wrong)
    err2 = identity_error.value
    assert not isinstance(err2, DispatchEnvError)
    assert str(err2), "identity mismatch must carry a diagnostic"

    # 3) Missing leaf must raise DispatchEnvError, never be defaulted to zero.
    with pytest.raises(DispatchEnvError) as missing:
        snap.get("io_this_leaf_does_not_exist")
    assert "io_this_leaf_does_not_exist" in str(missing.value)

    # The facility must still settle cleanly: no offer was made.
    final = await env.finish()
    assert final["offered"] == 0
    assert final["accepted"] == 0
