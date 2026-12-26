"""Basic real-DUT transaction scenarios for the PTWFilter_1 API."""

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_dtlb.checker import PTWFilterChecker
from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.transactions import (
    CtxInput,
    ExpectedResponse,
    Reply,
    SubmitRequest,
)

VPN = 0x2A5A5A5A5A
MODE = 0
LANE = 0
GET_GPA = 1
FROM_HW_PREFETCH = 1
LIVE_CTX = CtxInput(satp_asid=0x1234, vsatp_asid=0x5678, hgatp_vmid=0x0123)


def _mode0_match(request: SubmitRequest, reply: Reply, ctx: CtxInput) -> bool:
    if request.mode != 0 or reply.s2xlate != request.mode:
        return False
    if not (reply.s1_entry_asid == ctx.satp_asid or reply.s1_entry_perm_g):
        return False
    vpn = request.vpn
    tag = reply.s1_entry_tag
    level = reply.s1_entry_level
    m3 = ((tag >> 24) & 0x7FF) == ((vpn >> 27) & 0x7FF)
    m2 = ((tag >> 15) & 0x1FF) == ((vpn >> 18) & 0x1FF)
    m1 = ((tag >> 6) & 0x1FF) == ((vpn >> 9) & 0x1FF)
    if level == 3:
        return m3
    if level == 2:
        return m3 and m2
    if level == 1:
        return m3 and m2 and m1
    valididx = [
        reply.s1_valididx_0,
        reply.s1_valididx_1,
        reply.s1_valididx_2,
        reply.s1_valididx_3,
        reply.s1_valididx_4,
        reply.s1_valididx_5,
        reply.s1_valididx_6,
        reply.s1_valididx_7,
    ]
    if reply.s1_entry_n:
        low = ((tag >> 1) & 0x1F) == ((vpn >> 4) & 0x1F)
    else:
        low = (tag & 0x3F) == ((vpn >> 3) & 0x3F)
    return m3 and m2 and m1 and low and (reply.s1_entry_n or bool(valididx[vpn & 0x7]))


def _matching_reply(vpn: int) -> Reply:
    return Reply.active(
        s2xlate=0,
        s1_entry_tag=vpn >> 3,
        s1_entry_asid=0x1234,
        s1_entry_vmid=0x1234,
        s1_entry_n=0,
        s1_entry_pbmt=2,
        s1_entry_perm_d=1,
        s1_entry_perm_a=1,
        s1_entry_perm_g=0,
        s1_entry_perm_u=1,
        s1_entry_perm_x=0,
        s1_entry_perm_w=1,
        s1_entry_perm_r=1,
        s1_entry_level=3,
        s1_entry_v=1,
        s1_entry_ppn=0x123456789,
        s1_addr_low=vpn & 0x7,
        s1_ppn_low_0=2,
        s1_ppn_low_1=5,
        s1_valididx_0=1,
        s1_valididx_2=1,
        s1_pteidx_1=1,
        s1_pf=0,
        s1_af=0,
        s2_entry_tag=0x212345678,
        s2_entry_vmid=0x2345,
        s2_entry_n=1,
        s2_entry_pbmt=1,
        s2_entry_ppn=0x23456789A,
        s2_entry_perm_d=0,
        s2_entry_perm_a=1,
        s2_entry_perm_x=1,
        s2_entry_perm_w=0,
        s2_entry_perm_r=1,
        s2_entry_level=2,
        s2_gpf=0,
        s2_gaf=0,
    )


@pytest.mark.api
@pytest.mark.scenario("SC-SEND-WAIT", "SC-SEND-ARB", "SC-FILL-BROADCAST", "SC-FILL-HINT")
async def test_api_basic_mode0_level3_transaction(uca_ptwfilter_dtlb_env, ut_check):
    """Run one submit, walk accept, reply, fill, hint and bounded quiet transaction."""
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    request = SubmitRequest(
        lane=LANE,
        vpn=VPN,
        mode=MODE,
        get_gpa=GET_GPA,
        from_hw_prefetch=FROM_HW_PREFETCH,
    )
    reply = _matching_reply(VPN)
    expected_hit = _mode0_match(request, reply, LIVE_CTX)
    assert expected_hit, "scenario reply must match the submitted key"

    await env.reset()
    empty = await env.apply(ctx=LIVE_CTX)
    checker.check_response(
        "M-WAIT-EMPTY",
        ExpectedResponse.partial("walk", valid=0),
        env.response("walk", empty),
    )

    submitted = await env.submit(request, ctx=LIVE_CTX)
    checker.check_response(
        "M-WAIT-EMPTY",
        ExpectedResponse.partial("walk", valid=0),
        env.response("walk", submitted.snapshot),
    )

    walk = await env.offer_walk(ctx=LIVE_CTX)
    checker.check_response(
        "M-SEND-GROUP-LOWEST",
        ExpectedResponse.partial("walk", valid=1, vpn=VPN, s2xlate=MODE),
        walk,
    )
    checker.check("M-HINT-REQ-ID", expected=0, actual=walk.snapshot.hint.req_id[0])
    checker.check("M-HINT-REQ-FULL", expected=0, actual=walk.snapshot.hint.req_full[0])

    acceptance = await env.accept_walk(ctx=LIVE_CTX, ready=1)
    checker.check(
        "M-SEND-HANDSHAKE",
        expected=(1, 1, 1, VPN, MODE),
        actual=(
            acceptance.offered,
            acceptance.ready,
            acceptance.accepted,
            acceptance.vpn,
            acceptance.s2xlate,
        ),
    )

    after_handshake = await env.apply(ctx=LIVE_CTX)
    checker.check_response(
        "M-SEND-OCCUPY",
        ExpectedResponse.partial("walk", valid=0),
        env.response("walk", after_handshake),
    )

    await env.send_reply(reply, ctx=LIVE_CTX)
    fill = await env.wait_fill(ctx=LIVE_CTX)
    expected_vector = (int(expected_hit), 0, 0)
    checker.check_response(
        "M-FILL-HIT-VECTOR",
        ExpectedResponse.partial(
            "fill",
            valid=1,
            vector_0=expected_vector[0],
            vector_4=expected_vector[1],
            vector_6=expected_vector[2],
        ),
        fill,
    )
    payload_values = dict(reply.to_drive_dict())
    payload_values.pop("valid")
    payload_values["fromHwPrefetch"] = request.from_hw_prefetch
    checker.check_response(
        "M-FILL-PAYLOAD",
        ExpectedResponse.partial("fill", valid=1, **payload_values),
        fill,
    )
    checker.check_response(
        "M-FILL-ATTRIB-GPA",
        ExpectedResponse.partial("fill", valid=1, getGpa_0=GET_GPA),
        fill,
    )
    fast = env.response("fast_hint", fill.snapshot)
    checker.check_response(
        "M-FASTHINT-VALID",
        ExpectedResponse.partial("fast_hint", valid=1),
        fast,
    )
    checker.check_response(
        "M-FASTHINT-KEY",
        ExpectedResponse.partial("fast_hint", valid=1, id=0),
        fast,
    )

    after_fill = await env.apply(ctx=LIVE_CTX)
    hint = env.response("hint_resp", after_fill)
    checker.check_response(
        "M-HINT-RESP",
        ExpectedResponse.partial("hint_resp", valid=1, id=0),
        hint,
    )
    checker.check_response(
        "M-HINT-REPLAY",
        ExpectedResponse.partial("hint_resp", valid=1, replay_all=0),
        hint,
    )
    checker.check_response(
        "M-FASTHINT-VALID",
        ExpectedResponse.partial("fast_hint", valid=0),
        env.response("fast_hint", after_fill),
    )
    checker.check_response(
        "M-FILL-RELEASE",
        ExpectedResponse.partial("fill", valid=0),
        env.response("fill", after_fill),
    )
    await env.finish_check("M-FILL-RELEASE", checker, observe_cycles=2, ctx=LIVE_CTX)
