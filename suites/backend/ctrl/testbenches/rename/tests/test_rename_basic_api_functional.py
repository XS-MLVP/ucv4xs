"""Real-DUT basic transaction API scenarios (stage 12).

Scope
-----
Every test here is marked `api` and drives the real `DUTRename` through the
stage-9 `request()` / `emit()` API. No test writes a pin directly and no test
calls `Step()` while the environment's Execution is open. The single
`@pytest.mark.scenario` tag on each node declares the association with an
existing scenario of `docs/spec/verification/Rename.md`; the tag alone is not
evidence, the assertions below establish the actual driving, sampling and
comparison.

Scenario -> independent oracle
------------------------------
* S-ING-01  One compressed group with all eight lanes valid (srcType classes
  mixed, ldest 0..7), four free lists idle, LSQ canAccept high and
  `io_out_0_ready=1`. Independent expected: the input history itself -- every
  accepted lane must answer with its own pass-through payload -- plus the
  documented `io_in_i_ready = ~io_in_0_valid | canOut` acceptance contract.
  Completion: eight lane handshakes, eight first responses on the same edge,
  no response from a lane that was not offered, and no leftover response on the
  next idle edge.
* S-EGR-02  Three SSIT sub-cases (valid=0; valid=1 strict=0; valid=1 strict=1)
  with ssid 0x00, 0x2A and the 0x3F endpoint. Independent expected: the
  documented mapping `storeSetHit=ssit_valid`,
  `loadWaitStrict=ssit_strict & ssit_valid`, `ssid=ssit_ssid`, taken from the
  SSIT input history; the 0x3F endpoint makes a left shift or truncation
  observable.

What this module does not claim
-------------------------------
* Computed egress fields (pdest/psrc/psrcVl/robIdx/compression/move/imm and the
  auxiliary trace fields) stay in `DEFERRED_EGRESS_FIELDS`; no reference model
  exists yet, so they are not compared and no scenario that needs them is
  claimed here.
* These are targeted API nodes, not a full functional regression, not a
  coverage sign-off, and not proof of the whole DUT.
"""

import pytest

from suites.backend.ctrl.testbenches.rename.env.environment import DIRECT_PASS_THROUGH_FIELDS, DEFERRED_EGRESS_FIELDS
from suites.backend.ctrl.testbenches.rename.env.transaction import LANES

#: Control fields for one legal integer-destination uop. blank() already
#: supplies every declared lane field at its legal zero; these overrides keep
#: the uop a real integer write and remove accidental group bypasses.
_CONTROL = {
    "rfWen": 1,
    "fpWen": 0,
    "vecWen": 0,
    "v0Wen": 0,
    "vlWen": 0,
    "v0Ren": 0,
    "vlRen": 0,
    "numWB": 1,
    "isMove": 0,
    "isJ": 0,
    "isJr": 0,
    "firstUop": 0,
    "lastUop": 0,
    "selImm": 0,
    "flushPipe": 0,
}

#: No lane has one of these ldest values, so no destination-to-source bypass is
#: created by accident. Bypass is not compared in this stage either way.
_NO_MATCH_SRC = {"lsrc_0": 0x3F, "lsrc_1": 0x3E, "lsrc_2": 0x3D}


def _mask(width):
    return (1 << width) - 1


def _lane_payload(env, lane):
    """One legal, fully explicit lane payload with a lane-specific identity."""
    payload = env.ingress.blank(lane)
    payload.update(_CONTROL)
    # The independent port contract does not declare lsrc_2 on every lane, so
    # only set the source fields that lane actually has.
    payload.update({name: value for name, value in _NO_MATCH_SRC.items() if name in payload})

    # srcType classes are mixed across the group (integer / fp / vector).
    kind = lane % 3
    payload["srcType_0"] = 1 if kind == 0 else 0
    payload["srcType_1"] = 1 if kind == 1 else 0
    payload["srcType_2"] = 1 if kind == 2 else 0

    payload["ldest"] = lane
    payload["fuType"] = 0x40 + lane
    payload["fuOpType"] = lane
    payload["imm"] = 0x100 + lane
    payload["uopIdx"] = lane
    payload["ftqPtr_value"] = lane
    payload["ftqOffset"] = lane
    payload["firstUop"] = 1 if lane == 0 else 0
    payload["lastUop"] = 1 if lane == LANES - 1 else 0

    # Blank() only covers fields the independent port contract declares; mask
    # the values we supply against those declared widths.
    for name in list(payload):
        spec = env.binding.specs.get("io_in_%d_bits_%s" % (lane, name))
        if spec is not None:
            payload[name] = int(payload[name]) & _mask(spec.width)
    return payload


def _assert_single_edge_states(attempt):
    """The four API states are independent; each is asserted separately."""
    assert attempt.emitted, "offered lanes never reached the ingress pins"
    assert attempt.accepted, "offered group was not accepted on this edge"
    assert attempt.responded, "accepted lanes had no first response on this edge"
    assert attempt.settled, "group did not settle; spurious=%r missing=%r" % (
        attempt.spurious_lanes,
        attempt.missing_response,
    )


def _assert_idle_edge_has_no_response(env, idle, lanes):
    """Bounded completion: no leftover/deferred response on a legal idle edge."""
    assert idle.accepted_lanes() == ()
    for lane in lanes:
        assert idle.output_value("io_out_%d_valid" % lane) == 0, (
            "idle edge still reported a response on lane %d" % lane
        )


@pytest.mark.api
@pytest.mark.scenario("S-ING-01")
async def test_eight_lane_group_is_accepted_forwarded_and_settles(rename__env, rename__toffee_seed):
    """S-ING-01: one full legal group, eight accepts, eight first responses."""
    # Bind this functional result to the real native construction requested for
    # this run: the fixture puts the seed on the simulator argv.
    env = rename__env
    toffee_seed = rename__toffee_seed
    assert getattr(env, "dut").toffee_seed == toffee_seed, (
        "functional result is not bound to the requested native seed (%r != %r)"
        % (getattr(env, "dut").toffee_seed, toffee_seed)
    )
    assert "+verilator+seed+%d" % toffee_seed in getattr(env, "dut").toffee_native_argv

    lanes = {lane: _lane_payload(env, lane) for lane in range(LANES)}
    request = env.request(lanes)

    attempt = await env.emit(request)
    _assert_single_edge_states(attempt)

    # Every offered lane is accounted for exactly once; no lane is partial and
    # no un-offered lane answered.
    assert attempt.accepted_lanes == tuple(range(LANES))
    assert attempt.responded_lanes == tuple(range(LANES))
    assert attempt.missing_acceptance == ()
    assert attempt.missing_response == ()
    assert attempt.spurious_lanes == ()

    observation = attempt.observation
    for lane in range(LANES):
        # Independent acceptance expectation from the documented ready rule:
        # with lane0 valid high and canOut high every lane ready is high.
        assert observation.input_value("io_in_%d_valid" % lane) == 1
        assert observation.ready_value("io_in_%d_ready" % lane) == 1
        assert observation.output_value("io_out_%d_valid" % lane) == 1

        # Independent expected values come from the request history, never from
        # the DUT snapshot. The pass-through field set plus the SSIT mapping is
        # the whole comparable set in this stage.
        expected = env.checker.expected_lane(
            request.lanes[lane], request.ssit.get(lane, {})
        )
        actual = env.checker.actual_lane(observation, lane)
        env.checker.scoreboard.check(expected=expected, actual=actual)

        # Lane identity is explicit, so a lane swap cannot hide behind a
        # matching aggregate.
        assert actual["ldest"] == lane, "lane %d answered with ldest=%d" % (
            lane,
            actual["ldest"],
        )

    # The compared field list is the declared pass-through set plus the three
    # SSIT fields; computed fields remain explicitly deferred.
    assert "pdest" in DEFERRED_EGRESS_FIELDS
    assert "srcType_0" in DEFERRED_EGRESS_FIELDS
    assert len(DIRECT_PASS_THROUGH_FIELDS) > 0

    idle = await env.step()
    _assert_idle_edge_has_no_response(env, idle, range(LANES))


@pytest.mark.api
@pytest.mark.scenario("S-EGR-02")
@pytest.mark.parametrize(
    "valid, strict, ssid, expected_hit, expected_strict",
    [
        (0, 0, 0x00, 0, 0),
        (1, 0, 0x2A, 1, 0),
        (1, 1, 0x3F, 1, 1),
    ],
    ids=["ssit-off", "hit-without-strict", "hit-strict-ssid-endpoint"],
)
async def test_ssit_mapping_is_forwarded_and_settles(
    rename__env, valid, strict, ssid, expected_hit, expected_strict
):
    """S-EGR-02: each SSIT sub-case maps to the documented egress fields."""
    env = rename__env
    payload = _lane_payload(env, 0)
    request = env.request(
        {0: payload},
        ssit={0: {"valid": valid, "strict": strict, "ssid": ssid}},
    )

    attempt = await env.emit(request)
    _assert_single_edge_states(attempt)

    observation = attempt.observation
    assert observation.output_value("io_out_0_valid") == 1
    assert observation.output_value("io_out_0_bits_storeSetHit") == expected_hit
    assert observation.output_value("io_out_0_bits_loadWaitStrict") == expected_strict
    # Endpoint 0x3F would drop its top bit if the field were shifted/truncated.
    assert observation.output_value("io_out_0_bits_ssid") == ssid
    # The pass-through identity is still the offered lane's own payload.
    assert observation.output_value("io_out_0_bits_ldest") == 0

    expected = env.checker.expected_lane(request.lanes[0], request.ssit[0])
    actual = env.checker.actual_lane(observation, 0)
    env.checker.scoreboard.check(expected=expected, actual=actual)

    idle = await env.step()
    _assert_idle_edge_has_no_response(env, idle, (0,))
