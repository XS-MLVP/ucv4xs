"""Pytest entry templates for every active UncacheEntry verification scenario.

Each active scenario from ut_project/docs/spec/verification/UncacheEntry.md has a
collectible pytest node carrying its scenario ID. S-ALLOC-NC is already implemented
by ut_project/tests/test_basic_api.py::test_basic_api and is intentionally not
duplicated here.

Scenarios implemented in the current batch perform real native DUT checks with
independent expected values and bounded completion. Remaining template entries
keep an explicit failure placeholder so an unimplemented entry can never be
reported as a passing DUT functional test. Each docstring states the legal
stimulus, independent expected outcome, oracle source and completion obligation.
Scenario markers declare traceability only; they are not functional coverage or
DUT correctness evidence.
"""

import pytest

from ut_project.env import (
    IDLE_OUTPUTS,
    Redirect,
    Request,
    Response,
    expected_bus_payload,
    expected_exception,
)


_BASE_REQUEST = dict(
    nc=1,
    mmio=0,
    robIdx_flag=0,
    robIdx_value=0x12,
    robIdx_isFormer=0,
    lqIdx_flag=0,
    lqIdx_value=0x34,
    vaddr=0x123456789ABCD,
    fullva=0xFEDCBA9876543210,
    paddr=0x123456789AB0,
    gpaddr=0x0F1E2D3C4B5A6978,
    mask=0xA5C3,
    memBackTypeMM=0,
    isHyper=0,
    isForVSnonLeafPTE=0,
    exception_bits=(23, 13, 6),
)


def _req(**overrides):
    return Request(**{**_BASE_REQUEST, **overrides})


def _mmio_req(**overrides):
    return _req(**{"nc": 0, "mmio": 1, **overrides})


def _set_pending_to_request(env, req):
    env.set_inputs(
        io_rob_pendingPtr_flag=req.robIdx_flag,
        io_rob_pendingPtr_value=req.robIdx_value,
        io_rob_pendingPtr_isFormer=req.robIdx_isFormer,
    )


def _expected_out_payload(req, resp):
    """Hardware-named expected NC/MMIO consume payload for one response."""
    if req.is_nc:
        return {
            "io_ncOut_bits_uop_exceptionVec_19": resp.error,
            "io_ncOut_bits_uop_exceptionVec_5": resp.nderr,
            "io_ncOut_bits_uop_lqIdx_flag": req.lqIdx_flag,
            "io_ncOut_bits_uop_lqIdx_value": req.lqIdx_value,
            "io_ncOut_bits_paddr": req.paddr,
            "io_ncOut_bits_data": resp.data,
        }
    return {
        "io_mmioOut_bits_uop_exceptionVec_19": resp.error,
        "io_mmioOut_bits_uop_exceptionVec_5": resp.nderr,
        "io_mmioOut_bits_uop_lqIdx_flag": req.lqIdx_flag,
        "io_mmioOut_bits_uop_lqIdx_value": req.lqIdx_value,
        "io_mmioOut_bits_debug_paddr": req.paddr,
        "io_mmioRawData_lqData": resp.data,
    }


_IDLE_CONTROL_OUTPUTS = {
    "io_allocated": 0,
    "io_mmioSelect": 0,
    "io_slaveId_valid": 0,
    "io_ncWakeup_valid": 0,
    "io_mmioWakeup_valid": 0,
    "io_ncOut_valid": 0,
    "io_mmioOut_valid": 0,
    "io_uncache_req_valid": 0,
    "io_exception_valid": 0,
}


async def _finish_after_bus_handshake(
    env, resp, *, sid=0, send_id=True, ready_hold_cycles=0
):
    id_setup = id_result = None
    if send_id:
        id_setup, id_result = await env.send_id_response(mid=0, sid=sid)
    resp_setup, resp_result = await env.send_response(
        resp.data, resp.nderr, resp.error
    )
    wake = await env.wait_wakeup(max_cycles=8)
    out = await env.wait_out_valid(max_cycles=8)
    fire = await env.consume(ready_hold_cycles=ready_hold_cycles, max_cycles=8)
    report, withdrew = await env.wait_exception(max_cycles=8)
    finished = await env.finish(timeout_cycles=8, observe_cycles=2)
    return {
        "id_setup": id_setup,
        "id_result": id_result,
        "resp_setup": resp_setup,
        "resp_result": resp_result,
        "wake": wake,
        "out": out,
        "fire": fire,
        "exception": report,
        "withdrew": withdrew,
        "finished": finished,
    }


async def _complete_saved_request(env, resp, *, sid=0, ready_hold_cycles=0):
    """Complete a request that was already saved and has not handshaked yet."""
    bus = await env.handshake_bus_request(max_cycles=8)
    tail = await _finish_after_bus_handshake(
        env, resp, sid=sid, send_id=True, ready_hold_cycles=ready_hold_cycles
    )
    return {"bus": bus, **tail}


async def _run_full_transaction(env, req, resp, *, sid=0, ready_hold_cycles=0):
    """Prepare legal preconditions, save one request and complete it."""
    if req.is_mmio:
        _set_pending_to_request(env, req)
    return await env.run_transaction(
        req, resp, sid=sid, ready_hold_cycles=ready_hold_cycles
    )


@pytest.mark.scenario("S-ALLOC-MMIO")
async def test_alloc_mmio(env):
    """FC-ALLOC / CK-ALLOC (M-ALLOC-MMIO-SAVE, M-ALLOC-MMIO-CLEAR).

    Stimulus: after reset or after a previous transaction releases the entry
    (io_allocated=0, io_slaveId_valid=0), drive io_req_valid=1 with
    io_req_bits_mmio=1, io_req_bits_nc=0, distinguishable robIdx/lqIdx/address/
    mask/exception bits, and redirect.valid=0 on the rising edge.

    Expected (independent oracle: design spec #FC-ALLOC, CK-ALLOC and FC-OUT
    mmioSelect formula (state!=0)&&req.mmio, inferred): one cycle after the save
    edge io_allocated=1, io_slaveId_valid=0 and response error registers are 0;
    uncacheState is still s_idle on that edge so io_mmioSelect=0, and it becomes
    1 once the MMIO transaction enters the non-idle s_req state. Saved fields
    appear unchanged on uncache.req/mmioOut/exception valid output beats. No
    consume handshake or completion output occurs on the save cycle.

    Completion: check allocated/clear on the first rising edge after the save
    edge, check every saved field on its valid output beat, then finish the
    transaction within a bounded window and confirm no outstanding occupancy.
    """
    first_req = _req(
        robIdx_value=0x21,
        robIdx_isFormer=1,
        lqIdx_value=0x55,
        paddr=0x123456789AB0,
        mask=0xA5C3,
    )
    first_resp = Response(data=0x1111222233334444, nderr=1, error=1)
    first = await _run_full_transaction(env, first_req, first_resp, sid=0x5)
    assert first["fire"]["release"].outputs["io_mmioOut_bits_uop_exceptionVec_5"] == 1
    assert first["fire"]["release"].outputs["io_mmioOut_bits_uop_exceptionVec_19"] == 1
    assert env.current.outputs["io_ncOut_bits_uop_exceptionVec_5"] == 1
    assert env.current.outputs["io_ncOut_bits_uop_exceptionVec_19"] == 1

    req = _mmio_req(
        robIdx_flag=1,
        robIdx_value=0x42,
        robIdx_isFormer=0,
        lqIdx_flag=0,
        lqIdx_value=0x2B,
        vaddr=0x2FEDCBA9876 & ((1 << 50) - 1),
        fullva=0x0123456789ABCDEF,
        paddr=0x0000ABCDE008,
        gpaddr=0x1111222233334444,
        mask=0xA5C3,
        memBackTypeMM=1,
        isHyper=1,
        isForVSnonLeafPTE=1,
        exception_bits=(23, 7, 3),
    )
    resp = Response(data=0x5566778899AABBCC, nderr=0, error=1)
    _set_pending_to_request(env, req)
    phases = await env.send_request_phases(req)
    save = phases.accepted
    assert save.tick is not None and phases.sent.tick is not None
    assert save.tick > phases.sent.tick
    env.check_outputs(
        "M-ALLOC-MMIO-SAVE",
        save,
        {
            "io_allocated": 1,
            "io_uncache_req_valid": 0,
            "io_slaveId_valid": 0,
            "io_ncWakeup_valid": 0,
            "io_mmioWakeup_valid": 0,
            "io_ncOut_valid": 0,
            "io_mmioOut_valid": 0,
            "io_exception_valid": 0,
        },
    )
    env.check_outputs(
        "M-ALLOC-MMIO-CLEAR",
        save,
        {
            "io_slaveId_valid": 0,
            "io_mmioOut_bits_uop_exceptionVec_5": 0,
            "io_mmioOut_bits_uop_exceptionVec_19": 0,
            "io_ncOut_bits_uop_exceptionVec_5": 0,
            "io_ncOut_bits_uop_exceptionVec_19": 0,
        },
    )
    completed = await _complete_saved_request(env, resp, sid=0x3)
    bus_valid = completed["bus"]["valid"]
    assert bus_valid.outputs["io_uncache_req_valid"] == 1
    env.check_outputs("M-ALLOC-MMIO-SAVE", bus_valid, expected_bus_payload(req))
    env.check_outputs("M-ALLOC-MMIO-SAVE", bus_valid, {"io_mmioSelect": 1})
    out = completed["out"]
    assert out.outputs["io_mmioOut_valid"] == 1
    env.check_outputs(
        "M-ALLOC-MMIO-SAVE",
        out,
        {
            "io_mmioOut_bits_debug_paddr": req.paddr,
            "io_mmioOut_bits_uop_lqIdx_flag": req.lqIdx_flag,
            "io_mmioOut_bits_uop_lqIdx_value": req.lqIdx_value,
        },
    )
    env.check_outputs(
        "M-ALLOC-MMIO-SAVE",
        completed["exception"],
        expected_exception(req, resp),
    )
    assert all(completed["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-ALLOC-WB-CLEAR")
async def test_alloc_wb_clear(env):
    """FC-ALLOC / CK-ALLOC (M-ALLOC-WB-CLEAR).

    Stimulus: a saved MMIO or NC transaction has reached s_wait; the consumer
    drives the matching Out ready=1 on the valid cycle to form a rising-edge
    writeback handshake while io_req_valid=0.

    Expected (independent oracle: design spec #FC-ALLOC/FC-OUT, inferred): one
    cycle after the writeback handshake edge io_allocated=0, io_slaveId_valid=0,
    io_uncache_req_valid=0, wakeup and Out outputs are all inactive. Payload
    registers may retain old values but are not compared without valid.

    Completion: check allocated and every control valid is cleared on the first
    rising edge after the consume handshake, and confirm no extra completion
    output appears in the bounded window.
    """
    cases = (
        (
            _req(robIdx_value=0x2A, lqIdx_value=0x51, paddr=0x000012345678),
            Response(data=0x0102030405060708, nderr=1, error=0),
            0x3,
        ),
        (
            _mmio_req(robIdx_value=0x3B, lqIdx_value=0x62, paddr=0x0000ABCDE008),
            Response(data=0x8877665544332211, nderr=0, error=1),
            0xC,
        ),
    )
    for req, resp, sid in cases:
        result = await _run_full_transaction(env, req, resp, sid=sid)
        release = result["fire"]["release"]
        assert release.outputs["io_exception_valid"] == 1
        env.check_outputs(
            "M-ALLOC-WB-CLEAR",
            release,
            {
                "io_allocated": 0,
                "io_slaveId_valid": 0,
                "io_uncache_req_valid": 0,
                "io_ncWakeup_valid": 0,
                "io_mmioWakeup_valid": 0,
                "io_ncOut_valid": 0,
                "io_mmioOut_valid": 0,
                "io_mmioSelect": 0,
            },
        )
        assert result["withdrew"].outputs["io_exception_valid"] == 0
        assert all(result["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-ISSUE-NC")
async def test_issue_nc(env):
    """FC-ISSUE / CK-ISSUE (M-ISSUE-NC-TIMING, M-ISSUE-NC-NOSAVE-VALID).

    Stimulus: on rising edge E a free entry saves a legal NC request
    (io_req_valid=1, nc=1, mmio=0); after E io_req_valid=0 and
    io_uncache_req_ready=0 holds backpressure while redirect.valid=0.

    Expected (independent oracle: design spec #FC-ISSUE/CK-ISSUE, inferred):
    io_uncache_req_valid is not asserted directly on the save cycle E; on the
    first valid clock edge after E (s_idle -> s_req) io_uncache_req_valid rises
    and holds, independent of ROB age.

    Completion: observe io_uncache_req_valid=0 on the save cycle and =1 within
    one cycle after the save edge, then complete the handshake and release
    within a bounded window; failure to issue in that window is a FAIL.
    """
    req = _req(
        robIdx_flag=1,
        robIdx_value=0x18,
        robIdx_isFormer=1,
        lqIdx_flag=1,
        lqIdx_value=0x27,
        paddr=0x0000000002A8,
        mask=0xA5C3,
        memBackTypeMM=1,
        exception_bits=(23, 13, 7),
    )
    phases = await env.send_request_phases(req)
    sent = phases.sent
    save = phases.accepted
    assert sent.inputs["io_req_valid"] == 1
    assert sent.outputs["io_allocated"] == 0
    assert save.outputs["io_allocated"] == 1
    assert save.inputs["io_req_valid"] == 0
    assert save.inputs["io_redirect_valid"] == 0
    assert save.inputs["io_uncache_req_ready"] == 0
    env.check_outputs("M-ISSUE-NC-NOSAVE-VALID", sent, {"io_uncache_req_valid": 0})
    env.check_outputs("M-ISSUE-NC-NOSAVE-VALID", save, {"io_uncache_req_valid": 0})
    issued = await env.cycle()
    assert issued.inputs["io_uncache_req_ready"] == 0
    assert issued.inputs["io_req_valid"] == 0
    env.check_outputs("M-ISSUE-NC-TIMING", issued, {"io_uncache_req_valid": 1})
    held = await env.cycle()
    env.check_outputs("M-ISSUE-NC-TIMING", held, {"io_uncache_req_valid": 1})
    resp = Response(data=0x1122334455667788, nderr=1, error=1)
    tail = await _complete_saved_request(env, resp, sid=0x4)
    assert tail["fire"]["release"].outputs["io_allocated"] == 0
    assert all(tail["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-ISSUE-MMIO-EQ")
async def test_issue_mmio_eq(env):
    """FC-ISSUE / CK-ISSUE (M-ISSUE-MMIO-EQ-TIMING, M-ISSUE-MMIO-PENDING-DELAY).

    Stimulus: on rising edge E a free entry saves an MMIO request
    (mmio=1, nc=0) while io_rob_pendingPtr holds a different value; after the
    save the pending pointer is changed to the request robIdx flag/value/
    isFormer (or held at the same value) while io_uncache_req_ready=0 and
    redirect.valid=0.

    Expected (independent oracle: design spec #FC-ISSUE/CK-ISSUE, inferred):
    pendingPtr_next_r is a one-stage registered copy of io_rob_pendingPtr; the
    save cycle does not assert io_uncache_req_valid, and the next edge after the
    registered copy equals the request robIdx transitions s_idle -> s_req and
    asserts io_uncache_req_valid.

    Completion: check the issue cycle against the registered pendingPtr delay on
    each cycle after the save edge; failure to issue within the bounded window
    is a FAIL.
    """
    req = _mmio_req(
        robIdx_flag=0,
        robIdx_value=0x20,
        robIdx_isFormer=0,
        lqIdx_flag=1,
        lqIdx_value=0x45,
        paddr=0x000000000100,
        mask=0xA5C3,
    )
    env.set_inputs(
        io_rob_pendingPtr_flag=0,
        io_rob_pendingPtr_value=0x10,
        io_rob_pendingPtr_isFormer=0,
    )
    phases = await env.send_request_phases(req)
    save = phases.accepted
    assert save.outputs["io_allocated"] == 1
    assert save.outputs["io_uncache_req_valid"] == 0
    assert save.inputs["io_rob_pendingPtr_value"] == 0x10
    held = await env.cycle()
    assert held.inputs["io_rob_pendingPtr_value"] == 0x10
    env.check_outputs("M-ISSUE-MMIO-PENDING-DELAY", held, {"io_uncache_req_valid": 0})

    env.set_inputs(
        io_rob_pendingPtr_flag=req.robIdx_flag,
        io_rob_pendingPtr_value=req.robIdx_value,
        io_rob_pendingPtr_isFormer=req.robIdx_isFormer,
    )
    after_change = await env.cycle()
    assert after_change.inputs["io_rob_pendingPtr_value"] == 0x20
    env.check_outputs(
        "M-ISSUE-MMIO-PENDING-DELAY", after_change, {"io_uncache_req_valid": 0}
    )
    delayed = await env.cycle()
    env.check_outputs("M-ISSUE-MMIO-PENDING-DELAY", delayed, {"io_uncache_req_valid": 0})
    issued = await env.cycle()
    env.check_outputs("M-ISSUE-MMIO-EQ-TIMING", issued, {"io_uncache_req_valid": 1})
    assert issued.outputs["io_uncache_req_bits_robIdx_value"] == req.robIdx_value

    bus = await env.handshake_bus_request(max_cycles=4)
    assert bus["valid"].tick == issued.tick
    resp = Response(data=0x0011223344556677, nderr=0, error=0)
    tail = await _finish_after_bus_handshake(env, resp, sid=0x2)
    assert tail["fire"]["release"].outputs["io_allocated"] == 0


@pytest.mark.scenario("S-REQ-BACKPRESSURE")
async def test_req_backpressure(env):
    """FC-REQ / CK-REQ (M-REQ-BP-HOLD, M-REQ-HANDSHAKE).

    Stimulus: a legal MMIO/NC request is saved and reaches s_req; bus
    io_uncache_req_ready=0 for short (1-2 cycles) and long (>=4 cycles)
    backpressure, then ready=1 forms a handshake; no new request write and
    redirect.valid=0.

    Expected (independent oracle: design spec #FC-REQ/CK-REQ, inferred): in
    s_req without needFlush io_uncache_req_valid=1 and all payload fields
    (robIdx, addr, vaddr, mask, nc, memBackTypeMM) hold on every backpressure
    cycle; after the valid&&ready edge the next cycle is s_resp and
    io_uncache_req_valid is withdrawn.

    Completion: compare valid and payload each backpressure cycle, then check
    the transition and valid withdrawal one cycle after the handshake; failure
    to handshake within a bounded window is a FAIL.
    """
    cases = (
        (
            _req(
                robIdx_value=0x25,
                robIdx_isFormer=0,
                lqIdx_value=0x31,
                paddr=0x000000000100,
                mask=0xA5C3,
            ),
            1,
        ),
        (
            _req(
                robIdx_value=0x26,
                robIdx_isFormer=1,
                lqIdx_value=0x32,
                paddr=0x000000000208,
                mask=0xA5C3,
            ),
            4,
        ),
        (
            _mmio_req(
                robIdx_value=0x27,
                robIdx_isFormer=0,
                lqIdx_value=0x33,
                paddr=0x000000000310,
                mask=0xA5C3,
            ),
            1,
        ),
        (
            _mmio_req(
                robIdx_value=0x28,
                robIdx_isFormer=1,
                lqIdx_value=0x34,
                paddr=0x000000000418,
                mask=0xA5C3,
            ),
            4,
        ),
    )
    for idx, (req, backpressure_extra) in enumerate(cases):
        if req.is_mmio:
            _set_pending_to_request(env, req)
        phases = await env.send_request_phases(req)
        assert phases.accepted.outputs["io_allocated"] == 1
        bus_valid = await env.wait_bus_request(max_cycles=4)
        assert bus_valid.inputs["io_uncache_req_ready"] == 0
        expected_payload = expected_bus_payload(req)
        env.check_outputs(
            "M-REQ-BP-HOLD",
            bus_valid,
            {"io_uncache_req_valid": 1, **expected_payload},
        )
        for _ in range(backpressure_extra):
            held = await env.cycle()
            assert held.inputs["io_uncache_req_ready"] == 0
            assert held.inputs["io_req_valid"] == 0
            assert held.inputs["io_redirect_valid"] == 0
            env.check_outputs(
                "M-REQ-BP-HOLD",
                held,
                {"io_uncache_req_valid": 1, **expected_payload},
            )
        env.set_ready(uncache_req=1)
        ready_edge = await env.cycle()
        assert ready_edge.inputs["io_uncache_req_ready"] == 1
        env.check_outputs(
            "M-REQ-BP-HOLD",
            ready_edge,
            {"io_uncache_req_valid": 1, **expected_payload},
        )
        after = await env.cycle()
        env.set_ready(uncache_req=0)
        assert after.inputs["io_uncache_req_ready"] == 1
        env.check_outputs("M-REQ-HANDSHAKE", after, {"io_uncache_req_valid": 0})
        resp = Response(
            data=0x1020304050607080 + idx,
            nderr=idx & 1,
            error=(idx >> 1) & 1,
        )
        tail = await _finish_after_bus_handshake(env, resp, sid=0x3 + idx)
        assert tail["fire"]["release"].outputs["io_allocated"] == 0
        assert all(tail["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)

    # Boundary: ready asserted before s_req -> handshake on the first valid edge
    # (no backpressure cycle).  Compare the full payload and withdrawal with
    # the same independent bus-request oracle.
    req = _req(
        robIdx_value=0x2E,
        robIdx_isFormer=1,
        lqIdx_value=0x3A,
        paddr=0x000000000420,
        mask=0xA5C3,
    )
    env.set_ready(uncache_req=1)
    phases = await env.send_request_phases(req)
    assert phases.accepted.outputs["io_allocated"] == 1
    bus_valid = await env.wait_bus_request(max_cycles=4)
    assert bus_valid.inputs["io_uncache_req_ready"] == 1
    expected_payload = expected_bus_payload(req)
    env.check_outputs(
        "M-REQ-HANDSHAKE",
        bus_valid,
        {"io_uncache_req_valid": 1, **expected_payload},
    )
    after = await env.cycle()
    assert after.inputs["io_uncache_req_ready"] == 1
    env.check_outputs("M-REQ-HANDSHAKE", after, {"io_uncache_req_valid": 0})
    env.set_ready(uncache_req=0)
    resp = Response(data=0x5566778899AABBCC, nderr=0, error=1)
    tail = await _finish_after_bus_handshake(env, resp, sid=0x9)
    assert tail["fire"]["release"].outputs["io_allocated"] == 0
    assert all(tail["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-REQ-MASK")
async def test_req_mask(env):
    """FC-REQ / CK-REQ (M-REQ-MASK-LOW, M-REQ-MASK-HIGH).

    Stimulus: two independent legal requests use io_req_bits_paddr[3]=0 and
    paddr[3]=1 respectively while both provide io_req_bits_mask=16'hA5C3; after
    saving, observe uncache.req.bits_mask in s_req.

    Expected (independent oracle: design spec #FC-REQ and OBS-MASK-HALF,
    inferred): paddr[3]=0 yields uncache.req_bits_mask=8'hC3 (mask[7:0]) and
    paddr[3]=1 yields 8'hA5 (mask[15:8]); the half selection leaves all other
    payload fields unchanged.

    Completion: compare the output mask half on the valid s_req cycle of each
    request; end after both halves have been checked.
    """
    cases = (
        (0x123456789AB0, "M-REQ-MASK-LOW", 0xC3, 0),
        (0x123456789AB8, "M-REQ-MASK-HIGH", 0xA5, 1),
    )
    for idx, (paddr, cell_id, expected_mask, bit3) in enumerate(cases):
        req = _req(
            robIdx_value=0x31 + idx,
            robIdx_isFormer=idx,
            lqIdx_value=0x41 + idx,
            paddr=paddr,
            mask=0xA5C3,
            memBackTypeMM=idx,
            exception_bits=(23, 13) if idx == 0 else (21, 7),
        )
        assert ((req.paddr >> 3) & 1) == bit3
        phases = await env.send_request_phases(req)
        assert phases.accepted.outputs["io_allocated"] == 1
        bus_valid = await env.wait_bus_request(max_cycles=4)
        expected_payload = expected_bus_payload(req)
        assert expected_payload["io_uncache_req_bits_mask"] == expected_mask
        env.check_outputs(
            cell_id, bus_valid, {"io_uncache_req_bits_mask": expected_mask}
        )
        env.check_outputs(cell_id, bus_valid, expected_payload)
        resp = Response(data=0xA1B2C3D4E5F60718 + idx, nderr=0, error=idx)
        tail = await _complete_saved_request(env, resp, sid=0x5 + idx)
        assert tail["fire"]["release"].outputs["io_allocated"] == 0
        assert all(tail["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-ID-BIND")
async def test_id_bind(env):
    """FC-ID / CK-ID (M-ID-BIND-MID0, M-ID-SID-RANGE, M-ID-HOLD).

    Stimulus: a request is saved (io_allocated=1, io_req_valid=0) in any active
    state; the bus idResp producer drives io_uncache_idResp_valid=1 with
    bits_mid=7'h00 and bits_sid traversing 0..15 on rising edges, with
    io_req_valid=0 and redirect.valid=0.

    Expected (independent oracle: design spec #FC-ID/CK-ID, inferred): one cycle
    after each idResp sample edge io_slaveId_valid=1 and io_slaveId_bits equals
    the supplied sid; without a release event valid and sid hold across cycles;
    only mid=7'h00 binds for entry0 and all four sid bits 0..15 are preserved.

    Completion: check slaveId.valid and bits one cycle after the sample edge for
    sid=0, 15 and intermediate values, confirm holding until release.
    """
    req = _req(
        robIdx_flag=1,
        robIdx_value=0x33,
        robIdx_isFormer=0,
        lqIdx_flag=1,
        lqIdx_value=0x2D,
        paddr=0x000012345680,
        mask=0xA5C3,
    )
    phases = await env.send_request_phases(req)
    assert phases.accepted.outputs["io_allocated"] == 1
    assert phases.accepted.outputs["io_slaveId_valid"] == 0
    last_sid = None
    for sid in range(16):
        setup, result = await env.send_id_response(mid=0, sid=sid)
        assert setup.inputs["io_uncache_idResp_valid"] == 1
        assert setup.inputs["io_uncache_idResp_bits_mid"] == 0
        if sid == 0:
            assert setup.outputs["io_slaveId_valid"] == 0
        env.check_outputs(
            "M-ID-BIND-MID0",
            result,
            {"io_slaveId_valid": 1, "io_slaveId_bits": sid},
        )
        env.check_outputs(
            "M-ID-SID-RANGE",
            result,
            {"io_slaveId_valid": 1, "io_slaveId_bits": sid},
        )
        if sid in (0, 7, 15):
            held = await env.cycle()
            assert held.inputs["io_uncache_idResp_valid"] == 0
            env.check_outputs(
                "M-ID-HOLD",
                held,
                {"io_slaveId_valid": 1, "io_slaveId_bits": sid},
            )
        last_sid = sid
    bus = await env.handshake_bus_request(max_cycles=4)
    assert bus["ready"].outputs["io_slaveId_valid"] == 1
    assert bus["ready"].outputs["io_slaveId_bits"] == last_sid
    assert bus["accepted"].inputs["io_uncache_idResp_valid"] == 0
    env.check_outputs(
        "M-ID-HOLD",
        bus["accepted"],
        {"io_slaveId_valid": 1, "io_slaveId_bits": last_sid},
    )
    resp = Response(data=0x0F0E0D0C0B0A0908, nderr=1, error=1)
    tail = await _finish_after_bus_handshake(env, resp, send_id=False)
    release = tail["fire"]["release"]
    assert release.outputs["io_allocated"] == 0
    assert release.outputs["io_slaveId_valid"] == 0


@pytest.mark.scenario("S-ID-MID-MISMATCH")
async def test_id_mid_mismatch(env):
    """FC-ID / CK-ID (M-ID-MID-LOW, M-ID-MID-HIGH, M-ID-MID-ALLONES).

    Stimulus: a request is saved with slaveId.valid=0; the idResp producer drives
    io_uncache_idResp_valid=1 with bits_mid in {7'h01, 7'h40, 7'h7F} and a
    different bits_sid, while io_req_valid=0 and redirect.valid=0. This is a
    port-level defensive input not produced by the parent mid==entryIndex gate.

    Expected (independent oracle: design spec #FC-ID and legal input domain,
    inferred): non-zero mid does not match entry0, so one cycle later
    io_slaveId_valid remains 0 and slaveId is not updated (bits not compared
    while valid=0).

    Completion: check slaveId.valid=0 one cycle after each non-zero mid sample
    edge; end after all three mid patterns are checked.
    """
    req = _req(
        robIdx_flag=0,
        robIdx_value=0x14,
        robIdx_isFormer=1,
        lqIdx_flag=0,
        lqIdx_value=0x2C,
        paddr=0x0000000002A0,
        mask=0xA5C3,
    )
    phases = await env.send_request_phases(req)
    assert phases.accepted.outputs["io_allocated"] == 1
    assert phases.accepted.outputs["io_slaveId_valid"] == 0
    mismatch_cases = (
        (0x01, "M-ID-MID-LOW"),
        (0x40, "M-ID-MID-HIGH"),
        (0x7F, "M-ID-MID-ALLONES"),
    )
    for mid, cell_id in mismatch_cases:
        setup, result = await env.send_id_response(mid=mid, sid=0xA)
        assert setup.inputs["io_uncache_idResp_valid"] == 1
        assert setup.inputs["io_uncache_idResp_bits_mid"] == mid
        assert setup.outputs["io_slaveId_valid"] == 0
        env.check_outputs(cell_id, result, {"io_slaveId_valid": 0})
        held = await env.cycle()
        assert held.inputs["io_uncache_idResp_valid"] == 0
        env.check_outputs(cell_id, held, {"io_slaveId_valid": 0})
    id_setup, id_result = await env.send_id_response(mid=0, sid=0x3)
    assert id_result.outputs["io_slaveId_valid"] == 1
    assert id_result.outputs["io_slaveId_bits"] == 0x3
    bus = await env.handshake_bus_request(max_cycles=4)
    resp = Response(data=0xCAFEBABE12345678, nderr=0, error=0)
    tail = await _finish_after_bus_handshake(env, resp, send_id=False)
    assert tail["fire"]["release"].outputs["io_allocated"] == 0


@pytest.mark.scenario("S-ID-RELEASE-WB")
async def test_id_release_wb(env):
    """FC-ID / CK-ID (M-ID-RELEASE-WB; M-ID-RELEASE-INVALID-BITS is out-of-domain).

    Stimulus: a request has slaveId.valid=1 with sid=s and reaches s_wait; the
    consumer drives the matching Out ready=1 on a rising edge to form a
    writeback handshake while io_uncache_idResp_valid=0, io_req_valid=0 and
    redirect.valid=0.

    Expected (independent oracle: design spec #FC-ID/FC-ALLOC and
    OBS-PAYLOAD-INVALID, inferred): one cycle after the writeback handshake edge
    io_slaveId_valid=0; old slaveId.bits is not compared while valid=0 and no
    stale valid sid remains.

    Completion: check slaveId.valid=0 one cycle after the writeback edge and
    confirm invalid-cycle bits are excluded from comparison.
    """
    req = _req(
        robIdx_flag=1,
        robIdx_value=0x52,
        robIdx_isFormer=0,
        lqIdx_flag=0,
        lqIdx_value=0x44,
        paddr=0x0000ABCDE008,
        mask=0xA5C3,
    )
    resp = Response(data=0xABCDEF0123456789, nderr=1, error=1)
    result = await _run_full_transaction(env, req, resp, sid=0x6)
    assert result["id_result"].outputs["io_slaveId_valid"] == 1
    assert result["id_result"].outputs["io_slaveId_bits"] == 0x6
    release = result["fire"]["release"]
    env.check_outputs(
        "M-ID-RELEASE-WB",
        release,
        {"io_slaveId_valid": 0},
    )
    assert release.outputs["io_allocated"] == 0
    assert result["withdrew"].outputs["io_exception_valid"] == 0


@pytest.mark.scenario("S-ID-PRIORITY-WB")
async def test_id_priority_wb(env):
    """FC-ID / CK-ID (M-ID-PRIORITY-WB).

    Stimulus: a request is saved with req_valid=1; on the same cycle the
    consumer forms a writeback handshake in s_wait while the idResp producer
    drives io_uncache_idResp_valid=1 with bits_mid=7'h00 and bits_sid=s_new;
    io_req_valid=0 and redirect.valid=0.

    Expected (independent oracle: design spec #FC-ID priority expression and
    #FC-FLUSH s_wait flush=needFlush|writeback, inferred): the same-cycle
    writeback asserts flush, and flush outranks slaveAck; one cycle later
    io_allocated=0, io_slaveId_valid=0, all control valid outputs are clear and
    the real writeback report asserts io_exception_valid=1. slaveId is not
    updated, but its bits are not compared while valid=0.

    Completion: check the same-cycle writeback+idResp was actually driven, then
    check allocated/slaveId.valid cleared and the one-cycle exception one edge
    later, and settle within the bounded window.
    """
    req = _req(
        robIdx_flag=0,
        robIdx_value=0x2C,
        robIdx_isFormer=1,
        lqIdx_flag=1,
        lqIdx_value=0x5A,
        paddr=0x0000000003B0,
        mask=0xA5C3,
    )
    resp = Response(data=0x13579BDF2468ACE0, nderr=0, error=1)
    phases = await env.send_request_phases(req)
    assert phases.accepted.outputs["io_allocated"] == 1
    bus = await env.handshake_bus_request(max_cycles=8)
    assert bus["accepted"].outputs["io_uncache_req_valid"] == 0
    id_setup, id_result = await env.send_id_response(mid=0, sid=0x4)
    assert id_result.outputs["io_slaveId_valid"] == 1
    assert id_result.outputs["io_slaveId_bits"] == 0x4
    resp_setup, resp_result = await env.send_response(
        resp.data, resp.nderr, resp.error
    )
    wake = await env.wait_wakeup(max_cycles=4)
    assert wake.outputs["io_ncWakeup_valid"] == 1
    out = await env.wait_out_valid(max_cycles=4)
    assert out.outputs["io_ncOut_valid"] == 1

    # In s_wait, writeback asserts flush, and flush outranks slaveAck
    # (FC-ID / FC-FLUSH).  Drive ready and mid==0 idResp on the same edge.
    env.set_ready(nc_out=1)
    wb_setup, wb_result = await env.send_id_response(mid=0, sid=0xE)
    assert wb_setup.outputs["io_ncOut_valid"] == 1
    assert wb_setup.inputs["io_ncOut_ready"] == 1
    assert wb_setup.inputs["io_uncache_idResp_valid"] == 1
    assert wb_setup.inputs["io_uncache_idResp_bits_mid"] == 0
    env.check_outputs(
        "M-ID-PRIORITY-WB",
        wb_result,
        {
            "io_allocated": 0,
            "io_slaveId_valid": 0,
            "io_uncache_req_valid": 0,
            "io_ncWakeup_valid": 0,
            "io_mmioWakeup_valid": 0,
            "io_ncOut_valid": 0,
            "io_mmioOut_valid": 0,
            "io_mmioSelect": 0,
            "io_exception_valid": 1,
        },
    )
    env.set_ready(nc_out=0)
    withdrew = await env.cycle()
    assert withdrew.outputs["io_exception_valid"] == 0
    finished = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-RESP-CAPTURE")
async def test_resp_capture(env):
    """FC-RESP / CK-RESP (M-RESP-DATA, M-RESP-ERR-00/01/10/11, M-RESP-ENTER-WAKE).

    Stimulus: a request has completed the uncache.req valid&&ready handshake and
    has slaveId bound, so it is in s_resp; the bus response producer drives
    io_uncache_resp_valid=1 with distinguishable 64-bit data and nderr/error
    traversing (0,0)/(0,1)/(1,0)/(1,1); redirect.valid=0.

    Expected (independent oracle: design spec #FC-RESP/CK-RESP, inferred): the
    first response (respAccept=0) latches data/nderr/error on the sample edge
    and the next cycle enters s_wakeup; data reaches the output data port and
    nderr/error reach Out exceptionVec_5/_19 and the exception port, preserving
    each of the four combinations.

    Completion: for each error combination check the post-response state and
    subsequent data/error outputs one cycle later; end after all four
    combinations are compared.
    """
    rounds = (
        (
            _req(
                robIdx_value=0x11,
                robIdx_isFormer=0,
                lqIdx_value=0x21,
                paddr=0x000000000100,
                mask=0xA5C3,
                exception_bits=(23, 6),
            ),
            Response(data=0x0123456789ABCDEF, nderr=0, error=0),
            0x1,
            "M-RESP-ERR-00",
        ),
        (
            _mmio_req(
                robIdx_value=0x22,
                robIdx_isFormer=1,
                lqIdx_value=0x32,
                paddr=0x000000000208,
                mask=0xA5C3,
                exception_bits=(21, 7),
            ),
            Response(data=0xFEDCBA9876543210, nderr=0, error=1),
            0x4,
            "M-RESP-ERR-01",
        ),
        (
            _req(
                robIdx_value=0x33,
                robIdx_isFormer=0,
                lqIdx_value=0x43,
                paddr=0x000000000310,
                mask=0xA5C3,
                exception_bits=(15, 4),
            ),
            Response(data=0x5555AAAA5555AAAA, nderr=1, error=0),
            0x9,
            "M-RESP-ERR-10",
        ),
        (
            _mmio_req(
                robIdx_value=0x44,
                robIdx_isFormer=1,
                lqIdx_value=0x54,
                paddr=0x000000000418,
                mask=0xA5C3,
                exception_bits=(13, 3),
            ),
            Response(data=0xAAAAAAAA55555555, nderr=1, error=1),
            0xF,
            "M-RESP-ERR-11",
        ),
    )
    for req, resp, sid, err_cell in rounds:
        if req.is_mmio:
            _set_pending_to_request(env, req)
        await env.send_request_phases(req)
        await env.handshake_bus_request(max_cycles=8)
        id_setup, id_result = await env.send_id_response(mid=0, sid=sid)
        resp_setup, resp_result = await env.send_response(
            resp.data, resp.nderr, resp.error
        )
        env.check_outputs(
            "M-RESP-ENTER-WAKE",
            resp_setup,
            {"io_ncWakeup_valid": 0, "io_mmioWakeup_valid": 0},
        )
        env.check_outputs(
            "M-RESP-ENTER-WAKE",
            resp_result,
            {"io_ncWakeup_valid": req.nc, "io_mmioWakeup_valid": req.mmio},
        )
        wake = await env.wait_wakeup(max_cycles=4)
        out = await env.wait_out_valid(max_cycles=4)
        if req.is_nc:
            data_expected = {"io_ncOut_bits_data": resp.data}
            err_expected = {
                "io_ncOut_bits_uop_exceptionVec_5": resp.nderr,
                "io_ncOut_bits_uop_exceptionVec_19": resp.error,
            }
        else:
            data_expected = {"io_mmioRawData_lqData": resp.data}
            err_expected = {
                "io_mmioOut_bits_uop_exceptionVec_5": resp.nderr,
                "io_mmioOut_bits_uop_exceptionVec_19": resp.error,
            }
        env.check_outputs("M-RESP-DATA", out, data_expected)
        env.check_outputs(err_cell, out, err_expected)
        fire = await env.consume(ready_hold_cycles=0, max_cycles=4)
        release = fire["release"]
        env.check_outputs(
            err_cell,
            release,
            {
                "io_exception_bits_uop_exceptionVec_5": resp.nderr,
                "io_exception_bits_uop_exceptionVec_19": resp.error,
            },
        )
        report, withdrew = await env.wait_exception(max_cycles=4)
        finished = await env.finish(timeout_cycles=4, observe_cycles=2)
        assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-RESP-DUP")
async def test_resp_dup(env):
    """FC-RESP / CK-RESP (M-RESP-DUP-DATA, M-RESP-DUP-ERR).

    Stimulus: the first response has been accepted (respAccept=1) and the
    transaction is in s_wakeup or s_wait without release; the response producer
    drives io_uncache_resp_valid=1 again with different data and opposite
    nderr/error (port-defensive duplicate response, not legal bus behavior).

    Expected (independent oracle: design spec #FC-RESP single-accept contract,
    inferred): respAccept=1 blocks the duplicate from updating data/error; later
    Out/exception still reflect the first accepted values and no extra
    wakeup/Out completion appears.

    Completion: after the duplicate response edge check data/error are unchanged
    and no extra completion output occurs; record this as a defensive boundary.
    """
    cases = (
        (
            _req(
                robIdx_flag=0,
                robIdx_value=0x53,
                robIdx_isFormer=1,
                lqIdx_flag=1,
                lqIdx_value=0x4D,
                paddr=0x000012345670,
                mask=0xA5C3,
                exception_bits=(23, 6),
            ),
            Response(data=0x1122334455667788, nderr=1, error=0),
            Response(data=0x8877665544332211, nderr=0, error=1),
            0x6,
        ),
        (
            _mmio_req(
                robIdx_flag=1,
                robIdx_value=0x64,
                robIdx_isFormer=0,
                lqIdx_flag=0,
                lqIdx_value=0x2C,
                paddr=0x0000ABCDE010,
                mask=0xA5C3,
                exception_bits=(21, 7),
            ),
            Response(data=0xA1A2A3A4A5A6A7A8, nderr=0, error=1),
            Response(data=0x0B0C0D0E0F101112, nderr=1, error=0),
            0xB,
        ),
    )
    for req, first, duplicate, sid in cases:
        assert first.data != duplicate.data
        assert first.nderr != duplicate.nderr
        assert first.error != duplicate.error
        if req.is_mmio:
            _set_pending_to_request(env, req)
        await env.send_request_phases(req)
        await env.handshake_bus_request(max_cycles=8)
        await env.send_id_response(mid=0, sid=sid)
        await env.send_response(first.data, first.nderr, first.error)
        out = await env.wait_out_valid(max_cycles=4)
        assert out.inputs["io_ncOut_ready"] == 0
        assert out.inputs["io_mmioOut_ready"] == 0
        out_valid_field = "io_ncOut_valid" if req.is_nc else "io_mmioOut_valid"
        assert out.outputs[out_valid_field] == 1
        if req.is_nc:
            data_field = "io_ncOut_bits_data"
            err_fields = {
                "io_ncOut_bits_uop_exceptionVec_5": first.nderr,
                "io_ncOut_bits_uop_exceptionVec_19": first.error,
            }
        else:
            data_field = "io_mmioRawData_lqData"
            err_fields = {
                "io_mmioOut_bits_uop_exceptionVec_5": first.nderr,
                "io_mmioOut_bits_uop_exceptionVec_19": first.error,
            }
        env.check_outputs("M-RESP-DUP-DATA", out, {data_field: first.data})
        env.check_outputs("M-RESP-DUP-ERR", out, err_fields)

        dup_setup, dup_result = await env.send_response(
            duplicate.data, duplicate.nderr, duplicate.error
        )
        assert dup_setup.inputs["io_uncache_resp_valid"] == 1
        assert dup_result.inputs["io_uncache_resp_valid"] == 0
        assert dup_result.outputs["io_ncWakeup_valid"] == 0
        assert dup_result.outputs["io_mmioWakeup_valid"] == 0
        assert dup_result.outputs[out_valid_field] == 1
        env.check_outputs(
            "M-RESP-DUP-DATA", dup_result, {data_field: first.data}
        )
        env.check_outputs("M-RESP-DUP-ERR", dup_result, err_fields)

        await env.consume(ready_hold_cycles=1, max_cycles=4)
        report, withdrew = await env.wait_exception(max_cycles=4)
        assert report.outputs["io_exception_valid"] == 1
        env.check_outputs(
            "M-RESP-DUP-ERR",
            report,
            {
                "io_exception_bits_uop_exceptionVec_5": first.nderr,
                "io_exception_bits_uop_exceptionVec_19": first.error,
            },
        )
        assert withdrew.outputs["io_exception_valid"] == 0
        finished = await env.finish(timeout_cycles=4, observe_cycles=2)
        assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-WAKE-NC")
async def test_wake_nc(env):
    """FC-WAKE / CK-WAKE (M-WAKE-NC-VALID, M-WAKE-NC-LQIDX, M-WAKE-NC-PULSE).

    Stimulus: an NC request (nc=1, mmio=0) completes the bus request handshake
    and receives a legal response in s_resp with redirect.valid=0; observe the
    s_wakeup output, which has no ready backpressure on this top.

    Expected (independent oracle: design spec #FC-WAKE/CK-WAKE and
    OBS-WAKE-READY, inferred): one cycle after the response edge
    io_ncWakeup_valid=1, io_mmioWakeup_valid=0, bits_flag/value equal the saved
    request lqIdx; wakeup is a one-cycle pulse withdrawn when the next edge
    enters s_wait.

    Completion: check valid type exclusivity and lqIdx on the s_wakeup cycle,
    then check withdrawal and s_wait one cycle later; missing wakeup within the
    bounded window is a FAIL.
    """
    req = _req(
        robIdx_flag=0,
        robIdx_value=0x19,
        robIdx_isFormer=0,
        lqIdx_flag=1,
        lqIdx_value=0x55,
        vaddr=0x000000000120,
        fullva=0x1122334455667788,
        paddr=0x000000000120,
        gpaddr=0x99AABBCCDDEEFF00,
        mask=0xA5C3,
        memBackTypeMM=0,
        isHyper=0,
        isForVSnonLeafPTE=0,
        exception_bits=(23, 13),
    )
    resp = Response(data=0x0F1E2D3C4B5A6978, nderr=0, error=1)
    await env.send_request_phases(req)
    await env.handshake_bus_request(max_cycles=8)
    await env.send_id_response(mid=0, sid=0x4)
    setup, result = await env.send_response(resp.data, resp.nderr, resp.error)
    env.check_outputs(
        "M-WAKE-NC-VALID",
        setup,
        {"io_ncWakeup_valid": 0, "io_mmioWakeup_valid": 0},
    )
    env.check_outputs(
        "M-WAKE-NC-VALID",
        result,
        {"io_ncWakeup_valid": 1, "io_mmioWakeup_valid": 0},
    )
    env.check_outputs(
        "M-WAKE-NC-LQIDX",
        result,
        {
            "io_ncWakeup_bits_flag": req.lqIdx_flag,
            "io_ncWakeup_bits_value": req.lqIdx_value,
        },
    )
    next_snap = await env.cycle()
    assert next_snap.outputs["io_allocated"] == 1
    env.check_outputs(
        "M-WAKE-NC-PULSE",
        next_snap,
        {
            "io_ncWakeup_valid": 0,
            "io_mmioWakeup_valid": 0,
            "io_ncOut_valid": 1,
            "io_mmioOut_valid": 0,
        },
    )
    await env.consume(ready_hold_cycles=0, max_cycles=4)
    await env.wait_exception(max_cycles=4)
    finished = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-WAKE-MMIO")
async def test_wake_mmio(env):
    """FC-WAKE / CK-WAKE (M-WAKE-MMIO-VALID, M-WAKE-MMIO-LQIDX, M-WAKE-MMIO-PULSE).

    Stimulus: an MMIO request (mmio=1, nc=0) completes the bus request handshake
    and receives a legal response in s_resp with redirect.valid=0; observe the
    s_wakeup output.

    Expected (independent oracle: design spec #FC-WAKE/CK-WAKE and
    OBS-WAKE-READY, inferred): one cycle after the response edge
    io_mmioWakeup_valid=1, io_ncWakeup_valid=0, bits_flag/value equal the saved
    request lqIdx; wakeup is a one-cycle pulse withdrawn on entering s_wait.

    Completion: check valid type exclusivity and lqIdx on the s_wakeup cycle,
    then check withdrawal and s_wait one cycle later.
    """
    req = _mmio_req(
        robIdx_flag=1,
        robIdx_value=0x28,
        robIdx_isFormer=1,
        lqIdx_flag=0,
        lqIdx_value=0x2A,
        vaddr=0x000000000121,
        fullva=0x0123456789ABCDEF,
        paddr=0x0000ABCDE008,
        gpaddr=0x1111222233334444,
        mask=0xA5C3,
        memBackTypeMM=1,
        isHyper=1,
        isForVSnonLeafPTE=1,
        exception_bits=(21, 7, 4),
    )
    resp = Response(data=0x5566778899AABBCC, nderr=1, error=0)
    _set_pending_to_request(env, req)
    await env.send_request_phases(req)
    await env.handshake_bus_request(max_cycles=8)
    await env.send_id_response(mid=0, sid=0x6)
    setup, result = await env.send_response(resp.data, resp.nderr, resp.error)
    env.check_outputs(
        "M-WAKE-MMIO-VALID",
        setup,
        {"io_ncWakeup_valid": 0, "io_mmioWakeup_valid": 0},
    )
    env.check_outputs(
        "M-WAKE-MMIO-VALID",
        result,
        {"io_ncWakeup_valid": 0, "io_mmioWakeup_valid": 1},
    )
    env.check_outputs(
        "M-WAKE-MMIO-LQIDX",
        result,
        {
            "io_mmioWakeup_bits_flag": req.lqIdx_flag,
            "io_mmioWakeup_bits_value": req.lqIdx_value,
        },
    )
    next_snap = await env.cycle()
    assert next_snap.outputs["io_allocated"] == 1
    env.check_outputs(
        "M-WAKE-MMIO-PULSE",
        next_snap,
        {
            "io_ncWakeup_valid": 0,
            "io_mmioWakeup_valid": 0,
            "io_mmioOut_valid": 1,
            "io_ncOut_valid": 0,
        },
    )
    await env.consume(ready_hold_cycles=0, max_cycles=4)
    await env.wait_exception(max_cycles=4)
    finished = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-OUT-NC")
async def test_out_nc(env):
    """FC-OUT / CK-OUT (M-OUT-NC-HOLD, M-OUT-NC-PAYLOAD, M-OUT-NC-RELEASE,
    M-OUT-NC-MMIO-INVALID).

    Stimulus: an NC request has completed the request handshake and a legal
    response and is in s_wait; the consumer drives io_ncOut_ready=0 for short
    (1-2 cycles) and long (>=4 cycles) backpressure then ready=1 to form a
    rising-edge handshake; redirect.valid=0.

    Expected (independent oracle: design spec #FC-OUT/CK-OUT, inferred): in
    s_wait with req.nc=1, io_ncOut_valid=1 and io_mmioOut_valid=0; valid and
    payload (data, paddr, lqIdx, exceptionVec_5/_19) hold each backpressure
    cycle; one cycle after the ready=1 handshake the DUT returns to s_idle and
    valid, allocated and slaveId.valid clear to 0.

    Completion: compare valid/payload each backpressure cycle and check release
    one cycle after handshake; failure to handshake within a bounded window is
    a FAIL.
    """
    cases = ((1, 0x9), (4, 0xE))
    for idx, (hold_cycles, sid) in enumerate(cases):
        req = _req(
            robIdx_flag=idx,
            robIdx_value=0x41 + idx,
            robIdx_isFormer=idx,
            lqIdx_flag=1 - idx,
            lqIdx_value=0x51 + idx,
            vaddr=(0x10000 + idx) & ((1 << 50) - 1),
            paddr=(0x000012345678 + (idx << 4)) | 0x0,
            mask=0xA5C3,
            memBackTypeMM=idx,
            exception_bits=(23, 6) if idx == 0 else (21, 7),
        )
        resp = Response(
            data=0x1111222233334444 + idx * 0x0101010101010101,
            nderr=idx,
            error=1,
        )
        result = await _run_full_transaction(
            env, req, resp, sid=sid, ready_hold_cycles=hold_cycles
        )
        out = result["out"]
        fire = result["fire"]
        expected_payload = _expected_out_payload(req, resp)
        for snap in [out] + list(fire["held"]):
            assert snap.inputs["io_ncOut_ready"] == 0
            env.check_outputs(
                "M-OUT-NC-HOLD",
                snap,
                {"io_ncOut_valid": 1, "io_mmioOut_valid": 0, **expected_payload},
            )
        env.check_outputs("M-OUT-NC-MMIO-INVALID", out, {"io_mmioOut_valid": 0})
        env.check_outputs("M-OUT-NC-PAYLOAD", out, expected_payload)
        ready = fire["ready"]
        assert ready.inputs["io_ncOut_ready"] == 1
        assert ready.outputs["io_ncOut_valid"] == 1
        release = fire["release"]
        env.check_outputs(
            "M-OUT-NC-RELEASE",
            release,
            {
                "io_allocated": 0,
                "io_slaveId_valid": 0,
                "io_uncache_req_valid": 0,
                "io_ncOut_valid": 0,
                "io_mmioOut_valid": 0,
            },
        )
        assert release.outputs["io_exception_valid"] == 1
        assert result["withdrew"].outputs["io_exception_valid"] == 0
        assert all(result["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)

    # Boundary: matching ready asserted before s_wait -> consume handshake on
    # the first Out valid edge (zero backpressure cycles).  Compare the full
    # payload and the one-cycle release with the same independent oracles.
    req = _req(
        robIdx_value=0x4A,
        robIdx_isFormer=0,
        lqIdx_flag=1,
        lqIdx_value=0x5B,
        vaddr=0x000000000140,
        paddr=0x000012345688,
        mask=0xA5C3,
        memBackTypeMM=1,
        exception_bits=(23, 6),
    )
    resp = Response(data=0x3333444455556666, nderr=1, error=0)
    phases = await env.send_request_phases(req)
    assert phases.accepted.outputs["io_allocated"] == 1
    await env.handshake_bus_request(max_cycles=8)
    await env.send_id_response(mid=0, sid=0x5)
    env.set_ready(nc_out=1)
    await env.send_response(resp.data, resp.nderr, resp.error)
    out = await env.wait_out_valid(max_cycles=4)
    assert out.outputs["io_ncOut_valid"] == 1
    assert out.inputs["io_ncOut_ready"] == 1
    expected_payload = _expected_out_payload(req, resp)
    env.check_outputs(
        "M-OUT-NC-PAYLOAD",
        out,
        {"io_ncOut_valid": 1, "io_mmioOut_valid": 0, **expected_payload},
    )
    env.check_outputs("M-OUT-NC-MMIO-INVALID", out, {"io_mmioOut_valid": 0})
    release = await env.cycle()
    env.set_ready(nc_out=0)
    env.check_outputs(
        "M-OUT-NC-RELEASE",
        release,
        {
            "io_allocated": 0,
            "io_slaveId_valid": 0,
            "io_uncache_req_valid": 0,
            "io_ncOut_valid": 0,
            "io_mmioOut_valid": 0,
        },
    )
    assert release.outputs["io_exception_valid"] == 1
    report, withdrew = await env.wait_exception(max_cycles=4)
    assert withdrew.outputs["io_exception_valid"] == 0
    finished = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-OUT-MMIO")
async def test_out_mmio(env):
    """FC-OUT / CK-OUT (M-OUT-MMIO-HOLD, M-OUT-MMIO-PAYLOAD, M-OUT-MMIO-RELEASE,
    M-OUT-MMIO-NC-INVALID).

    Stimulus: an MMIO request has completed the request handshake and a legal
    response and is in s_wait; the consumer drives io_mmioOut_ready=0 for short
    and long backpressure then ready=1 to form a rising-edge handshake; observe
    mmioOut and mmioRawData.lqData; redirect.valid=0.

    Expected (independent oracle: design spec #FC-OUT/CK-OUT and
    OBS-MMIO-DATA/MMIO-PADDR, inferred): in s_wait with req.nc=0,
    io_mmioOut_valid=1 and io_ncOut_valid=0; valid and payload (debug_paddr,
    lqIdx, exceptionVec_5/_19) hold, data on mmioRawData.lqData equals the
    response data; one cycle after the handshake allocated and slaveId.valid
    clear.

    Completion: compare valid/payload each backpressure cycle and check release
    one cycle after handshake; failure to handshake within a bounded window is
    a FAIL.
    """
    cases = ((1, 0x3), (4, 0xC))
    for idx, (hold_cycles, sid) in enumerate(cases):
        req = _mmio_req(
            robIdx_flag=idx,
            robIdx_value=0x61 + idx,
            robIdx_isFormer=idx,
            lqIdx_flag=idx,
            lqIdx_value=0x71 + idx,
            vaddr=(0x20000 + idx) & ((1 << 50) - 1),
            paddr=0x0000ABCDE008 + (idx << 4),
            mask=0xA5C3,
            memBackTypeMM=1 - idx,
            exception_bits=(15, 4) if idx == 0 else (13, 3),
        )
        resp = Response(
            data=0x2222333344445555 + idx * 0x0101010101010101,
            nderr=idx,
            error=1,
        )
        result = await _run_full_transaction(
            env, req, resp, sid=sid, ready_hold_cycles=hold_cycles
        )
        out = result["out"]
        fire = result["fire"]
        expected_payload = _expected_out_payload(req, resp)
        for snap in [out] + list(fire["held"]):
            assert snap.inputs["io_mmioOut_ready"] == 0
            env.check_outputs(
                "M-OUT-MMIO-HOLD",
                snap,
                {"io_mmioOut_valid": 1, "io_ncOut_valid": 0, **expected_payload},
            )
        env.check_outputs("M-OUT-MMIO-NC-INVALID", out, {"io_ncOut_valid": 0})
        env.check_outputs("M-OUT-MMIO-PAYLOAD", out, expected_payload)
        ready = fire["ready"]
        assert ready.inputs["io_mmioOut_ready"] == 1
        assert ready.outputs["io_mmioOut_valid"] == 1
        release = fire["release"]
        env.check_outputs(
            "M-OUT-MMIO-RELEASE",
            release,
            {
                "io_allocated": 0,
                "io_slaveId_valid": 0,
                "io_uncache_req_valid": 0,
                "io_ncOut_valid": 0,
                "io_mmioOut_valid": 0,
            },
        )
        assert release.outputs["io_exception_valid"] == 1
        assert result["withdrew"].outputs["io_exception_valid"] == 0
        assert all(result["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-OUT-MMIOSELECT")
async def test_out_mmioselect(env):
    """FC-OUT / CK-OUT (M-OUT-MMIOSELECT-HI, M-OUT-MMIOSELECT-IDLE,
    M-OUT-MMIOSELECT-NC).

    Stimulus: run one NC and one MMIO transaction, covering idle, s_req,
    s_resp, s_wakeup and s_wait stages, observing io_mmioSelect every cycle;
    the request type fields are not rewritten during the transaction.

    Expected (independent oracle: design spec #FC-OUT mmioSelect semantics,
    inferred): io_mmioSelect=(state!=0)&&req_mmio: idle is always 0; MMIO is 1
    in every non-idle stage; NC is 0 in every non-idle stage; after release to
    idle it returns to 0.

    Completion: check mmioSelect every cycle across idle/NC/MMIO stages and
    confirm 0 after release.
    """
    env.check_outputs("M-OUT-MMIOSELECT-IDLE", env.current, {"io_mmioSelect": 0})
    cases = (
        (
            _req(
                robIdx_value=0x19,
                robIdx_isFormer=0,
                lqIdx_value=0x29,
                paddr=0x000000000100,
                mask=0xA5C3,
                exception_bits=(23, 13),
            ),
            Response(data=0x0123456789ABCDEF, nderr=0, error=1),
            0x3,
        ),
        (
            _mmio_req(
                robIdx_value=0x2A,
                robIdx_isFormer=1,
                lqIdx_value=0x3A,
                paddr=0x000000000208,
                mask=0xA5C3,
                exception_bits=(21, 7),
            ),
            Response(data=0xFEDCBA9876543210, nderr=1, error=0),
            0xC,
        ),
    )
    for req, resp, sid in cases:
        if req.is_mmio:
            _set_pending_to_request(env, req)
        cell = "M-OUT-MMIOSELECT-HI" if req.is_mmio else "M-OUT-MMIOSELECT-NC"
        expected_select = int(req.mmio)
        phases = await env.send_request_phases(req)
        save = phases.accepted
        env.check_outputs("M-OUT-MMIOSELECT-IDLE", save, {"io_mmioSelect": 0})
        bus = await env.handshake_bus_request(max_cycles=8)
        env.check_outputs(cell, bus["valid"], {"io_mmioSelect": expected_select})
        env.check_outputs(cell, bus["ready"], {"io_mmioSelect": expected_select})
        env.check_outputs(cell, bus["accepted"], {"io_mmioSelect": expected_select})
        id_setup, id_result = await env.send_id_response(mid=0, sid=sid)
        env.check_outputs(cell, id_result, {"io_mmioSelect": expected_select})
        resp_setup, resp_result = await env.send_response(
            resp.data, resp.nderr, resp.error
        )
        env.check_outputs(cell, resp_result, {"io_mmioSelect": expected_select})
        wake = await env.wait_wakeup(max_cycles=4)
        env.check_outputs(cell, wake, {"io_mmioSelect": expected_select})
        out = await env.wait_out_valid(max_cycles=4)
        env.check_outputs(cell, out, {"io_mmioSelect": expected_select})
        fire = await env.consume(ready_hold_cycles=0, max_cycles=4)
        release = fire["release"]
        env.check_outputs("M-OUT-MMIOSELECT-IDLE", release, {"io_mmioSelect": 0})
        report, withdrew = await env.wait_exception(max_cycles=4)
        finished = await env.finish(timeout_cycles=4, observe_cycles=2)
        env.check_outputs("M-OUT-MMIOSELECT-IDLE", finished, {"io_mmioSelect": 0})


@pytest.mark.scenario("S-EXC-REPORT")
async def test_exc_report(env):
    """FC-EXC / CK-EXC (M-EXC-PULSE, M-EXC-META, M-EXC-BIT5, M-EXC-BIT19,
    M-EXC-NOERROR).

    Stimulus: a legal request traverses the full flow and forms a real writeback
    handshake with consumer ready=1 in s_wait; the request carries
    distinguishable 8 input exception bits plus robIdx/fullva/gpaddr/isHyper/
    isForVSnonLeafPTE and responses cover nderr/error combinations including no
    error; observe exception.valid and fields for two cycles after writeback.

    Expected (independent oracle: design spec #FC-EXC/CK-EXC, inferred): one
    cycle after the writeback sample edge io_exception_valid=1 with original
    request metadata and bit5=nderr, bit19=derr; no-error also reports; the next
    cycle io_exception_valid=0 (single cycle).

    Completion: after each real writeback check exception.valid and all
    exported fields one cycle later, then check withdrawal the cycle after;
    compare all four error combinations and no-error.
    """
    rounds = (
        (0x0123456789ABCDEF, 0, 0, (), 0x1, 0x11, 0x000000000100),
        (0xFEDCBA9876543210, 1, 0, (23, 21, 15, 13), 0x6, 0x22, 0x000000000208),
        (0x0F1E2D3C4B5A6978, 0, 1, (7, 6, 4, 3), 0xA, 0x33, 0x000000000310),
        (0x1122334455667788, 1, 1, (23, 21, 15, 13, 7, 6, 4, 3), 0xF, 0x44, 0x000000000418),
    )
    for data, nderr, error, bits, sid, rob_value, paddr in rounds:
        req = _req(
            robIdx_flag=rob_value & 1,
            robIdx_value=rob_value,
            robIdx_isFormer=(rob_value >> 1) & 1,
            lqIdx_flag=sid & 1,
            lqIdx_value=(0x20 + rob_value) & 0x7F,
            vaddr=(0x1000 + rob_value) & ((1 << 50) - 1),
            fullva=0x1000000000000000 | (rob_value << 8) | 0x5A,
            paddr=paddr,
            gpaddr=0x2000000000000000 | (rob_value << 8) | 0xA5,
            mask=0xA5C3,
            memBackTypeMM=rob_value & 1,
            isHyper=(rob_value >> 2) & 1,
            isForVSnonLeafPTE=(rob_value >> 1) & 1,
            exception_bits=bits,
        )
        resp = Response(data=data, nderr=nderr, error=error)
        result = await _run_full_transaction(env, req, resp, sid=sid)
        report = result["exception"]
        withdrew = result["withdrew"]
        env.check_outputs("M-EXC-PULSE", report, {"io_exception_valid": 1})
        env.check_outputs("M-EXC-PULSE", withdrew, {"io_exception_valid": 0})
        env.check_outputs(
            "M-EXC-BIT5",
            report,
            {"io_exception_bits_uop_exceptionVec_5": nderr},
        )
        env.check_outputs(
            "M-EXC-BIT19",
            report,
            {"io_exception_bits_uop_exceptionVec_19": error},
        )
        expected_meta = expected_exception(req, resp)
        expected_meta.pop("io_exception_valid")
        expected_meta.pop("io_exception_bits_uop_exceptionVec_5")
        expected_meta.pop("io_exception_bits_uop_exceptionVec_19")
        env.check_outputs("M-EXC-META", report, expected_meta)
        if nderr == 0 and error == 0:
            env.check_outputs(
                "M-EXC-NOERROR",
                report,
                {
                    "io_exception_valid": 1,
                    "io_exception_bits_uop_exceptionVec_5": 0,
                    "io_exception_bits_uop_exceptionVec_19": 0,
                },
            )
            env.check_outputs("M-EXC-NOERROR", withdrew, {"io_exception_valid": 0})


@pytest.mark.scenario("S-FLUSH-NO-REDIRECT")
async def test_flush_no_redirect(env):
    """FC-FLUSH / CK-FLUSH (M-FLUSH-NOREDIR).

    Stimulus: a legal MMIO/NC request completes s_idle->s_req->s_resp->s_wakeup
    ->s_wait and is consumed while redirect.valid=0 throughout and other inputs
    follow normal handshakes.

    Expected (independent oracle: design spec #FC-FLUSH/FC-OUT, inferred):
    without redirect there is no needFlush/needFlushReg; states advance normally
    and complete exactly once, and allocated/req.valid/wakeup/Out/exception
    timing is unaffected by cancellation paths.

    Completion: check every stage shows no cancellation and the transaction is
    consumed once with a one-cycle exception.
    """
    cases = (
        (
            _req(robIdx_value=0x26, lqIdx_value=0x31, paddr=0x000000000100),
            Response(data=0x0102030405060708, nderr=0, error=1),
            0x2,
        ),
        (
            _mmio_req(robIdx_value=0x37, lqIdx_value=0x42, paddr=0x000000000208),
            Response(data=0x1112131415161718, nderr=1, error=0),
            0xB,
        ),
    )
    for req, resp, sid in cases:
        result = await _run_full_transaction(env, req, resp, sid=sid)
        save = result["save"]
        bus_valid = result["bus"]["valid"]
        wake = result["wake"]
        out = result["out"]
        release = result["fire"]["release"]
        withdrew = result["withdrew"]
        for snap in (save, bus_valid, wake, out, release, withdrew):
            assert snap.inputs["io_redirect_valid"] == 0
        env.check_outputs(
            "M-FLUSH-NOREDIR",
            save,
            {"io_allocated": 1, "io_uncache_req_valid": 0},
        )
        env.check_outputs(
            "M-FLUSH-NOREDIR",
            bus_valid,
            {"io_uncache_req_valid": 1},
        )
        if req.is_nc:
            wake_expected = {"io_ncWakeup_valid": 1, "io_mmioWakeup_valid": 0}
            out_expected = {"io_ncOut_valid": 1, "io_mmioOut_valid": 0}
        else:
            wake_expected = {"io_ncWakeup_valid": 0, "io_mmioWakeup_valid": 1}
            out_expected = {"io_ncOut_valid": 0, "io_mmioOut_valid": 1}
        env.check_outputs("M-FLUSH-NOREDIR", wake, wake_expected)
        env.check_outputs("M-FLUSH-NOREDIR", out, out_expected)
        env.check_outputs(
            "M-FLUSH-NOREDIR",
            release,
            {
                "io_allocated": 0,
                "io_slaveId_valid": 0,
                "io_ncWakeup_valid": 0,
                "io_mmioWakeup_valid": 0,
                "io_ncOut_valid": 0,
                "io_mmioOut_valid": 0,
                "io_uncache_req_valid": 0,
                "io_exception_valid": 1,
            },
        )
        env.check_outputs("M-FLUSH-NOREDIR", withdrew, {"io_exception_valid": 0})
        assert all(result["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-FLUSH-IDLE-NOREQ")
async def test_flush_idle_noreq(env):
    """FC-FLUSH / CK-FLUSH (M-FLUSH-IDLE).

    Stimulus: the entry is idle with req_valid=0 (allocated=0); drive
    redirect.valid=1 with legal RobPtr/Redirect encodings (varying level,
    flag/value/isFormer) on a rising edge while all other inputs stay idle.

    Expected (independent oracle: design spec #FC-FLUSH, inferred): needFlush is
    gated by req_valid, so with req_valid=0 any redirect leaves state and
    occupancy unchanged; allocated, slaveId.valid, wakeup, Out,
    uncache.req.valid and mmioSelect all remain inactive and no completion is
    produced.

    Completion: check all control valid outputs remain 0 before and after the
    redirect edge, and no completion state appears.
    """
    current = env.current
    env.check_outputs("M-FLUSH-IDLE", current, _IDLE_CONTROL_OUTPUTS)
    redirects = (
        Redirect(valid=1, level=0, robIdx_flag=0, robIdx_value=0x00, robIdx_isFormer=0),
        Redirect(valid=1, level=1, robIdx_flag=0, robIdx_value=0x80, robIdx_isFormer=1),
        Redirect(valid=1, level=0, robIdx_flag=1, robIdx_value=0x7F, robIdx_isFormer=0),
        Redirect(valid=1, level=1, robIdx_flag=1, robIdx_value=0xFF, robIdx_isFormer=1),
        Redirect(valid=0, level=0, robIdx_flag=0, robIdx_value=0x00, robIdx_isFormer=0),
    )

    async def wait_redirect_sampled(target):
        for _ in range(6):
            snap = await env.cycle()
            assert snap.inputs["io_req_valid"] == 0
            env.check_outputs("M-FLUSH-IDLE", snap, _IDLE_CONTROL_OUTPUTS)
            if (
                snap.inputs["io_redirect_valid"] == target.valid
                and snap.inputs["io_redirect_bits_level"] == target.level
                and snap.inputs["io_redirect_bits_robIdx_flag"] == target.robIdx_flag
                and snap.inputs["io_redirect_bits_robIdx_value"] == target.robIdx_value
                and snap.inputs["io_redirect_bits_robIdx_isFormer"] == target.robIdx_isFormer
            ):
                return snap
        raise AssertionError(
            f"redirect encoding not sampled within bounded window: {target}"
        )

    for redirect in redirects:
        env.set_redirect(redirect)
        await wait_redirect_sampled(redirect)
    after = await env.cycle()
    env.check_outputs("M-FLUSH-IDLE", after, _IDLE_CONTROL_OUTPUTS)
    finished = await env.finish(timeout_cycles=2, observe_cycles=2)
    assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-RESET-IDLE")
async def test_reset_idle(env):
    """FC-RESET / CK-RESET (M-RESET-IDLE-ASYNC, M-RESET-IDLE-EXC,
    M-RESET-IDLE-NEW).

    Stimulus: the entry is idle (allocated=0, slaveId.valid=0, wakeup/Out/
    uncache.req.valid/mmioSelect=0); the environment asynchronously asserts
    io_reset and holds it across at least one clock rising edge, then releases
    it and sends a legal new request to completion.

    Expected (independent oracle: design spec #FC-RESET/CK-RESET, inferred):
    asserting io_reset immediately clears visible control outputs; after a
    clock edge during reset io_exception_valid=0; after release the DUT accepts
    and fully completes a new request from s_idle with no stale output.

    Completion: check control outputs at the asynchronous assertion instant and
    exception.valid after a clock edge during reset; after release check the new
    request completes and settles within a bounded window.
    """
    idle_before = env.current
    env.check_outputs("M-RESET-IDLE-ASYNC", idle_before, _IDLE_CONTROL_OUTPUTS)
    immediate = await env.assert_reset_immediate(cycles=0)
    assert immediate.reset == 1
    env.check_outputs("M-RESET-IDLE-ASYNC", immediate, _IDLE_CONTROL_OUTPUTS)
    edge_in_reset = await env.cycle()
    env.check_outputs("M-RESET-IDLE-EXC", edge_in_reset, {"io_exception_valid": 0})
    env.check_outputs("M-RESET-IDLE-ASYNC", edge_in_reset, _IDLE_CONTROL_OUTPUTS)
    released = await env.release_reset(cycles=1)
    assert released.reset == 0
    env.check_outputs("M-RESET-IDLE-ASYNC", released, _IDLE_CONTROL_OUTPUTS)
    req = _req(
        robIdx_flag=1,
        robIdx_value=0x29,
        robIdx_isFormer=1,
        lqIdx_flag=1,
        lqIdx_value=0x37,
        paddr=0x000000000308,
        mask=0xA5C3,
        exception_bits=(23, 6),
    )
    resp = Response(data=0xCAFED00D12345678, nderr=0, error=1)
    result = await _run_full_transaction(env, req, resp, sid=0x7)
    env.check_outputs("M-RESET-IDLE-NEW", result["save"], {"io_allocated": 1})
    env.check_outputs(
        "M-RESET-IDLE-NEW", result["bus"]["valid"], {"io_uncache_req_valid": 1}
    )
    env.check_outputs(
        "M-RESET-IDLE-NEW",
        result["wake"],
        {"io_ncWakeup_valid": 1, "io_mmioWakeup_valid": 0},
    )
    env.check_outputs(
        "M-RESET-IDLE-NEW",
        result["out"],
        {"io_ncOut_valid": 1, "io_mmioOut_valid": 0},
    )
    env.check_outputs(
        "M-RESET-IDLE-NEW",
        result["fire"]["release"],
        {
            "io_allocated": 0,
            "io_slaveId_valid": 0,
            "io_uncache_req_valid": 0,
            "io_ncWakeup_valid": 0,
            "io_mmioWakeup_valid": 0,
            "io_ncOut_valid": 0,
            "io_mmioOut_valid": 0,
            "io_exception_valid": 1,
        },
    )
    env.check_outputs(
        "M-RESET-IDLE-NEW", result["withdrew"], {"io_exception_valid": 0}
    )
    assert all(result["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_reset_inflight(env):
    """FC-RESET / CK-RESET (M-RESET-INFLIGHT-ASYNC, M-RESET-INFLIGHT-NOCOMPLETE,
    M-RESET-INFLIGHT-NEW).

    Stimulus: place the transaction in s_req (waiting ready), s_resp (waiting
    response), s_wakeup and s_wait with slaveAccept=1; asynchronously assert
    io_reset in each stage and hold at least one clock rising edge before
    release; after release send a legal new request to completion.

    Expected (independent oracle: design spec #FC-RESET/CK-RESET, inferred):
    asynchronous reset immediately clears req_valid, slaveAccept, state=s_idle,
    nderr, derr, respAccept, needFlushReg and pendingPtr_next_r, making visible
    control outputs inactive; io_exception_valid=0 after a clock edge during
    reset; the old transaction produces no wakeup/Out/exception; after release
    the new request completes from an independent history.

    Completion: check control outputs clear at the reset assertion instant in
    each in-flight stage, check exception.valid after the reset edge, and check
    the new transaction completes with no old-transaction output.
    """
    stages = (
        ("s_req", False),
        ("s_resp", True),
        ("s_wakeup", False),
        ("s_wait", True),
    )
    for idx, (stage, use_mmio) in enumerate(stages):
        if use_mmio:
            req = _mmio_req(
                robIdx_flag=idx & 1,
                robIdx_value=0x30 + idx,
                robIdx_isFormer=1,
                lqIdx_flag=1,
                lqIdx_value=0x40 + idx,
                paddr=(0x000000000100 + (idx << 4)) | 0x8,
                mask=0xA5C3,
                exception_bits=(23, 13, 7),
            )
        else:
            req = _req(
                robIdx_flag=idx & 1,
                robIdx_value=0x20 + idx,
                robIdx_isFormer=1,
                lqIdx_flag=0,
                lqIdx_value=0x30 + idx,
                paddr=0x000000000100 + (idx << 4),
                mask=0xA5C3,
                exception_bits=(21, 6),
            )
        resp = Response(
            data=0x1020304050607080 + idx,
            nderr=idx & 1,
            error=(idx >> 1) & 1,
        )
        sid = 0x2 + idx * 2
        if req.is_mmio:
            _set_pending_to_request(env, req)
        await env.send_request_phases(req)
        if stage == "s_req":
            await env.wait_bus_request(max_cycles=4)
            id_setup, id_result = await env.send_id_response(mid=0, sid=sid)
            stage_snap = id_result
        elif stage == "s_resp":
            await env.handshake_bus_request(max_cycles=4)
            id_setup, id_result = await env.send_id_response(mid=0, sid=sid)
            stage_snap = id_result
        elif stage == "s_wakeup":
            await env.handshake_bus_request(max_cycles=4)
            id_setup, id_result = await env.send_id_response(mid=0, sid=sid)
            resp_setup, resp_result = await env.send_response(
                resp.data, resp.nderr, resp.error
            )
            stage_snap = resp_result
        else:
            await env.handshake_bus_request(max_cycles=4)
            id_setup, id_result = await env.send_id_response(mid=0, sid=sid)
            resp_setup, resp_result = await env.send_response(
                resp.data, resp.nderr, resp.error
            )
            wake = await env.wait_wakeup(max_cycles=4)
            stage_snap = await env.wait_out_valid(max_cycles=4)
        assert stage_snap.outputs["io_allocated"] == 1
        assert stage_snap.outputs["io_slaveId_valid"] == 1
        if stage == "s_req":
            assert stage_snap.outputs["io_uncache_req_valid"] == 1
        elif stage == "s_wakeup":
            assert stage_snap.outputs["io_ncWakeup_valid"] == int(req.is_nc)
            assert stage_snap.outputs["io_mmioWakeup_valid"] == int(req.is_mmio)
        elif stage == "s_wait":
            assert stage_snap.outputs["io_ncOut_valid"] == int(req.is_nc)
            assert stage_snap.outputs["io_mmioOut_valid"] == int(req.is_mmio)

        immediate = await env.assert_reset_immediate(cycles=0)
        assert immediate.reset == 1
        cleared = {
            "io_allocated": 0,
            "io_slaveId_valid": 0,
            "io_uncache_req_valid": 0,
            "io_ncWakeup_valid": 0,
            "io_mmioWakeup_valid": 0,
            "io_ncOut_valid": 0,
            "io_mmioOut_valid": 0,
            "io_mmioSelect": 0,
        }
        env.check_outputs("M-RESET-INFLIGHT-ASYNC", immediate, cleared)
        edge_in_reset = await env.cycle()
        env.check_outputs(
            "M-RESET-INFLIGHT-ASYNC",
            edge_in_reset,
            {**cleared, "io_exception_valid": 0},
        )
        released = await env.release_reset(cycles=1)
        env.check_outputs("M-RESET-INFLIGHT-NOCOMPLETE", released, _IDLE_CONTROL_OUTPUTS)
        idle_obs = await env.cycle()
        env.check_outputs("M-RESET-INFLIGHT-NOCOMPLETE", idle_obs, _IDLE_CONTROL_OUTPUTS)

        new_mmio = not use_mmio
        if new_mmio:
            new_req = _mmio_req(
                robIdx_flag=1,
                robIdx_value=0x60 + idx,
                robIdx_isFormer=0,
                lqIdx_flag=1,
                lqIdx_value=0x50 + idx,
                paddr=0x0000ABCDE008,
                mask=0xA5C3,
                exception_bits=(15, 4),
            )
        else:
            new_req = _req(
                robIdx_flag=0,
                robIdx_value=0x50 + idx,
                robIdx_isFormer=0,
                lqIdx_flag=0,
                lqIdx_value=0x60 + idx,
                paddr=0x000000000208,
                mask=0xA5C3,
                exception_bits=(3,),
            )
        new_resp = Response(
            data=0x8877665544332210 + idx,
            nderr=(idx + 1) & 1,
            error=1 if idx == 0 else 0,
        )
        new_sid = 0xD - idx
        result = await _run_full_transaction(
            env, new_req, new_resp, sid=new_sid
        )
        assert result["id_result"].outputs["io_slaveId_valid"] == 1
        assert result["id_result"].outputs["io_slaveId_bits"] == new_sid
        env.check_outputs(
            "M-RESET-INFLIGHT-NEW", result["save"], {"io_allocated": 1}
        )
        env.check_outputs(
            "M-RESET-INFLIGHT-NEW",
            result["bus"]["valid"],
            expected_bus_payload(new_req),
        )
        env.check_outputs(
            "M-RESET-INFLIGHT-NEW",
            result["out"],
            _expected_out_payload(new_req, new_resp),
        )
        env.check_outputs(
            "M-RESET-INFLIGHT-NEW",
            result["exception"],
            expected_exception(new_req, new_resp),
        )
        env.check_outputs(
            "M-RESET-INFLIGHT-NEW",
            result["fire"]["release"],
            {"io_allocated": 0, "io_slaveId_valid": 0},
        )
        assert all(result["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-REUSE-MULTI")
async def test_reuse_multi(env):
    """FC-REUSE / CK-REUSE (M-REUSE-ROUNDS, M-REUSE-CLEAR-ERR, M-REUSE-NO-LEAK;
    M-REUSE-PAYLOAD-INVALID is out-of-domain).

    Stimulus: run multiple consecutive rounds with types NC->MMIO->NC, each
    round using different data, paddr, lqIdx, sid, exception bits and
    nderr/error; each new legal request is driven the cycle after the previous
    round's consume handshake releases the entry; redirect.valid=0.

    Expected (independent oracle: design spec #FC-REUSE/CK-REUSE, inferred):
    each round's data/sid/error matches its independent request/response
    history; a new request overwrites all req fields and clears nderr/derr/
    slaveAccept; no stale sid/data/error or cancellation state leaks between
    rounds; payload is not compared while invalid.

    Completion: check save, response, wakeup, Out and exception results per
    round and confirm allocated=0 after each handshake; settle all rounds within
    a bounded window.
    """
    rounds = (
        (
            _req(
                robIdx_flag=0,
                robIdx_value=0x11,
                robIdx_isFormer=0,
                lqIdx_flag=0,
                lqIdx_value=0x21,
                vaddr=0x100000000001,
                fullva=0x1111111111111111,
                paddr=0x123456789AB0,
                gpaddr=0x0101010101010101,
                mask=0xA5C3,
                memBackTypeMM=0,
                isHyper=0,
                isForVSnonLeafPTE=0,
                exception_bits=(23, 13, 6),
            ),
            Response(data=0x1111222233334444, nderr=1, error=0),
            0x3,
        ),
        (
            _mmio_req(
                robIdx_flag=1,
                robIdx_value=0x22,
                robIdx_isFormer=1,
                lqIdx_flag=1,
                lqIdx_value=0x52,
                vaddr=0x200000000002,
                fullva=0x2222222222222222,
                paddr=0x0000ABCDE008,
                gpaddr=0x0202020202020202,
                mask=0x5A3C,
                memBackTypeMM=1,
                isHyper=1,
                isForVSnonLeafPTE=0,
                exception_bits=(21, 7, 4),
            ),
            Response(data=0x5555666677778888, nderr=0, error=1),
            0xC,
        ),
        (
            _req(
                robIdx_flag=0,
                robIdx_value=0x33,
                robIdx_isFormer=1,
                lqIdx_flag=1,
                lqIdx_value=0x33,
                vaddr=0x300000000003,
                fullva=0x3333333333333333,
                paddr=0x000012345678,
                gpaddr=0x0303030303030303,
                mask=0xC35A,
                memBackTypeMM=1,
                isHyper=0,
                isForVSnonLeafPTE=1,
                exception_bits=(15, 4, 3),
            ),
            Response(data=0x9999AAAABBBBCCCC, nderr=1, error=1),
            0x7,
        ),
    )
    prev_req = None
    prev_resp = None
    prev_sid = None
    for idx, (req, resp, sid) in enumerate(rounds):
        if req.is_mmio:
            _set_pending_to_request(env, req)
        phases = await env.send_request_phases(req)
        sent = phases.sent
        save = phases.accepted
        env.check_outputs("M-REUSE-NO-LEAK", sent, _IDLE_CONTROL_OUTPUTS)
        env.check_outputs(
            "M-REUSE-CLEAR-ERR",
            save,
            {
                "io_slaveId_valid": 0,
                "io_ncOut_bits_uop_exceptionVec_5": 0,
                "io_ncOut_bits_uop_exceptionVec_19": 0,
                "io_mmioOut_bits_uop_exceptionVec_5": 0,
                "io_mmioOut_bits_uop_exceptionVec_19": 0,
            },
        )
        env.check_outputs(
            "M-REUSE-NO-LEAK",
            save,
            {
                "io_allocated": 1,
                "io_slaveId_valid": 0,
                "io_ncWakeup_valid": 0,
                "io_mmioWakeup_valid": 0,
                "io_ncOut_valid": 0,
                "io_mmioOut_valid": 0,
                "io_exception_valid": 0,
            },
        )
        env.check_outputs("M-REUSE-ROUNDS", save, {"io_allocated": 1})

        bus = await env.handshake_bus_request(max_cycles=8)
        env.check_outputs(
            "M-REUSE-ROUNDS",
            bus["valid"],
            {"io_uncache_req_valid": 1, **expected_bus_payload(req)},
        )
        _, id_result = await env.send_id_response(mid=0, sid=sid)
        if prev_sid is not None:
            assert sid != prev_sid
            assert id_result.outputs["io_slaveId_bits"] != prev_sid
        env.check_outputs(
            "M-REUSE-ROUNDS",
            id_result,
            {"io_slaveId_valid": 1, "io_slaveId_bits": sid},
        )
        env.check_outputs(
            "M-REUSE-NO-LEAK",
            id_result,
            {"io_slaveId_valid": 1, "io_slaveId_bits": sid},
        )
        _, resp_result = await env.send_response(resp.data, resp.nderr, resp.error)
        wake_fields = {
            "io_ncWakeup_valid": req.nc,
            "io_mmioWakeup_valid": req.mmio,
        }
        if req.is_nc:
            wake_fields["io_ncWakeup_bits_flag"] = req.lqIdx_flag
            wake_fields["io_ncWakeup_bits_value"] = req.lqIdx_value
        else:
            wake_fields["io_mmioWakeup_bits_flag"] = req.lqIdx_flag
            wake_fields["io_mmioWakeup_bits_value"] = req.lqIdx_value
        env.check_outputs("M-REUSE-ROUNDS", resp_result, wake_fields)
        out = await env.wait_out_valid(max_cycles=4)
        env.check_outputs(
            "M-REUSE-ROUNDS",
            out,
            {
                "io_ncOut_valid": req.nc,
                "io_mmioOut_valid": req.mmio,
                "io_mmioSelect": req.mmio,
                **_expected_out_payload(req, resp),
            },
        )
        data_field = (
            "io_ncOut_bits_data" if req.is_nc else "io_mmioRawData_lqData"
        )
        assert out.outputs[data_field] == resp.data
        if prev_resp is not None:
            assert out.outputs[data_field] != prev_resp.data
        env.check_outputs(
            "M-REUSE-NO-LEAK", out, _expected_out_payload(req, resp)
        )
        fire = await env.consume(ready_hold_cycles=0, max_cycles=4)
        report = fire["release"]
        expected_report = {
            **expected_exception(req, resp),
            "io_allocated": 0,
            "io_slaveId_valid": 0,
            "io_ncWakeup_valid": 0,
            "io_mmioWakeup_valid": 0,
            "io_ncOut_valid": 0,
            "io_mmioOut_valid": 0,
        }
        env.check_outputs("M-REUSE-ROUNDS", report, expected_report)
        env.check_outputs(
            "M-REUSE-NO-LEAK", report, expected_exception(req, resp)
        )
        assert report.outputs["io_exception_bits_uop_exceptionVec_5"] == resp.nderr
        assert report.outputs["io_exception_bits_uop_exceptionVec_19"] == resp.error
        prev_req = req
        prev_resp = resp
        prev_sid = sid
        if idx < len(rounds) - 1:
            assert sent.outputs["io_exception_valid"] == 0
    report, withdrew = await env.wait_exception(max_cycles=4)
    assert report.outputs["io_exception_valid"] == 1
    assert withdrew.outputs["io_exception_valid"] == 0
    finished = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-REUSE-IDLE-QUIET")
async def test_reuse_idle_quiet(env):
    """FC-REUSE / CK-REUSE (M-REUSE-IDLE-QUIET, M-REUSE-UNRELATED-READY).

    Stimulus: after a transaction completes and releases, the entry is idle;
    for several cycles drive disabled inputs io_req_valid=0,
    io_uncache_idResp_valid=0, io_uncache_resp_valid=0, redirect.valid=0 while
    toggling unrelated ready inputs (io_uncache_req_ready, io_ncOut_ready,
    io_mmioOut_ready); other inputs keep legal defaults.

    Expected (independent oracle: design spec #FC-REUSE idle no-side-effect
    semantics, inferred): on idle cycles io_allocated=0 and
    uncache.req.valid, slaveId.valid, wakeup, Out and exception.valid remain 0;
    unrelated ready changes do not alter occupancy/state or create completions.

    Completion: check control valid outputs are 0 on each consecutive idle cycle
    with no new completion, then optionally send a new request to confirm the
    state machine still starts normally.
    """
    old_req = _req(
        robIdx_flag=1,
        robIdx_value=0x2F,
        robIdx_isFormer=1,
        lqIdx_flag=1,
        lqIdx_value=0x37,
        paddr=0x000000000240,
        mask=0xA5C3,
        exception_bits=(23, 13),
    )
    old_resp = Response(data=0xDEADBEEF01234567, nderr=1, error=1)
    old = await _run_full_transaction(env, old_req, old_resp, sid=0x9)
    assert old["fire"]["release"].outputs["io_allocated"] == 0

    env.set_redirect(
        valid=0,
        level=0,
        robIdx_flag=0,
        robIdx_value=0,
        robIdx_isFormer=0,
    )
    ready_patterns = (
        (1, 0, 0),
        (0, 1, 0),
        (1, 1, 0),
        (0, 0, 1),
        (1, 0, 1),
        (1, 1, 1),
        (0, 0, 0),
    )
    for req_ready, nc_ready, mmio_ready in ready_patterns:
        env.set_ready(
            uncache_req=req_ready, nc_out=nc_ready, mmio_out=mmio_ready
        )
        snap = await env.cycle()
        assert snap.inputs["io_req_valid"] == 0
        assert snap.inputs["io_uncache_idResp_valid"] == 0
        assert snap.inputs["io_uncache_resp_valid"] == 0
        assert snap.inputs["io_redirect_valid"] == 0
        assert snap.inputs["io_uncache_req_ready"] == req_ready
        assert snap.inputs["io_ncOut_ready"] == nc_ready
        assert snap.inputs["io_mmioOut_ready"] == mmio_ready
        env.check_outputs("M-REUSE-IDLE-QUIET", snap, _IDLE_CONTROL_OUTPUTS)
        env.check_outputs(
            "M-REUSE-UNRELATED-READY", snap, _IDLE_CONTROL_OUTPUTS
        )

    new_req = _mmio_req(
        robIdx_flag=0,
        robIdx_value=0x30,
        robIdx_isFormer=0,
        lqIdx_flag=0,
        lqIdx_value=0x28,
        paddr=0x0000ABCDE020,
        mask=0xA5C3,
        exception_bits=(21, 7),
    )
    new_resp = Response(data=0x0102030405060708, nderr=0, error=1)
    new = await _run_full_transaction(env, new_req, new_resp, sid=0x4)
    assert new["save"].outputs["io_allocated"] == 1
    assert new["fire"]["release"].outputs["io_allocated"] == 0
    assert all(new["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-REUSE-AFTER-RESET")
async def test_reuse_after_reset(env):
    """FC-REUSE / CK-REUSE (M-REUSE-AFTER-RESET).

    Stimulus: complete one transaction carrying non-zero error and sid, assert
    asynchronous reset across at least one clock edge, then after release
    immediately send a legal new request of a different type to completion.

    Expected (independent oracle: design spec #FC-REUSE/FC-RESET, inferred): the
    new request does not inherit old sid/error/data/cancellation state;
    allocated/slaveId.valid and other controls rebuild from reset values, and
    the new transaction result matches an independent history.

    Completion: after reset release check the new request completes within a
    bounded window and its data/error/sid show no stale value leakage.
    """
    old_req = _req(
        robIdx_flag=1,
        robIdx_value=0x5A,
        robIdx_isFormer=1,
        lqIdx_flag=1,
        lqIdx_value=0x44,
        vaddr=0x100000000011,
        fullva=0x1111111122222222,
        paddr=0x0000000001F0,
        gpaddr=0x3333333344444444,
        mask=0xA5C3,
        memBackTypeMM=1,
        isHyper=1,
        isForVSnonLeafPTE=1,
        exception_bits=(23, 13, 7, 3),
    )
    old_resp = Response(data=0xCAFEBABE12345678, nderr=1, error=1)
    old = await _run_full_transaction(env, old_req, old_resp, sid=0xA)
    assert old["id_result"].outputs["io_slaveId_valid"] == 1
    assert old["id_result"].outputs["io_slaveId_bits"] == 0xA
    assert old["out"].outputs["io_ncOut_valid"] == 1
    assert old["out"].outputs["io_ncOut_bits_data"] == old_resp.data
    assert old["exception"].outputs["io_exception_bits_uop_exceptionVec_5"] == 1
    assert old["exception"].outputs["io_exception_bits_uop_exceptionVec_19"] == 1

    cleared_reset = {
        **_IDLE_CONTROL_OUTPUTS,
        "io_ncOut_bits_uop_exceptionVec_5": 0,
        "io_ncOut_bits_uop_exceptionVec_19": 0,
        "io_mmioOut_bits_uop_exceptionVec_5": 0,
        "io_mmioOut_bits_uop_exceptionVec_19": 0,
    }
    immediate = await env.assert_reset_immediate(cycles=0)
    assert immediate.reset == 1
    env.check_outputs("M-REUSE-AFTER-RESET", immediate, cleared_reset)
    edge_in_reset = await env.cycle()
    env.check_outputs("M-REUSE-AFTER-RESET", edge_in_reset, cleared_reset)
    released = await env.release_reset(cycles=1)
    assert released.reset == 0
    env.check_outputs("M-REUSE-AFTER-RESET", released, cleared_reset)

    new_req = _mmio_req(
        robIdx_flag=0,
        robIdx_value=0x3C,
        robIdx_isFormer=0,
        lqIdx_flag=0,
        lqIdx_value=0x2B,
        vaddr=0x200000000022,
        fullva=0x5555555566666666,
        paddr=0x0000ABCDE018,
        gpaddr=0x7777777788888888,
        mask=0x5A3C,
        memBackTypeMM=1,
        isHyper=0,
        isForVSnonLeafPTE=0,
        exception_bits=(21, 7, 4),
    )
    new_resp = Response(data=0x0F0E0D0C0B0A0908, nderr=1, error=0)
    new = await _run_full_transaction(env, new_req, new_resp, sid=0x3)
    assert new["id_result"].outputs["io_slaveId_valid"] == 1
    assert new["id_result"].outputs["io_slaveId_bits"] == 0x3
    assert new["id_result"].outputs["io_slaveId_bits"] != old["id_result"].outputs["io_slaveId_bits"]
    assert new["out"].outputs["io_mmioOut_valid"] == 1
    assert new["out"].outputs["io_ncOut_valid"] == 0
    assert new["out"].outputs["io_mmioRawData_lqData"] == new_resp.data
    assert new["out"].outputs["io_mmioRawData_lqData"] != old["out"].outputs["io_ncOut_bits_data"]
    env.check_outputs(
        "M-REUSE-AFTER-RESET",
        new["save"],
        {
            "io_allocated": 1,
            "io_slaveId_valid": 0,
            "io_mmioSelect": 0,
            "io_ncWakeup_valid": 0,
            "io_mmioWakeup_valid": 0,
            "io_ncOut_valid": 0,
            "io_mmioOut_valid": 0,
            "io_exception_valid": 0,
        },
    )
    env.check_outputs(
        "M-REUSE-AFTER-RESET",
        new["bus"]["valid"],
        {"io_uncache_req_valid": 1, **expected_bus_payload(new_req)},
    )
    env.check_outputs(
        "M-REUSE-AFTER-RESET",
        new["id_result"],
        {"io_slaveId_valid": 1, "io_slaveId_bits": 0x3},
    )
    env.check_outputs(
        "M-REUSE-AFTER-RESET",
        new["out"],
        {
            "io_mmioOut_valid": 1,
            "io_ncOut_valid": 0,
            "io_mmioSelect": 1,
            **_expected_out_payload(new_req, new_resp),
        },
    )
    env.check_outputs(
        "M-REUSE-AFTER-RESET",
        new["exception"],
        expected_exception(new_req, new_resp),
    )
    env.check_outputs(
        "M-REUSE-AFTER-RESET",
        new["fire"]["release"],
        {
            "io_allocated": 0,
            "io_slaveId_valid": 0,
            "io_exception_valid": 1,
        },
    )
    assert all(new["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


# ---------------------------------------------------------------------------
# Redirect-hit cancel coverage tests (FC-FLUSH / FC-REQ / FC-RESP / FC-WAKE /
# FC-OUT / FC-ALLOC / FC-REUSE)
#
# Each cancel scenario below constructs a redirect whose ROB pointer equals the
# saved request's pointer (flag/value/isFormer) with redirect.level=1.  This
# selects the level-gated same-entry term of the inferred needFlush predicate
# in ut_project/docs/spec/design/UncacheEntry.md#FC-FLUSH (source
# UncacheEntry/LoadQueueUncache.scala#L88-L95).  No expected value is read back
# from DUT internal state; every expectation is derived from the saved
# request/response history and the design-spec state/output rules.
# ---------------------------------------------------------------------------


def _redirect_hit(req):
    return Redirect(
        valid=1,
        level=1,
        robIdx_flag=req.robIdx_flag,
        robIdx_value=req.robIdx_value,
        robIdx_isFormer=req.robIdx_isFormer,
    )


def _redirect_clear():
    return Redirect(
        valid=0,
        level=0,
        robIdx_flag=0,
        robIdx_value=0,
        robIdx_isFormer=0,
    )


async def _save_and_wait_bus(env, req):
    if req.is_mmio:
        _set_pending_to_request(env, req)
    await env.send_request_phases(req)
    return await env.wait_bus_request(max_cycles=6)


async def _save_to_s_resp(env, req, *, sid=0):
    if req.is_mmio:
        _set_pending_to_request(env, req)
    await env.send_request_phases(req)
    await env.handshake_bus_request(max_cycles=6)
    await env.send_id_response(mid=0, sid=sid)


async def _save_to_s_wakeup(env, req, resp, *, sid=0):
    if req.is_mmio:
        _set_pending_to_request(env, req)
    await env.send_request_phases(req)
    await env.handshake_bus_request(max_cycles=6)
    await env.send_id_response(mid=0, sid=sid)
    return await env.send_response(resp.data, resp.nderr, resp.error)


async def _check_reuse_after_cancel(env, req, resp, *, sid):
    if req.is_mmio:
        _set_pending_to_request(env, req)
    result = await env.run_transaction(req, resp, sid=sid)
    env.check_outputs(
        "M-REUSE-AFTER-CANCEL",
        result["save"],
        {
            "io_allocated": 1,
            "io_slaveId_valid": 0,
            "io_ncWakeup_valid": 0,
            "io_mmioWakeup_valid": 0,
            "io_ncOut_valid": 0,
            "io_mmioOut_valid": 0,
            "io_exception_valid": 0,
        },
    )
    env.check_outputs(
        "M-REUSE-AFTER-CANCEL",
        result["id_result"],
        {"io_slaveId_valid": 1, "io_slaveId_bits": sid},
    )
    env.check_outputs(
        "M-REUSE-AFTER-CANCEL",
        result["out"],
        {
            "io_ncOut_valid": req.nc,
            "io_mmioOut_valid": req.mmio,
            **_expected_out_payload(req, resp),
        },
    )
    env.check_outputs(
        "M-REUSE-AFTER-CANCEL",
        result["exception"],
        expected_exception(req, resp),
    )
    env.check_outputs(
        "M-REUSE-AFTER-CANCEL",
        result["fire"]["release"],
        {
            "io_allocated": 0,
            "io_slaveId_valid": 0,
            "io_exception_valid": 1,
        },
    )
    assert all(result["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)
    return result


@pytest.mark.scenario("S-ALLOC-FLUSH-REQ")
@pytest.mark.scenario("S-FLUSH-HIT-CANCEL")
async def test_alloc_flush_req(env):
    """FC-ALLOC / FC-FLUSH (M-ALLOC-FLUSH-REQ, M-ALLOC-FLUSH-CLEAR,
    M-FLUSH-HIT-CANCEL).

    Stimulus: an MMIO request is saved while io_rob_pendingPtr holds an older
    pointer so the entry stays in s_idle; on a later edge drive a new NC
    request (io_req_valid=1) together with a redirect whose ROB pointer equals
    the old saved request and level=1.

    Expected (independent oracle: design spec #FC-ALLOC/#FC-FLUSH, inferred):
    flush outranks the same-cycle req write: the new request is not loaded and
    the next cycle has io_allocated=0, io_slaveId_valid=0 and all control valid
    outputs 0; the old transaction produces no completion and the new request
    never appears on the bus.

    Completion: check idle control outputs on the following two edges and
    finish within the bounded window with no residual output.
    """
    old_req = _mmio_req(
        robIdx_flag=0,
        robIdx_value=0x20,
        robIdx_isFormer=0,
        lqIdx_flag=1,
        lqIdx_value=0x41,
        vaddr=0x000000000130,
        paddr=0x000000000128,
        mask=0xA5C3,
        exception_bits=(23, 13),
    )
    new_req = _req(
        robIdx_flag=1,
        robIdx_value=0x55,
        robIdx_isFormer=1,
        lqIdx_flag=0,
        lqIdx_value=0x22,
        vaddr=0x000000000231,
        paddr=0x000000000228,
        mask=0x5A3C,
        exception_bits=(21, 7),
    )
    env.set_inputs(
        io_rob_pendingPtr_flag=old_req.robIdx_flag,
        io_rob_pendingPtr_value=0x10,
        io_rob_pendingPtr_isFormer=old_req.robIdx_isFormer,
    )
    await env.send_request_phases(old_req)
    waiting = await env.cycle()
    assert waiting.outputs["io_allocated"] == 1
    assert waiting.outputs["io_uncache_req_valid"] == 0

    env.set_redirect(_redirect_hit(old_req))
    drive = await env.drive_request_once(new_req, track_coverage=False)
    assert drive.inputs["io_redirect_valid"] == 1
    assert drive.inputs["io_req_valid"] == 1
    assert drive.outputs["io_allocated"] == 1
    assert drive.outputs["io_uncache_req_valid"] == 0
    env.set_redirect(_redirect_clear())

    after = await env.cycle()
    env.check_outputs("M-ALLOC-FLUSH-REQ", after, _IDLE_CONTROL_OUTPUTS)
    env.check_outputs("M-ALLOC-FLUSH-CLEAR", after, _IDLE_CONTROL_OUTPUTS)
    env.check_outputs("M-FLUSH-HIT-CANCEL", after, _IDLE_CONTROL_OUTPUTS)
    idle_next = await env.cycle()
    env.check_outputs("M-ALLOC-FLUSH-REQ", idle_next, _IDLE_CONTROL_OUTPUTS)
    env.check_outputs("M-ALLOC-FLUSH-CLEAR", idle_next, _IDLE_CONTROL_OUTPUTS)
    finished = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-REQ-CANCEL")
@pytest.mark.scenario("S-FLUSH-HIT-CANCEL")
@pytest.mark.scenario("S-REUSE-AFTER-CANCEL")
async def test_req_cancel(env):
    """FC-REQ / FC-FLUSH / FC-REUSE (M-REQ-CANCEL-VALID, M-REQ-CANCEL-STATE,
    M-FLUSH-HIT-REQ-VALID, M-FLUSH-HIT-CANCEL, M-REUSE-AFTER-CANCEL).

    Stimulus: two legal requests (NC with bus ready=0 and MMIO with bus
    ready=1) reach s_req with redirect.valid=0; on the s_req cycle drive a
    redirect with the same ROB pointer and level=1. After the cancel a new
    request completes from an independent history.

    Expected (independent oracle: design spec #FC-REQ/#FC-FLUSH/#FC-REUSE,
    inferred): in s_req needFlush combinationally withdraws uncache.req.valid
    even when ready=1, so no handshake occurs; one cycle later the entry is
    idle (allocated=0, slaveId.valid=0, uncache.req.valid=0, wakeup/Out/
    exception=0); the later transaction completes without inheriting state.

    Completion: check valid withdrawal on the cancel edge, idle outputs on the
    next edge, then complete and compare the reuse transaction.
    """
    cases = (
        (
            _req(
                robIdx_flag=0,
                robIdx_value=0x24,
                robIdx_isFormer=0,
                lqIdx_flag=1,
                lqIdx_value=0x45,
                paddr=0x000000000128,
                mask=0xA5C3,
                exception_bits=(23,),
            ),
            0,
            _mmio_req(
                robIdx_flag=1,
                robIdx_value=0x2A,
                robIdx_isFormer=1,
                lqIdx_flag=0,
                lqIdx_value=0x46,
                paddr=0x000000000238,
                mask=0x5A3C,
                exception_bits=(21, 7),
            ),
            Response(data=0x0102030405060708, nderr=1, error=0),
            0x6,
        ),
        (
            _mmio_req(
                robIdx_flag=1,
                robIdx_value=0x25,
                robIdx_isFormer=1,
                lqIdx_flag=0,
                lqIdx_value=0x47,
                paddr=0x000000000138,
                mask=0xA5C3,
                exception_bits=(13,),
            ),
            1,
            _req(
                robIdx_flag=0,
                robIdx_value=0x2B,
                robIdx_isFormer=0,
                lqIdx_flag=1,
                lqIdx_value=0x48,
                paddr=0x000000000248,
                mask=0x5A3C,
                exception_bits=(15, 6),
            ),
            Response(data=0x1112131415161718, nderr=0, error=1),
            0x9,
        ),
    )
    for req, ready_value, next_req, next_resp, next_sid in cases:
        bus_valid = await _save_and_wait_bus(env, req)
        assert bus_valid.outputs["io_uncache_req_valid"] == 1
        assert bus_valid.inputs["io_uncache_req_ready"] == 0
        assert bus_valid.inputs["io_redirect_valid"] == 0
        env.set_ready(uncache_req=ready_value)
        env.set_redirect(_redirect_hit(req))
        cancel_edge = await env.cycle()
        assert cancel_edge.inputs["io_redirect_valid"] == 1
        assert cancel_edge.inputs["io_uncache_req_ready"] == ready_value
        assert cancel_edge.outputs["io_allocated"] == 1
        env.check_outputs(
            "M-REQ-CANCEL-VALID", cancel_edge, {"io_uncache_req_valid": 0}
        )
        env.check_outputs(
            "M-FLUSH-HIT-REQ-VALID", cancel_edge, {"io_uncache_req_valid": 0}
        )
        env.set_ready(uncache_req=0)
        env.set_redirect(_redirect_clear())
        after = await env.cycle()
        env.check_outputs("M-REQ-CANCEL-STATE", after, _IDLE_CONTROL_OUTPUTS)
        env.check_outputs("M-FLUSH-HIT-CANCEL", after, _IDLE_CONTROL_OUTPUTS)
        await _check_reuse_after_cancel(env, next_req, next_resp, sid=next_sid)


@pytest.mark.scenario("S-RESP-CANCEL")
@pytest.mark.scenario("S-FLUSH-HIT-CANCEL")
@pytest.mark.scenario("S-REUSE-AFTER-CANCEL")
async def test_resp_cancel(env):
    """FC-RESP / FC-FLUSH / FC-REUSE (M-RESP-CANCEL-STATE, M-RESP-CANCEL-REG,
    M-RESP-CANCEL-DATA, M-FLUSH-HIT-REG, M-FLUSH-HIT-CANCEL,
    M-REUSE-AFTER-CANCEL).

    Stimulus: an NC transaction in s_resp receives a redirect hit (same pointer,
    level=1) on the same edge as a response; then an MMIO transaction in
    s_resp receives the redirect hit while resp_valid=0 (registering
    needFlushReg), the redirect is deasserted for one wait edge, and the
    response arrives afterwards. A fresh transaction completes after each
    cancel.

    Expected (independent oracle: design spec #FC-RESP/#FC-FLUSH, inferred):
    both paths flush to s_idle on the response edge instead of entering
    s_wakeup, clearing allocated/slaveId.valid and producing no wakeup/Out/
    exception completion output; the sticky path keeps occupied until the
    response arrives and does not release earlier.

    Completion: check no-completion control state one cycle after the cancel
    response and verify the later transaction matches its independent history.
    """
    cleared = {**_IDLE_CONTROL_OUTPUTS}

    req1 = _req(
        robIdx_flag=0,
        robIdx_value=0x2C,
        robIdx_isFormer=0,
        lqIdx_flag=1,
        lqIdx_value=0x49,
        paddr=0x000000000148,
        mask=0xA5C3,
        exception_bits=(23, 13),
    )
    resp1 = Response(data=0x0102030405060708, nderr=1, error=0)
    await _save_to_s_resp(env, req1, sid=0x3)
    assert env.current.outputs["io_allocated"] == 1
    assert env.current.outputs["io_ncWakeup_valid"] == 0
    env.set_redirect(_redirect_hit(req1))
    setup1, result1 = await env.send_response(resp1.data, resp1.nderr, resp1.error)
    assert setup1.inputs["io_uncache_resp_valid"] == 1
    assert setup1.inputs["io_redirect_valid"] == 1
    env.set_redirect(_redirect_clear())
    env.check_outputs("M-RESP-CANCEL-STATE", result1, cleared)
    env.check_outputs("M-RESP-CANCEL-DATA", result1, cleared)
    env.check_outputs("M-FLUSH-HIT-CANCEL", result1, cleared)
    extra1 = await env.cycle()
    env.check_outputs("M-RESP-CANCEL-STATE", extra1, cleared)
    assert all(extra1.outputs[name] == 0 for name in IDLE_OUTPUTS)

    next_req1 = _req(
        robIdx_flag=1,
        robIdx_value=0x2D,
        robIdx_isFormer=1,
        lqIdx_flag=0,
        lqIdx_value=0x4A,
        paddr=0x000000000158,
        mask=0x5A3C,
        exception_bits=(21,),
    )
    next_resp1 = Response(data=0x1112131415161718, nderr=0, error=1)
    await _check_reuse_after_cancel(env, next_req1, next_resp1, sid=0x5)

    req2 = _mmio_req(
        robIdx_flag=1,
        robIdx_value=0x33,
        robIdx_isFormer=1,
        lqIdx_flag=1,
        lqIdx_value=0x51,
        paddr=0x000000000338,
        mask=0xA5C3,
        exception_bits=(21, 7),
    )
    resp2 = Response(data=0x0A0B0C0D0E0F1011, nderr=1, error=0)
    await _save_to_s_resp(env, req2, sid=0x7)
    assert env.current.outputs["io_allocated"] == 1
    assert env.current.outputs["io_slaveId_valid"] == 1
    env.set_redirect(_redirect_hit(req2))
    registered = await env.cycle()
    assert registered.inputs["io_redirect_valid"] == 1
    assert registered.inputs["io_uncache_resp_valid"] == 0
    assert registered.outputs["io_allocated"] == 1
    assert registered.outputs["io_mmioWakeup_valid"] == 0
    assert registered.outputs["io_ncWakeup_valid"] == 0
    env.set_redirect(_redirect_clear())
    sticky_wait = await env.cycle()
    assert sticky_wait.inputs["io_redirect_valid"] == 0
    assert sticky_wait.outputs["io_allocated"] == 1
    assert sticky_wait.outputs["io_mmioOut_valid"] == 0
    assert sticky_wait.outputs["io_exception_valid"] == 0
    setup2, result2 = await env.send_response(resp2.data, resp2.nderr, resp2.error)
    assert setup2.inputs["io_uncache_resp_valid"] == 1
    env.check_outputs("M-RESP-CANCEL-REG", result2, cleared)
    env.check_outputs("M-RESP-CANCEL-DATA", result2, cleared)
    env.check_outputs("M-FLUSH-HIT-REG", result2, cleared)
    env.check_outputs("M-FLUSH-HIT-CANCEL", result2, cleared)
    extra2 = await env.cycle()
    env.check_outputs("M-RESP-CANCEL-REG", extra2, cleared)
    env.check_outputs("M-RESP-CANCEL-DATA", extra2, cleared)
    assert all(extra2.outputs[name] == 0 for name in IDLE_OUTPUTS)

    next_req2 = _req(
        robIdx_flag=0,
        robIdx_value=0x34,
        robIdx_isFormer=0,
        lqIdx_flag=1,
        lqIdx_value=0x52,
        paddr=0x000000000348,
        mask=0x5A3C,
        exception_bits=(15, 4),
    )
    next_resp2 = Response(data=0xCAFEBABE12345678, nderr=1, error=1)
    await _check_reuse_after_cancel(env, next_req2, next_resp2, sid=0xA)


@pytest.mark.scenario("S-WAKE-CANCEL")
@pytest.mark.scenario("S-FLUSH-HIT-CANCEL")
async def test_wake_cancel(env):
    """FC-WAKE / FC-FLUSH (M-WAKE-CANCEL, M-FLUSH-HIT-WAKE-VISIBLE,
    M-FLUSH-HIT-CANCEL).

    Stimulus: NC and MMIO requests complete the request handshake and receive
    a legal response; on the s_wakeup cycle drive a redirect with the same ROB
    pointer and level=1.

    Expected (independent oracle: design spec #FC-WAKE/#FC-FLUSH, inferred):
    wakeup valid is gated only by ~needFlushReg, so the same-cycle needFlush
    does not mask the matching type's wakeup and lqIdx; the next edge flushes
    to s_idle with allocated=0 and no Out/exception completion.

    Completion: check wakeup valid/type/lqIdx on the s_wakeup cancel edge,
    check idle control outputs on the following edge, and finish bounded.
    """
    cases = (
        (
            _req(
                robIdx_flag=0,
                robIdx_value=0x27,
                robIdx_isFormer=0,
                lqIdx_flag=1,
                lqIdx_value=0x4C,
                paddr=0x000000000150,
                mask=0xA5C3,
                exception_bits=(23, 13),
            ),
            Response(data=0x0011223344556677, nderr=0, error=1),
            0x4,
        ),
        (
            _mmio_req(
                robIdx_flag=1,
                robIdx_value=0x28,
                robIdx_isFormer=1,
                lqIdx_flag=0,
                lqIdx_value=0x4D,
                paddr=0x000000000258,
                mask=0x5A3C,
                exception_bits=(21, 7),
            ),
            Response(data=0x8899AABBCCDDEEFF, nderr=1, error=0),
            0x8,
        ),
    )
    for req, resp, sid in cases:
        if req.is_mmio:
            _set_pending_to_request(env, req)
        await env.send_request_phases(req)
        await env.handshake_bus_request(max_cycles=6)
        await env.send_id_response(mid=0, sid=sid)
        setup, result = await env.send_response(
            resp.data, resp.nderr, resp.error, redirect_after_setup=_redirect_hit(req)
        )
        assert setup.inputs["io_uncache_resp_valid"] == 1
        assert setup.outputs["io_allocated"] == 1
        assert result.inputs["io_redirect_valid"] == 1
        if req.is_nc:
            wake_fields = {
                "io_ncWakeup_valid": 1,
                "io_mmioWakeup_valid": 0,
                "io_ncWakeup_bits_flag": req.lqIdx_flag,
                "io_ncWakeup_bits_value": req.lqIdx_value,
            }
        else:
            wake_fields = {
                "io_ncWakeup_valid": 0,
                "io_mmioWakeup_valid": 1,
                "io_mmioWakeup_bits_flag": req.lqIdx_flag,
                "io_mmioWakeup_bits_value": req.lqIdx_value,
            }
        env.check_outputs("M-WAKE-CANCEL", result, wake_fields)
        env.check_outputs(
            "M-FLUSH-HIT-WAKE-VISIBLE",
            result,
            {"io_ncWakeup_valid": req.nc, "io_mmioWakeup_valid": req.mmio},
        )
        env.set_redirect(_redirect_clear())
        after = await env.cycle()
        env.check_outputs("M-WAKE-CANCEL", after, _IDLE_CONTROL_OUTPUTS)
        env.check_outputs("M-FLUSH-HIT-CANCEL", after, _IDLE_CONTROL_OUTPUTS)
        extra = await env.cycle()
        assert all(extra.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-OUT-CANCEL")
@pytest.mark.scenario("S-FLUSH-HIT-CANCEL")
async def test_out_cancel(env):
    """FC-OUT / FC-FLUSH (M-OUT-CANCEL-VISIBLE, M-OUT-CANCEL-FIRE,
    M-OUT-CANCEL-NOFIRE, M-FLUSH-HIT-WAIT, M-FLUSH-HIT-CANCEL).

    Stimulus: NC with consumer ready=0 and MMIO with consumer ready=1 reach
    s_wait normally; on the s_wait cycle drive a redirect hit (same pointer,
    level=1).

    Expected (independent oracle: design spec #FC-OUT/#FC-FLUSH, inferred):
    needFlush does not mask the same-cycle Out valid/payload; with ready=0 the
    next cycle is idle with no exception, while ready=1 forms writeback
    together with flush and reports the one-cycle exception with original
    request metadata and response error bits on the next edge.

    Completion: check same-cycle Out valid/payload, next-cycle idle or exception
    per ready value, the exception withdrawal, and bounded finish.
    """
    cases = (
        (
            _req(
                robIdx_flag=1,
                robIdx_value=0x36,
                robIdx_isFormer=0,
                lqIdx_flag=0,
                lqIdx_value=0x53,
                paddr=0x000000000168,
                mask=0xA5C3,
                exception_bits=(23, 6),
            ),
            Response(data=0x1020304050607080, nderr=1, error=0),
            0x5,
            0,
        ),
        (
            _mmio_req(
                robIdx_flag=0,
                robIdx_value=0x37,
                robIdx_isFormer=1,
                lqIdx_flag=1,
                lqIdx_value=0x54,
                paddr=0x000000000270,
                mask=0x5A3C,
                exception_bits=(21, 15, 7),
            ),
            Response(data=0x90A0B0C0D0E0F000, nderr=0, error=1),
            0xB,
            1,
        ),
    )
    for req, resp, sid, ready_value in cases:
        if req.is_mmio:
            _set_pending_to_request(env, req)
        await env.send_request_phases(req)
        await env.handshake_bus_request(max_cycles=6)
        await env.send_id_response(mid=0, sid=sid)
        setup, wake = await env.send_response(resp.data, resp.nderr, resp.error)
        wake_field = "io_ncWakeup_valid" if req.is_nc else "io_mmioWakeup_valid"
        assert wake.outputs[wake_field] == 1
        env.set_redirect(_redirect_hit(req))
        if req.is_nc:
            env.set_ready(nc_out=ready_value)
        else:
            env.set_ready(mmio_out=ready_value)
        cancel_edge = await env.cycle()
        assert cancel_edge.inputs["io_redirect_valid"] == 1
        assert cancel_edge.outputs["io_ncOut_valid"] == req.nc
        assert cancel_edge.outputs["io_mmioOut_valid"] == req.mmio
        payload = _expected_out_payload(req, resp)
        env.check_outputs(
            "M-OUT-CANCEL-VISIBLE",
            cancel_edge,
            {
                "io_ncOut_valid": req.nc,
                "io_mmioOut_valid": req.mmio,
                **payload,
            },
        )
        env.check_outputs(
            "M-FLUSH-HIT-WAIT",
            cancel_edge,
            {"io_ncOut_valid": req.nc, "io_mmioOut_valid": req.mmio},
        )
        env.set_redirect(_redirect_clear())
        env.set_ready(nc_out=0, mmio_out=0)
        next_snap = await env.cycle()
        if ready_value == 1:
            env.check_outputs(
                "M-OUT-CANCEL-FIRE",
                next_snap,
                {
                    **expected_exception(req, resp),
                    "io_allocated": 0,
                    "io_slaveId_valid": 0,
                    "io_ncOut_valid": 0,
                    "io_mmioOut_valid": 0,
                },
            )
            env.check_outputs(
                "M-FLUSH-HIT-WAIT",
                next_snap,
                {"io_exception_valid": 1, "io_allocated": 0},
            )
            withdrew = await env.cycle()
            env.check_outputs(
                "M-OUT-CANCEL-FIRE", withdrew, {"io_exception_valid": 0}
            )
            env.check_outputs("M-FLUSH-HIT-CANCEL", withdrew, _IDLE_CONTROL_OUTPUTS)
            assert all(withdrew.outputs[name] == 0 for name in IDLE_OUTPUTS)
        else:
            env.check_outputs("M-OUT-CANCEL-NOFIRE", next_snap, _IDLE_CONTROL_OUTPUTS)
            env.check_outputs(
                "M-FLUSH-HIT-WAIT",
                next_snap,
                {"io_exception_valid": 0, "io_allocated": 0},
            )
            env.check_outputs("M-FLUSH-HIT-CANCEL", next_snap, _IDLE_CONTROL_OUTPUTS)
            extra = await env.cycle()
            env.check_outputs("M-OUT-CANCEL-NOFIRE", extra, _IDLE_CONTROL_OUTPUTS)
            env.check_outputs("M-FLUSH-HIT-CANCEL", extra, _IDLE_CONTROL_OUTPUTS)
            assert all(extra.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-FLUSH-MISS-OLDER")
async def test_flush_miss_older(env):
    """FC-FLUSH (M-FLUSH-MISS-OLDER).

    Stimulus: two active NC transactions in s_req with bus ready=0 receive a
    redirect that does not match the inferred needFlush predicate: (a) same
    flag and req.value < redirect.value (saved request older than redirect)
    with level=1; (b) identical pointer/isFormer with level=0.

    Expected (independent oracle: design spec #FC-FLUSH inferred predicate):
    needFlush stays 0, so uncache.req.valid, payload and allocated remain
    unchanged while redirect is valid; after redirect is withdrawn the
    transaction completes normally from its independent history.

    Completion: compare valid/payload/allocated on the non-hit redirect cycles,
    then complete each transaction and compare the final Out and exception.
    """
    cases = (
        (
            _req(
                robIdx_flag=0,
                robIdx_value=0x20,
                robIdx_isFormer=0,
                lqIdx_flag=0,
                lqIdx_value=0x31,
                paddr=0x000000000160,
                mask=0xA5C3,
                exception_bits=(23, 13),
            ),
            Redirect(
                valid=1,
                level=1,
                robIdx_flag=0,
                robIdx_value=0x24,
                robIdx_isFormer=0,
            ),
            Response(data=0x0123456789ABCDEF, nderr=1, error=1),
        ),
        (
            _req(
                robIdx_flag=1,
                robIdx_value=0x30,
                robIdx_isFormer=0,
                lqIdx_flag=1,
                lqIdx_value=0x32,
                paddr=0x000000000268,
                mask=0x5A3C,
                exception_bits=(15, 6),
            ),
            Redirect(
                valid=1,
                level=0,
                robIdx_flag=1,
                robIdx_value=0x30,
                robIdx_isFormer=0,
            ),
            Response(data=0x0F0E0D0C0B0A0908, nderr=0, error=1),
        ),
    )
    for req, redirect, resp in cases:
        bus_valid = await _save_and_wait_bus(env, req)
        assert bus_valid.outputs["io_uncache_req_valid"] == 1
        expected = {
            "io_allocated": 1,
            "io_uncache_req_valid": 1,
            **expected_bus_payload(req),
        }
        env.set_redirect(redirect)
        first = await env.cycle()
        assert first.inputs["io_redirect_valid"] == 1
        assert first.inputs["io_redirect_bits_level"] == redirect.level
        env.check_outputs("M-FLUSH-MISS-OLDER", first, expected)
        second = await env.cycle()
        env.check_outputs("M-FLUSH-MISS-OLDER", second, expected)
        env.set_redirect(_redirect_clear())
        tail = await _complete_saved_request(env, resp, sid=0x2)
        env.check_outputs(
            "M-FLUSH-MISS-OLDER", tail["out"], _expected_out_payload(req, resp)
        )
        env.check_outputs(
            "M-FLUSH-MISS-OLDER", tail["exception"], expected_exception(req, resp)
        )
        assert tail["fire"]["release"].outputs["io_allocated"] == 0
        assert all(tail["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_reset_needflush_reg(env):
    """FC-RESET (M-RESET-NEEDFLUSH-REG).

    Stimulus: an NC transaction reaches s_resp; a redirect with the same ROB
    pointer and level=1 is sampled while resp_valid=0 so needFlushReg
    registers; redirect is then released, the DUT is held one edge, and
    asynchronous reset is asserted across a clock edge before release. After
    release a fresh legal NC request is sent to completion without redirect.

    Expected (independent oracle: design spec #FC-RESET/#FC-FLUSH, inferred):
    reset clears req_valid, slaveAccept, state, respAccept and needFlushReg;
    visible control outputs clear immediately; after release the new request
    follows the normal response->wakeup->Out->consume->exception path, which
    would fail if the old registered cancel survived.

    Completion: check immediate/edge-in-reset control outputs; verify the new
    request produces wakeup, Out, exception payload and release within the
    bounded window.
    """
    req = _req(
        robIdx_flag=0,
        robIdx_value=0x3A,
        robIdx_isFormer=0,
        lqIdx_flag=1,
        lqIdx_value=0x5A,
        paddr=0x000000000180,
        mask=0xA5C3,
        exception_bits=(23, 13, 6),
    )
    await _save_to_s_resp(env, req, sid=0x6)
    assert env.current.outputs["io_allocated"] == 1
    assert env.current.outputs["io_slaveId_valid"] == 1
    env.set_redirect(_redirect_hit(req))
    registered = await env.cycle()
    assert registered.inputs["io_redirect_valid"] == 1
    assert registered.inputs["io_uncache_resp_valid"] == 0
    env.set_redirect(_redirect_clear())
    cancel_pending = await env.cycle()
    assert cancel_pending.outputs["io_allocated"] == 1
    assert cancel_pending.outputs["io_uncache_req_valid"] == 0

    immediate = await env.assert_reset_immediate(cycles=0)
    assert immediate.reset == 1
    env.check_outputs("M-RESET-NEEDFLUSH-REG", immediate, _IDLE_CONTROL_OUTPUTS)
    edge_in_reset = await env.cycle()
    env.check_outputs(
        "M-RESET-NEEDFLUSH-REG",
        edge_in_reset,
        {**_IDLE_CONTROL_OUTPUTS, "io_exception_valid": 0},
    )
    released = await env.release_reset(cycles=1)
    assert released.reset == 0
    env.check_outputs("M-RESET-NEEDFLUSH-REG", released, _IDLE_CONTROL_OUTPUTS)

    new_req = _req(
        robIdx_flag=1,
        robIdx_value=0x44,
        robIdx_isFormer=1,
        lqIdx_flag=0,
        lqIdx_value=0x66,
        paddr=0x000000000288,
        mask=0x5A3C,
        exception_bits=(21, 7),
    )
    new_resp = Response(data=0x5566778899AABBCC, nderr=0, error=1)
    result = await _run_full_transaction(env, new_req, new_resp, sid=0x9)
    env.check_outputs(
        "M-RESET-NEEDFLUSH-REG",
        result["wake"],
        {"io_ncWakeup_valid": 1, "io_mmioWakeup_valid": 0},
    )
    env.check_outputs(
        "M-RESET-NEEDFLUSH-REG",
        result["out"],
        {
            "io_ncOut_valid": 1,
            "io_mmioOut_valid": 0,
            **_expected_out_payload(new_req, new_resp),
        },
    )
    env.check_outputs(
        "M-RESET-NEEDFLUSH-REG",
        result["exception"],
        expected_exception(new_req, new_resp),
    )
    env.check_outputs(
        "M-RESET-NEEDFLUSH-REG",
        result["fire"]["release"],
        {"io_allocated": 0, "io_slaveId_valid": 0},
    )
    assert all(result["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)
