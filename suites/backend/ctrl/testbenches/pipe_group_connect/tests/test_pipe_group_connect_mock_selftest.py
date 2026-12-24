"""Upstream producer (Mock) self-checks and legal-domain controls.

The producer stand-in may only drive ingress valid/bits, must hold an offered
payload until the DUT accepts it, and must reject an illegal all-fire request
instead of turning it into a DUT PASS/FAIL.  These checks are marked
`selftest`+`mockcheck`.
"""

import pytest

from suites.backend.ctrl.testbenches.pipe_group_connect.env.mock import MockContractError, UpstreamMock
from suites.backend.ctrl.testbenches.pipe_group_connect.env.transactions import IllegalAllFireError


pytestmark = [pytest.mark.selftest, pytest.mark.mockcheck]


def test_all_fire_requires_every_egress_lane_complete():
    """A high request is legal only with all eight valid&ready lanes."""
    assert UpstreamMock.all_fire_request(0, 0x00, 0x00) == 0
    assert UpstreamMock.all_fire_request(1, 0xFF, 0xFF) == 1
    with pytest.raises(IllegalAllFireError):
        UpstreamMock.all_fire_request(1, 0xFF, 0x00)
    with pytest.raises(IllegalAllFireError):
        UpstreamMock.all_fire_request(1, 0x7F, 0xFF)


def test_illegal_all_fire_probe_is_an_environment_error(pipe_group_connect__env):
    """An illegal probe is rejected before it can be counted as a DUT result."""
    env = pipe_group_connect__env
    env.reset()
    env.set_ready(0xFF)
    env.set_all_fire(1)

    with pytest.raises(IllegalAllFireError):
        env.step()

    # No edge was advanced and no DUT result was recorded for the probe.
    assert env.snapshot.out_valid_mask == 0x00


def test_duplicate_offer_on_one_lane_is_rejected(pipe_group_connect__env):
    env = pipe_group_connect__env
    env.reset()
    env.offer(2, env.make_payload(2, 0x01))
    with pytest.raises(MockContractError):
        env.offer(2, env.make_payload(2, 0x02))


def test_offer_is_held_unchanged_while_not_accepted(pipe_group_connect__env):
    env = pipe_group_connect__env
    env.reset()
    # Occupy lane 0 so validVec is non-empty and outAllFire is low.
    env.offer(0, env.make_payload(0, 0x10))
    env.step()

    pending = env.offer(4, env.make_payload(4, 0x44))
    valid_before, bits_before = env.mock.vectors()
    env.step()
    valid_after, bits_after = env.mock.vectors()

    assert (valid_before[4], bits_before[4]) == (1, pending.bits)
    assert (valid_after[4], bits_after[4]) == (1, pending.bits)
    assert env.mock.pending(4) is not None
    assert pending not in env.mock.accepted


def test_accepting_a_lane_without_an_offer_is_rejected(pipe_group_connect__env):
    env = pipe_group_connect__env
    with pytest.raises(MockContractError):
        env.mock.on_edge((0,))


def test_on_edge_retires_only_accepted_lanes(pipe_group_connect__env):
    env = pipe_group_connect__env
    env.reset()
    first = env.offer(1, env.make_payload(1, 0x71))
    second = env.offer(3, env.make_payload(3, 0x73))
    env.step()

    assert env.mock.pending(1) is None
    assert env.mock.pending(3) is None
    assert [record.uid for record in env.mock.accepted] == [first.uid, second.uid]
