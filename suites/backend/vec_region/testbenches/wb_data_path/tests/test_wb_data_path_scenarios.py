"""Directed functional scenario tests for the WbDataPath register slice.

This file implements the five active verification scenarios that the basic
transaction-API smoke (``tests/test_basic_api.py``) does not cover:

* ``S-RESET-WEN``       - asynchronous reset immediately clears all seven wb0
  write enables, at two distinct inter-edge assertion points, and they stay 0
  for at least one full clock period before release.
* ``S-RESET-RECOVERY``  - after reset release the first rising edge resumes input
  sampling and the normal 1-edge ``wb0`` / 2-edge ``wb1`` delays, with no extra
  wait or handshake, for a single-lane and a seven-lane write.
* ``S-RESET-DATA-WB0``  - reset does not rewrite the captured ``wb0`` payload;
  the held value is not treated as a new valid transaction.
* ``S-RESET-DATA-WB1``  - reset does not rewrite the registered ``wb1`` data and
  adds no new valid ``wb1`` transaction.
* ``S-INPUT-CONTRACT``  - producer stimulus audit: inputs are held stable into
  the sampling edge, and ``wen=1`` is rejected at the API while reset is high.

Every test drives the real native ``DUTWbDataPath`` only through the environment
transaction entry points.  Expected values are derived from the pre-edge input
history, the fixed lane map and the known injected constants; the tests never
read DUT internals or use ``out_wb1`` to *form* an answer, and ``wb1`` is only
compared against the input history after the contract-specified delay.
"""

import pytest

from suites.backend.vec_region.testbenches.wb_data_path.env.bundle import LANES
from suites.backend.vec_region.testbenches.wb_data_path.env.checker import InputContractError
from suites.backend.vec_region.testbenches.wb_data_path.env.transactions import (
    LaneRequest,
    idle_requests,
    single_lane_request,
)

DATA_A = 0x0123456789ABCDEFFEDCBA9876543210
DATA_B = 0xFEDCBA98765432100123456789ABCDEF
MASK128 = (1 << 128) - 1
ALT_A = int("10" * 64, 2)
ALT_B = int("01" * 64, 2)


def _seven_lane_requests(seed=0):
    """Build seven distinct legal single-edge writes for one posedge."""

    requests = []
    for index in range(7):
        pdest = (index * 0x13 + seed * 0x11) & 0x7F
        data = (
            ((index + 1) << 120) | ((seed + 1) << 96) | (index + 1)
        ) & MASK128
        requests.append(LaneRequest(wen=1, pdest=pdest, data=data))
    return tuple(requests)


@pytest.mark.scenario("S-RESET-WEN")
async def test_reset_immediately_clears_wb0_write_enables(wb_data_path__env):
    """Two async assertion points clear all seven wb0 enables immediately."""

    env = wb_data_path__env
    await env.reset()

    # Phase A: assert reset immediately after the acceptance edge with one lane
    # in flight (wb0 wen=1) and the acknowledged write still latched at the
    # producer pins.  This is the post-edge end of the inter-edge window.
    pdest_a = 0x2A
    accept_a = await env.write("L3", pdest=pdest_a, data=DATA_A)
    assert accept_a.reset == 0
    assert accept_a.wb0_wen[3] == 1
    assert accept_a.wb0_pdest[3] == pdest_a
    assert accept_a.wb0_data[3] == DATA_A

    asserted_a = await env.assert_reset_immediate(phase="after_edge")
    assert asserted_a.phase == "reset_assert"
    assert asserted_a.reset == 1
    assert asserted_a.wb0_wen == (0,) * 7, "reset must clear every wb0 wen immediately"
    assert asserted_a.wb0_pdest[3] == pdest_a, "reset must not rewrite wb0 payload"
    assert asserted_a.wb0_data[3] == DATA_A, "reset must not rewrite wb0 payload"

    held_a = await env.hold_reset(1)
    assert held_a.reset == 1
    assert held_a.wb0_wen == (0,) * 7
    assert held_a.wb0_pdest[3] == pdest_a
    assert held_a.wb0_data[3] == DATA_A

    held_a2 = await env.hold_reset(1)
    assert held_a2.reset == 1
    assert held_a2.wb0_wen == (0,) * 7, "wb0 enables must stay cleared for a full period"
    env.release_reset()

    # Phase B: with all seven lanes in flight, withdraw the request without an
    # edge and assert reset in the later part of the inter-edge window, before
    # the next rising edge.  Same-edge assertion is deferred to S-RESET-EDGE.
    seven = _seven_lane_requests()
    accept_b = await env.cycle(seven)
    assert accept_b.reset == 0
    assert accept_b.wb0_wen == (1,) * 7
    env.emit(idle_requests())
    asserted_b = await env.assert_reset_immediate(
        drive_idle=False, phase="before_edge"
    )
    assert asserted_b.reset == 1
    assert asserted_b.wb0_wen == (0,) * 7
    for index, request in enumerate(seven):
        assert asserted_b.wb0_pdest[index] == request.pdest
        assert asserted_b.wb0_data[index] == request.data

    held_b = await env.hold_reset(1)
    assert held_b.reset == 1
    assert held_b.wb0_wen == (0,) * 7
    env.release_reset()

    released = await env.idle(1)
    assert released.reset == 0
    assert released.wb0_wen == (0,) * 7

    stats = await env.finish()
    assert stats["injected"] == (1, 1, 1, 2, 1, 1, 1)
    assert stats["checked_wb0"] == (1, 1, 1, 2, 1, 1, 1)
    assert stats["cancelled"] == (1, 1, 1, 2, 1, 1, 1)
    assert stats["pending"] == (0,) * 7


@pytest.mark.scenario("S-RESET-RECOVERY")
async def test_release_resumes_sampling_at_first_posedge(wb_data_path__env):
    """First post-release edge samples input; normal wb0/wb1 delays follow."""

    env = wb_data_path__env
    await env.reset(hold_cycles=2)

    # env.reset released with every wen=0; the next edge is the first
    # post-release posedge and must accept the new write with no extra wait.
    first_pdest = 0x15
    first = await env.write("L3", pdest=first_pdest, data=DATA_A)
    assert first.reset == 0
    assert first.wb0_wen == (0, 0, 0, 1, 0, 0, 0)
    assert first.wb0_pdest[3] == first_pdest
    assert first.wb0_data[3] == DATA_A

    seven = _seven_lane_requests(seed=3)
    snap = await env.cycle(seven)
    assert snap.reset == 0
    assert snap.wb0_wen == (1,) * 7
    for index, request in enumerate(seven):
        assert snap.wb0_pdest[index] == request.pdest
        assert snap.wb0_data[index] == request.data
    assert snap.wb1_data[3] == DATA_A, "first post-release write reaches wb1 one edge later"

    drained = await env.idle(1)
    assert drained.reset == 0
    for index, request in enumerate(seven):
        assert drained.wb1_data[index] == request.data

    stats = await env.finish()
    assert stats["injected"] == (1, 1, 1, 2, 1, 1, 1)
    assert stats["checked_wb1"] == (1, 1, 1, 2, 1, 1, 1)
    assert stats["pending"] == (0,) * 7


@pytest.mark.scenario("S-RESET-DATA-WB0")
async def test_reset_does_not_rewrite_wb0_payload(wb_data_path__env):
    """Captured wb0 payload is held across reset, only the enable is cleared."""

    env = wb_data_path__env
    await env.reset()
    pdest = 0x3C
    accept = await env.write("L2", pdest=pdest, data=DATA_B)
    assert accept.wb0_wen[2] == 1
    assert accept.wb0_pdest[2] == pdest
    assert accept.wb0_data[2] == DATA_B

    asserted = await env.assert_reset_immediate()
    assert asserted.phase == "reset_assert"
    assert asserted.reset == 1
    assert asserted.wb0_wen == (0,) * 7
    assert asserted.wb0_pdest[2] == pdest, "reset must not rewrite the captured pdest"
    assert asserted.wb0_data[2] == DATA_B, "reset must not rewrite the captured data"

    for _ in range(2):
        held = await env.hold_reset(1)
        assert held.reset == 1
        assert held.wb0_wen == (0,) * 7
        assert held.wb0_pdest[2] == pdest
        assert held.wb0_data[2] == DATA_B
    env.release_reset()

    post = await env.idle(1)
    assert post.reset == 0
    assert post.wb0_wen == (0,) * 7
    assert post.wb0_pdest[2] == pdest
    assert post.wb0_data[2] == DATA_B

    stats = await env.finish()
    assert stats["injected"][2] == 1
    assert stats["checked_wb0"][2] == 1
    assert stats["checked_wb1"][2] == 0
    assert stats["cancelled"][2] == 1
    assert stats["pending"] == (0,) * 7


@pytest.mark.scenario("S-RESET-DATA-WB1")
async def test_reset_does_not_rewrite_wb1_data(wb_data_path__env):
    """Registered wb1 data is held across reset and adds no new transaction."""

    env = wb_data_path__env
    await env.reset()
    pdest = 0x44
    accept = await env.write("L4", pdest=pdest, data=DATA_A)
    assert accept.wb0_wen[4] == 1
    drained = await env.idle(1)
    assert drained.wb0_wen[4] == 0
    assert drained.wb1_data[4] == DATA_A

    asserted = await env.assert_reset_immediate()
    assert asserted.reset == 1
    assert asserted.wb0_wen == (0,) * 7
    assert asserted.wb1_data[4] == DATA_A, "reset must not clear or rewrite wb1 data"

    held = await env.hold_reset(2)
    assert held.reset == 1
    assert held.wb0_wen == (0,) * 7
    assert held.wb1_data[4] == DATA_A
    env.release_reset()

    post = await env.idle(1)
    assert post.reset == 0
    assert post.wb1_data[4] == DATA_A
    assert post.wb0_wen[4] == 0, "the held wb1 value is not a new valid write"

    stats = await env.finish()
    assert stats["injected"][4] == 1
    assert stats["checked_wb1"][4] == 1
    assert stats["pending"] == (0,) * 7


@pytest.mark.scenario("S-INPUT-CONTRACT")
async def test_stimulus_input_contract_audit(wb_data_path__env):
    """Audit producer obligations; a reset-high wen=1 is a stimulus error."""

    env = wb_data_path__env
    await env.reset()

    request = single_lane_request("L5", pdest=0x33, data=DATA_B)
    snapshot = await env.cycle(request)
    assert snapshot.phase == "posedge"
    assert snapshot.reset == 0
    # The driver must hold the emitted bytes through the sampling edge.
    assert snapshot.req_wen == tuple(lane.wen for lane in request)
    assert snapshot.req_pdest == tuple(lane.pdest for lane in request)
    assert snapshot.req_data == tuple(lane.data for lane in request)
    await env.idle(2)

    asserted = await env.assert_reset_immediate()
    assert asserted.reset == 1
    assert asserted.req_wen == (0,) * 7, "producer must be silent during reset"

    # An attempted wen=1 while reset is high is rejected at the API boundary and
    # never reaches the DUT pins, so it cannot be a functional DUT failure.
    with pytest.raises(InputContractError):
        env.emit(single_lane_request("L0", pdest=0x01, data=0x1))
    assert all(lane.wen == 0 for lane in env.last_emitted)

    held = await env.hold_reset(1)
    assert held.reset == 1
    assert held.req_wen == (0,) * 7
    env.release_reset()

    stats = await env.finish()
    assert stats["injected"][5] == 1
    assert stats["checked_wb1"][5] == 1
    assert stats["pending"] == (0,) * 7
    assert env.checker.input_contract_violations == 0


@pytest.mark.scenario("S-PAYLOAD-CAPTURE")
@pytest.mark.scenario("S-PAYLOAD-B2B-BOUNDARY")
@pytest.mark.scenario("S-WB1-UPDATE")
@pytest.mark.scenario("S-WB1-B2B-BOUNDARY")
@pytest.mark.scenario("S-LANE-INDEP")
@pytest.mark.scenario("S-WB1-HOLD")
async def test_payload_class_and_lane_boundary_sweep(wb_data_path__env):
    """Sweep zero/ones/alternating/other payloads and pdest 0/0x7f on all lanes.

    This is a directed boundary sample, not a new requirement: every lane gets
    five consecutive writes (back-to-back edges) whose pdest alternates between
    0 and 0x7f and whose data covers all four classified 128-bit patterns, then
    one empty edge that holds the last captured payload and drives the second
    register.  A final seven-lane same-edge write checks that all channels update
    independently from their own input.  Each write is compared against the
    pre-edge input history at the real ``out_wb0``/``out_wb1`` ports by the
    checker, and ``finish`` settles every injected write.
    """

    env = wb_data_path__env
    await env.reset()

    patterns = (0, MASK128, ALT_A, ALT_B, DATA_A)
    for index, lane in enumerate(LANES):
        last_pdest = 0
        for step, data in enumerate(patterns):
            pdest = 0 if step % 2 == 0 else 0x7F
            snapshot = await env.write(lane, pdest=pdest, data=data)
            assert snapshot.wb0_wen[index] == 1
            assert snapshot.wb0_pdest[index] == pdest
            assert snapshot.wb0_data[index] == data
            last_pdest = pdest

        held = await env.idle(1)
        assert held.wb0_wen[index] == 0
        assert held.wb0_pdest[index] == last_pdest
        assert held.wb0_data[index] == patterns[-1]
        assert held.wb1_data[index] == patterns[-1], "last write reaches wb1 one edge late"

    seven = tuple(
        LaneRequest(
            wen=1,
            pdest=0x40 + index,
            data=ALT_A if index % 2 == 0 else ALT_B,
        )
        for index in range(7)
    )
    same_cycle = await env.cycle(seven)
    assert same_cycle.wb0_wen == (1,) * 7
    for index, request in enumerate(seven):
        assert same_cycle.wb0_pdest[index] == request.pdest
        assert same_cycle.wb0_data[index] == request.data

    drained = await env.idle(2)
    for index, request in enumerate(seven):
        assert drained.wb1_data[index] == request.data

    stats = await env.finish()
    assert stats["pending"] == (0,) * 7
