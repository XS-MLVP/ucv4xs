"""Environment/fixture self-checks for the WbDataPath real-DUT harness.

These are environment checks, not DUT functional coverage credit.  Each test
uses the real native DUT and the same driver/monitor/checker path as a normal
scenario.  Negative controls inject one fault at the compare/completion/input
boundary and require the failure at that checkpoint (not a setup error).
"""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.backend.vec_region.testbenches.wb_data_path.env.checker import InputContractError
from suites.backend.vec_region.testbenches.wb_data_path.env.transactions import LaneRequest, idle_requests, request_payload

pytestmark = [pytest.mark.envcheck, pytest.mark.selftest]


def _with_lane(requests, index, request):
    values = list(requests)
    values[index] = request
    return tuple(values)


async def test_positive_legal_write_and_settlement(wb_data_path__env):
    """Legal write reaches wb0 at the edge, wb1 next, and obligations settle."""

    env = wb_data_path__env
    await env.reset()
    requests = _with_lane(idle_requests(), 0, LaneRequest(1, 0x10, 0xDEADBEEF))
    snapshot = await env.cycle(requests)
    assert snapshot.wb0_wen[0] == 1
    assert snapshot.wb0_pdest[0] == 0x10
    assert snapshot.wb0_data[0] == 0xDEADBEEF
    assert snapshot.wb1_data[0] != 0xDEADBEEF  # captured only on the next edge

    stats = await env.finish()
    assert stats["injected"][0] == 1
    assert stats["checked_wb0"][0] == 1
    assert stats["checked_wb1"][0] == 1
    assert stats["pending"] == (0,) * 7


async def test_reset_immediate_clear_preserves_known_payload(wb_data_path__env):
    """Reset clears wb0 wen immediately without rewriting payload/wb1."""

    env = wb_data_path__env
    await env.reset()
    requests = _with_lane(idle_requests(), 2, LaneRequest(1, 0x22, 0x1122334455667788))
    await env.cycle(requests)
    await env.idle(1)  # let the write reach wb1

    snapshot = await env.reset()
    assert snapshot.reset == 1
    assert snapshot.wb0_wen == (0,) * 7
    assert snapshot.wb0_pdest[2] == 0x22
    assert snapshot.wb0_data[2] == 0x1122334455667788
    assert snapshot.wb1_data[2] == 0x1122334455667788


async def test_checker_rejects_wrong_wb0_data_field(wb_data_path__env):
    """A single wrong wb0 data field is rejected at the compare checkpoint."""

    env = wb_data_path__env
    await env.reset()
    requests = _with_lane(idle_requests(), 1, LaneRequest(1, 0x11, 0xA5A5))
    snapshot = await env.cycle(requests, check=False)
    corrupted = replace(
        snapshot,
        wb0_data=(snapshot.wb0_data[0], snapshot.wb0_data[1] ^ 1) + snapshot.wb0_data[2:],
    )
    with pytest.raises(ScoreboardMismatch) as error:
        env.checker.check_cycle(corrupted)
    cause = str(error.value.__cause__)
    assert "L1 wb0 data mismatch" in cause
    assert f"tick {corrupted.tick}" in cause


async def test_checker_rejects_wrong_lane_identity(wb_data_path__env):
    """Swapping one lane's wb0 payload is rejected as a lane-identity error."""

    env = wb_data_path__env
    await env.reset()
    requests = _with_lane(idle_requests(), 3, LaneRequest(1, 0x33, 0xCAFEBABE))
    snapshot = await env.cycle(requests, check=False)
    lanes = list(snapshot.wb0_data)
    lanes[3], lanes[4] = lanes[4], lanes[3]
    corrupted = replace(snapshot, wb0_data=tuple(lanes))
    with pytest.raises(ScoreboardMismatch) as error:
        env.checker.check_cycle(corrupted)
    cause = str(error.value.__cause__)
    assert "L3 wb0 data mismatch" in cause


async def test_completion_obligation_rejects_unsettled_write(wb_data_path__env):
    """One captured write that never reaches wb1 is an unsettled obligation."""

    env = wb_data_path__env
    await env.reset()
    requests = _with_lane(idle_requests(), 5, LaneRequest(1, 0x55, 0x1234))
    await env.cycle(requests)
    assert env.checker.model.outstanding() == 1
    with pytest.raises(AssertionError) as error:
        env.checker.model.assert_settled()
    assert "L5" in str(error.value)
    assert "pending at wb1" in str(error.value)


async def test_input_contract_rejects_wen_during_reset(wb_data_path__env):
    """wen=1 while reset is asserted is an input-contract failure, not DUT FAIL."""

    env = wb_data_path__env
    env.driver.drive(request_payload(idle_requests()))
    env.reset_pin.ImmSet(1)
    env.backend.refresh_comb()
    requests = _with_lane(idle_requests(), 0, LaneRequest(1, 0x01, 0x1))
    env.driver.drive(request_payload(requests))
    await env.driver.send(request_payload(requests))
    env.monitor.capture(phase="posedge")
    snapshot = await env.monitor.recv()
    assert snapshot.reset == 1
    assert any(snapshot.req_wen)
    with pytest.raises(InputContractError) as error:
        env.checker.check_cycle(snapshot)
    assert "R-INPUT-CONTRACT" in str(error.value)
    assert "wen asserted during reset" in str(error.value)
