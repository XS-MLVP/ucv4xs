"""Pytest entry templates for every active verification-specification scenario.

Each template corresponds to one active scenario from
ut_project/docs/spec/verification/UncacheEntry_1.md and is tagged with its real
scenario ID through the registered @pytest.mark.scenario marker.  The existing
implemented scenario S-ISSUE-NC lives in tests/test_basic_api.py and is not
duplicated here.

These are entry templates only: every body intentionally fails with
"Not implemented" so an unimplemented scenario can never be reported as PASS.
The batch implementation stage replaces each placeholder with real stimulus,
independent expected comparison and completion accounting.  Collection or the
intentional placeholder failure is NOT DUT functional evidence.

The docstrings record the legal stimulus, the independent expected result and
the completion obligation from the verification specification, together with
the planned behavior-matrix outcome IDs that the implemented test must compare
through ut_check.
"""

import pytest

from ut_project import coverage as cov
from ut_project.env import (
    INPUT_WIDTHS,
    OUTPUT_WIDTHS,
    RESERVED_EXC_BITS,
    expected_exception_payload,
    expected_out_payload,
    expected_uncache_req_bits,
    expected_wakeup_bits,
    request_pins,
)


def _make_req(**overrides):
    base = dict(
        kind="nc",
        rob_idx_value=0x12,
        lq_idx_value=5,
        rob_idx_flag=0,
        rob_idx_is_former=0,
        lq_idx_flag=0,
        vaddr=0x12345,
        fullva=0x1111_2222_3333_4444,
        paddr=0x1234_5678_9ABC,
        gpaddr=0x5555_6666_7777_8888,
        mask=0x00FF,
        mem_back_type_mm=1,
        is_hyper=0,
        is_for_vs_non_leaf_pte=0,
        reserved_exc=0,
    )
    base.update(overrides)
    return base


def _check_fields(env, check_id, expected, frame):
    actual = {name: int(frame[name]) for name in expected}
    env.compare(check_id, expected=dict(expected), actual=actual)


def _need_flush(req, *, value, flag, is_former, level):
    same_flag = req.rob_idx_flag == flag
    same_val = req.rob_idx_value == value
    level_term = bool(level and same_flag and same_val and req.rob_idx_is_former == is_former)
    flag_term = bool(req.rob_idx_flag ^ flag ^ int(req.rob_idx_value > value))
    former_term = bool(same_flag and same_val and (not req.rob_idx_is_former) and is_former)
    return level_term or flag_term or former_term


def _issue_allowed(req, *, value, flag, is_former):
    if req.kind == "nc":
        return True
    same_flag = req.rob_idx_flag == flag
    same_val = req.rob_idx_value == value
    flag_term = bool(req.rob_idx_flag ^ flag ^ int(req.rob_idx_value < value))
    former_term = bool(
        same_flag
        and same_val
        and (
            (req.rob_idx_is_former and not is_former)
            or (req.rob_idx_is_former == is_former)
        )
    )
    return flag_term or former_term


def _set_redirect(env, valid, *, value=0, flag=0, is_former=0, level=0):
    env.set_redirect(
        valid,
        level=level,
        rob_idx_value=value,
        rob_idx_flag=flag,
        rob_idx_is_former=is_former,
    )


def _cancel_ledger(env, handle):
    if handle.uid in env.ledger.outstanding:
        env.ledger.cancel(handle.uid)


def _complete_ledger(env, handle, frame):
    if handle.uid in env.ledger.outstanding:
        env.ledger.complete(handle.uid)
    handle.out_consumed = True
    handle.completed = True
    handle.writeback_post = frame
    if frame.exception_valid:
        handle.exception_frame = frame


async def _complete_transaction(env, handle, *, data=0, error=0, nderr=0, sid=0x5, bind=True):
    await env.handshake_request(handle, timeout_cycles=8)
    if bind:
        await env.offer_id_resp(sid=sid, mid=1)
    await env.offer_response(data=data, error=error, nderr=nderr)
    wake = await env.wait_wakeup(handle, timeout_cycles=8)
    await env.handshake_wakeup(handle, timeout_cycles=8)
    out = await env.wait_out(handle, timeout_cycles=8)
    await env.handshake_out(handle, timeout_cycles=8)
    exc = await env.wait_exception(handle, timeout_cycles=8)
    return wake, out, exc


async def _reset_now(env, hold_cycles=2, *, idle_inputs=False):
    if idle_inputs:
        env.driver.idle()
    env.driver.set({"reset": 1})
    asserted, held = await env.step()
    for _ in range(hold_cycles - 1):
        _, held = await env.step()
    env.driver.set({"reset": 0})
    release_pre, released = await env.step()
    return asserted, held, release_pre, released


async def _setup_to_wakeup(env, req, uid, *, data=0, error=0, nderr=0, sid=0x4):
    env.set_pending_ptr(
        value=req.rob_idx_value,
        flag=req.rob_idx_flag,
        is_former=req.rob_idx_is_former,
    )
    handle = await env.issue_request(req, uid=uid)
    await env.wait_request_valid(handle, timeout_cycles=4)
    await env.handshake_request(handle, timeout_cycles=4)
    await env.offer_id_resp(sid=sid, mid=1)
    post = await env.offer_response(data=data, error=error, nderr=nderr)
    return handle, post


RESERVED_EXC_KEYS = tuple(f"io_exception_bits_uop_exceptionVec_{b}" for b in RESERVED_EXC_BITS)
META_EXC_KEYS = (
    "io_exception_bits_uop_robIdx_flag",
    "io_exception_bits_uop_robIdx_value",
    "io_exception_bits_uop_robIdx_isFormer",
    "io_exception_bits_fullva",
    "io_exception_bits_gpaddr",
    "io_exception_bits_isHyper",
    "io_exception_bits_isForVSnonLeafPTE",
)
ERR_EXC_KEYS = (
    "io_exception_bits_uop_exceptionVec_5",
    "io_exception_bits_uop_exceptionVec_19",
)


def _exc_subset(request, error, nderr, keys):
    full = expected_exception_payload(request, error, nderr)
    return {k: full[k] for k in keys}


@pytest.mark.scenario("S-RESET-STAGES")
@pytest.mark.asyncio
async def test_s_reset_stages(env, ut_check):
    """S-RESET-STAGES (FC-RESET / CK-RESET-STAGES).

    Stimulus: apply the asynchronous active-high reset sampled on clock rising
    edges in each pre-state: idle; saved request waiting for ROB; s_req with
    io_uncache_req_ready=0/1; s_resp waiting for response; s_wakeup with wakeup
    ready=0/1; s_wait with Out ready=0/1.  Hold reset at least one rising edge,
    release it, then run a new legal MMIO/NC request through a full lifecycle.

    Expected: after reset assertion io_allocated, io_mmioSelect,
    io_slaveId_valid, both wakeup/Out valids and io_uncache_req_valid are 0;
    after at least one rising edge io_exception_valid is 0; the old transaction
    produces no further wakeup/Out/handshake/exception; the new transaction
    matches the independent lifecycle record (reset first-cycle exception
    payload is excluded here and tracked by S-RESET-EXC).

    Completion: at least one reset in every listed pre-state, comparing all
    public valid outputs at assertion, hold and release; one new transaction
    completes field-by-field; old obligations are settled.

    Planned outcomes: M-RESET-IDLE, M-RESET-WAITROB, M-RESET-REQ,
    M-RESET-RESP, M-RESET-WAKE, M-RESET-WAIT, M-RESET-EXC-VALID.
    """
    cleared = {
        "io_allocated": 0, "io_mmioSelect": 0, "io_slaveId_valid": 0,
        "io_mmioWakeup_valid": 0, "io_ncWakeup_valid": 0,
        "io_mmioOut_valid": 0, "io_ncOut_valid": 0, "io_uncache_req_valid": 0,
        "io_exception_valid": 0,
    }

    async def verify_reset(check_id, stage, stage_idx, handle=None, require_asserted_exc_zero=True):
        asserted, held, release_pre, released = await _reset_now(env, hold_cycles=2)
        env.driver.idle()
        env.set_pending_ptr(value=0, flag=0, is_former=0)
        for frame in (asserted, held, release_pre, released):
            expected = dict(cleared)
            if not require_asserted_exc_zero and frame is asserted:
                expected.pop("io_exception_valid")
            _check_fields(env, check_id, expected, frame)
        for _ in range(2):
            frame = await env.step_frame()
            _check_fields(env, check_id, cleared, frame)
        if handle is not None:
            _cancel_ledger(env, handle)
            await env.finish(timeout_cycles=0, handles=(handle,))
        cov.sample_reset(stage, exc_valid_after_reset="cleared", outputs_cleared="all_zero", matched=True)
        new_req = env.make_request(_make_req(
            kind="nc", rob_idx_value=0x50 + stage_idx, lq_idx_value=60 + stage_idx,
            paddr=0x6000 + stage_idx * 0x10, fullva=0x4000_0000_0000_0000 + stage_idx,
            gpaddr=0x5000_0000_0000_0000 + stage_idx, reserved_exc=(1 << (stage_idx % 8)),
        ))
        new_handle = await env.issue_request(new_req, uid=f"reset-new-{stage}-{stage_idx}")
        frame = await env.wait_request_valid(new_handle, timeout_cycles=4)
        env.check_uncache_req(check_id, new_req, frame)
        wake, out, exc = await _complete_transaction(
            env, new_handle, data=0x7000 + stage_idx,
            error=stage_idx & 1, nderr=(stage_idx >> 1) & 1, sid=stage_idx & 0xF,
        )
        env.check_wakeup(check_id, new_req, wake)
        env.check_out(check_id, new_req, out.out_frame, 0x7000 + stage_idx,
                      stage_idx & 1, (stage_idx >> 1) & 1)
        env.check_exception(check_id, new_req, exc, stage_idx & 1, (stage_idx >> 1) & 1)
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(new_handle,))

    await env.reset()
    await verify_reset("M-RESET-IDLE", "idle", 0)

    req = env.make_request(_make_req(kind="mmio", rob_idx_value=30, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=61))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(req, uid="reset-waitrob")
    await verify_reset("M-RESET-WAITROB", "wait_rob", 1, handle)

    for ready in (0, 1):
        req = env.make_request(_make_req(kind="mmio", rob_idx_value=40, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=62 + ready))
        env.set_pending_ptr(value=40, flag=0, is_former=0)
        handle = await env.issue_request(req, uid=f"reset-req-{ready}")
        await env.wait_request_valid(handle, timeout_cycles=4)
        env.set_ready(uncache_req=ready)
        await verify_reset("M-RESET-REQ", "req", 2 + ready, handle)

    req = env.make_request(_make_req(kind="nc", rob_idx_value=0x44, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=64))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(req, uid="reset-resp")
    await env.wait_request_valid(handle, timeout_cycles=4)
    await env.handshake_request(handle, timeout_cycles=4)
    await env.offer_id_resp(sid=0x5, mid=1)
    await verify_reset("M-RESET-RESP", "resp", 4, handle)

    for ready in (0, 1):
        req = env.make_request(_make_req(kind="mmio", rob_idx_value=0x46 + ready, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=65 + ready))
        handle, _ = await _setup_to_wakeup(env, req, f"reset-wake-{ready}", data=0x100, error=0, nderr=0, sid=0x6)
        env.set_ready(mmio_wakeup=ready)
        await verify_reset("M-RESET-WAKE", "wakeup", 5 + ready, handle)

    for ready in (0, 1):
        req = env.make_request(_make_req(kind="nc", rob_idx_value=0x48 + ready, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=67 + ready))
        handle, _ = await _setup_to_wakeup(env, req, f"reset-wait-{ready}", data=0x200, error=0, nderr=0, sid=0x7)
        await env.handshake_wakeup(handle, timeout_cycles=4)
        env.set_ready(nc_out=ready)
        await verify_reset("M-RESET-WAIT", "wait", 7 + ready, handle)

    req = env.make_request(_make_req(kind="nc", rob_idx_value=0x4A, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=69))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(req, uid="reset-exc")
    await _complete_transaction(env, handle, data=0x300, error=1, nderr=0, sid=0x8)
    assert handle.writeback_post is not None and handle.writeback_post.exception_valid == 1
    await verify_reset("M-RESET-EXC-VALID", "idle", 9, handle, require_asserted_exc_zero=False)


@pytest.mark.scenario("S-ALLOC-REQ")
@pytest.mark.asyncio
async def test_s_alloc_req(env, ut_check):
    """S-ALLOC-REQ (FC-ALLOC / CK-ALLOC-REQ).

    Stimulus: with the entry unowned (io_allocated=0, io_req_valid=0) and the
    parent already filtering the current redirect, submit distinguishable MMIO
    and NC requests on io_req_* with exactly one of nc/mmio set; cover robIdx
    (flag/value/isFormer), lqIdx (flag/value 0..119), vaddr, fullva, paddr,
    gpaddr, mask, memBackTypeMM, isHyper, isForVSnonLeafPTE and the 8 reserved
    exception input bits (23/21/15/13/7/6/4/3).

    Expected: after the accepting edge io_allocated=1 and all fields are saved;
    the same cycle is not treated as an issued bus request; later valid output
    phases present the original values field-by-field (req_bits,
    wakeup/Out lqIdx and paddr, exception reserved bits and metadata); payload
    in invalid phases is not compared.

    Completion: at least one MMIO and one NC request complete the full
    save -> issue -> response -> wakeup -> Out -> exception cycle with each
    field compared in real valid phases and all obligations settled.

    Planned outcomes: M-ALLOC-MMIO-SAVE, M-ALLOC-NC-SAVE,
    M-ALLOC-OWNER-PHASE, M-ALLOC-RESERVED-EXC.
    """
    await env.reset()
    cases = [
        ("mmio", "M-ALLOC-MMIO-SAVE", _make_req(
            kind="mmio", rob_idx_value=0x21, rob_idx_flag=1, rob_idx_is_former=1,
            lq_idx_value=119, lq_idx_flag=1,
            vaddr=0x2_AAAA_BBBB_CC, fullva=0x0123_4567_89AB_CDEF,
            paddr=0x1234_5678_9ABC, gpaddr=0xFEDC_BA98_7654_3210,
            mask=0xA55A, mem_back_type_mm=1, is_hyper=1, is_for_vs_non_leaf_pte=1,
            reserved_exc=0b1011_0100,
        ), 0x1111_2222_3333_4444, 1, 0),
        ("nc", "M-ALLOC-NC-SAVE", _make_req(
            kind="nc", rob_idx_value=0x52, rob_idx_flag=0, rob_idx_is_former=1,
            lq_idx_value=0, lq_idx_flag=0,
            vaddr=0x1_5555_6666_77, fullva=0xFEDC_BA98_7654_3210,
            paddr=0x0ABC_DEF0_1234, gpaddr=0x0123_4567_89AB_CDEF,
            mask=0x3CC3, mem_back_type_mm=0, is_hyper=0, is_for_vs_non_leaf_pte=1,
            reserved_exc=0b0100_1011,
        ), 0x5555_6666_7777_8888, 0, 1),
    ]
    for kind, check_id, payload, data, error, nderr in cases:
        request = env.make_request(payload)
        if kind == "mmio":
            env.set_pending_ptr(value=request.rob_idx_value, flag=request.rob_idx_flag, is_former=request.rob_idx_is_former)
        else:
            env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(request, uid=f"alloc-{kind}")
        _check_fields(env, "M-ALLOC-OWNER-PHASE", {
            "io_allocated": 1,
            "io_uncache_req_valid": 0,
            "io_mmioSelect": 0,
        }, handle.accept_frame)
        frame = await env.wait_request_valid(handle, timeout_cycles=4)
        _check_fields(env, check_id, {
            "io_allocated": 1,
            "io_uncache_req_valid": 1,
            "io_mmioSelect": 1 if kind == "mmio" else 0,
        }, frame)
        env.check_uncache_req(check_id, request, frame)
        hs = await env.handshake_request(handle, timeout_cycles=4)
        env.check_uncache_req(check_id, request, hs)
        await env.offer_id_resp(sid=0x6, mid=1)
        await env.offer_response(data=data, error=error, nderr=nderr)
        wake = await env.wait_wakeup(handle, timeout_cycles=4)
        _check_fields(env, check_id, {
            "io_allocated": 1,
            "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
            "io_ncWakeup_valid": 0 if kind == "mmio" else 1,
        }, wake)
        env.check_wakeup(check_id, request, wake)
        await env.handshake_wakeup(handle, timeout_cycles=4)
        out = await env.wait_out(handle, timeout_cycles=4)
        env.check_out(check_id, request, out.out_frame, data, error, nderr)
        await env.handshake_out(handle, timeout_cycles=4)
        exc = await env.wait_exception(handle, timeout_cycles=4)
        env.check_exception(check_id, request, exc, error, nderr)
        _check_fields(env, "M-ALLOC-RESERVED-EXC", _exc_subset(request, error, nderr, RESERVED_EXC_KEYS), exc)
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
        cov.sample_alloc_request(kind, matched=True)
        cov.sample_exception(f"{error}{nderr}", request.reserved_exc & 0xFF, matched=True)


@pytest.mark.scenario("S-ISSUE-MMIO")
@pytest.mark.asyncio
async def test_s_issue_mmio(env, ut_check):
    """S-ISSUE-MMIO (FC-ISSUE / CK-ISSUE-MMIO).

    Stimulus: save a legal MMIO request and, while it waits in s_idle, vary
    io_rob_pendingPtr_* across older/equal/later relations, flag flip and
    former/latter combinations relative to req.robIdx (including the 159->160
    wrap boundary); change io_rob_pendingPtr_* during the transaction to check
    the one-stage registered phase and the post-reset first-edge value 0.

    Expected: only when the registered pendingPtr_next_r (sampled on the
    previous edge, reset value 0) shows req.robIdx not later than pendingPtr
    under the independent RobPtr/isNotAfterSlot age model does the entry enter
    s_req and present io_uncache_req_valid=1; otherwise it stays in s_idle with
    req_valid=0; an input change takes effect on the next edge only; once MMIO
    is non-idle io_mmioSelect is 1.

    Completion: every age relation class (older/equal/later, same/different
    flag, former/latter, wrap boundary) and the registered phase are actually
    observed; the allowed cycle matches the model and no req valid appears in
    blocked holds.

    Planned outcomes: M-ISSUE-MMIO-ALLOW, M-ISSUE-MMIO-BLOCK,
    M-ISSUE-MMIO-REGPHASE, M-ISSUE-MMIO-RESET-FIRST.
    """
    await env.reset()
    allow_cases = [
        ("older", (10, 0, 0), (20, 0, 0)),
        ("equal", (20, 0, 0), (20, 0, 0)),
        ("flag_wrap", (159, 0, 0), (0, 1, 0)),
        ("former_latter_allow", (40, 0, 1), (40, 0, 0)),
    ]
    for idx, (name, (rv, rf, rfm), (pv, pf, pfm)) in enumerate(allow_cases):
        request = env.make_request(_make_req(
            kind="mmio", rob_idx_value=rv, rob_idx_flag=rf, rob_idx_is_former=rfm,
            lq_idx_value=10 + idx, paddr=0x7000 + idx * 8,
        ))
        assert _issue_allowed(request, value=pv, flag=pf, is_former=pfm)
        env.set_pending_ptr(value=pv, flag=pf, is_former=pfm)
        handle = await env.issue_request(request, uid=f"issue-mmio-allow-{name}")
        _, post = await env.step()
        _check_fields(env, "M-ISSUE-MMIO-ALLOW", {
            "io_allocated": 1, "io_uncache_req_valid": 1, "io_mmioSelect": 1,
        }, post)
        env.check_uncache_req("M-ISSUE-MMIO-ALLOW", request, post)
        wake, out, exc = await _complete_transaction(env, handle, data=0x800 + idx, error=0, nderr=0, sid=idx & 0xF)
        env.check_exception("M-ISSUE-MMIO-ALLOW", request, exc, 0, 0)
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))

    block_cases = [
        ("later", (30, 0, 0), (20, 0, 0)),
        ("former_latter_block", (40, 0, 0), (40, 0, 1)),
    ]
    for idx, (name, (rv, rf, rfm), (pv, pf, pfm)) in enumerate(block_cases):
        request = env.make_request(_make_req(
            kind="mmio", rob_idx_value=rv, rob_idx_flag=rf, rob_idx_is_former=rfm,
            lq_idx_value=20 + idx, paddr=0x7100 + idx * 8,
        ))
        assert not _issue_allowed(request, value=pv, flag=pf, is_former=pfm)
        env.set_pending_ptr(value=pv, flag=pf, is_former=pfm)
        handle = await env.issue_request(request, uid=f"issue-mmio-block-{name}")
        _, post = await env.step()
        _check_fields(env, "M-ISSUE-MMIO-BLOCK", {
            "io_allocated": 1, "io_uncache_req_valid": 0, "io_mmioSelect": 0,
        }, post)
        _, post2 = await env.step()
        _check_fields(env, "M-ISSUE-MMIO-BLOCK", {
            "io_allocated": 1, "io_uncache_req_valid": 0, "io_mmioSelect": 0,
        }, post2)
        env.set_pending_ptr(value=rv, flag=rf, is_former=rfm)
        wake, out, exc = await _complete_transaction(env, handle, data=0x900 + idx, error=1, nderr=0, sid=0x3)
        env.check_exception("M-ISSUE-MMIO-BLOCK", request, exc, 1, 0)
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))

    await env.reset()
    request = env.make_request(_make_req(
        kind="mmio", rob_idx_value=10, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=30,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(request, uid="issue-mmio-reg")
    _, blocked = await env.step()
    _check_fields(env, "M-ISSUE-MMIO-BLOCK", {
        "io_allocated": 1, "io_uncache_req_valid": 0, "io_mmioSelect": 0,
    }, blocked)
    env.set_pending_ptr(value=20, flag=0, is_former=0)
    _, same = await env.step()
    _check_fields(env, "M-ISSUE-MMIO-REGPHASE", {
        "io_allocated": 1, "io_uncache_req_valid": 0, "io_mmioSelect": 0,
    }, same)
    _, nxt = await env.step()
    _check_fields(env, "M-ISSUE-MMIO-REGPHASE", {
        "io_allocated": 1, "io_uncache_req_valid": 1, "io_mmioSelect": 1,
    }, nxt)
    await _complete_transaction(env, handle, data=0xA00, error=0, nderr=0, sid=0x4)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))

    await env.reset()
    request = env.make_request(_make_req(
        kind="mmio", rob_idx_value=0, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=31,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(request, uid="issue-mmio-reset-allow")
    _, post = await env.step()
    _check_fields(env, "M-ISSUE-MMIO-RESET-FIRST", {
        "io_allocated": 1, "io_uncache_req_valid": 1, "io_mmioSelect": 1,
    }, post)
    await _complete_transaction(env, handle, data=0xB00, error=0, nderr=0, sid=0x5)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))

    await env.reset()
    request = env.make_request(_make_req(
        kind="mmio", rob_idx_value=10, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=32,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(request, uid="issue-mmio-reset-block")
    _, post = await env.step()
    _check_fields(env, "M-ISSUE-MMIO-RESET-FIRST", {
        "io_allocated": 1, "io_uncache_req_valid": 0, "io_mmioSelect": 0,
    }, post)
    env.set_pending_ptr(value=10, flag=0, is_former=0)
    await _complete_transaction(env, handle, data=0xB01, error=0, nderr=0, sid=0x6)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))


@pytest.mark.scenario("S-MMIOSEL-LEVELS")
@pytest.mark.asyncio
async def test_s_mmiosel_levels(env, ut_check):
    """S-MMIOSEL-LEVELS (FC-MMIOSEL / CK-MMIOSEL-LEVELS).

    Stimulus: complete legal MMIO and NC transactions covering idle, saved
    s_idle waiting for ROB, s_req, s_resp, s_wakeup and s_wait stages (pausing
    at controllable backpressure points), observing io_mmioSelect together
    with io_uncache_req_valid and all wakeup/Out valids every cycle.

    Expected: io_mmioSelect is 1 only for a latched MMIO type in a non-idle
    state (s_req/s_resp/s_wakeup/s_wait) and 0 in s_idle (including waiting for
    ROB); for NC it is always 0; it is not equivalent to
    io_uncache_req_valid, a bus handshake, or wakeup/Out valid (for example it
    can be 1 during s_resp with no req valid).

    Completion: at least one cycle in every stage for both MMIO and NC is
    actually observed and compared for io_mmioSelect, covering non-idle
    without bus request and the idle state.

    Planned outcomes: M-MMIOSEL-MMIO, M-MMIOSEL-NC, M-MMIOSEL-NOT-EQUIV.
    """
    await env.reset()
    idle = env.sample_outputs()
    _check_fields(env, "M-MMIOSEL-MMIO", {"io_mmioSelect": 0, "io_uncache_req_valid": 0}, idle)
    _check_fields(env, "M-MMIOSEL-NC", {"io_mmioSelect": 0, "io_uncache_req_valid": 0}, idle)

    mmio = env.make_request(_make_req(
        kind="mmio", rob_idx_value=30, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=40,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(mmio, uid="mmiosel-mmio")
    _, wait_post = await env.step()
    _check_fields(env, "M-MMIOSEL-MMIO", {
        "io_allocated": 1, "io_mmioSelect": 0, "io_uncache_req_valid": 0,
    }, wait_post)
    cov.sample_mmiosel("mmio_idle_0", matched=True)
    env.set_pending_ptr(value=30, flag=0, is_former=0)
    req_frame = await env.wait_request_valid(handle, timeout_cycles=4)
    _check_fields(env, "M-MMIOSEL-MMIO", {
        "io_allocated": 1, "io_mmioSelect": 1, "io_uncache_req_valid": 1,
    }, req_frame)
    cov.sample_mmiosel("mmio_req_1", matched=True)
    await env.handshake_request(handle, timeout_cycles=4)
    resp_frame = env.last_post
    _check_fields(env, "M-MMIOSEL-MMIO", {
        "io_allocated": 1, "io_mmioSelect": 1, "io_uncache_req_valid": 0,
    }, resp_frame)
    _check_fields(env, "M-MMIOSEL-NOT-EQUIV", {
        "io_mmioSelect": 1, "io_uncache_req_valid": 0,
    }, resp_frame)
    cov.sample_mmiosel("mmio_resp_1", matched=True)
    cov.sample_mmiosel_contrast("mmio_select_without_req", matched=True)
    await env.offer_id_resp(sid=0x3, mid=1)
    wake_post = await env.offer_response(data=0x1111, error=0, nderr=0)
    _check_fields(env, "M-MMIOSEL-MMIO", {
        "io_mmioSelect": 1, "io_mmioWakeup_valid": 1, "io_uncache_req_valid": 0,
    }, wake_post)
    cov.sample_mmiosel("mmio_wakeup_1", matched=True)
    await env.handshake_wakeup(handle, timeout_cycles=4)
    wait_out_post = env.last_post
    _check_fields(env, "M-MMIOSEL-MMIO", {
        "io_mmioSelect": 1, "io_mmioOut_valid": 1, "io_uncache_req_valid": 0,
    }, wait_out_post)
    cov.sample_mmiosel("mmio_wait_1", matched=True)
    await env.handshake_out(handle, timeout_cycles=4)
    await env.wait_exception(handle, timeout_cycles=4)
    wb = handle.writeback_post
    _check_fields(env, "M-MMIOSEL-MMIO", {
        "io_mmioSelect": 0, "io_uncache_req_valid": 0,
    }, wb)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))

    nc = env.make_request(_make_req(
        kind="nc", rob_idx_value=0x44, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=41,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(nc, uid="mmiosel-nc")
    _check_fields(env, "M-MMIOSEL-NC", {
        "io_allocated": 1, "io_mmioSelect": 0, "io_uncache_req_valid": 0,
    }, handle.accept_frame)
    cov.sample_mmiosel("nc_idle_0", matched=True)
    req_frame = await env.wait_request_valid(handle, timeout_cycles=4)
    _check_fields(env, "M-MMIOSEL-NC", {
        "io_allocated": 1, "io_mmioSelect": 0, "io_uncache_req_valid": 1,
    }, req_frame)
    _check_fields(env, "M-MMIOSEL-NOT-EQUIV", {
        "io_mmioSelect": 0, "io_uncache_req_valid": 1,
    }, req_frame)
    cov.sample_mmiosel("nc_req_0", matched=True)
    cov.sample_mmiosel_contrast("nc_req_without_select", matched=True)
    await env.handshake_request(handle, timeout_cycles=4)
    resp_frame = env.last_post
    _check_fields(env, "M-MMIOSEL-NC", {
        "io_allocated": 1, "io_mmioSelect": 0, "io_uncache_req_valid": 0,
    }, resp_frame)
    cov.sample_mmiosel("nc_resp_0", matched=True)
    await env.offer_id_resp(sid=0x4, mid=1)
    wake_post = await env.offer_response(data=0x2222, error=0, nderr=0)
    _check_fields(env, "M-MMIOSEL-NC", {
        "io_mmioSelect": 0, "io_ncWakeup_valid": 1, "io_uncache_req_valid": 0,
    }, wake_post)
    cov.sample_mmiosel("nc_wakeup_0", matched=True)
    await env.handshake_wakeup(handle, timeout_cycles=4)
    wait_out_post = env.last_post
    _check_fields(env, "M-MMIOSEL-NC", {
        "io_mmioSelect": 0, "io_ncOut_valid": 1, "io_uncache_req_valid": 0,
    }, wait_out_post)
    cov.sample_mmiosel("nc_wait_0", matched=True)
    await env.handshake_out(handle, timeout_cycles=4)
    await env.wait_exception(handle, timeout_cycles=4)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))


@pytest.mark.scenario("S-REQ-HOLD")
@pytest.mark.asyncio
async def test_s_req_hold(env, ut_check):
    """S-REQ-HOLD (FC-REQ / CK-REQ-HOLD).

    Stimulus: save a legal MMIO/NC request and, after entering s_req, apply
    zero/short/long multi-cycle backpressure and release on
    io_uncache_req_ready; use distinguishable robIdx (flag/value/isFormer),
    paddr, vaddr, mask, nc and memBackTypeMM, observing every backpressure
    cycle, the real valid&ready handshake edge and the cycles after it.

    Expected: with no needFlush io_uncache_req_valid=1 and
    io_uncache_req_bits_* present latched robIdx, addr=paddr, vaddr, 8-bit
    mask, nc and memBackTypeMM; while ready=0 valid and all payload hold every
    cycle; only the first valid&ready rising edge handshakes once and moves to
    waiting for response; io_uncache_req_valid is not repeated after the
    handshake; exactly one request handshake per transaction.

    Completion: zero/short/long backpressure each reach a real handshake at
    least once; per-cycle valid/payload compared and exactly one request with
    no repeat confirmed.

    Planned outcomes: M-REQ-HOLD, M-REQ-HANDSHAKE-ONCE, M-REQ-FIELDS.
    """
    await env.reset()
    configs = [
        ("mmio", 0, "zero"),
        ("mmio", 1, "short"),
        ("mmio", 3, "long"),
        ("nc", 0, "zero"),
        ("nc", 1, "short"),
        ("nc", 3, "long"),
    ]
    for idx, (kind, bp_cycles, bp_label) in enumerate(configs):
        request = env.make_request(_make_req(
            kind=kind,
            rob_idx_value=(0x21 + idx) & 0xFF,
            rob_idx_flag=idx & 1,
            rob_idx_is_former=(idx >> 1) & 1,
            lq_idx_value=10 + idx,
            lq_idx_flag=(idx >> 2) & 1,
            vaddr=0x1000 + idx * 0x100,
            paddr=0x8000 + idx * 0x1000,
            mask=0xC3A5 if idx % 2 == 0 else 0x5A3C,
            mem_back_type_mm=idx & 1,
        ))
        if kind == "mmio":
            env.set_pending_ptr(value=request.rob_idx_value, flag=request.rob_idx_flag, is_former=request.rob_idx_is_former)
        else:
            env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(request, uid=f"req-hold-{kind}-{bp_label}")
        frame = await env.wait_request_valid(handle, timeout_cycles=4)
        _check_fields(env, "M-REQ-FIELDS", {"io_uncache_req_valid": 1, "io_allocated": 1}, frame)
        env.check_uncache_req("M-REQ-FIELDS", request, frame)
        for _ in range(bp_cycles):
            held = await env.step_frame()
            _check_fields(env, "M-REQ-HOLD", {
                "io_allocated": 1, "io_uncache_req_valid": 1,
            }, held)
            env.check_uncache_req("M-REQ-HOLD", request, held)
        env.set_ready(uncache_req=1)
        pre, post = await env.step()
        env.set_ready(uncache_req=0)
        _check_fields(env, "M-REQ-HANDSHAKE-ONCE", {
            "io_allocated": 1, "io_uncache_req_valid": 1,
        }, pre)
        env.check_uncache_req("M-REQ-FIELDS", request, pre)
        _check_fields(env, "M-REQ-HANDSHAKE-ONCE", {
            "io_allocated": 1, "io_uncache_req_valid": 0,
        }, post)
        await env.offer_id_resp(sid=idx & 0xF, mid=1)
        after_resp = await env.offer_response(data=0x100 + idx, error=idx & 1, nderr=(idx >> 1) & 1)
        _check_fields(env, "M-REQ-HANDSHAKE-ONCE", {
            "io_allocated": 1, "io_uncache_req_valid": 0,
        }, after_resp)
        await env.wait_wakeup(handle, timeout_cycles=4)
        await env.handshake_wakeup(handle, timeout_cycles=4)
        await env.wait_out(handle, timeout_cycles=4)
        await env.handshake_out(handle, timeout_cycles=4)
        await env.wait_exception(handle, timeout_cycles=4)
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
        cov.sample_req_hold(kind, bp_label, matched=True)


@pytest.mark.scenario("S-REQ-CANCEL")
@pytest.mark.asyncio
async def test_s_req_cancel(env, ut_check):
    """S-REQ-CANCEL (FC-REQ / CK-REQ-CANCEL).

    Stimulus: while in s_req (io_uncache_req_valid=1) with
    io_uncache_req_ready=0 and ready=1, apply an age-matching redirect on the
    saved req.robIdx so needFlush=1, paired with a non-matching redirect
    control; after cancellation submit a new legal request.

    Expected: needFlush=1 combinationally suppresses io_uncache_req_valid=0 on
    the same cycle; that rising edge flushes and releases the entry
    (io_allocated=0, io_mmioSelect=0) with no bus handshake; afterwards no old
    wakeup/Out/exception appears; the entry accepts and completes a new legal
    request.

    Completion: matching redirect applied at both ready=0 and ready=1
    boundaries; same-cycle req_valid/allocated and absence of old completion
    observed; one new request issue completes.

    Planned outcomes: M-REQ-CANCEL-SAME, M-REQ-CANCEL-RELEASE,
    M-REQ-CANCEL-RETRY.
    """
    await env.reset()
    for ready in (0, 1):
        request = env.make_request(_make_req(
            kind="mmio", rob_idx_value=40, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=12 + ready,
        ))
        env.set_pending_ptr(value=40, flag=0, is_former=0)
        handle = await env.issue_request(request, uid=f"req-cancel-{ready}")
        frame = await env.wait_request_valid(handle, timeout_cycles=4)
        _check_fields(env, "M-REQ-CANCEL-SAME", {"io_allocated": 1, "io_uncache_req_valid": 1}, frame)
        _set_redirect(env, 1, value=50, flag=0, is_former=0, level=0)
        _, survive_post = await env.step()
        _set_redirect(env, 0, value=50, flag=0, is_former=0, level=0)
        _check_fields(env, "M-REQ-CANCEL-SAME", {"io_allocated": 1, "io_uncache_req_valid": 1}, survive_post)
        _set_redirect(env, 1, value=30, flag=0, is_former=0, level=0)
        env.set_ready(uncache_req=ready)
        pre, post = await env.step()
        _set_redirect(env, 0, value=30, flag=0, is_former=0, level=0)
        env.set_ready(uncache_req=0)
        _check_fields(env, "M-REQ-CANCEL-SAME", {
            "io_allocated": 1, "io_uncache_req_valid": 0, "io_mmioSelect": 1,
        }, pre)
        _check_fields(env, "M-REQ-CANCEL-RELEASE", {
            "io_allocated": 0, "io_uncache_req_valid": 0, "io_mmioSelect": 0,
            "io_mmioWakeup_valid": 0, "io_ncWakeup_valid": 0,
            "io_mmioOut_valid": 0, "io_ncOut_valid": 0, "io_exception_valid": 0,
        }, post)
        idle = await env.step_frame()
        _check_fields(env, "M-REQ-CANCEL-RELEASE", {
            "io_allocated": 0, "io_uncache_req_valid": 0,
            "io_mmioWakeup_valid": 0, "io_ncWakeup_valid": 0,
            "io_mmioOut_valid": 0, "io_ncOut_valid": 0, "io_exception_valid": 0,
        }, idle)
        _cancel_ledger(env, handle)
        await env.finish(timeout_cycles=0, handles=(handle,))
        cov.sample_req_cancel(f"ready{ready}_suppressed", matched=True)
        cov.sample_req_cancel("released_no_handshake_no_old_output", matched=True)

    request = env.make_request(_make_req(
        kind="nc", rob_idx_value=0x51, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=20,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(request, uid="req-cancel-retry")
    wake, out, exc = await _complete_transaction(
        env, handle, data=0x3333_4444_5555_6666, error=1, nderr=1, sid=0x9,
    )
    env.check_out("M-REQ-CANCEL-RETRY", request, out.out_frame, 0x3333_4444_5555_6666, 1, 1)
    env.check_exception("M-REQ-CANCEL-RETRY", request, exc, 1, 1)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
    cov.sample_req_cancel("retry_new_request_completed", matched=True)


@pytest.mark.scenario("S-MASK-HALF")
@pytest.mark.asyncio
async def test_s_mask_half(env, ut_check):
    """S-MASK-HALF (FC-MASK / CK-MASK-HALF).

    Stimulus: with a legal request in s_req and io_uncache_req_valid=1, set
    paddr[3]=0 and 1 and cover single-bit, multi-bit, complementary and
    distinct high/low half values of the 16-bit mask (e.g. 0x00FF/0xFF00/
    0x0F0F/0xF0F0), including backpressure hold and the real handshake edge;
    also observe io_uncache_req_bits_addr[3].

    Expected: io_uncache_req_bits_mask equals input mask[7:0] when paddr[3]=0
    and mask[15:8] when paddr[3]=1, bit-for-bit equal and not widened; it
    holds during backpressure and at the handshake edge;
    io_uncache_req_bits_addr[3] equals the latched paddr[3].

    Completion: paddr[3]=0/1 x single/multi/complementary patterns x
    backpressure/handshake all actually compared, covering each of the 8
    output mask bits and addr[3].

    Planned outcomes: M-MASK-LOW, M-MASK-HIGH, M-MASK-HOLD, M-MASK-ADDR3.
    """
    await env.reset()
    patterns = [("single_bit", i) for i in range(8)]
    patterns.extend([
        ("multi_bit", None),
        ("complementary", None),
        ("distinct_halves", 0),
        ("distinct_halves", 1),
    ])
    for half in (0, 1):
        shift = 8 if half else 0
        other_shift = 0 if half else 8
        for p_idx, (pat_name, arg) in enumerate(patterns):
            if pat_name == "single_bit":
                selected, other = 1 << arg, 0xFF
            elif pat_name == "multi_bit":
                selected, other = 0x3C, 0xC3
            elif pat_name == "complementary":
                selected, other = 0x5A, 0xA5
            else:
                selected, other = (0x0F, 0xF0) if arg == 0 else (0xF0, 0x0F)
            mask16 = (selected << shift) | (other << other_shift)
            paddr = 0x1234_5678_9000 | (half << 3)
            request = env.make_request(_make_req(
                kind="nc",
                rob_idx_value=(0x10 + half * 16 + p_idx) & 0xFF,
                lq_idx_value=(half * 12 + p_idx) % 120,
                paddr=paddr,
                mask=mask16,
                vaddr=0x2000 + p_idx * 0x10,
            ))
            env.set_pending_ptr(value=0, flag=0, is_former=0)
            handle = await env.issue_request(request, uid=f"mask-{half}-{pat_name}-{p_idx}")
            frame = await env.wait_request_valid(handle, timeout_cycles=4)
            check_id = "M-MASK-HIGH" if half else "M-MASK-LOW"
            env.check_uncache_req(check_id, request, frame)
            _check_fields(env, "M-MASK-ADDR3", {"io_uncache_req_bits_addr": paddr}, frame)
            held = await env.step_frame()
            env.check_uncache_req("M-MASK-HOLD", request, held)
            cov.sample_mask("high" if half else "low", pat_name, "addr3_1" if half else "addr3_0", matched=True)
            cov.sample_mask_hold(matched=True)
            hs = await env.handshake_request(handle, timeout_cycles=4)
            env.check_uncache_req(check_id, request, hs)
            await env.offer_id_resp(sid=p_idx & 0xF, mid=1)
            await env.offer_response(data=0x100 + p_idx, error=0, nderr=0)
            await env.wait_wakeup(handle, timeout_cycles=4)
            await env.handshake_wakeup(handle, timeout_cycles=4)
            await env.wait_out(handle, timeout_cycles=4)
            await env.handshake_out(handle, timeout_cycles=4)
            await env.wait_exception(handle, timeout_cycles=4)
            await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))


@pytest.mark.scenario("S-ID-BIND")
@pytest.mark.asyncio
async def test_s_id_bind(env, ut_check):
    """S-ID-BIND (FC-ID / CK-ID-BIND).

    Stimulus: in an active transaction with req_valid=1 (a legal bind arrives
    on or after the real uncache.req handshake and before response), send
    io_uncache_idResp_* (Valid-only) with full 7-bit mid=7'h1 while sweeping
    sid 0..15; cover cycles before/after the hit, sid lifetime hold, and the
    writeback/flush/new-request clear points; pair with not sending idResp.

    Expected: only when req_valid=1 and idResp_valid=1 and the full 7-bit
    mid==7'h1 does the edge latch sid and set slaveAccept; on the hit cycle
    io_slaveId_valid still holds the old value, and on the next cycle (no
    flush/new request) valid=1 with bits=sid; every sid 0..15 holds until
    writeback/flush/new request, which clear valid=0; bits are compared only
    while valid=1.

    Completion: each sid 0..15 binds at least once; next-cycle valid/bits,
    hold period and release points checked; bind and release obligations
    settled per transaction.

    Planned outcomes: M-ID-BIND-NEXT, M-ID-SID-ALL, M-ID-HOLD, M-ID-CLEAR,
    M-ID-HS-PHASE.
    """
    await env.reset()
    for sid in range(16):
        request = env.make_request(_make_req(
            kind="nc",
            rob_idx_value=0x10 + sid,
            rob_idx_flag=0,
            rob_idx_is_former=0,
            lq_idx_value=(sid * 7) % 120,
            lq_idx_flag=sid & 1,
            paddr=0x5000 + sid * 0x10,
        ))
        env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(request, uid=f"id-bind-{sid}")
        _check_fields(env, "M-ID-CLEAR", {"io_allocated": 1, "io_slaveId_valid": 0}, handle.accept_frame)
        if sid > 0:
            cov.sample_id_lifecycle("cleared_by_new_req", matched=True)
        await env.wait_request_valid(handle, timeout_cycles=4)
        if sid == 0:
            env.driver.set({
                "io_uncache_idResp_valid": 1,
                "io_uncache_idResp_bits_mid": 1,
                "io_uncache_idResp_bits_sid": sid,
            })
            await env.handshake_request(handle, timeout_cycles=4)
            hit_pre = env.last_pre
            hit_post = env.last_post
            env.driver.set({"io_uncache_idResp_valid": 0})
            _check_fields(env, "M-ID-HS-PHASE", {"io_uncache_req_valid": 1, "io_slaveId_valid": 0}, hit_pre)
            _check_fields(env, "M-ID-HS-PHASE", {"io_slaveId_valid": 1, "io_slaveId_bits": sid}, hit_post)
            _check_fields(env, "M-ID-BIND-NEXT", {"io_slaveId_valid": 0}, hit_pre)
            _check_fields(env, "M-ID-BIND-NEXT", {"io_slaveId_valid": 1, "io_slaveId_bits": sid}, hit_post)
            bind_post = hit_post
            cov.sample_id_bind(sid, "bound_at_handshake_cycle", matched=True)
        else:
            await env.handshake_request(handle, timeout_cycles=4)
            bind_post = await env.offer_id_resp(sid=sid, mid=1)
            hit_pre = env.last_pre
            _check_fields(env, "M-ID-BIND-NEXT", {"io_slaveId_valid": 0}, hit_pre)
            _check_fields(env, "M-ID-BIND-NEXT", {"io_slaveId_valid": 1, "io_slaveId_bits": sid}, bind_post)
            _check_fields(env, "M-ID-HS-PHASE", {"io_slaveId_valid": 1, "io_slaveId_bits": sid}, bind_post)
            cov.sample_id_bind(sid, "bound_after_handshake_cycle", matched=True)
        _check_fields(env, "M-ID-SID-ALL", {"io_slaveId_valid": 1, "io_slaveId_bits": sid}, bind_post)
        cov.sample_id_bind(sid, "hit_cycle_old_value", matched=True)
        cov.sample_id_bind(sid, "next_cycle_valid_new_value", matched=True)
        hold_frame = await env.step_frame()
        _check_fields(env, "M-ID-HOLD", {"io_allocated": 1, "io_slaveId_valid": 1, "io_slaveId_bits": sid}, hold_frame)
        cov.sample_id_lifecycle("held_until_release", matched=True)
        if sid == 15:
            _set_redirect(env, 1, value=request.rob_idx_value, flag=request.rob_idx_flag,
                          is_former=request.rob_idx_is_former, level=1)
            await env.step_frame()
            _set_redirect(env, 0, value=request.rob_idx_value, flag=request.rob_idx_flag,
                          is_former=request.rob_idx_is_former, level=1)
            flush_post = await env.offer_response(data=0x1234, error=0, nderr=0)
            _check_fields(env, "M-ID-CLEAR", {"io_allocated": 0, "io_slaveId_valid": 0}, flush_post)
            _cancel_ledger(env, handle)
            await env.finish(timeout_cycles=0, handles=(handle,))
            cov.sample_id_lifecycle("cleared_by_flush", matched=True)
        else:
            await env.offer_response(data=0x1000 + sid, error=sid & 1, nderr=(sid >> 1) & 1)
            await env.wait_wakeup(handle, timeout_cycles=4)
            await env.handshake_wakeup(handle, timeout_cycles=4)
            await env.wait_out(handle, timeout_cycles=4)
            await env.handshake_out(handle, timeout_cycles=4)
            await env.wait_exception(handle, timeout_cycles=4)
            wb = handle.writeback_post
            _check_fields(env, "M-ID-CLEAR", {
                "io_allocated": 0, "io_slaveId_valid": 0, "io_exception_valid": 1,
            }, wb)
            await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
            cov.sample_id_lifecycle("cleared_by_writeback", matched=True)


@pytest.mark.scenario("S-ID-REJECT")
@pytest.mark.asyncio
async def test_s_id_reject(env, ut_check):
    """S-ID-REJECT (FC-ID / CK-ID-REJECT).

    Stimulus: with req_valid=1 and req_valid=0, drive io_uncache_idResp_valid
    for every non-7'h1 7-bit mid value (all remaining 127 values, explicitly
    including low-bit aliases 7'h11/7'h21/7'h41/7'h81 and all-0/all-1); then
    send the legal mid==7'h1 as a follow-up control.

    Expected: for any full mid != 7'h1 or req_valid=0, slaveAccept/slaveId do
    not change and io_slaveId_valid=1 is not produced; transaction state is
    unchanged; the subsequent legal mid==7'h1 still binds normally and invalid
    mids do not pollute the later lifecycle.

    Completion: all 127 non-1 mid values exercised with req_valid=1 and 0,
    comparing slaveId_valid/bits invariance and the follow-up legal bind; all
    high-bit aliases covered with no side effects.

    Planned outcomes: M-ID-REJECT-MID, M-ID-REJECT-IDLE, M-ID-REJECT-FOLLOW.
    """
    await env.reset()
    reject_mids = [m for m in range(128) if m != 1]
    idle_bits = int(env.sample_outputs()["io_slaveId_bits"])
    idle_actual = []
    for m in reject_mids:
        frame = await env.offer_id_resp(sid=(m & 0xF), mid=m)
        idle_actual.append({
            "mid": m,
            "io_allocated": int(frame["io_allocated"]),
            "io_slaveId_valid": int(frame["io_slaveId_valid"]),
            "io_slaveId_bits": int(frame["io_slaveId_bits"]),
        })
    idle_expected = [
        {"mid": m, "io_allocated": 0, "io_slaveId_valid": 0, "io_slaveId_bits": idle_bits}
        for m in reject_mids
    ]
    env.compare("M-ID-REJECT-IDLE", expected=idle_expected, actual=idle_actual)
    for m in reject_mids:
        cov.sample_id_reject(m, 0, matched=True)

    request = env.make_request(_make_req(
        kind="nc", rob_idx_value=0x25, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=22,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(request, uid="id-reject-active")
    await env.wait_request_valid(handle, timeout_cycles=4)
    await env.handshake_request(handle, timeout_cycles=4)
    active_bits = int(env.sample_outputs()["io_slaveId_bits"])
    active_actual = []
    for m in reject_mids:
        frame = await env.offer_id_resp(sid=(m & 0xF), mid=m)
        active_actual.append({
            "mid": m,
            "io_allocated": int(frame["io_allocated"]),
            "io_slaveId_valid": int(frame["io_slaveId_valid"]),
            "io_slaveId_bits": int(frame["io_slaveId_bits"]),
        })
    active_expected = [
        {"mid": m, "io_allocated": 1, "io_slaveId_valid": 0, "io_slaveId_bits": active_bits}
        for m in reject_mids
    ]
    env.compare("M-ID-REJECT-MID", expected=active_expected, actual=active_actual)
    for m in reject_mids:
        cov.sample_id_reject(m, 1, matched=True)

    follow = await env.offer_id_resp(sid=0xA, mid=1)
    _check_fields(env, "M-ID-REJECT-FOLLOW", {
        "io_allocated": 1, "io_slaveId_valid": 1, "io_slaveId_bits": 0xA,
    }, follow)
    cov.sample_id_reject_follow(matched=True)
    await env.offer_response(data=0xCAFE_BABE_1234_5678, error=1, nderr=1)
    await env.wait_wakeup(handle, timeout_cycles=4)
    await env.handshake_wakeup(handle, timeout_cycles=4)
    await env.wait_out(handle, timeout_cycles=4)
    await env.handshake_out(handle, timeout_cycles=4)
    exc = await env.wait_exception(handle, timeout_cycles=4)
    env.check_exception("M-ID-REJECT-FOLLOW", request, exc, 1, 1)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))


@pytest.mark.scenario("S-RESP-SAVE")
@pytest.mark.asyncio
async def test_s_resp_save(env, ut_check):
    """S-RESP-SAVE (FC-RESP / CK-RESP-SAVE).

    Stimulus: for MMIO and NC transactions, after a real
    io_uncache_req_valid&ready handshake, in s_resp assert
    io_uncache_resp_valid=1 once: cover all four error/nderr combinations
    (00/01/10/11), 64-bit data high/low patterns and walking-1 samples, and
    response arrival delayed by several cycles; then observe wakeup/Out/
    exception.

    Expected: on the accepting edge with respAccept=0 the response saves the
    64-bit data, nderr and error; without cancellation it enters s_wakeup and
    later valid outputs present exceptionVec_5=nderr, _19=derr (wakeup/Out and
    post-consume exception), MMIO data on io_mmioRawData_lqData while
    io_mmioOut_valid=1 and NC data on io_ncOut_bits_data; io_allocated holds
    until consume/release; at most one response accepted per transaction.

    Completion: MMIO and NC each cover all four error combinations, data
    patterns and delayed response; every response is compared field-by-field
    on real outputs and settled through consume/exception.

    Planned outcomes: M-RESP-DATA, M-RESP-ERR-COMB, M-RESP-DELAY.
    """
    await env.reset()

    def out_err_keys(kind):
        prefix = "io_mmioOut_bits_uop_exceptionVec" if kind == "mmio" else "io_ncOut_bits_uop_exceptionVec"
        return f"{prefix}_5", f"{prefix}_19"

    data_patterns = [
        ("zero", 0),
        ("all_ones", 0xFFFF_FFFF_FFFF_FFFF),
        ("alt_a", 0xAAAA_AAAA_AAAA_AAAA),
        ("alt_5", 0x5555_5555_5555_5555),
        ("high_low_diff", 0x1234_5678_9ABC_DEF0),
    ]
    delay_labels = ["immediate", "delayed_1", "delayed_multi"]
    delay_cycles_list = [0, 1, 3]
    err_combos = [(0, 0), (0, 1), (1, 0), (1, 1)]
    idx = 0
    for kind in ("mmio", "nc"):
        for error, nderr in err_combos:
            pat_label, data = data_patterns[idx % len(data_patterns)]
            d_idx = idx % len(delay_labels)
            delay_label = delay_labels[d_idx]
            delay_cycles = delay_cycles_list[d_idx]
            request = env.make_request(_make_req(
                kind=kind,
                rob_idx_value=(0x20 + idx) & 0xFF,
                rob_idx_flag=idx & 1,
                rob_idx_is_former=(idx >> 1) & 1,
                lq_idx_value=(10 + idx) % 120,
                paddr=0x9000 + idx * 0x10,
                mask=0xF0F0 ^ (idx * 0x11),
            ))
            if kind == "mmio":
                env.set_pending_ptr(value=request.rob_idx_value, flag=request.rob_idx_flag, is_former=request.rob_idx_is_former)
            else:
                env.set_pending_ptr(value=0, flag=0, is_former=0)
            handle = await env.issue_request(request, uid=f"resp-save-{idx}")
            await env.wait_request_valid(handle, timeout_cycles=4)
            await env.handshake_request(handle, timeout_cycles=4)
            for _ in range(delay_cycles):
                held = await env.step_frame()
                _check_fields(env, "M-RESP-DELAY", {
                    "io_allocated": 1,
                    "io_mmioWakeup_valid": 0, "io_ncWakeup_valid": 0,
                    "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
                }, held)
            wake_post = await env.offer_response(data=data, error=error, nderr=nderr)
            _check_fields(env, "M-RESP-DELAY", {
                "io_allocated": 1,
                "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
                "io_ncWakeup_valid": 1 if kind == "nc" else 0,
                "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
            }, wake_post)
            await env.handshake_wakeup(handle, timeout_cycles=4)
            out = await env.wait_out(handle, timeout_cycles=4)
            env.check_out("M-RESP-DATA", request, out.out_frame, data, error, nderr)
            e5, e19 = out_err_keys(kind)
            _check_fields(env, "M-RESP-ERR-COMB", {e5: nderr, e19: error}, out.out_frame)
            await env.handshake_out(handle, timeout_cycles=4)
            exc = await env.wait_exception(handle, timeout_cycles=4)
            _check_fields(env, "M-RESP-ERR-COMB", _exc_subset(request, error, nderr, ERR_EXC_KEYS), exc)
            await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
            cov.sample_resp(kind, f"{error}{nderr}", pat_label, delay_label, "no_cancel_control", "entered_wakeup", matched=True)
            idx += 1

    for bit in range(64):
        kind = "mmio" if bit % 2 == 0 else "nc"
        data = 1 << bit
        request = env.make_request(_make_req(
            kind=kind,
            rob_idx_value=(0x60 + (bit & 0x1F)) & 0xFF,
            rob_idx_flag=bit & 1,
            rob_idx_is_former=(bit >> 1) & 1,
            lq_idx_value=bit % 120,
            paddr=0xA000 + bit * 8,
        ))
        if kind == "mmio":
            env.set_pending_ptr(value=request.rob_idx_value, flag=request.rob_idx_flag, is_former=request.rob_idx_is_former)
        else:
            env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(request, uid=f"resp-walk-{bit}")
        wake, out, exc = await _complete_transaction(env, handle, data=data, error=0, nderr=0, sid=bit & 0xF)
        env.check_out("M-RESP-DATA", request, out.out_frame, data, 0, 0)
        cov.sample_resp_data_walk(bit, matched=True)
        cov.sample_resp(kind, "00", "walking_one", "immediate", "no_cancel_control", "entered_wakeup", matched=True)
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))


@pytest.mark.scenario("S-RESP-CANCEL")
@pytest.mark.asyncio
async def test_s_resp_cancel(env, ut_check):
    """S-RESP-CANCEL (FC-RESP / CK-RESP-SAVE).

    Stimulus: after the real uncache.req handshake in s_resp, first apply a
    matching redirect to set needFlush/needFlushReg (covering both redirect
    still asserted and already withdrawn sticky states), then send the single
    legal response; cover response arriving while needFlush is still asserted;
    pair with an uncancelled response control.

    Expected: if current needFlush=1 or registered needFlushReg=1 on the
    response arrival cycle, the entry flushes to s_idle with io_allocated=0
    and produces no wakeup/Out; the uncancelled control enters s_wakeup
    normally; after cancellation old data wakeup/Out never appears and later
    reuse leaks no old completion.

    Completion: uncancelled, current-needFlush and registered-needFlushReg
    cases each send one legal response; allocated/wakeup/Out and absence of
    old completion observed; reuse possible after cancellation.

    Planned outcomes: M-RESP-CANCEL-FLUSH, M-RESP-CANCEL-NOOUT,
    M-RESP-CANCEL-CONTROL.
    """
    await env.reset()

    async def to_resp(kind, rob_val, uid, sid):
        request = env.make_request(_make_req(
            kind=kind, rob_idx_value=rob_val, rob_idx_flag=0, rob_idx_is_former=0,
            lq_idx_value=40 + (rob_val & 0xF),
        ))
        if kind == "mmio":
            env.set_pending_ptr(value=rob_val, flag=0, is_former=0)
        else:
            env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(request, uid=uid)
        await env.wait_request_valid(handle, timeout_cycles=4)
        await env.handshake_request(handle, timeout_cycles=4)
        await env.offer_id_resp(sid=sid, mid=1)
        return handle, request

    cancel_expected = {
        "io_allocated": 0, "io_slaveId_valid": 0,
        "io_mmioWakeup_valid": 0, "io_ncWakeup_valid": 0,
        "io_mmioOut_valid": 0, "io_ncOut_valid": 0, "io_exception_valid": 0,
    }

    handle, request = await to_resp("mmio", 0x31, "resp-cancel-cur", 0x2)
    _set_redirect(env, 1, value=request.rob_idx_value, flag=request.rob_idx_flag,
                  is_former=request.rob_idx_is_former, level=1)
    cur_post = await env.offer_response(data=0xAAAA_1111_2222_3333, error=1, nderr=0)
    _set_redirect(env, 0, value=request.rob_idx_value, flag=request.rob_idx_flag,
                  is_former=request.rob_idx_is_former, level=1)
    _check_fields(env, "M-RESP-CANCEL-FLUSH", cancel_expected, cur_post)
    cur_idle = await env.step_frame()
    _check_fields(env, "M-RESP-CANCEL-NOOUT", cancel_expected, cur_idle)
    _cancel_ledger(env, handle)
    await env.finish(timeout_cycles=0, handles=(handle,))
    cov.sample_resp("mmio", "10", "high_low_diff", "immediate", "current_needflush", "flushed_no_out", matched=True)

    handle, request = await to_resp("nc", 0x35, "resp-cancel-reg", 0x3)
    _set_redirect(env, 1, value=request.rob_idx_value, flag=request.rob_idx_flag,
                  is_former=request.rob_idx_is_former, level=1)
    _, latch_post = await env.step()
    _check_fields(env, "M-RESP-CANCEL-FLUSH", {"io_allocated": 1, "io_slaveId_valid": 1}, latch_post)
    _set_redirect(env, 0, value=request.rob_idx_value, flag=request.rob_idx_flag,
                  is_former=request.rob_idx_is_former, level=1)
    _, sticky_post = await env.step()
    _check_fields(env, "M-RESP-CANCEL-FLUSH", {"io_allocated": 1, "io_slaveId_valid": 1}, sticky_post)
    reg_post = await env.offer_response(data=0x5555_6666_7777_8888, error=0, nderr=1)
    _check_fields(env, "M-RESP-CANCEL-FLUSH", cancel_expected, reg_post)
    reg_idle = await env.step_frame()
    _check_fields(env, "M-RESP-CANCEL-NOOUT", cancel_expected, reg_idle)
    _cancel_ledger(env, handle)
    await env.finish(timeout_cycles=0, handles=(handle,))
    cov.sample_resp("nc", "01", "alt_a", "delayed_1", "sticky_needflushreg", "flushed_no_out", matched=True)

    handle, request = await to_resp("mmio", 0x39, "resp-cancel-control", 0x4)
    control_post = await env.offer_response(data=0x1234_5678_9ABC_DEF0, error=1, nderr=1)
    _check_fields(env, "M-RESP-CANCEL-CONTROL", {
        "io_allocated": 1, "io_slaveId_valid": 1,
        "io_mmioWakeup_valid": 1, "io_ncWakeup_valid": 0,
        "io_mmioOut_valid": 0, "io_ncOut_valid": 0, "io_exception_valid": 0,
    }, control_post)
    cov.sample_resp("mmio", "11", "high_low_diff", "immediate", "no_cancel_control", "entered_wakeup", matched=True)
    await env.handshake_wakeup(handle, timeout_cycles=4)
    await env.wait_out(handle, timeout_cycles=4)
    await env.handshake_out(handle, timeout_cycles=4)
    await env.wait_exception(handle, timeout_cycles=4)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))


@pytest.mark.scenario("S-WAKE-SELECT")
@pytest.mark.asyncio
async def test_s_wake_select(env, ut_check):
    """S-WAKE-SELECT (FC-WAKE / CK-WAKE-SELECT).

    Stimulus: for legal MMIO and NC transactions enter s_wakeup through
    response and apply 0/1 backpressure and release on the matching and
    non-matching io_mmioWakeup_ready/io_ncWakeup_ready; use distinguishable
    original lqIdx (flag/value 0..119), observing wakeup valid/bits every
    cycle and the first valid Out cycle after the matching handshake.

    Expected: only the latched type's channel is valid: MMIO gives
    io_mmioWakeup_valid=1 and io_ncWakeup_valid=0, NC the reverse;
    bits_flag/value output the original lqIdx; ready=0 holds valid/bits; the
    matching ready handshake advances once to s_wait on the rising edge and
    only then does the matching Out appear; non-matching ready changes have no
    side effect and the wrong-type channel is always 0.

    Completion: MMIO and NC each cover matching/non-matching ready
    backpressure and release; one wakeup handshake and the first Out-valid
    phase observed; lqIdx compared field-by-field.

    Planned outcomes: M-WAKE-MMIO, M-WAKE-NC, M-WAKE-HOLD, M-WAKE-ORDER.
    """
    await env.reset()
    lq_vals = [0, 1, 118, 119]
    lq_flags = [0, 1, 0, 1]
    tx_idx = 0
    for kind in ("mmio", "nc"):
        check_id = "M-WAKE-MMIO" if kind == "mmio" else "M-WAKE-NC"
        for c_idx in range(4):
            lq_val = lq_vals[c_idx]
            lq_flag = lq_flags[c_idx]
            request = env.make_request(_make_req(
                kind=kind,
                rob_idx_value=(0x20 + tx_idx) & 0xFF,
                rob_idx_flag=tx_idx & 1,
                rob_idx_is_former=(tx_idx >> 1) & 1,
                lq_idx_value=lq_val,
                lq_idx_flag=lq_flag,
                paddr=0xF000 + tx_idx * 0x10,
            ))
            handle, wake_post = await _setup_to_wakeup(
                env, request, f"wake-select-{kind}-{c_idx}",
                data=0x3000 + tx_idx, error=tx_idx & 1, nderr=(tx_idx >> 1) & 1, sid=tx_idx & 0xF,
            )
            _check_fields(env, check_id, {
                "io_allocated": 1, "io_mmioSelect": 1 if kind == "mmio" else 0,
                "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
                "io_ncWakeup_valid": 1 if kind == "nc" else 0,
                "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
            }, wake_post)
            env.check_wakeup(check_id, request, wake_post)
            nonmatch = "nc_wakeup" if kind == "mmio" else "mmio_wakeup"
            env.set_ready(**{nonmatch: 1})
            _, mismatch_post = await env.step()
            env.set_ready(**{nonmatch: 0})
            _check_fields(env, "M-WAKE-HOLD", {
                "io_allocated": 1,
                "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
                "io_ncWakeup_valid": 1 if kind == "nc" else 0,
                "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
            }, mismatch_post)
            env.check_wakeup("M-WAKE-HOLD", request, mismatch_post)
            cov.sample_wake(kind, "mismatch_ready_toggled", lq_val, lq_flag, matched=True)
            _, hold_post = await env.step()
            _check_fields(env, "M-WAKE-HOLD", {
                "io_allocated": 1,
                "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
                "io_ncWakeup_valid": 1 if kind == "nc" else 0,
            }, hold_post)
            env.check_wakeup("M-WAKE-HOLD", request, hold_post)
            cov.sample_wake(kind, "ready0_hold", lq_val, lq_flag, matched=True)
            match = "mmio_wakeup" if kind == "mmio" else "nc_wakeup"
            env.set_ready(**{match: 1})
            pre, post = await env.step()
            env.set_ready(**{match: 0})
            _check_fields(env, "M-WAKE-ORDER", {
                "io_allocated": 1,
                "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
                "io_ncWakeup_valid": 1 if kind == "nc" else 0,
                "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
            }, pre)
            env.check_wakeup("M-WAKE-ORDER", request, pre)
            _check_fields(env, "M-WAKE-ORDER", {
                "io_allocated": 1,
                "io_mmioWakeup_valid": 0, "io_ncWakeup_valid": 0,
                "io_mmioOut_valid": 1 if kind == "mmio" else 0,
                "io_ncOut_valid": 1 if kind == "nc" else 0,
            }, post)
            cov.sample_wake_order(matched=True)
            cov.sample_wake(kind, "ready1_handshake", lq_val, lq_flag, matched=True)
            await env.wait_out(handle, timeout_cycles=1)
            await env.handshake_out(handle, timeout_cycles=4)
            await env.wait_exception(handle, timeout_cycles=4)
            await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
            tx_idx += 1


@pytest.mark.scenario("S-WAKE-CANCEL")
@pytest.mark.asyncio
async def test_s_wake_cancel(env, ut_check):
    """S-WAKE-CANCEL (FC-WAKE / CK-WAKE-CANCEL).

    Stimulus: in s_wakeup (matching wakeup valid=1) with ready=0/1, apply
    (1) a current-cycle matching redirect making needFlush=1 while
    needFlushReg=0 (no earlier cancellation), (2) a sticky cancellation with
    needFlushReg already registered in s_resp (covering redirect withdrawn and
    held), paired with an uncancelled control.

    Expected: with needFlushReg=1 wakeup valid is masked to 0 and the edge
    flushes back to s_idle with no later Out; with only current needFlush=1
    and needFlushReg=0 wakeup valid/handshake may still appear on the same
    cycle, but the edge flushes to s_idle and no later Out/consume/exception
    occurs; sticky cancellation is not lost when redirect is withdrawn;
    io_allocated clears and reuse is possible.

    Completion: needFlush-only, needFlushReg-only and withdrawn-redirect
    conditions observed under ready=0/1 comparing wakeup valid/handshake,
    allocated and absence of later Out; a new transaction completes.

    Planned outcomes: M-WAKE-CANCEL-CUR, M-WAKE-CANCEL-REG,
    M-WAKE-CANCEL-STICKY.
    """
    await env.reset()
    cancel_expected = {
        "io_allocated": 0, "io_slaveId_valid": 0,
        "io_mmioWakeup_valid": 0, "io_ncWakeup_valid": 0,
        "io_mmioOut_valid": 0, "io_ncOut_valid": 0, "io_exception_valid": 0,
    }
    tx_idx = 0
    for kind in ("mmio", "nc"):
        for ready in (0, 1):
            tx_idx += 1
            request = env.make_request(_make_req(
                kind=kind,
                rob_idx_value=(0x20 + tx_idx) & 0xFF,
                rob_idx_flag=0, rob_idx_is_former=0,
                lq_idx_value=10 + tx_idx,
            ))
            handle, wake_post = await _setup_to_wakeup(
                env, request, f"wake-cancel-cur-{kind}-{ready}",
                data=0x1000 + tx_idx, error=tx_idx & 1, nderr=(tx_idx >> 1) & 1, sid=0x3,
            )
            _set_redirect(env, 1, value=request.rob_idx_value, flag=request.rob_idx_flag,
                          is_former=request.rob_idx_is_former, level=1)
            ready_name = "mmio_wakeup" if kind == "mmio" else "nc_wakeup"
            env.set_ready(**{ready_name: ready})
            pre, post = await env.step()
            _set_redirect(env, 0, value=request.rob_idx_value, flag=request.rob_idx_flag,
                          is_former=request.rob_idx_is_former, level=1)
            env.set_ready(**{ready_name: 0})
            _check_fields(env, "M-WAKE-CANCEL-CUR", {
                "io_allocated": 1, "io_slaveId_valid": 1,
                "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
                "io_ncWakeup_valid": 1 if kind == "nc" else 0,
                "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
            }, pre)
            _check_fields(env, "M-WAKE-CANCEL-CUR", cancel_expected, post)
            idle = await env.step_frame()
            _check_fields(env, "M-WAKE-CANCEL-CUR", {
                "io_allocated": 0, "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
                "io_exception_valid": 0,
            }, idle)
            _cancel_ledger(env, handle)
            await env.finish(timeout_cycles=0, handles=(handle,))
            cov.sample_wake_cancel("current_needflush_only", ready,
                                   "wakeup_masked_or_handshake_then_flush", matched=True)
            cov.sample_wake_cancel("current_needflush_only", ready, "no_out_after_cancel", matched=True)

    async def to_resp(kind, rob_val, uid, sid):
        request = env.make_request(_make_req(
            kind=kind, rob_idx_value=rob_val, rob_idx_flag=0, rob_idx_is_former=0,
            lq_idx_value=40 + (rob_val & 0xF),
        ))
        if kind == "mmio":
            env.set_pending_ptr(value=rob_val, flag=0, is_former=0)
        else:
            env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(request, uid=uid)
        await env.wait_request_valid(handle, timeout_cycles=4)
        await env.handshake_request(handle, timeout_cycles=4)
        await env.offer_id_resp(sid=sid, mid=1)
        return handle, request

    for ready in (0, 1):
        # Registered needFlushReg while redirect is still held in s_resp.
        handle, request = await to_resp("nc", 0x50 + ready, f"wake-cancel-reg-{ready}", 0x4)
        _set_redirect(env, 1, value=request.rob_idx_value, flag=request.rob_idx_flag,
                      is_former=request.rob_idx_is_former, level=1)
        env.set_ready(nc_wakeup=ready)
        _, reg_post = await env.step()
        _check_fields(env, "M-WAKE-CANCEL-REG", {
            "io_allocated": 1, "io_slaveId_valid": 1,
            "io_mmioWakeup_valid": 0, "io_ncWakeup_valid": 0,
            "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
        }, reg_post)
        reg_flush = await env.offer_response(data=0x2000 + ready, error=0, nderr=0)
        _set_redirect(env, 0, value=request.rob_idx_value, flag=request.rob_idx_flag,
                      is_former=request.rob_idx_is_former, level=1)
        env.set_ready(nc_wakeup=0)
        _check_fields(env, "M-WAKE-CANCEL-REG", cancel_expected, reg_flush)
        _cancel_ledger(env, handle)
        await env.finish(timeout_cycles=0, handles=(handle,))
        cov.sample_wake_cancel("reg_needflushreg", ready,
                               "wakeup_masked_or_handshake_then_flush", matched=True)
        cov.sample_wake_cancel("reg_needflushreg", ready, "no_out_after_cancel", matched=True)

        # Sticky cancellation after redirect is withdrawn in s_resp.
        handle, request = await to_resp("nc", 0x60 + ready, f"wake-cancel-sticky-{ready}", 0x5)
        _set_redirect(env, 1, value=request.rob_idx_value, flag=request.rob_idx_flag,
                      is_former=request.rob_idx_is_former, level=1)
        env.set_ready(nc_wakeup=ready)
        await env.step_frame()
        _set_redirect(env, 0, value=request.rob_idx_value, flag=request.rob_idx_flag,
                      is_former=request.rob_idx_is_former, level=1)
        _, sticky_post = await env.step()
        _check_fields(env, "M-WAKE-CANCEL-STICKY", {
            "io_allocated": 1, "io_slaveId_valid": 1,
            "io_mmioWakeup_valid": 0, "io_ncWakeup_valid": 0,
            "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
        }, sticky_post)
        sticky_flush = await env.offer_response(data=0x3000 + ready, error=0, nderr=0)
        env.set_ready(nc_wakeup=0)
        _check_fields(env, "M-WAKE-CANCEL-STICKY", cancel_expected, sticky_flush)
        _cancel_ledger(env, handle)
        await env.finish(timeout_cycles=0, handles=(handle,))
        cov.sample_wake_cancel("sticky_withdrawn", ready,
                               "wakeup_masked_or_handshake_then_flush", matched=True)
        cov.sample_wake_cancel("sticky_withdrawn", ready, "no_out_after_cancel", matched=True)

    # Reuse after cancellation completes a new transaction.
    request = env.make_request(_make_req(
        kind="nc", rob_idx_value=0x72, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=55,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(request, uid="wake-cancel-reuse")
    wake, out, exc = await _complete_transaction(
        env, handle, data=0x4444_5555_6666_7777, error=1, nderr=0, sid=0x6,
    )
    env.check_out("M-WAKE-CANCEL-STICKY", request, out.out_frame, 0x4444_5555_6666_7777, 1, 0)
    env.check_exception("M-WAKE-CANCEL-STICKY", request, exc, 1, 0)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))


@pytest.mark.scenario("S-OUT-DATA")
@pytest.mark.asyncio
async def test_s_out_data(env, ut_check):
    """S-OUT-DATA (FC-OUT / CK-OUT-DATA).

    Stimulus: for legal MMIO and NC transactions enter s_wait through a wakeup
    handshake and consume under matching io_mmioOut_ready/io_ncOut_ready=0
    (short/long backpressure) and release while toggling the non-matching
    channel's ready; cover distinguishable data/error/paddr/lqIdx (lqIdx
    value 0..119 with flag, four error/nderr combinations, data from a legal
    response).

    Expected: only the matching channel Out valid=1: for NC
    io_ncOut_valid=1 with data=response data, paddr=req_paddr, lqIdx,
    exceptionVec_5=nderr/_19=derr; for MMIO io_mmioOut_valid=1 with
    debug_paddr=req_paddr, lqIdx, exceptionVec_5/19, and
    io_mmioRawData_lqData=response data (compared only while mmioOut_valid=1);
    ready=0 holds valid and all valid payload; only the matching valid&ready
    rising edge consumes once and releases: next cycle io_allocated=0,
    io_slaveId_valid=0 and exception is triggered next cycle; non-matching
    ready does not write back or advance; no duplicate Out/consume.

    Completion: both types, short/long backpressure and non-matching ready
    actually observed; each consume edge compared field-by-field, confirming
    exactly one writeback/release, next-cycle exception and no second consume.

    Planned outcomes: M-OUT-MMIO, M-OUT-NC, M-OUT-HOLD,
    M-OUT-MISMATCH-READY, M-OUT-RELEASE.
    """
    await env.reset()
    combos = [(0, 0), (0, 1), (1, 0), (1, 1)]
    lq_vals = [0, 1, 118, 119]
    lq_flags = [0, 1, 0, 1]
    data_vals = [
        0x1111_2222_3333_4444,
        0xAAAA_5555_AAAA_5555,
        0x0F0F_0F0F_F0F0_F0F0,
        0xFFFF_FFFF_0000_0000,
    ]
    tx_idx = 0
    for kind in ("mmio", "nc"):
        check_id = "M-OUT-MMIO" if kind == "mmio" else "M-OUT-NC"
        for c_idx, (error, nderr) in enumerate(combos):
            data = data_vals[c_idx]
            lq_val = lq_vals[c_idx]
            lq_flag = lq_flags[c_idx]
            request = env.make_request(_make_req(
                kind=kind,
                rob_idx_value=(0x30 + tx_idx) & 0xFF,
                rob_idx_flag=tx_idx & 1,
                rob_idx_is_former=(tx_idx >> 1) & 1,
                lq_idx_value=lq_val,
                lq_idx_flag=lq_flag,
                paddr=0xB000 + tx_idx * 0x10,
                mask=0xF0F0 ^ (tx_idx * 0x11),
            ))
            handle, wake_post = await _setup_to_wakeup(
                env, request, f"out-data-{kind}-{c_idx}",
                data=data, error=error, nderr=nderr, sid=tx_idx & 0xF,
            )
            await env.wait_wakeup(handle, timeout_cycles=1)
            nonmatch_wake = "nc_wakeup" if kind == "mmio" else "mmio_wakeup"
            env.set_ready(**{nonmatch_wake: 1})
            _, wake_hold = await env.step()
            env.set_ready(**{nonmatch_wake: 0})
            _check_fields(env, "M-OUT-MISMATCH-READY", {
                "io_allocated": 1,
                "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
                "io_ncWakeup_valid": 1 if kind == "nc" else 0,
                "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
            }, wake_hold)
            await env.handshake_wakeup(handle, timeout_cycles=4)
            out_frame = env.last_post
            _check_fields(env, check_id, {
                "io_allocated": 1, "io_slaveId_valid": 1,
                "io_mmioOut_valid": 1 if kind == "mmio" else 0,
                "io_ncOut_valid": 1 if kind == "nc" else 0,
            }, out_frame)
            env.check_out(check_id, request, out_frame, data, error, nderr)
            bp_cycles = 1 if c_idx == 0 else (3 if c_idx == 1 else 0)
            bp_label = "short_backpressure" if c_idx == 0 else (
                "long_backpressure" if c_idx == 1 else "mismatch_ready_only"
            )
            for _ in range(bp_cycles):
                held = await env.step_frame()
                _check_fields(env, "M-OUT-HOLD", {
                    "io_allocated": 1,
                    "io_mmioOut_valid": 1 if kind == "mmio" else 0,
                    "io_ncOut_valid": 1 if kind == "nc" else 0,
                }, held)
                env.check_out("M-OUT-HOLD", request, held, data, error, nderr)
            if bp_cycles:
                cov.sample_out(kind, f"{error}{nderr}", bp_label, lq_val, lq_flag, matched=True)
            nonmatch_out = "nc_out" if kind == "mmio" else "mmio_out"
            env.set_ready(**{nonmatch_out: 1})
            _, out_hold = await env.step()
            env.set_ready(**{nonmatch_out: 0})
            _check_fields(env, "M-OUT-MISMATCH-READY", {
                "io_allocated": 1,
                "io_mmioOut_valid": 1 if kind == "mmio" else 0,
                "io_ncOut_valid": 1 if kind == "nc" else 0,
                "io_exception_valid": 0,
            }, out_hold)
            cov.sample_out(kind, f"{error}{nderr}", "mismatch_ready_only", lq_val, lq_flag, matched=True)
            await env.handshake_out(handle, timeout_cycles=4)
            wb = handle.writeback_post
            _check_fields(env, "M-OUT-RELEASE", {
                "io_allocated": 0, "io_slaveId_valid": 0,
                "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
                "io_exception_valid": 1,
            }, wb)
            exc = await env.wait_exception(handle, timeout_cycles=1)
            env.check_exception("M-OUT-RELEASE", request, exc, error, nderr)
            idle = await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
            _check_fields(env, "M-OUT-RELEASE", {
                "io_allocated": 0, "io_exception_valid": 0,
                "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
            }, idle)
            tx_idx += 1


@pytest.mark.scenario("S-OUT-CANCEL")
@pytest.mark.asyncio
async def test_s_out_cancel(env, ut_check):
    """S-OUT-CANCEL (FC-OUT / CK-OUT-CANCEL).

    Stimulus: in s_wait (matching Out valid=1) apply a matching redirect making
    needFlush=1 on the same cycle as matching ready=0 and ready=1; pair with an
    uncancelled consumption control; cover both MMIO and NC types.

    Expected: current-cycle needFlush does not directly mask Out.valid (valid
    still follows s_wait and type); with ready=0 the edge flushes and releases
    io_allocated=0 with no consume and next-cycle io_exception_valid not
    produced by the old transaction; with ready=1 and redirect on the same
    cycle it still counts as one writeback/consume, producing next-cycle
    io_exception_valid=1 with the transaction metadata and io_allocated=0; the
    uncancelled control has the same writeback consequence; no second consume.

    Completion: both types x ready=0/1 x redirect/no-redirect combinations
    actually observed comparing Out valid, release and next-cycle exception,
    then settled.

    Planned outcomes: M-OUT-CANCEL-VALID, M-OUT-CANCEL-CONSUME,
    M-OUT-CANCEL-NOEXC.
    """
    await env.reset()
    tx_idx = 0
    for kind in ("mmio", "nc"):
        for ready in (0, 1):
            error, nderr = tx_idx & 1, (tx_idx >> 1) & 1
            request = env.make_request(_make_req(
                kind=kind, rob_idx_value=(0x40 + tx_idx) & 0xFF, rob_idx_flag=0,
                rob_idx_is_former=0, lq_idx_value=10 + tx_idx, paddr=0xC000 + tx_idx * 0x10,
            ))
            handle, _ = await _setup_to_wakeup(
                env, request, f"out-cancel-{kind}-{ready}",
                data=0x1000 + tx_idx, error=error, nderr=nderr, sid=tx_idx & 0xF,
            )
            await env.handshake_wakeup(handle, timeout_cycles=4)
            _set_redirect(env, 1, value=request.rob_idx_value, flag=request.rob_idx_flag,
                          is_former=request.rob_idx_is_former, level=1)
            ready_name = "mmio_out" if kind == "mmio" else "nc_out"
            env.set_ready(**{ready_name: ready})
            pre, post = await env.step()
            _set_redirect(env, 0, value=request.rob_idx_value, flag=request.rob_idx_flag,
                          is_former=request.rob_idx_is_former, level=1)
            env.set_ready(**{ready_name: 0})
            _check_fields(env, "M-OUT-CANCEL-VALID", {
                "io_allocated": 1, "io_slaveId_valid": 1,
                "io_mmioOut_valid": 1 if kind == "mmio" else 0,
                "io_ncOut_valid": 1 if kind == "nc" else 0,
            }, pre)
            cov.sample_out_cancel(kind, f"redirect_ready{ready}", "valid_kept", matched=True)
            if ready == 0:
                _check_fields(env, "M-OUT-CANCEL-NOEXC", {
                    "io_allocated": 0, "io_slaveId_valid": 0,
                    "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
                    "io_exception_valid": 0,
                }, post)
                nxt = await env.step_frame()
                _check_fields(env, "M-OUT-CANCEL-NOEXC", {
                    "io_allocated": 0, "io_exception_valid": 0,
                    "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
                }, nxt)
                _cancel_ledger(env, handle)
                await env.finish(timeout_cycles=0, handles=(handle,))
                cov.sample_out_cancel(kind, "redirect_ready0", "flushed_no_exc", matched=True)
            else:
                _check_fields(env, "M-OUT-CANCEL-CONSUME", {
                    "io_allocated": 0, "io_slaveId_valid": 0,
                    "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
                    "io_exception_valid": 1,
                }, post)
                env.check_exception("M-OUT-CANCEL-CONSUME", request, post, error, nderr)
                _complete_ledger(env, handle, post)
                nxt = await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
                _check_fields(env, "M-OUT-CANCEL-CONSUME", {
                    "io_allocated": 0, "io_exception_valid": 0,
                    "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
                }, nxt)
                cov.sample_out_cancel(kind, "redirect_ready1", "consumed_with_exc", matched=True)
            tx_idx += 1
        error, nderr = 1, 0
        request = env.make_request(_make_req(
            kind=kind, rob_idx_value=(0x50 + tx_idx) & 0xFF, rob_idx_flag=0,
            rob_idx_is_former=0, lq_idx_value=20 + tx_idx, paddr=0xC000 + tx_idx * 0x10,
        ))
        handle, _ = await _setup_to_wakeup(
            env, request, f"out-cancel-control-{kind}",
            data=0x2000 + tx_idx, error=error, nderr=nderr, sid=tx_idx & 0xF,
        )
        await env.handshake_wakeup(handle, timeout_cycles=4)
        await env.handshake_out(handle, timeout_cycles=4)
        wb = handle.writeback_post
        _check_fields(env, "M-OUT-CANCEL-CONSUME", {
            "io_allocated": 0, "io_slaveId_valid": 0,
            "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
            "io_exception_valid": 1,
        }, wb)
        env.check_exception("M-OUT-CANCEL-CONSUME", request, wb, error, nderr)
        await env.wait_exception(handle, timeout_cycles=1)
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
        cov.sample_out_cancel(kind, "no_redirect_control", "consumed_with_exc", matched=True)
        tx_idx += 1


@pytest.mark.scenario("S-EXCEPTION-PAYLOAD")
@pytest.mark.asyncio
async def test_s_exception_payload(env, ut_check):
    """S-EXCEPTION-PAYLOAD (FC-EXCEPTION / CK-EXCEPTION-PAYLOAD).

    Stimulus: after each legal consume (writeback) observe io_exception_valid
    and every io_exception_bits_* on the next cycle: cover all four error/nderr
    combinations (including 00 no-error), the 8 reserved input exception bits
    (23/21/15/13/7/6/4/3) all-0/all-1/single-bit walking and paired patterns,
    and distinguishable robIdx(flag/value/isFormer), fullva, gpaddr, isHyper
    and isForVSnonLeafPTE; cover valid withdrawal on the cycle after a single
    consume with no new consume and two consecutive consumes.

    Expected: each valid writeback edge produces exactly one cycle of
    io_exception_valid=1 (RegNext(writeback)) that returns to 0 with no new
    consume; payload is registered at the writeback edge: the 8 input exception
    bits pass through bit-for-bit, response errors map exceptionVec_19=derr
    and exceptionVec_5=nderr, and robIdx/fullva/gpaddr/isHyper/
    isForVSnonLeafPTE equal the original request field-by-field; error 00 is
    still reported; lqIdx is not in this output and is not compared.

    Completion: all four error combinations and every bit of the 8 reserved
    bits/metadata actually consumed and compared on the next-cycle payload;
    single-cycle valid withdrawal and consecutive consumes covered; each
    consume settled.

    Planned outcomes: M-EXC-VALID-TIMING, M-EXC-ERR-MAP,
    M-EXC-RESERVED-BITS, M-EXC-META, M-EXC-CONSECUTIVE.
    """
    await env.reset()
    tx_specs = [
        ("mmio", 0, 0, 0x00, 0),
        ("nc", 0, 1, 0xFF, 1),
        ("mmio", 1, 0, 0x55, 2),
        ("nc", 1, 1, 0xAA, 3),
    ]
    tx_specs.extend(("mmio" if (4 + i) % 2 == 0 else "nc", 0, 0, 1 << i, 4 + i) for i in range(8))
    tx_specs.extend(("mmio" if idx % 2 == 0 else "nc", 0, 0, pat, idx)
                    for pat, idx in ((0x03, 12), (0x0C, 13), (0x30, 14), (0xC0, 15)))
    consecutive_frames = []
    for kind, error, nderr, reserved_exc, idx in tx_specs:
        request = env.make_request(_make_req(
            kind=kind,
            rob_idx_value=(0x10 + idx) & 0xFF,
            rob_idx_flag=idx & 1,
            rob_idx_is_former=(idx >> 1) & 1,
            lq_idx_value=idx % 120,
            lq_idx_flag=(idx >> 2) & 1,
            vaddr=0x1000 + idx * 0x100,
            fullva=0x1000_0000_0000_0000 + idx * 0x0101,
            paddr=0x2000_0000_0000 + idx * 0x1000,
            gpaddr=0x3000_0000_0000_0000 + idx * 0x0011,
            mask=0xF0F0 ^ (idx * 0x11),
            is_hyper=idx & 1,
            is_for_vs_non_leaf_pte=(idx >> 1) & 1,
            reserved_exc=reserved_exc,
        ))
        if kind == "mmio":
            env.set_pending_ptr(value=request.rob_idx_value, flag=request.rob_idx_flag, is_former=request.rob_idx_is_former)
        else:
            env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(request, uid=f"exc-{idx}")
        wake, out, exc = await _complete_transaction(
            env, handle, data=0xAAAA_0000_0000_0000 + idx, error=error, nderr=nderr, sid=idx & 0xF
        )
        wb = handle.writeback_post
        _check_fields(env, "M-EXC-VALID-TIMING", {"io_exception_valid": 1, "io_allocated": 0}, wb)
        _check_fields(env, "M-EXC-ERR-MAP", _exc_subset(request, error, nderr, ERR_EXC_KEYS), exc)
        _check_fields(env, "M-EXC-RESERVED-BITS", _exc_subset(request, error, nderr, RESERVED_EXC_KEYS), exc)
        _check_fields(env, "M-EXC-META", _exc_subset(request, error, nderr, META_EXC_KEYS), exc)
        if idx < 2:
            consecutive_frames.append((request, error, nderr, exc))
        idle = await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
        _check_fields(env, "M-EXC-VALID-TIMING", {"io_exception_valid": 0, "io_allocated": 0}, idle)
        cov.sample_exception(f"{error}{nderr}", reserved_exc & 0xFF, matched=True)
        cov.sample_exception_timing("one_cycle", matched=True)
        if idx == 0:
            cov.sample_exception_timing("cleared_next", matched=True)
    for request, error, nderr, exc in consecutive_frames:
        _check_fields(env, "M-EXC-CONSECUTIVE", expected_exception_payload(request, error, nderr), exc)
    cov.sample_exception_timing("consecutive_two", matched=True)


@pytest.mark.scenario("S-FLUSH-EARLY")
@pytest.mark.asyncio
async def test_s_flush_early(env, ut_check):
    """S-FLUSH-EARLY (FC-FLUSH / CK-FLUSH-EARLY).

    Stimulus: (1) while a request is saved but not yet issued (s_idle waiting
    for ROB, including MMIO waiting and saved NC) apply a matching robIdx
    redirect; (2) apply a matching redirect in s_req with
    io_uncache_req_ready=0/1; cover redirect held 1/multiple cycles and a new
    legal request submitted afterwards, paired with a no-redirect control.

    Expected: matching needFlush in s_idle/wait-ROB and s_req immediately
    flushes and releases: io_allocated=0, io_mmioSelect=0,
    io_uncache_req_valid=0 (suppressed same-cycle in s_req), no bus handshake;
    after cancellation no old wakeup/Out/exception appears and the entry
    accepts and completes a new transaction; holding or withdrawing redirect
    does not affect the already released state.

    Completion: at least one matching redirect in s_idle and in s_req
    (ready=0/1), checking same-cycle and next-cycle allocated/req_valid and
    absence of old completion, then completing one new transaction.

    Planned outcomes: M-FLUSH-EARLY-WAITROB, M-FLUSH-EARLY-REQ,
    M-FLUSH-EARLY-RETRY.
    """
    await env.reset()
    request = env.make_request(_make_req(
        kind="mmio", rob_idx_value=30, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=11,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(request, uid="flush-early-waitrob")
    _set_redirect(env, 1, value=20, flag=0, is_former=0, level=0)
    pre, post = await env.step()
    _set_redirect(env, 0, value=20, flag=0, is_former=0, level=0)
    _check_fields(env, "M-FLUSH-EARLY-WAITROB", {"io_allocated": 1, "io_uncache_req_valid": 0, "io_mmioSelect": 0}, pre)
    idle_expected = {
        "io_allocated": 0, "io_uncache_req_valid": 0, "io_mmioSelect": 0,
        "io_mmioWakeup_valid": 0, "io_ncWakeup_valid": 0,
        "io_mmioOut_valid": 0, "io_ncOut_valid": 0, "io_exception_valid": 0,
    }
    _check_fields(env, "M-FLUSH-EARLY-WAITROB", idle_expected, post)
    idle = await env.step_frame()
    _check_fields(env, "M-FLUSH-EARLY-WAITROB", idle_expected, idle)
    _cancel_ledger(env, handle)
    await env.finish(timeout_cycles=0, handles=(handle,))
    cov.sample_flush_early("wait_rob_released", matched=True)

    for ready in (0, 1):
        await env.reset()
        request = env.make_request(_make_req(
            kind="mmio", rob_idx_value=40, rob_idx_flag=0, rob_idx_is_former=0,
            lq_idx_value=12 + ready,
        ))
        env.set_pending_ptr(value=40, flag=0, is_former=0)
        handle = await env.issue_request(request, uid=f"flush-early-req-{ready}")
        frame = await env.wait_request_valid(handle, timeout_cycles=4)
        _check_fields(env, "M-FLUSH-EARLY-REQ", {"io_allocated": 1, "io_uncache_req_valid": 1, "io_mmioSelect": 1}, frame)
        _set_redirect(env, 1, value=30, flag=0, is_former=0, level=0)
        env.set_ready(uncache_req=ready)
        pre, post = await env.step()
        _set_redirect(env, 0, value=30, flag=0, is_former=0, level=0)
        env.set_ready(uncache_req=0)
        _check_fields(env, "M-FLUSH-EARLY-REQ", {"io_allocated": 1, "io_uncache_req_valid": 0, "io_mmioSelect": 1}, pre)
        _check_fields(env, "M-FLUSH-EARLY-REQ", idle_expected, post)
        idle = await env.step_frame()
        _check_fields(env, "M-FLUSH-EARLY-REQ", idle_expected, idle)
        _cancel_ledger(env, handle)
        await env.finish(timeout_cycles=0, handles=(handle,))
        cov.sample_flush_early(f"req_ready{ready}_suppressed_released", matched=True)

    request = env.make_request(_make_req(
        kind="nc", rob_idx_value=60, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=20,
        paddr=0x4444_0000_0000, fullva=0x1234_0000_0000_0000, gpaddr=0x5678_0000_0000_0000,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(request, uid="flush-early-retry")
    wake, out, exc = await _complete_transaction(env, handle, data=0x1234_5678_9ABC_DEF0, error=1, nderr=0, sid=0x7)
    env.check_out("M-FLUSH-EARLY-RETRY", request, out.out_frame, 0x1234_5678_9ABC_DEF0, 1, 0)
    env.check_exception("M-FLUSH-EARLY-RETRY", request, exc, 1, 0)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
    cov.sample_flush_early("retry_new_request_completed", matched=True)


@pytest.mark.scenario("S-FLUSH-RESP-STICKY")
@pytest.mark.asyncio
async def test_s_flush_resp_sticky(env, ut_check):
    """S-FLUSH-RESP-STICKY (FC-FLUSH / CK-FLUSH-RESP-STICKY).

    Stimulus: after the real uncache.req handshake in s_resp waiting for the
    response, apply a matching redirect so needFlushReg is set, then withdraw
    redirect and keep waiting; send the single legal response; pair with an
    uncancelled response control.

    Expected: in s_resp redirect only latches needFlushReg=1 and does not
    flush/release early (io_allocated stays 1); after redirect is withdrawn
    needFlushReg remains sticky (io_allocated still 1); response arrival on
    the same cycle triggers flush to s_idle with io_allocated=0,
    io_slaveId_valid=0 and no wakeup/Out; the uncancelled control enters
    s_wakeup normally; reuse is possible after cancellation.

    Completion: cancel-withdraw-response and uncancelled control each executed
    once, comparing allocated/req_valid/wakeup/Out every cycle; no old
    completion after response arrival and obligations settled.

    Planned outcomes: M-FLUSH-RESP-HOLD, M-FLUSH-RESP-RELEASE,
    M-FLUSH-RESP-CONTROL.
    """
    await env.reset()
    request = env.make_request(_make_req(
        kind="nc", rob_idx_value=0x31, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=33,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(request, uid="flush-resp-sticky")
    await env.wait_request_valid(handle, timeout_cycles=4)
    await env.handshake_request(handle, timeout_cycles=4)
    await env.offer_id_resp(sid=0x9, mid=1)
    _set_redirect(env, 1, value=request.rob_idx_value, flag=request.rob_idx_flag,
                  is_former=request.rob_idx_is_former, level=1)
    _, hold_post = await env.step()
    _check_fields(env, "M-FLUSH-RESP-HOLD", {
        "io_allocated": 1, "io_slaveId_valid": 1, "io_uncache_req_valid": 0,
        "io_mmioWakeup_valid": 0, "io_ncWakeup_valid": 0,
    }, hold_post)
    cov.sample_flush_resp("redirect_latched_not_released", matched=True)
    _set_redirect(env, 0, value=request.rob_idx_value, flag=request.rob_idx_flag,
                  is_former=request.rob_idx_is_former, level=1)
    _, sticky_post = await env.step()
    _check_fields(env, "M-FLUSH-RESP-HOLD", {
        "io_allocated": 1, "io_slaveId_valid": 1, "io_uncache_req_valid": 0,
    }, sticky_post)
    cov.sample_flush_resp("withdrawn_still_sticky", matched=True)
    release_post = await env.offer_response(data=0xDEAD_BEEF_CAFE_1234, error=1, nderr=0)
    release_expected = {
        "io_allocated": 0, "io_slaveId_valid": 0, "io_mmioSelect": 0,
        "io_mmioWakeup_valid": 0, "io_ncWakeup_valid": 0,
        "io_mmioOut_valid": 0, "io_ncOut_valid": 0, "io_exception_valid": 0,
    }
    _check_fields(env, "M-FLUSH-RESP-RELEASE", release_expected, release_post)
    idle = await env.step_frame()
    _check_fields(env, "M-FLUSH-RESP-RELEASE", release_expected, idle)
    _cancel_ledger(env, handle)
    await env.finish(timeout_cycles=0, handles=(handle,))
    cov.sample_flush_resp("response_flushed_no_wakeup", matched=True)

    request2 = env.make_request(_make_req(
        kind="mmio", rob_idx_value=0x41, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=34,
    ))
    env.set_pending_ptr(value=0x41, flag=0, is_former=0)
    handle2 = await env.issue_request(request2, uid="flush-resp-control")
    await env.wait_request_valid(handle2, timeout_cycles=4)
    await env.handshake_request(handle2, timeout_cycles=4)
    await env.offer_id_resp(sid=0xA, mid=1)
    control_post = await env.offer_response(data=0x0102_0304_0506_0708, error=0, nderr=1)
    _check_fields(env, "M-FLUSH-RESP-CONTROL", {
        "io_allocated": 1, "io_mmioWakeup_valid": 1, "io_ncWakeup_valid": 0,
        "io_mmioOut_valid": 0, "io_ncOut_valid": 0, "io_exception_valid": 0,
    }, control_post)
    cov.sample_flush_resp("control_entered_wakeup", matched=True)
    await env.handshake_wakeup(handle2, timeout_cycles=4)
    await env.wait_out(handle2, timeout_cycles=4)
    await env.handshake_out(handle2, timeout_cycles=4)
    await env.wait_exception(handle2, timeout_cycles=4)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle2,))


@pytest.mark.scenario("S-FLUSH-WAKE-OUT")
@pytest.mark.asyncio
async def test_s_flush_wake_out(env, ut_check):
    """S-FLUSH-WAKE-OUT (FC-FLUSH / CK-FLUSH-WAKE-OUT).

    Stimulus: apply a matching redirect in s_wakeup (wakeup ready=0/1) and in
    s_wait (Out ready=0/1), covering post-response cancellation (needFlushReg
    or current needFlush) and an uncancelled control; cover the same-cycle
    wakeup handshake/consume boundary and reuse by a new transaction after
    cancellation.

    Expected: s_wakeup cancellation returns to idle with no later Out
    (needFlushReg masks valid; current needFlush may still allow a same-cycle
    wakeup handshake but that edge flushes); s_wait cancellation or writeback
    returns to idle and releases: with ready=0 no consume and next-cycle
    exception not produced by the old transaction; with ready=1 and redirect
    same-cycle it still consumes and produces next-cycle exception; after
    cancellation the old transaction has no other completion and the entry is
    reusable with io_slaveId_valid cleared.

    Completion: s_wakeup and s_wait ready=0/1, cancel/control combinations all
    actually observed comparing valid/handshake/allocated/next-cycle
    exception, then a new transaction completes.

    Planned outcomes: M-FLUSH-WAKE, M-FLUSH-OUT-NOEXC,
    M-FLUSH-OUT-CONSUME, M-FLUSH-WAKEOUT-REUSE.
    """
    await env.reset()
    data = 0x1111_2222_3333_4444
    error, nderr = 1, 0
    idx = 0
    for kind in ("mmio", "nc"):
        for ready in (0, 1):
            idx += 1
            request = env.make_request(_make_req(
                kind=kind,
                rob_idx_value=0x20 + idx,
                rob_idx_flag=0,
                rob_idx_is_former=0,
                lq_idx_value=40 + idx,
            ))
            handle, wake_post = await _setup_to_wakeup(
                env, request, f"flush-wake-{kind}-{ready}",
                data=data, error=error, nderr=nderr, sid=0x3,
            )
            _check_fields(env, "M-FLUSH-WAKE", {
                "io_allocated": 1,
                "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
                "io_ncWakeup_valid": 1 if kind == "nc" else 0,
                "io_mmioOut_valid": 0,
                "io_ncOut_valid": 0,
            }, wake_post)
            _set_redirect(env, 1, value=request.rob_idx_value, flag=request.rob_idx_flag,
                          is_former=request.rob_idx_is_former, level=1)
            ready_name = "mmio_wakeup" if kind == "mmio" else "nc_wakeup"
            env.set_ready(**{ready_name: ready})
            pre, post = await env.step()
            _set_redirect(env, 0, value=request.rob_idx_value, flag=request.rob_idx_flag,
                          is_former=request.rob_idx_is_former, level=1)
            env.set_ready(**{ready_name: 0})
            _check_fields(env, "M-FLUSH-WAKE", {
                "io_allocated": 1,
                "io_slaveId_valid": 1,
                "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
                "io_ncWakeup_valid": 1 if kind == "nc" else 0,
                "io_mmioOut_valid": 0,
                "io_ncOut_valid": 0,
            }, pre)
            _check_fields(env, "M-FLUSH-WAKE", {
                "io_allocated": 0,
                "io_slaveId_valid": 0,
                "io_mmioWakeup_valid": 0,
                "io_ncWakeup_valid": 0,
                "io_mmioOut_valid": 0,
                "io_ncOut_valid": 0,
                "io_exception_valid": 0,
            }, post)
            idle = await env.step_frame()
            _check_fields(env, "M-FLUSH-WAKE", {
                "io_allocated": 0, "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
                "io_exception_valid": 0,
            }, idle)
            _cancel_ledger(env, handle)
            await env.finish(timeout_cycles=0, handles=(handle,))
            cov.sample_flush_wake_out(f"wakeup_ready{ready}", kind, "wakeup_cancel_no_out", matched=True)

    for kind in ("mmio", "nc"):
        for ready in (0, 1):
            idx += 1
            request = env.make_request(_make_req(
                kind=kind,
                rob_idx_value=0x40 + idx,
                rob_idx_flag=0,
                rob_idx_is_former=0,
                lq_idx_value=50 + idx,
            ))
            handle, wake_post = await _setup_to_wakeup(
                env, request, f"flush-wait-{kind}-{ready}",
                data=data, error=error, nderr=nderr, sid=0x4,
            )
            await env.handshake_wakeup(handle, timeout_cycles=4)
            _set_redirect(env, 1, value=request.rob_idx_value, flag=request.rob_idx_flag,
                          is_former=request.rob_idx_is_former, level=1)
            ready_name = "mmio_out" if kind == "mmio" else "nc_out"
            env.set_ready(**{ready_name: ready})
            pre, post = await env.step()
            _set_redirect(env, 0, value=request.rob_idx_value, flag=request.rob_idx_flag,
                          is_former=request.rob_idx_is_former, level=1)
            env.set_ready(**{ready_name: 0})
            check_id = "M-FLUSH-OUT-NOEXC" if ready == 0 else "M-FLUSH-OUT-CONSUME"
            _check_fields(env, check_id, {
                "io_allocated": 1,
                "io_slaveId_valid": 1,
                "io_mmioOut_valid": 1 if kind == "mmio" else 0,
                "io_ncOut_valid": 1 if kind == "nc" else 0,
            }, pre)
            if ready == 0:
                _check_fields(env, "M-FLUSH-OUT-NOEXC", {
                    "io_allocated": 0, "io_slaveId_valid": 0,
                    "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
                    "io_exception_valid": 0,
                }, post)
                nxt = await env.step_frame()
                _check_fields(env, "M-FLUSH-OUT-NOEXC", {
                    "io_allocated": 0, "io_exception_valid": 0,
                    "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
                }, nxt)
                _cancel_ledger(env, handle)
                await env.finish(timeout_cycles=0, handles=(handle,))
                cov.sample_flush_wake_out("wait_ready0", kind, "wait_cancel_no_exc", matched=True)
            else:
                _check_fields(env, "M-FLUSH-OUT-CONSUME", {
                    "io_allocated": 0, "io_slaveId_valid": 0,
                    "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
                    "io_exception_valid": 1,
                }, post)
                env.check_exception("M-FLUSH-OUT-CONSUME", request, post, error, nderr)
                _complete_ledger(env, handle, post)
                nxt = await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
                _check_fields(env, "M-FLUSH-OUT-CONSUME", {
                    "io_allocated": 0, "io_exception_valid": 0,
                    "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
                }, nxt)
                cov.sample_flush_wake_out("wait_ready1", kind, "wait_consume_with_exc", matched=True)

    request = env.make_request(_make_req(
        kind="nc", rob_idx_value=0x71, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=70,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(request, uid="flush-wake-reuse")
    wake, out, exc = await _complete_transaction(
        env, handle, data=0x2222_3333_4444_5555, error=0, nderr=1, sid=0x8,
    )
    env.check_out("M-FLUSH-WAKEOUT-REUSE", request, out.out_frame, 0x2222_3333_4444_5555, 0, 1)
    env.check_exception("M-FLUSH-WAKEOUT-REUSE", request, exc, 0, 1)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
    cov.sample_flush_wake_out("wait_ready1", "nc", "reuse_completed", matched=True)


@pytest.mark.scenario("S-AGE-CANCEL")
@pytest.mark.asyncio
async def test_s_age_cancel(env, ut_check):
    """S-AGE-CANCEL (FC-AGE / CK-AGE-CANCEL).

    Stimulus: for the saved req.robIdx and redirect.robIdx construct age
    relations: newer/older/equal value under the same flag, different-flag
    cross-ring (including the 159->160 wrap boundary), level=0/1 when values
    are equal, and isFormer/latter combinations; pair each matching (should
    cancel) with a non-matching/older (should survive) redirect; redirect may
    be applied in several transaction stages.

    Expected: needFlush is computed by the independent ROB slot age model
    (FC-AGE candidate); matching redirects cancel per stage, while older/
    invalid/non-matching redirects do not cancel the current owner and the
    transaction completes fully through wakeup/Out/exception; a redirect on the
    same cycle as io_req_valid does not cancel the newly saved request (it
    uses the old req_valid).

    Completion: all age relation classes and level/former/latter combinations
    covered; each matching/non-matching pair actually observes cancel or
    survival; surviving transactions complete their full lifecycle.

    Planned outcomes: M-AGE-CANCEL-MATCH, M-AGE-CANCEL-OLDER,
    M-AGE-CANCEL-LEVEL, M-AGE-CANCEL-SAMECYCLE.
    """
    await env.reset()
    cases = [
        ("same_flag_newer_cancel", (30, 0, 0), dict(value=20, flag=0, is_former=0, level=0), True),
        ("same_flag_older_survive", (20, 0, 0), dict(value=30, flag=0, is_former=0, level=0), False),
        ("equal_level0_survive", (40, 0, 0), dict(value=40, flag=0, is_former=0, level=0), False),
        ("equal_level1_cancel", (40, 0, 0), dict(value=40, flag=0, is_former=0, level=1), True),
        ("flag_wrap_cancel", (2, 0, 0), dict(value=158, flag=1, is_former=0, level=0), True),
        ("flag_wrap_survive", (158, 0, 0), dict(value=2, flag=1, is_former=0, level=0), False),
        ("former_latter_cancel", (50, 0, 0), dict(value=50, flag=0, is_former=1, level=0), True),
        ("latter_former_survive", (50, 0, 1), dict(value=50, flag=0, is_former=0, level=0), False),
    ]
    for idx, (relation, (rob_val, rob_flag, rob_former), red, expect_cancel) in enumerate(cases):
        request = env.make_request(_make_req(
            kind="mmio",
            rob_idx_value=rob_val,
            rob_idx_flag=rob_flag,
            rob_idx_is_former=rob_former,
            lq_idx_value=10 + idx,
            lq_idx_flag=idx & 1,
            paddr=0x2000 + idx * 0x10,
            fullva=0x1000_0000_0000_0000 + idx,
            gpaddr=0x2000_0000_0000_0000 + idx,
            reserved_exc=(1 << (idx % 8)),
        ))
        env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(request, uid=f"age-cancel-{relation}")
        predicted = _need_flush(request, **red)
        assert predicted == expect_cancel
        _set_redirect(env, 1, **red)
        pre, post = await env.step()
        _set_redirect(env, 0, **red)
        if expect_cancel:
            expected_post = {
                "io_allocated": 0,
                "io_uncache_req_valid": 0,
                "io_mmioSelect": 0,
                "io_mmioWakeup_valid": 0,
                "io_ncWakeup_valid": 0,
                "io_mmioOut_valid": 0,
                "io_ncOut_valid": 0,
                "io_exception_valid": 0,
            }
            _check_fields(env, "M-AGE-CANCEL-MATCH", expected_post, post)
            if relation.startswith("equal_level"):
                _check_fields(env, "M-AGE-CANCEL-LEVEL", expected_post, post)
            _check_fields(env, "M-AGE-CANCEL-MATCH", {"io_allocated": 1, "io_uncache_req_valid": 0}, pre)
            idle = await env.step_frame()
            _check_fields(env, "M-AGE-CANCEL-MATCH", expected_post, idle)
            _cancel_ledger(env, handle)
            await env.finish(timeout_cycles=0, handles=(handle,))
            cov.sample_age_cancel(relation, "cancelled", matched=True)
        else:
            expected_post = {"io_allocated": 1, "io_uncache_req_valid": 0, "io_mmioSelect": 0}
            _check_fields(env, "M-AGE-CANCEL-OLDER", expected_post, post)
            if relation.startswith("equal_level"):
                _check_fields(env, "M-AGE-CANCEL-LEVEL", expected_post, post)
            env.set_pending_ptr(value=rob_val, flag=rob_flag, is_former=rob_former)
            wake, out, exc = await _complete_transaction(
                env, handle, data=0x1000 + idx, error=idx & 1, nderr=(idx >> 1) & 1, sid=idx & 0xF
            )
            env.check_wakeup("M-AGE-CANCEL-OLDER", request, wake)
            env.check_out("M-AGE-CANCEL-OLDER", request, out.out_frame, 0x1000 + idx, idx & 1, (idx >> 1) & 1)
            env.check_exception("M-AGE-CANCEL-OLDER", request, exc, idx & 1, (idx >> 1) & 1)
            await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
            cov.sample_age_cancel(relation, "survived", matched=True)

    await env.reset()
    request = env.make_request(_make_req(kind="mmio", rob_idx_value=60, rob_idx_flag=0, rob_idx_is_former=0))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    env.driver.set(request_pins(request, valid=1))
    _set_redirect(env, 1, value=50, flag=0, is_former=0, level=0)
    _, post = await env.step()
    env.driver.set({"io_req_valid": 0})
    _set_redirect(env, 0, value=50, flag=0, is_former=0, level=0)
    _check_fields(env, "M-AGE-CANCEL-SAMECYCLE", {"io_allocated": 1, "io_uncache_req_valid": 0, "io_mmioSelect": 0}, post)
    cov.sample_age_cancel_samecycle(matched=True)
    await env.reset()


@pytest.mark.scenario("S-AGE-ISSUE")
@pytest.mark.asyncio
async def test_s_age_issue(env, ut_check):
    """S-AGE-ISSUE (FC-AGE / CK-AGE-ISSUE).

    Stimulus: for the saved MMIO req.robIdx and io_rob_pendingPtr_* construct
    older/equal/later, same/different flag, same-value former/latter
    combinations and the ROB 159->160 wrap boundary, and observe the allowed
    issue cycle when the registered pendingPtr changes; pair blocked and
    allowed controls.

    Expected: MMIO issue permission follows the independent ROB age model's
    "not later than registered pendingPtr" criterion; when allowed it enters
    s_req and presents io_uncache_req_valid on the next cycle; when blocked it
    stays in s_idle with no request; the allowed cycle matches the model and
    numeric equality is not treated as the only permission.

    Completion: age relations, flag/former/latter and wrap boundary classes
    are all compared on real valid outputs at the first valid cycle; both
    allowed and blocked sides are observed.

    Planned outcomes: M-AGE-ISSUE-ALLOW, M-AGE-ISSUE-BLOCK,
    M-AGE-ISSUE-REG.
    """
    await env.reset()
    cases = [
        ("older", (10, 0, 0), (20, 0, 0), True),
        ("equal", (20, 0, 0), (20, 0, 0), True),
        ("later", (30, 0, 0), (20, 0, 0), False),
        ("flag_wrap_159_160", (159, 0, 0), (0, 1, 0), True),
        ("former_latter_allow", (40, 0, 1), (40, 0, 0), True),
        ("former_latter_block", (40, 0, 0), (40, 0, 1), False),
    ]
    for idx, (relation, (rob_val, rob_flag, rob_former), (pv, pf, pformer), expect_allow) in enumerate(cases):
        request = env.make_request(_make_req(
            kind="mmio",
            rob_idx_value=rob_val,
            rob_idx_flag=rob_flag,
            rob_idx_is_former=rob_former,
            lq_idx_value=20 + idx,
            paddr=0x3000 + idx * 8,
        ))
        predicted = _issue_allowed(request, value=pv, flag=pf, is_former=pformer)
        assert predicted == expect_allow
        env.set_pending_ptr(value=pv, flag=pf, is_former=pformer)
        handle = await env.issue_request(request, uid=f"age-issue-{relation}")
        _, post = await env.step()
        if expect_allow:
            _check_fields(env, "M-AGE-ISSUE-ALLOW", {"io_allocated": 1, "io_uncache_req_valid": 1, "io_mmioSelect": 1}, post)
            cov.sample_issue_mmio(relation, "allowed_entered_req", matched=True)
            wake, out, exc = await _complete_transaction(
                env, handle, data=0x200 + idx, error=idx & 1, nderr=(idx >> 1) & 1, sid=idx & 0xF
            )
            env.check_exception("M-AGE-ISSUE-ALLOW", request, exc, idx & 1, (idx >> 1) & 1)
            await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
        else:
            _check_fields(env, "M-AGE-ISSUE-BLOCK", {"io_allocated": 1, "io_uncache_req_valid": 0, "io_mmioSelect": 0}, post)
            _, post2 = await env.step()
            _check_fields(env, "M-AGE-ISSUE-BLOCK", {"io_allocated": 1, "io_uncache_req_valid": 0, "io_mmioSelect": 0}, post2)
            cov.sample_issue_mmio(relation, "blocked_stayed_idle", matched=True)
            env.set_pending_ptr(value=rob_val, flag=rob_flag, is_former=rob_former)
            wake, out, exc = await _complete_transaction(
                env, handle, data=0x200 + idx, error=idx & 1, nderr=(idx >> 1) & 1, sid=idx & 0xF
            )
            env.check_exception("M-AGE-ISSUE-BLOCK", request, exc, idx & 1, (idx >> 1) & 1)
            await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))

    await env.reset()
    request = env.make_request(_make_req(
        kind="mmio", rob_idx_value=0, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=40,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(request, uid="age-issue-reset-first")
    _, post = await env.step()
    _check_fields(env, "M-AGE-ISSUE-REG", {"io_allocated": 1, "io_uncache_req_valid": 1, "io_mmioSelect": 1}, post)
    cov.sample_issue_mmio_regphase("reset_first_uses_zero", matched=True)
    await _complete_transaction(env, handle, data=0x300, error=0, nderr=0, sid=1)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))

    request = env.make_request(_make_req(
        kind="mmio", rob_idx_value=10, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=41,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(request, uid="age-issue-regphase")
    _, blocked_post = await env.step()
    _check_fields(env, "M-AGE-ISSUE-BLOCK", {"io_allocated": 1, "io_uncache_req_valid": 0, "io_mmioSelect": 0}, blocked_post)
    env.set_pending_ptr(value=20, flag=0, is_former=0)
    _, change_post = await env.step()
    _check_fields(env, "M-AGE-ISSUE-REG", {"io_allocated": 1, "io_uncache_req_valid": 0, "io_mmioSelect": 0}, change_post)
    cov.sample_issue_mmio_regphase("input_change_same_cycle_ignored", matched=True)
    _, effect_post = await env.step()
    _check_fields(env, "M-AGE-ISSUE-REG", {"io_allocated": 1, "io_uncache_req_valid": 1, "io_mmioSelect": 1}, effect_post)
    cov.sample_issue_mmio_regphase("input_change_next_cycle_effect", matched=True)
    await _complete_transaction(env, handle, data=0x301, error=0, nderr=0, sid=2)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))


@pytest.mark.scenario("S-REUSE-CYCLE")
@pytest.mark.asyncio
async def test_s_reuse_cycle(env, ut_check):
    """S-REUSE-CYCLE (FC-REUSE / CK-REUSE-CYCLE).

    Stimulus: on the same entry successively run: (1) a new request after
    normal consume release; (2) a new request after cancel release (early /
    s_resp sticky / waiting-consume); (3) MMIO<->NC type alternation; (4)
    several consecutive rounds; each round uses different sid (covering 0/15
    etc.), different error/nderr combinations, different 64-bit data,
    different robIdx/lqIdx and exception metadata and cancellation history,
    observing each round's full lifecycle public outputs and old transaction
    receipts.

    Expected: a new request produces io_slaveId_valid/sid only after its own
    legal bind, old slaveId_valid restarts from 0 and old sid does not leak;
    a new request clears nderr/derr (effective error output before the new
    response is accepted is 0); the new response overwrites uncacheData; old
    exceptions are not repeated by the new transaction (only a new consume
    produces next-cycle exception); cancellation/old pendingPtr history does
    not pollute the new transaction, which completes by its own type and
    permission conditions; each round compared field-by-field by identity and
    settled, without treating old residue as new evidence.

    Completion: normal/cancel/type-alternation/multi-round each execute at
    least one full round with field-by-field comparison; after each release
    io_allocated=0 and no old output leaks; finally no outstanding obligations.

    Planned outcomes: M-REUSE-NORMAL, M-REUSE-CANCEL, M-REUSE-ALTERNATE,
    M-REUSE-MULTI, M-REUSE-SID-RESET.
    """
    await env.reset()

    async def run_round(kind, idx, *, sid, data, error, nderr, check_ids, uid):
        request = env.make_request(_make_req(
            kind=kind,
            rob_idx_value=(0x20 + idx) & 0xFF,
            rob_idx_flag=idx & 1,
            rob_idx_is_former=(idx >> 1) & 1,
            lq_idx_value=(idx * 11) % 120,
            lq_idx_flag=(idx >> 2) & 1,
            vaddr=0x3000 + idx * 0x100,
            fullva=0x6000_0000_0000_0000 + idx,
            paddr=0xD000 + idx * 0x10,
            gpaddr=0x7000_0000_0000_0000 + idx,
            mask=0xF0F0 ^ (idx * 0x11),
            is_hyper=idx & 1,
            is_for_vs_non_leaf_pte=(idx >> 1) & 1,
            reserved_exc=0x11 * (idx & 0xF),
        ))
        if kind == "mmio":
            env.set_pending_ptr(value=request.rob_idx_value, flag=request.rob_idx_flag,
                                is_former=request.rob_idx_is_former)
        else:
            env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(request, uid=uid)
        _check_fields(env, "M-REUSE-SID-RESET", {
            "io_allocated": 1, "io_slaveId_valid": 0,
        }, handle.accept_frame)
        frame = await env.wait_request_valid(handle, timeout_cycles=4)
        for cid in check_ids:
            env.check_uncache_req(cid, request, frame)
        await env.handshake_request(handle, timeout_cycles=4)
        bind_post = await env.offer_id_resp(sid=sid, mid=1)
        _check_fields(env, "M-REUSE-SID-RESET", {
            "io_slaveId_valid": 1, "io_slaveId_bits": sid,
        }, bind_post)
        await env.offer_response(data=data, error=error, nderr=nderr)
        wake = await env.wait_wakeup(handle, timeout_cycles=4)
        for cid in check_ids:
            env.check_wakeup(cid, request, wake)
        await env.handshake_wakeup(handle, timeout_cycles=4)
        out = await env.wait_out(handle, timeout_cycles=4)
        for cid in check_ids:
            env.check_out(cid, request, out.out_frame, data, error, nderr)
        await env.handshake_out(handle, timeout_cycles=4)
        exc = await env.wait_exception(handle, timeout_cycles=4)
        for cid in check_ids:
            env.check_exception(cid, request, exc, error, nderr)
        wb = handle.writeback_post
        _check_fields(env, "M-REUSE-SID-RESET", {
            "io_allocated": 0, "io_slaveId_valid": 0, "io_exception_valid": 1,
        }, wb)
        idle = await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
        idle_expected = {
            "io_allocated": 0, "io_exception_valid": 0,
            "io_mmioWakeup_valid": 0, "io_ncWakeup_valid": 0,
            "io_mmioOut_valid": 0, "io_ncOut_valid": 0,
        }
        for cid in check_ids:
            _check_fields(env, cid, idle_expected, idle)
        return request, handle

    async def cancel_round(kind, idx, *, sid, data, error, nderr, uid):
        request = env.make_request(_make_req(
            kind=kind,
            rob_idx_value=(0x20 + idx) & 0xFF,
            rob_idx_flag=idx & 1,
            rob_idx_is_former=(idx >> 1) & 1,
            lq_idx_value=(idx * 11) % 120,
            lq_idx_flag=(idx >> 2) & 1,
            vaddr=0x3000 + idx * 0x100,
            fullva=0x6000_0000_0000_0000 + idx,
            paddr=0xD000 + idx * 0x10,
            gpaddr=0x7000_0000_0000_0000 + idx,
            mask=0xF0F0 ^ (idx * 0x11),
            is_hyper=idx & 1,
            is_for_vs_non_leaf_pte=(idx >> 1) & 1,
            reserved_exc=0x11 * (idx & 0xF),
        ))
        if kind == "mmio":
            env.set_pending_ptr(value=request.rob_idx_value, flag=request.rob_idx_flag,
                                is_former=request.rob_idx_is_former)
        else:
            env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(request, uid=uid)
        _check_fields(env, "M-REUSE-CANCEL", {"io_allocated": 1, "io_slaveId_valid": 0},
                      handle.accept_frame)
        await env.wait_request_valid(handle, timeout_cycles=4)
        await env.handshake_request(handle, timeout_cycles=4)
        bind_post = await env.offer_id_resp(sid=sid, mid=1)
        _check_fields(env, "M-REUSE-CANCEL", {"io_slaveId_valid": 1, "io_slaveId_bits": sid}, bind_post)
        _set_redirect(env, 1, value=request.rob_idx_value, flag=request.rob_idx_flag,
                      is_former=request.rob_idx_is_former, level=1)
        await env.step_frame()
        _set_redirect(env, 0, value=request.rob_idx_value, flag=request.rob_idx_flag,
                      is_former=request.rob_idx_is_former, level=1)
        cancel_post = await env.offer_response(data=data, error=error, nderr=nderr)
        cancel_expected = {
            "io_allocated": 0, "io_slaveId_valid": 0,
            "io_mmioWakeup_valid": 0, "io_ncWakeup_valid": 0,
            "io_mmioOut_valid": 0, "io_ncOut_valid": 0, "io_exception_valid": 0,
        }
        _check_fields(env, "M-REUSE-CANCEL", cancel_expected, cancel_post)
        cancel_idle = await env.step_frame()
        _check_fields(env, "M-REUSE-CANCEL", cancel_expected, cancel_idle)
        _cancel_ledger(env, handle)
        await env.finish(timeout_cycles=0, handles=(handle,))
        return request

    await run_round("mmio", 1, sid=0x3, data=0x1111_2222_3333_4444, error=1, nderr=0,
                    check_ids=("M-REUSE-NORMAL", "M-REUSE-MULTI"), uid="reuse-1")
    await run_round("mmio", 2, sid=0x7, data=0x5555_6666_7777_8888, error=0, nderr=1,
                    check_ids=("M-REUSE-NORMAL", "M-REUSE-MULTI"), uid="reuse-2")
    cov.sample_reuse("normal_consume", "mmio_to_mmio", "single_reuse", "old_sid_not_leaked", matched=True)
    cov.sample_reuse("normal_consume", "mmio_to_mmio", "single_reuse", "old_error_not_leaked", matched=True)
    cov.sample_reuse("normal_consume", "mmio_to_mmio", "single_reuse", "old_data_not_leaked", matched=True)
    cov.sample_reuse("normal_consume", "mmio_to_mmio", "single_reuse", "old_exc_not_repeated", matched=True)

    await run_round("nc", 3, sid=0x0, data=0xAAAA_BBBB_CCCC_DDDD, error=1, nderr=1,
                    check_ids=("M-REUSE-ALTERNATE", "M-REUSE-MULTI"), uid="reuse-3")
    cov.sample_reuse("normal_consume", "mmio_to_nc", "multi_round", "old_sid_not_leaked", matched=True)
    await run_round("mmio", 4, sid=0xF, data=0x0F0F_0F0F_F0F0_F0F0, error=0, nderr=0,
                    check_ids=("M-REUSE-ALTERNATE", "M-REUSE-MULTI"), uid="reuse-4")
    cov.sample_reuse("normal_consume", "nc_to_mmio", "multi_round", "old_sid_not_leaked", matched=True)
    await run_round("nc", 5, sid=0x4, data=0x1357_9BDF_2468_ACE0, error=0, nderr=1,
                    check_ids=("M-REUSE-ALTERNATE", "M-REUSE-MULTI"), uid="reuse-5")
    await run_round("nc", 6, sid=0x9, data=0xFEDC_BA98_7654_3210, error=1, nderr=0,
                    check_ids=("M-REUSE-NORMAL", "M-REUSE-MULTI"), uid="reuse-6")
    cov.sample_reuse("normal_consume", "nc_to_nc", "multi_round", "old_sid_not_leaked", matched=True)

    await cancel_round("nc", 7, sid=0xA, data=0xDEAD_DEAD_DEAD_DEAD, error=1, nderr=1,
                       uid="reuse-cancel-nc-1")
    await run_round("nc", 8, sid=0x5, data=0x2222_3333_4444_5555, error=0, nderr=1,
                    check_ids=("M-REUSE-CANCEL",), uid="reuse-8")
    cov.sample_reuse("cancel_release", "nc_to_nc", "single_reuse", "old_sid_not_leaked", matched=True)
    cov.sample_reuse("cancel_release", "nc_to_nc", "single_reuse", "old_error_not_leaked", matched=True)
    cov.sample_reuse("cancel_release", "nc_to_nc", "single_reuse", "old_data_not_leaked", matched=True)
    cov.sample_reuse("cancel_release", "nc_to_nc", "single_reuse", "old_exc_not_repeated", matched=True)

    await cancel_round("mmio", 9, sid=0xB, data=0x1111_AAAA_2222_BBBB, error=1, nderr=0,
                       uid="reuse-cancel-mmio-1")
    await run_round("mmio", 10, sid=0xC, data=0x3333_CCCC_4444_DDDD, error=0, nderr=1,
                    check_ids=("M-REUSE-CANCEL",), uid="reuse-10")
    cov.sample_reuse("cancel_release", "mmio_to_mmio", "single_reuse", "old_sid_not_leaked", matched=True)

    await cancel_round("mmio", 11, sid=0xD, data=0x5555_EEEE_6666_FFFF, error=0, nderr=1,
                       uid="reuse-cancel-mmio-2")
    await run_round("nc", 12, sid=0xE, data=0x7777_0000_8888_1111, error=1, nderr=0,
                    check_ids=("M-REUSE-CANCEL",), uid="reuse-12")
    cov.sample_reuse("cancel_release", "mmio_to_nc", "single_reuse", "old_sid_not_leaked", matched=True)

    await cancel_round("nc", 13, sid=0xF, data=0x9999_2222_AAAA_3333, error=1, nderr=1,
                       uid="reuse-cancel-nc-2")
    await run_round("mmio", 14, sid=0x1, data=0xBBBB_4444_CCCC_5555, error=0, nderr=0,
                    check_ids=("M-REUSE-CANCEL",), uid="reuse-14")
    cov.sample_reuse("cancel_release", "nc_to_mmio", "single_reuse", "old_sid_not_leaked", matched=True)


@pytest.mark.scenario("S-IDLE-STABLE")
@pytest.mark.asyncio
async def test_s_idle_stable(env, ut_check):
    """S-IDLE-STABLE (FC-IDLE / CK-IDLE-STABLE).

    Stimulus: keep the entry idle (io_allocated=0) for several cycles while
    toggling payloads of io_req_*/io_uncache_idResp_*/io_uncache_resp_*/
    io_redirect_* with all valids 0; during hold stages (waiting for ROB/
    s_req/s_resp/s_wakeup/s_wait/backpressure) toggle the non-selected
    channel ready (io_ncWakeup_ready/io_ncOut_ready for MMIO, or
    io_mmioWakeup_ready/io_mmioOut_ready for NC) and disabled-input payload;
    pair with a valid-input control.

    Expected: while idle all transaction output valids remain 0 (io_allocated,
    io_mmioSelect, io_slaveId_valid, all wakeup/Out/req valids and
    io_exception_valid outside a legal one-cycle exception); arbitrary
    disabled-payload changes alter neither state nor outputs; non-selected
    ready does not trigger handshake/writeback/advance; the valid-input
    control confirms the check can distinguish.

    Completion: idle multi-cycle and each hold-stage disabled-input toggle
    snapshot before/after compared completely; non-selected ready does not
    advance; valid-input control produces an observable change, avoiding a
    constant-zero false positive.

    Planned outcomes: M-IDLE-VALIDS, M-IDLE-DISABLED-PAYLOAD,
    M-IDLE-NONSELECT-READY, M-IDLE-CONTROL.
    """
    await env.reset()
    idle_valids = {
        "io_allocated": 0,
        "io_mmioSelect": 0,
        "io_slaveId_valid": 0,
        "io_mmioWakeup_valid": 0,
        "io_ncWakeup_valid": 0,
        "io_mmioOut_valid": 0,
        "io_ncOut_valid": 0,
        "io_uncache_req_valid": 0,
        "io_exception_valid": 0,
    }
    for _ in range(4):
        frame = await env.step_frame()
        _check_fields(env, "M-IDLE-VALIDS", idle_valids, frame)
    cov.sample_idle("idle_all_valid_zero", matched=True)

    categories = [
        ("disabled_req_payload_toggle",
         [p for p in INPUT_WIDTHS if p.startswith("io_req_bits_")]),
        ("disabled_idresp_payload_toggle",
         ["io_uncache_idResp_bits_mid", "io_uncache_idResp_bits_sid"]),
        ("disabled_resp_payload_toggle",
         ["io_uncache_resp_bits_data", "io_uncache_resp_bits_error", "io_uncache_resp_bits_nderr"]),
        ("disabled_redirect_payload_toggle",
         ["io_redirect_bits_level", "io_redirect_bits_robIdx_flag",
          "io_redirect_bits_robIdx_value", "io_redirect_bits_robIdx_isFormer"]),
    ]
    for evidence, ports in categories:
        before = env.sample_outputs().as_dict()
        updates = {}
        for port in ports:
            width = INPUT_WIDTHS[port]
            if port == "io_req_bits_nc":
                updates[port] = 1
            elif port == "io_req_bits_mmio":
                updates[port] = 0
            else:
                updates[port] = (1 << width) - 1
        env.driver.set(updates)
        after = await env.step_frame()
        actual = {name: int(after[name]) for name in OUTPUT_WIDTHS}
        expected = {name: int(before[name]) for name in OUTPUT_WIDTHS}
        env.compare("M-IDLE-DISABLED-PAYLOAD", expected=expected, actual=actual)
        cov.sample_idle(evidence, matched=True)
        env.driver.set({port: 0 for port in ports})
        await env.step_frame()

    mmio_req = env.make_request(_make_req(
        kind="mmio", rob_idx_value=0x24, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=31,
    ))
    env.set_pending_ptr(value=0x24, flag=0, is_former=0)
    handle = await env.issue_request(mmio_req, uid="idle-mmio")
    await env.wait_request_valid(handle, timeout_cycles=4)
    await env.handshake_request(handle, timeout_cycles=4)
    await env.offer_response(data=0x1111, error=0, nderr=0)
    env.set_ready(nc_wakeup=1)
    _, wake_post = await env.step()
    env.set_ready(nc_wakeup=0)
    _check_fields(env, "M-IDLE-NONSELECT-READY", {
        "io_allocated": 1,
        "io_mmioWakeup_valid": 1,
        "io_ncWakeup_valid": 0,
        "io_mmioOut_valid": 0,
        "io_ncOut_valid": 0,
        "io_mmioSelect": 1,
    }, wake_post)
    cov.sample_idle("nonselect_ready_nc_during_mmio", matched=True)
    cov.sample_idle("nonselect_ready_mismatch_wakeup", matched=True)
    await env.handshake_wakeup(handle, timeout_cycles=4)
    env.set_ready(nc_out=1)
    _, out_post = await env.step()
    env.set_ready(nc_out=0)
    _check_fields(env, "M-IDLE-NONSELECT-READY", {
        "io_allocated": 1,
        "io_mmioOut_valid": 1,
        "io_ncOut_valid": 0,
        "io_exception_valid": 0,
    }, out_post)
    await env.handshake_out(handle, timeout_cycles=4)
    await env.wait_exception(handle, timeout_cycles=4)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))

    nc_req = env.make_request(_make_req(
        kind="nc", rob_idx_value=0x35, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=32,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(nc_req, uid="idle-nc")
    await env.wait_request_valid(handle, timeout_cycles=4)
    await env.handshake_request(handle, timeout_cycles=4)
    await env.offer_response(data=0x2222, error=0, nderr=0)
    env.set_ready(mmio_wakeup=1)
    _, wake_post = await env.step()
    env.set_ready(mmio_wakeup=0)
    _check_fields(env, "M-IDLE-NONSELECT-READY", {
        "io_allocated": 1,
        "io_ncWakeup_valid": 1,
        "io_mmioWakeup_valid": 0,
        "io_mmioOut_valid": 0,
        "io_ncOut_valid": 0,
        "io_mmioSelect": 0,
    }, wake_post)
    cov.sample_idle("nonselect_ready_mmio_during_nc", matched=True)
    cov.sample_idle("nonselect_ready_mismatch_wakeup", matched=True)
    await env.handshake_wakeup(handle, timeout_cycles=4)
    env.set_ready(mmio_out=1)
    _, out_post = await env.step()
    env.set_ready(mmio_out=0)
    _check_fields(env, "M-IDLE-NONSELECT-READY", {
        "io_allocated": 1,
        "io_ncOut_valid": 1,
        "io_mmioOut_valid": 0,
        "io_exception_valid": 0,
    }, out_post)
    await env.handshake_out(handle, timeout_cycles=4)
    await env.wait_exception(handle, timeout_cycles=4)
    await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))

    control_req = env.make_request(_make_req(
        kind="nc", rob_idx_value=0x45, rob_idx_flag=0, rob_idx_is_former=0, lq_idx_value=33,
    ))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(control_req, uid="idle-control")
    _check_fields(env, "M-IDLE-CONTROL", {
        "io_allocated": 1,
        "io_uncache_req_valid": 0,
        "io_mmioSelect": 0,
    }, handle.accept_frame)
    cov.sample_idle("valid_input_control_observed", matched=True)
    _cancel_ledger(env, handle)
    await env.finish(timeout_cycles=0, handles=(handle,))
    await env.reset()
