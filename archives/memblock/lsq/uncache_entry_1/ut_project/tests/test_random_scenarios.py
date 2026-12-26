"""Reproducible constrained-random scenario tests for UncacheEntry_1.

Every node drives the registered real DUT (native_dut/env), derives its inputs
from the task seed (toffee_ut_seed, which conftest.py also passes to the native
constructor), computes expected results from the independent specification
records in env/__init__.py and the 160-slot ROB ring models below, and settles
every accepted transaction through the environment ledger.

These tests supplement the directed scenario tests with wider legal input,
history and combination space while reusing the same verification-specification
matrix ids (ut_check units) for the same obligations.
"""

from random import Random

import pytest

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


ROB_SLOTS = 160
ROB_RING = 2 * ROB_SLOTS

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


def _random_request(rng, kind=None, **overrides):
    """Build a legal request with random fields across the full legal domain."""
    payload = dict(
        kind=kind or rng.choice(("nc", "mmio")),
        rob_idx_value=rng.randrange(ROB_SLOTS),
        rob_idx_flag=rng.randrange(2),
        rob_idx_is_former=rng.randrange(2),
        lq_idx_value=rng.randrange(120),
        lq_idx_flag=rng.randrange(2),
        vaddr=rng.getrandbits(50),
        fullva=rng.getrandbits(64),
        paddr=rng.getrandbits(48),
        gpaddr=rng.getrandbits(64),
        mask=rng.getrandbits(16),
        mem_back_type_mm=rng.randrange(2),
        is_hyper=rng.randrange(2),
        is_for_vs_non_leaf_pte=rng.randrange(2),
        reserved_exc=rng.getrandbits(8),
    )
    payload.update(overrides)
    return payload


def _check_fields(env, check_id, expected, frame):
    actual = {name: int(frame[name]) for name in expected}
    env.compare(check_id, expected=dict(expected), actual=actual)


def _rob_pos(flag, value):
    return flag * ROB_SLOTS + value


def _rob_delta(a_flag, a_value, b_flag, b_value):
    return (_rob_pos(a_flag, a_value) - _rob_pos(b_flag, b_value)) % ROB_RING


def _ring_need_flush(req, *, value, flag, is_former, level):
    """Independent 160-slot ROB ring model for the redirect cancel predicate."""
    d = _rob_delta(req.rob_idx_flag, req.rob_idx_value, flag, value)
    if d == 0:
        if level and req.rob_idx_is_former == is_former:
            return True
        return (not req.rob_idx_is_former) and bool(is_former)
    if d == ROB_SLOTS:
        return True
    return 0 < d < ROB_SLOTS


def _age_issue_allowed(rob_value, rob_flag, rob_former, value, flag, is_former):
    """Independent ring model: request is not later than the pending pointer."""
    d = _rob_delta(rob_flag, rob_value, flag, value)
    if d == 0:
        return bool(rob_former and not is_former) or (rob_former == is_former)
    if d == ROB_SLOTS:
        return True
    return d > ROB_SLOTS


def _ring_issue_allowed(req, *, value, flag, is_former):
    if req.kind == "nc":
        return True
    return _age_issue_allowed(
        req.rob_idx_value, req.rob_idx_flag, req.rob_idx_is_former,
        value, flag, is_former,
    )


def _blocking_pending(req):
    """Find a legal pendingPtr value that blocks MMIO issue for this request."""
    for value in (
        0,
        1,
        (req.rob_idx_value + 1) % ROB_SLOTS,
        (req.rob_idx_value + ROB_SLOTS // 2) % ROB_SLOTS,
        req.rob_idx_value,
    ):
        for flag in (0, 1):
            for former in (0, 1):
                if not _ring_issue_allowed(req, value=value, flag=flag, is_former=former):
                    return value, flag, former
    raise AssertionError("no blocking pendingPtr candidate found")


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


@pytest.mark.random
@pytest.mark.scenario("S-ISSUE-NC")
@pytest.mark.asyncio
async def test_random_issue_nc_pending(env, ut_check, request):
    """S-ISSUE-NC: random pendingPtr age classes, NC still issues next edge."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await env.reset()
    relations = []
    for idx in range(8):
        req = env.make_request(_random_request(rng, kind="nc"))
        pending = (rng.randrange(ROB_SLOTS), rng.randrange(2), rng.randrange(2))
        if idx < 2:
            want_allow = idx == 0
            for _ in range(500):
                pending = (rng.randrange(ROB_SLOTS), rng.randrange(2), rng.randrange(2))
                relation = _age_issue_allowed(
                    req.rob_idx_value, req.rob_idx_flag, req.rob_idx_is_former,
                    pending[0], pending[1], pending[2],
                )
                if relation == want_allow:
                    break
        relation = _age_issue_allowed(
            req.rob_idx_value, req.rob_idx_flag, req.rob_idx_is_former,
            pending[0], pending[1], pending[2],
        )
        relations.append("allowed" if relation else "disallowed")
        env.set_pending_ptr(value=pending[0], flag=pending[1], is_former=pending[2])
        handle = await env.issue_request(req, uid=f"rnd-issue-nc-{idx}")
        assert handle.accepted
        frame = await env.wait_request_valid(handle, timeout_cycles=1)
        req_expected = expected_uncache_req_bits(req)
        ut_check(
            "M-ISSUE-NC-NOWAIT",
            expected={
                "io_allocated": 1,
                "io_mmioSelect": 0,
                "io_uncache_req_valid": 1,
                **req_expected,
            },
            actual={
                "io_allocated": int(frame["io_allocated"]),
                "io_mmioSelect": int(frame["io_mmioSelect"]),
                "io_uncache_req_valid": int(frame["io_uncache_req_valid"]),
                **{name: frame[name] for name in req_expected},
            },
        )
        data = rng.getrandbits(64)
        error = rng.randrange(2)
        nderr = rng.randrange(2)
        sid = rng.randrange(16)
        wake, out, exc = await _complete_transaction(
            env, handle, data=data, error=error, nderr=nderr, sid=sid,
        )
        env.check_wakeup("M-ISSUE-NC-NOWAIT", req, wake)
        env.check_out("M-ISSUE-NC-NOWAIT", req, out.out_frame, data, error, nderr)
        env.check_exception("M-ISSUE-NC-NOWAIT", req, exc, error, nderr)
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
    print(f"seed={seed} issue_nc_relations={relations}")
    assert "allowed" in relations and "disallowed" in relations


@pytest.mark.random
@pytest.mark.scenario("S-ISSUE-MMIO")
@pytest.mark.asyncio
async def test_random_issue_mmio_age(env, ut_check, request):
    """S-ISSUE-MMIO: random pendingPtr age relations and registered phase."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await env.reset()
    classes = []
    for idx in range(10):
        req = env.make_request(_random_request(rng, kind="mmio"))
        pending = (rng.randrange(ROB_SLOTS), rng.randrange(2), rng.randrange(2))
        if idx < 2:
            want_allow = idx == 0
            for _ in range(500):
                pending = (rng.randrange(ROB_SLOTS), rng.randrange(2), rng.randrange(2))
                if _ring_issue_allowed(
                    req, value=pending[0], flag=pending[1], is_former=pending[2],
                ) == want_allow:
                    break
        allowed = _ring_issue_allowed(
            req, value=pending[0], flag=pending[1], is_former=pending[2],
        )
        classes.append("allow" if allowed else "block")
        env.set_pending_ptr(value=pending[0], flag=pending[1], is_former=pending[2])
        handle = await env.issue_request(req, uid=f"rnd-issue-mmio-{idx}")
        _, post = await env.step()
        if allowed:
            _check_fields(env, "M-ISSUE-MMIO-ALLOW", {
                "io_allocated": 1,
                "io_uncache_req_valid": 1,
                "io_mmioSelect": 1,
            }, post)
            env.check_uncache_req("M-ISSUE-MMIO-ALLOW", req, post)
            data = rng.getrandbits(64)
            error = rng.randrange(2)
            nderr = rng.randrange(2)
            sid = rng.randrange(16)
            wake, out, exc = await _complete_transaction(
                env, handle, data=data, error=error, nderr=nderr, sid=sid,
            )
            env.check_exception("M-ISSUE-MMIO-ALLOW", req, exc, error, nderr)
            await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
        else:
            _check_fields(env, "M-ISSUE-MMIO-BLOCK", {
                "io_allocated": 1,
                "io_uncache_req_valid": 0,
                "io_mmioSelect": 0,
            }, post)
            _, post2 = await env.step()
            _check_fields(env, "M-ISSUE-MMIO-BLOCK", {
                "io_allocated": 1,
                "io_uncache_req_valid": 0,
                "io_mmioSelect": 0,
            }, post2)
            env.set_pending_ptr(
                value=req.rob_idx_value,
                flag=req.rob_idx_flag,
                is_former=req.rob_idx_is_former,
            )
            data = rng.getrandbits(64)
            error = rng.randrange(2)
            nderr = rng.randrange(2)
            sid = rng.randrange(16)
            wake, out, exc = await _complete_transaction(
                env, handle, data=data, error=error, nderr=nderr, sid=sid,
            )
            env.check_exception("M-ISSUE-MMIO-BLOCK", req, exc, error, nderr)
            await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))

    for idx in range(2):
        req = env.make_request(_random_request(rng, kind="mmio"))
        block = _blocking_pending(req)
        env.set_pending_ptr(value=block[0], flag=block[1], is_former=block[2])
        handle = await env.issue_request(req, uid=f"rnd-issue-mmio-reg-{idx}")
        _, blocked = await env.step()
        _check_fields(env, "M-ISSUE-MMIO-BLOCK", {
            "io_allocated": 1,
            "io_uncache_req_valid": 0,
            "io_mmioSelect": 0,
        }, blocked)
        env.set_pending_ptr(
            value=req.rob_idx_value,
            flag=req.rob_idx_flag,
            is_former=req.rob_idx_is_former,
        )
        _, same = await env.step()
        _check_fields(env, "M-ISSUE-MMIO-REGPHASE", {
            "io_allocated": 1,
            "io_uncache_req_valid": 0,
            "io_mmioSelect": 0,
        }, same)
        _, nxt = await env.step()
        _check_fields(env, "M-ISSUE-MMIO-REGPHASE", {
            "io_allocated": 1,
            "io_uncache_req_valid": 1,
            "io_mmioSelect": 1,
        }, nxt)
        env.check_uncache_req("M-ISSUE-MMIO-REGPHASE", req, nxt)
        data = rng.getrandbits(64)
        error = rng.randrange(2)
        nderr = rng.randrange(2)
        sid = rng.randrange(16)
        wake, out, exc = await _complete_transaction(
            env, handle, data=data, error=error, nderr=nderr, sid=sid,
        )
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
    print(f"seed={seed} issue_mmio_classes={classes}")
    assert "allow" in classes and "block" in classes


@pytest.mark.random
@pytest.mark.scenario("S-AGE-ISSUE")
@pytest.mark.asyncio
async def test_random_age_issue(env, ut_check, request):
    """S-AGE-ISSUE: random ROB age pairs plus forced boundary classes."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await env.reset()
    classes = []
    for idx in range(12):
        req = env.make_request(_random_request(rng, kind="mmio"))
        if idx == 0:
            # Equal value, same flag/former: allowed.
            pending = (req.rob_idx_value, req.rob_idx_flag, req.rob_idx_is_former)
        elif idx == 1:
            # Equal value, same flag, request latter / pending former: blocked.
            pending = (req.rob_idx_value, req.rob_idx_flag, 1)
            if req.rob_idx_is_former == 1:
                req = env.make_request(_random_request(
                    rng, kind="mmio",
                    rob_idx_value=req.rob_idx_value,
                    rob_idx_flag=req.rob_idx_flag,
                    rob_idx_is_former=0,
                ))
        elif idx == 2:
            # Equal value, different flag: boundary class allowed.
            pending = (req.rob_idx_value, 1 - req.rob_idx_flag, rng.randrange(2))
        elif idx == 3:
            # 159 -> 0 across flag wrap: allowed.
            req = env.make_request(_random_request(
                rng, kind="mmio", rob_idx_value=159, rob_idx_flag=0, rob_idx_is_former=0,
            ))
            pending = (0, 1, rng.randrange(2))
        elif idx == 4:
            # Reverse wrap: blocked.
            req = env.make_request(_random_request(
                rng, kind="mmio", rob_idx_value=0, rob_idx_flag=1, rob_idx_is_former=0,
            ))
            pending = (159, 0, rng.randrange(2))
        else:
            pending = (rng.randrange(ROB_SLOTS), rng.randrange(2), rng.randrange(2))
            if idx == 5:
                want_allow = _ring_issue_allowed(
                    req, value=pending[0], flag=pending[1], is_former=pending[2],
                )
                for _ in range(500):
                    cand = (rng.randrange(ROB_SLOTS), rng.randrange(2), rng.randrange(2))
                    if _ring_issue_allowed(
                        req, value=cand[0], flag=cand[1], is_former=cand[2],
                    ) != want_allow:
                        pending = cand
                        break
        allowed = _ring_issue_allowed(
            req, value=pending[0], flag=pending[1], is_former=pending[2],
        )
        classes.append("allow" if allowed else "block")
        env.set_pending_ptr(value=pending[0], flag=pending[1], is_former=pending[2])
        handle = await env.issue_request(req, uid=f"rnd-age-issue-{idx}")
        _, post = await env.step()
        if allowed:
            _check_fields(env, "M-AGE-ISSUE-ALLOW", {
                "io_allocated": 1,
                "io_uncache_req_valid": 1,
                "io_mmioSelect": 1,
            }, post)
            env.check_uncache_req("M-AGE-ISSUE-ALLOW", req, post)
            data = rng.getrandbits(64)
            error = rng.randrange(2)
            nderr = rng.randrange(2)
            sid = rng.randrange(16)
            wake, out, exc = await _complete_transaction(
                env, handle, data=data, error=error, nderr=nderr, sid=sid,
            )
            env.check_exception("M-AGE-ISSUE-ALLOW", req, exc, error, nderr)
            await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
        else:
            _check_fields(env, "M-AGE-ISSUE-BLOCK", {
                "io_allocated": 1,
                "io_uncache_req_valid": 0,
                "io_mmioSelect": 0,
            }, post)
            _, post2 = await env.step()
            _check_fields(env, "M-AGE-ISSUE-BLOCK", {
                "io_allocated": 1,
                "io_uncache_req_valid": 0,
                "io_mmioSelect": 0,
            }, post2)
            env.set_pending_ptr(
                value=req.rob_idx_value,
                flag=req.rob_idx_flag,
                is_former=req.rob_idx_is_former,
            )
            data = rng.getrandbits(64)
            error = rng.randrange(2)
            nderr = rng.randrange(2)
            sid = rng.randrange(16)
            wake, out, exc = await _complete_transaction(
                env, handle, data=data, error=error, nderr=nderr, sid=sid,
            )
            env.check_exception("M-AGE-ISSUE-BLOCK", req, exc, error, nderr)
            await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
    print(f"seed={seed} age_issue_classes={classes}")
    assert "allow" in classes and "block" in classes


@pytest.mark.random
@pytest.mark.scenario("S-AGE-CANCEL")
@pytest.mark.asyncio
async def test_random_age_cancel(env, ut_check, request):
    """S-AGE-CANCEL: random redirect age relations plus boundary classes."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await env.reset()
    outcomes = []
    for idx in range(12):
        req = env.make_request(_random_request(rng, kind="mmio"))
        if idx == 0:
            red = dict(value=req.rob_idx_value, flag=req.rob_idx_flag,
                       is_former=req.rob_idx_is_former, level=1)
        elif idx == 1:
            red = dict(value=req.rob_idx_value, flag=req.rob_idx_flag,
                       is_former=req.rob_idx_is_former, level=0)
        elif idx == 2:
            req = env.make_request(_random_request(
                rng, kind="mmio", rob_idx_value=req.rob_idx_value,
                rob_idx_flag=req.rob_idx_flag, rob_idx_is_former=0,
            ))
            red = dict(value=req.rob_idx_value, flag=req.rob_idx_flag,
                       is_former=1, level=0)
        elif idx == 3:
            req = env.make_request(_random_request(
                rng, kind="mmio", rob_idx_value=req.rob_idx_value,
                rob_idx_flag=req.rob_idx_flag, rob_idx_is_former=1,
            ))
            red = dict(value=req.rob_idx_value, flag=req.rob_idx_flag,
                       is_former=0, level=0)
        else:
            red = dict(value=rng.randrange(ROB_SLOTS), flag=rng.randrange(2),
                       is_former=rng.randrange(2), level=rng.randrange(2))
            if idx < 6:
                want_cancel = idx == 4
                for _ in range(500):
                    cand = dict(value=rng.randrange(ROB_SLOTS), flag=rng.randrange(2),
                                is_former=rng.randrange(2), level=rng.randrange(2))
                    if _ring_need_flush(req, **cand) == want_cancel:
                        red = cand
                        break
        expect_cancel = _ring_need_flush(req, **red)
        outcomes.append("cancel" if expect_cancel else "survive")
        block = _blocking_pending(req)
        env.set_pending_ptr(value=block[0], flag=block[1], is_former=block[2])
        handle = await env.issue_request(req, uid=f"rnd-age-cancel-{idx}")
        _set_redirect(env, 1, **red)
        pre, post = await env.step()
        _set_redirect(env, 0, **red)
        if expect_cancel:
            _check_fields(env, "M-AGE-CANCEL-MATCH", {
                "io_allocated": 0,
                "io_uncache_req_valid": 0,
                "io_mmioSelect": 0,
                "io_mmioWakeup_valid": 0,
                "io_ncWakeup_valid": 0,
                "io_mmioOut_valid": 0,
                "io_ncOut_valid": 0,
                "io_exception_valid": 0,
            }, post)
            if (red["level"] and red["value"] == req.rob_idx_value
                    and red["flag"] == req.rob_idx_flag
                    and red["is_former"] == req.rob_idx_is_former):
                _check_fields(env, "M-AGE-CANCEL-LEVEL", {
                    "io_allocated": 0,
                    "io_uncache_req_valid": 0,
                    "io_mmioSelect": 0,
                }, post)
            idle = await env.step_frame()
            _check_fields(env, "M-AGE-CANCEL-MATCH", {
                "io_allocated": 0,
                "io_exception_valid": 0,
            }, idle)
            _cancel_ledger(env, handle)
            await env.finish(timeout_cycles=0, handles=(handle,))
        else:
            _check_fields(env, "M-AGE-CANCEL-OLDER", {
                "io_allocated": 1,
                "io_uncache_req_valid": 0,
                "io_mmioSelect": 0,
            }, post)
            env.set_pending_ptr(
                value=req.rob_idx_value,
                flag=req.rob_idx_flag,
                is_former=req.rob_idx_is_former,
            )
            data = rng.getrandbits(64)
            error = rng.randrange(2)
            nderr = rng.randrange(2)
            sid = rng.randrange(16)
            wake, out, exc = await _complete_transaction(
                env, handle, data=data, error=error, nderr=nderr, sid=sid,
            )
            env.check_wakeup("M-AGE-CANCEL-OLDER", req, wake)
            env.check_out("M-AGE-CANCEL-OLDER", req, out.out_frame, data, error, nderr)
            env.check_exception("M-AGE-CANCEL-OLDER", req, exc, error, nderr)
            await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))

    await env.reset()
    req = env.make_request(_random_request(rng, kind="mmio"))
    red = dict(value=rng.randrange(ROB_SLOTS), flag=rng.randrange(2),
               is_former=rng.randrange(2), level=rng.randrange(2))
    env.driver.set(request_pins(req, valid=1))
    _set_redirect(env, 1, **red)
    _, post = await env.step()
    env.driver.set({"io_req_valid": 0})
    _set_redirect(env, 0, **red)
    _check_fields(env, "M-AGE-CANCEL-SAMECYCLE", {
        "io_allocated": 1,
        "io_uncache_req_valid": 0,
        "io_mmioSelect": 0,
    }, post)
    await env.reset()
    print(f"seed={seed} age_cancel_outcomes={outcomes}")
    assert "cancel" in outcomes and "survive" in outcomes


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-REQ")
@pytest.mark.asyncio
async def test_random_alloc_request_fields(env, ut_check, request):
    """S-ALLOC-REQ: random full-width fields pass through every valid phase."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await env.reset()
    for idx in range(10):
        kind = "mmio" if idx % 2 == 0 else "nc"
        req = env.make_request(_random_request(rng, kind=kind))
        if kind == "mmio":
            env.set_pending_ptr(
                value=req.rob_idx_value,
                flag=req.rob_idx_flag,
                is_former=req.rob_idx_is_former,
            )
        else:
            env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(req, uid=f"rnd-alloc-{idx}")
        _check_fields(env, "M-ALLOC-OWNER-PHASE", {
            "io_allocated": 1,
            "io_uncache_req_valid": 0,
            "io_mmioSelect": 0,
        }, handle.accept_frame)
        check_id = "M-ALLOC-MMIO-SAVE" if kind == "mmio" else "M-ALLOC-NC-SAVE"
        frame = await env.wait_request_valid(handle, timeout_cycles=4)
        _check_fields(env, check_id, {
            "io_allocated": 1,
            "io_uncache_req_valid": 1,
            "io_mmioSelect": 1 if kind == "mmio" else 0,
        }, frame)
        env.check_uncache_req(check_id, req, frame)
        data = rng.getrandbits(64)
        error = rng.randrange(2)
        nderr = rng.randrange(2)
        sid = rng.randrange(16)
        wake, out, exc = await _complete_transaction(
            env, handle, data=data, error=error, nderr=nderr, sid=sid,
        )
        env.check_wakeup(check_id, req, wake)
        env.check_out(check_id, req, out.out_frame, data, error, nderr)
        env.check_exception(check_id, req, exc, error, nderr)
        full_exc = expected_exception_payload(req, error, nderr)
        _check_fields(env, "M-ALLOC-RESERVED-EXC", {
            key: full_exc[key] for key in RESERVED_EXC_KEYS
        }, exc)
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
    print(f"seed={seed} alloc_random_fields=10")


@pytest.mark.random
@pytest.mark.scenario("S-MASK-HALF")
@pytest.mark.asyncio
async def test_random_mask_half(env, ut_check, request):
    """S-MASK-HALF: random 16-bit masks with both paddr[3] halves and backpressure."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await env.reset()
    for idx in range(10):
        half = idx & 1
        paddr = (rng.getrandbits(48) & ~0x8) | (half << 3)
        mask16 = rng.getrandbits(16)
        kind = rng.choice(("nc", "mmio"))
        req = env.make_request(_random_request(rng, kind=kind, paddr=paddr, mask=mask16))
        if kind == "mmio":
            env.set_pending_ptr(
                value=req.rob_idx_value,
                flag=req.rob_idx_flag,
                is_former=req.rob_idx_is_former,
            )
        else:
            env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(req, uid=f"rnd-mask-{idx}")
        frame = await env.wait_request_valid(handle, timeout_cycles=4)
        check_id = "M-MASK-HIGH" if half else "M-MASK-LOW"
        env.check_uncache_req(check_id, req, frame)
        _check_fields(env, "M-MASK-ADDR3", {"io_uncache_req_bits_addr": paddr}, frame)
        for _ in range(rng.randrange(3)):
            held = await env.step_frame()
            env.check_uncache_req("M-MASK-HOLD", req, held)
        hs = await env.handshake_request(handle, timeout_cycles=4)
        env.check_uncache_req(check_id, req, hs)
        data = rng.getrandbits(64)
        error = rng.randrange(2)
        nderr = rng.randrange(2)
        sid = rng.randrange(16)
        await env.offer_id_resp(sid=sid, mid=1)
        await env.offer_response(data=data, error=error, nderr=nderr)
        await env.wait_wakeup(handle, timeout_cycles=4)
        await env.handshake_wakeup(handle, timeout_cycles=4)
        await env.wait_out(handle, timeout_cycles=4)
        await env.handshake_out(handle, timeout_cycles=4)
        await env.wait_exception(handle, timeout_cycles=4)
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
    print(f"seed={seed} mask_half_random=10")


@pytest.mark.random
@pytest.mark.scenario("S-RESP-SAVE")
@pytest.mark.asyncio
async def test_random_resp_save(env, ut_check, request):
    """S-RESP-SAVE: random 64-bit response data and delay with all error combos."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await env.reset()
    combos = [(0, 0), (0, 1), (1, 0), (1, 1)]
    for idx in range(8):
        kind = "mmio" if idx % 2 == 0 else "nc"
        error, nderr = combos[idx % 4]
        req = env.make_request(_random_request(rng, kind=kind))
        if kind == "mmio":
            env.set_pending_ptr(
                value=req.rob_idx_value,
                flag=req.rob_idx_flag,
                is_former=req.rob_idx_is_former,
            )
        else:
            env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(req, uid=f"rnd-resp-{idx}")
        await env.wait_request_valid(handle, timeout_cycles=4)
        await env.handshake_request(handle, timeout_cycles=4)
        await env.offer_id_resp(sid=rng.randrange(16), mid=1)
        for _ in range(rng.randrange(4)):
            held = await env.step_frame()
            _check_fields(env, "M-RESP-DELAY", {
                "io_allocated": 1,
                "io_mmioWakeup_valid": 0,
                "io_ncWakeup_valid": 0,
                "io_mmioOut_valid": 0,
                "io_ncOut_valid": 0,
            }, held)
        data = rng.getrandbits(64)
        wake_post = await env.offer_response(data=data, error=error, nderr=nderr)
        _check_fields(env, "M-RESP-DELAY", {
            "io_allocated": 1,
            "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
            "io_ncWakeup_valid": 1 if kind == "nc" else 0,
            "io_mmioOut_valid": 0,
            "io_ncOut_valid": 0,
        }, wake_post)
        await env.handshake_wakeup(handle, timeout_cycles=4)
        out = await env.wait_out(handle, timeout_cycles=4)
        env.check_out("M-RESP-DATA", req, out.out_frame, data, error, nderr)
        prefix = "io_mmioOut_bits_uop_exceptionVec" if kind == "mmio" else "io_ncOut_bits_uop_exceptionVec"
        _check_fields(env, "M-RESP-ERR-COMB", {
            f"{prefix}_5": nderr,
            f"{prefix}_19": error,
        }, out.out_frame)
        await env.handshake_out(handle, timeout_cycles=4)
        exc = await env.wait_exception(handle, timeout_cycles=4)
        full_exc = expected_exception_payload(req, error, nderr)
        _check_fields(env, "M-RESP-ERR-COMB", {
            key: full_exc[key] for key in ERR_EXC_KEYS
        }, exc)
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
    print(f"seed={seed} resp_save_random=8")


@pytest.mark.random
@pytest.mark.scenario("S-OUT-DATA")
@pytest.mark.asyncio
async def test_random_out_data(env, ut_check, request):
    """S-OUT-DATA: random Out payloads, backpressure and non-matching ready."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await env.reset()
    for idx in range(8):
        kind = "mmio" if idx % 2 == 0 else "nc"
        req = env.make_request(_random_request(rng, kind=kind))
        data = rng.getrandbits(64)
        error = rng.randrange(2)
        nderr = rng.randrange(2)
        sid = rng.randrange(16)
        handle, wake_post = await _setup_to_wakeup(
            env, req, f"rnd-out-{idx}", data=data, error=error, nderr=nderr, sid=sid,
        )
        check_id = "M-OUT-MMIO" if kind == "mmio" else "M-OUT-NC"
        _check_fields(env, check_id, {
            "io_allocated": 1,
            "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
            "io_ncWakeup_valid": 1 if kind == "nc" else 0,
            "io_mmioOut_valid": 0,
            "io_ncOut_valid": 0,
        }, wake_post)
        env.check_wakeup(check_id, req, wake_post)
        await env.handshake_wakeup(handle, timeout_cycles=4)
        out = await env.wait_out(handle, timeout_cycles=4)
        env.check_out(check_id, req, out.out_frame, data, error, nderr)
        _check_fields(env, check_id, {
            "io_allocated": 1,
            "io_slaveId_valid": 1,
            "io_mmioOut_valid": 1 if kind == "mmio" else 0,
            "io_ncOut_valid": 1 if kind == "nc" else 0,
        }, out.out_frame)
        for _ in range(rng.randrange(4)):
            held = await env.step_frame()
            _check_fields(env, "M-OUT-HOLD", {
                "io_allocated": 1,
                "io_mmioOut_valid": 1 if kind == "mmio" else 0,
                "io_ncOut_valid": 1 if kind == "nc" else 0,
            }, held)
            env.check_out("M-OUT-HOLD", req, held, data, error, nderr)
        nonmatch = "nc_out" if kind == "mmio" else "mmio_out"
        env.set_ready(**{nonmatch: 1})
        _, out_hold = await env.step()
        env.set_ready(**{nonmatch: 0})
        _check_fields(env, "M-OUT-MISMATCH-READY", {
            "io_allocated": 1,
            "io_mmioOut_valid": 1 if kind == "mmio" else 0,
            "io_ncOut_valid": 1 if kind == "nc" else 0,
            "io_exception_valid": 0,
        }, out_hold)
        await env.handshake_out(handle, timeout_cycles=4)
        wb = handle.writeback_post
        _check_fields(env, "M-OUT-RELEASE", {
            "io_allocated": 0,
            "io_slaveId_valid": 0,
            "io_mmioOut_valid": 0,
            "io_ncOut_valid": 0,
            "io_exception_valid": 1,
        }, wb)
        exc = await env.wait_exception(handle, timeout_cycles=1)
        env.check_exception("M-OUT-RELEASE", req, exc, error, nderr)
        idle = await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
        _check_fields(env, "M-OUT-RELEASE", {
            "io_allocated": 0,
            "io_exception_valid": 0,
            "io_mmioOut_valid": 0,
            "io_ncOut_valid": 0,
        }, idle)
    print(f"seed={seed} out_data_random=8")


@pytest.mark.random
@pytest.mark.scenario("S-EXCEPTION-PAYLOAD")
@pytest.mark.asyncio
async def test_random_exception_payload(env, ut_check, request):
    """S-EXCEPTION-PAYLOAD: random reserved bits, metadata and error mapping."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await env.reset()
    combos = [(0, 0), (0, 1), (1, 0), (1, 1)]
    for idx in range(10):
        kind = rng.choice(("mmio", "nc"))
        error, nderr = combos[idx % 4]
        req = env.make_request(_random_request(rng, kind=kind))
        if kind == "mmio":
            env.set_pending_ptr(
                value=req.rob_idx_value,
                flag=req.rob_idx_flag,
                is_former=req.rob_idx_is_former,
            )
        else:
            env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(req, uid=f"rnd-exc-{idx}")
        data = rng.getrandbits(64)
        sid = rng.randrange(16)
        wake, out, exc = await _complete_transaction(
            env, handle, data=data, error=error, nderr=nderr, sid=sid,
        )
        wb = handle.writeback_post
        _check_fields(env, "M-EXC-VALID-TIMING", {
            "io_exception_valid": 1,
            "io_allocated": 0,
        }, wb)
        full_exc = expected_exception_payload(req, error, nderr)
        _check_fields(env, "M-EXC-ERR-MAP", {
            key: full_exc[key] for key in ERR_EXC_KEYS
        }, exc)
        _check_fields(env, "M-EXC-RESERVED-BITS", {
            key: full_exc[key] for key in RESERVED_EXC_KEYS
        }, exc)
        _check_fields(env, "M-EXC-META", {
            key: full_exc[key] for key in META_EXC_KEYS
        }, exc)
        idle = await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
        _check_fields(env, "M-EXC-VALID-TIMING", {
            "io_exception_valid": 0,
            "io_allocated": 0,
        }, idle)
    print(f"seed={seed} exception_payload_random=10")


@pytest.mark.random
@pytest.mark.scenario("S-REUSE-CYCLE")
@pytest.mark.asyncio
async def test_random_reuse_cycle(env, ut_check, request):
    """S-REUSE-CYCLE: random multi-round reuse with normal and cancel releases."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await env.reset()
    rounds = []
    for idx in range(8):
        kind = "mmio" if idx % 2 == 0 else "nc"
        cancel = idx in (2, 5, 7)
        req = env.make_request(_random_request(rng, kind=kind))
        sid = rng.randrange(16)
        data = rng.getrandbits(64)
        error = rng.randrange(2)
        nderr = rng.randrange(2)
        if kind == "mmio":
            env.set_pending_ptr(
                value=req.rob_idx_value,
                flag=req.rob_idx_flag,
                is_former=req.rob_idx_is_former,
            )
        else:
            env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(req, uid=f"rnd-reuse-{idx}")
        _check_fields(env, "M-REUSE-SID-RESET", {
            "io_allocated": 1,
            "io_slaveId_valid": 0,
        }, handle.accept_frame)
        if cancel:
            await env.wait_request_valid(handle, timeout_cycles=4)
            await env.handshake_request(handle, timeout_cycles=4)
            bind_post = await env.offer_id_resp(sid=sid, mid=1)
            _check_fields(env, "M-REUSE-CANCEL", {
                "io_slaveId_valid": 1,
                "io_slaveId_bits": sid,
            }, bind_post)
            env.set_redirect(
                1,
                level=1,
                rob_idx_value=req.rob_idx_value,
                rob_idx_flag=req.rob_idx_flag,
                rob_idx_is_former=req.rob_idx_is_former,
            )
            await env.step_frame()
            env.set_redirect(
                0,
                level=1,
                rob_idx_value=req.rob_idx_value,
                rob_idx_flag=req.rob_idx_flag,
                rob_idx_is_former=req.rob_idx_is_former,
            )
            cancel_post = await env.offer_response(data=data, error=error, nderr=nderr)
            cancel_expected = {
                "io_allocated": 0,
                "io_slaveId_valid": 0,
                "io_mmioWakeup_valid": 0,
                "io_ncWakeup_valid": 0,
                "io_mmioOut_valid": 0,
                "io_ncOut_valid": 0,
                "io_exception_valid": 0,
            }
            _check_fields(env, "M-REUSE-CANCEL", cancel_expected, cancel_post)
            idle = await env.step_frame()
            _check_fields(env, "M-REUSE-CANCEL", cancel_expected, idle)
            _cancel_ledger(env, handle)
            await env.finish(timeout_cycles=0, handles=(handle,))
            rounds.append("cancel")
        else:
            frame = await env.wait_request_valid(handle, timeout_cycles=4)
            check_ids = (
                ("M-REUSE-NORMAL", "M-REUSE-MULTI")
                if idx == 0
                else ("M-REUSE-ALTERNATE", "M-REUSE-MULTI")
            )
            for check_id in check_ids:
                env.check_uncache_req(check_id, req, frame)
            await env.handshake_request(handle, timeout_cycles=4)
            bind_post = await env.offer_id_resp(sid=sid, mid=1)
            _check_fields(env, "M-REUSE-SID-RESET", {
                "io_slaveId_valid": 1,
                "io_slaveId_bits": sid,
            }, bind_post)
            await env.offer_response(data=data, error=error, nderr=nderr)
            wake = await env.wait_wakeup(handle, timeout_cycles=4)
            for check_id in check_ids:
                env.check_wakeup(check_id, req, wake)
            await env.handshake_wakeup(handle, timeout_cycles=4)
            out = await env.wait_out(handle, timeout_cycles=4)
            for check_id in check_ids:
                env.check_out(check_id, req, out.out_frame, data, error, nderr)
            await env.handshake_out(handle, timeout_cycles=4)
            exc = await env.wait_exception(handle, timeout_cycles=4)
            for check_id in check_ids:
                env.check_exception(check_id, req, exc, error, nderr)
            wb = handle.writeback_post
            _check_fields(env, "M-REUSE-SID-RESET", {
                "io_allocated": 0,
                "io_slaveId_valid": 0,
                "io_exception_valid": 1,
            }, wb)
            idle = await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
            for check_id in check_ids:
                _check_fields(env, check_id, {
                    "io_allocated": 0,
                    "io_exception_valid": 0,
                    "io_mmioWakeup_valid": 0,
                    "io_ncWakeup_valid": 0,
                    "io_mmioOut_valid": 0,
                    "io_ncOut_valid": 0,
                }, idle)
            rounds.append("normal")
    print(f"seed={seed} reuse_rounds={rounds}")
    assert "cancel" in rounds and "normal" in rounds


@pytest.mark.random
@pytest.mark.scenario("S-REQ-HOLD")
@pytest.mark.asyncio
async def test_random_req_hold(env, ut_check, request):
    """S-REQ-HOLD: random backpressure lengths and request payloads."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await env.reset()
    for idx in range(10):
        kind = rng.choice(("mmio", "nc"))
        bp = rng.randrange(5)
        req = env.make_request(_random_request(rng, kind=kind))
        if kind == "mmio":
            env.set_pending_ptr(
                value=req.rob_idx_value,
                flag=req.rob_idx_flag,
                is_former=req.rob_idx_is_former,
            )
        else:
            env.set_pending_ptr(value=0, flag=0, is_former=0)
        handle = await env.issue_request(req, uid=f"rnd-hold-{idx}")
        frame = await env.wait_request_valid(handle, timeout_cycles=4)
        _check_fields(env, "M-REQ-FIELDS", {
            "io_uncache_req_valid": 1,
            "io_allocated": 1,
        }, frame)
        env.check_uncache_req("M-REQ-FIELDS", req, frame)
        for _ in range(bp):
            held = await env.step_frame()
            _check_fields(env, "M-REQ-HOLD", {
                "io_allocated": 1,
                "io_uncache_req_valid": 1,
            }, held)
            env.check_uncache_req("M-REQ-HOLD", req, held)
        env.set_ready(uncache_req=1)
        pre, post = await env.step()
        env.set_ready(uncache_req=0)
        _check_fields(env, "M-REQ-HANDSHAKE-ONCE", {
            "io_allocated": 1,
            "io_uncache_req_valid": 1,
        }, pre)
        env.check_uncache_req("M-REQ-FIELDS", req, pre)
        _check_fields(env, "M-REQ-HANDSHAKE-ONCE", {
            "io_allocated": 1,
            "io_uncache_req_valid": 0,
        }, post)
        data = rng.getrandbits(64)
        error = rng.randrange(2)
        nderr = rng.randrange(2)
        sid = rng.randrange(16)
        await env.offer_id_resp(sid=sid, mid=1)
        after_resp = await env.offer_response(data=data, error=error, nderr=nderr)
        _check_fields(env, "M-REQ-HANDSHAKE-ONCE", {
            "io_allocated": 1,
            "io_uncache_req_valid": 0,
        }, after_resp)
        await env.wait_wakeup(handle, timeout_cycles=4)
        await env.handshake_wakeup(handle, timeout_cycles=4)
        await env.wait_out(handle, timeout_cycles=4)
        await env.handshake_out(handle, timeout_cycles=4)
        await env.wait_exception(handle, timeout_cycles=4)
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
    print(f"seed={seed} req_hold_random=10")


@pytest.mark.random
@pytest.mark.scenario("S-WAKE-SELECT")
@pytest.mark.asyncio
async def test_random_wake_select(env, ut_check, request):
    """S-WAKE-SELECT: random lqIdx/type with non-matching ready and hold delays."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    await env.reset()
    for idx in range(8):
        kind = "mmio" if idx % 2 == 0 else "nc"
        req = env.make_request(_random_request(rng, kind=kind))
        data = rng.getrandbits(64)
        error = rng.randrange(2)
        nderr = rng.randrange(2)
        sid = rng.randrange(16)
        handle, wake_post = await _setup_to_wakeup(
            env, req, f"rnd-wake-{idx}", data=data, error=error, nderr=nderr, sid=sid,
        )
        check_id = "M-WAKE-MMIO" if kind == "mmio" else "M-WAKE-NC"
        _check_fields(env, check_id, {
            "io_allocated": 1,
            "io_mmioSelect": 1 if kind == "mmio" else 0,
            "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
            "io_ncWakeup_valid": 1 if kind == "nc" else 0,
            "io_mmioOut_valid": 0,
            "io_ncOut_valid": 0,
        }, wake_post)
        env.check_wakeup(check_id, req, wake_post)
        nonmatch = "nc_wakeup" if kind == "mmio" else "mmio_wakeup"
        env.set_ready(**{nonmatch: 1})
        _, mismatch = await env.step()
        env.set_ready(**{nonmatch: 0})
        _check_fields(env, "M-WAKE-HOLD", {
            "io_allocated": 1,
            "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
            "io_ncWakeup_valid": 1 if kind == "nc" else 0,
            "io_mmioOut_valid": 0,
            "io_ncOut_valid": 0,
        }, mismatch)
        env.check_wakeup("M-WAKE-HOLD", req, mismatch)
        for _ in range(rng.randrange(3)):
            held = await env.step_frame()
            _check_fields(env, "M-WAKE-HOLD", {
                "io_allocated": 1,
                "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
                "io_ncWakeup_valid": 1 if kind == "nc" else 0,
            }, held)
            env.check_wakeup("M-WAKE-HOLD", req, held)
        match = "mmio_wakeup" if kind == "mmio" else "nc_wakeup"
        env.set_ready(**{match: 1})
        pre, post = await env.step()
        env.set_ready(**{match: 0})
        _check_fields(env, "M-WAKE-ORDER", {
            "io_allocated": 1,
            "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
            "io_ncWakeup_valid": 1 if kind == "nc" else 0,
            "io_mmioOut_valid": 0,
            "io_ncOut_valid": 0,
        }, pre)
        env.check_wakeup("M-WAKE-ORDER", req, pre)
        _check_fields(env, "M-WAKE-ORDER", {
            "io_allocated": 1,
            "io_mmioWakeup_valid": 0,
            "io_ncWakeup_valid": 0,
            "io_mmioOut_valid": 1 if kind == "mmio" else 0,
            "io_ncOut_valid": 1 if kind == "nc" else 0,
        }, post)
        await env.wait_out(handle, timeout_cycles=1)
        await env.handshake_out(handle, timeout_cycles=4)
        await env.wait_exception(handle, timeout_cycles=4)
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
    print(f"seed={seed} wake_select_random=8")


@pytest.mark.random
@pytest.mark.scenario("S-IDLE-STABLE")
@pytest.mark.asyncio
async def test_random_idle_stable(env, ut_check, request):
    """S-IDLE-STABLE: random disabled payloads and non-selected ready toggles."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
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
    for _ in range(3):
        frame = await env.step_frame()
        _check_fields(env, "M-IDLE-VALIDS", idle_valids, frame)

    payload_ports = [
        port for port in INPUT_WIDTHS
        if port not in ("clock", "reset")
        and (
            port.startswith("io_req_bits_")
            or port.startswith("io_uncache_idResp_bits_")
            or port.startswith("io_uncache_resp_bits_")
            or port.startswith("io_redirect_bits_")
        )
    ]
    for _ in range(6):
        updates = {
            port: rng.getrandbits(INPUT_WIDTHS[port])
            for port in payload_ports
        }
        before = env.sample_outputs().as_dict()
        env.driver.set(updates)
        after = await env.step_frame()
        actual = {name: int(after[name]) for name in OUTPUT_WIDTHS}
        expected = {name: int(before[name]) for name in OUTPUT_WIDTHS}
        env.compare("M-IDLE-DISABLED-PAYLOAD", expected=expected, actual=actual)
    env.driver.set({port: 0 for port in payload_ports})
    await env.step_frame()

    for kind in ("mmio", "nc"):
        req = env.make_request(_random_request(rng, kind=kind))
        data = rng.getrandbits(64)
        error = rng.randrange(2)
        nderr = rng.randrange(2)
        sid = rng.randrange(16)
        handle, wake_post = await _setup_to_wakeup(
            env, req, f"rnd-idle-{kind}", data=data, error=error, nderr=nderr, sid=sid,
        )
        nonmatch_wake = "nc_wakeup" if kind == "mmio" else "mmio_wakeup"
        env.set_ready(**{nonmatch_wake: 1})
        _, wake_post2 = await env.step()
        env.set_ready(**{nonmatch_wake: 0})
        _check_fields(env, "M-IDLE-NONSELECT-READY", {
            "io_allocated": 1,
            "io_mmioWakeup_valid": 1 if kind == "mmio" else 0,
            "io_ncWakeup_valid": 1 if kind == "nc" else 0,
            "io_mmioOut_valid": 0,
            "io_ncOut_valid": 0,
            "io_mmioSelect": 1 if kind == "mmio" else 0,
        }, wake_post2)
        await env.handshake_wakeup(handle, timeout_cycles=4)
        nonmatch_out = "nc_out" if kind == "mmio" else "mmio_out"
        env.set_ready(**{nonmatch_out: 1})
        _, out_post = await env.step()
        env.set_ready(**{nonmatch_out: 0})
        _check_fields(env, "M-IDLE-NONSELECT-READY", {
            "io_allocated": 1,
            "io_mmioOut_valid": 1 if kind == "mmio" else 0,
            "io_ncOut_valid": 1 if kind == "nc" else 0,
            "io_exception_valid": 0,
        }, out_post)
        await env.handshake_out(handle, timeout_cycles=4)
        await env.wait_exception(handle, timeout_cycles=4)
        await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))

    req = env.make_request(_random_request(rng, kind="nc"))
    env.set_pending_ptr(value=0, flag=0, is_former=0)
    handle = await env.issue_request(req, uid="rnd-idle-control")
    _check_fields(env, "M-IDLE-CONTROL", {
        "io_allocated": 1,
        "io_uncache_req_valid": 0,
        "io_mmioSelect": 0,
    }, handle.accept_frame)
    _cancel_ledger(env, handle)
    await env.finish(timeout_cycles=0, handles=(handle,))
    await env.reset()
    print(f"seed={seed} idle_stable_random=ok")
