"""Compare accepted reads and query consumption across the teacher commit window."""

import pytest

from suites.cache.l2.testbenches.p_best_offset_prefetch.checker import TeacherPhaseChecker
from .test_scenarios import RRT_ROWS, SILENT
from suites.cache.l2.testbenches.p_best_offset_prefetch.transactions import Train, TrainOffer


@pytest.mark.scenario("S-RRT-PHASE", "S-STUD-QUERY", "S-STUD-SELECT")
@pytest.mark.parametrize("boundary_block", [0x12320, 0x12221, None], ids=["hit", "wrong-tag", "idle"])
async def test_rrt_commit_read_and_student_response(p_best_offset_prefetch_env, boundary_block):
    # Common public TRAIN history from the zero-score round-limit scenario.
    # Relative cycle numbers start at the first post-reset edge.
    commit = 9501
    anchor = 0x12340
    miss = 0x70080
    schedule = {RRT_ROWS: anchor}
    for visit in range(1, 37 * 50):
        schedule[260 + (visit - 1) * 5] = anchor + 30 if visit == 1849 else miss
    if boundary_block is not None:
        schedule[commit] = boundary_block
        target = boundary_block + 32
        assert (target & 255) ^ ((target >> 8) & 255) == 0x63
        assert target >> 8 == (0x123 if boundary_block == 0x12320 else 0x122)
    schedule[commit + 13] = miss

    p_best_offset_prefetch_env.observe(**TeacherPhaseChecker.PROBES,
                raw_query_valid="student.filterTable.io_queryResp_valid")
    checker = TeacherPhaseChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    accepted = set()
    counted = 0
    boundary_score = None
    for edge in range(commit + 34):
        block = schedule.get(edge)
        identity = None
        if block is not None:
            tag, index = divmod(block, 1024)
            identity = p_best_offset_prefetch_env.offer(TrainOffer(f"boundary-{edge}", Train(tag, index, False, 0x11), None))
        cycle = await p_best_offset_prefetch_env.step(control=SILENT, req_ready=True)
        before, after = cycle.before, cycle.after
        p, q = before.probes, after.probes
        assert before.edge.train_fire == (identity is not None)
        if identity is not None:
            assert before.edge.train_block == block
            assert p_best_offset_prefetch_env.train_progress(identity).accepted == before.edge
            accepted.add(edge)
        assert not before.edge.req_valid and not after.edge.req_valid

        # Expected response identity and denominator come from the accepted
        # input ledger. The raw response at T+1 is visible even when consumption
        # is blocked by the approved student phase-end clear policy.
        assert bool(p["raw_query_valid"]) == (edge - 1 in accepted)
        assert bool(q["raw_query_valid"]) == (edge in accepted)
        assert p["student_train_count"] == counted
        assert bool(p["student_clear"]) == (commit < edge <= commit + 2)
        if edge == commit + 2:
            counted = 0
        elif edge != commit + 1 and edge - 1 in accepted:
            counted += 1
        assert q["student_train_count"] == counted
        checker.check(cycle)

        if edge == commit:
            assert (p["teacher_ptr"], p["teacher_round"], p["teacher_state"]) == (0, 50, 1)
            assert q["commit"] and q["student_train_count"] == 1850
            if identity is not None:
                assert p["read_ready"] and p["ram_en"] and not p["ram_write"]
                assert (p["read_offset"], p["read_ptr"], p["ram_row"]) == (96, 0, 0x63)
        elif edge == commit + 1:
            assert not before.edge.train_ready
            assert (p["result"], p["result_ptr"], p["result_hit"], p["teacher_state"]) == (1, 36, 1, 0)
            assert q["score_36"] == q["best_score"] == 0
            assert q["student_end_count"] == 1850
        elif edge == commit + 2:
            assert not before.edge.train_ready and p["teacher_state"]
            assert bool(p["result"]) == (boundary_block is not None)
            if boundary_block is not None:
                assert (p["result_ptr"], p["result_hit"]) == (0, boundary_block == 0x12320)
            # S-RRT-PHASE leaves the product policy for this cross-phase hit
            # open. Check that a miss/idle never scores, and that any increment
            # from one old ptr0 hit is bounded and attributed only to ptr0.
            boundary_score = q["score_0"]
            assert boundary_score in ((0, 1) if boundary_block == 0x12320 else (0,))
            assert all(q[f"score_{ptr}"] == 0 for ptr in range(1, 37))
            assert q["best_score"] == boundary_score
            assert q["student_end_count"] == 1850 and q["student_train_count"] == 0
            assert checker.closed_phase
            print(f"cross-phase ptr0 score increment observed: {boundary_score}")
        elif edge > commit + 2:
            # No new hits in this bounded suffix, so any previously observed
            # score must remain stable regardless of the unresolved policy.
            assert q["score_0"] == boundary_score
            assert all(q[f"score_{ptr}"] == 0 for ptr in range(1, 37))
            assert q["best_score"] == boundary_score and not q["commit"]
            assert q["student_end_count"] == 1850
            if edge == commit + 13:
                assert (p["teacher_ptr"], p["read_offset"], p["read_ptr"]) == (0, 96, 0)
            if edge == commit + 15:
                assert (p["result"], p["result_ptr"], p["result_hit"]) == (1, 0, 0)
                assert p["student_train_count"] == 1
    assert accepted == set(schedule)
    assert counted == 1
    assert not q["raw_query_valid"] and not q["result"]
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    checker.finish()
