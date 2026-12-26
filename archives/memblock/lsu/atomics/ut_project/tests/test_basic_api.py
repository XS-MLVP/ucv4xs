"""Basic API functional test for AtomicsUnit scenario S-ACCEPT-IN-IDLE.

One legal AMO.ADD.W sta/std transaction is offered after reset on the real
AtomicsUnit DUT.  Expected values are derived only from the input transaction
history and the port timing in the verification specification, never from the
DUT's current outputs.
"""

import pytest

from ut_project.env import (
    AMO_OPCODE_ADD,
    SIZE_W,
    DcacheResponse,
    DtlbsResponse,
    StaRequest,
    StdRequest,
    encode_fu_op_type,
)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-IN-IDLE")
@pytest.mark.asyncio
async def test_basic_api_accept_in_idle(env, ut_check):
    """Accept one legal non-AMOCAS.Q sta and check its first contract response."""
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_ADD, SIZE_W),
        src0=0x1040,
        rob_idx_flag=1,
        rob_idx_value=0x21,
        rob_idx_is_former=1,
        pdest=0x33,
    )
    std_value = 0xDEADBEEFCAFEBABE
    dtlb_paddr = 0x8058
    dtlb_fullva = 0x1040
    dcache_data = 0x00000000000000000000000087654321

    env.set_static(sbuf_empty=1)
    session = await env.offer_request(
        sta,
        stds=[StdRequest(lane=0, uop_idx=0, src0=std_value, delay_cycles=0)],
        dtlb_responses=[DtlbsResponse(
            paddr=dtlb_paddr,
            gpaddr=0,
            fullva=dtlb_fullva,
            pbmt=0,
            miss=0,
            is_vs_nonleaf=0,
            gpf_ld=0,
            gpf_st=0,
            pf_ld=0,
            pf_st=0,
            af_ld=0,
            af_st=0,
        )],
        dcache_responses=[DcacheResponse(
            data=dcache_data,
            id=0,
            miss=0,
            replay=0,
            error=0,
            tl_denied=0,
            tl_corrupt=0,
        )],
        dcache_ready=1,
        max_cycles=40,
    )

    acceptance = await env.wait_accepted(session, timeout_cycles=8)

    # Idle s_invalid must have io_in.ready=1 so the offered request is accepted
    # on the very first rising edge and only once.
    ut_check(
        "M-ACCEPT-IN-READY",
        expected={
            "accepted": True,
            "offered_cycle": 1,
            "accepted_cycle": 1,
            "waited_cycles": 0,
        },
        actual={
            "accepted": acceptance.accepted,
            "offered_cycle": acceptance.offered_cycle,
            "accepted_cycle": acceptance.accepted_cycle,
            "waited_cycles": acceptance.waited_cycles,
        },
    )

    response = await env.receive_response(session, timeout_cycles=40)

    # Independent identity expectations: the accepted src_0/robIdx/pdest must
    # appear unchanged on dtlb request, toRob and toIntRf.
    rob_identity = (sta.rob_idx_flag, sta.rob_idx_value, sta.rob_idx_is_former)
    dtlb_identity = (sta.src0 & ((1 << 50) - 1), sta.src0, *rob_identity)
    expected_latch = {
        "dtlb_identity": [dtlb_identity],
        "to_rob_identity": [rob_identity],
        "to_int_rf_identity": [sta.pdest],
    }
    actual_latch = {
        "dtlb_identity": sorted({
            (
                event["vaddr"],
                event["fullva"],
                event["robIdx_flag"],
                event["robIdx_value"],
                event["robIdx_isFormer"],
            )
            for event in response.dtlb_requests
        }),
        "to_rob_identity": [
            (
                event["robIdx_flag"],
                event["robIdx_value"],
                event["robIdx_isFormer"],
            )
            for event in response.to_rob_events
        ],
        "to_int_rf_identity": [event["pdest"] for event in response.to_int_rf_events],
    }
    ut_check("M-ACCEPT-IN-LATCH", expected=expected_latch, actual=actual_latch)

    report = await env.finish(session, observe_cycles=2, timeout_cycles=8)
    assert report.completed is True
    assert report.idle is True
    assert report.quiet_cycles == 2
    assert report.to_rob_count == 1
    assert report.to_int_rf_count == 1
    assert report.extra_to_rob == 0
    assert report.extra_to_int_rf == 0
