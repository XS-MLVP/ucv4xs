"""Basic API functional test on the real Sbuffer DUT.

One active scenario (S-ENQ-01) and one legal single-port enqueue transaction:
the request must be accepted on a real rising edge, then read back on the
first contract response (dcache.req) against an independent lane/byte model.
"""

import pytest

from ut_project.coverage import sample_group
from ut_project.env.scenario_support import (
    SbufferModel,
    check_ready,
    deassert_ports_cycle,
    drain_and_release_all,
    enqueue_req,
    fill_rows,
    observe_dcache_valid,
    offer_ports_cycle,
)


def _mask_data_bytes(data, mask):
    """Keep only data bytes selected by the expected 64-bit line byte mask."""
    kept = 0
    for byte in range(64):
        if (mask >> byte) & 1:
            kept |= ((data >> (8 * byte)) & 0xFF) << (8 * byte)
    return kept


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-01")
@pytest.mark.asyncio
async def test_basic_enqueue_single_transaction(env, ut_check):
    """Accept one legal enqueue and verify its first dcache.req response."""
    await env.reset()

    # Line-aligned tags with a non-zero 16B lane (addr[5:4] = 2) so the
    # independent model checks lane placement, not only lane 0.
    vaddr = 0x1040
    addr = 0x2060  # line tag 0x81, addr[5:4] = 2, addr[3:0] = 0
    lane = (addr >> 4) & 0x3
    req_mask = 0x0005  # bytes 0 and 2 inside the 16B lane
    req_data = 0x00AA00CC  # byte 0 = 0xCC, byte 2 = 0xAA

    accepted = await env.send_enqueue(
        0,
        vaddr=vaddr,
        data=req_data,
        mask=req_mask,
        addr=addr,
        wline=0,
        timeout_seconds=2.0,
    )
    assert accepted.accepted is True
    assert accepted.port == 0
    assert accepted.request == {
        "vaddr": vaddr,
        "data": req_data,
        "mask": req_mask,
        "addr": addr,
        "wline": 0,
    }
    sample_group("FC-ENQ-01", {"accept_pattern": "port0_only"})

    # A normal flush drains the accepted line into one dcache.req write.
    await env.pulse_flush(is_cmo=0)
    response = await env.receive_dcache_req(timeout_seconds=2.0)

    expected_mask = req_mask << (16 * lane)
    expected_data = req_data << (128 * lane)
    expected = {
        "vaddr": vaddr & ~0x3F,
        "addr": addr & ~0x3F,
        "mask": expected_mask,
        "data": _mask_data_bytes(expected_data, expected_mask),
    }
    actual = {
        "vaddr": response.payload["vaddr"],
        "addr": response.payload["addr"],
        "mask": response.payload["mask"],
        "data": _mask_data_bytes(response.payload["data"], expected_mask),
    }
    ut_check("M-ENQ-01-SINGLE", expected=expected, actual=actual)

    # FC-WRITE-02 invariant: the exported slot id is 0..15 (not slot-predicted).
    row_id = response.payload["id"]
    assert 0 <= row_id <= 15, f"dcache.req.id out of legal 0..15 range: {row_id}"

    # Complete the write transaction with a legal hit response, then verify
    # bounded completion with no extra or unconsumed response.
    await env.pulse_hit_resp(row_id & 0xF)
    await env.finish(timeout_cycles=0, observe_cycles=2, expected_pending=0)



@pytest.mark.api
@pytest.mark.scenario("S-ENQ-01")
@pytest.mark.asyncio
async def test_port1_ready_depends_on_port0_ready(env, ut_check):
    """Port 1 must not be accepted while port 0 ready is low on a full buffer."""
    await env.reset()
    model = SbufferModel()
    await fill_rows(env, model, 16, req_ready=0)
    held = await observe_dcache_valid(env, max_cycles=8)
    inflight_ptag = env.read_dcache_req(held["outputs"])["addr"] >> 6
    target = next(row for row in model.rows if row.ptag != inflight_ptag)
    blocked_insert = enqueue_req(0x1E0, 0x2E0, 0, 0x1, 0x12)
    merge_req = enqueue_req(target.ptag, target.vtag, 0, 0x2, 0x3400)
    rec, accepted = await offer_ports_cycle(
        env, {0: blocked_insert, 1: merge_req}
    )
    assert accepted[0] is False and accepted[1] is False
    check_ready(env, ut_check, "M-ENQ-01-PORT1-DEP", rec["pre_outputs"], 0, 0)
    check_ready(env, ut_check, "M-ENQ-01-PORT1-DEP", rec["pre_outputs"], 1, 0)
    hold_rec = await env.cycle()
    check_ready(
        env, ut_check, "M-ENQ-01-PORT1-DEP", hold_rec["pre_outputs"], 0, 0
    )
    check_ready(
        env, ut_check, "M-ENQ-01-PORT1-DEP", hold_rec["pre_outputs"], 1, 0
    )
    ready0 = env.read_port_ready(rec["pre_outputs"], 0)
    ready1 = env.read_port_ready(rec["pre_outputs"], 1)
    if ready0 == 0 and accepted[0] is False:
        sample_group("FC-ENQ-01", {"accept_pattern": "port0_blocked"})
    if ready0 == 0 and ready1 == 0 and accepted[1] is False:
        sample_group("FC-ENQ-01", {"accept_pattern": "port1_blocked_by_port0"})
        sample_group("FC-ENQ-07", {"ready_by_state": "port1_dep_hold"})
    await deassert_ports_cycle(env, [0, 1])
    await drain_and_release_all(
        env, model, compare=(ut_check, "M-ENQ-01-PORT1-DEP")
    )
    await env.finish(observe_cycles=2, expected_pending=0)


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-01")
@pytest.mark.asyncio
async def test_port1_only_enqueue_and_write(env, ut_check):
    """A legal port-1-only enqueue is accepted and writes its lane bytes."""
    await env.reset()
    vaddr = 0x1080
    addr = 0x20A0  # line tag 0x82, lane 2
    lane = (addr >> 4) & 0x3
    req_mask = 0x0003
    req_data = 0xBEEF
    accepted = await env.send_enqueue(
        1,
        vaddr=vaddr,
        data=req_data,
        mask=req_mask,
        addr=addr,
        wline=0,
        timeout_seconds=2.0,
    )
    if accepted.accepted:
        sample_group("FC-ENQ-01", {"accept_pattern": "port1_only"})
    assert accepted.accepted is True
    assert accepted.port == 1
    await env.pulse_flush(is_cmo=0)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    expected_mask = req_mask << (16 * lane)
    expected_data = _mask_data_bytes(req_data << (128 * lane), expected_mask)
    expected = {
        "vaddr": vaddr & ~0x3F,
        "addr": addr & ~0x3F,
        "mask": expected_mask,
        "data": expected_data,
    }
    actual = {
        "vaddr": response.payload["vaddr"],
        "addr": response.payload["addr"],
        "mask": response.payload["mask"],
        "data": _mask_data_bytes(response.payload["data"], expected_mask),
    }
    ut_check("M-ENQ-01-SINGLE", expected=expected, actual=actual)
    row_id = response.payload["id"]
    assert 0 <= row_id <= 15, f"dcache.req.id out of legal 0..15 range: {row_id}"
    await env.pulse_hit_resp(row_id & 0xF)
    await env.finish(observe_cycles=2, expected_pending=0)
