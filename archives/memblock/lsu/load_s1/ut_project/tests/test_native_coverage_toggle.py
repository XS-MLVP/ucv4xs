"""Native line/branch/toggle coverage closure tests for LoadUnitS1 (stage 18).

Two real-DUT directed cases, both driven through the shared environment and
compared against the independent model (inferred basis):

* `test_native_toggle_trigger_lq_nuke_inputs` drives legal active minimal
  noQuery cycles with all-ones then all-zeros on the CSR trigger config,
  lqHeadPtr and the four nuke-query slots.  This exercises the previously
  untoggled input bits without changing any confirmed semantic expectation:
  CSR slots are disabled by select=1/debugMode=1 (triggerAction=0xF), lqHeadPtr
  is observed with specialMode=0 (specialModeReplay=0), and the nuke slots use
  pipeIn.mask=0/storeSetHit=0 so both candidate slot-range interpretations
  agree on cause_11=0 and fastReplayNukeFirst=0.
* `test_native_reset_init_else_branch` evaluates the DUT for the first time
  with reset=0 (FIRRTL ENABLE_INITIAL_REG_ initial block else arm) and then
  asserts asynchronous reset before running a legal minimal transaction.

The structural constant toggle zeros (unalignTail low vaddr/fullva bits,
tail mask bit15, perf bits[5:1]) and the generated wrapper $finish helper lines
cannot be reached by stimulus and are disposed as justified in the review.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from model import (
    advance_redirect,
    expected_active_cycle,
    initial_redirect_state,
)
from transactions import (
    CsrTriggerConfig,
    CycleRequest,
    SpecialModeRequest,
    StaNukeQuerySlot,
    StaS2HeadNukeQuerySlot,
)


def _all_ones(payload_cls):
    """Build a payload with every declared field at its maximum value."""

    return payload_cls(
        {name: (1 << width) - 1 for name, width in payload_cls.FIELD_WIDTHS.items()}
    )


@pytest.mark.api
@pytest.mark.scenario("SC-TRIG-CHAIN", "SC-NUKE-CAUSE-MATCH", "SC-NUKE-FAST-MATCH")
async def test_native_toggle_trigger_lq_nuke_inputs(env):
    """Toggle previously static CSR/lqHeadPtr/nuke input bits with legal cycles."""

    await env.reset()
    state = initial_redirect_state()

    # Cycle 1: all-ones CSR trigger config (slots disabled by select/debugMode),
    # all-ones lqHeadPtr with specialMode=0, and all-ones nuke query slots with
    # pipeIn.mask=0 / storeSetHit=0.
    special_ones = SpecialModeRequest(
        {"specialMode": 0, "lqHeadPtr_flag": 1, "lqHeadPtr_value": 0x7F}
    )
    request_ones = replace(
        CycleRequest.minimal_legal(
            vaddr=0x1_0000_0000_1000,
            paddr=0x0000_0000_2000,
            mask=0x0000,
        ),
        special=special_ones,
        sta_nuke_query=(_all_ones(StaNukeQuerySlot), _all_ones(StaNukeQuerySlot)),
        sta_s2head_nuke_query=(
            _all_ones(StaS2HeadNukeQuerySlot),
            _all_ones(StaS2HeadNukeQuerySlot),
        ),
        csr_trigger=_all_ones(CsrTriggerConfig),
    )
    post_state = advance_redirect(state, request_ones.redirect)
    expected_ones = expected_active_cycle(request_ones, state, post_state)
    # Both candidate nuke slot-range interpretations agree: mask overlap is 0
    # (pipeIn.mask=0) and storeSetHit=0, so no cause_11 / fast-replay match.
    expected_ones["io_pipeOut_bits_cause_11"] = 0
    expected_ones["io_pipeOut_bits_fastReplayNukeFirst"] = 0
    assert expected_ones["io_pipeOut_bits_uop_trigger"] == 0xF
    outcome_ones = await env.offer(request_ones, expected=expected_ones)
    assert outcome_ones.accepted is True
    assert outcome_ones.completed is True
    snapshot_ones = outcome_ones.snapshot
    assert snapshot_ones["io_csrTrigger_tdataVec_0_action"] == 0xF
    assert snapshot_ones["io_csrTrigger_tdataVec_1_chain"] == 1
    assert snapshot_ones["io_csrTrigger_tdataVec_3_tdata2"] == (1 << 64) - 1
    assert snapshot_ones["io_lqHeadPtr_flag"] == 1
    assert snapshot_ones["io_lqHeadPtr_value"] == 0x7F
    assert snapshot_ones["io_staNukeQueryReq_0_valid"] == 1
    assert snapshot_ones["io_staNukeQueryReq_1_valid"] == 1
    assert snapshot_ones["io_staNukeQueryReq_1_bits_matchType"] == 0x3
    assert snapshot_ones["io_staS2HeadNukeQueryReq_0_valid"] == 1
    assert snapshot_ones["io_staS2HeadNukeQueryReq_1_valid"] == 1
    assert snapshot_ones["io_staS2HeadNukeQueryReq_1_bits_paddr"] == (1 << 48) - 1
    assert snapshot_ones["io_staS2HeadNukeQueryReq_1_bits_mask"] == 0xFFFF
    state = post_state

    # Cycle 2: all-zero CSR/lqHeadPtr/nuke inputs return every toggled bit to 0.
    request_zeros = CycleRequest.minimal_legal(
        vaddr=0x1_0000_0000_2000,
        paddr=0x0000_0000_3000,
        mask=0x0001,
    )
    post_state = advance_redirect(state, request_zeros.redirect)
    expected_zeros = expected_active_cycle(request_zeros, state, post_state)
    outcome_zeros = await env.offer(request_zeros, expected=expected_zeros)
    assert outcome_zeros.accepted is True
    assert outcome_zeros.completed is True
    snapshot_zeros = outcome_zeros.snapshot
    assert snapshot_zeros["io_csrTrigger_tdataVec_0_action"] == 0
    assert snapshot_zeros["io_csrTrigger_tdataVec_1_chain"] == 0
    assert snapshot_zeros["io_staNukeQueryReq_1_valid"] == 0
    assert snapshot_zeros["io_staS2HeadNukeQueryReq_1_valid"] == 0
    assert snapshot_zeros["io_lqHeadPtr_flag"] == 0
    state = post_state

    for _ in range(2):
        idle = await env.drain()
        assert idle.offered is False
        assert idle.completed is False
        assert idle.response.valid == 0
    status = await env.finish(timeout_cycles=10)
    assert status.offered == 2
    assert status.cancelled == 0
    assert status.accepted == 2
    assert status.completed == 2
    assert status.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("SC-RESET")
async def test_native_reset_init_else_branch(env):
    """First evaluation with reset=0 covers the FIRRTL initial-block else arm."""

    # The generated ENABLE_INITIAL_REG_ initial block executes once at the first
    # simulation evaluation.  Driving one reset=0 idle edge first selects the
    # reset==0 (else) arm; a subsequent asynchronous reset then clears the valid
    # registers before any compared transaction.
    await env.step(env.idle_inputs())
    record = await env.reset(hold_cycles=1)
    assert record["edges"][0]["io_pipeOut_valid"] == 0

    request = CycleRequest.minimal_legal(
        vaddr=0x1_0000_0000_0000,
        paddr=0x0000_0000_4000,
        mask=0x0001,
    )
    outcome = await env.offer(request)
    assert outcome.accepted is True
    assert outcome.completed is True
    for _ in range(2):
        idle = await env.drain()
        assert idle.offered is False
        assert idle.response.valid == 0
    status = await env.finish(timeout_cycles=10)
    assert status.offered == 1
    assert status.cancelled == 0
    assert status.accepted == 1
    assert status.completed == 1
    assert status.outstanding == ()
