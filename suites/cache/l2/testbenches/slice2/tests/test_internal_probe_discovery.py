"""Self-test that internal hint activity reaches the public hint port."""

import pytest
from toffee import FallingEdge, RisingEdge

from suites.cache.l2.testbenches.slice2.transactions import ARequest

from ._scenario_support import complete_mshr, offer_until_ready, reset_dut


@pytest.mark.asyncio
@pytest.mark.selftest
async def test_discover_internal_signal_reads(slice2_pin_env):
    slice2_env = slice2_pin_env
    await reset_dut(slice2_env)
    slice2_env.drive("l1_hint", {"ready": 0})
    slice2_env.drive("in_d", {"ready": 1})
    request = ARequest(opcode=4, param=1, size=6, source=0x63, address=0x12345000, user_needHint=1)
    slice2_env.drive("out_tx_req", {"ready": 0})
    await offer_until_ready(slice2_env, "in_a", request.bits())
    tx = None
    for _ in range(64):
        await FallingEdge(slice2_env.clock)
        snap = slice2_env.sample("out_tx_req").channel("out_tx_req")
        if snap["valid"]:
            tx = snap
            slice2_env.drive("out_tx_req", {"ready": 1})
            await RisingEdge(slice2_env.clock)
            break
        await RisingEdge(slice2_env.clock)
    assert tx is not None
    await complete_mshr(slice2_env, tx["txnID"], data=0x1234)
    names = (
        "Slice_2Dut_top.Slice_2.reqArb.io_mshrHintQInfo_valid",
        "Slice_2Dut_top.Slice_2.reqArb.io_mshrHintQInfo_bits_opcode",
        "Slice_2Dut_top.Slice_2.reqArb.io_mshrHintQInfo_bits_sourceId",
    )
    records = []
    for cycle in range(40):
        await FallingEdge(slice2_env.clock)
        hint = slice2_env.sample("l1_hint").channel("l1_hint")
        probes = {}
        for name in names:
            sig = slice2_env.dut.GetInternalSignalView(name).PackedData()
            probes[name.rsplit(".", 1)[-1]] = sig.U()
        records.append((cycle, hint["valid"], probes))
        await RisingEdge(slice2_env.clock)
    assert len(records) == 40
    assert any(probe["io_mshrHintQInfo_valid"] == 1 for _, _, probe in records)
    assert any(hint_valid == 1 for _, hint_valid, _ in records)
    active_sources = {
        probe["io_mshrHintQInfo_bits_sourceId"]
        for _, _, probe in records
        if probe["io_mshrHintQInfo_valid"] == 1
    }
    assert active_sources == {request.source}
    assert all(
        probe["io_mshrHintQInfo_bits_opcode"] == 1 for _, _, probe in records
    )
