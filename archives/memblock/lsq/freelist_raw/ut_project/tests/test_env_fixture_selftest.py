"""Environment fixture positive and single-error self-checks.

These nodes validate the interaction, sampling, comparison and completion
obligations of the fixture only; they are marked selftest/envcheck and are not
DUT functional credit.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from checker import BitMapChecker, CheckerError
from env.coverage_adapter import load_project_coverage
from model import BitMapWindowModel
from transactions import (
    ALL_FREE_BITMAP,
    RESERVED_ONLY_BITMAP,
    BitMapCycleRequest,
    CycleSnapshot,
    LegalDomainError,
    TransactionError,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _snap(**overrides):
    base = dict(
        tick=2,
        phase="RISING_STABLE",
        reset=0,
        free_bitmap=ALL_FREE_BITMAP,
        allocate_count=0,
        can_allocate=(1, 1, 1),
        allocate_slots=(0, 1, 2),
    )
    base.update(overrides)
    return CycleSnapshot(**base)


async def test_env_legal_cycle_control(env):
    snap0 = await env.reset(free_bitmap=ALL_FREE_BITMAP)
    assert snap0.can_allocate == (1, 1, 1)
    assert snap0.allocate_slots == (0, 1, 2)
    assert snap0.phase == "RISING_STABLE"

    snap1 = await env.cycle(ALL_FREE_BITMAP, 1)
    assert snap1.allocate_slots == (1, 2, 3)
    free1 = ALL_FREE_BITMAP & ~(1 << 0)
    snap2 = await env.cycle(free1, 2)
    assert snap2.allocate_slots == (3, 4, 5)
    free2 = free1 & ~((1 << 1) | (1 << 2))
    snap3 = await env.cycle(free2, 3)
    assert snap3.allocate_slots == (6, 7, 8)

    summary = await env.finish(timeout_cycles=10, observe_cycles=0)
    assert summary["offered"] == summary["accepted"] == summary["completed"] == 4
    assert summary["outstanding"] == 0
    assert summary["stable_checks"] == 3
    assert summary["response_checks"] == 4
    assert env.checker.failed == 0

    # Formal DUT functional coverage is intentionally gated for selftest
    # nodes; use the capture=False auxiliary group for local report checks.
    report = env.coverage.report()
    assert report["aux"]["spec_basis_aux"]["samples"] >= 1
    assert report["aux"]["spec_basis_aux"]["covered"] is True


async def test_env_legal_domain_guard_blocks_bad_inputs(env):
    await env.reset(free_bitmap=ALL_FREE_BITMAP)
    tick_before = env.backend.tick
    offered_before = env.checker.offered
    with pytest.raises(LegalDomainError):
        await env.cycle(ALL_FREE_BITMAP & ~(1 << 0), 1)
    assert env.backend.tick == tick_before
    assert env.checker.offered == offered_before

    snap = await env.cycle(ALL_FREE_BITMAP, 1)
    assert snap.allocate_slots == (1, 2, 3)
    tick_before = env.backend.tick
    with pytest.raises(LegalDomainError):
        await env.cycle(ALL_FREE_BITMAP, 0)
    assert env.backend.tick == tick_before

    await env.cycle(ALL_FREE_BITMAP & ~(1 << 0), 0)
    summary = await env.finish()
    assert summary["outstanding"] == 0
    assert summary["offered"] == summary["completed"] == 3


async def test_env_wrong_expected_detected_at_response(env):
    await env.reset(free_bitmap=ALL_FREE_BITMAP)
    original_preview = env.model.preview

    def broken_preview(request):
        transition = original_preview(request)
        if transition.is_reset:
            return transition
        slots = list(transition.post_outputs.allocate_slots)
        assert slots[0] is not None
        slots[0] = (slots[0] + 1) % 56
        return replace(
            transition,
            post_outputs=replace(
                transition.post_outputs,
                allocate_slots=tuple(slots),
            ),
        )

    env.model.preview = broken_preview
    try:
        with pytest.raises(ScoreboardMismatch):
            await env.cycle(ALL_FREE_BITMAP, 1)
    finally:
        env.model.preview = original_preview

    assert env.checker.offered == 2
    assert env.checker.accepted == 2
    assert env.checker.completed == 1
    with pytest.raises(CheckerError):
        await env.finish()


def test_checker_input_identity_and_invariant_guards():
    model = BitMapWindowModel()
    checker = BitMapChecker(model, None)
    request = BitMapCycleRequest(
        reset=1,
        free_bitmap=ALL_FREE_BITMAP,
        allocate_count=0,
    )
    good = _snap(reset=1, tick=2, allocate_slots=(0, 1, 2))
    checker.check_inputs(request, good, "good")
    checker.check_output_invariants(good, "good")

    with pytest.raises(CheckerError):
        checker.check_inputs(request, _snap(reset=0), "bad_reset")
    with pytest.raises(CheckerError):
        checker.check_inputs(request, _snap(reset=1, free_bitmap=1), "bad_fb")
    with pytest.raises(CheckerError):
        checker.check_inputs(request, _snap(reset=1, allocate_count=1), "bad_cnt")
    with pytest.raises(CheckerError):
        checker.check_output_invariants(
            _snap(reset=1, can_allocate=(1, 0, 1)), "gap_prefix"
        )
    with pytest.raises(CheckerError):
        checker.check_output_invariants(
            _snap(reset=1, can_allocate=(1, 1, 1), allocate_slots=(7, 7, 9)),
            "duplicate",
        )
    with pytest.raises(CheckerError):
        checker.check_output_invariants(
            _snap(reset=1, can_allocate=(1, 0, 0), allocate_slots=(56, 0, 0)),
            "out_of_range",
        )


def test_model_legal_and_single_error_controls():
    model = BitMapWindowModel()
    with pytest.raises(TransactionError):
        model.preview(
            BitMapCycleRequest(
                reset=0,
                free_bitmap=ALL_FREE_BITMAP,
                allocate_count=0,
            )
        )

    t0 = model.preview(
        BitMapCycleRequest(
            reset=1,
            free_bitmap=RESERVED_ONLY_BITMAP,
            allocate_count=0,
        )
    )
    model.apply(t0)
    assert t0.post_outputs.allocate_slots == (0, 1, 2)

    with pytest.raises(LegalDomainError):
        model.preview(
            BitMapCycleRequest(
                reset=0,
                free_bitmap=RESERVED_ONLY_BITMAP & ~(1 << 0),
                allocate_count=0,
            )
        )

    t1 = model.preview(
        BitMapCycleRequest(
            reset=0,
            free_bitmap=RESERVED_ONLY_BITMAP,
            allocate_count=3,
        )
    )
    model.apply(t1)
    assert t1.delivered_slots == (0, 1, 2)
    assert t1.post_outputs.allocate_slots == (3, 4, 5)

    with pytest.raises(LegalDomainError):
        model.preview(
            BitMapCycleRequest(
                reset=0,
                free_bitmap=RESERVED_ONLY_BITMAP,
                allocate_count=0,
            )
        )

    free_038 = 0x38
    t2 = model.preview(
        BitMapCycleRequest(
            reset=0,
            free_bitmap=free_038,
            allocate_count=2,
        )
    )
    model.apply(t2)
    assert t2.post_outputs.allocate_slots == (5, None, None)
    assert t2.post_outputs.can_allocate == (1, 0, 0)

    with pytest.raises(LegalDomainError):
        model.preview(
            BitMapCycleRequest(
                reset=0,
                free_bitmap=0x20,
                allocate_count=2,
            )
        )


def test_aux_coverage_local_sampling_and_consistency():
    coverage_module = load_project_coverage()
    assert coverage_module.consistency_errors() == []
    coverage = coverage_module.create_coverage_set()
    coverage.sample_aux("spec_basis_aux", {"spec_basis_state": 0})
    report = coverage.aux["spec_basis_aux"].report()
    assert report["samples"] >= 1
    assert report["covered"] is True
