"""Consistency and sampling self-check for the Uncache coverage model.

This selftest verifies traceability metadata against the structured specs and
exercises every formal group through the UncacheCoverage facade with
capture=False instances.  It produces no hardware functional coverage credit.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from coverage import (
    AUX_SELFTEST_GROUP,
    DEFERRED_CHECKPOINTS,
    FORMAL_CHECKPOINTS,
    FORMAL_GROUP_DEFS,
    GROUP_METADATA,
    SAMPLER_METHODS,
    SAMPLING_CONTRACT,
    UncacheCoverage,
    Cmd,
    FlushContent,
    FlushOutcome,
    FlushPhase,
    FlushTriggerKind,
    ForwardMaskSpan,
    ForwardMatchKind,
    GateState,
    Handshake,
    IdOrigin,
    LsqError,
    MergeDecision,
    MergeMaskClass,
    MergeRelation,
    OpcodeKind,
    OutstandingMode,
    DOrdering,
    PaddrAlign,
    PendingState,
    ReriSource,
    ReriValid,
    RespChannelState,
    SameBlockWaiters,
    S1Kill,
    TagResult,
    WfiReq,
    WfiSafe,
    classify_merge_mask,
    classify_lsq_error,
    classify_reri_source,
    classify_paddr_alignment,
)


ROOT = Path(__file__).resolve().parents[1]


def _design_checkpoints() -> set[str]:
    text = (ROOT / "docs" / "spec" / "design" / "Uncache.md").read_text(encoding="utf-8")
    return set(re.findall(r"^\s*-\s+id:\s+(C-[A-Z0-9-]+)\s*$", text, re.M))


@pytest.mark.selftest
def test_coverage_groups_match_structured_spec_checkpoints():
    design_ids = _design_checkpoints()
    assert design_ids, "design spec must declare checkpoints"
    metadata_ids = set(FORMAL_CHECKPOINTS)
    deferred_ids = set(DEFERRED_CHECKPOINTS)
    assert metadata_ids.isdisjoint(deferred_ids)
    assert metadata_ids | deferred_ids == design_ids
    assert set(FORMAL_GROUP_DEFS) == set(GROUP_METADATA)
    assert set(FORMAL_GROUP_DEFS) == set(SAMPLER_METHODS)
    assert set(FORMAL_GROUP_DEFS) == set(SAMPLING_CONTRACT)
    for key, sampler in SAMPLER_METHODS.items():
        assert callable(getattr(UncacheCoverage, sampler, None)), (
            f"{key} sampler {sampler} missing on UncacheCoverage"
        )
    for key, contract in SAMPLING_CONTRACT.items():
        assert all(contract.values()), f"{key} sampling contract has empty fields"

    verification_text = (
        ROOT / "docs" / "spec" / "verification" / "Uncache.md"
    ).read_text(encoding="utf-8")
    for key, meta in GROUP_METADATA.items():
        assert meta["checkpoint"] in design_ids
        assert meta["checkpoint"] in FORMAL_CHECKPOINTS
        assert meta["requirement"] in verification_text
        for scenario in [s.strip() for s in meta["scenarios"].split(",")]:
            assert scenario in verification_text, f"unknown scenario {scenario} for {key}"


@pytest.mark.selftest
def test_formal_groups_have_points_bins_and_crosses():
    for key, definition in FORMAL_GROUP_DEFS.items():
        assert definition.points, f"{key} has no cover points"
        point_names = [point.name for point in definition.points]
        assert len(point_names) == len(set(point_names)), f"{key} duplicate point names"
        for point in definition.points:
            assert point.bins, f"{key}.{point.name} has no bins"
        for cross in definition.crosses:
            assert cross.points, f"{key}.{cross.name} has no points"
            for referenced in cross.points:
                assert referenced in point_names, f"{key}.{cross.name} unknown point {referenced}"
        assert GROUP_METADATA[key]["checkpoint"] in definition.description


@pytest.mark.selftest
def test_classification_helpers_cover_result_domains():
    assert classify_merge_mask(0x01) is MergeMaskClass.SINGLE_BYTE
    assert classify_merge_mask(0x0F) is MergeMaskClass.ALIGNED_NIBBLE
    assert classify_merge_mask(0xF0) is MergeMaskClass.ALIGNED_NIBBLE
    assert classify_merge_mask(0xFF) is MergeMaskClass.FULL_BLOCK
    assert classify_merge_mask(0x05) is MergeMaskClass.NON_CONTIGUOUS
    assert classify_lsq_error(0, 0) == int(LsqError.OK)
    assert classify_lsq_error(0, 1) == int(LsqError.NDERR)
    assert classify_lsq_error(1, 0) == int(LsqError.DERR)
    assert classify_lsq_error(1, 1) == 3  # not a legal bin value
    assert classify_reri_source(0, 0) is ReriSource.NONE
    assert classify_reri_source(1, 0) is ReriSource.ADDRESS_ERROR
    assert classify_reri_source(1, 1) is ReriSource.DATA_ERROR
    assert classify_paddr_alignment(0, 0x123456) is PaddrAlign.NOT_APPLICABLE
    assert classify_paddr_alignment(1, 0x123440) is PaddrAlign.ALIGNED_64B
    assert classify_paddr_alignment(1, 0x123441) is PaddrAlign.MISALIGNED


@pytest.mark.selftest
def test_coverage_facade_samples_every_group_without_unmatched_values():
    cov = UncacheCoverage(capture=False)
    cov.sample_buffer_accept(cmd=Cmd.LOAD, accepted=True, occupancy=0)
    cov.sample_buffer_merge(
        decision=MergeDecision.MERGED,
        cmd=Cmd.LOAD,
        union_mask=0x03,
        relation=MergeRelation.MERGEABLE,
    )
    cov.sample_buffer_idresp(origin=IdOrigin.ALLOC, cmd=Cmd.LOAD, sid=0, mid=1, is2lq=1)
    cov.sample_tl_issue(
        cmd=Cmd.LOAD,
        opcode_kind=OpcodeKind.GET,
        size_code=1,
        nc=1,
        mm=0,
        stalled_before_issue=False,
        source=0,
    )
    cov.sample_outstanding(
        mode=OutstandingMode.SERIAL, inflight_count=1, d_ordering=DOrdering.IN_ORDER
    )
    cov.sample_tl_resp(
        cmd=Cmd.LOAD, denied=0, corrupt=0, same_block_waiters=SameBlockWaiters.NONE
    )
    cov.sample_lsq_resp(
        cmd=Cmd.LOAD,
        error=0,
        nderr=0,
        consumed=True,
        waitreturn_count=1,
    )
    cov.sample_flush_trigger(
        trigger=FlushTriggerKind.EXPLICIT,
        outcome=FlushOutcome.DRAIN_STARTED,
        content=FlushContent.ENTRIES_AND_SKID,
    )
    cov.sample_flush_lifecycle(
        phase=FlushPhase.DRAIN_ACTIVE,
        req_gate=GateState.BLOCKED,
        flush_empty=0,
    )
    cov.sample_forward(
        port=0,
        match_kind=ForwardMatchKind.MISS,
        mask_span=ForwardMaskSpan.NONE,
        tag_result=TagResult.MATCH,
        s1kill=S1Kill.NOT_KILLED,
        match_invalid=0,
    )
    cov.sample_wfi(wfi_req=WfiReq.HIGH, wfi_safe=WfiSafe.LOW, pending=PendingState.NONE)
    cov.sample_reri(
        cmd=Cmd.STORE,
        denied=1,
        corrupt=0,
        reri_valid=ReriValid.EVENT,
        error_source_bit=0,
        error_paddr=0x40,
    )

    for key in FORMAL_GROUP_DEFS:
        report = cov.group(key).report()
        assert report["samples"] == 1, f"{key} sample count mismatch"
        assert report["has_illegal"] is False, f"{key} produced illegal hit"
        assert report["collection_complete"] is True
        assert report["goal"] == 100.0, f"{key} goal must stay 100.0"
        for point in report["points"]:
            assert point["unknown"] == 0, f"{key}.{point['name']} unknown sample"
            assert point["unmatched"] == 0, f"{key}.{point['name']} unmatched sample"
            assert point["goal"] == 100.0, f"{key}.{point['name']} goal must stay 100.0"
        for cross in report["crosses"]:
            assert cross["unknown"] == 0, f"{key}.{cross['name']} unknown sample"
            assert cross["unmatched"] == 0, f"{key}.{cross['name']} unmatched sample"
            assert cross["goal"] == 100.0, f"{key}.{cross['name']} goal must stay 100.0"


@pytest.mark.selftest
def test_auxiliary_group_is_local_capture_false():
    group = AUX_SELFTEST_GROUP.instantiate("selftest.coverage_probe", capture=False)
    group.sample({"probe": 0})
    group.sample({"probe": 1})
    report = group.report()
    assert report["instance"] == "selftest.coverage_probe"
    assert report["points"][0]["counts"] == {"zero": 1, "one": 1}
    assert report["samples"] == 2
