"""Basic transaction-API functional tests for the WbDataPath register slice.

This is the directed ``@pytest.mark.api`` functional smoke over the *real* native
DUT, not the full scenario suite and not functional acceptance of the whole
register slice.  Every test drives the DUT only through the environment
transaction entry points (no raw pin writes, no extra ``Step`` outside the
``Execution`` and no polling-until-equals-expected):

* request emission without a clock edge,
* DUT acceptance and the first contract response ``wb0`` on the rising edge,
* the ``wb1`` data response one edge later,
* ``finish`` settlement of every injected write,
* the all-lane single-edge snapshot and the fixed L0..L6 map,
* a ``wen=0`` hold window and a back-to-back write as minimal controls,
* rejection of illegal request domains at the API boundary as stimulus errors.

Expected values are derived only from the pre-edge input history, the fixed lane
map of the independent design document and the known injected constants.  The
tests never read DUT internals or ``out_wb1`` to *form* an answer; ``wb1`` is
only compared against the input history after the contract-specified one-edge
delay.
"""

import pytest

from suites.backend.vec_region.testbenches.wb_data_path.env.bundle import LANES
from suites.backend.vec_region.testbenches.wb_data_path.env.transactions import (
    LaneRequest,
    StimulusError,
    idle_requests,
    normalize_requests,
    single_lane_request,
)

DATA = 0xFEDCBA98765432100123456789ABCDEF
MASK128 = (1 << 128) - 1


@pytest.mark.api
@pytest.mark.scenario("S-WEN-REG")
@pytest.mark.scenario("S-PAYLOAD-CAPTURE")
@pytest.mark.scenario("S-WB1-UPDATE")
@pytest.mark.scenario("S-LANE-MAP")
async def test_single_lane_emit_accept_response_completion(wb_data_path__env):
    """One legal L3 write: emit without time, accept+wb0 at the edge, wb1 next."""

    env = wb_data_path__env
    await env.reset()
    before = int(env.backend.tick)
    emitted = env.emit(single_lane_request("L3", pdest=0x2A, data=DATA))
    assert env.last_emitted == emitted
    assert int(env.backend.tick) == before, "emission must not advance the clock"

    snapshot = await env.step()
    assert int(env.backend.tick) > before, "step must advance exactly one edge"
    assert snapshot.wb0_wen[3] == 1
    assert snapshot.wb0_pdest[3] == 0x2A
    assert snapshot.wb0_data[3] == DATA

    next_snapshot = await env.idle(1)
    assert next_snapshot.wb0_wen[3] == 0
    assert next_snapshot.wb1_data[3] == DATA

    stats = await env.finish()
    assert stats["injected"][3] == 1
    assert stats["checked_wb0"][3] == 1
    assert stats["checked_wb1"][3] == 1
    assert stats["pending"] == (0,) * 7


@pytest.mark.api
@pytest.mark.scenario("S-PAYLOAD-CAPTURE")
@pytest.mark.scenario("S-WB1-UPDATE")
@pytest.mark.scenario("S-LANE-MAP")
@pytest.mark.scenario("S-LANE-INDEP")
async def test_seven_lane_single_edge_snapshot(wb_data_path__env):
    """Seven lanes accepted on one edge, compared independently, then drained."""

    env = wb_data_path__env
    await env.reset()
    requests = tuple(
        LaneRequest(wen=1, pdest=index, data=(index + 1) << 64 | index)
        for index in range(7)
    )
    snapshot = await env.cycle(requests)
    for index in range(7):
        assert snapshot.wb0_wen[index] == 1
        assert snapshot.wb0_pdest[index] == index
        assert snapshot.wb0_data[index] == (index + 1) << 64 | index

    drained = await env.idle(1)
    for index in range(7):
        assert drained.wb1_data[index] == (index + 1) << 64 | index

    stats = await env.finish()
    assert stats["injected"] == (1,) * 7
    assert stats["checked_wb1"] == (1,) * 7
    assert stats["pending"] == (0,) * 7


@pytest.mark.api
@pytest.mark.scenario("S-LANE-MAP")
@pytest.mark.parametrize("lane,index", [(lane, index) for index, lane in enumerate(LANES)])
async def test_single_lane_fixed_mapping(wb_data_path__env, lane, index):
    """Inject one lane and confirm only its fixed output channel is driven."""

    env = wb_data_path__env
    await env.reset()
    pdest = 0x40 + index
    data = ((index + 1) * 0x01010101010101010101010101010101) & MASK128
    snapshot = await env.cycle(single_lane_request(lane, pdest=pdest, data=data))
    for other in range(7):
        if other == index:
            assert snapshot.wb0_wen[other] == 1
            assert snapshot.wb0_pdest[other] == pdest
            assert snapshot.wb0_data[other] == data
        else:
            assert snapshot.wb0_wen[other] == 0

    drained = await env.idle(1)
    assert drained.wb1_data[index] == data

    stats = await env.finish()
    assert stats["injected"] == tuple(1 if k == index else 0 for k in range(7))
    assert stats["checked_wb1"] == tuple(1 if k == index else 0 for k in range(7))
    assert stats["pending"] == (0,) * 7


@pytest.mark.api
@pytest.mark.scenario("S-PAYLOAD-CAPTURE")
@pytest.mark.scenario("S-PAYLOAD-HOLD")
@pytest.mark.scenario("S-WB1-UPDATE")
@pytest.mark.scenario("S-WB1-HOLD")
async def test_idle_hold_keeps_payload_and_wb1(wb_data_path__env):
    """After one capture, wen=0 edges hold wb0 payload and the wb1 data value."""

    env = wb_data_path__env
    await env.reset()
    index = 2
    pdest = 0x1A
    data = 0xDEADBEEFCAFEBABE0123456789ABCDEF
    snapshot = await env.cycle(single_lane_request("L2", pdest=pdest, data=data))
    assert snapshot.wb0_wen[index] == 1
    assert snapshot.wb0_pdest[index] == pdest
    assert snapshot.wb0_data[index] == data

    # First idle edge after acceptance: wb1 takes the captured data.  The idle
    # drive already changes the input pdest/data, so the wb0 hold is meaningful.
    edge1 = await env.idle(1)
    assert edge1.wb0_wen[index] == 0
    assert edge1.wb0_pdest[index] == pdest
    assert edge1.wb0_data[index] == data
    assert edge1.wb1_data[index] == data

    # Multi-cycle idle window: both registers keep the last captured value.
    held = await env.idle(2)
    assert held.wb0_wen[index] == 0
    assert held.wb0_pdest[index] == pdest
    assert held.wb0_data[index] == data
    assert held.wb1_data[index] == data

    stats = await env.finish()
    assert stats["injected"][index] == 1
    assert stats["checked_wb1"][index] == 1
    assert stats["pending"] == (0,) * 7


@pytest.mark.api
@pytest.mark.scenario("S-PAYLOAD-CAPTURE")
@pytest.mark.scenario("S-PAYLOAD-B2B-BOUNDARY")
@pytest.mark.scenario("S-WB1-UPDATE")
@pytest.mark.scenario("S-WB1-B2B-BOUNDARY")
async def test_back_to_back_writes_keep_two_stage_order(wb_data_path__env):
    """Two back-to-back writes: wb0 shows the second, wb1 lags by one edge."""

    env = wb_data_path__env
    await env.reset()
    index = 4
    first = 0x0123456789ABCDEFFEDCBA9876543210
    second = MASK128
    accept1 = await env.cycle(single_lane_request("L4", pdest=0x00, data=first))
    assert accept1.wb0_data[index] == first

    accept2 = await env.cycle(single_lane_request("L4", pdest=0x7F, data=second))
    assert accept2.wb0_wen[index] == 1
    assert accept2.wb0_pdest[index] == 0x7F
    assert accept2.wb0_data[index] == second
    assert accept2.wb1_data[index] == first, "first write reaches wb1 one edge late"

    drained = await env.idle(1)
    assert drained.wb1_data[index] == second

    stats = await env.finish()
    assert stats["injected"][index] == 2
    assert stats["checked_wb1"][index] == 2
    assert stats["pending"] == (0,) * 7


@pytest.mark.selftest
def test_api_rejects_unknown_and_missing_fields():
    with pytest.raises(StimulusError):
        normalize_requests(
            [{**request.as_mapping(), "extra": 1} for request in idle_requests()]
        )
    missing = idle_requests()
    broken = [request.as_mapping() for request in missing]
    del broken[4]["pdest"]
    with pytest.raises(StimulusError):
        normalize_requests(broken)


@pytest.mark.selftest
def test_api_rejects_wrong_lane_count_and_unknown_lane():
    with pytest.raises(StimulusError):
        normalize_requests(idle_requests()[:6])
    lanes = {lane: LaneRequest(0) for lane in ("L0", "L1", "L2", "L3", "L4", "L5", "L6")}
    with pytest.raises(StimulusError):
        normalize_requests({**lanes, "L7": LaneRequest(0)})


@pytest.mark.selftest
def test_api_rejects_over_width_fields():
    with pytest.raises(StimulusError):
        LaneRequest(wen=2)
    with pytest.raises(StimulusError):
        LaneRequest(wen=1, pdest=1 << 7)
    with pytest.raises(StimulusError):
        LaneRequest(wen=1, data=1 << 128)
    with pytest.raises(StimulusError):
        LaneRequest(wen=-1)
