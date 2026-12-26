"""Directed legal real-DUT cases closing functional coverage gaps (stage 15).

Each case drives legal CycleRequest transactions through the real native
LoadUnitS1 DUT and the shared environment, compares against an independent
oracle in model.py, and settles obligations with a bounded drain.  Active
requirements use expected_active_cycle / expected_minimal_noquery; open
observation-only groups (S1-SPECIAL, S1-TLBREQKILL, S1-NUKE-CAUSE/FAST) use
the explicit basis=open observation helpers and carry no correctness credit.

Missing bins addressed from the signed full functional coverage report:
  * G-TLB.pbmt one/two (SC-TLB-MERGE)
  * G-META.bank_offset 4/7/8/10/11/13/14/15 and is_mmio_replay (SC-META)
  * G-PREF.entrance_65 01/10/11, pft_type 01, prefetch_train_hint 1 (SC-PREF)
  * G-TLBREQKILL.tlb_fast_miss 1 (SC-KILLPATH-COMB active control compare)
  * G-SPECIAL.special_mode 1 / G-TLBREQKILL.special_mode 1 (SC-SPECIAL-REPLAY
    observation-only basis=open)
  * G-NUKE any_nuke_valid 1, sta0_match_type mt1/mt2/mt3, cause_11 1
    (SC-NUKE-CAUSE-MATCH observation-only basis=open)
  * G-NUKE fast_replay_nuke_first 1 (SC-NUKE-FAST-MATCH observation-only)
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from model import (
    advance_redirect,
    expected_active_cycle,
    expected_idle_cycle,
    expected_minimal_noquery,
    expected_open_nuke_observation,
    expected_open_special_observation,
    initial_redirect_state,
)
from transactions import (
    CycleRequest,
    PipeInRequest,
    RedirectRequest,
    SpecialModeRequest,
    TlbResponse,
    UncacheBypassResponse,
)


def _pipe_in(**overrides) -> PipeInRequest:
    fields = PipeInRequest.idle().as_dict()
    fields.update({"valid": 1, "noQuery": 1})
    fields.update(overrides)
    return PipeInRequest(fields)


def _tlb(**overrides) -> TlbResponse:
    fields = TlbResponse.idle().as_dict()
    fields.update(overrides)
    return TlbResponse(fields)


def _redirect(**overrides) -> RedirectRequest:
    fields = RedirectRequest.idle().as_dict()
    fields.update(overrides)
    return RedirectRequest(fields)


def _special(**overrides) -> SpecialModeRequest:
    fields = SpecialModeRequest.idle().as_dict()
    fields.update(overrides)
    return SpecialModeRequest(fields)


def _bypass(**overrides) -> UncacheBypassResponse:
    fields = UncacheBypassResponse.idle().as_dict()
    fields.update(overrides)
    return UncacheBypassResponse(fields)


def _request(**channels) -> CycleRequest:
    return replace(CycleRequest.idle(), **channels)


def _nuke_slot(**overrides):
    from transactions import StaNukeQuerySlot

    fields = StaNukeQuerySlot.idle().as_dict()
    fields.update(overrides)
    return StaNukeQuerySlot(fields)


def _s2_nuke_slot(**overrides):
    from transactions import StaS2HeadNukeQuerySlot

    fields = StaS2HeadNukeQuerySlot.idle().as_dict()
    fields.update(overrides)
    return StaS2HeadNukeQuerySlot(fields)


async def _drain_and_finish(env, *, cycles: int = 2, offered: int = 1):
    for _ in range(cycles):
        idle = await env.drain()
        assert idle.offered is False
        assert idle.completed is False
        assert idle.response.valid == 0
    status = await env.finish(timeout_cycles=10)
    assert status.offered == offered
    assert status.cancelled == 0
    assert status.accepted == offered
    assert status.completed == offered
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-TLB-MERGE")
async def test_refine_tlb_pbmt_one_and_two(env):
    """Legal tlbHit cycles with pbmt_0=1/2 observe distinct pipeOut pbmt bins."""

    await env.reset()
    state = initial_redirect_state()
    for pbmt_value in (1, 2):
        paddr = 0x0000_1234_5670 | (4 + pbmt_value)
        pipe_in = _pipe_in(
            noQuery=0,
            valid=1,
            paddr=paddr,
            vaddr=0x1_0000_0000_0000 | (pbmt_value << 12),
            fullva=0x1111_0000_0000_0000 | pbmt_value,
            mask=0x0003,
            uop_robIdx_flag=0,
            uop_robIdx_value=0x20,
            uop_robIdx_isFormer=0,
        )
        tlb = _tlb(
            valid=1,
            miss=0,
            paddr_0=0x2222_0000_0000 | pbmt_value,
            paddr_1=0x3333_0000_0000 | pbmt_value,
            fullva=0x4444_0000_0000_0000 | pbmt_value,
            gpaddr_0=0x5555_0000_0000_0000 | pbmt_value,
            pbmt_0=pbmt_value,
            excp_0_vaNeedExt=pbmt_value & 1,
            excp_0_isHyper=1,
            isForVSnonLeafPTE=pbmt_value & 1,
        )
        request = _request(pipe_in=pipe_in, tlb_resp=tlb)
        post_state = advance_redirect(state, request.redirect)
        expected = expected_active_cycle(request, state, post_state)
        outcome = await env.offer(request, expected=expected)
        assert outcome.accepted is True
        assert outcome.completed is True
        assert outcome.response.pbmt == pbmt_value
        assert outcome.response.tlbAccessResult == 2
        assert outcome.snapshot["io_pipeOut_bits_pbmt"] == pbmt_value
        state = post_state
    await _drain_and_finish(env, offered=2)


@pytest.mark.api
@pytest.mark.scenario("SC-META")
async def test_refine_meta_bank_offset_nibbles(env):
    """Minimal legal noQuery cycles cover every missing paddr[3:0] bankOffset bin."""

    await env.reset()
    for nibble in (4, 7, 8, 10, 11, 13, 14, 15):
        paddr = 0x0000_2345_6780 | nibble
        vaddr = 0x1_0000_0000_0000 | (nibble << 8)
        request = CycleRequest.minimal_legal(
            vaddr=vaddr, paddr=paddr, mask=0x0001
        )
        assert expected_minimal_noquery(request)[
            "io_dataPathMeta_bits_bankOffset"
        ] == nibble
        outcome = await env.offer(request)
        assert outcome.accepted is True
        assert outcome.completed is True
        assert outcome.snapshot["io_dataPathMeta_bits_bankOffset"] == nibble
        assert outcome.response.paddr == paddr
    await _drain_and_finish(env, offered=8)


@pytest.mark.api
@pytest.mark.scenario("SC-META")
async def test_refine_meta_uncache_mmio_replay(env):
    """Legal uncacheReplay=1/ncReplay=0 cycle with bypass valid drives isMMIOReplay=1."""

    await env.reset()
    state = initial_redirect_state()
    bypass_paddr = 0x0000_AAAA_BBB4
    pipe_paddr = 0x0000_CCCC_DDD9
    pipe_in = _pipe_in(
        noQuery=1,
        valid=1,
        uncacheReplay=1,
        ncReplay=0,
        paddr=pipe_paddr,
        vaddr=0x1_0000_0000_1000,
        mask=0x0003,
        uop_fuOpType=0x123,
        uop_fpWen=1,
        unalignHead=0,
    )
    bypass = _bypass(valid=1, paddr=bypass_paddr)
    request = _request(pipe_in=pipe_in, uncache_bypass=bypass)
    post_state = advance_redirect(state, request.redirect)
    expected = expected_active_cycle(request, state, post_state)
    assert expected["io_dataPathMeta_bits_isMMIOReplay"] == 1
    assert expected["io_dataPathMeta_bits_isNCReplay"] == 0
    assert expected["io_dataPathMeta_bits_bankOffset"] == (bypass_paddr & 0xF)
    outcome = await env.offer(request, expected=expected)
    assert outcome.accepted is True
    assert outcome.completed is True
    snapshot = outcome.snapshot
    assert snapshot["io_dataPathMeta_valid"] == 1
    assert snapshot["io_dataPathMeta_bits_isMMIOReplay"] == 1
    assert snapshot["io_dataPathMeta_bits_isNCReplay"] == 0
    assert snapshot["io_dataPathMeta_bits_bankOffset"] == (bypass_paddr & 0xF)
    assert snapshot["io_tlbPAddr"] == bypass_paddr
    assert snapshot["io_dcachePAddr"] == bypass_paddr
    assert snapshot["io_storeForwardReq_paddr"] == bypass_paddr
    await _drain_and_finish(env, offered=1)


@pytest.mark.api
@pytest.mark.scenario("SC-PREF")
async def test_refine_pref_entrance_and_pft_bins(env):
    """Legal entrance[6:5]=01/10/11 with pftType=01 and hint=1."""

    await env.reset()
    state = initial_redirect_state()
    cases = (
        (0x20, 1, 0x1_0000_0000_0100),
        (0x40, 1, 0x1_0000_0000_0200),
        (0x60, 0, 0x1_0000_0000_0300),
    )
    for entrance, pft_type, vaddr in cases:
        pipe_in = _pipe_in(
            noQuery=1,
            valid=1,
            entrance=entrance,
            accessType_instrType=0,
            accessType_pftType=pft_type,
            vaddr=vaddr,
            paddr=0x0000_0000_0100 | entrance,
            mask=0x0001,
        )
        request = _request(pipe_in=pipe_in)
        post_state = advance_redirect(state, request.redirect)
        expected = expected_active_cycle(request, state, post_state)
        assert expected["io_prefetchTrainHint"] == 1
        outcome = await env.offer(request, expected=expected)
        assert outcome.accepted is True
        assert outcome.completed is True
        snapshot = outcome.snapshot
        assert snapshot["io_pipeIn_bits_entrance"] == entrance
        assert snapshot["io_pipeIn_bits_accessType_pftType"] == pft_type
        assert snapshot["io_prefetchTrainHint"] == 1
        assert snapshot["io_swInstrPrefetch_valid"] == 0
        assert snapshot["io_swInstrPrefetch_bits_vaddr"] == vaddr
        state = post_state
    await _drain_and_finish(env, offered=3)


@pytest.mark.api
@pytest.mark.scenario("SC-KILLPATH-COMB")
async def test_refine_tlbreqkill_fastmiss_input_bin(env):
    """Legal miss+fastMiss TLB response drives active control compare and fastMiss bin."""

    await env.reset()
    state = initial_redirect_state()
    pipe_in = _pipe_in(
        noQuery=0,
        valid=1,
        paddr=0x0000_1000_2000,
        vaddr=0x1_0000_0000_2000,
        mask=0x000F,
    )
    tlb = _tlb(
        valid=1,
        miss=1,
        fastMiss=1,
        paddr_0=0x0000_4444_5555,
        paddr_1=0x0000_6666_7777,
        fullva=0x7777_0000_0000_0000,
        pbmt_0=0,
    )
    request = _request(pipe_in=pipe_in, tlb_resp=tlb)
    post_state = advance_redirect(state, request.redirect)
    expected = expected_active_cycle(request, state, post_state)
    assert expected["io_tlbReqKill"] == 0
    assert expected["io_dcacheKill"] == 1
    assert expected["io_uncacheForwardKill"] == 0
    outcome = await env.offer(request, expected=expected)
    assert outcome.accepted is True
    assert outcome.completed is True
    snapshot = outcome.snapshot
    assert snapshot["io_tlbResp_bits_fastMiss"] == 1
    assert snapshot["io_dcacheKill"] == 1
    assert snapshot["io_sqForwardKill"] == 1
    assert snapshot["io_sbufferForwardKill"] == 1
    assert snapshot["io_tlbReqKill"] == 0
    assert snapshot["io_dataPathMeta_valid"] == 1
    assert outcome.response.tlbAccessResult == 4
    await _drain_and_finish(env, offered=1)


@pytest.mark.api
@pytest.mark.scenario("SC-SPECIAL-REPLAY")
async def test_refine_special_mode_observation(env):
    """Legal specialMode=1 cycle observes open S1-SPECIAL bins (basis=open)."""

    await env.reset()
    state = initial_redirect_state()
    pipe_in = _pipe_in(
        noQuery=1,
        valid=1,
        paddr=0x0000_0000_0001,
        vaddr=0x1_0000_0000_0400,
        mask=0x0001,
        uop_lqIdx_flag=0,
        uop_lqIdx_value=0x05,
    )
    special = _special(
        specialMode=1,
        lqHeadPtr_flag=0,
        lqHeadPtr_value=0x06,
    )
    request = _request(pipe_in=pipe_in, special=special)
    post_state = advance_redirect(state, request.redirect)
    sanitized = replace(request, special=SpecialModeRequest.idle())
    expected = expected_active_cycle(sanitized, state, post_state)
    expected.update(expected_open_special_observation(request, post_state))
    outcome = await env.offer(request, expected=expected)
    assert outcome.accepted is True
    assert outcome.completed is True
    snapshot = outcome.snapshot
    assert snapshot["io_specialMode"] == 1
    assert snapshot["io_lqHeadPtr_value"] == 0x06
    # Observation-only basis=open candidate outputs; no correctness credit.
    assert snapshot["io_pipeOut_bits_specialModeReplay"] == 1
    assert snapshot["io_dcacheKill"] == 1
    assert snapshot["io_tlbReqKill"] == 1
    await _drain_and_finish(env, offered=1)


@pytest.mark.api
@pytest.mark.scenario("SC-NUKE-CAUSE-MATCH")
async def test_refine_nuke_cause_observation(env):
    """Legal nuke slot0 queries cover matchType mt1/2/3 and cause_11=1 (basis=open)."""

    await env.reset()
    state = initial_redirect_state()
    base_paddr = 0x0000_1234_5678
    pipe_in = _pipe_in(
        noQuery=1,
        valid=1,
        paddr=base_paddr,
        vaddr=0x1_0000_0000_0500,
        mask=0x00F0,
        uop_robIdx_flag=0,
        uop_robIdx_value=0x20,
        uop_robIdx_isFormer=0,
        uop_storeSetHit=0,
    )
    for match_type in (0, 1, 2, 3):
        slot0 = _nuke_slot(
            valid=1,
            matchType=match_type,
            paddr=base_paddr,
            mask=0x0030,
            robIdx_flag=0,
            robIdx_value=0x10,
            robIdx_isFormer=0,
        )
        request = _request(
            pipe_in=pipe_in,
            sta_nuke_query=(slot0, _nuke_slot()),
            sta_s2head_nuke_query=(_s2_nuke_slot(), _s2_nuke_slot()),
        )
        post_state = advance_redirect(state, request.redirect)
        expected = expected_active_cycle(request, state, post_state)
        expected.update(expected_open_nuke_observation(request))
        assert expected["io_pipeOut_bits_cause_11"] == 1
        outcome = await env.offer(request, expected=expected)
        assert outcome.accepted is True
        assert outcome.completed is True
        snapshot = outcome.snapshot
        assert snapshot["io_staNukeQueryReq_0_valid"] == 1
        assert snapshot["io_staNukeQueryReq_0_bits_matchType"] == match_type
        # Observation-only basis=open candidate outputs; no correctness credit.
        assert snapshot["io_pipeOut_bits_cause_11"] == 1
        assert snapshot["io_pipeOut_bits_fastReplayNukeFirst"] == 0
        state = post_state
    await _drain_and_finish(env, offered=4)


@pytest.mark.api
@pytest.mark.scenario("SC-NUKE-FAST-MATCH")
async def test_refine_nuke_fast_replay_observation(env):
    """Legal storeSetHit + matching slot0 SQ identity observes fastReplayNukeFirst=1."""

    await env.reset()
    state = initial_redirect_state()
    pipe_in = _pipe_in(
        noQuery=1,
        valid=1,
        paddr=0x0000_0000_9000,
        vaddr=0x1_0000_0000_0600,
        mask=0x0001,
        uop_storeSetHit=1,
        uop_waitSqIdx_first_flag=1,
        uop_waitSqIdx_second_flag=0,
        uop_waitSqIdx_value=0x2A,
        uop_robIdx_flag=0,
        uop_robIdx_value=0x20,
        uop_robIdx_isFormer=0,
    )
    slot0 = _nuke_slot(
        valid=1,
        matchType=0,
        sqIdx_first_flag=1,
        sqIdx_second_flag=0,
        sqIdx_value=0x2A,
        paddr=0x0000_0000_0000,
        mask=0x0000,
    )
    request = _request(
        pipe_in=pipe_in,
        sta_nuke_query=(slot0, _nuke_slot()),
        sta_s2head_nuke_query=(_s2_nuke_slot(), _s2_nuke_slot()),
    )
    post_state = advance_redirect(state, request.redirect)
    expected = expected_active_cycle(request, state, post_state)
    expected.update(expected_open_nuke_observation(request))
    assert expected["io_pipeOut_bits_fastReplayNukeFirst"] == 1
    assert expected["io_pipeOut_bits_cause_11"] == 0
    outcome = await env.offer(request, expected=expected)
    assert outcome.accepted is True
    assert outcome.completed is True
    snapshot = outcome.snapshot
    assert snapshot["io_staNukeQueryReq_0_valid"] == 1
    # Observation-only basis=open candidate outputs; no correctness credit.
    assert snapshot["io_pipeOut_bits_fastReplayNukeFirst"] == 1
    assert snapshot["io_pipeOut_bits_cause_11"] == 0
    await _drain_and_finish(env, offered=1)
