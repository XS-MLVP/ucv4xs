"""Environment-level self-checks for IssueQueueStaMou_1."""

from __future__ import annotations

import copy
from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.backend.int_region.testbenches.iq_sta_mou_1.transactions import EnqueueTransaction


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_reset_capture_and_ready(iq_sta_mou_1_env):
    """The entered environment captures real pins and reaches idle after reset."""
    env = iq_sta_mou_1_env
    history = await env.reset()
    assert len(history) == 3
    assert all(obs.actual_inputs["reset"] == obs.inputs["reset"] for obs in history)
    assert all(obs.actual_inputs["flush"]["valid"] == 0 for obs in history)
    assert history[-1].deq_valid is False
    assert history[-1].lrq_valid is False
    assert history[-1].outputs["enq_0_ready"] == 1
    assert history[-1].valid_count == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_single_enqueue_capture_and_compare(iq_sta_mou_1_env):
    """A real accepted request is captured and compared field-by-field."""
    env = iq_sta_mou_1_env
    await env.reset()
    txn = EnqueueTransaction(
        channel=0,
        rob_value=0x12,
        chanel_idx=3,
        ftq_ptr_value=0x15,
        ftq_offset=0x0A,
        fu_op_type=0x123,
        sel_imm=0x5,
        imm=0xABCD,
        psrc_0=0x11,
        psrc_vl=0x12,
        pdest=0x34,
        ssid=0x2A,
        reg_cache_idx=0x09,
        sq_idx_value=0x2D,
    )
    acceptance = await env.enqueue(txn)
    assert acceptance.transaction == txn
    response = await env.receive_deq(timeout_cycles=8)
    assert response.transaction == txn
    assert response.deq_widths["fuType"] == 32
    assert response.og1_widths["imm"] == 12
    obs = response.observation
    env.check_deq(obs, txn)

    bad_outputs = copy.deepcopy(obs.outputs)
    bad_outputs["deqOg1Payload"]["imm"] ^= 1
    with pytest.raises(ScoreboardMismatch, match=r"IssueQueueStaMou_1\.deq"):
        env.check_deq(replace(obs, outputs=bad_outputs), txn)

    bad_valid = copy.deepcopy(obs.outputs)
    bad_valid["deqDelay"]["valid"] = 0
    with pytest.raises(ScoreboardMismatch, match=r"IssueQueueStaMou_1\.deq"):
        env.check_deq(replace(obs, outputs=bad_valid), txn)
