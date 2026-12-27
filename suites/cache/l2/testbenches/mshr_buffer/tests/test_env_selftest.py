"""Positive infrastructure and contract-neutral comparator controls for the native env."""

import os
from types import SimpleNamespace

import pytest

from suites.cache.l2.testbenches.mshr_buffer.checker import MSHRBufferChecker, ResponseMismatch
from suites.cache.l2.testbenches.mshr_buffer.env.transactions import (
    LINE_MASK,
    CycleRequest,
    FullWrite,
    MonitorSnapshot,
    Phase,
    ReadRequest,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

OLD = (0xD5 << 504) | 0x73
SYNTHETIC_RESPONSE = (0x91 << 504) | 0x7A31


def _install_facility_input_check(mshr_buffer_env, monkeypatch):
    state = {"edge": 0}

    def check_snapshot(snapshot, offered):
        assert snapshot.inputs == offered
        assert type(snapshot.response) is int
        assert 0 <= snapshot.response <= LINE_MASK
        if snapshot.phase is Phase.EDGE_SETTLED:
            assert snapshot.edge == state["edge"] + 1
            state["edge"] = snapshot.edge
        else:
            assert snapshot.phase is Phase.BETWEEN_EDGES
            assert snapshot.edge == state["edge"]
        return SimpleNamespace(
            snapshot=snapshot,
            classification="functional characterization INCOMPLETE/OPEN",
        )

    monkeypatch.setattr(mshr_buffer_env._checker, "check", check_snapshot)


@pytest.mark.asyncio
async def test_native_sampling_and_finish(mshr_buffer_env, mshr_buffer_native_dut, monkeypatch):
    assert os.environ.get("TOFFEE_UT_SEED", "1") == "1"
    bundle = mshr_buffer_env._monitor._bundle
    assert bundle._native_dut is mshr_buffer_native_dut
    assert set(bundle._owners) == {"clock", "request and reset inputs"}
    _install_facility_input_check(mshr_buffer_env, monkeypatch)

    print(
        "FUNCTIONAL_CHARACTERIZATION status=INCOMPLETE/OPEN "
        "prior_signed_observation=results/20261214T042048Z-dd33a0a6 "
        "response=0 after FullWrite ID 3"
    )

    async with mshr_buffer_env:
        idle = CycleRequest()
        startup = await mshr_buffer_env.between_edges(idle)
        assert startup.snapshot.phase is Phase.BETWEEN_EDGES
        assert startup.snapshot.edge == 0

        write = CycleRequest(w1=FullWrite(True, 3, OLD))
        written = await mshr_buffer_env.cycle(write)
        assert written.snapshot.inputs == write
        assert written.snapshot.phase is Phase.EDGE_SETTLED
        assert written.snapshot.edge == 1

        read = CycleRequest(read=ReadRequest(True, 3))
        observed = await mshr_buffer_env.cycle(read)
        assert observed.snapshot.inputs == read
        assert observed.snapshot.phase is Phase.EDGE_SETTLED
        assert observed.snapshot.edge == 2
        print(
            "FUNCTIONAL_CHARACTERIZATION status=INCOMPLETE/OPEN "
            f"sampled_response=0x{observed.snapshot.response:0128x}"
        )

        reset = CycleRequest(read=ReadRequest(True, 3), reset=True)
        off_edge = await mshr_buffer_env.between_edges(reset)
        assert off_edge.snapshot.inputs == reset
        assert off_edge.snapshot.edge == 2
        reset_edge = await mshr_buffer_env.cycle(reset)
        assert reset_edge.snapshot.inputs == reset
        assert reset_edge.snapshot.edge == 3

        await mshr_buffer_env.between_edges(idle)
        (tail,) = await mshr_buffer_env.finish(timeout_cycles=1, observe_cycles=1)
        assert tail.snapshot.inputs == idle
        assert tail.snapshot.phase is Phase.EDGE_SETTLED
        assert tail.snapshot.edge == 4


@pytest.mark.asyncio
async def test_native_response_comparator_rejects_one_wrong_field(mshr_buffer_native_dut):
    assert os.environ.get("TOFFEE_UT_SEED", "1") == "1"
    assert mshr_buffer_native_dut is not None
    print("FUNCTIONAL_CHARACTERIZATION status=INCOMPLETE/OPEN comparator=synthetic-only")

    snapshot = MonitorSnapshot(
        edge=7,
        timestamp=11,
        phase=Phase.EDGE_SETTLED,
        inputs=CycleRequest(),
        response=SYNTHETIC_RESPONSE,
    )
    checker = MSHRBufferChecker()
    checker.compare_response(snapshot, SYNTHETIC_RESPONSE, LINE_MASK)

    wrong = SYNTHETIC_RESPONSE ^ (1 << 77)
    with pytest.raises(ResponseMismatch, match="io_resp_data_data edge=7") as caught:
        checker.compare_response(snapshot, wrong, LINE_MASK)

    assert caught.value.snapshot is snapshot
    assert caught.value.expected == wrong
    assert caught.value.snapshot.response == SYNTHETIC_RESPONSE
