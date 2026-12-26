"""Directed static-candidate dynamic validation for DeqModule (stage 16).

These focused experiments distinguish specific static-review hypotheses with a
real native DeqModule DUT, legal pre-states and independent/candidate formulas.
They do not promote any candidate to rtl: no independent input contract is
registered (UTProject inspect: document_mode=derive, documents={}), so the
write-back hold, concurrent-FSM, id-truncation and debug-decode contract gaps
remain open/unconfirmed and are printed rather than claimed as confirmed.
"""

import pytest

from scenario_helpers import DATA_PATTERN, RDATA_IDLE, rdata_lane0
from transactions import CboRequestTxn, UncacheRequestTxn


@pytest.mark.scenario("S-WB-CBO-PAYLOAD")
async def test_static_wb_hold_cbo_exception_clears_on_second_wait_cycle(env):
    """S-WB-CBO-PAYLOAD / S-WB-HOLD-1: observe ready=0 second-cycle clear.

    Legal pre-state: CBO non-zero item reaches cboState=4 and captures
    corrupt=1/denied=1 on a dcache resp; downstream writeBack_ready=0 is held
    for two consecutive state5 cycles with stable upstream inputs.

    Independent/candidate comparison: first state5 cycle carries exceptionVec
    19/7 = 1/1 and the writeBack/exceptionInfo payload; the second state5 cycle
    still waits with valid=1 but exceptionVec 19/7 clears to 0/0 (candidate RTL
    behavior).  The independent writeBack hold requirement (R-WB-HOLD) is open,
    so this is an observation of the candidate behavior and the gap is kept.
    """
    await env.reset()
    rob = dict(head_rob_flag=1, head_rob_value=0x6C, head_rob_is_former=1)
    env.set_controls(
        dcache_req_ready=1,
        sbuffer_resp_empty=1,
        writeback_ready=0,
        **rob,
    )
    vaddr, ph = 0x4804, 0x7A
    txn = CboRequestTxn(
        vaddr=vaddr, paddr_high=ph, byte_mask=0xFFFF, data=DATA_PATTERN,
        cbo_type=0, memory_type=0, is_hyper=1,
    )
    handle = await env.offer(txn)
    await env.step(1)  # state2 flush
    flush = env.last_snapshot
    assert flush.outputs["sbuffer_ctrl"]["flush"] == 1
    await env.step(1)  # state3 dcache req accepted (ready=1)
    req = env.last_snapshot
    assert req.outputs["dcache"]["req_valid"] == 1
    env.set_controls(
        dcache_resp_valid=1, dcache_resp_corrupt=1, dcache_resp_denied=1
    )
    await env.step(1)  # state4 capture -> state5
    env.set_controls(dcache_resp_valid=0)
    await env.step(1)  # state5 first cycle, writeBack_ready=0
    first = env.last_snapshot
    assert first.outputs["writeback"]["valid"] == 1
    assert first.outputs["exception_info"]["valid"] == 1
    assert (
        first.outputs["writeback"]["exc_19"],
        first.outputs["writeback"]["exc_7"],
    ) == (1, 1)
    assert (
        first.outputs["exception_info"]["exc_19"],
        first.outputs["exception_info"]["exc_7"],
    ) == (1, 1)
    assert first.outputs["writeback"]["rob_idx_flag"] == 1
    assert first.outputs["writeback"]["rob_idx_value"] == 0x6C
    assert first.outputs["writeback"]["rob_idx_is_former"] == 1
    assert first.outputs["writeback"]["debug_is_mmio"] == 0
    assert first.outputs["writeback"]["debug_is_ncio"] == 0
    assert first.outputs["counts"]["rdata_move_cnt"] == 0

    await env.step(1)  # state5 second cycle, still writeBack_ready=0
    second = env.last_snapshot
    assert second.outputs["writeback"]["valid"] == 1
    assert second.outputs["exception_info"]["valid"] == 1
    assert (
        second.outputs["writeback"]["exc_19"],
        second.outputs["writeback"]["exc_7"],
    ) == (0, 0)
    assert (
        second.outputs["exception_info"]["exc_19"],
        second.outputs["exception_info"]["exc_7"],
    ) == (0, 0)
    assert second.outputs["exception_info"]["vaddr"] == vaddr
    assert second.outputs["exception_info"]["is_hyper"] == 1
    assert second.outputs["counts"]["rdata_move_cnt"] == 0

    env.set_controls(writeback_ready=1)
    completion = await handle.wait_completed(timeout_cycles=4)
    assert completion.action == "complete"
    assert completion.identity["path"] == "cbo_writeback"
    assert handle.completed
    fire = env.last_snapshot
    assert fire.outputs["writeback"]["valid"] == 1
    assert (
        fire.outputs["writeback"]["exc_19"],
        fire.outputs["writeback"]["exc_7"],
    ) == (0, 0)
    assert fire.outputs["counts"]["rdata_move_cnt"] == 1
    await env.step(1)
    assert env.last_snapshot.outputs["writeback"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print(
        "candidate behavior observed: CBO state5 ready=0 second cycle clears "
        "exceptionVec_19/7; R-WB-HOLD contract remains open/unconfirmed"
    )


@pytest.mark.scenario("S-EXC-STATE3-CLEAR", "S-WB-CBO-PAYLOAD")
async def test_static_exc_concurrent_mmio_and_cbo_writeback_collision(env):
    """S-EXC-STATE3-CLEAR / S-EXC-CONCURRENT-1: simultaneous writeback fire.

    Candidate concurrent context: an MMIO uncache request is accepted and waits
    in uncacheState=3; while it is held, a CBO non-zero item is driven on lane0
    and advances to cboState=5 with writeBack_ready=0.  An uncache resp moves
    the MMIO FSM to uncacheState=4 so both FSMs are in writeback state; then
    writeBack_ready=1 fires both on the same posedge.

    Observation: a single io_writeBack_valid/exceptionInfo cycle is emitted
    (writeBackValid is the OR of both states), io_rdataPtrMoveCnt counts A once
    (1), and on the next cycle both mmioBusy and writeBack valid are 0 (both
    FSMs returned to idle).  The concurrent-FSM legal domain and shared-payload
    contract remain open (S-WB-HOLD-MMIO-CBO-CONFLICT deferred).
    """
    await env.reset()
    rob = dict(head_rob_flag=1, head_rob_value=0x5B, head_rob_is_former=1)
    ptr = dict(
        rdata_ptr0_first_flag=0, rdata_ptr0_second_flag=1, rdata_ptr0_value=0x13
    )
    env.set_controls(
        uncache_req_ready=0,
        dcache_req_ready=1,
        sbuffer_resp_empty=1,
        writeback_ready=0,
        **rob,
        **ptr,
    )
    mmio = UncacheRequestTxn(
        vaddr=0x3808, paddr_high=0x58, byte_mask=0x00FF, data=DATA_PATTERN,
        memory_type=0b010, is_hyper=1,
    )
    h_mmio = await env.offer(mmio)
    env.set_controls(uncache_req_ready=1)
    await env.step(1)  # state1 handshake -> uncacheState=3
    assert h_mmio.accepted
    accepted = env.last_snapshot
    assert accepted.outputs["uncache_req"]["valid"] == 1
    assert accepted.outputs["mmio_busy"]["mmio_busy"] == 1

    cbo_fields = rdata_lane0(
        vaddr=0x4804, paddr_high=0x7A, byte_mask=0xFFFF, data=DATA_PATTERN,
        memory_type=0, is_cbo=1, cbo_type=0, is_hyper=1,
    )
    await env.drive_and_step(env.inputs.updated(**cbo_fields), 1)
    assert env.last_snapshot.outputs["mmio_busy"]["mmio_busy"] == 1
    assert env.last_snapshot.outputs["sbuffer_ctrl"]["flush"] == 0
    await env.step(1)  # state2 flush
    assert env.last_snapshot.outputs["sbuffer_ctrl"]["flush"] == 1
    await env.step(1)  # state3 dcache req accepted
    assert env.last_snapshot.outputs["dcache"]["req_valid"] == 1
    env.set_controls(
        dcache_resp_valid=1, dcache_resp_corrupt=0, dcache_resp_denied=0
    )
    await env.step(1)  # state4 resp -> state5
    env.set_controls(dcache_resp_valid=0)
    await env.step(1)  # state5 first cycle, writeBack_ready=0
    s5 = env.last_snapshot
    assert s5.outputs["writeback"]["valid"] == 1
    assert s5.outputs["mmio_busy"]["mmio_busy"] == 1
    assert s5.outputs["counts"]["rdata_move_cnt"] == 0
    env.set_controls(uncache_resp_valid=1)
    await env.step(1)  # uncacheState 3 -> 4; cboState stays 5
    assert env.last_snapshot.outputs["mmio_busy"]["mmio_busy"] == 1
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 0

    env.set_controls(uncache_resp_valid=0, writeback_ready=1)
    await env.step(1)  # both FSMs fire on the same posedge
    collision = env.last_snapshot
    assert collision.outputs["writeback"]["valid"] == 1
    assert collision.outputs["exception_info"]["valid"] == 1
    assert collision.outputs["mmio_busy"]["mmio_busy"] == 1
    assert collision.outputs["counts"]["rdata_move_cnt"] == 1
    assert collision.outputs["writeback"]["rob_idx_flag"] == 1
    assert collision.outputs["writeback"]["rob_idx_value"] == 0x5B
    assert collision.outputs["writeback"]["rob_idx_is_former"] == 1
    assert collision.outputs["writeback"]["debug_is_mmio"] == 0
    assert collision.outputs["writeback"]["debug_is_ncio"] == 0
    assert collision.outputs["exception_info"]["vaddr"] == 0x4804
    assert collision.outputs["exception_info"]["is_hyper"] == 1
    assert h_mmio.completed
    assert h_mmio.completion_event.identity["path"] == "mmio_writeback"

    await env.update_inputs(1, **RDATA_IDLE)
    after = env.last_snapshot
    assert after.outputs["writeback"]["valid"] == 0
    assert after.outputs["exception_info"]["valid"] == 0
    assert after.outputs["mmio_busy"]["mmio_busy"] == 0
    assert after.outputs["sbuffer_ctrl"]["flush"] == 0
    assert after.outputs["dcache"]["req_valid"] == 0
    assert after.outputs["counts"]["rdata_move_cnt"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print(
        "candidate behavior observed: simultaneous uncacheState4 + cboState5 "
        "writeBack emits one shared writeBack and both FSMs return idle; "
        "concurrent legal domain and payload ownership remain open/unconfirmed"
    )


@pytest.mark.scenario("S-WB-CBO-PAYLOAD", "S-CBO-NONZERO-FLOW")
async def test_static_debuginfo_mmio_decode_legal_memory_types(env):
    """S-WB-CBO-PAYLOAD / S-DEBUGINFO-MMIO-1: decode over legal encodings.

    Legal pre-state: CBO non-zero flow with each candidate legal memoryType
    encoding 000/001/010/101/111 reaches cboState=5 writeBack.  Independent
    expected decode from the Scala producer truth table (NewStoreQueue.scala
    L1878-L1904): isMMIO|isPbmtIO is true only for 010/111 (memoryType[1]=1),
    and isNCIO is true for 001/101 (memoryType[0]=1 and memoryType[1]=0).
    Boundary encodings 011/110 are not produced and remain out-of-domain.
    """
    rob = dict(head_rob_flag=1, head_rob_value=0x6D, head_rob_is_former=0)
    for mt in (0b000, 0b001, 0b010, 0b101, 0b111):
        await env.reset()
        env.set_controls(
            dcache_req_ready=1,
            sbuffer_resp_empty=1,
            writeback_ready=1,
            **rob,
        )
        vaddr, ph = 0x5004, 0x22
        txn = CboRequestTxn(
            vaddr=vaddr, paddr_high=ph, byte_mask=0xFFFF, data=DATA_PATTERN,
            cbo_type=0, memory_type=mt, is_hyper=1,
        )
        handle = await env.offer(txn)
        await env.step(1)  # state2 flush
        assert env.last_snapshot.outputs["sbuffer_ctrl"]["flush"] == 1
        await env.step(1)  # state3 dcache req accepted
        assert env.last_snapshot.outputs["dcache"]["req_valid"] == 1
        env.set_controls(
            dcache_resp_valid=1, dcache_resp_corrupt=0, dcache_resp_denied=0
        )
        await env.step(1)  # state4 resp -> state5
        env.set_controls(dcache_resp_valid=0)
        completion = await handle.wait_completed(timeout_cycles=4)
        assert completion.action == "complete"
        wb = env.last_snapshot
        assert wb.outputs["writeback"]["valid"] == 1
        exp_mmio = int(bool(mt & 2))
        exp_ncio = int(bool(mt & 1) and not bool(mt & 2))
        assert wb.outputs["writeback"]["debug_is_mmio"] == exp_mmio, (
            f"mt={mt:#05b} debug_is_mmio"
        )
        assert wb.outputs["writeback"]["debug_is_ncio"] == exp_ncio, (
            f"mt={mt:#05b} debug_is_ncio"
        )
        assert wb.outputs["writeback"]["exc_19"] == 0
        assert wb.outputs["writeback"]["exc_7"] == 0
        assert wb.outputs["counts"]["rdata_move_cnt"] == 1
        await env.step(1)
        assert env.last_snapshot.outputs["writeback"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print(
        "candidate legal encodings 000/001/010/101/111 writeBack debug decode "
        "matches memoryType[1] and isNC bit formula; boundary 011/110 remain "
        "out-of-domain"
    )


@pytest.mark.scenario("S-UNCACHE-REQ-FIELDS")
async def test_static_uncache_id_truncates_flags_across_sequential_requests(env):
    """S-UNCACHE-REQ-FIELDS / S-UNCACHE-ID-TRUNC-1: id drops both flags.

    Legal pre-state: two sequential NC requests use the same rdataPtrExt_0
    value 0x2A but different flag pairs (first_flag,second_flag)=(1,0) and
    (0,1); each request is accepted in state1 and completed by idResp with
    is2lq=0 before the next is offered.

    Observation: both requests emit io_toUncacheBuffer_req_bits_id=0x2A
    ({1b0, value[5:0]}), ignoring the flags.  The uncache FSM has only one
    outstanding request, so the static candidate's two-in-flight trigger is
    not reachable from this module; downstream idResp matching remains the
    UncacheBuffer responsibility (OBS-03 open).
    """
    await env.reset()
    env.set_controls(
        uncache_req_ready=1,
        head_rob_flag=1, head_rob_value=0x5C, head_rob_is_former=0,
        rdata_ptr0_first_flag=1, rdata_ptr0_second_flag=0,
        rdata_ptr0_value=0x2A,
    )
    txn = UncacheRequestTxn(
        vaddr=0x2804, paddr_high=0x3A, byte_mask=0x0F0F, data=DATA_PATTERN,
        memory_type=0b001,
    )
    h1 = await env.offer(txn)
    a1 = await h1.wait_accepted(timeout_cycles=4)
    assert a1.action == "accept"
    assert a1.identity["id"] == 0x2A
    s1 = env.last_snapshot
    assert s1.outputs["uncache_req"]["valid"] == 1
    assert s1.outputs["uncache_req"]["id"] == 0x2A
    env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=0)
    c1 = await h1.wait_completed(timeout_cycles=4)
    assert c1.action == "complete" and h1.completed
    env.set_controls(uncache_id_resp_valid=0)
    await env.step(1)
    assert env.last_snapshot.outputs["mmio_busy"]["mmio_busy"] == 0

    env.set_controls(
        rdata_ptr0_first_flag=0, rdata_ptr0_second_flag=1,
        rdata_ptr0_value=0x2A,
    )
    h2 = await env.offer(txn)
    a2 = await h2.wait_accepted(timeout_cycles=4)
    assert a2.action == "accept"
    assert a2.identity["id"] == 0x2A
    s2 = env.last_snapshot
    assert s2.outputs["uncache_req"]["valid"] == 1
    assert s2.outputs["uncache_req"]["id"] == 0x2A
    env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=0)
    c2 = await h2.wait_completed(timeout_cycles=4)
    assert c2.action == "complete" and h2.completed
    env.set_controls(uncache_id_resp_valid=0)
    await env.step(1)
    assert env.last_snapshot.outputs["mmio_busy"]["mmio_busy"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print(
        "candidate behavior observed: sequential NC requests with same value "
        "0x2A and different flags both emit id 0x2A; single uncache FSM forbids "
        "two in-flight requests; UncacheBuffer id contract OBS-03 remains open"
    )
