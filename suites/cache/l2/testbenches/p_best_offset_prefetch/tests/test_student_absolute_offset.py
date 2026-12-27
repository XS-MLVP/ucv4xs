"""Verify the first-stage best selector's signed offset magnitude."""

import pytest

from suites.cache.l2.testbenches.p_best_offset_prefetch.checker import BankHitChecker, TeacherPhaseChecker
from .test_scenarios import RRT_ROWS, SILENT, _bank_history_phase, _checked_idle, _fill_student_pool


@pytest.mark.scenario("S-STUD-QUERY", "S-STUD-RANK", "S-STUD-SELECT")
async def test_student_best_pair_retains_absolute_offset_bit_5(p_best_offset_prefetch_env):
    p_best_offset_prefetch_env.observe(**(TeacherPhaseChecker.PROBES | BankHitChecker.PROBES))
    teacher = TeacherPhaseChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_idle(p_best_offset_prefetch_env, teacher, RRT_ROWS, control=SILENT, req_ready=True)

    anchor = 0x12360
    offsets = (4, 25, -32, 27, -16, 8, 18, -30)
    await _fill_student_pool(p_best_offset_prefetch_env, teacher, anchor, list(offsets))
    p_best_offset_prefetch_env.observe(**TeacherPhaseChecker.SELECTOR_PROBES)

    phases = (
        ("minus-32-loses", (3, 4, 1, 7, 5, 2, 4, 3), 0),
        ("minus-32-wins", (3, 4, 7, 1, 5, 2, 4, 3), 1),
    )
    for phase, counts, expected_bit in phases:
        # The frozen best-order contract ranks strict current counts before confidence
        # or magnitude. The helper checks the accepted history and both phase edges.
        assert counts[2] != counts[3]
        expected_bank = max((2, 3), key=counts.__getitem__)
        expected_magnitude = abs(offsets[expected_bank])
        assert (expected_magnitude >> 5) & 1 == expected_bit

        ranks, cleanup = await _bank_history_phase(p_best_offset_prefetch_env, teacher, anchor, 25, counts, phase)
        assert tuple(teacher.pool) == offsets
        assert ranks[0] == expected_bank
        # At T+2, REG_4 and REG_5 still hold the pre-cleanup generation.
        probes = cleanup.probes
        assert probes["best_4_valid"]
        assert probes["best_4_index"] == expected_bank
        assert probes["best_4_abs"] == expected_magnitude

    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    teacher.finish()
