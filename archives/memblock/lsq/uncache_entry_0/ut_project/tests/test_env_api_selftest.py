"""Public transaction API checks for the UncacheEntry environment.

These are environment self-checks: they exercise the public transaction
methods, strict input validation, sampled-width recording, independent
expected values, and the finish end-check on the real DUT.  The minimal legal
transaction covers active scenario S-ALLOC-NC from the verification spec.
"""

import pytest

from ut_project.env import (
    IDLE_OUTPUTS,
    INPUT_PORT_WIDTHS,
    OUTPUT_PORT_WIDTHS,
    IdResponse,
    Redirect,
    Request,
    Response,
    expected_bus_payload,
    expected_exception,
)


LEGAL_REQUEST = dict(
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


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_public_api_rejects_invalid_transactions(env):
    """Reject missing/unknown fields, out-of-range values and bad port writes."""
    with pytest.raises(TypeError):
        Request(nc=1)

    with pytest.raises(ValueError):
        Request.from_dict({k: v for k, v in LEGAL_REQUEST.items() if k != "mask"})
    with pytest.raises(ValueError):
        Request.from_dict({**LEGAL_REQUEST, "unknown_field": 1})
    with pytest.raises(ValueError):
        Request(**{**LEGAL_REQUEST, "mask": 1 << 16})
    with pytest.raises(ValueError):
        Request(**{**LEGAL_REQUEST, "nc": 0, "mmio": 0})
    with pytest.raises(ValueError):
        Request(**{**LEGAL_REQUEST, "exception_bits": (5,)})
    with pytest.raises(ValueError):
        Request(**{**LEGAL_REQUEST, "robIdx_value": 1 << 8})

    with pytest.raises(ValueError):
        Response.from_dict({"data": 0, "nderr": 0})
    with pytest.raises(ValueError):
        Response.from_dict({"data": 0, "nderr": 0, "error": 0, "extra": 1})
    with pytest.raises(ValueError):
        Response(data=1 << 64, nderr=0, error=0)
    with pytest.raises(ValueError):
        Response(data=0, nderr=2, error=0)

    with pytest.raises(ValueError):
        IdResponse(mid=1 << 7, sid=0)
    with pytest.raises(ValueError):
        IdResponse(mid=0, sid=1 << 4)
    with pytest.raises(ValueError):
        Redirect(valid=2, level=0, robIdx_flag=0, robIdx_value=0, robIdx_isFormer=0)
    with pytest.raises(ValueError):
        Redirect.from_dict({"valid": 1})

    with pytest.raises(KeyError):
        env.set_inputs(not_a_port=1)
    with pytest.raises(ValueError):
        env.set_inputs(io_req_bits_mask=1 << 16)
    with pytest.raises(ValueError):
        env.set_ready(nc_out=2)
    with pytest.raises(ValueError):
        env.set_redirect(
            redirect=Redirect(
                valid=1, level=0, robIdx_flag=0, robIdx_value=0, robIdx_isFormer=0
            ),
            valid=1,
        )

    with pytest.raises(ValueError):
        await env.send_request({**LEGAL_REQUEST, "unknown_field": 1})
    with pytest.raises(ValueError):
        await env.send_request({k: v for k, v in LEGAL_REQUEST.items() if k != "paddr"})
    with pytest.raises(ValueError):
        await env.send_response(data=0, nderr=0, error=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_public_api_minimal_active_nc_transaction(env):
    """Validate active scenario S-ALLOC-NC through the public transaction API."""
    req = Request.from_dict(LEGAL_REQUEST)
    resp = Response(data=0x1122334455667788, nderr=1, error=0)

    # Request sent vs accepted: input valid is observed separately from
    # allocated acceptance; acceptance is still not completion.
    phases = await env.send_request_phases(req)
    assert phases.sent.inputs["io_req_valid"] == 1
    assert phases.accepted.outputs["io_allocated"] == 1
    assert phases.sent.tick <= phases.accepted.tick
    assert phases.accepted.sampled_width("io_allocated") == OUTPUT_PORT_WIDTHS["io_allocated"] == 1
    assert (
        phases.accepted.sampled_width("io_req_bits_mask")
        == INPUT_PORT_WIDTHS["io_req_bits_mask"]
        == 16
    )
    phases.accepted.assert_widths()
    env.check_outputs(
        "M-ALLOC-NC-SAVE",
        phases.accepted,
        {"io_allocated": 1, "io_uncache_req_bits_nc": 1},
    )
    env.check_outputs("M-ALLOC-NC-NOSELECT", phases.accepted, {"io_mmioSelect": 0})
    env.check_outputs(
        "M-ISSUE-NC-NOSAVE-VALID", phases.accepted, {"io_uncache_req_valid": 0}
    )

    bus = await env.handshake_bus_request()
    assert bus["valid"].outputs["io_uncache_req_valid"] == 1
    assert bus["accepted"].outputs["io_uncache_req_valid"] == 0
    env.check_outputs(
        "M-ISSUE-NC-TIMING", bus["valid"], {"io_uncache_req_valid": 1}
    )
    env.check_outputs(
        "M-REQ-MASK-LOW", bus["valid"], {"io_uncache_req_bits_mask": 0xC3}
    )
    env.check_outputs(
        "M-REQ-MASK-LOW", bus["valid"], expected_bus_payload(req)
    )
    env.check_outputs("M-OUT-MMIOSELECT-NC", bus["valid"], {"io_mmioSelect": 0})
    assert (
        bus["valid"].sampled_width("io_uncache_req_bits_mask")
        == OUTPUT_PORT_WIDTHS["io_uncache_req_bits_mask"]
        == 8
    )

    id_setup, id_result = await env.send_id_response(mid=0, sid=0x9)
    assert id_setup.inputs["io_uncache_idResp_valid"] == 1
    assert id_result.sampled_width("io_uncache_idResp_bits_mid") == 7
    assert id_result.sampled_width("io_uncache_idResp_bits_sid") == 4
    env.check_outputs(
        "M-ID-BIND-MID0", id_result, {"io_slaveId_valid": 1, "io_slaveId_bits": 0x9}
    )

    resp_setup, resp_result = await env.send_response(
        resp.data, resp.nderr, resp.error
    )
    assert resp_setup.inputs["io_uncache_resp_valid"] == 1
    assert resp_setup.inputs["io_uncache_resp_bits_data"] == resp.data
    assert (
        resp_setup.sampled_width("io_uncache_resp_bits_data")
        == INPUT_PORT_WIDTHS["io_uncache_resp_bits_data"]
        == 64
    )
    resp_result.assert_widths()

    wake = await env.wait_wakeup()
    env.check_outputs(
        "M-WAKE-NC-VALID", wake, {"io_ncWakeup_valid": 1, "io_mmioWakeup_valid": 0}
    )
    env.check_outputs(
        "M-WAKE-NC-LQIDX",
        wake,
        {
            "io_ncWakeup_bits_flag": req.lqIdx_flag,
            "io_ncWakeup_bits_value": req.lqIdx_value,
        },
    )
    assert (
        wake.sampled_width("io_ncWakeup_bits_value")
        == OUTPUT_PORT_WIDTHS["io_ncWakeup_bits_value"]
        == 7
    )

    out = await env.wait_out_valid()
    env.check_outputs("M-WAKE-NC-PULSE", out, {"io_ncWakeup_valid": 0})
    env.check_outputs("M-OUT-NC-MMIO-INVALID", out, {"io_mmioOut_valid": 0})
    env.check_outputs("M-RESP-DATA", out, {"io_ncOut_bits_data": resp.data})
    env.check_outputs(
        "M-RESP-ERR-10",
        out,
        {
            "io_ncOut_bits_uop_exceptionVec_5": resp.nderr,
            "io_ncOut_bits_uop_exceptionVec_19": resp.error,
        },
    )
    env.check_outputs(
        "M-OUT-NC-PAYLOAD",
        out,
        {
            "io_ncOut_bits_data": resp.data,
            "io_ncOut_bits_paddr": req.paddr,
            "io_ncOut_bits_uop_lqIdx_flag": req.lqIdx_flag,
            "io_ncOut_bits_uop_lqIdx_value": req.lqIdx_value,
            "io_ncOut_bits_uop_exceptionVec_5": resp.nderr,
            "io_ncOut_bits_uop_exceptionVec_19": resp.error,
        },
    )
    assert (
        out.sampled_width("io_ncOut_bits_data")
        == OUTPUT_PORT_WIDTHS["io_ncOut_bits_data"]
        == 64
    )

    fire = await env.consume(ready_hold_cycles=1)
    assert fire["ready"].outputs["io_ncOut_valid"] == 1
    release = fire["release"]
    env.check_outputs(
        "M-OUT-NC-RELEASE",
        release,
        {"io_allocated": 0, "io_slaveId_valid": 0, "io_ncOut_valid": 0},
    )
    env.check_outputs("M-EXC-PULSE", release, {"io_exception_valid": 1})

    expected_exc = expected_exception(req, resp)
    env.check_outputs(
        "M-EXC-PULSE",
        release,
        {"io_exception_valid": expected_exc.pop("io_exception_valid")},
    )
    env.check_outputs(
        "M-EXC-BIT5",
        release,
        {
            "io_exception_bits_uop_exceptionVec_5": expected_exc.pop(
                "io_exception_bits_uop_exceptionVec_5"
            )
        },
    )
    env.check_outputs(
        "M-EXC-BIT19",
        release,
        {
            "io_exception_bits_uop_exceptionVec_19": expected_exc.pop(
                "io_exception_bits_uop_exceptionVec_19"
            )
        },
    )
    env.check_outputs("M-EXC-META", release, expected_exc)

    report, withdrew = await env.wait_exception()
    assert report.outputs["io_exception_valid"] == 1
    env.check_outputs("M-EXC-PULSE", withdrew, {"io_exception_valid": 0})

    finished = await env.finish(timeout_cycles=2, observe_cycles=2)
    assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)
    assert finished.width_issues == ()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_finish_rejects_outstanding_obligation(env):
    """finish must fail instead of silently accepting an in-flight request."""
    req = Request.from_dict(LEGAL_REQUEST)
    accepted = await env.send_request(req)
    assert accepted.outputs["io_allocated"] == 1
    with pytest.raises(AssertionError, match="unsettled completion obligations"):
        await env.finish(timeout_cycles=1, observe_cycles=0)
