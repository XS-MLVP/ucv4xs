"""Minimal targeted dynamic probes for static-review candidates.

Stage 16 (static_bug_validation) targeted experiments only.  Each case drives
one legal transaction through the existing env API and compares the real DUT
against the independent inferred semantics/hand-derived expectations.  These
cases do not resolve the open owner-confirmation questions recorded in
docs/reviews/LoadUnitS3-static-review.md; they only supply real run/nodeid
evidence for candidate crosses not exercised by the signed full run.
"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.api


@pytest.mark.scenario("S3-LQ-CAUSE-PRIORITY")
async def test_static_candidate_lq_cause_ecc_cross(env):
    """S-LQ-CAUSE-ECC-001: useS4HeadReplay=1 with eccReplay=1 selects concat causes."""
    await env.reset()
    base = env.minimal_legal_request("writeback")
    concat_zero_causes = {
        "valid": 1,
        "entrance": 0x22,
        "vaddr": 0x4567,
        "mask": 0x0F00,
        "paddr": 0x0100,
        "fullva": 0x8888,
        "gpaddr": 0x9999,
        "isForVSnonLeafPTE": 1,
        "tlbException_vaNeedExt": 1,
        "hasException": 0,
        "causeOrR": 1,
        "cause_6": 0,
        "shouldWakeup": 1,
        "headAlwaysWriteback": 0,
        "writebackDependOnTail": 1,
        "mshrId": 0xA,
        "handledByMSHR": 1,
        "tlbId": 0x7,
        "tlbFull": 1,
        "replayQueueIdx": 0x2A,
    }
    # Head has cause_5=0 and no exception bits; troubleMaker+dcacheReplay
    # produces eccReplay=1.  concat.valid&causeOrR=1 selects concat causes
    # (all zero), so rep_info_need_rep=1 while cause one-hot is all zero.
    request = env.request(
        base=base,
        pipe_in={
            "troubleMaker": 1,
            "shouldFastReplay": 1,
            "shouldWakeup": 1,
            "shouldWriteback": 1,
            "mshrId": 0x5,
            "tlbId": 0x3,
            "handledByMSHR": 0,
        },
        unalign_concat=concat_zero_causes,
        dcache={"Replay": 1},
        fast_replay_ready=1,
    )
    result = await env.submit(request)
    assert result.comb_output("io_lqWrite_valid") == 1
    assert result.comb_output("io_fastReplay_valid") == 0
    assert result.comb_output("io_ldout_toRob_valid") == 0
    assert result.comb_output("io_ldout_toIntRf_valid") == 0
    assert result.comb_output("io_lqWrite_bits_rep_info_need_rep") == 1
    assert result.comb_output("io_lqWrite_bits_rep_info_rep_from_unalign_head") == 1
    for bit in range(13):
        assert result.comb_output(f"io_lqWrite_bits_rep_info_cause_{bit}") == 0
    assert result.comb_output("io_lqWrite_bits_rep_info_tlb_id") == 0x7
    assert result.comb_output("io_lqWrite_bits_rep_info_tlb_full") == 1
    assert result.comb_output("io_lqWrite_bits_rep_info_last_beat") == 0
    assert result.comb_output("io_lqWrite_bits_handledByMSHR") == 0
    assert result.comb_output("io_lqWrite_bits_rep_info_mshr_id") == 0x5
    assert result.comb_output("io_lqWrite_bits_schedIndex") == 0x2A
    assert result.edge_outputs["io_pipeOut_bits_cause_5"] == 1
    assert result.edge_outputs["io_pipeOut_bits_causeOrR"] == 1

    # Paired control: same concat/head with dcacheReplay=0 (eccReplay=0).
    # fastReplay is accepted, lqWrite is skipped, and no cause_5 injection.
    control = await env.submit(
        env.request(
            base=base,
            pipe_in={
                "troubleMaker": 1,
                "shouldFastReplay": 1,
                "shouldWakeup": 1,
                "shouldWriteback": 1,
            },
            unalign_concat=concat_zero_causes,
            fast_replay_ready=1,
        )
    )
    assert control.comb_output("io_lqWrite_valid") == 0
    assert control.comb_output("io_fastReplay_valid") == 1
    assert control.comb_output("io_ldout_toRob_valid") == 1
    assert control.comb_output("io_ldout_toIntRf_valid") == 1
    assert control.edge_outputs["io_pipeOut_bits_cause_5"] == 0
    assert control.edge_outputs["io_pipeOut_bits_causeOrR"] == 0
    await env.finish()


@pytest.mark.scenario("S3-FAULT-DCACHE")
async def test_static_candidate_fault_excvec_concat_cross(env):
    """S-FAULT-EXCVEC-001: tail exception vector overrides s3 fault bits in merged outputs."""
    await env.reset()
    base = env.minimal_legal_request("writeback")
    concat_exc = {
        "valid": 1,
        "entrance": 0x22,
        "vaddr": 0x4567,
        "fullva": 0x8888,
        "gpaddr": 0x9999,
        "isForVSnonLeafPTE": 1,
        "tlbException_vaNeedExt": 1,
        "hasException": 1,
        "causeOrR": 0,
        "cause_6": 0,
        "uop_exceptionVec_23": 1,
        "uop_exceptionVec_3": 1,
        "uop_trigger": 0x5,
        "shouldWakeup": 1,
        "headAlwaysWriteback": 0,
        "writebackDependOnTail": 1,
    }
    head = {
        "troubleMaker": 1,
        "shouldWriteback": 1,
        "shouldWakeup": 1,
        "uop_rfWen": 1,
    }
    # dcacheDenied with concat tail exception: merged ldout/lqWrite/exceptionInfo
    # exceptionVec_5/19 take concat raw bits (both 0), while pipeOut keeps s3
    # corrected bit 5=1.
    denied = await env.submit(
        env.request(
            base=base,
            pipe_in=head,
            unalign_concat=concat_exc,
            dcache={"Denied": 1},
            csr_ctrl={"cacheErrorEnable": 1},
        )
    )
    assert denied.comb_output("io_ldout_toRob_valid") == 1
    assert denied.comb_output("io_lqWrite_valid") == 1
    assert denied.comb_output("io_exceptionInfo_valid") == 1
    assert denied.comb_output("io_ldout_toRob_bits_exceptionVec_5") == 0
    assert denied.comb_output("io_ldout_toRob_bits_exceptionVec_19") == 0
    assert denied.comb_output("io_ldout_toRob_bits_exceptionVec_23") == 1
    assert denied.comb_output("io_ldout_toRob_bits_exceptionVec_3") == 1
    assert denied.comb_output("io_ldout_toRob_bits_trigger") == 0x5
    assert denied.comb_output("io_lqWrite_bits_uop_exceptionVec_5") == 0
    assert denied.comb_output("io_lqWrite_bits_uop_exceptionVec_19") == 0
    assert denied.comb_output("io_exceptionInfo_bits_exceptionVec_5") == 0
    assert denied.comb_output("io_exceptionInfo_bits_exceptionVec_19") == 0
    assert denied.edge_outputs["io_pipeOut_bits_uop_exceptionVec_5"] == 1
    assert denied.edge_outputs["io_pipeOut_bits_uop_exceptionVec_19"] == 0
    assert denied.edge_outputs["io_pipeOut_bits_hasException"] == 1
    assert denied.edge_outputs["io_pipeOut_bits_headAlwaysWriteback"] == 1
    assert denied.edge_outputs["io_pipeOut_bits_writebackDependOnTail"] == 0
    assert denied.edge_outputs["io_pipeOut_bits_shouldWakeup"] == 0

    # Corrupt case loses bit 19 in merged outputs but keeps it in pipeOut.
    corrupt = await env.submit(
        env.request(
            base=base,
            pipe_in=head,
            unalign_concat=concat_exc,
            dcache={"Corrupt": 1},
            csr_ctrl={"cacheErrorEnable": 1},
        )
    )
    assert corrupt.comb_output("io_ldout_toRob_bits_exceptionVec_5") == 0
    assert corrupt.comb_output("io_ldout_toRob_bits_exceptionVec_19") == 0
    assert corrupt.comb_output("io_lqWrite_bits_uop_exceptionVec_5") == 0
    assert corrupt.comb_output("io_lqWrite_bits_uop_exceptionVec_19") == 0
    assert corrupt.edge_outputs["io_pipeOut_bits_uop_exceptionVec_5"] == 0
    assert corrupt.edge_outputs["io_pipeOut_bits_uop_exceptionVec_19"] == 1
    assert corrupt.edge_outputs["io_pipeOut_bits_hasException"] == 1

    # cancel_T=1 completes pipeOut and exposes the same s3-corrected fields.
    po = await env.submit(
        env.request(
            base=base,
            pipe_in={**head, "unalignHead": 1},
            unalign_tail_valid=1,
            unalign_concat=concat_exc,
            dcache={"Denied": 1},
            csr_ctrl={"cacheErrorEnable": 1},
        )
    )
    assert po.pipe_out_valid == 1
    assert po.pipe_out_field("io_pipeOut_bits_uop_exceptionVec_5") == 1
    assert po.pipe_out_field("io_pipeOut_bits_uop_exceptionVec_19") == 0
    assert po.pipe_out_field("io_pipeOut_bits_hasException") == 1

    # Paired control: concat hasException=0 keeps s3 corrected bit 5 in ldout.
    tail_no_exc = dict(concat_exc, hasException=0)
    ctrl = await env.submit(
        env.request(
            base=base,
            pipe_in=head,
            unalign_concat=tail_no_exc,
            dcache={"Denied": 1},
            csr_ctrl={"cacheErrorEnable": 1},
        )
    )
    assert ctrl.comb_output("io_ldout_toRob_valid") == 1
    assert ctrl.comb_output("io_ldout_toRob_bits_exceptionVec_5") == 1
    assert ctrl.comb_output("io_ldout_toRob_bits_exceptionVec_19") == 0
    assert ctrl.comb_output("io_lqWrite_bits_uop_exceptionVec_5") == 1
    await env.finish()
