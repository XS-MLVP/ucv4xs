"""Real DUT basic transaction API functional scenarios for DeqModule.

Stage 12 (@pytest.mark.api): each test drives legal transactions through the
env transaction API (no physical pin access and no direct Execution stepping),
observes the actual acceptance/response handshake, compares the first contract
response against independent formulas derived from the design/verification
candidate specification (docs/spec/design/DeqModule.md and
docs/spec/verification/DeqModule.md; all requirements remain inferred/open
because no independent input contract is registered), and settles all
obligations with a bounded env.finish().

The environment's single monitor consumer also compares every posedge snapshot
against the independent reference model (model.py) through checker.py; these
tests add explicit expected-value assertions and obligation settlement.
"""

import pytest

from transactions import (
    CacheableStoreTxn,
    CboRequestTxn,
    DeqLane,
    DeqTransaction,
    UncacheRequestTxn,
)

# Deterministic 16-byte data pattern with distinguishable bytes.
DATA_PATTERN = int.from_bytes(bytes((0x10 + i) & 0xFF for i in range(16)), "little")


def _rotl(value: int, bits: int, width: int) -> int:
    mask = (1 << width) - 1
    value &= mask
    bits %= width
    if bits == 0:
        return value
    return ((value << bits) | (value >> (width - bits))) & mask


def _assert_fields(actual, expected, context: str) -> None:
    for key, value in expected.items():
        assert actual[key] == value, (
            f"{context}.{key}: expected={value:#x} observed={actual[key]:#x}"
        )


def _lane0_store_expected(vaddr, paddr_high, byte_mask, data, *, wline=0):
    """Independent lane0 cacheable store formula from the design spec R-CACHE."""
    offset = vaddr & 0xF
    out_data = _rotl(data, offset * 8, 128)
    out_mask = _rotl(byte_mask, offset, 16)
    unalign_mask = (0xFFFF << offset) & 0xFFFF
    return {
        "addr": (
            ((paddr_high & 0xFFFFFFFFF) << 12) | (vaddr & 0xFF0)
        ) & ((1 << 48) - 1),
        "vaddr": (vaddr & ~0xF) & ((1 << 50) - 1),
        "data": out_data,
        "mask": out_mask & unalign_mask,
        "wline": wline,
    }


def _uncache_expected(
    vaddr, paddr_high, byte_mask, data, memory_type, ptr_value,
    rob_flag, rob_value, rob_former,
):
    """Independent uncache request field model (R-UNCACHE)."""
    offset = vaddr & 0xF
    out_data = _rotl(data, offset * 8, 128)
    out_mask = _rotl(byte_mask, offset, 16)
    half = (vaddr >> 3) & 1
    if half:
        req_data = (out_data >> 64) & ((1 << 64) - 1)
        req_mask = (out_mask >> 8) & 0xFF
    else:
        req_data = out_data & ((1 << 64) - 1)
        req_mask = out_mask & 0xFF
    return {
        "rob_idx_flag": rob_flag,
        "rob_idx_value": rob_value,
        "rob_idx_is_former": rob_former,
        "addr": (
            ((paddr_high & 0xFFFFFFFFF) << 12) | (vaddr & 0xFFF)
        ) & ((1 << 48) - 1),
        "vaddr": vaddr & ((1 << 50) - 1),
        "data": req_data,
        "mask": req_mask,
        "id": ptr_value & 0x3F,
        "nc": int(bool(memory_type & 1) and not bool(memory_type & 2)),
        "mem_back_type_mm": int(not bool(memory_type & 4)),
    }


def _cbo_dcache_expected(vaddr, paddr_high, cbo_type):
    """Independent DCache request formula (R-CBO)."""
    return {
        "req_opcode": cbo_type & 0x3,
        "req_address": (
            ((paddr_high & 0xFFFFFFFFF) << 12) | (vaddr & 0xFFF)
        ) & ((1 << 64) - 1),
    }


def _writeback_expected(memory_type, rob_flag, rob_value, rob_former, exc19=0, exc7=0):
    """Independent writeBack payload decode (R-WB/R-EXC)."""
    return {
        "valid": 1,
        "rob_idx_flag": rob_flag,
        "rob_idx_value": rob_value,
        "rob_idx_is_former": rob_former,
        "exc_19": exc19,
        "exc_7": exc7,
        "debug_is_mmio": int(bool(memory_type & 2)),
        "debug_is_ncio": int(bool(memory_type & 1) and not bool(memory_type & 2)),
    }


def _exception_expected(
    memory_type, rob_flag, rob_value, rob_former, vaddr, is_hyper, exc19=0, exc7=0
):
    """Independent exceptionInfo payload decode (R-EXC)."""
    return {
        "valid": 1,
        "rob_idx_flag": rob_flag,
        "rob_idx_value": rob_value,
        "rob_idx_is_former": rob_former,
        "exc_19": exc19,
        "exc_7": exc7,
        "vaddr": vaddr & ((1 << 64) - 1),
        "is_hyper": is_hyper & 1,
    }


@pytest.mark.api
@pytest.mark.scenario("S-RESET-IDLE")
async def test_reset_idle_converges_and_accepts_store(env):
    """S-RESET-IDLE: reset clears observable state; a new store is accepted."""
    await env.update_inputs(2, reset=1)
    during = env.last_snapshot
    assert during is not None
    for channel, field in (
        ("sbuffer_req0", "valid"),
        ("sbuffer_req1", "valid"),
        ("uncache_req", "valid"),
        ("dcache", "req_valid"),
        ("dcache", "resp_ready"),
        ("writeback", "valid"),
        ("exception_info", "valid"),
        ("sbuffer_ctrl", "flush"),
        ("sbuffer_ctrl", "force_write"),
        ("mmio_busy", "mmio_busy"),
        ("counts", "rdata_move_cnt"),
        ("counts", "sq_deq_cnt"),
    ):
        assert during.outputs[channel][field] == 0, f"reset-high {channel}.{field}"
    await env.update_inputs(1, reset=0)
    after_reset = env.last_snapshot
    assert after_reset is not None
    assert after_reset.outputs["sbuffer_req0"]["valid"] == 0
    assert after_reset.outputs["writeback"]["valid"] == 0
    assert after_reset.outputs["mmio_busy"]["mmio_busy"] == 0

    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    vaddr, paddr_high, byte_mask, data = 0x1004, 0x12, 0xFFFF, DATA_PATTERN
    txn = CacheableStoreTxn(
        vaddr=vaddr, paddr_high=paddr_high, byte_mask=byte_mask,
        data=data, is_hyper=1,
    )
    handle = await env.offer(txn)
    assert handle.kind == "sbuffer_req"
    offer_snap = env.last_snapshot
    assert offer_snap.outputs["sbuffer_req0"]["valid"] == 0  # no flow-through
    assert offer_snap.outputs["counts"]["rdata_move_cnt"] == 1

    acceptance = await handle.wait_accepted(timeout_cycles=4)
    assert acceptance.action in ("accept", "complete")
    assert handle.accepted and handle.completed
    snap = env.last_snapshot
    req0 = snap.outputs["sbuffer_req0"]
    assert req0["valid"] == 1
    _assert_fields(
        req0, _lane0_store_expected(vaddr, paddr_high, byte_mask, data),
        "sbuffer_req0(reset-idle)",
    )

    counts = await env.finish(
        timeout_cycles=4, observe_cycles=2, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    assert counts["completed"] >= 1
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CACHE-LANE0-ALIGN")
@pytest.mark.parametrize("offset", list(range(16)))
async def test_cacheable_store_lane0_alignment(env, offset):
    """S-CACHE-LANE0-ALIGN: all 16 offsets rotate/mask and register output."""
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    vaddr = 0x1000 + offset
    paddr_high = 0x12
    byte_mask = 0xFFFF
    if offset == 0:
        byte_mask = 0x00FF
    elif offset == 15:
        byte_mask = 0xFF00
    data = DATA_PATTERN
    txn = CacheableStoreTxn(
        vaddr=vaddr, paddr_high=paddr_high, byte_mask=byte_mask, data=data
    )
    handle = await env.offer(txn)
    offer_snap = env.last_snapshot
    assert offer_snap.outputs["sbuffer_req0"]["valid"] == 0
    assert offer_snap.outputs["counts"]["rdata_move_cnt"] == 1
    acceptance = await handle.wait_accepted(timeout_cycles=4)
    assert acceptance.action in ("accept", "complete")
    snap = env.last_snapshot
    req0 = snap.outputs["sbuffer_req0"]
    assert req0["valid"] == 1
    _assert_fields(
        req0, _lane0_store_expected(vaddr, paddr_high, byte_mask, data),
        f"sbuffer_req0[offset={offset}]",
    )
    assert req0["wline"] == 0
    assert env.inputs.rdata0_committed == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-UNCACHE-REQ-FIELDS", "S-UNCACHE-BACKPRESSURE-HOLD")
@pytest.mark.parametrize(
    "memory_type,vaddr",
    [(0b001, 0x2004), (0b010, 0x3008), (0b101, 0x4004), (0b111, 0x5008)],
    ids=["nc001", "mmio010", "nc101", "mmio111"],
)
async def test_uncache_request_fields_and_backpressure(env, memory_type, vaddr):
    """S-UNCACHE-REQ-FIELDS/BACKPRESSURE: payload fields and ready=0 hold."""
    await env.reset()
    paddr_high = 0x34
    byte_mask = 0x0F0F
    data = DATA_PATTERN
    ptr_value = 0x2A
    rob_flag, rob_value, rob_former = 1, 0x5A, 1
    env.set_controls(
        uncache_req_ready=0,
        head_rob_flag=rob_flag,
        head_rob_value=rob_value,
        head_rob_is_former=rob_former,
        rdata_ptr0_first_flag=1,
        rdata_ptr0_second_flag=0,
        rdata_ptr0_value=ptr_value,
    )
    txn = UncacheRequestTxn(
        vaddr=vaddr, paddr_high=paddr_high, byte_mask=byte_mask,
        data=data, memory_type=memory_type, is_hyper=1,
    )
    handle = await env.offer(txn)
    assert handle.kind == "uncache"
    expected = _uncache_expected(
        vaddr, paddr_high, byte_mask, data, memory_type, ptr_value,
        rob_flag, rob_value, rob_former,
    )
    await env.step(1)
    held = env.last_snapshot
    assert held.outputs["uncache_req"]["valid"] == 1
    assert held.outputs["mmio_busy"]["mmio_busy"] == 1
    _assert_fields(
        held.outputs["uncache_req"], expected, "uncache_req(backpressure)"
    )
    await env.step(1)
    held2 = env.last_snapshot
    assert held2.outputs["uncache_req"]["valid"] == 1
    _assert_fields(
        held2.outputs["uncache_req"], expected, "uncache_req(backpressure2)"
    )

    env.set_controls(uncache_req_ready=1)
    acceptance = await handle.wait_accepted(timeout_cycles=4)
    assert acceptance.action == "accept"
    assert acceptance.identity["id"] == ptr_value & 0x3F
    assert acceptance.identity["nc"] == expected["nc"]
    snap = env.last_snapshot
    assert snap.outputs["uncache_req"]["valid"] == 1
    _assert_fields(snap.outputs["uncache_req"], expected, "uncache_req(accept)")
    assert snap.outputs["counts"]["rdata_move_cnt"] == 0

    if expected["nc"]:
        env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=0)
        completion = await handle.wait_completed(timeout_cycles=4)
        assert completion.action == "complete"
        assert completion.identity["path"] == "nc_idresp"
        env.set_controls(uncache_id_resp_valid=0)
    else:
        env.set_controls(uncache_resp_valid=1)
        await env.step(1)
        env.set_controls(uncache_resp_valid=0, writeback_ready=1)
        completion = await handle.wait_completed(timeout_cycles=4)
        assert completion.action == "complete"
        assert completion.identity["path"] == "mmio_writeback"
        env.set_controls(writeback_ready=0)
    assert handle.completed
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    assert counts["completed"] >= 1


@pytest.mark.api
@pytest.mark.scenario(
    "S-NC-IDRESP-COMPLETE", "S-MMIOBUSY-SCOPE", "S-RDATAMOVE-COMPLETE-A"
)
async def test_nc_idresp_completion(env):
    """S-NC-IDRESP-COMPLETE: is2lq=1 does not end; is2lq=0 ends with +1 move."""
    await env.reset()
    vaddr, paddr_high, byte_mask = 0x2004, 0x34, 0xFFFF
    data = DATA_PATTERN
    memory_type = 0b001
    ptr_value = 0x12
    env.set_controls(
        uncache_req_ready=1,
        head_rob_flag=0, head_rob_value=0x11, head_rob_is_former=0,
        rdata_ptr0_first_flag=0, rdata_ptr0_second_flag=0,
        rdata_ptr0_value=ptr_value,
    )
    txn = UncacheRequestTxn(
        vaddr=vaddr, paddr_high=paddr_high, byte_mask=byte_mask,
        data=data, memory_type=memory_type,
    )
    handle = await env.offer(txn)
    assert handle.kind == "uncache"
    acceptance = await handle.wait_accepted(timeout_cycles=4)
    assert acceptance.action == "accept"
    snap = env.last_snapshot
    assert snap.outputs["uncache_req"]["valid"] == 1
    assert snap.outputs["mmio_busy"]["mmio_busy"] == 1
    assert snap.outputs["counts"]["rdata_move_cnt"] == 0

    env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=1)
    await env.step(1)
    wait_snap = env.last_snapshot
    assert not handle.completed
    assert wait_snap.outputs["uncache_req"]["valid"] == 0
    assert wait_snap.outputs["mmio_busy"]["mmio_busy"] == 1
    assert wait_snap.outputs["counts"]["rdata_move_cnt"] == 0
    assert wait_snap.outputs["writeback"]["valid"] == 0
    assert wait_snap.outputs["exception_info"]["valid"] == 0

    env.set_controls(uncache_id_resp_is2lq=0)
    response = await handle.wait_response(timeout_cycles=4)
    assert response.action == "complete"
    assert response.identity["path"] == "nc_idresp"
    assert handle.completed
    done_snap = env.last_snapshot
    assert done_snap.outputs["uncache_req"]["valid"] == 0
    assert done_snap.outputs["mmio_busy"]["mmio_busy"] == 1  # pre-edge state2
    assert done_snap.outputs["counts"]["rdata_move_cnt"] == 1
    assert done_snap.outputs["writeback"]["valid"] == 0
    env.set_controls(uncache_id_resp_valid=0)
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    after = env.last_snapshot
    assert after.outputs["mmio_busy"]["mmio_busy"] == 0
    assert after.outputs["uncache_req"]["valid"] == 0
    assert after.outputs["writeback"]["valid"] == 0
    assert after.outputs["counts"]["rdata_move_cnt"] == 0


@pytest.mark.api
@pytest.mark.scenario(
    "S-MMIO-RESP-WB", "S-WB-MMIO-PAYLOAD", "S-RDATAMOVE-COMPLETE-A",
    "S-MMIOBUSY-SCOPE",
)
@pytest.mark.parametrize("memory_type", [0b010, 0b111], ids=["mmio010", "mmio111"])
async def test_mmio_resp_writeback_payload(env, memory_type):
    """S-MMIO-RESP-WB: resp sampling, writeback payload, fire rdata move."""
    await env.reset()
    vaddr, paddr_high, byte_mask = 0x3008, 0x56, 0x00FF
    data = DATA_PATTERN
    ptr_value = 0x2A
    rob_flag, rob_value, rob_former = 0, 0x33, 1
    env.set_controls(
        uncache_req_ready=1,
        writeback_ready=0,
        head_rob_flag=rob_flag,
        head_rob_value=rob_value,
        head_rob_is_former=rob_former,
        rdata_ptr0_first_flag=0, rdata_ptr0_second_flag=0,
        rdata_ptr0_value=ptr_value,
    )
    txn = UncacheRequestTxn(
        vaddr=vaddr, paddr_high=paddr_high, byte_mask=byte_mask,
        data=data, memory_type=memory_type, is_hyper=1,
    )
    handle = await env.offer(txn)
    expected_req = _uncache_expected(
        vaddr, paddr_high, byte_mask, data, memory_type, ptr_value,
        rob_flag, rob_value, rob_former,
    )
    acceptance = await handle.wait_accepted(timeout_cycles=4)
    assert acceptance.action == "accept"
    snap = env.last_snapshot
    assert snap.outputs["uncache_req"]["valid"] == 1
    _assert_fields(snap.outputs["uncache_req"], expected_req, "uncache_req(accept)")
    assert snap.outputs["mmio_busy"]["mmio_busy"] == 1
    assert snap.outputs["counts"]["rdata_move_cnt"] == 0

    env.set_controls(uncache_resp_valid=1)
    await env.step(1)
    state3_snap = env.last_snapshot
    assert state3_snap.outputs["uncache_req"]["valid"] == 0
    assert state3_snap.outputs["writeback"]["valid"] == 0
    assert state3_snap.outputs["mmio_busy"]["mmio_busy"] == 1
    env.set_controls(uncache_resp_valid=0)

    await env.step(1)
    wb_snap = env.last_snapshot
    assert wb_snap.outputs["writeback"]["valid"] == 1
    assert wb_snap.outputs["exception_info"]["valid"] == 1
    _assert_fields(
        wb_snap.outputs["writeback"],
        _writeback_expected(memory_type, rob_flag, rob_value, rob_former),
        "writeback(backpressure)",
    )
    _assert_fields(
        wb_snap.outputs["exception_info"],
        _exception_expected(memory_type, rob_flag, rob_value, rob_former, vaddr, 1),
        "exception_info(backpressure)",
    )
    assert wb_snap.outputs["counts"]["rdata_move_cnt"] == 0

    env.set_controls(writeback_ready=1)
    completion = await handle.wait_completed(timeout_cycles=4)
    assert completion.action == "complete"
    assert completion.identity["path"] == "mmio_writeback"
    assert handle.completed
    fire_snap = env.last_snapshot
    assert fire_snap.outputs["writeback"]["valid"] == 1
    assert fire_snap.outputs["exception_info"]["valid"] == 1
    _assert_fields(
        fire_snap.outputs["writeback"],
        _writeback_expected(memory_type, rob_flag, rob_value, rob_former),
        "writeback(fire)",
    )
    _assert_fields(
        fire_snap.outputs["exception_info"],
        _exception_expected(memory_type, rob_flag, rob_value, rob_former, vaddr, 1),
        "exception_info(fire)",
    )
    assert fire_snap.outputs["counts"]["rdata_move_cnt"] == 1
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    after = env.last_snapshot
    assert after.outputs["writeback"]["valid"] == 0
    assert after.outputs["mmio_busy"]["mmio_busy"] == 0


@pytest.mark.api
@pytest.mark.scenario(
    "S-CBO-NONZERO-FLOW", "S-WB-CBO-PAYLOAD", "S-CBO-WAIT-BOUNDARY",
    "S-RDATAMOVE-COMPLETE-A",
)
@pytest.mark.parametrize("cbo_type", [0, 1, 2], ids=["cbo0", "cbo1", "cbo2"])
async def test_cbo_nonzero_dcache_flow(env, cbo_type):
    """S-CBO-NONZERO-FLOW: flush, DCache req/resp, writeback, bounded waits."""
    await env.reset()
    vaddr, paddr_high, byte_mask = 0x4004, 0x78, 0x5A5A
    data = DATA_PATTERN
    memory_type = 0b000
    rob_flag, rob_value, rob_former = 1, 0x44, 0
    env.set_controls(
        dcache_req_ready=0,
        sbuffer_resp_empty=1,
        writeback_ready=1,
        head_rob_flag=rob_flag,
        head_rob_value=rob_value,
        head_rob_is_former=rob_former,
    )
    txn = CboRequestTxn(
        vaddr=vaddr, paddr_high=paddr_high, byte_mask=byte_mask,
        data=data, cbo_type=cbo_type, memory_type=memory_type,
    )
    handle = await env.offer(txn)
    assert handle.kind == "cbo"
    offer_snap = env.last_snapshot
    assert offer_snap.outputs["sbuffer_ctrl"]["flush"] == 0
    assert offer_snap.outputs["dcache"]["req_valid"] == 0

    await env.step(1)
    flush_snap = env.last_snapshot
    assert flush_snap.outputs["sbuffer_ctrl"]["flush"] == 1
    assert flush_snap.outputs["dcache"]["req_valid"] == 0
    assert flush_snap.outputs["sbuffer_req0"]["valid"] == 0
    assert flush_snap.outputs["sbuffer_req1"]["valid"] == 0

    await env.step(1)
    held_req = env.last_snapshot
    assert held_req.outputs["dcache"]["req_valid"] == 1
    assert held_req.outputs["dcache"]["resp_ready"] == 0
    _assert_fields(
        held_req.outputs["dcache"],
        _cbo_dcache_expected(vaddr, paddr_high, cbo_type),
        "dcache(hold)",
    )
    assert held_req.outputs["counts"]["rdata_move_cnt"] == 0

    env.set_controls(dcache_req_ready=1)
    acceptance = await handle.wait_accepted(timeout_cycles=4)
    assert acceptance.action == "accept"
    assert acceptance.identity["opcode"] == cbo_type & 0x3
    assert handle.accepted and not handle.completed
    acc_snap = env.last_snapshot
    _assert_fields(
        acc_snap.outputs["dcache"],
        _cbo_dcache_expected(vaddr, paddr_high, cbo_type),
        "dcache(accept)",
    )
    assert acc_snap.outputs["dcache"]["req_valid"] == 1

    await env.step(1)
    wait_resp = env.last_snapshot
    assert wait_resp.outputs["dcache"]["resp_ready"] == 1
    assert wait_resp.outputs["dcache"]["req_valid"] == 0
    assert wait_resp.outputs["writeback"]["valid"] == 0

    env.set_controls(
        dcache_resp_valid=1, dcache_resp_corrupt=0, dcache_resp_denied=0
    )
    response = await handle.wait_response(timeout_cycles=4)
    assert response.action == "response"
    assert response.identity["corrupt"] == 0
    assert response.identity["denied"] == 0
    assert handle.accepted and not handle.completed
    resp_snap = env.last_snapshot
    assert resp_snap.outputs["dcache"]["resp_ready"] == 1
    assert resp_snap.outputs["writeback"]["valid"] == 0
    env.set_controls(dcache_resp_valid=0)

    completion = await handle.wait_completed(timeout_cycles=4)
    assert completion.action == "complete"
    assert completion.identity["path"] == "cbo_writeback"
    assert handle.completed
    wb_snap = env.last_snapshot
    assert wb_snap.outputs["writeback"]["valid"] == 1
    assert wb_snap.outputs["exception_info"]["valid"] == 1
    _assert_fields(
        wb_snap.outputs["writeback"],
        _writeback_expected(memory_type, rob_flag, rob_value, rob_former),
        "writeback(cbo)",
    )
    _assert_fields(
        wb_snap.outputs["exception_info"],
        _exception_expected(memory_type, rob_flag, rob_value, rob_former, vaddr, 0),
        "exception_info(cbo)",
    )
    assert wb_snap.outputs["counts"]["rdata_move_cnt"] == 1
    assert wb_snap.outputs["mmio_busy"]["mmio_busy"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    after = env.last_snapshot
    assert after.outputs["writeback"]["valid"] == 0
    assert after.outputs["sbuffer_ctrl"]["flush"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CBO-ZERO-FLOW", "S-WLINE-CBO-ZERO", "S-WB-CBO-PAYLOAD")
async def test_cbo_zero_flow_wline(env):
    """S-CBO-ZERO-FLOW: state1 wline=1 Sbuffer request, flush, writeback."""
    await env.reset()
    vaddr, paddr_high, byte_mask = 0x5004, 0x22, 0xFFFF
    data = DATA_PATTERN
    memory_type = 0b000
    rob_flag, rob_value, rob_former = 0, 0x21, 1
    env.set_controls(
        sbuffer_req0_ready=1,
        sbuffer_req1_ready=1,
        sbuffer_resp_empty=0,
        writeback_ready=1,
        head_rob_flag=rob_flag,
        head_rob_value=rob_value,
        head_rob_is_former=rob_former,
    )
    txn = CboRequestTxn(
        vaddr=vaddr, paddr_high=paddr_high, byte_mask=byte_mask,
        data=data, cbo_type=0b11, memory_type=memory_type, is_hyper=1,
    )
    handle = await env.offer(txn)
    assert handle.kind == "cbo"
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0

    await env.step(1)
    enq_snap = env.last_snapshot
    assert enq_snap.outputs["sbuffer_req0"]["valid"] == 0
    assert enq_snap.outputs["counts"]["rdata_move_cnt"] == 0

    await env.step(1)
    req_snap = env.last_snapshot
    req0 = req_snap.outputs["sbuffer_req0"]
    assert req0["valid"] == 1
    _assert_fields(
        req0,
        _lane0_store_expected(vaddr, paddr_high, byte_mask, data, wline=1),
        "sbuffer_req0(cbo-zero)",
    )
    assert req_snap.outputs["sbuffer_req1"]["valid"] == 0
    assert req_snap.outputs["sbuffer_ctrl"]["flush"] == 1
    assert req_snap.outputs["counts"]["rdata_move_cnt"] == 0  # headIsCboZero P=0

    env.set_controls(sbuffer_resp_empty=1)
    await env.step(1)
    drain_snap = env.last_snapshot
    assert drain_snap.outputs["sbuffer_req0"]["valid"] == 0
    assert drain_snap.outputs["sbuffer_ctrl"]["flush"] == 1

    completion = await handle.wait_completed(timeout_cycles=4)
    assert completion.action == "complete"
    assert completion.identity["path"] == "cbo_writeback"
    assert handle.completed
    wb_snap = env.last_snapshot
    assert wb_snap.outputs["writeback"]["valid"] == 1
    assert wb_snap.outputs["exception_info"]["valid"] == 1
    _assert_fields(
        wb_snap.outputs["writeback"],
        _writeback_expected(memory_type, rob_flag, rob_value, rob_former),
        "writeback(cbo-zero)",
    )
    _assert_fields(
        wb_snap.outputs["exception_info"],
        _exception_expected(memory_type, rob_flag, rob_value, rob_former, vaddr, 1),
        "exception_info(cbo-zero)",
    )
    assert wb_snap.outputs["counts"]["rdata_move_cnt"] == 1
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    after = env.last_snapshot
    assert after.outputs["sbuffer_ctrl"]["flush"] == 0
    assert after.outputs["writeback"]["valid"] == 0
    assert after.outputs["sbuffer_req0"]["valid"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-BP-FILL-DRAIN")
async def test_backpressure_fill_drain_order(env):
    """S-BP-FILL-DRAIN: fill two slots with ready=0, then drain in order."""
    await env.reset()
    env.set_controls(sbuffer_req0_ready=0, sbuffer_req1_ready=0)
    s1 = dict(vaddr=0x1000, paddr_high=0x12, byte_mask=0xFFFF, data=DATA_PATTERN)
    s2 = dict(vaddr=0x2010, paddr_high=0x34, byte_mask=0x00FF, data=DATA_PATTERN ^ 0x0F0F0F0F)
    h1 = await env.offer(CacheableStoreTxn(**s1))
    off1 = env.last_snapshot
    assert off1.outputs["sbuffer_req0"]["valid"] == 0
    assert off1.outputs["counts"]["rdata_move_cnt"] == 1
    h2 = await env.offer(CacheableStoreTxn(**s2))
    off2 = env.last_snapshot
    assert off2.outputs["sbuffer_req0"]["valid"] == 1
    _assert_fields(
        off2.outputs["sbuffer_req0"], _lane0_store_expected(**s1),
        "sbuffer_req0(fill-offer2)",
    )
    assert off2.outputs["sbuffer_req1"]["valid"] == 0
    assert off2.outputs["counts"]["rdata_move_cnt"] == 1

    await env.step(1)
    full = env.last_snapshot
    assert full.outputs["sbuffer_req0"]["valid"] == 1
    assert full.outputs["sbuffer_req1"]["valid"] == 1
    _assert_fields(
        full.outputs["sbuffer_req0"], _lane0_store_expected(**s1),
        "sbuffer_req0(full)",
    )
    _assert_fields(
        full.outputs["sbuffer_req1"], _lane0_store_expected(**s2),
        "sbuffer_req1(full)",
    )
    assert not h1.completed and not h2.completed

    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    acc1 = await h1.wait_accepted(timeout_cycles=4)
    assert acc1.action == "complete"
    assert h1.completion_event.identity["port"] == 0
    drain = env.last_snapshot
    assert drain.outputs["sbuffer_req0"]["valid"] == 1
    assert drain.outputs["sbuffer_req1"]["valid"] == 1
    _assert_fields(
        drain.outputs["sbuffer_req0"], _lane0_store_expected(**s1),
        "sbuffer_req0(drain)",
    )
    _assert_fields(
        drain.outputs["sbuffer_req1"], _lane0_store_expected(**s2),
        "sbuffer_req1(drain)",
    )
    acc2 = await h2.wait_accepted(timeout_cycles=4)
    assert acc2.action == "complete"
    assert h2.completion_event.identity["port"] == 1
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=2, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    after = env.last_snapshot
    assert after.outputs["sbuffer_req0"]["valid"] == 0
    assert after.outputs["sbuffer_req1"]["valid"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-BP-SAME-CYCLE-REUSE")
async def test_backpressure_same_cycle_reuse(env):
    """S-BP-SAME-CYCLE-REUSE: full queue fires one slot and reuses it same edge."""
    await env.reset()
    env.set_controls(sbuffer_req0_ready=0, sbuffer_req1_ready=0)
    s1 = dict(vaddr=0x1000, paddr_high=0x12, byte_mask=0xFFFF, data=DATA_PATTERN)
    s2 = dict(vaddr=0x2010, paddr_high=0x34, byte_mask=0x00FF, data=DATA_PATTERN ^ 0x55555555)
    s3 = dict(vaddr=0x3020, paddr_high=0x56, byte_mask=0x0FF0, data=DATA_PATTERN ^ 0xAAAAAAAA)
    h1 = await env.offer(CacheableStoreTxn(**s1))
    h2 = await env.offer(CacheableStoreTxn(**s2))
    assert not h1.completed and not h2.completed

    env.set_controls(sbuffer_req0_ready=1)
    h3 = await env.offer(CacheableStoreTxn(**s3))
    reuse_snap = env.last_snapshot
    assert reuse_snap.outputs["sbuffer_req0"]["valid"] == 1
    assert reuse_snap.outputs["sbuffer_req1"]["valid"] == 1
    _assert_fields(
        reuse_snap.outputs["sbuffer_req0"], _lane0_store_expected(**s1),
        "sbuffer_req0(reuse-edge)",
    )
    _assert_fields(
        reuse_snap.outputs["sbuffer_req1"], _lane0_store_expected(**s2),
        "sbuffer_req1(reuse-edge)",
    )
    assert h1.completed
    assert h1.completion_event.identity["port"] == 0

    await env.step(1)
    post = env.last_snapshot
    assert post.outputs["sbuffer_req0"]["valid"] == 1
    assert post.outputs["sbuffer_req1"]["valid"] == 1
    _assert_fields(
        post.outputs["sbuffer_req0"], _lane0_store_expected(**s2),
        "sbuffer_req0(post-reuse)",
    )
    _assert_fields(
        post.outputs["sbuffer_req1"], _lane0_store_expected(**s3),
        "sbuffer_req1(post-reuse)",
    )
    assert h2.completed
    assert h2.completion_event.identity["port"] == 0

    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    acc3 = await h3.wait_accepted(timeout_cycles=4)
    assert acc3.action == "complete"
    assert h3.completion_event.identity["port"] == 0
    final_snap = env.last_snapshot
    assert final_snap.outputs["sbuffer_req0"]["valid"] == 1
    _assert_fields(
        final_snap.outputs["sbuffer_req0"], _lane0_store_expected(**s3),
        "sbuffer_req0(final-reuse)",
    )
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=2, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0
    assert env.last_snapshot.outputs["sbuffer_req1"]["valid"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CREDIT-DEQ-BOUNDARY", "S-UQREADY-MATCH-MISMATCH")
async def test_deq_credit_boundary_and_uq_ready(env):
    """S-CREDIT-DEQ-BOUNDARY/UQREADY: deqMask thresholds, 8-bit ptr, UQ ready."""
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    store = CacheableStoreTxn(
        vaddr=0x1000, paddr_high=0x12, byte_mask=0xFFFF, data=DATA_PATTERN
    )
    h = await env.offer(store)
    await h.wait_accepted(timeout_cycles=4)
    assert h.completed  # one lane0 fire adds one credit

    ptr0 = (0, 1, 0x3F)
    ptr1 = (1, 0, 0x20)

    def _sqptr(flags_value):
        return (
            ((flags_value[0] & 1) << 7)
            | ((flags_value[1] & 1) << 6)
            | (flags_value[2] & 0x3F)
        )

    def _assert_next(snap, p0, p1, count):
        n0 = (p0 + count) & 0xFF
        n1 = (p1 + count) & 0xFF
        pe = snap.outputs["ptr_ext"]
        assert (
            pe["deq_next0_first_flag"], pe["deq_next0_second_flag"],
            pe["deq_next0_value"],
        ) == ((n0 >> 7) & 1, (n0 >> 6) & 1, n0 & 0x3F)
        assert (
            pe["deq_next1_first_flag"], pe["deq_next1_second_flag"],
            pe["deq_next1_value"],
        ) == ((n1 >> 7) & 1, (n1 >> 6) & 1, n1 & 0x3F)

    p0, p1 = _sqptr(ptr0), _sqptr(ptr1)
    env.set_controls(
        deq_ptr0_first_flag=ptr0[0], deq_ptr0_second_flag=ptr0[1],
        deq_ptr0_value=ptr0[2],
        deq_ptr1_first_flag=ptr1[0], deq_ptr1_second_flag=ptr1[1],
        deq_ptr1_value=ptr1[2],
        uq_sq_idx_first_flag=ptr0[0], uq_sq_idx_second_flag=ptr0[1],
        uq_sq_idx_value=ptr0[2],
        uq_valid=0,
    )
    both_uses = DeqTransaction(
        lane0=DeqLane(committed=1, memory_type=0),
        lane1=DeqLane(committed=1, memory_type=0),
    )

    # credit=1: both lanes use credit -> only lane0 fires (lane1 needs >=2).
    snap = await env.apply_deq(both_uses)
    assert snap.outputs["counts"]["sq_deq_cnt"] == 1
    _assert_next(snap, p0, p1, 1)
    # UQ ready matches complete 8-bit pointer and deqCount!=0, ignoring valid=0.
    assert snap.outputs["unalign_queue"]["ready"] == 1

    # credit is now 0: same request yields zero deq count and ready=0.
    snap0 = await env.apply_deq(both_uses)
    assert snap0.outputs["counts"]["sq_deq_cnt"] == 0
    _assert_next(snap0, p0, p1, 0)
    assert snap0.outputs["unalign_queue"]["ready"] == 0

    non_use = DeqTransaction(
        lane0=DeqLane(committed=1, handle_finish=1, memory_type=0b001),
    )
    snap_nu = await env.apply_deq(non_use)
    assert snap_nu.outputs["counts"]["sq_deq_cnt"] == 1
    _assert_next(snap_nu, p0, p1, 1)
    assert snap_nu.outputs["unalign_queue"]["ready"] == 1

    # Flags differ with same value -> no match.
    env.set_controls(
        uq_sq_idx_first_flag=1, uq_sq_idx_second_flag=1, uq_valid=1
    )
    snap_mm = await env.apply_deq(non_use)
    assert snap_mm.outputs["counts"]["sq_deq_cnt"] == 1
    assert snap_mm.outputs["unalign_queue"]["ready"] == 0

    # Value differs -> no match.
    env.set_controls(
        uq_sq_idx_first_flag=ptr0[0], uq_sq_idx_second_flag=ptr0[1],
        uq_sq_idx_value=0x3E, uq_valid=1,
    )
    snap_vm = await env.apply_deq(non_use)
    assert snap_vm.outputs["counts"]["sq_deq_cnt"] == 1
    assert snap_vm.outputs["unalign_queue"]["ready"] == 0

    # Match with valid=1 also ready (ready does not depend on valid).
    env.set_controls(
        uq_sq_idx_first_flag=ptr0[0], uq_sq_idx_second_flag=ptr0[1],
        uq_sq_idx_value=ptr0[2], uq_valid=1,
    )
    snap_v1 = await env.apply_deq(non_use)
    assert snap_v1.outputs["unalign_queue"]["ready"] == 1

    both_non_use = DeqTransaction(
        lane0=DeqLane(committed=1, handle_finish=1, memory_type=0b001),
        lane1=DeqLane(committed=1, handle_finish=1, memory_type=0b001),
    )
    snap2 = await env.apply_deq(both_non_use)
    assert snap2.outputs["counts"]["sq_deq_cnt"] == 2
    _assert_next(snap2, p0, p1, 2)

    # Prime two credits via two lane0 store fires, then both lanes consume.
    for _ in range(2):
        hh = await env.offer(store)
        await hh.wait_accepted(timeout_cycles=4)
        assert hh.completed
    snap_c2 = await env.apply_deq(both_uses)
    assert snap_c2.outputs["counts"]["sq_deq_cnt"] == 2
    _assert_next(snap_c2, p0, p1, 2)
    assert snap_c2.outputs["unalign_queue"]["ready"] == 1
    snap_c0 = await env.apply_deq(both_uses)
    assert snap_c0.outputs["counts"]["sq_deq_cnt"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CREDIT-DEQ-INDEPENDENCE")
async def test_deq_credit_independence_from_rdata_gates(env):
    """S-CREDIT-DEQ-INDEPENDENCE: deqMask ignores rdata dataValid/addrValid/hasException."""
    await env.reset()
    env.set_controls(
        deq_ptr0_first_flag=0, deq_ptr0_second_flag=0, deq_ptr0_value=0x10,
        deq_ptr1_first_flag=0, deq_ptr1_second_flag=0, deq_ptr1_value=0x20,
    )
    txn = DeqTransaction(
        lane0=DeqLane(committed=1, handle_finish=1, memory_type=0b001),
    )
    env.drive(
        env.inputs.updated(
            rdata0_data_valid=0, rdata0_addr_valid=0, rdata0_has_exception=0
        )
    )
    s0 = await env.apply_deq(txn)
    assert s0.outputs["counts"]["sq_deq_cnt"] == 1
    assert s0.outputs["counts"]["rdata_move_cnt"] == 0
    env.drive(
        env.inputs.updated(
            rdata0_data_valid=1, rdata0_addr_valid=1, rdata0_has_exception=1
        )
    )
    s1 = await env.apply_deq(txn)
    assert s1.outputs["counts"]["sq_deq_cnt"] == 1
    assert s1.outputs["counts"]["rdata_move_cnt"] == 0
    for key in (
        "deq_next0_first_flag", "deq_next0_second_flag", "deq_next0_value",
        "deq_next1_first_flag", "deq_next1_second_flag", "deq_next1_value",
    ):
        assert s1.outputs["ptr_ext"][key] == s0.outputs["ptr_ext"][key]
    assert (
        s1.outputs["unalign_queue"]["ready"]
        == s0.outputs["unalign_queue"]["ready"]
    )
    counts = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert counts["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-FORCEWRITE-HYSTERESIS", "S-FORCEWRITE-RESET-RANGE")
async def test_forcewrite_hysteresis_and_reset(env):
    """S-FORCEWRITE-HYSTERESIS/RESET-RANGE: 1-cycle registered hysteresis output."""
    await env.reset()
    fw = 0
    for value in [0, 53, 54, 55, 59, 60, 61, 59, 55, 54, 53]:
        env.set_controls(valid_cnt=value)
        await env.step(1)
        snap = env.last_snapshot
        assert snap.outputs["sbuffer_ctrl"]["force_write"] == fw, (
            f"validCnt={value}"
        )
        fw = int(value > 59 or (value > 54 and fw))
    assert fw == 0

    # Reach forceWrite=1, then reset between edges clears the register.
    env.set_controls(valid_cnt=61)
    await env.step(1)
    assert env.last_snapshot.outputs["sbuffer_ctrl"]["force_write"] == 0
    await env.step(1)
    assert env.last_snapshot.outputs["sbuffer_ctrl"]["force_write"] == 1
    env.drive(env.inputs.updated(reset=1))
    await env.step(1)
    assert env.last_snapshot.outputs["sbuffer_ctrl"]["force_write"] == 0
    env.set_controls(valid_cnt=0)
    env.drive(env.inputs.updated(reset=0))
    await env.step(1)
    assert env.last_snapshot.outputs["sbuffer_ctrl"]["force_write"] == 0

    fw = 0
    for value in [0, 53, 61, 61, 255, 128, 53, 53, 0, 54, 55, 60, 60]:
        env.set_controls(valid_cnt=value)
        await env.step(1)
        snap = env.last_snapshot
        assert snap.outputs["sbuffer_ctrl"]["force_write"] == fw, (
            f"post-reset validCnt={value}"
        )
        fw = int(value > 59 or (value > 54 and fw))
    counts = await env.finish(timeout_cycles=2, observe_cycles=0)
    assert counts["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-IDLE-OUT-OF-STATE-HANDSHAKES")
async def test_idle_out_of_state_handshakes_have_no_effect(env):
    """S-IDLE-OUT-OF-STATE-HANDSHAKES: stray ready/response inputs are inert."""
    await env.reset()
    env.set_controls(
        uncache_req_ready=1,
        uncache_id_resp_valid=1,
        uncache_id_resp_is2lq=0,
        uncache_resp_valid=1,
        dcache_req_ready=1,
        dcache_resp_valid=1,
        dcache_resp_denied=1,
        dcache_resp_corrupt=1,
        sbuffer_req0_ready=1,
        sbuffer_req1_ready=1,
        writeback_ready=1,
        sbuffer_resp_empty=1,
        uq_valid=1,
        valid_cnt=0,
    )
    await env.step(2)
    snap = env.last_snapshot
    for channel, field in (
        ("sbuffer_req0", "valid"),
        ("sbuffer_req1", "valid"),
        ("uncache_req", "valid"),
        ("dcache", "req_valid"),
        ("dcache", "resp_ready"),
        ("writeback", "valid"),
        ("exception_info", "valid"),
        ("sbuffer_ctrl", "flush"),
        ("sbuffer_ctrl", "force_write"),
        ("mmio_busy", "mmio_busy"),
        ("counts", "rdata_move_cnt"),
        ("counts", "sq_deq_cnt"),
        ("unalign_queue", "ready"),
    ):
        assert snap.outputs[channel][field] == 0, (
            f"idle handshake {channel}.{field}"
        )
    counts = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert counts["outstanding"] == 0
