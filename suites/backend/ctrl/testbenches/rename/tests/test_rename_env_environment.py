"""Environment self-check for the Rename transaction fixture (stages 8.6/8.7).

Every test here is marked `selftest` and `envcheck`: it proves that the
environment lifecycle, single driver, same-edge monitor, acceptance observation
and direct egress compare chain actually run against the real native DUT. It is
not a functional scenario credit and does not replace the later model-based
scenarios.

The legal control offers one eight-lane compressed group right after the fixture
reset, with all four free lists untouched and io_out_0_ready=1. The checker
compares only the unconditional pass-through egress fields plus the documented
SSIT mapping; every computed field is recorded as deferred.

The negative controls inject one error each at the promised comparison/complete
checkpoint:

* wrong field        - one compared pass-through value is corrupted;
* wrong identity     - lane 0's expected answer is compared to lane 1's snapshot;
* zero acceptance    - the group result is marked not accepted;
* accepted, no reply - an accepted lane has io_out_i_valid cleared;
* unexpected reply   - a lane that was not offered still shows io_out_i_valid=1.

Each negative control must be rejected by the specific assertion, not masked by
a setup error, so the selftest module as a whole still passes.
"""

import pytest

from suites.backend.ctrl.testbenches.rename.env.environment import (
    DIRECT_PASS_THROUGH_FIELDS,
    DEFERRED_EGRESS_FIELDS,
    CycleObservation,
    OfferResult,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


# Control fields that must stay legal for an eight-lane integer-destination
# group. They are still driven so the snapshot covers every lane field.
_CONTROL = {
    "rfWen": 1,
    "fpWen": 0,
    "vecWen": 0,
    "v0Wen": 0,
    "vlWen": 0,
    "v0Ren": 0,
    "vlRen": 0,
    "isMove": 0,
    "numWB": 1,
    "isJ": 0,
    "isJr": 0,
    "srcType_0": 1,
    "srcType_1": 0,
    "srcType_2": 0,
    "selImm": 0,
    "simple": 0,
    "dirtyVs": 0,
    "flushPipe": 0,
    "vtype_illegal": 0,
    "oldVType_illegal": 0,
}


def _mask(width):
    return (1 << width) - 1


def _payload(env, lane):
    """One legal lane payload covering every pass-through and deferred field."""
    payload = {}
    for field in DIRECT_PASS_THROUGH_FIELDS:
        spec = env.binding.specs["io_in_0_bits_%s" % field]
        value = _CONTROL.get(field, lane + 1)
        payload[field] = int(value) & _mask(spec.width)
    payload.update(_CONTROL)
    payload["fuType"] = 0x40 + lane
    payload["fuOpType"] = 3 * lane
    payload["instr"] = 0x1000 + lane
    payload["imm"] = 0x2000 + lane
    payload["ldest"] = lane
    payload["uopIdx"] = lane
    payload["firstUop"] = 1 if lane == 0 else 0
    payload["lastUop"] = 1 if lane == 7 else 0
    for field, value in list(payload.items()):
        spec = env.binding.specs.get("io_in_0_bits_%s" % field)
        if spec is not None:
            payload[field] = int(value) & _mask(spec.width)
    return payload


def _group(env):
    lanes = {lane: _payload(env, lane) for lane in range(8)}
    ssit = {
        lane: {
            "valid": 1 if lane % 2 == 0 else 0,
            "strict": 1 if lane % 3 == 0 else 0,
            "ssid": (lane * 9 + 1) & 0x3F,
        }
        for lane in range(8)
    }
    return lanes, ssit


# ---------------------------------------------------------------------------
# Snapshot / result helpers for the synthetic negative controls
# ---------------------------------------------------------------------------


def _materialize(value):
    """Turn a sampled BundleValue into a plain name -> int dict."""
    return {name: int(getattr(node, "value", node)) for name, node in value.items()}


def _clone(observation, *, inputs=None, outputs=None):
    """Copy a real snapshot and override individual input/output leaves."""
    data = {
        "tick": observation.tick,
        "inputs": _materialize(observation.inputs),
        "in_ready": _materialize(observation.in_ready),
        "outputs": _materialize(observation.outputs),
        "ssit": _materialize(observation.ssit),
    }
    if inputs:
        data["inputs"].update(inputs)
    if outputs:
        data["outputs"].update(outputs)
    return CycleObservation(**data)


def _result(observation, lanes, ssit, *, accepted=True, attempts=1):
    return OfferResult(
        observation=observation,
        accepted=accepted,
        attempts=attempts,
        lanes=lanes,
        ssit=ssit,
    )


async def _accepted_group(env):
    lanes, ssit = _group(env)
    result = await env.offer(lanes, ssit=ssit, max_cycles=4)
    assert result.accepted, "legal eight-lane group was not accepted"
    return result


# ---------------------------------------------------------------------------
# Positive control
# ---------------------------------------------------------------------------


async def test_legal_eight_lane_group_is_accepted_and_compared(rename__env):
    env = rename__env
    lanes, ssit = _group(env)
    result = await env.offer(lanes, ssit=ssit, max_cycles=4)
    assert result.accepted, "legal eight-lane group was not accepted"
    assert result.attempts >= 1
    assert result.accepted_lanes == tuple(range(8))
    assert env.observations >= 1

    observation = result.observation
    assert observation.tick >= 0
    for lane in range(8):
        assert observation.input_value("io_in_%d_valid" % lane) == 1
        assert observation.ready_value("io_in_%d_ready" % lane) == 1
        assert observation.output_value("io_out_%d_valid" % lane) == 1
        # Every offered lane's independent expected answer must equal the
        # same-edge snapshot before the scoreboard is asked to compare it.
        expected = env.checker.expected_lane(result.lanes[lane], result.ssit[lane])
        actual = env.checker.actual_lane(observation, lane)
        assert expected == actual, "lane %d pass-through/SSIT mismatch" % lane

    report = env.checker.check_group(result)
    assert report.lanes_checked == tuple(range(8))
    assert report.field_count == len(DIRECT_PASS_THROUGH_FIELDS) + 3
    assert "pdest" in report.deferred_fields
    assert "srcType_0" in report.deferred_fields
    assert "imm" in report.deferred_fields
    assert tuple(report.deferred_fields) == DEFERRED_EGRESS_FIELDS

    # A following idle edge must not keep or invent an egress response. This is
    # the no-duplicate-response side of the completion path.
    idle = await env.step()
    assert idle.accepted_lanes() == ()
    for lane in range(8):
        assert idle.output_value("io_out_%d_valid" % lane) == 0


# ---------------------------------------------------------------------------
# Negative controls: comparison path
# ---------------------------------------------------------------------------


async def test_direct_compare_rejects_a_corrupted_field(rename__env):
    env = rename__env
    result = await _accepted_group(env)

    expected = env.checker.expected_lane(result.lanes[0], result.ssit[0])
    actual = env.checker.actual_lane(result.observation, 0)
    assert expected == actual

    actual["ldest"] = (actual["ldest"] + 1) & _mask(
        env.binding.specs["io_out_0_bits_ldest"].width
    )
    with pytest.raises(AssertionError):
        env.checker.scoreboard.check(expected=expected, actual=actual)


async def test_direct_compare_rejects_wrong_lane_identity(rename__env):
    env = rename__env
    result = await _accepted_group(env)

    expected_lane0 = env.checker.expected_lane(result.lanes[0], result.ssit[0])
    actual_lane1 = env.checker.actual_lane(result.observation, 1)
    # The two lanes carry distinct payloads, so the wrong identity must differ
    # before the scoreboard is even consulted.
    assert expected_lane0 != actual_lane1
    with pytest.raises(AssertionError):
        env.checker.scoreboard.check(expected=expected_lane0, actual=actual_lane1)


# ---------------------------------------------------------------------------
# Negative controls: completion path
# ---------------------------------------------------------------------------


async def test_checker_rejects_zero_acceptance(rename__env):
    env = rename__env
    result = await _accepted_group(env)
    rejected = _result(
        result.observation,
        result.lanes,
        result.ssit,
        accepted=False,
        attempts=4,
    )
    with pytest.raises(AssertionError, match="not accepted"):
        env.checker.check_group(rejected)


async def test_checker_rejects_accepted_lane_without_response(rename__env):
    env = rename__env
    result = await _accepted_group(env)
    dropped = _clone(result.observation, outputs={"io_out_0_valid": 0})
    group = _result(dropped, result.lanes, result.ssit)
    with pytest.raises(AssertionError, match="no first valid response"):
        env.checker.check_group(group)


async def test_checker_rejects_unexpected_response_on_unoffered_lane(rename__env):
    env = rename__env
    result = await _accepted_group(env)
    lanes = {lane: payload for lane, payload in result.lanes.items() if lane != 0}
    ssit = {lane: payload for lane, payload in result.ssit.items() if lane != 0}
    # Lane 0 is no longer offered (input valid low) yet still shows a response.
    spurious = _clone(result.observation, inputs={"io_in_0_valid": 0})
    group = _result(spurious, lanes, ssit)
    with pytest.raises(AssertionError, match="not offered but produced"):
        env.checker.check_group(group)
