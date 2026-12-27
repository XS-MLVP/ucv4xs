"""Check the facility oracle with fixed fixture answers and single faults."""

import re
from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.model import Completion
from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.transactions import Command, LaneReturn, LaneSignals, Observation, Phase, Snapshot


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]


@pytest.mark.parametrize('fault,location', [
    pytest.param(None, None, id="matching"),
    pytest.param("identity", "after.lane[16].identity", id="wrong-physical-lane"),
    pytest.param("return", "after.lane[16].return_data", id="narrow-return"),
    pytest.param("mask", "before.command.write_mask", id="narrow-mask"),
    pytest.param("lanes", "after.lane_count", id="missing-lane"),
    pytest.param("event", "event[3].returns-between-edges.index", id="skipped-event"),
    pytest.param("edge", "event[3].returns-between-edges.edge_index", id="extra-edge"),
    pytest.param("clock", "returns-between-edges.clock", id="unstable-clock"),
])
def test_fixture_plan_against_fixed_frames(mbist_pipe_l2_prefetcher_facility_oracle, fault, location):
    ledger, checker = mbist_pipe_l2_prefetcher_facility_oracle
    command = Command(1, 0, 31, 0, 1, 0x181, 0x109, 1 << 63, 1 << 255)
    # Schedule probes in fixture coordinates. Keep lane 15 distinct from 16.
    ledger.commit(ledger.plan(Phase.COMMAND, command=command))
    ledger.commit(ledger.plan(Phase.RETURNS, returns=(LaneReturn(15, 7),)))
    plan = ledger.plan(Phase.RETURNS, returns=(LaneReturn(16, (1 << 255) + 9),))

    # Fixed answers come from the probe sequence and physical pin contract.
    # These frames do not use plan.before, plan.after or the monitor's pin map.
    lanes = tuple(LaneSignals(i, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0) for i in range(17))
    before_lanes = (*lanes[:15], replace(lanes[15], return_data=7), lanes[16])
    after_lanes = (*before_lanes[:16], replace(lanes[16], return_data=(1 << 255) + 9))
    observed_command = Command(1, 0, 31, 0, 1, 0x181, 0x109, 0x8000000000000000, 2**255)
    before = Snapshot(0, 0, observed_command, 0, 0, before_lanes)
    after = Snapshot(0, 0, observed_command, 1, 123, after_lanes)
    event_index, edge_index = 3, 0
    if fault == "identity":
        after = replace(after, lanes=(*after_lanes[:16], replace(after_lanes[16], lane=15)))
    elif fault == "return":
        after = replace(after, lanes=(*after_lanes[:16], replace(after_lanes[16], return_data=9)))
    elif fault == "mask":
        before = replace(before, command=replace(observed_command, write_mask=0))
    elif fault == "lanes":
        after = replace(after, lanes=after_lanes[:16])
    elif fault == "event":
        event_index = 4
    elif fault == "edge":
        edge_index = 1
    elif fault == "clock":
        after = replace(after, clock=1)
    observation = Observation(event_index, edge_index, Phase.RETURNS, before, after)

    if location is None:
        assert checker.check_plan(observation, plan) == frozenset()
    else:
        with pytest.raises(AssertionError, match=re.escape(location)):
            checker.check_plan(observation, plan)


def test_completion_uses_caller_counts_and_keeps_product_obligations_open(mbist_pipe_l2_prefetcher_facility_oracle):
    _, checker = mbist_pipe_l2_prefetcher_facility_oracle
    completion = Completion(observations=8, rising_edges=2)
    checker.check_completion(completion, observations=8, edges=2)
    with pytest.raises(AssertionError, match=r"finish\.observations"):
        checker.check_completion(replace(completion, observations=7), observations=8, edges=2)
    with pytest.raises(AssertionError, match=r"finish\.rising_edges"):
        checker.check_completion(replace(completion, rising_edges=1), observations=8, edges=2)
    assert completion.open_checkpoints == (
        "CP-INGRESS-CONTRACT", "CP-CAPTURE-HISTORY", "CP-EGRESS-CONTRACT",
        "CP-FIELD-PRECISION", "CP-READ-CONTRACT", "CP-RESET-CONTRACT",
    )
    assert completion.accepted is completion.responded is completion.outstanding is None
    assert completion.completed is completion.cancelled is None
