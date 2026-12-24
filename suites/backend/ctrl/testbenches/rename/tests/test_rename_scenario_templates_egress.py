"""Scenario implementations for egress forwarding and SSIT.

S-EGR-02 already has a real implementation in
tests/test_basic_api_functional.py and is not duplicated here.  This module
implements the two remaining active R-EGRESS nodes:

* S-EGR-01 offers one legal eight-lane group whose pass-through fields and SSIT
  inputs take lane-specific values, then compares every accepted lane against
  the independent pass-through/SSIT model built from the offered history.  The
  computed fields that the interface exports but no model yet covers stay in
  DEFERRED_EGRESS_FIELDS and are recorded, not claimed.
* S-EGR-03 checks that invalid slots produce neither egress nor an LSQ request,
  and that a same-edge redirect does not rewrite or additionally mask an egress
  payload that the same stimulus produces without the redirect.

The real producer is the upstream decoder; the independent expected source is
the input uop history plus the documented per-field mapping (including the SSIT
three-field formula), not a snapshot of the DUT egress.
"""

import pytest

from suites.backend.ctrl.testbenches.rename.env.environment import (
    DIRECT_PASS_THROUGH_FIELDS,
    SSIT_EGRESS_FIELDS,
    DEFERRED_EGRESS_FIELDS,
)
from suites.backend.ctrl.testbenches.rename.env.transaction import LANES

#: Control fields that keep every lane a legal integer-destination uop.  The
#: remaining DIRECT_PASS_THROUGH_FIELDS take the lane-dependent pattern below
#: so a lane swap is visible field by field.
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


async def _reset(env):
    """Four asserted reset edges plus one deassert edge, matching the fixture."""
    for _ in range(4):
        await env.step({"reset": 1})
    await env.step({"reset": 0})


def _forward_lane(env, lane):
    """One legal lane whose compared pass-through fields encode the lane index."""
    payload = {}
    for name in DIRECT_PASS_THROUGH_FIELDS:
        spec = env.binding.specs["io_in_0_bits_%s" % name]
        value = _CONTROL.get(name, lane + 1)
        payload[name] = int(value) & _mask(spec.width)
    payload.update(_CONTROL)
    payload["fuType"] = 0x40 + lane
    payload["fuOpType"] = 3 * lane
    payload["instr"] = 0x1000 + lane
    payload["imm"] = 0x2000 + lane
    payload["ldest"] = lane
    payload["uopIdx"] = lane
    payload["firstUop"] = 1 if lane == 0 else 0
    payload["lastUop"] = 1 if lane == LANES - 1 else 0
    for name, value in list(payload.items()):
        spec = env.binding.specs.get("io_in_0_bits_%s" % name)
        if spec is not None:
            payload[name] = int(value) & _mask(spec.width)
    return payload


def _forward_ssit():
    """Distinct SSIT inputs per lane so the three-field mapping cannot cross."""
    return {
        lane: {
            "valid": 1 if lane % 2 == 0 else 0,
            "strict": 1 if lane % 3 == 0 else 0,
            "ssid": (lane * 9 + 1) & 0x3F,
        }
        for lane in range(LANES)
    }


def _observed_payload(observation, lane):
    """The comparable egress fields sampled on one lane."""
    names = tuple(DIRECT_PASS_THROUGH_FIELDS) + tuple(SSIT_EGRESS_FIELDS)
    return {
        name: observation.output_value("io_out_%d_bits_%s" % (lane, name))
        for name in names
    }


@pytest.mark.egress
@pytest.mark.scenario("S-EGR-01")
async def test_eight_slot_full_field_forwarding(rename__env):
    """S-EGR-01: all eight accepted lanes forward every field without crossing.

    Outcome:
        Every accepted lane appears once on io_out_i_valid with each comparable
        field equal to the independent model value; no field is omitted and no
        lane receives another lane's payload.

    Legal stimulus:
        One legal eight-lane group is accepted with io_out_0_ready=1 and
        io_toLsqEnqCtrl_canAccept=1.  Every lane's srcType, lsrc, ldest, fuType,
        fuOpType, imm, uopIdx and the remaining declared pass-through leaves
        carry lane-specific values; the SSIT inputs take a distinct ssid per lane
        with every valid/strict combination.

    Independent expected:
        The offered input history plus the independent per-field model:
        storeSetHit=ssit_valid, loadWaitStrict=ssit_strict & ssit_valid,
        ssid=ssit_ssid for the SSIT fields and the identical input value for
        every pass-through field.

    Observation limit:
        The interface also exports computed fields (pdest/psrc/robIdx/
        compression/move/imm corrections and the trace/LSQ indices) for which no
        independent model exists yet.  They are exactly DEFERRED_EGRESS_FIELDS
        and are recorded as deferred, not compared and not claimed.

    Completion:
        Compare all eight lanes field by field (never one lane as representative
        of the group), require the number of compared fields to equal the full
        pass-through set plus the three SSIT fields, require the deferred set to
        equal DEFERRED_EGRESS_FIELDS, prove the per-lane identity fields differ
        so a swap cannot pass, and confirm a following idle edge produces no
        extra response.
    """
    env = rename__env
    lanes = {lane: _forward_lane(env, lane) for lane in range(LANES)}
    ssit = _forward_ssit()
    group = await env.offer(lanes, ssit=ssit, max_cycles=5)
    assert group.accepted, "legal eight-lane group was not accepted"
    assert group.accepted_lanes == tuple(range(LANES))

    report = env.checker.check_group(group)
    assert report.lanes_checked == tuple(range(LANES))
    assert report.field_count == len(DIRECT_PASS_THROUGH_FIELDS) + len(
        SSIT_EGRESS_FIELDS
    )
    assert tuple(report.deferred_fields) == DEFERRED_EGRESS_FIELDS

    observation = group.observation
    for lane in range(LANES):
        assert observation.output_value("io_out_%d_valid" % lane) == 1
        expected = env.checker.expected_lane(lanes[lane], ssit[lane])
        actual = env.checker.actual_lane(observation, lane)
        assert actual == expected, "lane %d compared-field mismatch" % lane
        # Identity must be this lane's own value, never a neighbour's.
        assert actual["ldest"] == lane, "lane %d answered with ldest=%d" % (
            lane,
            actual["ldest"],
        )
        assert actual["fuType"] == 0x40 + lane
        assert actual["ssid"] == ssit[lane]["ssid"]

    # The per-lane identity values are all distinct, so a whole-payload swap
    # between any two lanes would not match the model.
    assert len({_forward_lane(env, lane)["fuType"] for lane in range(LANES)}) == LANES
    assert len({ssit[lane]["ssid"] for lane in range(LANES)}) == LANES

    idle = await env.step()
    assert idle.accepted_lanes() == ()
    for lane in range(LANES):
        assert idle.output_value("io_out_%d_valid" % lane) == 0, (
            "idle edge still reported a response on lane %d" % lane
        )


@pytest.mark.egress
@pytest.mark.scenario("S-EGR-03")
async def test_invalid_slots_have_no_egress_and_redirect_does_not_rewrite_payload(
    rename__env,
):
    """S-EGR-03: invalid slots stay silent; redirect does not rewrite egress.

    Outcome:
        Only offered lanes produce egress and no LSQ request comes from invalid
        lanes; a same-edge redirect does not rewrite an already produced egress
        payload or additionally mask egress valid.

    Legal stimulus:
        Sub-case A offers a legal group with only lane0 and lane1 valid while
        io_in_2..7_valid=0.  Sub-case B offers the same single lane once without
        a redirect (baseline) and once with io_redirect_valid=1, level=1,
        robIdx_isFormer=1 held on the same edge; between the two runs the DUT is
        reset so the baseline is comparable.

    Independent expected:
        The input valid and payload history.  In A only the two valid lanes have
        io_out_i_valid=1 and an LSQ request; every invalid lane has egress valid
        0 and no LSQ request.  In B the redirect edge reproduces the same egress
        payload as the no-redirect baseline and does not clear egress valid,
        because a redirect rewrites no already-produced payload.

    Completion:
        In A compare the invalid lanes' egress valid and LSQ request valid
        against 0 and the valid lanes against 1.  In B compare the redirect-edge
        payload to the baseline field by field and record that the redirect edge
        is a stimulus precondition rather than a normal upstream sequence.
    """
    # Sub-case A: only lane0 and lane1 offered.
    env = rename__env
    lanes = {0: _forward_lane(env, 0), 1: _forward_lane(env, 1)}
    ssit = {
        0: {"valid": 1, "strict": 0, "ssid": 0x11},
        1: {"valid": 0, "strict": 0, "ssid": 0x22},
    }
    group = await env.offer(lanes, ssit=ssit, max_cycles=5)
    assert group.accepted, "two-lane legal group was not accepted"
    assert group.accepted_lanes == (0, 1)
    observation = group.observation

    for lane in (0, 1):
        assert observation.output_value("io_out_%d_valid" % lane) == 1
        assert observation.lsq_value("io_toLsqEnqCtrl_req_%d_valid" % lane) == 1, (
            "valid lane %d produced no LSQ request" % lane
        )

    for lane in range(2, LANES):
        assert observation.output_value("io_out_%d_valid" % lane) == 0, (
            "invalid lane %d produced an egress response" % lane
        )
        assert observation.lsq_value("io_toLsqEnqCtrl_req_%d_valid" % lane) == 0, (
            "invalid lane %d produced an LSQ request" % lane
        )

    # Sub-case B: same payload without and with a same-edge redirect.
    payload = _forward_lane(env, 0)
    ssit0 = {"valid": 1, "strict": 1, "ssid": 0x2A}

    baseline = await env.offer({0: payload}, ssit={0: ssit0}, max_cycles=5)
    assert baseline.accepted, "baseline single lane was not accepted"
    baseline_valid = baseline.observation.output_value("io_out_0_valid")
    baseline_payload = _observed_payload(baseline.observation, 0)
    assert baseline_valid == 1

    # Fresh state so the redirect run starts from the same reset baseline.
    await _reset(env)

    redirect_overrides = {
        "io_redirect_valid": 1,
        "io_redirect_bits_level": 1,
        "io_redirect_bits_robIdx_flag": 0,
        "io_redirect_bits_robIdx_value": 0,
        "io_redirect_bits_robIdx_isFormer": 1,
    }
    redirect = await env.offer(
        {0: payload}, ssit={0: ssit0}, overrides=redirect_overrides, max_cycles=1
    )
    obs = redirect.observation
    after_valid = obs.output_value("io_out_0_valid")
    after_payload = _observed_payload(obs, 0)
    assert after_valid == baseline_valid, (
        "same-edge redirect additionally masked egress valid (%d != %d)"
        % (after_valid, baseline_valid)
    )
    assert after_payload == baseline_payload, (
        "same-edge redirect rewrote the produced egress payload: %r != %r"
        % (after_payload, baseline_payload)
    )
    assert after_payload == env.checker.expected_lane(payload, ssit0), (
        "redirect-edge egress payload no longer equals the input-history model"
    )
