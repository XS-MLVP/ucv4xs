"""Temporary flow probe for the UncacheEntry environment (replaced by proper selftests)."""

import pytest

from ut_project.env import (
    Request,
    Response,
    expected_bus_payload,
    expected_exception,
    expected_out,
    expected_wakeup,
)


@pytest.mark.selftest
async def test_env_basic_flow(env):
    req = Request(
        nc=1,
        mmio=0,
        robIdx_flag=1,
        robIdx_value=0x12,
        robIdx_isFormer=1,
        lqIdx_flag=1,
        lqIdx_value=0x55,
        vaddr=0x123456789ABCD,
        fullva=0xFEDCBA9876543210,
        paddr=0x123456789ABC,
        gpaddr=0x0F1E2D3C4B5A6978,
        mask=0xA5C3,
        memBackTypeMM=1,
        isHyper=1,
        isForVSnonLeafPTE=1,
        exception_bits=(23, 13, 6),
    )
    resp = Response(data=0x1122334455667788, nderr=1, error=0)
    save = await env.send_request(req)
    assert save.outputs["io_allocated"] == 1
    assert save.outputs["io_uncache_req_valid"] == 0
    assert save.outputs["io_uncache_req_bits_nc"] == 1

    hs = await env.handshake_bus_request()
    assert hs["valid"].outputs["io_uncache_req_valid"] == 1
    assert hs["accepted"].outputs["io_uncache_req_valid"] == 0
    env.check_outputs("SELFTEST-REQ", hs["valid"], expected_bus_payload(req))

    id_setup, id_result = await env.send_id_response(mid=0, sid=0x5)
    assert id_result.outputs["io_slaveId_valid"] == 1, id_result.outputs
    assert id_result.outputs["io_slaveId_bits"] == 0x5
    assert id_result.outputs["io_allocated"] == 1

    resp_setup, resp_result = await env.send_response(
        data=resp.data, nderr=resp.nderr, error=resp.error
    )
    wake = await env.wait_wakeup()
    assert wake.outputs["io_ncWakeup_valid"] == 1
    assert wake.outputs["io_mmioWakeup_valid"] == 0
    assert wake.outputs["io_ncWakeup_bits_flag"] == req.lqIdx_flag
    assert wake.outputs["io_ncWakeup_bits_value"] == req.lqIdx_value

    out_snap = await env.wait_out_valid()
    assert out_snap.outputs["io_ncOut_valid"] == 1
    assert out_snap.outputs["io_mmioOut_valid"] == 0
    assert out_snap.outputs["io_mmioSelect"] == 0
    expected_out_fields = {
        "io_ncOut_bits_data": resp.data,
        "io_ncOut_bits_paddr": req.paddr,
        "io_ncOut_bits_uop_lqIdx_flag": req.lqIdx_flag,
        "io_ncOut_bits_uop_lqIdx_value": req.lqIdx_value,
        "io_ncOut_bits_uop_exceptionVec_5": resp.nderr,
        "io_ncOut_bits_uop_exceptionVec_19": resp.error,
    }
    env.check_outputs("SELFTEST-OUT", out_snap, expected_out_fields)

    done = await env.consume(ready_hold_cycles=1)
    assert done["valid"].outputs["io_ncOut_valid"] == 1
    assert done["ready"].outputs["io_ncOut_valid"] == 1
    assert done["release"].outputs["io_allocated"] == 0
    assert done["release"].outputs["io_exception_valid"] == 1
    assert done["release"].outputs["io_slaveId_valid"] == 0
    env.check_outputs("SELFTEST-EXC", done["release"], expected_exception(req, resp))
    report, withdrew = await env.wait_exception()
    assert withdrew.outputs["io_exception_valid"] == 0
