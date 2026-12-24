"""Environment self-checks against the real PipeGroupConnect DUT.

These tests exercise the environment's own interaction chain: legal driver,
held producer, same-edge monitor, Toffee Scoreboard comparison and the
independent model.  They are marked `selftest`+`envcheck` and never count as
DUT functional scenario credit.
"""

import pytest

from toffee import ScoreboardMismatch

from suites.backend.ctrl.testbenches.pipe_group_connect.env.transactions import CycleInputs, ModelState


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_accept_all_lanes_and_compare_identity(pipe_group_connect__env):
    """Empty egress accepts all eight lanes; payloads appear on the same edge."""
    env = pipe_group_connect__env
    env.reset()
    payloads = {lane: env.make_payload(lane, 0x100 + lane) for lane in range(8)}
    for lane in range(8):
        env.offer(lane, payloads[lane])

    snapshot = env.step()

    assert snapshot.out_valid_mask == 0xFF
    for lane in range(8):
        for name, value in payloads[lane].items():
            assert snapshot.out_bits[lane][name] == value
    assert env.mock.pending_mask == 0
    assert len(env.mock.accepted) == 8
    # The first valid response is the edge that latched the accepted payload.
    assert env.checker.first_response_lane is not None
    assert env.checker.first_response_cycle == env.cycle


def test_backpressure_holds_payload_until_ready(pipe_group_connect__env):
    """A pending lane is not accepted while canAcc is low and stays identical."""
    env = pipe_group_connect__env
    env.reset()
    first = env.offer(0, env.make_payload(0, 0xA0))
    env.step()
    assert first in env.mock.accepted
    assert env.snapshot.out_valid_mask == 0x01

    second = env.offer(1, env.make_payload(1, 0xB1))
    held_a = env.step()
    held_b = env.step()

    # validVec is non-zero and outAllFire is low, so canAcc is low.
    assert held_a.in_ready_mask == 0
    assert held_b.in_ready_mask == 0
    assert held_a.out_valid_mask == 0x01
    assert held_b.out_valid_mask == 0x01
    assert env.mock.pending(1).bits == second.bits
    assert second not in env.mock.accepted


def test_partial_ready_clears_only_the_ready_lane(pipe_group_connect__env):
    """Ready high clears a completed lane while the other lane keeps its data."""
    env = pipe_group_connect__env
    env.reset()
    env.offer(0, env.make_payload(0, 0x10))
    env.offer(2, env.make_payload(2, 0x30))
    accepted = env.step()
    assert accepted.out_valid_mask == 0x05

    env.set_ready(0x01)
    cleared = env.step()
    assert cleared.out_valid_mask == 0x04

    env.set_ready(0x04)
    done = env.step()
    assert done.out_valid_mask == 0x00
    assert env.mock.outstanding == ()


def test_reset_discards_latched_entries_without_replay(pipe_group_connect__env):
    """Reset is an environment recovery: valid clears and nothing is replayed."""
    env = pipe_group_connect__env
    env.reset()
    env.offer(3, env.make_payload(3, 0x33))
    latched = env.step()
    assert latched.out_valid_mask == 0x08

    after = env.reset()

    assert after.out_valid_mask == 0x00
    assert env.mock.outstanding == ()
    assert env.mock.accepted and env.mock.cancelled == []


def test_single_field_error_fails_at_the_comparison_point(pipe_group_connect__env):
    """One flipped expected bit must raise ScoreboardMismatch, not a setup error."""
    env = pipe_group_connect__env
    env.reset()
    payload = env.make_payload(0, 0xC0DE)
    env.offer(0, payload)
    snapshot = env.step()
    assert snapshot.out_valid_mask == 0x01

    expected = env.model.snapshot()
    assert expected.valid[0] == 1
    bad_bits = dict(expected.bits[0])
    field = next(iter(bad_bits))
    bad_bits[field] ^= 1
    wrong = ModelState(
        valid=tuple(expected.valid),
        bits=(bad_bits,) + tuple(expected.bits[1:]),
    )

    with pytest.raises(ScoreboardMismatch):
        env.checker.check_state(wrong, snapshot, env.cycle)


def test_wrong_lane_identity_fails_at_the_comparison_point(pipe_group_connect__env):
    """Swapping two lanes' payloads must be rejected as an identity mismatch."""
    env = pipe_group_connect__env
    env.reset()
    env.offer(0, env.make_payload(0, 0x11))
    env.offer(1, env.make_payload(1, 0x22))
    snapshot = env.step()
    assert snapshot.out_valid_mask == 0x03

    expected = env.model.snapshot()
    # Keep every lane's own field set (lane 0 has one extra field) and move one
    # shared field's value between lanes, so only the identity mapping is wrong.
    swapped = [dict(bits) for bits in expected.bits]
    field = env.egress_fields[1][0]
    lane0_value, lane1_value = swapped[0][field], swapped[1][field]
    if lane0_value == lane1_value:
        lane1_value ^= 1
    swapped[0][field], swapped[1][field] = lane1_value, lane0_value
    wrong = ModelState(valid=tuple(expected.valid), bits=tuple(swapped))

    with pytest.raises(ScoreboardMismatch):
        env.checker.check_state(wrong, snapshot, env.cycle)


def test_second_claim_of_the_same_lane_is_released_on_drain(pipe_group_connect__env):
    """Two sequential uids on one physical lane are accepted in order."""
    env = pipe_group_connect__env
    env.reset()
    lane = 5
    first = env.offer(lane, env.make_payload(lane, 0x51))
    env.step()
    assert env.mock.pending(lane) is None
    second = env.offer(lane, env.make_payload(lane, 0x52))

    env.set_ready(0x01 << lane)
    env.step()
    env.step()

    accepted = [record.uid for record in env.mock.accepted]
    assert accepted == [first.uid, second.uid]
    assert env.mock.outstanding == ()


def test_flush_kills_the_latched_entry_without_new_response(pipe_group_connect__env):
    """flush clears valid; it never fabricates a completion response."""
    env = pipe_group_connect__env
    env.reset()
    env.offer(6, env.make_payload(6, 0x66))
    env.step()
    assert env.snapshot.out_valid_mask == 0x40

    env.set_flush(1)
    flushed = env.step()
    env.set_flush(0)
    idle = env.step()

    assert flushed.out_valid_mask == 0x00
    assert idle.out_valid_mask == 0x00
    assert env.mock.outstanding == ()


@pytest.mark.modelcheck
def test_independent_model_transitions_without_the_dut():
    """The oracle's accept/hold/clear algebra is checked without a DUT."""
    from suites.backend.ctrl.testbenches.pipe_group_connect.env.model import PipeModel

    fields = tuple((f"f{index}", f"g{index}") for index in range(8))
    model = PipeModel(fields)

    def cycle(in_valid, in_bits, ready, all_fire=0, flush=0, reset=0):
        return CycleInputs(
            reset=reset,
            flush=flush,
            out_all_fire=all_fire,
            in_valid=tuple(in_valid),
            in_bits=in_bits,
            out_ready=tuple(ready),
        )

    first_bits = tuple({name: index + 1 for name in lane} for index, lane in enumerate(fields))
    first = cycle([1, 0, 1, 0, 0, 0, 0, 0], first_bits, [0] * 8)
    state = model.next_state(first)
    model.apply(state)
    assert state.valid == (1, 0, 1, 0, 0, 0, 0, 0)
    assert state.bits[0] == first_bits[0]
    assert state.bits[2] == first_bits[2]

    # validVec is non-empty and allFire is low: canAcc is low, so no new accept.
    second = cycle([1, 0, 1, 0, 0, 0, 0, 0], first_bits, [1, 0, 0, 0, 0, 0, 0, 0])
    state = model.next_state(second)
    model.apply(state)
    assert state.valid == (0, 0, 1, 0, 0, 0, 0, 0)
    assert state.bits[2] == first_bits[2]

    # A legal all-fire replaces/clears on the same edge.
    third = cycle([0] * 8, tuple({name: 0 for name in lane} for lane in fields),
                  [1] * 8, all_fire=1)
    state = model.next_state(third)
    model.apply(state)
    assert state.valid == (0,) * 8
