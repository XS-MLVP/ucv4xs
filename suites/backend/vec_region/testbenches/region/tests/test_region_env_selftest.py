"""Environment self-checks: paired positive/negative controls and coverage sampling."""

from __future__ import annotations

import copy

import pytest
from toffee import ScoreboardMismatch

from suites.backend.vec_region.testbenches.region.checker import idle_signals, summarize_window
from suites.backend.vec_region.testbenches.region.coverage import VEC_REGION_COVERAGE
from suites.backend.vec_region.testbenches.region.env import OUTPUT_PORTS
from suites.backend.vec_region.testbenches.region.model import data_class, imm_pattern, move_passthrough
from suites.backend.vec_region.testbenches.region.transactions import DispatchUop, FU_VMOVE


class _Val:
    def __init__(self, value):
        self._value = value

    def as_int(self, strict=True):
        return self._value


class _Snap:
    def __init__(self, values):
        self._values = dict(values)

    def __getitem__(self, key):
        return _Val(self._values[key])


def _controlled_snapshot():
    values = {name: 0 for name in OUTPUT_PORTS}
    values.update({
        "vpwb_0_wen": 1,
        "vpwb_0_pdest": 3,
        "vpwb_0_data": imm_pattern(0x15, 9, 0),
        "rob_wb_0_valid": 1,
        "rob_wb_0_value": 5,
        "wakeup_0_wen": 1,
        "wakeup_0_pdest": 3,
        "vstd_out_4_valid": 1,
        "vstd_out_4_fuType": 0x20000,
        "vstd_out_4_fuOpType": 0x0A,
        "vstd_out_4_data": 0x112233445566778899AABBCCDDEEFF00,
        "vstd_out_4_sq_first": 1,
        "vstd_out_4_sq_second": 0,
        "vstd_out_4_sq_value": 0x2A,
    })
    return _Snap(values)


def _check_move_events(ut_check, summary, expected_data):
    """Shared comparison path for positive and negative move windows."""
    ut_check(
        "M-MOVE-VALUE",
        expected=[(0, expected_data)],
        actual=[(e["channel"], e["data"]) for _, e in summary["vpwb"]],
    )
    ut_check(
        "M-MOVE-TARGET",
        expected=[(0, 3)],
        actual=[(e["channel"], e["pdest"]) for _, e in summary["vpwb"]],
    )
    ut_check(
        "M-ROB-ONE",
        expected=[(0, 5)],
        actual=[(e["channel"], e["robIdx"]) for _, e in summary["rob"]],
    )
    ut_check(
        "M-ISSUE-WAKEUP",
        expected=[(0, 3)],
        actual=[(e["channel"], e["pdest"]) for _, e in summary["wakeup"]],
    )


def _check_vstd_event(ut_check, summary):
    ut_check(
        "M-VSTD-DATA",
        expected=[(4, 0x20000, 0x0A, 0x112233445566778899AABBCCDDEEFF00, 1, 0, 0x2A)],
        actual=[
            (e["queue"], e["fuType"], e["fuOpType"], e["data"], e["sq_first"],
             e["sq_second"], e["sq_value"])
            for _, e in summary["vstd"]
        ],
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_controlled_snapshot_positive_and_single_field_negative(ut_check):
    snap = _controlled_snapshot()
    summary = summarize_window([snap])
    expected_data = imm_pattern(0x15, 9, 0)
    _check_move_events(ut_check, summary, expected_data)
    _check_vstd_event(ut_check, summary)

    cases = [
        ("M-MOVE-VALUE", lambda s: s["vpwb"][0][1].__setitem__("data", expected_data ^ 1)),
        ("M-MOVE-TARGET", lambda s: s["vpwb"][0][1].__setitem__("pdest", 4)),
        ("M-ROB-ONE", lambda s: s["rob"][0][1].__setitem__("robIdx", 6)),
        ("M-ISSUE-WAKEUP", lambda s: s["wakeup"][0][1].__setitem__("pdest", 4)),
    ]
    for matrix_id, mutate in cases:
        bad = copy.deepcopy(summary)
        mutate(bad)
        with pytest.raises(ScoreboardMismatch, match=matrix_id):
            _check_move_events(ut_check, bad, expected_data)

    bad_vstd = copy.deepcopy(summary)
    bad_vstd["vstd"][0][1]["sq_value"] = 0x2B
    with pytest.raises(ScoreboardMismatch, match="M-VSTD-DATA"):
        _check_vstd_event(ut_check, bad_vstd)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_coverage_classifier_does_not_mask_full_value(ut_check):
    """The class bucket can match while the full-value comparison rejects the bit flip."""
    aux = VEC_REGION_COVERAGE.instantiate("selftest.aux", capture=False)
    point_names = (
        "reset_idle_quiet", "enq_can_accept", "enq_uop_progress",
        "issue_wakeup_match", "issue_no_spurious", "alu_data_class",
        "alu_target_match", "fma_data_class", "fma_flags_observed",
        "move_data_class", "move_target_match", "cvt_data_class",
        "cvt_flags_observed", "div_data_class", "div_bounded_complete",
        "vstd_can_accept", "vstd_identity_match", "wb_target_match",
        "wb_idle_quiet", "rob_identity_seen", "rob_no_duplicate",
    )
    sample = {name: 0 for name in point_names}
    sample.update({
        "move_data_class": data_class(imm_pattern(0x15, 9, 0)),
        "move_target_match": 1,
        "wb_target_match": 1,
        "rob_identity_seen": 1,
    })
    aux.sample(sample)
    report = aux.report()
    assert report["points"][9]["counts"]["other"] == 1
    assert report["points"][10]["counts"]["match"] == 1

    wrong = imm_pattern(0x15, 9, 0) ^ 1
    assert data_class(wrong) == data_class(imm_pattern(0x15, 9, 0)) == 2
    with pytest.raises(ScoreboardMismatch, match="M-MOVE-VALUE"):
        ut_check("M-MOVE-VALUE", expected=[imm_pattern(0x15, 9, 0)], actual=[wrong])


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_real_dut_positive_and_negative_single_field(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        uop = DispatchUop(
            fuType=FU_VMOVE, opcode=0x0C, robIdx_value=5, pdest=3,
            imm=0x15, selImm=9, vsew=0, latency=0,
        )
        await env.send_dispatch(0, 0, uop)
        snapshots = await env.collect(12)
        summary = summarize_window(snapshots)
        expected_data = move_passthrough(imm_pattern(0x15, 9, 0))
        _check_move_events(ut_check, summary, expected_data)

        for matrix_id, mutate in (
            ("M-MOVE-VALUE", lambda s: s["vpwb"][0][1].__setitem__("data", expected_data ^ 1)),
            ("M-MOVE-TARGET", lambda s: s["vpwb"][0][1].__setitem__("pdest", 4)),
            ("M-ROB-ONE", lambda s: s["rob"][0][1].__setitem__("robIdx", 6)),
            ("M-ISSUE-WAKEUP", lambda s: s["wakeup"][0][1].__setitem__("pdest", 4)),
        ):
            bad = copy.deepcopy(summary)
            mutate(bad)
            with pytest.raises(ScoreboardMismatch, match=matrix_id):
                _check_move_events(ut_check, bad, expected_data)

        assert len(env._monitor_history) >= 12
        quiet_tail = [any(idle_signals(snap)) for snap in snapshots[7:]]
        ut_check("M-WB-IDLE", expected=[0] * len(quiet_tail), actual=[int(v) for v in quiet_tail])
