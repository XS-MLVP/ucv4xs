"""Stage-18 egress wide-field high-bit toggle node (S-EGR-01 / S-EGR-02).

Why this node
-------------
The existing S-EGR-01 template drives every pass-through leaf of lane i with the
single value "i + 1" (and instr/imm with 0x1000+i / 0x2000+i).  Because each
lane keeps that one value for the whole test, the high bits of the wide
pass-through fields are permanently zero.  Native toggle coverage therefore
never sees a 0->1 transition on those bits, in Rename.sv and in the
CompressUnit / RenameTableWrapper instances it feeds.

This node keeps exactly the same legal stimulus shape and the same independent
per-field checker, but replaces the lane-invariant constants with per-lane,
per-group high-bit patterns.  Several legal groups are offered so that every
wide data bit sees both a 0->1 and a 1->0 transition (the driver restores the
idle zero between groups).

Legal stimulus
--------------
* Reuses tests/test_scenario_templates_egress.py::_forward_lane and
  _forward_ssit, so the control fields that keep a lane a legal integer-uop
  destination (rfWen=1, fp/vec/v0/vl wen=0, isMove=0, isJ/isJr=0, simple=0,
  numWB=1) are unchanged.
* Only *data* leaves are re-patterned: instr, imm, fuType, fuOpType, trigger,
  ftqPtr_value, ftqOffset, commitType, selImm, uopIdx, latency, frm, the
  vtype/oldVType sew/lmul/vma/vta fields, and the single-bit pass-through
  flags (exceptionVec_*, isRVC, predTaken, ...).
* ldest stays a legal integer architectural destination: the three groups use
  16+i, (7*i+1)%31+1 and 31-i, all inside the 0..31 domain of the 5-bit
  io_intReadPorts address (env/ports.tsv line 799).  lsrc stays at its idle
  legal value 0.
* fuType is the opaque decoder functional-unit mask that Rename forwards
  verbatim; the only documented transform on this path is the imm rewrite at
  fuType == 32'h200 (Rename_RTL/Rename.sv line 8458).  Every group keeps
  fuType != 0x200 and fuOpType[0] == 0, so imm is a pure pass-through and the
  dropMask fusion expression is not armed.
* A group of eight contiguous-from-lane-0 lanes is accepted whenever the free
  lists canAllocate (Rename_RTL/Rename.sv line 2552), which is independent of
  all re-patterned data leaves; only eight integer identities are consumed per
  group.

Independent expected
--------------------
* Every DIRECT_PASS_THROUGH_FIELDS leaf is compared to the offered input value
  by the existing EgressChecker (env.checker.check_group), exactly as the
  S-EGR-01 template does.  The expected source is the offered history, never
  the DUT.
* For fuType != 0x200 the port contract documents imm as a pass-through; the
  node compares io_out_i_bits_imm to the offered imm field by field.  The
  fuType == 0x200 rewrite case is not exercised and stays a deferred field.
* instr has no declared egress leaf (env/ports.tsv out_uops has no instr), so
  its internal propagation is not claimed; it is legal toggle stimulus only.
* The SSIT mapping storeSetHit=valid, loadWaitStrict=strict&valid, ssid=ssid is
  compared through the same checker.

Coverage intent
---------------
Toggles the wide pass-through data path (instr/imm/fuType/fuOpType and the
smaller high bits) through Rename.sv, CompressUnit and RenameTableWrapper for
both transition directions, without changing any control legality.
"""

import pytest

from suites.backend.ctrl.testbenches.rename.env.environment import (
    DIRECT_PASS_THROUGH_FIELDS,
    SSIT_EGRESS_FIELDS,
    DEFERRED_EGRESS_FIELDS,
)
from suites.backend.ctrl.testbenches.rename.env.transaction import LANES


def _load_egress_helpers():
    """Reuse the S-EGR-01 lane/SSIT builders without duplicating them."""
    try:
        from suites.backend.ctrl.testbenches.rename.tests.test_rename_scenario_templates_egress import (
            _forward_lane,
            _forward_ssit,
        )

        return _forward_lane, _forward_ssit
    except Exception:
        import importlib.util
        import os

        here = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(here, "test_scenario_templates_egress.py")
        spec = importlib.util.spec_from_file_location(
            "_stage18_egress_helpers", path
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module._forward_lane, module._forward_ssit


_forward_lane, _forward_ssit = _load_egress_helpers()


def _mask(width):
    return (1 << width) - 1


# Single-bit pass-through flags set to 1 by the "ones" group.  Each is a legal
# decode output value and is compared by the existing per-field checker.
_ONES_FLAGS = (
    "exceptionVec_22",
    "exceptionVec_20",
    "exceptionVec_19",
    "exceptionVec_12",
    "exceptionVec_3",
    "exceptionVec_2",
    "exceptionVec_1",
    "satpFlushFirstFetchFault",
    "isFetchMalAddr",
    "isRVC",
    "predTaken",
    "crossPageIPFFix",
    "ftqPtr_flag",
    "src12Rev",
    "vm",
    "fflagsWen",
    "vxsatWen",
    "isVset",
)

# Per-group wide/small data patterns.  fuType and fuOpType keep fuType != 0x200
# and fuOpType[0] == 0 so imm is pass-through and dropMask stays disarmed.
_PATTERNS = (
    {
        "name": "ones",
        "ldest": lambda lane: 16 + lane,
        "data": {
            "instr": 0xFFFFFFFF,
            "imm": 0xFFFFFFFF,
            "fuType": 0xFFFFFFFE,
            "fuOpType": 0xFFE,
            "trigger": 0xF,
            "ftqPtr_value": 0x3F,
            "ftqOffset": 0x1F,
            "commitType": 0x3,
            "selImm": 0xF,
            "uopIdx": 0x7,
            "latency": 0x7,
            "frm": 0x7,
            "vtype_vsew": 0x7,
            "vtype_vlmul": 0x7,
            "vtype_vma": 1,
            "vtype_vta": 1,
            "oldVType_vsew": 0x7,
            "oldVType_vlmul": 0x7,
            "oldVType_vma": 1,
            "oldVType_vta": 1,
            **{name: 1 for name in _ONES_FLAGS},
        },
    },
    {
        "name": "alt_a",
        "ldest": lambda lane: (7 * lane + 1) % 31 + 1,
        "data": {
            "instr": 0xAAAAAAAA,
            "imm": 0x55555555,
            "fuType": 0xAAAAAAAE,
            "fuOpType": 0xAAA,
            "trigger": 0xA,
            "ftqPtr_value": 0x2A,
            "ftqOffset": 0x15,
            "commitType": 0x2,
            "selImm": 0xA,
            "uopIdx": 0x5,
            "latency": 0x5,
            "frm": 0x5,
            "vtype_vsew": 0x5,
            "vtype_vlmul": 0x5,
            "vtype_vma": 0,
            "vtype_vta": 0,
            "oldVType_vsew": 0x5,
            "oldVType_vlmul": 0x5,
            "oldVType_vma": 0,
            "oldVType_vta": 0,
            "exceptionVec_22": 0,
            "exceptionVec_20": 1,
            "exceptionVec_19": 0,
            "exceptionVec_12": 1,
            "exceptionVec_3": 0,
            "exceptionVec_2": 1,
            "exceptionVec_1": 0,
            "satpFlushFirstFetchFault": 0,
            "isFetchMalAddr": 1,
            "isRVC": 0,
            "predTaken": 1,
            "crossPageIPFFix": 0,
            "ftqPtr_flag": 1,
            "src12Rev": 0,
            "vm": 1,
            "fflagsWen": 0,
            "vxsatWen": 1,
            "isVset": 0,
        },
    },
    {
        "name": "alt_b",
        "ldest": lambda lane: 31 - lane,
        "data": {
            "instr": 0x55555555,
            "imm": 0xAAAAAAAA,
            "fuType": 0x55555554,
            "fuOpType": 0x554,
            "trigger": 0x5,
            "ftqPtr_value": 0x15,
            "ftqOffset": 0x0A,
            "commitType": 0x1,
            "selImm": 0x5,
            "uopIdx": 0x2,
            "latency": 0x2,
            "frm": 0x2,
            "vtype_vsew": 0x2,
            "vtype_vlmul": 0x2,
            "vtype_vma": 1,
            "vtype_vta": 0,
            "oldVType_vsew": 0x2,
            "oldVType_vlmul": 0x2,
            "oldVType_vma": 1,
            "oldVType_vta": 0,
            "exceptionVec_22": 1,
            "exceptionVec_20": 0,
            "exceptionVec_19": 1,
            "exceptionVec_12": 0,
            "exceptionVec_3": 1,
            "exceptionVec_2": 0,
            "exceptionVec_1": 1,
            "satpFlushFirstFetchFault": 1,
            "isFetchMalAddr": 0,
            "isRVC": 1,
            "predTaken": 0,
            "crossPageIPFFix": 1,
            "ftqPtr_flag": 0,
            "src12Rev": 1,
            "vm": 0,
            "fflagsWen": 1,
            "vxsatWen": 0,
            "isVset": 1,
        },
    },
)


def _pattern_lane(env, lane, pattern):
    """Start from the S-EGR-01 legal lane and re-pattern only data leaves."""
    payload = _forward_lane(env, lane)
    payload["ldest"] = pattern["ldest"](lane)
    payload.update(pattern["data"])
    for name, value in list(payload.items()):
        spec = env.binding.specs.get("io_in_0_bits_%s" % name)
        if spec is not None:
            payload[name] = int(value) & _mask(spec.width)
    return payload


def _group(env, pattern):
    lanes = {lane: _pattern_lane(env, lane, pattern) for lane in range(LANES)}
    return lanes, _forward_ssit()


async def _reset(env):
    for _ in range(4):
        await env.step({"reset": 1})
    await env.step({"reset": 0})


@pytest.mark.egress
@pytest.mark.scenario("S-EGR-01")
async def test_egress_wide_field_high_bit_patterns(rename__env):
    """S-EGR-01 extension: wide pass-through data high bits, per lane and group.

    Outcome:
        Every accepted lane appears once on io_out_i_valid with each
        DIRECT_PASS_THROUGH_FIELDS leaf and the three SSIT leaves equal to the
        independent model, and (because fuType != 0x200) the imm leaf equal to
        the offered imm, for each of three legal high-bit groups.

    Legal stimulus:
        Three eight-lane contiguous groups built from the S-EGR-01 _forward_lane
        helper.  Control leaves keep a legal integer destination; only data
        leaves take group/lane-dependent high-bit patterns.  ldest stays in the
        legal 0..31 integer domain.

    Independent expected:
        Offered history + the documented SSIT mapping + the documented
        imm pass-through for fuType != 0x200.  Never read from the DUT.

    Observation limit:
        instr has no egress leaf and the fuType==0x200 imm rewrite is not
        exercised; those stay deferred/gap for this node.
    """
    env = rename__env
    await _reset(env)

    for pattern in _PATTERNS:
        lanes, ssit = _group(env, pattern)
        group = await env.offer(lanes, ssit=ssit, max_cycles=5)
        assert group.accepted, (
            "legal eight-lane group %r was not accepted" % pattern["name"]
        )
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
            assert actual == expected, (
                "group %r lane %d compared-field mismatch"
                % (pattern["name"], lane)
            )
            # Explicit independent imm pass-through comparison (fuType != 0x200).
            assert lanes[lane]["fuType"] != 0x200
            imm_out = observation.output_value("io_out_%d_bits_imm" % lane)
            assert imm_out == lanes[lane]["imm"], (
                "group %r lane %d imm %d != offered %d"
                % (pattern["name"], lane, imm_out, lanes[lane]["imm"])
            )
            assert actual["ldest"] == lanes[lane]["ldest"]
            assert actual["fuType"] == lanes[lane]["fuType"]
            assert actual["fuOpType"] == lanes[lane]["fuOpType"]
            assert actual["ssid"] == ssit[lane]["ssid"]

        idle = await env.step()
        assert idle.accepted_lanes() == ()
        for lane in range(LANES):
            assert idle.output_value("io_out_%d_valid" % lane) == 0
