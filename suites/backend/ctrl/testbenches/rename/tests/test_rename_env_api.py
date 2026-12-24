"""Basic transaction API tests for the Rename environment (stage 9).

Two responsibilities, kept separate:

* selftest schema tests drive no pins at all. They build the ingress legal
  domain straight from the independent port contract (env/ports.tsv) and prove
  that IngressSchema rejects an unknown field, a missing required field, an
  out-of-range or non-integer value, an illegal / non-contiguous lane index,
  SSIT incompleteness and an override that would smuggle a lane payload past
  the schema.
* api tests run the real native DUT through RenameEnvironment.request() plus
  emit(). The emit test asserts the four independent states emitted / accepted
  / responded / settled and the independent S-CLK-01 reset answer for the first
  integer transaction: the first integer pdest is 1 (the independent reset
  model gives the first pdest of the 1,2,3 sequence) and the first group's
  robIdx_value is 0 (ROB head pointer reset to zero). The negative request test
  proves the public entry rejects a schema bypass at call time without driving
  a pin.

Neither mark claims DUT functional credit: this stage implements the interface
and the minimal legal transaction only.
"""

import pytest

from suites.backend.ctrl.testbenches.rename.env.bundle import load_port_specs
from suites.backend.ctrl.testbenches.rename.env.transaction import (
    LANES,
    SSIT_FIELDS,
    RenameTransactionError,
    RenameRequest,
    build_ingress_schema,
)

# Built from the independent port contract, not from the DUT's live values.
SCHEMA = build_ingress_schema(load_port_specs())


def _blank(lane=0):
    return SCHEMA.blank(lane)


def _minimal_lane0():
    """One legal single-slot integer uop at lane 0 (S-CLK-01 first transaction)."""
    payload = _blank(0)
    payload.update(
        {
            "rfWen": 1,
            "fpWen": 0,
            "vecWen": 0,
            "v0Wen": 0,
            "vlWen": 0,
            "v0Ren": 0,
            "vlRen": 0,
            "isMove": 0,
            "srcType_0": 1,
            "srcType_1": 0,
            "srcType_2": 0,
            "ldest": 5,
            "fuType": 0x40,
            "fuOpType": 0,
            "numWB": 1,
            "firstUop": 1,
            "lastUop": 1,
            "isJ": 0,
            "isJr": 0,
            "selImm": 0,
            "imm": 0,
            "uopIdx": 0,
        }
    )
    return payload


class TestIngressSchema:
    """Schema legality checks only; no DUT, no pins."""

    pytestmark = pytest.mark.selftest

    def test_valid_minimal_lane_is_accepted(self):
        lanes = SCHEMA.validate_lanes({0: _minimal_lane0()})
        assert set(lanes) == {0}
        assert lanes[0]["rfWen"] == 1
        assert lanes[0]["ldest"] == 5

    def test_unknown_field_is_rejected(self):
        payload = _minimal_lane0()
        payload["definitely_not_a_field"] = 0
        with pytest.raises(RenameTransactionError, match="undeclared"):
            SCHEMA.validate_lanes({0: payload})

    def test_missing_field_is_rejected(self):
        payload = _minimal_lane0()
        dropped = sorted(SCHEMA.lane(0).fields)[0]
        del payload[dropped]
        with pytest.raises(RenameTransactionError, match="missing required"):
            SCHEMA.validate_lanes({0: payload})

    def test_out_of_range_is_rejected(self):
        payload = _minimal_lane0()
        payload["ldest"] = 1 << SCHEMA.lane(0).width["ldest"]
        with pytest.raises(RenameTransactionError, match="outside"):
            SCHEMA.validate_lanes({0: payload})

    def test_non_integer_is_rejected(self):
        payload = _minimal_lane0()
        payload["ldest"] = "5"
        with pytest.raises(RenameTransactionError, match="must be an int"):
            SCHEMA.validate_lanes({0: payload})

    def test_bool_is_not_an_integer(self):
        payload = _minimal_lane0()
        payload["firstUop"] = True
        with pytest.raises(RenameTransactionError, match="must be an int"):
            SCHEMA.validate_lanes({0: payload})

    @pytest.mark.parametrize("lane", [-1, LANES])
    def test_illegal_lane_index_is_rejected(self, lane):
        with pytest.raises(RenameTransactionError, match="outside"):
            SCHEMA.validate_lanes({lane: _blank(0)})

    def test_non_contiguous_lanes_are_rejected(self):
        with pytest.raises(RenameTransactionError, match="contiguous"):
            SCHEMA.validate_lanes({0: _minimal_lane0(), 2: _blank(2)})

    def test_override_cannot_supply_a_lane_field(self):
        with pytest.raises(RenameTransactionError, match="lanes/ssit"):
            SCHEMA.validate_overrides({"io_in_0_bits_rfWen": 1})

    def test_override_rejects_unknown_port(self):
        with pytest.raises(RenameTransactionError, match="not a declared"):
            SCHEMA.validate_overrides({"definitely_not_a_port": 1})

    def test_override_accepts_a_declared_non_lane_port(self):
        validated = SCHEMA.validate_overrides({"io_out_0_ready": 1})
        assert validated == {"io_out_0_ready": 1}

    def test_ssit_requires_every_field(self):
        with pytest.raises(RenameTransactionError, match="missing required"):
            SCHEMA.validate_ssit({0: {"valid": 0}}, (0,))

    def test_ssit_unknown_field_is_rejected(self):
        payload = {name: 0 for name in SSIT_FIELDS}
        payload["bogus"] = 0
        with pytest.raises(RenameTransactionError, match="undeclared"):
            SCHEMA.validate_ssit({0: payload}, (0,))

    def test_ssit_for_unoffered_lane_is_rejected(self):
        full = {name: 0 for name in SSIT_FIELDS}
        with pytest.raises(RenameTransactionError, match="not offered"):
            SCHEMA.validate_ssit({1: full}, (0,))


@pytest.mark.api
async def test_request_rejects_schema_bypass_at_call_time(rename__env):
    env = rename__env
    payload = _minimal_lane0()
    with pytest.raises(RenameTransactionError, match="lanes/ssit"):
        env.request({0: payload}, overrides={"io_in_0_bits_rfWen": 1})
    with pytest.raises(RenameTransactionError, match="undeclared"):
        env.request({0: {**payload, "bogus": 0}})


@pytest.mark.api
@pytest.mark.scenario("S-CLK-01")
async def test_minimal_integer_transaction_reaches_first_response_and_settles(rename__env):
    """S-CLK-01 reset baseline: first integer pdest 1 and first robIdx 0."""
    env = rename__env
    payload = _minimal_lane0()
    request = env.request({0: payload})
    assert isinstance(request, RenameRequest)
    assert request.lane_indices == (0,)
    assert dict(request.ssit) == {}
    assert dict(request.overrides) == {}

    # emit() advances exactly one rising edge per call and never retries. If an
    # edge is not yet accepted we re-present the same payload explicitly in the
    # test; the API itself has no hidden wait loop.
    attempts = [await env.emit(request)]
    while not attempts[-1].accepted and len(attempts) < 4:
        attempts.append(await env.emit(request))
    attempt = attempts[-1]

    # Emission is its own always-visible state, independent of acceptance.
    assert all(a.emitted for a in attempts), "valid never reached the ingress pins"
    assert attempt.accepted, (
        "minimal integer transaction was never accepted over %d edge(s)"
        % len(attempts)
    )
    assert attempt.responded, (
        "accepted lane had no first valid egress response on the accept edge"
    )
    assert attempt.settled, "transaction did not settle: missing %r" % (
        attempt.missing_response,
    )

    observation = attempt.observation
    assert observation.output_value("io_out_0_valid") == 1
    # Independent S-CLK-01 reset answer, not read back from a DUT model.
    assert observation.output_value("io_out_0_bits_pdest") == 1
    assert observation.output_value("io_out_0_bits_robIdx_value") == 0
    # No un-offered lane may reply on the accept edge.
    for lane in range(1, LANES):
        assert observation.output_value("io_out_%d_valid" % lane) == 0
