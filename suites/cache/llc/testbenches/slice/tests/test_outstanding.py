"""Exercise independent miss allocations before supplying any downstream data."""

import pytest
from toffee import ClockCycles

from ..env import SliceOracle, make_request
from .test_scenario_templates import _service_downstream_read


@pytest.mark.scenario("S-MEM-RSP-MULTI")
@pytest.mark.parametrize("opcode", [0x07, 0x22], ids=["read-unique", "stash-miss"])
async def test_distinct_outstanding_read_ids(slice_env, opcode):
    """Keep sixteen different sets live, then drain memory in reverse order."""
    requests = [
        make_request(opcode=opcode, addr=0x001A_0000_0000 + (i << 8),
                     txnID=0x500 + i, srcID=1, tgtID=0x21, expCompAck=0)
        for i in range(16)
    ]
    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        for port in ("out_tx_req", "out_tx_dat", "in_rx_dat", "in_rx_rsp", "in_rx_snp"):
            await slice_env.set_ready(port, 1)
        await slice_env.set_ready("out_tx_req", 0)
        pending = {}
        for i, request in enumerate(requests):
            expected = SliceOracle.alloc_req_id(request.addr, i)
            actual = await slice_env.offer(request, timeout_seconds=5.0)
            assert actual == expected and expected not in pending
            pending[expected] = request
        await ClockCycles(slice_env.clock, 32)
        assert slice_env.output_valid("out_tx_req")
        await slice_env.set_ready("out_tx_req", 1)
        observed = []
        for _ in requests:
            request = await slice_env.receive_downstream_req(timeout_seconds=5.0)
            identity = request["txnID"]
            assert identity in pending, f"unknown or repeated read {identity}"
            original = pending.pop(identity)
            assert request["addr"] == original.addr
            observed.append((request, original))
        assert not pending
        await slice_env.set_ready("in_rx_dat", 0)
        for i, (request, original) in enumerate(reversed(observed)):
            await _service_downstream_read(slice_env, request, original, 0x100 + i)
        await ClockCycles(slice_env.clock, 100)
        if opcode == 0x07:
            assert slice_env.output_valid("in_rx_dat")
        await slice_env.set_ready("in_rx_dat", 1)
        await ClockCycles(slice_env.clock, 100)
        # This contract ends at downstream issuance. Reset explicitly cancels
        # any upstream obligations without claiming successful response data.
        await slice_env.reset()
        await slice_env.finish(observe_cycles=2)


@pytest.mark.scenario("S-REQ-HS-FULL")
async def test_distinct_make_unique_response_backpressure(slice_env):
    """Block upstream completion, then match every ID independent of order."""
    requests = [
        make_request(opcode=0xC, addr=0x001B_0000_0000 + (i << 8),
                     txnID=0x700 + i, srcID=0, tgtID=0x21, expCompAck=1)
        for i in range(16)
    ]
    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("in_rx_rsp", 0)
        for i, request in enumerate(requests):
            actual = await slice_env.offer(request, timeout_seconds=5.0)
            assert actual == SliceOracle.alloc_req_id(request.addr, i)
        await ClockCycles(slice_env.clock, 48)
        assert slice_env.output_valid("in_rx_rsp")
        held = dict(slice_env.sample_output("in_rx_rsp"))
        await ClockCycles(slice_env.clock, 8)
        assert slice_env.output_valid("in_rx_rsp")
        assert dict(slice_env.sample_output("in_rx_rsp")) == held
        await slice_env.set_ready("in_rx_rsp", 1)
        remaining = {req.txnID for req in requests}
        for _ in requests:
            rsp = await slice_env.receive_rsp(timeout_seconds=5.0)
            assert rsp["txnID"] in remaining
            remaining.remove(rsp["txnID"])
        assert not remaining
        # The reset is intentional. This case checks the completion channel
        # through the last transfer and leaves CompAck replay to other tests.
        await slice_env.reset()
        await slice_env.finish(observe_cycles=2)
