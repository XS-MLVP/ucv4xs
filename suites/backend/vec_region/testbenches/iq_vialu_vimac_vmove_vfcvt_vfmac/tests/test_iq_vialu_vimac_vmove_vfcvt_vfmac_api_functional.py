"""Basic transaction-API functional cases on the real native DUT.

Each case drives the DUT only through ``env`` transaction API and checks the
four contract events separately:

* offer drives one sampling edge, accept is confirmed from the post-edge
  ``status.validNum`` increment;
* issue is the first ``deq_0.valid`` same-cycle snapshot after the offer, and is
  compared field-by-field against the caller-owned request through the
  independent structural mapping (``expected_issued_fields``), never against a
  value read back from the DUT;
* success response releases the issued identity and decrements ``validNum``;
* ``finish_transactions`` proves no per-identity obligation is left outstanding.

These are functional cases (``api`` marker, not ``selftest``) and are associated
with the acceptance scenarios they exercise.
"""

import pytest


# A payload that exercises every one-to-one exported field: identity, three
# general source ports (gp/fp/vp ren derived from srcType bits), V0/Vl valid +
# bits, immediate low bits, source-selection metadata and vector write enables.
_FULL_PORT0 = dict(
    fuType=0x0000_0041,
    opcode=0x1A5,
    vm=1,
    src12Rev=1,
    vtype_illegal=1,
    vtype_vma=1,
    vtype_vta=1,
    vtype_vsew=3,
    vtype_vlmul=2,
    srcType_0=0b0101,
    srcType_1=0b0011,
    srcType_2=0b0110,
    v0Ren=1,
    vlRen=1,
    uopIdx=5,
    gpWen=1,
    fpWen=1,
    vpWen=1,
    v0Wen=1,
    selImm=0xA,
    imm=0xFFFF_FFE5,
    frm=3,
    fflagsWen=1,
    vxsatWen=1,
    latency=2,
    robIdx_flag=0,
    robIdx_value=0x2C,
    robIdx_isFormer=0,
    chanelIdx=3,
    psrc_0=0x11,
    psrc_1=0x22,
    psrc_2=0x33,
    psrcV0=0x0A,
    psrcVl=0x1B,
    pdest=0x7E,
    pdestV0=0x1F,
)

_FULL_PORT1 = dict(
    fuType=0x0000_0009,
    opcode=0x3E2,
    vm=0,
    src12Rev=0,
    vtype_illegal=1,
    vtype_vma=0,
    vtype_vta=1,
    vtype_vsew=1,
    vtype_vlmul=3,
    srcType_0=0b0111,
    srcType_1=0b0001,
    srcType_2=0b0010,
    v0Ren=1,
    vlRen=1,
    uopIdx=2,
    gpWen=1,
    fpWen=1,
    vpWen=1,
    v0Wen=1,
    selImm=0x3,
    imm=0x0000_0013,
    frm=1,
    fflagsWen=0,
    vxsatWen=1,
    latency=5,
    robIdx_flag=1,
    robIdx_value=0x9D,
    robIdx_isFormer=1,
    chanelIdx=6,
    psrc_0=0x44,
    psrc_1=0x05,
    psrc_2=0x6A,
    psrcV0=0x12,
    psrcVl=0x07,
    pdest=0x21,
    pdestV0=0x0E,
)


def _deq_identity(request):
    """Return the (flag, value, opcode) identity exported on ``deq_0``."""

    payload = request.payload
    return (payload["robIdx_flag"], payload["robIdx_value"], payload["opcode"])


async def _offer_issue_check(env, request):
    """Offer one request, confirm acceptance, then check its first issue."""

    handle = (await env.offer(request))[0]
    assert handle.offered is True
    assert handle.suppressed is False
    assert handle.accepted is True
    assert int(handle.accept_snapshot.group("status")["validNum"]) == 1

    issue = await env.wait_issue(timeout_cycles=12)
    assert issue.identity == _deq_identity(request)
    env.bind_issue(handle, issue)
    env.check_issue(request, issue)
    return handle, issue


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-SINGLE", "S-ISSUE-PAYLOAD-FIELDS", "S-RESP-SUCCESS-IS1")
async def test_api_port0_full_payload_accept_issue_and_success(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Port 0: full-payload legal transaction is accepted, issued and released."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    request = env.make_request(0, **_FULL_PORT0)
    handle, _ = await _offer_issue_check(env, request)

    settled = await env.respond_success(handle, channel="is1")
    assert handle.completed is True
    assert int(settled.group("status")["validNum"]) == 0
    env.finish_transactions()


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-SINGLE", "S-ISSUE-PAYLOAD-FIELDS", "S-RESP-SUCCESS-IS1")
async def test_api_port1_full_payload_accept_issue_and_success(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Port 1: the independent enqueue port keeps its own payload and identity."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    request = env.make_request(1, **_FULL_PORT1)
    handle, _ = await _offer_issue_check(env, request)

    settled = await env.respond_success(handle, channel="is1")
    assert handle.completed is True
    assert int(settled.group("status")["validNum"]) == 0
    env.finish_transactions()


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-SINGLE", "S-ENQ-NO-MERGE-LEGAL", "S-RESP-SUCCESS-IS1")
async def test_api_two_sequential_transactions_keep_distinct_identities(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Two settled transactions are independent: no merge, no leftover obligation."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    first_payload = dict(_FULL_PORT0, opcode=0x0F1, robIdx_value=0x11, psrc_0=0x01)
    second_payload = dict(_FULL_PORT0, opcode=0x2B7, robIdx_value=0x88, psrc_0=0x7F,
                          srcType_0=0b0001, imm=0x0000_0002, latency=4)

    first = env.make_request(0, **first_payload)
    handle1, _ = await _offer_issue_check(env, first)
    settled1 = await env.respond_success(handle1, channel="is1")
    assert int(settled1.group("status")["validNum"]) == 0

    second = env.make_request(0, **second_payload)
    handle2, _ = await _offer_issue_check(env, second)
    assert handle2.identity != handle1.identity
    settled2 = await env.respond_success(handle2, channel="is1")
    assert int(settled2.group("status")["validNum"]) == 0

    env.finish_transactions()
