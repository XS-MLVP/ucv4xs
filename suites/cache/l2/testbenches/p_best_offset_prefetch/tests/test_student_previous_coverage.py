"""Check the victim tree's previous-phase counts from public training histories."""

import pytest

from suites.cache.l2.testbenches.p_best_offset_prefetch.checker import BankHitChecker, TeacherPhaseChecker
from suites.cache.l2.testbenches.p_best_offset_prefetch.model import StudentSlot, student_rank
from .test_scenarios import (
    CONFIDENCE_OFFSETS,
    RRT_ROWS,
    SILENT,
    _bank_history_phase,
    _checked_idle,
    _checked_train,
    _fill_student_pool,
)


def _check_victim_inputs(snapshot, counts):
    probes = snapshot.probes
    for bank, count in enumerate(counts):
        assert probes[f"previous_cov_{bank}"] == probes[f"victim_previous_{bank}"] == count
        assert probes[f"bank_count_{bank}"] == probes[f"bank_rows_{bank}"] == 0


async def _shared_predecessor_phase(p_best_offset_prefetch_env, teacher, anchor):
    """Give both inputs of two victim pairs a real count with bit 10 set."""
    banks = BankHitChecker(p_best_offset_prefetch_env.coverage, CONFIDENCE_OFFSETS)
    teacher.begin_phase(bank_history=banks)
    selected_banks = (0, 1, 4, 5)
    offsets = tuple(CONFIDENCE_OFFSETS[bank] for bank in selected_banks)
    probe = 0x6101F
    predecessors = tuple(probe - offset for offset in offsets)
    assert all(block // 64 == probe // 64 for block in predecessors)
    threshold = 1 << 10
    history = (*predecessors, *([probe] * threshold))
    expected_counts = tuple(threshold if bank in selected_banks else 0 for bank in range(8))

    sent = 0
    round_limit = 50 * len(teacher.CANDIDATES)
    for visit in range(round_limit):
        candidate = teacher.CANDIDATES[visit % len(teacher.CANDIDATES)]
        # Avoid scoring a teacher hit on any of the seeded predecessors.
        train_history = sent < len(history) and (sent < len(predecessors) or candidate not in offsets)
        block = 0x70400
        if train_history:
            block = history[sent]
        elif sent == len(history) and candidate == 25:
            block = anchor + 25

        accepted = await _checked_train(p_best_offset_prefetch_env, teacher, f"previous-wide-{visit}", block)
        assert accepted.before.edge.train_block == block
        sent += int(train_history)
        consumed = await p_best_offset_prefetch_env.step()
        teacher.check(consumed)
        written = await p_best_offset_prefetch_env.step()
        terminal = visit + 1 == round_limit
        # TeacherPhaseChecker independently accumulates RRT hits. Any earlier
        # candidate reaching 31 must commit before the accepted-round limit.
        assert teacher.committed == terminal
        banks.check(accepted, consumed, written, terminal_clear=terminal)
        teacher.check(written)
        if terminal:
            assert block == 0x70400 and sent == len(history)
            assert tuple(banks.counts) == expected_counts
            assert written.after.probes["student_end_count"] == banks.train_count == round_limit

    cleanup = await p_best_offset_prefetch_env.step()
    teacher.check(cleanup)
    assert teacher.closed_phase and teacher.published_offset == 25
    assert tuple(teacher.pool) == CONFIDENCE_OFFSETS
    _check_victim_inputs(cleanup.after, expected_counts)

    # Prior phase gives slot 5 confidence +1. In this phase all four high
    # counts tie, so slot 5 stays best and slot 2 is the lowest-ranked zero.
    confidence = (0, 0, -1, 0, 0, 1, 0, 0)
    slots = tuple(StudentSlot(offset, conf, previous=count) for offset, conf, count in
                  zip(CONFIDENCE_OFFSETS, confidence, expected_counts, strict=True))
    first_level = await p_best_offset_prefetch_env.step()
    teacher.check(first_level)
    for register_index, candidates, expected_bank in ((1, range(2), 1), (7, range(4, 6), 4)):
        winner = student_rank(slots, "victim", candidates)
        assert winner == expected_bank
        assert first_level.after.probes[f"victim_{register_index}_index"] == winner
        assert first_level.after.probes[f"victim_{register_index}_cov"] == slots[winner].previous == threshold
    second_level = await p_best_offset_prefetch_env.step()
    teacher.check(second_level)
    banks.finish()


@pytest.mark.scenario("S-STUD-QUERY", "S-STUD-RANK", "S-STUD-SELECT")
async def test_student_victim_carries_previous_coverage(p_best_offset_prefetch_env, record_property):
    p_best_offset_prefetch_env.observe(**(TeacherPhaseChecker.PROBES | BankHitChecker.PROBES))
    teacher = TeacherPhaseChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_idle(p_best_offset_prefetch_env, teacher, RRT_ROWS, control=SILENT, req_ready=True)
    anchor = 0x12360
    await _fill_student_pool(p_best_offset_prefetch_env, teacher, anchor, list(CONFIDENCE_OFFSETS))
    victim_tree = TeacherPhaseChecker.TREES["victim"]
    p_best_offset_prefetch_env.observe(**TeacherPhaseChecker.SELECTOR_PROBES, **{
        f"victim_previous_{bank}": f"{victim_tree}.io_sel_{bank}_lastPhaseCov"
        for bank in range(8)
    })

    histories = (
        ("slot-upper-bits", (12, 8, 512, 256, 18, 512, 20, 30)),
        ("left-pair-and-half", (220, 230, 200, 210, 1, 4, 8, 5)),
        ("right-pair-and-half", (1, 5, 8, 10, 304, 320, 296, 306)),
    )
    for name, counts in histories:
        # This helper checks accepted TrainOffer, physical bitmaps, independent
        # teacher score/round termination, and every local tree at T+3/T+4.
        _, carried = await _bank_history_phase(p_best_offset_prefetch_env, teacher, anchor, 25, counts, name)
        assert tuple(teacher.pool) == CONFIDENCE_OFFSETS
        assert carried.probes["student_end_count"] == 50 * len(teacher.CANDIDATES)
        _check_victim_inputs(carried, counts)

    await _shared_predecessor_phase(p_best_offset_prefetch_env, teacher, anchor)
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    teacher.finish()
    record_property("previous_coverage_checked", "4 phases; 1850 accepted each; teacher winner +25")
