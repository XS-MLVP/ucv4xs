"""Real-native base transaction API tests for PipeGroupConnect (stage 9).

All transactions go through the environment API only:

* env.offer(...)         -> traceable request record (emission);
* env.accepted           -> per-lane acceptance ledger;
* env.first_response     -> first valid egress response (lane, cycle);
* env.run_until_idle() + env.is_idle / env.ledger() -> completion.

The tests never write a physical pin and never call dut.Step themselves;
env.step is the single promoter.  Expected values come from the offered input
(an independent fixed answer) and from env.model (the independent expected
state machine); they are never derived from the observed output.

Illegal-domain inputs must fail at the API boundary with an EnvContractError
subclass, not with a setup error, and must never be silently zero-filled or
silently dropped.
"""

import pytest

from suites.backend.ctrl.testbenches.pipe_group_connect.env.transactions import EnvContractError


pytestmark = [pytest.mark.api]


@pytest.mark.scenario("SC-LATCH-SINGLE")
def test_single_lane_offer_accept_response_completion(pipe_group_connect__env):
    """One lane: offer -> accepted -> response -> completion with independent expected."""
    env = pipe_group_connect__env
    env.reset()
    assert env.is_idle

    payload = env.make_payload(0, 0x5A5A)
    handle = env.offer(0, payload)

    # Emission: a traceable record carrying the physical lane identity.
    assert handle.lane == 0
    assert isinstance(handle.uid, int)
    assert env.offered == (handle,)
    assert env.outstanding == (handle,)

    env.set_ready(0x01)
    response_edge = env.step()

    # Acceptance: the per-lane ledger retires exactly this request.
    assert env.accepted == (handle,)
    assert env.accepted[0].lane == 0
    assert env.outstanding == ()

    # Response: the first valid egress is this lane on this cycle.
    response = env.first_response
    assert response is not None
    assert response.lane == 0
    assert response.cycle == env.cycle
    assert env.ledger()["first_response"] == response

    # Independent expected: env.model plus the fixed offered payload.
    expected = env.model.snapshot()
    assert expected.valid[0] == 1
    assert response_edge.out_valid[0] == expected.valid[0]
    assert response_edge.out_bits[0] == expected.bits[0]
    assert response_edge.out_bits[0] == payload

    # Completion: obligations are settled and the ledger balances.
    env.set_ready(0x01)
    env.run_until_idle()
    assert env.is_idle
    assert env.outstanding == ()
    ledger = env.ledger()
    assert ledger["offered"] == 1
    assert ledger["accepted"] == 1
    assert ledger["cancelled"] == 0
    assert ledger["outstanding"] == 0
    assert ledger["accepted_lanes"] == (0,)


@pytest.mark.scenario("SC-LATCH-MULTI")
def test_accepted_ledger_keeps_per_lane_identity(pipe_group_connect__env):
    """Two lanes keep their own accepted record and independently expected payload."""
    env = pipe_group_connect__env
    env.reset()
    lane_a, lane_b = 1, 6
    payload_a = env.make_payload(lane_a, 0xA1)
    payload_b = env.make_payload(lane_b, 0xB6)
    handle_a = env.offer(lane_a, payload_a)
    handle_b = env.offer(lane_b, payload_b)

    env.set_ready((1 << lane_a) | (1 << lane_b))
    edge = env.step()

    accepted = {record.lane: record for record in env.accepted}
    assert set(accepted) == {lane_a, lane_b}
    assert accepted[lane_a] == handle_a
    assert accepted[lane_b] == handle_b
    assert env.outstanding == ()

    expected = env.model.snapshot()
    for lane, payload in ((lane_a, payload_a), (lane_b, payload_b)):
        assert expected.valid[lane] == 1
        assert edge.out_valid[lane] == expected.valid[lane]
        assert edge.out_bits[lane] == payload
        assert edge.out_bits[lane] == expected.bits[lane]

    env.run_until_idle()
    assert env.is_idle
    assert env.outstanding == ()


def test_illegal_domain_inputs_raise_at_api_boundary(pipe_group_connect__env):
    """Every legal-domain violation is an EnvContractError at the API edge."""
    env = pipe_group_connect__env
    env.reset()
    payload = env.make_payload(0, 0x1234)

    # Lane index out of range.
    with pytest.raises(EnvContractError):
        env.offer(8, payload)
    with pytest.raises(EnvContractError):
        env.offer(-1, payload)
    with pytest.raises(EnvContractError):
        env.make_payload(8, 0)

    # Missing and unknown payload fields are not silently fixed up.
    missing = dict(payload)
    missing.pop(next(iter(missing)))
    with pytest.raises(EnvContractError):
        env.offer(0, missing)
    extra = dict(payload)
    extra["__not_a_payload_field__"] = 1
    with pytest.raises(EnvContractError):
        env.offer(0, extra)

    # Ready mask outside the eight lanes.
    with pytest.raises(EnvContractError):
        env.set_ready(0x100)
    with pytest.raises(EnvContractError):
        env.set_ready(-1)

    # flush / outAllFire / reset levels are strict 0/1, never masked.
    with pytest.raises(EnvContractError):
        env.set_flush(2)
    with pytest.raises(EnvContractError):
        env.set_all_fire(2)
    with pytest.raises(EnvContractError):
        env.reset(0)

    # No illegal request reached the producer ledger.
    assert env.offered == ()
    assert env.outstanding == ()

    # The legal values stay usable after the rejected calls.
    env.set_ready(0xFF)
    env.set_flush(0)
    env.set_all_fire(0)


def test_driver_payload_boundary_rejects_bad_shapes(pipe_group_connect__env):
    """The single pin writer rejects bad payload shapes before any pin write."""
    env = pipe_group_connect__env
    env.reset()
    payload = env.make_payload(1, 0x99)

    extra = dict(payload)
    extra["__bogus__"] = 1
    with pytest.raises(EnvContractError):
        env.driver.drive_payload(1, extra)

    missing = dict(payload)
    missing.pop(next(iter(missing)))
    with pytest.raises(EnvContractError):
        env.driver.drive_payload(1, missing)

    with pytest.raises(EnvContractError):
        env.driver.drive_payload(8, payload)
