"""Public transaction API interface self-checks (not DUT functional coverage).

These tests validate the callable public transaction methods, their field
validation, the offered/accepted/response/finished lifecycle distinction and
the narrower sample-width record.  The minimal transaction uses the legal
fixed-answer NC scenario S-ISSUE-NC / M-ISSUE-NC-NOWAIT from the verification
specification; the actual @pytest.mark.api scenario node is added later.
"""

import pytest

from ut_project.env import OUTPUT_WIDTHS, Request, ResponseRecord


def _legal_nc_payload():
    return {
        "kind": "nc",
        "rob_idx_value": 0x35,
        "rob_idx_flag": 0,
        "rob_idx_is_former": 0,
        "lq_idx_value": 77,
        "lq_idx_flag": 1,
        "vaddr": 0x2_ABCD_EF01,
        "fullva": 0x1122_3344_5566_7788,
        "paddr": 0x1234_5678_9ABC,
        "gpaddr": 0x8877_6655_4433_2211,
        "mask": 0xC3A5,
        "mem_back_type_mm": 1,
        "is_hyper": 1,
        "is_for_vs_non_leaf_pte": 1,
        "reserved_exc": 0b1011_0100,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_api_request_validation_unknown_missing_range(env):
    """Public request validation rejects unknown, missing and out-of-range fields."""
    request = env.make_request(_legal_nc_payload())
    assert isinstance(request, Request)
    assert request.kind == "nc"
    assert request.lq_idx_value == 77
    assert request.paddr == 0x1234_5678_9ABC

    bad_unknown = _legal_nc_payload()
    bad_unknown["unexpected_field"] = 1
    with pytest.raises(ValueError, match="unknown request fields.*unexpected_field"):
        env.make_request(bad_unknown)

    bad_missing = _legal_nc_payload()
    del bad_missing["lq_idx_value"]
    with pytest.raises(ValueError, match="missing required request fields.*lq_idx_value"):
        env.make_request(bad_missing)

    for field, value in (
        ("kind", "both"),
        ("lq_idx_value", 120),
        ("rob_idx_value", 160),
        ("mask", 1 << 16),
        ("vaddr", -1),
        ("rob_idx_value", True),
        ("reserved_exc", 1 << 8),
    ):
        bad = _legal_nc_payload()
        bad[field] = value
        with pytest.raises(ValueError):
            env.make_request(bad)

    with pytest.raises(TypeError):
        env.make_request(123)

    # Narrower sampled width stays visible as a mismatch; spec width is not shrunk.
    frame = env.sample_outputs()
    record = ResponseRecord(
        kind="nc",
        wakeup_frame=None,
        out_frame=frame,
        sample_widths={**OUTPUT_WIDTHS, "io_ncOut_bits_data": 32},
        spec_widths=dict(OUTPUT_WIDTHS),
    )
    assert record.width_mismatches() == {"io_ncOut_bits_data": (32, 64)}
    assert not record.widths_match_spec()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_api_minimal_transaction_distinguishes_lifecycle(env, ut_check):
    """One minimal legal NC transaction through public methods only."""
    request = env.make_request(_legal_nc_payload())
    data = 0x0123_4567_89AB_CDEF
    error, nderr = 1, 0

    await env.reset()
    # Disallowed pendingPtr age for MMIO: NC must still issue on the next edge.
    env.set_pending_ptr(value=0x34, flag=0, is_former=0)

    handle = await env.issue_request(request, uid="api-nc-1")
    # Offered and accepted are separate facts; response/finish are still absent.
    assert handle.offered and handle.accepted
    assert handle.accept_frame is not None and handle.accept_frame.allocated == 1
    assert handle.accept_frame.uncache_req_valid == 0
    assert handle.request_frame is None
    assert handle.response is None
    assert not handle.completed and not handle.finished
    assert env.ledger.outstanding == {"api-nc-1": request}

    with pytest.raises(RuntimeError, match="already has accepted transactions"):
        await env.issue_request(request, uid="api-nc-2")

    # M-ISSUE-NC-NOWAIT fixed answer: first edge after save, without waiting.
    frame = await env.wait_request_valid(handle, timeout_cycles=1)
    ut_check(
        "M-ISSUE-NC-NOWAIT",
        expected={"io_allocated": 1, "io_mmioSelect": 0, "io_uncache_req_valid": 1},
        actual={
            "io_allocated": int(frame["io_allocated"]),
            "io_mmioSelect": int(frame["io_mmioSelect"]),
            "io_uncache_req_valid": int(frame["io_uncache_req_valid"]),
        },
    )
    env.check_uncache_req("ENV-API-REQ-BITS", request, frame)

    handshake = await env.handshake_request(handle, timeout_cycles=1)
    assert handle.request_handshaked
    env.check_uncache_req("ENV-API-REQ-HANDSHAKE-BITS", request, handshake)
    env.compare_fields(
        "ENV-API-REQ-HANDSHAKE-POST",
        {"io_uncache_req_valid": 0, "io_allocated": 1},
        handle.request_handshake_post,
    )

    id_frame = await env.offer_id_resp(sid=0xB, mid=1)
    env.compare_fields(
        "ENV-API-ID-BIND",
        {"io_slaveId_valid": 1, "io_slaveId_bits": 0xB, "io_allocated": 1},
        id_frame,
    )

    await env.offer_response(data=data, error=error, nderr=nderr)
    wakeup = await env.wait_wakeup(handle, timeout_cycles=1)
    env.compare_fields(
        "ENV-API-WAKEUP-VALID",
        {
            "io_allocated": 1,
            "io_mmioSelect": 0,
            "io_ncWakeup_valid": 1,
            "io_mmioWakeup_valid": 0,
            "io_ncOut_valid": 0,
            "io_mmioOut_valid": 0,
        },
        wakeup,
    )
    env.check_wakeup("ENV-API-WAKEUP-BITS", request, wakeup)

    await env.handshake_wakeup(handle, timeout_cycles=1)
    assert handle.wakeup_post is not None and handle.wakeup_post.nc_out_valid == 1

    response = await env.wait_out(handle, timeout_cycles=1)
    assert isinstance(response, ResponseRecord)
    assert response.spec_widths == OUTPUT_WIDTHS
    assert response.sample_widths == OUTPUT_WIDTHS
    assert response.widths_match_spec()
    assert handle.response is response
    env.check_out("ENV-API-OUT-PAYLOAD", request, response.out_frame, data, error, nderr)

    await env.handshake_out(handle, timeout_cycles=1)
    assert handle.out_consumed and handle.completed
    env.compare_fields(
        "ENV-API-WRITEBACK",
        {
            "io_allocated": 0,
            "io_slaveId_valid": 0,
            "io_ncOut_valid": 0,
            "io_exception_valid": 1,
        },
        handle.writeback_post,
    )

    exception = await env.wait_exception(handle, timeout_cycles=1)
    assert handle.exception_frame is exception
    env.check_exception("ENV-API-EXC-PAYLOAD", request, exception, error, nderr)

    idle = await env.finish(timeout_cycles=0, observe_cycles=1, handles=(handle,))
    assert handle.finished
    env.compare_fields(
        "ENV-API-EXC-CLEARED",
        {"io_exception_valid": 0, "io_allocated": 0},
        idle,
    )
    with pytest.raises(RuntimeError, match="already finished"):
        await env.wait_out(handle)
