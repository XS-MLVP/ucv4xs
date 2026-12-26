"""Basic API functional test on the real UncacheEntry DUT.

One active verification scenario (S-ALLOC-NC) is exercised end to end through
the public transaction API: request presentation and acceptance, the first
contract response (bus request), independent expected values, consumption,
one-cycle exception report, and bounded finish with no residual occupancy.
"""

import pytest

from ut_project.env import (
    IDLE_OUTPUTS,
    Request,
    Response,
    expected_bus_payload,
    expected_exception,
)


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-NC")
async def test_basic_api(env):
    """Run one minimal legal NC transaction and check it at contract points."""
    req = Request(
        nc=1,
        mmio=0,
        robIdx_flag=1,
        robIdx_value=0x2A,
        robIdx_isFormer=1,
        lqIdx_flag=1,
        lqIdx_value=0x5B,
        vaddr=0x1ABCDEF0123,
        fullva=0x123456789ABCDEF0,
        paddr=0x123456789AB8,
        gpaddr=0x0F1E2D3C4B5A6978,
        mask=0xA5C3,
        memBackTypeMM=1,
        isHyper=1,
        isForVSnonLeafPTE=0,
        exception_bits=(23, 13, 6),
    )
    resp = Response(data=0xDEADBEEFCAFEBABE, nderr=0, error=0)
    sid = 0x9

    # Request presentation and acceptance are distinct observations.
    phases = await env.send_request_phases(req)
    sent = phases.sent
    save = phases.accepted
    assert sent.inputs["io_req_valid"] == 1
    assert sent.outputs["io_allocated"] == 0
    assert save.outputs["io_allocated"] == 1
    assert save.tick is not None and sent.tick is not None
    assert save.tick > sent.tick
    assert save.outputs["io_slaveId_valid"] == 0
    assert save.outputs["io_uncache_req_valid"] == 0
    assert save.outputs["io_ncWakeup_valid"] == 0
    assert save.outputs["io_mmioWakeup_valid"] == 0
    assert save.outputs["io_ncOut_valid"] == 0
    assert save.outputs["io_mmioOut_valid"] == 0
    assert save.outputs["io_exception_valid"] == 0

    env.check_outputs(
        "M-ALLOC-NC-SAVE",
        save,
        {"io_allocated": 1, "io_uncache_req_bits_nc": 1},
    )
    env.check_outputs("M-ALLOC-NC-NOSELECT", save, {"io_mmioSelect": 0})

    # First contract response after acceptance: the bus request.
    bus = await env.handshake_bus_request(max_cycles=8)
    bus_valid = bus["valid"]
    assert bus_valid.outputs["io_uncache_req_valid"] == 1
    assert bus["ready"].outputs["io_uncache_req_valid"] == 1
    assert bus["ready"].inputs["io_uncache_req_ready"] == 1
    assert bus["accepted"].outputs["io_uncache_req_valid"] == 0
    env.check_outputs("M-ALLOC-NC-NOSELECT", bus_valid, {"io_mmioSelect": 0})

    expected_payload = expected_bus_payload(req)
    actual_payload = {name: bus_valid.outputs[name] for name in expected_payload}
    assert actual_payload == expected_payload, (
        f"bus request payload mismatch: expected={expected_payload} "
        f"actual={actual_payload}"
    )
    assert expected_payload["io_uncache_req_bits_mask"] == 0xA5

    # ID binding, response capture, wakeup and consume output.
    id_setup, id_result = await env.send_id_response(mid=0, sid=sid)
    assert id_setup.inputs["io_uncache_idResp_valid"] == 1
    assert id_setup.outputs["io_slaveId_valid"] == 0
    assert id_result.outputs["io_slaveId_valid"] == 1
    assert id_result.outputs["io_slaveId_bits"] == sid

    resp_setup, resp_result = await env.send_response(
        resp.data, resp.nderr, resp.error
    )
    assert resp_setup.inputs["io_uncache_resp_valid"] == 1
    assert resp_setup.outputs["io_ncWakeup_valid"] == 0
    assert resp_setup.outputs["io_ncOut_valid"] == 0
    assert resp_result.outputs["io_ncWakeup_valid"] == 1
    assert resp_result.outputs["io_mmioWakeup_valid"] == 0
    assert resp_result.outputs["io_ncWakeup_bits_flag"] == req.lqIdx_flag
    assert resp_result.outputs["io_ncWakeup_bits_value"] == req.lqIdx_value
    assert resp_result.outputs["io_ncOut_valid"] == 0

    wake = await env.wait_wakeup(max_cycles=2)
    assert wake.tick == resp_result.tick

    out = await env.wait_out_valid(max_cycles=2)
    assert out.outputs["io_ncOut_valid"] == 1
    assert out.outputs["io_mmioOut_valid"] == 0
    assert out.outputs["io_mmioSelect"] == 0
    assert out.outputs["io_ncWakeup_valid"] == 0
    expected_out = {
        "io_ncOut_bits_data": resp.data,
        "io_ncOut_bits_paddr": req.paddr,
        "io_ncOut_bits_uop_lqIdx_flag": req.lqIdx_flag,
        "io_ncOut_bits_uop_lqIdx_value": req.lqIdx_value,
        "io_ncOut_bits_uop_exceptionVec_5": resp.nderr,
        "io_ncOut_bits_uop_exceptionVec_19": resp.error,
    }
    actual_out = {name: out.outputs[name] for name in expected_out}
    assert actual_out == expected_out, (
        f"consume output mismatch: expected={expected_out} actual={actual_out}"
    )

    # Consume handshake, release, one-cycle exception report and withdrawal.
    fire = await env.consume(ready_hold_cycles=0, max_cycles=4)
    assert fire["valid"].outputs["io_ncOut_valid"] == 1
    assert fire["ready"].outputs["io_ncOut_valid"] == 1
    assert fire["ready"].inputs["io_ncOut_ready"] == 1
    release = fire["release"]
    assert release.outputs["io_allocated"] == 0
    assert release.outputs["io_slaveId_valid"] == 0
    assert release.outputs["io_ncOut_valid"] == 0
    assert release.outputs["io_mmioOut_valid"] == 0
    assert release.outputs["io_uncache_req_valid"] == 0
    assert release.outputs["io_exception_valid"] == 1

    expected_exc = expected_exception(req, resp)
    actual_exc = {name: release.outputs[name] for name in expected_exc}
    assert actual_exc == expected_exc, (
        f"exception payload mismatch: expected={expected_exc} actual={actual_exc}"
    )

    report, withdrew = await env.wait_exception(max_cycles=2)
    assert report.tick == release.tick
    assert report.outputs["io_exception_valid"] == 1
    assert withdrew.outputs["io_exception_valid"] == 0

    # Bounded completion: no outstanding obligation and no extra outputs.
    finished = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert all(finished.outputs[name] == 0 for name in IDLE_OUTPUTS)
    assert finished.width_issues == ()
