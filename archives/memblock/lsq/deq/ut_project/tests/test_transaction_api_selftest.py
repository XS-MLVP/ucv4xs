"""Transaction API selftests for the DeqModule Toffee environment.

These are infrastructure/API selftests on the real native DUT (envcheck +
selftest).  They exercise the stable transaction API added in stage 9:
legal-domain validation, distinct offer/accept/response/completion/finish
semantics, environment-managed timing (no physical pin access and no direct
Execution stepping in tests), and independent fixed-formula expected values
computed from the input transaction fields.  They do not claim full functional
scenario or coverage acceptance for later stages.
"""

import pytest

from checker import OutstandingObligationError
from transactions import (
    CacheableStoreTxn,
    CboRequestTxn,
    DeqInputs,
    DeqLane,
    DeqTransaction,
    EnvControls,
    UncacheRequestTxn,
)


def _rotl(value: int, bits: int, width: int) -> int:
    mask = (1 << width) - 1
    value &= mask
    bits %= width
    if bits == 0:
        return value
    return ((value << bits) | (value >> (width - bits))) & mask


def _store_expected(vaddr: int, paddr_high: int, byte_mask: int, data: int):
    """Independent R-CACHE formula from the design/verification spec."""
    offset = vaddr & 0xF
    out_data = _rotl(data, offset * 8, 128)
    out_mask = _rotl(byte_mask, offset, 16)
    unalign_mask = (0xFFFF << offset) & 0xFFFF
    addr = (
        ((paddr_high & 0xFFFFFFFFF) << 12) | (vaddr & 0xFF0)
    ) & ((1 << 48) - 1)
    return {
        "addr": addr,
        "vaddr": vaddr & ~0xF,
        "data": out_data,
        "mask": out_mask & unalign_mask,
        "wline": 0,
    }


def _uncache_expected(vaddr: int, paddr_high: int, byte_mask: int, data: int):
    """Independent R-UNCACHE formula (half selection, id/memBackType flags)."""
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
    addr = (
        ((paddr_high & 0xFFFFFFFFF) << 12) | (vaddr & 0xFFF)
    ) & ((1 << 48) - 1)
    return {"addr": addr, "vaddr": vaddr, "data": req_data, "mask": req_mask}


@pytest.mark.selftest
def test_transaction_domain_and_controls_validation():
    """Illegal/out-of-range/unknown/missing fields raise instead of zeroing."""
    with pytest.raises(ValueError, match="missing"):
        DeqInputs.from_mapping({"rdata0_vaddr": 0})
    base = DeqInputs().as_pin_values()
    base["unexpected_field"] = 1
    with pytest.raises(ValueError, match="extra"):
        DeqInputs.from_mapping(base)
    with pytest.raises(KeyError, match="unknown DeqInputs fields"):
        DeqInputs().updated(no_such_field=1)
    with pytest.raises(ValueError, match="does not fit"):
        DeqInputs(rdata0_vaddr=1 << 50).validate()
    with pytest.raises(ValueError, match="outside candidate legal"):
        DeqInputs(rdata0_memory_type=0b011).validate_legal_domain()

    store_kwargs = dict(
        vaddr=0x1000, paddr_high=0x12, byte_mask=0xFFFF, data=0x55
    )
    with pytest.raises(TypeError):
        CacheableStoreTxn(**store_kwargs, bogus=1)
    with pytest.raises(ValueError, match="memory_type"):
        CacheableStoreTxn(**store_kwargs, memory_type=0b001).validate()
    with pytest.raises(ValueError, match="is_cbo"):
        CacheableStoreTxn(**store_kwargs, is_cbo=1).validate()
    with pytest.raises(ValueError, match="outside candidate legal"):
        UncacheRequestTxn(
            vaddr=0x2000, paddr_high=0x34, byte_mask=0xFFFF, data=0x1,
            memory_type=0b011,
        ).validate()
    with pytest.raises(ValueError, match="memory_type=0b000"):
        CboRequestTxn(
            vaddr=0x3000, paddr_high=0x56, byte_mask=0xFFFF, data=0x1,
            cbo_type=0b11, memory_type=0b001,
        ).validate()
    with pytest.raises(ValueError, match="cross16_byte"):
        CboRequestTxn(
            vaddr=0x3000, paddr_high=0x56, byte_mask=0xFFFF, data=0x1,
            cbo_type=0b01, cross16_byte=1,
        ).validate()
    with pytest.raises(KeyError, match="unknown EnvControls fields"):
        EnvControls().updated(not_a_control=1)
    with pytest.raises(ValueError, match="does not fit"):
        EnvControls(sbuffer_req0_ready=2).validate()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_store_offer_accept_complete(env):
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    vaddr = 0x1004
    paddr_high = 0x12
    data = 0x00112233445566778899AABBCCDDEEFF
    byte_mask = 0xFFFF
    txn = CacheableStoreTxn(
        vaddr=vaddr,
        paddr_high=paddr_high,
        byte_mask=byte_mask,
        data=data,
        is_hyper=1,
    )

    handle = await env.offer(txn)
    assert handle.kind == "sbuffer_req"
    assert handle.state == "offered"
    assert handle.offer_event.action == "offer"
    offer_snap = env.last_snapshot
    assert offer_snap is not None
    # Enqueue edge: no same-cycle flow-through to the Sbuffer request port.
    assert offer_snap.outputs["sbuffer_req0"]["valid"] == 0
    assert offer_snap.outputs["counts"]["rdata_move_cnt"] == 1
    # Store is consumed at the offer edge; upstream fields return to idle.
    assert env.inputs.rdata0_committed == 0

    acceptance = await handle.wait_accepted(timeout_cycles=4)
    assert acceptance.action in ("accept", "complete")
    assert handle.accepted and handle.completed
    snap = env.last_snapshot
    assert snap is not None
    req0 = snap.outputs["sbuffer_req0"]
    assert req0["valid"] == 1
    expected = _store_expected(vaddr, paddr_high, byte_mask, data)
    for key, value in expected.items():
        assert req0[key] == value, f"sbuffer_req0.{key}"

    counts = await env.finish(
        timeout_cycles=4,
        observe_cycles=2,
        require_offer=True,
        require_accept=True,
    )
    assert counts["offered"] >= 1
    assert counts["accepted"] >= 1
    assert counts["completed"] >= 1
    assert counts["outstanding"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_nc_offer_accept_response_complete(env):
    await env.reset()
    env.set_controls(
        uncache_req_ready=1,
        head_rob_flag=1,
        head_rob_value=0x5A,
        head_rob_is_former=0,
        rdata_ptr0_first_flag=1,
        rdata_ptr0_second_flag=0,
        rdata_ptr0_value=0x12,
    )
    vaddr = 0x2004
    paddr_high = 0x34
    byte_mask = 0x0F0F
    data = 0x0102030405060708090A0B0C0D0E0F10
    txn = UncacheRequestTxn(
        vaddr=vaddr,
        paddr_high=paddr_high,
        byte_mask=byte_mask,
        data=data,
        memory_type=0b001,
        is_hyper=0,
    )
    assert txn.is_nc and not txn.is_mmio

    handle = await env.offer(txn)
    assert handle.kind == "uncache"
    assert handle.state == "offered"
    assert env.last_snapshot.outputs["mmio_busy"]["mmio_busy"] == 0
    # Uncache payload is combinational from rdata inputs during state1.
    assert env.inputs.rdata0_committed == 1

    acceptance = await handle.wait_accepted(timeout_cycles=4)
    assert acceptance.action == "accept"
    assert acceptance.identity["id"] == 0x12
    assert acceptance.identity["nc"] == 1
    assert handle.accepted and not handle.completed
    snap = env.last_snapshot
    assert snap is not None
    req = snap.outputs["uncache_req"]
    assert req["valid"] == 1
    expected = _uncache_expected(vaddr, paddr_high, byte_mask, data)
    for key, value in expected.items():
        assert req[key] == value, f"uncache_req.{key}"
    assert req["rob_idx_flag"] == 1
    assert req["rob_idx_value"] == 0x5A
    assert req["rob_idx_is_former"] == 0
    assert req["id"] == 0x12
    assert req["nc"] == 1
    assert req["mem_back_type_mm"] == 1

    env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=0)
    response = await handle.wait_response(timeout_cycles=4)
    assert response.action == "complete"
    assert response.identity["path"] == "nc_idresp"
    assert handle.completed
    snap = env.last_snapshot
    assert snap.outputs["counts"]["rdata_move_cnt"] == 1
    # Completion consumes the rdata entry; upstream fields return to idle.
    assert env.inputs.rdata0_committed == 0
    env.set_controls(uncache_id_resp_valid=0)

    counts = await env.finish(
        timeout_cycles=4,
        observe_cycles=1,
        require_offer=True,
        require_accept=True,
    )
    assert counts["outstanding"] == 0
    assert counts["completed"] >= 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_mmio_response_writeback(env):
    await env.reset()
    env.set_controls(
        uncache_req_ready=1,
        head_rob_flag=0,
        head_rob_value=0x33,
        head_rob_is_former=1,
        rdata_ptr0_first_flag=0,
        rdata_ptr0_second_flag=1,
        rdata_ptr0_value=0x2A,
    )
    vaddr = 0x3008
    paddr_high = 0x56
    byte_mask = 0x00FF
    data = 0x000000000000000000000000AABBCCDD
    txn = UncacheRequestTxn(
        vaddr=vaddr,
        paddr_high=paddr_high,
        byte_mask=byte_mask,
        data=data,
        memory_type=0b010,
        is_hyper=1,
    )
    assert txn.is_mmio and not txn.is_nc

    handle = await env.offer(txn)
    acceptance = await handle.wait_accepted(timeout_cycles=4)
    assert acceptance.action == "accept"
    assert handle.accepted and not handle.completed
    snap = env.last_snapshot
    req = snap.outputs["uncache_req"]
    expected = _uncache_expected(vaddr, paddr_high, byte_mask, data)
    for key, value in expected.items():
        assert req[key] == value, f"uncache_req.{key}"
    assert req["id"] == 0x2A
    assert req["nc"] == 0
    assert req["mem_back_type_mm"] == 1

    # Response event (state3 resp_valid, no ready) advances to writeback state.
    env.set_controls(uncache_resp_valid=1)
    await env.step(1)
    env.set_controls(uncache_resp_valid=0)
    # State4 is visible at the next sampling edge; writeback_ready=0 holds it.
    await env.step(1)
    snap = env.last_snapshot
    assert snap is not None
    assert snap.inputs.writeback_ready == 0
    wb = snap.outputs["writeback"]
    assert wb["valid"] == 1
    assert wb["rob_idx_flag"] == 0
    assert wb["rob_idx_value"] == 0x33
    assert wb["rob_idx_is_former"] == 1
    assert wb["exc_19"] == 0 and wb["exc_7"] == 0
    assert wb["debug_is_mmio"] == 1 and wb["debug_is_ncio"] == 0
    exc = snap.outputs["exception_info"]
    assert exc["valid"] == 1
    assert exc["vaddr"] == vaddr
    assert exc["is_hyper"] == 1
    assert exc["rob_idx_value"] == 0x33
    assert not handle.completed

    env.set_controls(writeback_ready=1)
    completion = await handle.wait_completed(timeout_cycles=4)
    assert completion.action == "complete"
    assert completion.identity["path"] == "mmio_writeback"
    snap = env.last_snapshot
    assert snap.outputs["counts"]["rdata_move_cnt"] == 1
    assert snap.outputs["writeback"]["valid"] == 1
    assert env.inputs.rdata0_committed == 0

    counts = await env.finish(
        timeout_cycles=4,
        observe_cycles=1,
        require_offer=True,
        require_accept=True,
    )
    assert counts["outstanding"] == 0
    assert counts["completed"] >= 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_cbo_offer_accept_response_complete(env):
    await env.reset()
    env.set_controls(
        dcache_req_ready=1,
        sbuffer_resp_empty=1,
        writeback_ready=1,
        head_rob_flag=1,
        head_rob_value=0x44,
        head_rob_is_former=0,
    )
    vaddr = 0x4000
    paddr_high = 0x78
    txn = CboRequestTxn(
        vaddr=vaddr,
        paddr_high=paddr_high,
        byte_mask=0xFFFF,
        data=0x0123456789ABCDEF,
        cbo_type=0b01,
    )
    assert not txn.is_zero

    handle = await env.offer(txn)
    assert handle.kind == "cbo"
    assert handle.state == "offered"
    assert env.last_snapshot.outputs["sbuffer_ctrl"]["flush"] == 0

    acceptance = await handle.wait_accepted(timeout_cycles=6)
    assert acceptance.action == "accept"
    assert acceptance.identity["opcode"] == 0b01
    assert handle.accepted and not handle.completed
    snap = env.last_snapshot
    dc = snap.outputs["dcache"]
    assert dc["req_valid"] == 1
    assert dc["req_opcode"] == 0b001  # {1'b0, 2-bit cboType}
    expected_addr = (
        ((paddr_high & 0xFFFFFFFFF) << 12) | (vaddr & 0xFFF)
    ) & ((1 << 64) - 1)
    assert dc["req_address"] == expected_addr

    env.set_controls(dcache_resp_valid=1)
    response = await handle.wait_response(timeout_cycles=4)
    assert response.action == "response"
    assert response.identity["corrupt"] == 0
    assert response.identity["denied"] == 0
    assert handle.accepted and not handle.completed
    assert env.last_snapshot.outputs["dcache"]["resp_ready"] == 1
    env.set_controls(dcache_resp_valid=0)

    completion = await handle.wait_completed(timeout_cycles=4)
    assert completion.action == "complete"
    assert completion.identity["path"] == "cbo_writeback"
    snap = env.last_snapshot
    wb = snap.outputs["writeback"]
    assert wb["valid"] == 1
    assert wb["rob_idx_value"] == 0x44
    assert wb["exc_19"] == 0 and wb["exc_7"] == 0
    assert wb["debug_is_mmio"] == 0 and wb["debug_is_ncio"] == 0
    assert snap.outputs["counts"]["rdata_move_cnt"] == 1
    assert env.inputs.rdata0_committed == 0

    counts = await env.finish(
        timeout_cycles=4,
        observe_cycles=1,
        require_offer=True,
        require_accept=True,
    )
    assert counts["outstanding"] == 0
    assert counts["completed"] >= 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_deq_boundary_and_uq_ready(env):
    await env.reset()
    env.set_controls(
        deq_ptr0_first_flag=0,
        deq_ptr0_second_flag=0,
        deq_ptr0_value=0x10,
        deq_ptr1_first_flag=0,
        deq_ptr1_second_flag=0,
        deq_ptr1_value=0x11,
        uq_sq_idx_first_flag=0,
        uq_sq_idx_second_flag=0,
        uq_sq_idx_value=0x10,
        uq_valid=0,
    )
    txn = DeqTransaction(
        lane0=DeqLane(
            committed=1,
            handle_finish=1,
            memory_type=0b001,
        )
    )
    snap = await env.apply_deq(txn, cycles=1)
    assert snap is not None
    # Non-cacheable committed entry with handleFinish=1 releases one entry
    # even though credit is initially 0 (independent R-CREDIT formula).
    assert snap.outputs["counts"]["sq_deq_cnt"] == 1
    assert snap.outputs["ptr_ext"]["deq_next0_value"] == 0x11
    assert snap.outputs["ptr_ext"]["deq_next1_value"] == 0x12
    # UQ ready matches complete 8-bit SqPtr and |deqCount, independent of valid.
    assert snap.outputs["unalign_queue"]["ready"] == 1
    assert env.inputs.deq0_committed == 0  # deq pulse released

    counts = await env.finish(timeout_cycles=2, observe_cycles=0)
    assert counts["outstanding"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_finish_rejects_unsettled_and_reset_cancels(env):
    await env.reset()
    env.set_controls(uncache_req_ready=1)
    txn = UncacheRequestTxn(
        vaddr=0x2000,
        paddr_high=0x10,
        byte_mask=0xFFFF,
        data=0x1,
        memory_type=0b001,
    )
    handle = await env.offer(txn)
    await handle.wait_accepted(timeout_cycles=4)
    assert handle.accepted and not handle.completed

    with pytest.raises(OutstandingObligationError) as exc:
        await env.finish(timeout_cycles=2, observe_cycles=1)
    assert "uncache" in str(exc.value)

    await env.reset()
    assert handle.cancelled
    counts = await env.finish(timeout_cycles=2, observe_cycles=0)
    assert counts["outstanding"] == 0
