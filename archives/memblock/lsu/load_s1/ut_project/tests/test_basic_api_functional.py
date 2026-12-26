"""Real-DUT basic transaction API functional scenarios for LoadUnitS1.

Every test in this module is a real DUT functional case (@pytest.mark.api),
not a self-test: it drives complete legal cycle transactions through
LoadUnitS1Env.offer/cycle/drain, lets the monitor capture the first
post-edge public-port response, compares against the independent candidate
oracle in model.py (inferred basis, never reads DUT internals/outputs to
build expected), and settles the per-uid obligation ledger with a bounded drain.

Scenario association follows ut_project/docs/spec/verification/LoadUnitS1.md.
Open/conflicting behaviors (bp action set, specialModeReplay, tlbReqKill
extension, nuke slot range, 6-bit perf counting) are intentionally not modeled
here and remain unproven.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from model import (
    advance_redirect,
    expected_minimal_noquery,
    initial_redirect_state,
    kill_for,
)
from transactions import (
    CycleRequest,
    PipeInRequest,
    RedirectRequest,
    TlbResponse,
)


def _minimal_pipe_in(**overrides) -> PipeInRequest:
    """Legal minimal noQuery pipeIn fields (valid=1, noQuery=1, neutral encodings)."""

    fields = PipeInRequest.idle().as_dict()
    fields.update({"valid": 1, "noQuery": 1})
    fields.update(overrides)
    return PipeInRequest(fields)


def _tlb_resp(**overrides) -> TlbResponse:
    fields = TlbResponse.idle().as_dict()
    fields.update(overrides)
    return TlbResponse(fields)


def _redirect(**overrides) -> RedirectRequest:
    fields = RedirectRequest.idle().as_dict()
    fields.update(overrides)
    return RedirectRequest(fields)


def _idle_request(**channels) -> CycleRequest:
    return replace(CycleRequest.idle(), **channels)


async def _bounded_drain(env, *, cycles: int = 2, hold: dict[str, int] | None = None):
    """Drain a bounded idle window, checking no response and payload hold."""

    snapshots = []
    for _ in range(cycles):
        outcome = await env.drain()
        assert outcome.offered is False
        assert outcome.accepted is False
        assert outcome.cancelled is False
        assert outcome.completed is False
        assert outcome.response.valid == 0
        if hold is not None:
            for port, value in hold.items():
                assert outcome.snapshot[port] == value, (
                    f"idle payload hold violated on {port}: "
                    f"expected 0x{value:x}, got 0x{outcome.snapshot[port]:x}"
                )
        snapshots.append(outcome)
    return snapshots


def _hold_ports(paddr: int, vaddr: int, mask: int, fullva: int) -> dict[str, int]:
    return {
        "io_pipeOut_bits_paddr": paddr,
        "io_pipeOut_bits_vaddr": vaddr,
        "io_pipeOut_bits_mask": mask,
        "io_pipeOut_bits_fullva": fullva,
    }


@pytest.mark.api
@pytest.mark.scenario("SC-PIPEOUT-PASS")
async def test_api_minimal_noquery_pipeout_passthrough(env):
    """Distinct pipeIn fields pass through pipeOut on the first valid response."""

    await env.reset()
    vaddr = 0x2_5555_AAAA_1234
    paddr = 0xABCD_EF01_2345
    mask = 0xA5C3
    tlb_fullva = 0x1111_2222_3333_4444
    pipe_in = _minimal_pipe_in(
        accessType_pftCoh=1,
        uop_exceptionVec_23=1,
        uop_exceptionVec_19=1,
        uop_exceptionVec_15=0,
        uop_exceptionVec_7=1,
        uop_exceptionVec_6=0,
        uop_isRVC=1,
        uop_ftqPtr_flag=1,
        uop_ftqPtr_value=0x2A,
        uop_ftqOffset=0x15,
        uop_fuOpType=0xABC,
        uop_rfWen=1,
        uop_fpWen=1,
        uop_vecWen=1,
        uop_v0Wen=0,
        uop_pdest=0x5A,
        uop_robIdx_flag=0,
        uop_robIdx_value=0xA5,
        uop_robIdx_isFormer=1,
        uop_storeSetHit=1,
        uop_waitSqIdx_first_flag=1,
        uop_waitSqIdx_second_flag=0,
        uop_waitSqIdx_value=0x2A,
        uop_loadWaitBit=1,
        uop_loadWaitStrict=1,
        uop_lqIdx_flag=1,
        uop_lqIdx_value=0x55,
        uop_sqIdx_first_flag=0,
        uop_sqIdx_second_flag=1,
        uop_sqIdx_value=0x2B,
        vaddr=vaddr,
        fullva=0xAAAA_BBBB_CCCC_DDDD,
        size=3,
        mask=mask,
        paddr=paddr,
        align=1,
        unalignHead=0,
        mshrId=0xA,
        replayQueueIdx=0x2A,
        uncacheReplay=0,
        ncReplay=0,
    )
    tlb = _tlb_resp(
        valid=1,
        miss=0,
        fullva=tlb_fullva,
        gpaddr_0=0x5555_6666_7777_8888,
        pbmt_0=0x2,
        excp_0_vaNeedExt=1,
        excp_0_isHyper=1,
        isForVSnonLeafPTE=1,
        paddr_0=0x9999_8888_7777,
        paddr_1=0x7777_6666_5555,
    )
    request = _idle_request(pipe_in=pipe_in, tlb_resp=tlb)
    tick_before = env.backend.tick

    outcome = await env.offer(request)
    assert outcome.uid == 0
    assert outcome.offered is True
    assert outcome.accepted is True
    assert outcome.cancelled is False
    assert outcome.completed is True
    assert env.backend.tick > tick_before
    assert outcome.snapshot.phase == "RISING_STABLE"
    response = outcome.response
    assert response.valid == 1
    assert response.paddr == paddr
    assert response.vaddr == vaddr
    assert response.mask == mask
    assert response.uop_pdest == 0x5A
    assert response.uop_fuOpType == 0xABC
    assert response.fullva == tlb_fullva
    assert response.uop_trigger == 0xF
    assert response.tlbAccessResult == 1

    await _bounded_drain(env, hold=_hold_ports(paddr, vaddr, mask, tlb_fullva))
    status = await env.finish(timeout_cycles=10)
    assert status.cycles_checked == 3
    assert status.offered == 1
    assert status.accepted == 1
    assert status.completed == 1
    assert status.cancelled == 0
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-PADDR-SELECT")
async def test_api_noquery_paddr_selection_outputs(env):
    """noQuery selects pipeIn/bypass paddr for every paddr output; tlbResp is ignored."""

    await env.reset()
    paddr = 0x1234_5678_9AB5
    vaddr = 0x1_0000_0000_0000
    tlb_paddr_0 = 0x1111_0000_0000
    tlb_paddr_1 = 0x2222_0000_0000
    assert paddr not in (tlb_paddr_0, tlb_paddr_1)
    tlb = _tlb_resp(valid=1, miss=0, paddr_0=tlb_paddr_0, paddr_1=tlb_paddr_1)
    request = CycleRequest.minimal_legal(
        vaddr=vaddr, paddr=paddr, mask=0x0FF1, fullva=0x0, tlb_resp=tlb
    )

    outcome = await env.offer(request)
    assert outcome.accepted is True
    assert outcome.completed is True
    assert outcome.response.valid == 1
    assert outcome.response.paddr == paddr
    snapshot = outcome.snapshot
    assert snapshot["io_tlbPAddr"] == paddr
    assert snapshot["io_dcachePAddr"] == paddr
    assert snapshot["io_storeForwardReq_paddr"] == paddr
    assert snapshot["io_mshrForwardReq_paddr"] == paddr
    assert snapshot["io_tldForwardReq_paddr"] == paddr
    assert snapshot["io_dataPathMeta_bits_bankOffset"] == (paddr & 0xF)

    await _bounded_drain(env, hold=_hold_ports(paddr, vaddr, 0x0FF1, 0))
    status = await env.finish(timeout_cycles=10)
    assert status.offered == 1
    assert status.accepted == 1
    assert status.completed == 1
    assert status.cancelled == 0
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-TLB-MERGE")
async def test_api_noquery_tlb_fields_passthrough(env):
    """TLB response fields merge into pipeOut; noQuery forces non-hit semantics."""

    await env.reset()
    pipe_fullva = 0xAAAA_0000_0000_0001
    tlb_fullva = 0xBBBB_0000_0000_0002
    assert pipe_fullva != tlb_fullva
    gpaddr = 0xCCCC_0000_0000_0003
    pipe_in = _minimal_pipe_in(
        vaddr=0x2_0000_0000_0100,
        paddr=0x0000_1234_5678_9ABC,
        fullva=pipe_fullva,
        mask=0x000F,
    )
    tlb = _tlb_resp(
        valid=1,
        miss=0,
        fullva=tlb_fullva,
        gpaddr_0=gpaddr,
        pbmt_0=0x3,
        excp_0_vaNeedExt=1,
        excp_0_isHyper=1,
        excp_0_gpf_ld=1,
        excp_0_pf_ld=1,
        excp_0_af_ld=1,
        isForVSnonLeafPTE=1,
    )
    request = _idle_request(pipe_in=pipe_in, tlb_resp=tlb)

    outcome = await env.offer(request)
    assert outcome.accepted is True
    assert outcome.completed is True
    response = outcome.response
    assert response.valid == 1
    assert response.fullva == tlb_fullva
    assert response.fullva != pipe_fullva
    assert response.gpaddr == gpaddr
    assert response.tlbAccessResult == 1
    assert response.pbmt == 0
    assert response.tlbException_vaNeedExt == 1
    assert response.tlbException_isHyper == 1
    assert response.isForVSnonLeafPTE == 1
    # tlbHit requires ~noQuery, so generated exception bits stay cleared.
    assert response.uop_exceptionVec_13 == 0
    assert response.uop_exceptionVec_5 == 0
    assert response.uop_exceptionVec_21 == 0

    await _bounded_drain(
        env,
        hold={
            "io_pipeOut_bits_fullva": tlb_fullva,
            "io_pipeOut_bits_gpaddr": gpaddr,
            "io_pipeOut_bits_pbmt": 0,
            "io_pipeOut_bits_tlbAccessResult": 1,
        },
    )
    status = await env.finish(timeout_cycles=10)
    assert status.offered == 1
    assert status.accepted == 1
    assert status.completed == 1
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-EXC-FLAGS")
async def test_api_noquery_exception_bits_and_tail_subset(env):
    """Non-hit (noQuery) clears generated exception bits; pass-through bits follow inputs."""

    await env.reset()
    pattern = {23: 1, 19: 1, 15: 0, 7: 1, 6: 0}
    pipe_in = _minimal_pipe_in(
        vaddr=0x1_0000_0000_1000,
        paddr=0x0000_0000_00A000,
        **{f"uop_exceptionVec_{bit}": value for bit, value in pattern.items()},
    )
    tlb = _tlb_resp(
        valid=1,
        miss=0,
        excp_0_gpf_ld=1,
        excp_0_pf_ld=1,
        excp_0_af_ld=1,
    )
    request = _idle_request(pipe_in=pipe_in, tlb_resp=tlb)
    # Independent expected from the candidate model plus the combinational tail
    # exceptionVec subset required by S1-EXC/SC-EXC-FLAGS.
    expected = expected_minimal_noquery(request)
    for bit, value in pattern.items():
        expected[f"io_unalignTail_bits_uop_exceptionVec_{bit}"] = value

    outcome = await env.offer(request, expected=expected)
    assert outcome.accepted is True
    assert outcome.completed is True
    response = outcome.response
    assert response.valid == 1
    assert response.uop_exceptionVec_13 == 0
    assert response.uop_exceptionVec_5 == 0
    assert response.uop_exceptionVec_21 == 0
    for bit, value in pattern.items():
        assert response[f"uop_exceptionVec_{bit}"] == value
        assert outcome.snapshot[f"io_unalignTail_bits_uop_exceptionVec_{bit}"] == value

    await _bounded_drain(env, hold=_hold_ports(0x0000_0000_00A000, 0x1_0000_0000_1000, 0, 0))
    status = await env.finish(timeout_cycles=10)
    assert status.offered == 1
    assert status.accepted == 1
    assert status.completed == 1
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-META")
async def test_api_noquery_datapath_meta_mapping(env):
    """dataPathMeta fields derive from the current valid pipeIn transaction."""

    await env.reset()
    paddr = 0x0000_0000_0009
    vaddr = 0x1_0000_0000_2000
    pipe_in = _minimal_pipe_in(
        vaddr=vaddr,
        paddr=paddr,
        uop_fuOpType=0x5A7,
        uop_fpWen=1,
        unalignHead=0,
        uncacheReplay=0,
        ncReplay=0,
    )
    request = _idle_request(pipe_in=pipe_in)

    outcome = await env.offer(request)
    assert outcome.accepted is True
    assert outcome.completed is True
    snapshot = outcome.snapshot
    assert snapshot["io_dataPathMeta_valid"] == 1
    assert snapshot["io_dataPathMeta_bits_bankOffset"] == (paddr & 0xF)
    assert snapshot["io_dataPathMeta_bits_fuOpType"] == 0x5A7
    assert snapshot["io_dataPathMeta_bits_fpWen"] == 1
    assert snapshot["io_dataPathMeta_bits_isUnalignHead"] == 0
    assert snapshot["io_dataPathMeta_bits_isNCReplay"] == 0
    assert snapshot["io_dataPathMeta_bits_isMMIOReplay"] == 0

    await _bounded_drain(env, hold=_hold_ports(paddr, vaddr, 0, 0))
    status = await env.finish(timeout_cycles=10)
    assert status.offered == 1
    assert status.accepted == 1
    assert status.completed == 1
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-PREF")
async def test_api_noquery_prefetch_outputs(env):
    """Minimal legal cycle: prefetch hints stay clear and swInstrPrefetch vaddr follows pipeIn."""

    await env.reset()
    vaddr = 0x3_1234_5678_9ABC
    pipe_in = _minimal_pipe_in(
        vaddr=vaddr,
        paddr=0x0000_0000_001000,
        entrance=0,
        accessType_instrType=0,
        accessType_pftType=0,
    )
    request = _idle_request(pipe_in=pipe_in)

    outcome = await env.offer(request)
    assert outcome.accepted is True
    assert outcome.completed is True
    snapshot = outcome.snapshot
    assert snapshot["io_prefetchTrainHint"] == 0
    assert snapshot["io_swInstrPrefetch_valid"] == 0
    assert snapshot["io_swInstrPrefetch_bits_vaddr"] == vaddr
    assert outcome.response.valid == 1

    await _bounded_drain(env, hold=_hold_ports(0x0000_0000_001000, vaddr, 0, 0))
    status = await env.finish(timeout_cycles=10)
    assert status.offered == 1
    assert status.accepted == 1
    assert status.completed == 1
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-REG")
async def test_api_valid_idle_valid_register_timing(env):
    """pipeOutValid follows ~kill & pipeIn.valid and payload holds across idle cycles."""

    await env.reset()
    a_paddr, a_vaddr = 0x0000_1111_2222_3333, 0x1_0000_0000_4000
    b_paddr, b_vaddr = 0x0000_4444_5555_6666, 0x2_0000_0000_5000
    first = await env.offer(
        CycleRequest.minimal_legal(vaddr=a_vaddr, paddr=a_paddr, mask=0x0003)
    )
    assert first.accepted is True
    assert first.completed is True
    assert first.response.valid == 1
    assert first.snapshot["io_pipeOut_valid"] == 1
    assert first.snapshot["io_pipeOut_bits_paddr"] == a_paddr

    idle = await env.drain()
    assert idle.response.valid == 0
    assert idle.snapshot["io_pipeOut_valid"] == 0
    assert idle.snapshot["io_pipeOut_bits_paddr"] == a_paddr
    assert idle.snapshot["io_pipeOut_bits_vaddr"] == a_vaddr

    second = await env.offer(
        CycleRequest.minimal_legal(vaddr=b_vaddr, paddr=b_paddr, mask=0x000C)
    )
    assert second.accepted is True
    assert second.completed is True
    assert second.response.valid == 1
    assert second.snapshot["io_pipeOut_bits_paddr"] == b_paddr
    assert second.snapshot["io_pipeOut_bits_vaddr"] == b_vaddr
    assert second.snapshot["io_pipeOut_bits_mask"] == 0x000C
    assert second.snapshot.tick > idle.snapshot.tick > first.snapshot.tick

    last_idle = await env.drain()
    assert last_idle.response.valid == 0
    assert last_idle.snapshot["io_pipeOut_bits_paddr"] == b_paddr
    status = await env.finish(timeout_cycles=10)
    assert status.cycles_checked == 4
    assert status.offered == 2
    assert status.accepted == 2
    assert status.completed == 2
    assert status.cancelled == 0
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-KILLPATH-COMB")
async def test_api_valid_killpath_comb_and_idle_kills(env):
    """Accepted cycle clears downstream kills; empty cycle sets all kills and meta invalid."""

    await env.reset()
    paddr, vaddr = 0x0000_0000_00B000, 0x1_0000_0000_6000
    request = CycleRequest.minimal_legal(vaddr=vaddr, paddr=paddr, mask=0x0001)

    accepted = await env.offer(request)
    assert accepted.accepted is True
    assert accepted.completed is True
    snapshot = accepted.snapshot
    assert snapshot["io_tlbReqKill"] == 0
    assert snapshot["io_dcacheKill"] == 0
    assert snapshot["io_sqForwardKill"] == 0
    assert snapshot["io_sbufferForwardKill"] == 0
    assert snapshot["io_uncacheForwardKill"] == 0
    assert snapshot["io_dataPathMeta_valid"] == 1
    assert accepted.response.valid == 1

    idle = await env.drain()
    assert idle.response.valid == 0
    idle_snapshot = idle.snapshot
    assert idle_snapshot["io_tlbReqKill"] == 1
    assert idle_snapshot["io_dcacheKill"] == 1
    assert idle_snapshot["io_sqForwardKill"] == 1
    assert idle_snapshot["io_sbufferForwardKill"] == 1
    assert idle_snapshot["io_uncacheForwardKill"] == 1
    assert idle_snapshot["io_dataPathMeta_valid"] == 0
    assert idle_snapshot["io_unalignTail_valid"] == 0
    assert idle_snapshot["io_prefetchTrainHint"] == 0
    assert idle_snapshot["io_swInstrPrefetch_valid"] == 0

    await _bounded_drain(env, cycles=1, hold=_hold_ports(paddr, vaddr, 0x0001, 0))
    status = await env.finish(timeout_cycles=10)
    assert status.cycles_checked == 3
    assert status.offered == 1
    assert status.accepted == 1
    assert status.completed == 1
    assert status.cancelled == 0
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-KILL-REDIR")
async def test_api_redirect_kill_cancels_offer_but_writes_payload(env):
    """Current redirect match cancels the offer (pipeOutValid=0) yet writes payload."""

    await env.reset()
    paddr, vaddr = 0x0000_0000_00C000, 0x1_0000_0000_7000
    pipe_in = _minimal_pipe_in(
        vaddr=vaddr,
        paddr=paddr,
        mask=0x0003,
        uop_robIdx_flag=0,
        uop_robIdx_value=0x5A,
        uop_robIdx_isFormer=0,
    )
    redirect = _redirect(
        valid=1,
        level=1,
        robIdx_flag=0,
        robIdx_value=0x5A,
        robIdx_isFormer=0,
    )
    request = _idle_request(pipe_in=pipe_in, redirect=redirect)

    # Independent kill check from the redirect pipeline model (post-edge state).
    post_state = advance_redirect(initial_redirect_state(), redirect)
    assert kill_for(pipe_in, redirect, post_state) == 1

    # Payload/combinational expected comes from the minimal noQuery oracle with
    # the redirect cleared, then kill-controlled outputs are set per S1-KILLPATH
    # and S1-REG (kill does not gate payload writes).
    expected = expected_minimal_noquery(replace(request, redirect=RedirectRequest.idle()))
    expected.update(
        {
            "io_pipeOut_valid": 0,
            "io_tlbReqKill": 1,
            "io_dcacheKill": 1,
            "io_sqForwardKill": 1,
            "io_sbufferForwardKill": 1,
            "io_uncacheForwardKill": 1,
            "io_dataPathMeta_valid": 0,
            "io_unalignTail_valid": 0,
            "io_prefetchTrainHint": 0,
            "io_swInstrPrefetch_valid": 0,
        }
    )

    outcome = await env.offer(request, expected=expected)
    assert outcome.offered is True
    assert outcome.accepted is False
    assert outcome.cancelled is True
    assert outcome.completed is False
    assert outcome.response.valid == 0
    assert outcome.response.paddr == paddr
    assert outcome.response.vaddr == vaddr
    assert outcome.snapshot["io_tlbReqKill"] == 1
    assert outcome.snapshot["io_dcacheKill"] == 1
    assert outcome.snapshot["io_sqForwardKill"] == 1
    assert outcome.snapshot["io_sbufferForwardKill"] == 1
    assert outcome.snapshot["io_uncacheForwardKill"] == 1
    assert outcome.snapshot["io_dataPathMeta_valid"] == 0

    await _bounded_drain(env, hold=_hold_ports(paddr, vaddr, 0x0003, 0))
    status = await env.finish(timeout_cycles=10)
    assert status.cycles_checked == 3
    assert status.offered == 1
    assert status.accepted == 0
    assert status.cancelled == 1
    assert status.completed == 0
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-RESET")
async def test_api_reset_clears_valids_preserves_payload(env):
    """Async reset clears valid controls but keeps written payload and combo control math."""

    await env.reset()
    a_paddr, a_vaddr = 0x0000_AAAA_0000_1111, 0x1_0000_0000_8000
    b_paddr, b_vaddr = 0x0000_BBBB_0000_2222, 0x2_0000_0000_9000
    first = await env.offer(
        CycleRequest.minimal_legal(vaddr=a_vaddr, paddr=a_paddr, mask=0x0005)
    )
    assert first.completed is True
    assert first.response.valid == 1

    record = await env.reset(hold_cycles=1)
    for snapshot in (record["asserted"], record["edges"][0], record["released"]):
        assert snapshot["io_pipeOut_valid"] == 0
        assert snapshot["io_tlbReqKill"] == 1
        assert snapshot["io_dcacheKill"] == 1
        assert snapshot["io_sqForwardKill"] == 1
        assert snapshot["io_sbufferForwardKill"] == 1
        assert snapshot["io_uncacheForwardKill"] == 1
        assert snapshot["io_dataPathMeta_valid"] == 0
        assert snapshot["io_unalignTail_valid"] == 0
        assert snapshot["io_prefetchTrainHint"] == 0
        assert snapshot["io_swInstrPrefetch_valid"] == 0
        # Payload registers have no reset: previously written payload is held.
        assert snapshot["io_pipeOut_bits_paddr"] == a_paddr
        assert snapshot["io_pipeOut_bits_vaddr"] == a_vaddr

    drain = await env.drain()
    assert drain.response.valid == 0
    assert drain.snapshot["io_pipeOut_bits_paddr"] == a_paddr
    assert drain.snapshot["io_pipeOut_bits_vaddr"] == a_vaddr

    second = await env.offer(
        CycleRequest.minimal_legal(vaddr=b_vaddr, paddr=b_paddr, mask=0x000A)
    )
    assert second.accepted is True
    assert second.completed is True
    assert second.response.valid == 1
    assert second.response.paddr == b_paddr
    assert second.response.vaddr == b_vaddr

    await _bounded_drain(env, cycles=1, hold=_hold_ports(b_paddr, b_vaddr, 0x000A, 0))
    status = await env.finish(timeout_cycles=10)
    assert status.cycles_checked == 4
    assert status.offered == 2
    assert status.accepted == 2
    assert status.completed == 2
    assert status.cancelled == 0
    assert status.outstanding == ()
