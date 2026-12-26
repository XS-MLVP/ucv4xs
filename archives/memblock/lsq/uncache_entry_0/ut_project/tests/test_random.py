"""Seed-replayable constrained-random tests for UncacheEntry.

Every test derives all legal stimulus values from the pytest toffee_ut_seed
option (the task seed is 319755), prints the chosen values for replay, drives
the real native DUT only through the public environment transaction API, and
compares observed outputs against the independent expected-value helpers in
ut_project.env (derived from the design specification, not from RTL internals).
Random nodes reuse the same verification matrix cell IDs as the corresponding
directed scenarios because they check the same obligations.
"""

from random import Random

import pytest

from ut_project.env import (
    EXCEPTION_IN_BITS,
    IDLE_OUTPUTS,
    Redirect,
    Request,
    Response,
    expected_bus_payload,
    expected_exception,
)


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


def _seed(request):
    return int(request.config.getoption("toffee_ut_seed"))


def _random_request(rng, *, nc=None, **overrides):
    """Build one legal request with random field values from the seed stream."""
    if nc is None:
        nc = rng.randint(0, 1)
    values = {
        "nc": nc,
        "mmio": 1 - nc,
        "robIdx_flag": rng.randint(0, 1),
        "robIdx_value": rng.randrange(1 << 8),
        "robIdx_isFormer": rng.randint(0, 1),
        "lqIdx_flag": rng.randint(0, 1),
        "lqIdx_value": rng.randrange(1 << 7),
        "vaddr": rng.getrandbits(50),
        "fullva": rng.getrandbits(64),
        "paddr": rng.getrandbits(48),
        "gpaddr": rng.getrandbits(64),
        "mask": rng.getrandbits(16),
        "memBackTypeMM": rng.randint(0, 1),
        "isHyper": rng.randint(0, 1),
        "isForVSnonLeafPTE": rng.randint(0, 1),
        "exception_bits": tuple(b for b in EXCEPTION_IN_BITS if rng.randint(0, 1)),
    }
    values.update(overrides)
    return Request(**values)


def _random_response(rng):
    return Response(
        data=rng.getrandbits(64),
        nderr=rng.randint(0, 1),
        error=rng.randint(0, 1),
    )


def _set_pending(env, req):
    if req.is_mmio:
        env.set_inputs(
            io_rob_pendingPtr_flag=req.robIdx_flag,
            io_rob_pendingPtr_value=req.robIdx_value,
            io_rob_pendingPtr_isFormer=req.robIdx_isFormer,
        )


def _expected_out_payload(req, resp):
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


def _expected_out_outputs(req, resp):
    return {
        "io_ncOut_valid": req.nc,
        "io_mmioOut_valid": req.mmio,
        "io_mmioSelect": req.mmio,
        **_expected_out_payload(req, resp),
    }


def _expected_wakeup_outputs(req):
    expected = {"io_ncWakeup_valid": req.nc, "io_mmioWakeup_valid": req.mmio}
    if req.is_nc:
        expected["io_ncWakeup_bits_flag"] = req.lqIdx_flag
        expected["io_ncWakeup_bits_value"] = req.lqIdx_value
    else:
        expected["io_mmioWakeup_bits_flag"] = req.lqIdx_flag
        expected["io_mmioWakeup_bits_value"] = req.lqIdx_value
    return expected


async def _finish_tail(env, resp, *, sid, ready_hold_cycles=0, max_cycles=8):
    id_setup, id_result = await env.send_id_response(mid=0, sid=sid)
    resp_setup, resp_result = await env.send_response(
        resp.data, resp.nderr, resp.error
    )
    wake = await env.wait_wakeup(max_cycles=max_cycles)
    out = await env.wait_out_valid(max_cycles=max_cycles)
    fire = await env.consume(
        ready_hold_cycles=ready_hold_cycles, max_cycles=max_cycles
    )
    report, withdrew = await env.wait_exception(max_cycles=max_cycles)
    finished = await env.finish(timeout_cycles=max_cycles, observe_cycles=2)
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


async def _run_full_transaction(env, req, resp, *, sid, ready_hold_cycles=0):
    _set_pending(env, req)
    phases = await env.send_request_phases(req)
    bus = await env.handshake_bus_request(max_cycles=8)
    tail = await _finish_tail(
        env, resp, sid=sid, ready_hold_cycles=ready_hold_cycles
    )
    return {
        "sent": phases.sent,
        "save": phases.accepted,
        "bus": bus,
        "sid": sid,
        **tail,
    }


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-MMIO")
async def test_random_alloc_mmio(env, request):
    """Random MMIO request fields and responses through the full path."""
    seed = _seed(request)
    rng = Random(seed)
    for round_index in range(2):
        req = _random_request(rng, nc=0)
        resp = _random_response(rng)
        sid = rng.randrange(16)
        hold = rng.randint(0, 3)
        print(
            f"seed={seed} S-ALLOC-MMIO round={round_index} "
            f"req={req} resp={resp} sid={sid} hold={hold}"
        )
        _set_pending(env, req)
        phases = await env.send_request_phases(req)
        save = phases.accepted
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
                "io_mmioSelect": 0,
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
        bus = await env.handshake_bus_request(max_cycles=8)
        env.check_outputs(
            "M-ALLOC-MMIO-SAVE",
            bus["valid"],
            {
                "io_uncache_req_valid": 1,
                "io_mmioSelect": 1,
                **expected_bus_payload(req),
            },
        )
        tail = await _finish_tail(
            env, resp, sid=sid, ready_hold_cycles=hold
        )
        env.check_outputs(
            "M-ALLOC-MMIO-SAVE", tail["out"], _expected_out_outputs(req, resp)
        )
        env.check_outputs(
            "M-ALLOC-MMIO-SAVE",
            tail["exception"],
            expected_exception(req, resp),
        )
        assert all(tail["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-NC")
async def test_random_alloc_nc(env, request):
    """Random NC request fields and responses through the full path."""
    seed = _seed(request)
    rng = Random(seed)
    for round_index in range(2):
        req = _random_request(rng, nc=1)
        resp = _random_response(rng)
        sid = rng.randrange(16)
        hold = rng.randint(0, 3)
        print(
            f"seed={seed} S-ALLOC-NC round={round_index} "
            f"req={req} resp={resp} sid={sid} hold={hold}"
        )
        phases = await env.send_request_phases(req)
        save = phases.accepted
        env.check_outputs(
            "M-ALLOC-NC-SAVE",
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
            "M-ALLOC-NC-NOSELECT", save, {"io_mmioSelect": 0}
        )
        bus = await env.handshake_bus_request(max_cycles=8)
        env.check_outputs(
            "M-ALLOC-NC-SAVE",
            bus["valid"],
            {
                "io_uncache_req_valid": 1,
                "io_mmioSelect": 0,
                **expected_bus_payload(req),
            },
        )
        env.check_outputs(
            "M-ALLOC-NC-NOSELECT", bus["valid"], {"io_mmioSelect": 0}
        )
        tail = await _finish_tail(env, resp, sid=sid, ready_hold_cycles=hold)
        env.check_outputs(
            "M-ALLOC-NC-SAVE", tail["out"], _expected_out_outputs(req, resp)
        )
        env.check_outputs(
            "M-ALLOC-NC-SAVE",
            tail["exception"],
            expected_exception(req, resp),
        )
        assert all(tail["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-WB-CLEAR")
async def test_random_alloc_wb_clear(env, request):
    """Random NC/MMIO order and fields with random consumer backpressure."""
    seed = _seed(request)
    rng = Random(seed)
    types = [0, 1]
    rng.shuffle(types)
    for round_index, nc in enumerate(types):
        req = _random_request(rng, nc=nc)
        resp = _random_response(rng)
        sid = rng.randrange(16)
        hold = rng.randint(0, 3)
        print(
            f"seed={seed} S-ALLOC-WB-CLEAR round={round_index} "
            f"req={req} resp={resp} sid={sid} hold={hold}"
        )
        result = await _run_full_transaction(
            env, req, resp, sid=sid, ready_hold_cycles=hold
        )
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
            },
        )
        assert result["withdrew"].outputs["io_exception_valid"] == 0
        assert all(result["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.random
@pytest.mark.scenario("S-REQ-BACKPRESSURE")
async def test_random_req_backpressure(env, request):
    """Random request types/payloads and bus backpressure lengths."""
    seed = _seed(request)
    rng = Random(seed)
    for round_index in range(3):
        req = _random_request(rng)
        resp = _random_response(rng)
        sid = rng.randrange(16)
        ready_before = rng.randint(0, 1)
        bp_extra = rng.randint(0, 4)
        hold = rng.randint(0, 2)
        print(
            f"seed={seed} S-REQ-BACKPRESSURE round={round_index} "
            f"req={req} resp={resp} sid={sid} ready_before={ready_before} "
            f"bp_extra={bp_extra} hold={hold}"
        )
        _set_pending(env, req)
        payload = expected_bus_payload(req)
        if ready_before:
            env.set_ready(uncache_req=1)
            phases = await env.send_request_phases(req)
            assert phases.accepted.outputs["io_allocated"] == 1
            bus_valid = await env.wait_bus_request(max_cycles=4)
            assert bus_valid.inputs["io_uncache_req_ready"] == 1
            env.check_outputs(
                "M-REQ-HANDSHAKE",
                bus_valid,
                {"io_uncache_req_valid": 1, **payload},
            )
            after = await env.cycle()
            env.set_ready(uncache_req=0)
            assert after.inputs["io_uncache_req_ready"] == 1
            env.check_outputs(
                "M-REQ-HANDSHAKE", after, {"io_uncache_req_valid": 0}
            )
        else:
            phases = await env.send_request_phases(req)
            assert phases.accepted.outputs["io_allocated"] == 1
            bus_valid = await env.wait_bus_request(max_cycles=4)
            assert bus_valid.inputs["io_uncache_req_ready"] == 0
            env.check_outputs(
                "M-REQ-BP-HOLD",
                bus_valid,
                {"io_uncache_req_valid": 1, **payload},
            )
            for _ in range(bp_extra):
                held = await env.cycle()
                assert held.inputs["io_uncache_req_ready"] == 0
                assert held.inputs["io_req_valid"] == 0
                assert held.inputs["io_redirect_valid"] == 0
                env.check_outputs(
                    "M-REQ-BP-HOLD",
                    held,
                    {"io_uncache_req_valid": 1, **payload},
                )
            env.set_ready(uncache_req=1)
            ready_edge = await env.cycle()
            assert ready_edge.inputs["io_uncache_req_ready"] == 1
            env.check_outputs(
                "M-REQ-BP-HOLD",
                ready_edge,
                {"io_uncache_req_valid": 1, **payload},
            )
            after = await env.cycle()
            env.set_ready(uncache_req=0)
            assert after.inputs["io_uncache_req_ready"] == 1
            env.check_outputs(
                "M-REQ-HANDSHAKE", after, {"io_uncache_req_valid": 0}
            )
        tail = await _finish_tail(env, resp, sid=sid, ready_hold_cycles=hold)
        assert tail["fire"]["release"].outputs["io_allocated"] == 0
        assert all(tail["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.random
@pytest.mark.scenario("S-REQ-MASK")
async def test_random_req_mask(env, request):
    """Random 16-bit masks and paddr[3] selecting each output mask half."""
    seed = _seed(request)
    rng = Random(seed)
    halves = [0, 1]
    rng.shuffle(halves)
    for round_index, bit3 in enumerate(halves):
        paddr = (rng.getrandbits(48) & ~(1 << 3)) | (bit3 << 3)
        req = _random_request(rng, paddr=paddr)
        resp = _random_response(rng)
        sid = rng.randrange(16)
        expected_mask = (
            (req.mask >> 8) & 0xFF if bit3 else req.mask & 0xFF
        )
        cell = "M-REQ-MASK-HIGH" if bit3 else "M-REQ-MASK-LOW"
        print(
            f"seed={seed} S-REQ-MASK round={round_index} paddr={req.paddr:#x} "
            f"mask={req.mask:#06x} expected={expected_mask:#04x} "
            f"req={req} resp={resp} sid={sid}"
        )
        _set_pending(env, req)
        phases = await env.send_request_phases(req)
        assert phases.accepted.outputs["io_allocated"] == 1
        bus = await env.handshake_bus_request(max_cycles=8)
        expected_payload = expected_bus_payload(req)
        assert expected_payload["io_uncache_req_bits_mask"] == expected_mask
        env.check_outputs(
            cell,
            bus["valid"],
            {
                "io_uncache_req_valid": 1,
                **expected_payload,
                "io_uncache_req_bits_mask": expected_mask,
            },
        )
        tail = await _finish_tail(
            env, resp, sid=sid, ready_hold_cycles=rng.randint(0, 2)
        )
        assert tail["fire"]["release"].outputs["io_allocated"] == 0
        assert all(tail["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.random
@pytest.mark.scenario("S-RESP-CAPTURE")
async def test_random_resp_capture(env, request):
    """Random data/types across all four nderr/error response result domains."""
    seed = _seed(request)
    rng = Random(seed)
    combos = [(0, 0), (0, 1), (1, 0), (1, 1)]
    rng.shuffle(combos)
    for round_index, (nderr, error) in enumerate(combos):
        req = _random_request(rng)
        resp = Response(
            data=rng.getrandbits(64), nderr=nderr, error=error
        )
        sid = rng.randrange(16)
        hold = rng.randint(0, 2)
        print(
            f"seed={seed} S-RESP-CAPTURE round={round_index} "
            f"req={req} resp={resp} sid={sid} hold={hold}"
        )
        _set_pending(env, req)
        await env.send_request_phases(req)
        await env.handshake_bus_request(max_cycles=8)
        await env.send_id_response(mid=0, sid=sid)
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
            _expected_wakeup_outputs(req),
        )
        await env.wait_wakeup(max_cycles=4)
        out = await env.wait_out_valid(max_cycles=4)
        err_cell = f"M-RESP-ERR-{resp.nderr}{resp.error}"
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
        fire = await env.consume(ready_hold_cycles=hold, max_cycles=4)
        env.check_outputs(
            err_cell,
            fire["release"],
            {
                "io_exception_bits_uop_exceptionVec_5": resp.nderr,
                "io_exception_bits_uop_exceptionVec_19": resp.error,
            },
        )
        report, withdrew = await env.wait_exception(max_cycles=4)
        assert withdrew.outputs["io_exception_valid"] == 0
        finished = await env.finish(timeout_cycles=4, observe_cycles=2)
        assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.random
@pytest.mark.scenario("S-RESP-DUP")
async def test_random_resp_dup(env, request):
    """Random first/duplicate response values with opposite errors."""
    seed = _seed(request)
    rng = Random(seed)
    types = [0, 1]
    rng.shuffle(types)
    for round_index, nc in enumerate(types):
        req = _random_request(rng, nc=nc)
        first = _random_response(rng)
        duplicate = Response(
            data=first.data ^ rng.randrange(1, 1 << 64),
            nderr=1 - first.nderr,
            error=1 - first.error,
        )
        sid = rng.randrange(16)
        print(
            f"seed={seed} S-RESP-DUP round={round_index} req={req} "
            f"first={first} duplicate={duplicate} sid={sid}"
        )
        _set_pending(env, req)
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
        await env.consume(ready_hold_cycles=rng.randint(0, 2), max_cycles=4)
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


@pytest.mark.random
@pytest.mark.scenario("S-WAKE-NC")
async def test_random_wake_nc(env, request):
    """Random NC lqIdx and response values checked on the one-cycle wakeup."""
    seed = _seed(request)
    rng = Random(seed)
    for round_index in range(2):
        req = _random_request(rng, nc=1)
        resp = _random_response(rng)
        sid = rng.randrange(16)
        print(
            f"seed={seed} S-WAKE-NC round={round_index} "
            f"req={req} resp={resp} sid={sid}"
        )
        _set_pending(env, req)
        await env.send_request_phases(req)
        await env.handshake_bus_request(max_cycles=8)
        await env.send_id_response(mid=0, sid=sid)
        setup, result = await env.send_response(
            resp.data, resp.nderr, resp.error
        )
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
        await env.consume(ready_hold_cycles=rng.randint(0, 2), max_cycles=4)
        await env.wait_exception(max_cycles=4)
        finished = await env.finish(timeout_cycles=4, observe_cycles=2)
        assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.random
@pytest.mark.scenario("S-WAKE-MMIO")
async def test_random_wake_mmio(env, request):
    """Random MMIO lqIdx and response values checked on the one-cycle wakeup."""
    seed = _seed(request)
    rng = Random(seed)
    for round_index in range(2):
        req = _random_request(rng, nc=0)
        resp = _random_response(rng)
        sid = rng.randrange(16)
        print(
            f"seed={seed} S-WAKE-MMIO round={round_index} "
            f"req={req} resp={resp} sid={sid}"
        )
        _set_pending(env, req)
        await env.send_request_phases(req)
        await env.handshake_bus_request(max_cycles=8)
        await env.send_id_response(mid=0, sid=sid)
        setup, result = await env.send_response(
            resp.data, resp.nderr, resp.error
        )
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
        await env.consume(ready_hold_cycles=rng.randint(0, 2), max_cycles=4)
        await env.wait_exception(max_cycles=4)
        finished = await env.finish(timeout_cycles=4, observe_cycles=2)
        assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.random
@pytest.mark.scenario("S-OUT-NC")
async def test_random_out_nc(env, request):
    """Random NC consume payloads with random consumer backpressure."""
    seed = _seed(request)
    rng = Random(seed)
    for round_index in range(2):
        req = _random_request(rng, nc=1)
        resp = _random_response(rng)
        sid = rng.randrange(16)
        hold = rng.randint(0, 4)
        print(
            f"seed={seed} S-OUT-NC round={round_index} "
            f"req={req} resp={resp} sid={sid} hold={hold}"
        )
        result = await _run_full_transaction(
            env, req, resp, sid=sid, ready_hold_cycles=hold
        )
        out = result["out"]
        fire = result["fire"]
        expected_payload = _expected_out_payload(req, resp)
        for snap in [out] + list(fire["held"]):
            assert snap.inputs["io_ncOut_ready"] == 0
            env.check_outputs(
                "M-OUT-NC-HOLD",
                snap,
                {
                    "io_ncOut_valid": 1,
                    "io_mmioOut_valid": 0,
                    **expected_payload,
                },
            )
        env.check_outputs(
            "M-OUT-NC-MMIO-INVALID", out, {"io_mmioOut_valid": 0}
        )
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


@pytest.mark.random
@pytest.mark.scenario("S-OUT-MMIO")
async def test_random_out_mmio(env, request):
    """Random MMIO consume payloads with random consumer backpressure."""
    seed = _seed(request)
    rng = Random(seed)
    for round_index in range(2):
        req = _random_request(rng, nc=0)
        resp = _random_response(rng)
        sid = rng.randrange(16)
        hold = rng.randint(0, 4)
        print(
            f"seed={seed} S-OUT-MMIO round={round_index} "
            f"req={req} resp={resp} sid={sid} hold={hold}"
        )
        result = await _run_full_transaction(
            env, req, resp, sid=sid, ready_hold_cycles=hold
        )
        out = result["out"]
        fire = result["fire"]
        expected_payload = _expected_out_payload(req, resp)
        for snap in [out] + list(fire["held"]):
            assert snap.inputs["io_mmioOut_ready"] == 0
            env.check_outputs(
                "M-OUT-MMIO-HOLD",
                snap,
                {
                    "io_mmioOut_valid": 1,
                    "io_ncOut_valid": 0,
                    **expected_payload,
                },
            )
        env.check_outputs(
            "M-OUT-MMIO-NC-INVALID", out, {"io_ncOut_valid": 0}
        )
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


@pytest.mark.random
@pytest.mark.scenario("S-EXC-REPORT")
async def test_random_exc_report(env, request):
    """Random metadata and exception-bit subsets across all error combos."""
    seed = _seed(request)
    rng = Random(seed)
    combos = [(0, 0), (0, 1), (1, 0), (1, 1)]
    rng.shuffle(combos)
    for round_index, (nderr, error) in enumerate(combos):
        req = _random_request(rng)
        resp = Response(
            data=rng.getrandbits(64), nderr=nderr, error=error
        )
        sid = rng.randrange(16)
        hold = rng.randint(0, 3)
        print(
            f"seed={seed} S-EXC-REPORT round={round_index} "
            f"req={req} resp={resp} sid={sid} hold={hold}"
        )
        result = await _run_full_transaction(
            env, req, resp, sid=sid, ready_hold_cycles=hold
        )
        report = result["exception"]
        withdrew = result["withdrew"]
        env.check_outputs("M-EXC-PULSE", report, {"io_exception_valid": 1})
        env.check_outputs(
            "M-EXC-PULSE", withdrew, {"io_exception_valid": 0}
        )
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
            env.check_outputs(
                "M-EXC-NOERROR", withdrew, {"io_exception_valid": 0}
            )
        assert all(result["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH-NO-REDIRECT")
async def test_random_flush_no_redirect(env, request):
    """Random full transactions with redirect.valid=0 throughout."""
    seed = _seed(request)
    rng = Random(seed)
    for round_index in range(2):
        req = _random_request(rng)
        resp = _random_response(rng)
        sid = rng.randrange(16)
        hold = rng.randint(0, 3)
        print(
            f"seed={seed} S-FLUSH-NO-REDIRECT round={round_index} "
            f"req={req} resp={resp} sid={sid} hold={hold}"
        )
        result = await _run_full_transaction(
            env, req, resp, sid=sid, ready_hold_cycles=hold
        )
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
            {"io_uncache_req_valid": 1, **expected_bus_payload(req)},
        )
        env.check_outputs(
            "M-FLUSH-NOREDIR", wake, _expected_wakeup_outputs(req)
        )
        env.check_outputs(
            "M-FLUSH-NOREDIR",
            out,
            {
                "io_ncOut_valid": req.nc,
                "io_mmioOut_valid": req.mmio,
            },
        )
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
        env.check_outputs(
            "M-FLUSH-NOREDIR", withdrew, {"io_exception_valid": 0}
        )
        assert all(result["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH-IDLE-NOREQ")
async def test_random_flush_idle_noreq(env, request):
    """Random redirect encodings while the entry is idle with req_valid=0."""
    seed = _seed(request)
    rng = Random(seed)
    env.check_outputs("M-FLUSH-IDLE", env.current, _IDLE_CONTROL_OUTPUTS)

    async def wait_redirect_sampled(target):
        for _ in range(6):
            snap = await env.cycle()
            assert snap.inputs["io_req_valid"] == 0
            env.check_outputs("M-FLUSH-IDLE", snap, _IDLE_CONTROL_OUTPUTS)
            if (
                snap.inputs["io_redirect_valid"] == target.valid
                and snap.inputs["io_redirect_bits_level"] == target.level
                and snap.inputs["io_redirect_bits_robIdx_flag"]
                == target.robIdx_flag
                and snap.inputs["io_redirect_bits_robIdx_value"]
                == target.robIdx_value
                and snap.inputs["io_redirect_bits_robIdx_isFormer"]
                == target.robIdx_isFormer
            ):
                return snap
        raise AssertionError(
            f"redirect encoding not sampled within bounded window: {target}"
        )

    for round_index in range(4):
        valid = 1 if round_index < 3 else 0
        redirect = Redirect(
            valid=valid,
            level=rng.randint(0, 1),
            robIdx_flag=rng.randint(0, 1),
            robIdx_value=rng.randrange(1 << 8),
            robIdx_isFormer=rng.randint(0, 1),
        )
        print(
            f"seed={seed} S-FLUSH-IDLE-NOREQ round={round_index} "
            f"redirect={redirect}"
        )
        env.set_redirect(redirect)
        await wait_redirect_sampled(redirect)
    env.set_redirect(
        Redirect(
            valid=0,
            level=0,
            robIdx_flag=0,
            robIdx_value=0,
            robIdx_isFormer=0,
        )
    )
    after = await env.cycle()
    env.check_outputs("M-FLUSH-IDLE", after, _IDLE_CONTROL_OUTPUTS)
    finished = await env.finish(timeout_cycles=2, observe_cycles=2)
    assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.random
@pytest.mark.scenario("S-REUSE-MULTI")
async def test_random_reuse_multi(env, request):
    """Random multi-round NC/MMIO histories checking per-round results."""
    seed = _seed(request)
    rng = Random(seed)
    types = [0, 1, rng.randint(0, 1)]
    rng.shuffle(types)
    previous = None
    for round_index, nc in enumerate(types):
        req = _random_request(rng, nc=nc)
        data = rng.getrandbits(64)
        if previous is not None and data == previous["data"]:
            data ^= 1
        resp = Response(
            data=data, nderr=rng.randint(0, 1), error=rng.randint(0, 1)
        )
        sid = rng.randrange(16)
        hold = rng.randint(0, 2)
        print(
            f"seed={seed} S-REUSE-MULTI round={round_index} "
            f"req={req} resp={resp} sid={sid} hold={hold}"
        )
        _set_pending(env, req)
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
        bus = await env.handshake_bus_request(max_cycles=8)
        env.check_outputs(
            "M-REUSE-ROUNDS",
            bus["valid"],
            {"io_uncache_req_valid": 1, **expected_bus_payload(req)},
        )
        tail = await _finish_tail(env, resp, sid=sid, ready_hold_cycles=hold)
        env.check_outputs(
            "M-REUSE-ROUNDS",
            tail["id_result"],
            {"io_slaveId_valid": 1, "io_slaveId_bits": sid},
        )
        env.check_outputs(
            "M-REUSE-ROUNDS",
            tail["out"],
            _expected_out_outputs(req, resp),
        )
        env.check_outputs(
            "M-REUSE-ROUNDS",
            tail["exception"],
            expected_exception(req, resp),
        )
        release = tail["fire"]["release"]
        env.check_outputs(
            "M-REUSE-ROUNDS",
            release,
            {
                "io_allocated": 0,
                "io_slaveId_valid": 0,
                "io_exception_valid": 1,
            },
        )
        if previous is not None:
            assert resp.data != previous["data"]
        previous = {"data": resp.data, "sid": sid}
        assert all(tail["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)


@pytest.mark.random
@pytest.mark.scenario("S-REUSE-AFTER-RESET")
async def test_random_reuse_after_reset(env, request):
    """Random old/new transactions separated by asynchronous reset."""
    seed = _seed(request)
    rng = Random(seed)
    old_nc = rng.randint(0, 1)
    old_req = _random_request(rng, nc=old_nc)
    old_resp = _random_response(rng)
    old_sid = rng.randrange(16)
    print(
        f"seed={seed} S-REUSE-AFTER-RESET old req={old_req} "
        f"resp={old_resp} sid={old_sid}"
    )
    old = await _run_full_transaction(
        env, old_req, old_resp, sid=old_sid, ready_hold_cycles=rng.randint(0, 2)
    )
    assert old["id_result"].outputs["io_slaveId_valid"] == 1
    assert old["id_result"].outputs["io_slaveId_bits"] == old_sid
    env.check_outputs(
        "M-REUSE-AFTER-RESET",
        old["out"],
        _expected_out_outputs(old_req, old_resp),
    )
    assert all(old["finished"].outputs[name] == 0 for name in IDLE_OUTPUTS)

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

    new_req = _random_request(rng, nc=1 - old_nc)
    new_data = rng.getrandbits(64)
    if new_data == old_resp.data:
        new_data ^= 1
    new_resp = Response(
        data=new_data, nderr=rng.randint(0, 1), error=rng.randint(0, 1)
    )
    new_sid = (old_sid + rng.randint(1, 15)) % 16
    hold = rng.randint(0, 2)
    print(
        f"seed={seed} S-REUSE-AFTER-RESET new req={new_req} "
        f"resp={new_resp} sid={new_sid} hold={hold}"
    )
    new = await _run_full_transaction(
        env, new_req, new_resp, sid=new_sid, ready_hold_cycles=hold
    )
    assert new["id_result"].outputs["io_slaveId_valid"] == 1
    assert new["id_result"].outputs["io_slaveId_bits"] == new_sid
    assert new_sid != old_sid
    assert new_resp.data != old_resp.data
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
        new["out"],
        _expected_out_outputs(new_req, new_resp),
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
