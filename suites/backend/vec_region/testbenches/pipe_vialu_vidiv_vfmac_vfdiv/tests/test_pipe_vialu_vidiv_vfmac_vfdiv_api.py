"""Basic transaction-API functional tests on the real DUT.

Each case presents one legal issue-queue uop through the accepted transaction
API (:meth:`env.present` / :meth:`env.issue`), derives the expected acceptance,
first contract response, read requests and ex0 entry from the independent input
history, and closes with a bounded ``finish`` ledger.  The environment checker
compares the exported responses, read-request ren/addr, ex0 identity/control and
the documented constant outputs against its own shadow on every edge.

Scope boundaries preserved here (see the verification spec):

* numeric writeback data and post-bypass source selection are out of this
  layer's oracle (``R-FU-NUMERIC`` / ``S-BYPASS-SELECT`` stay unproven), so a
  minimal uop that selects no functional unit is not required to write back;
* ``immType``/``vsew`` exact immediate expansion is a gap, so immediate-path
  values are only checked where the contract forces a known value (immediate
  suppressed to 0) or where the vp read data is the selected source;
* acceptance is not completion: the ledger reports offered/accepted/outstanding
  and the test bounds the observation window instead of waiting forever.

These are real-DUT API tests (``@pytest.mark.api``), not environment self-checks.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.transactions import make_minimal_uop, make_uop


def _uop_id(value, flag=0, is_former=0):
    return (flag, value, is_former)


@pytest.mark.api
@pytest.mark.scenario("S-IS0-ACCEPT")
async def test_api_accept_and_is0_first_response(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """A legal uop is accepted, then its first is0 response and ex0 entry match
    the independent input history within a bounded window."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rob = 0x21
    imm = 0x0A
    uop = make_minimal_uop(
        rob_idx_value=rob,
        imm=imm,
        immType=8,
        vtype_vsew=2,
        latency=0,
    )

    result = await env.present(uop)
    assert result.accepted is True
    assert result.identity == _uop_id(rob)
    assert env.acceptance(_uop_id(rob)) == result.cycle

    # The accepted uop is visible in is0 on the next rising edge; its first
    # contract response (is0 fail/success) is combinational there.
    first = await env.idle_cycle()
    assert first.get("out_is0Resp_fail") == 0
    assert first.get("out_is0Resp_success") == 0

    # Bounded walk: observe both the is1 success and the ex0 entry.
    saw_is1_success = False
    ex0_snapshot = None
    for _ in range(6):
        snapshot = await env.idle_cycle()
        if snapshot.get("out_is1Resp_success"):
            saw_is1_success = True
            assert snapshot.get("out_is1Resp_fail") == 0
        if snapshot.get("out_ex0_valid"):
            ex0_snapshot = snapshot
            break

    assert saw_is1_success, "is1 success for the accepted uop was never observed"
    assert ex0_snapshot is not None, "ex0 entry for the accepted uop was never observed"
    assert ex0_snapshot.get("out_ex0_bits_ctrl_robIdx_value") == rob
    assert ex0_snapshot.get("out_ex0_bits_ctrl_robIdx_flag") == 0
    assert ex0_snapshot.get("out_ex0_bits_ctrl_robIdx_isFormer") == 0
    assert ex0_snapshot.get("out_ex0_bits_data_imm") == imm
    assert ex0_snapshot.get("out_ex0_bits_data_v0") == 0

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]
    assert summary["offered"] == 1
    assert summary["accepted"] == 1


@pytest.mark.api
@pytest.mark.scenario("S-IS1-FORWARD-PASS", "S-READREQ-ISSUE")
async def test_api_forward_and_read_requests(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """is0 is forwarded to is1 and the four read-request channels carry the
    independently derived ren/addr (including vp address truncation)."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rob = 0x33
    psrc0, psrc1, psrc2 = 0x85, 0xC6, 0x47
    v0_bits, vl_bits = 0x1D, 0x1E
    uop = make_uop(
        in_is0Next_bits_robIdx_value=rob,
        in_is0Next_bits_fpRen_0=1,
        in_is0Next_bits_vpRen_0=1,
        in_is0Next_bits_vpRen_1=1,
        in_is0Next_bits_vpRen_2=1,
        in_is0Next_bits_psrc_0=psrc0,
        in_is0Next_bits_psrc_1=psrc1,
        in_is0Next_bits_psrc_2=psrc2,
        in_is0Next_bits_psrcV0_valid=1,
        in_is0Next_bits_psrcV0_bits=v0_bits,
        in_is0Next_bits_psrcVl_valid=1,
        in_is0Next_bits_psrcVl_bits=vl_bits,
        in_is0Next_bits_bypassDelay_0=2,
        in_is0Next_bits_latency=0,
    )

    result = await env.present(uop)
    assert result.accepted is True
    assert result.identity == _uop_id(rob)

    req = await env.idle_cycle()
    assert req.get("out_is1FpRdAddrNext_0_ren") == 1
    assert req.get("out_is1FpRdAddrNext_0_addr") == psrc0 & 0xFF
    assert req.get("out_is1VpRdAddrNext_0_ren") == 1
    assert req.get("out_is1VpRdAddrNext_0_addr") == psrc0 & 0x7F
    assert req.get("out_is1VpRdAddrNext_1_ren") == 1
    assert req.get("out_is1VpRdAddrNext_1_addr") == psrc1 & 0x7F
    assert req.get("out_is1VpRdAddrNext_2_ren") == 1
    assert req.get("out_is1VpRdAddrNext_2_addr") == psrc2 & 0x7F
    assert req.get("out_is1V0RdAddrNext_0_ren") == 1
    assert req.get("out_is1V0RdAddrNext_0_addr") == v0_bits
    assert req.get("out_is1VlRdAddrNext_0_ren") == 1
    assert req.get("out_is1VlRdAddrNext_0_addr") == vl_bits
    for name in (
        "out_is1FpRdAddrNext_0",
        "out_is1VpRdAddrNext_0",
        "out_is1VpRdAddrNext_1",
        "out_is1VpRdAddrNext_2",
        "out_is1V0RdAddrNext_0",
        "out_is1VlRdAddrNext_0",
    ):
        assert req.get(name + "_robIdx_value") == rob
        assert req.get(name + "_robIdx_flag") == 0
        assert req.get(name + "_robIdx_isFormer") == 0

    # is1's first contract response is observed on the following edge.
    resp = await env.idle_cycle()
    assert resp.get("out_is1Resp_success") == 1
    assert resp.get("out_is1Resp_fail") == 0

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]
    assert summary["offered"] == 1
    assert summary["accepted"] == 1


@pytest.mark.api
@pytest.mark.scenario("S-IS1-FORWARD-FAIL", "S-IS0-FAIL-BRANCHES")
async def test_api_is0_fail_blocks_forward(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """rdFail & ldCancel on the is0-resident uop raises the is0 fail response and
    suppresses forwarding and read requests."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rob = 0x44
    uop = make_uop(
        in_is0Next_bits_robIdx_value=rob,
        in_is0Next_bits_vpRen_0=1,
        in_is0Next_bits_psrc_0=0x12,
        in_is0Next_bits_latency=0,
    )

    result = await env.present(uop)
    assert result.accepted is True

    # Next edge: the is0 register holds the uop; rdFail&ldCancel must fail it.
    fail = await env.cycle({"in_is0RdFail": 1, "in_is0LdCancel": 1})
    assert fail.get("out_is0Resp_fail") == 1
    assert fail.get("out_is0Resp_success") == 0
    # A failed uop is not forwarded: no read requests and no is1 response.
    assert fail.get("out_is1VpRdAddrNext_0_ren") == 0
    assert fail.get("out_is1Resp_success") == 0
    assert fail.get("out_is1Resp_fail") == 0

    # Bounded close: the failed uop must not be reported as a completed
    # writeback; it was cancelled by the documented is0-fail contract.
    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]
    assert summary["completed"] == 0
    assert _uop_id(rob) not in [
        entry for _cycle, entry in summary["writebacks"]]


@pytest.mark.api
@pytest.mark.scenario("S-IS0-FAIL-BRANCHES")
async def test_api_is0_wtfail_alone_does_not_fail(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """wtFail alone must not raise is0 fail and must not block forwarding."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rob = 0x77
    uop = make_uop(
        in_is0Next_bits_robIdx_value=rob,
        in_is0Next_bits_vpRen_0=1,
        in_is0Next_bits_psrc_0=0x11,
        in_is0Next_bits_latency=0,
    )

    result = await env.present(uop)
    assert result.accepted is True

    snap = await env.cycle({"in_is0WtFail": 1})
    assert snap.get("out_is0Resp_fail") == 0
    assert snap.get("out_is0Resp_success") == 0
    # wtFail alone does not block forwarding: the vp read request fires.
    assert snap.get("out_is1VpRdAddrNext_0_ren") == 1
    assert snap.get("out_is1VpRdAddrNext_0_addr") == 0x11 & 0x7F

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.api
@pytest.mark.scenario("S-OPERAND-VP-SELECT", "S-EXEC-ENTRY-PAYLOAD")
async def test_api_operand_vp_select_and_ex0_entry(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Three distinct vp read-data words are selected into the ex0 pre-bypass
    entry, together with vl/v0/imm, per the independent input history."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rob = 0x55
    imm = 0x0A
    vp0 = 0x11112222333344445555666677778888
    vp1 = 0xAAAABBBBCCCCDDDDEEEEFFFF00001111
    vp2 = 0x0123456789ABCDEF0123456789ABCDEF
    vl = 0x3C
    uop = make_uop(
        in_is0Next_bits_robIdx_value=rob,
        in_is0Next_bits_vpRen_0=1,
        in_is0Next_bits_vpRen_1=1,
        in_is0Next_bits_vpRen_2=1,
        in_is0Next_bits_imm=imm,
        in_is0Next_bits_immType=8,
        in_is0Next_bits_vtype_vsew=2,
        in_is0Next_bits_latency=0,
    )

    result = await env.present(uop)
    assert result.accepted is True

    await env.idle_cycle()  # is0 forwarded to is1; read requests fire here
    await env.cycle({  # is2 assembles from the presented read data on this edge
        "in_is2VpRdDataNext_0_data": vp0,
        "in_is2VpRdDataNext_1_data": vp1,
        "in_is2VpRdDataNext_2_data": vp2,
        "in_is2VlRdDataNext_0_data": vl,
    })
    await env.idle_cycle()  # is2 registered; ex0 samples on this edge
    ex0 = await env.idle_cycle()  # ex0 entry visible

    assert ex0.get("out_ex0_valid") == 1
    assert ex0.get("out_ex0_bits_ctrl_robIdx_value") == rob
    assert ex0.get("out_ex0_bits_data_src_0") == vp0
    assert ex0.get("out_ex0_bits_data_src_1") == vp1
    assert ex0.get("out_ex0_bits_data_src_2") == vp2
    assert ex0.get("out_ex0_bits_data_vl") == vl
    assert ex0.get("out_ex0_bits_data_v0") == 0
    assert ex0.get("out_ex0_bits_data_imm") == imm

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.api
@pytest.mark.scenario("S-OPERAND-SRC0-IMM")
async def test_api_operand_src0_immediate_suppressed_by_fp_ren(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """src_0 immediate is suppressed when fpRen_0 is set (vpRen_0=0); src_1/2
    still select their vp read data regardless of fpRen."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rob = 0x66
    vp0_sentinel = 0xDEADBEEFDEADBEEFDEADBEEFDEADBEEF
    vp1 = 0x0000000000000000FFFFFFFFFFFFFFFF
    vp2 = 0xFFFFFFFFFFFFFFFF0000000000000000
    uop = make_uop(
        in_is0Next_bits_robIdx_value=rob,
        in_is0Next_bits_fpRen_0=1,
        in_is0Next_bits_vpRen_1=1,
        in_is0Next_bits_vpRen_2=1,
        in_is0Next_bits_imm=0x1F,
        in_is0Next_bits_immType=8,
        in_is0Next_bits_vtype_vsew=2,
        in_is0Next_bits_latency=0,
    )

    result = await env.present(uop)
    assert result.accepted is True

    await env.idle_cycle()
    await env.cycle({
        "in_is2VpRdDataNext_0_data": vp0_sentinel,
        "in_is2VpRdDataNext_1_data": vp1,
        "in_is2VpRdDataNext_2_data": vp2,
        "in_is2VlRdDataNext_0_data": 0x05,
    })
    await env.idle_cycle()
    ex0 = await env.idle_cycle()

    assert ex0.get("out_ex0_valid") == 1
    # fpRen_0=1, vpRen_0=0 -> immediate suppressed to 0; the vp sentinel must
    # not leak into src_0.
    assert ex0.get("out_ex0_bits_data_src_0") == 0
    assert ex0.get("out_ex0_bits_data_src_1") == vp1
    assert ex0.get("out_ex0_bits_data_src_2") == vp2

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.api
@pytest.mark.scenario("S-CONST-OUT")
async def test_api_constant_outputs_hold_across_transaction(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """v0 writeback data, rob exceptionVec_2 and is0 success stay 0 for a legal
    transaction across the bounded observation window."""
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rob = 0x88
    uop = make_minimal_uop(rob_idx_value=rob, latency=0)
    result = await env.present(uop)
    assert result.accepted is True

    for _ in range(6):
        snapshot = await env.idle_cycle()
        assert snapshot.get("out_v0WbNext_data") == 0
        assert snapshot.get("out_robWbNext_bits_exceptionVec_2") == 0
        assert snapshot.get("out_is0Resp_success") == 0

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]
