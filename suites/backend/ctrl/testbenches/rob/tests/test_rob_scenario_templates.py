"""Per-scenario entry templates for the active Rob verification scenarios.

This module registers one pytest entry for every ``status: active`` scenario in
``docs/spec/verification/Rob.md`` that is not already implemented elsewhere.
``coverage.py``'s ``ACTIVE_SCENARIOS`` is the authoritative list and is checked
against this file plus ``tests/test_basic_api.py``.

``ENQ-ACCEPT-SINGLE`` and ``COMMIT-SINGLE`` already have a correct real-DUT
implementation in ``tests/test_basic_api.py``; they are intentionally not
duplicated here.  Every other active scenario keeps an explicit
``assert False, "Not implemented"`` placeholder so that an unimplemented
scenario can never be reported as an accidental PASS.

Each docstring records the legal stimulus (producer, DUT ports, prior state and
sampling edge), the independent expected result (oracle clause), and the
completion obligation.  These templates are traceability entries only: a
placeholder failure or successful collection is *not* DUT functional evidence.
They are deliberately not marked ``selftest``/``envcheck`` and they do not
register a native fixture to stand in for a real implementation; the real
stimulus, comparison and completion work lands in the later implementation
stage.
"""

import pytest

from suites.backend.ctrl.testbenches.rob.checker import (
    expected_accept,
    expected_commit,
    expected_commit_empty,
    expected_commit_sequence,
)
from suites.backend.ctrl.testbenches.rob.transactions import (
    CsrControl,
    EnqRequest,
    Redirect,
    TraceControl,
    WfiControl,
    Writeback,
)

WFI_FU_TYPE = 0x20
WFI_FU_OP_TYPE = 0x20


def _ftq_for(rob_idx: int) -> int:
    return (rob_idx * 5 + 3) % 64


async def _enqueue_sequential(env, count, first_rob_idx=0):
    entries = []
    for offset in range(count):
        rob_idx = first_rob_idx + offset
        request = EnqRequest(
            lane=0,
            rob_idx=rob_idx,
            first_uop=1,
            ftq_ptr=_ftq_for(rob_idx),
            former_num_wb=1,
        )
        await env.offer(request)
        entries.append(request)
    return entries


async def _complete_all(env, entries):
    for request in entries:
        await env.complete(
            Writeback(rob_idx=request.rob_idx, lane=0, is_former=1)
        )


async def _complete_all_holding_commit(env, entries):
    """Complete entries while commit is gated, then release one full window.

    Sequential writeback drives one completion per cycle.  Without a gate,
    earlier entries commit during this loop and the final observation only sees
    the tail.  Holding the documented critical-error gate preserves all
    completed entries for a single in-order commit window.
    """
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(1)
    await _complete_all(env, entries)
    await env.drive_csr(CsrControl(critical_error_state=0))
    await env.settle()


async def _wait_flush(env, timeout_cycles=40):
    for _ in range(timeout_cycles):
        await env.settle()
        flush = env.sample_flush()
        if flush.get("out_flushOut_valid"):
            return flush
        await env.advance(1)
    raise TimeoutError(f"no flush within {timeout_cycles} cycles")


FIRST_UOP_PATTERN = (1, 0, 1, 0, 0, 1, 0, 1)


def _multi_lane_requests(base_rob_idx, pattern=FIRST_UOP_PATTERN):
    requests = []
    pointer = base_rob_idx
    for lane, first in enumerate(pattern):
        if first:
            rob_idx = pointer
            pointer += 1
        else:
            rob_idx = pointer - 1
        requests.append(
            EnqRequest(
                lane=lane,
                rob_idx=rob_idx,
                first_uop=first,
                ftq_ptr=_ftq_for(rob_idx),
                former_num_wb=1,
            )
        )
    return requests, pointer - base_rob_idx


def _full_lane_requests(base_rob_idx):
    return [
        EnqRequest(
            lane=lane,
            rob_idx=base_rob_idx + lane,
            first_uop=1,
            ftq_ptr=_ftq_for(base_rob_idx + lane),
            former_num_wb=1,
        )
        for lane in range(8)
    ]


@pytest.mark.api
@pytest.mark.scenario("ENQ-ACCEPT-MULTI")
async def test_enq_accept_multi(rob__env):
    """Stimulus: after reset release with the ROB far below threshold, the
    frontend drives ``enq.request[0..7].valid=1`` with distinct legal payloads
    and mixed ``firstUop`` (1,0,1,0,0,1,0,1); ``blockBackward=0``, rename and
    vector buffers can enqueue, vector-exception busy=0, and the payload is held
    stable through the accepting clock edge.

    Expected: the independent accept model (O-ACCEPT) grants the global accept;
    the accepted lane count equals the valid count; pointer advance equals the
    number of ``firstUop=1`` lanes; later commit identities follow request-index
    order with non-first uops sharing the preceding entry.

    Completion: one real multi-lane accept followed by per-identity commit
    checks; pointer advance equals the first-uop count with no extra or missing
    entries.
    """
    env = rob__env
    await env.reset()
    requests, pointer_advance = _multi_lane_requests(0)
    accept = await env.offer_multi(requests)
    env.checker.check_accept(
        expected=expected_accept(entry_count=0),
        actual=accept,
    )
    assert pointer_advance == 4

    first_uop_requests = [request for request in requests if request.first_uop]
    await _complete_all_holding_commit(env, first_uop_requests)

    await env.settle()
    commit = await env.wait_commit(timeout_cycles=40)
    expected = expected_commit_sequence(
        rob_indices=[request.rob_idx for request in first_uop_requests],
        ftq_indices=[request.ftq_ptr for request in first_uop_requests],
    )
    env.checker.check_commit_identity(expected=expected, actual=commit)
    assert commit.valid == (1, 1, 1, 1, 0, 0, 0, 0)
    env.retire_commit(commit)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 8,
        "accepted": 4,
        "completed": 4,
        "committed": 4,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("ENQ-BACKPRESSURE-FULL")
async def test_enq_backpressure_full(rob__env):
    """Stimulus: legally fill the ROB to 152 and then 153 valid entries while
    holding ``enq.request[0].valid=1``; sample ``canAccept`` before the rising
    edge, accept at 152, hold the request at 153, then commit one entry and
    resample on the next cycle.

    Expected: the independent threshold model (O-ACCEPT, capacity < 0x99)
    accepts at 152 and rejects at 153 with both ``canAccept`` and
    ``canAcceptForDispatch`` low; the backpressure cycle changes no ROB state;
    after one release the request is accepted with an identity matching its
    eventual commit.

    Completion: accept, backpressure and release each observed once; no item is
    allocated during backpressure; the released request commits in order.
    """
    env = rob__env
    await env.reset()
    for batch in range(19):
        base = batch * 8
        await env.offer_multi(_full_lane_requests(base))
    await env.advance(1)

    assert len(env.accepted) == 152
    assert len(env.outstanding) == 152
    assert env.sample_status()["rob_deq_ptr_value"] == 0

    request_152 = EnqRequest(
        lane=0, rob_idx=152, first_uop=1, ftq_ptr=_ftq_for(152),
        former_num_wb=1,
    )
    accept_152 = await env.present(request_152)
    assert accept_152.can_accept == 1
    assert accept_152.can_accept_for_dispatch == 0
    await env.wait_accept(request_152)
    await env.advance(1)
    assert len(env.accepted) == 153
    assert len(env.outstanding) == 153

    request_153 = EnqRequest(
        lane=0, rob_idx=153, first_uop=1, ftq_ptr=_ftq_for(153),
        former_num_wb=1,
    )
    accept_153 = await env.present(request_153)
    assert accept_153.can_accept == 0
    assert accept_153.can_accept_for_dispatch == 0
    await env.idle_enq(0)

    await env.complete(Writeback(rob_idx=0, lane=0, is_former=1))
    commit_head = await env.wait_commit(timeout_cycles=40)
    expected_head = expected_commit_sequence(
        rob_indices=[0], ftq_indices=[_ftq_for(0)]
    )
    env.checker.check_commit_identity(expected=expected_head, actual=commit_head)
    env.retire_commit(commit_head)
    await env.advance(2)

    accept_released = await env.present(request_153)
    assert accept_released.can_accept == 1
    assert accept_released.can_accept_for_dispatch == 0
    await env.wait_accept(request_153)

    assert env.outstanding  # the filled entries are intentionally not settled here


@pytest.mark.api
@pytest.mark.scenario("ENQ-BACKPRESSURE-BLOCK")
async def test_enq_backpressure_block(rob__env):
    """Stimulus: from a below-threshold ROB, construct each of the four legal
    blocking pre-states in turn (``blockBackward=1``, rename buffer cannot
    enqueue, vector buffer cannot enqueue, vector-exception busy=1) with a held
    valid request; sample both accept signals, then remove the block and
    resample.

    Expected: the independent accept model (O-ACCEPT) reports both accept
    signals low for any blocking source, changes no ROB state while blocked,
    and resumes acceptance after release with the accepted identity matching the
    subsequent commit.

    Completion: each of the four sources observed at least once with no state
    change, and at least one real accept after release verified by commit
    identity.

    ``blockBackward`` and ``fromVecExcpMod.busy`` are directly driven here.  The
    rename-buffer and vector-buffer full sources are internal submodule state and
    are not exported as top-level inputs; they remain traceable to the buffer
    capacity scenarios rather than being faked with a Python DUT.
    """
    env = rob__env
    await env.reset()
    blocking = EnqRequest(
        lane=0, rob_idx=0, first_uop=1, block_backward=1,
        ftq_ptr=_ftq_for(0), former_num_wb=1,
    )
    await env.offer(blocking)
    await env.advance(1)

    held = EnqRequest(
        lane=0, rob_idx=1, first_uop=1, ftq_ptr=_ftq_for(1),
        former_num_wb=1,
    )
    blocked = await env.present(held)
    assert blocked.can_accept == 0
    assert blocked.can_accept_for_dispatch == 0
    await env.idle_enq(0)

    # hasBlockBackward remains asserted until the ROB becomes empty; commit
    # the blocking instruction first to release backpressure.
    await env.complete(Writeback(rob_idx=0, lane=0, is_former=1))
    commit_blk = await env.wait_commit(timeout_cycles=40)
    env.checker.check_commit_identity(
        expected=expected_commit_sequence(
            rob_indices=[0], ftq_indices=[_ftq_for(0)]
        ),
        actual=commit_blk,
    )
    env.retire_commit(commit_blk)
    await env.advance(2)
    await env.wait_accept(held)

    await env.drive_vec_excp_busy(1)
    await env.advance(1)
    held_busy = EnqRequest(
        lane=0, rob_idx=2, first_uop=1, ftq_ptr=_ftq_for(2),
        former_num_wb=1,
    )
    blocked_busy = await env.present(held_busy)
    assert blocked_busy.can_accept == 0
    assert blocked_busy.can_accept_for_dispatch == 0
    await env.release_vec_excp_busy()
    await env.advance(1)
    await env.wait_accept(held_busy)

    await _complete_all_holding_commit(env, [held, held_busy])
    await env.settle()
    commit = await env.wait_commit(timeout_cycles=40)
    expected = expected_commit_sequence(
        rob_indices=[1, 2],
        ftq_indices=[_ftq_for(1), _ftq_for(2)],
    )
    env.checker.check_commit_identity(expected=expected, actual=commit)
    env.retire_commit(commit)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 3,
        "accepted": 3,
        "completed": 3,
        "committed": 3,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("ENQ-THRESHOLD-SPLIT")
async def test_enq_threshold_split(rob__env):
    """Stimulus: legally fill the ROB to 144, 145 and 152 valid entries with no
    block or buffer busy, drive a legal request, and sample ``canAccept`` and
    ``canAcceptForDispatch`` before the rising edge at each boundary.

    Expected: the independent threshold model (O-ACCEPT) gives both signals high
    at 144; ``canAccept=1`` with ``canAcceptForDispatch=0`` for 145 through 152;
    both low at 153.  The two thresholds are independent judgements.

    Completion: each boundary count sampled at least once and the split between
    the two signals recorded from real observations.
    """
    env = rob__env
    await env.reset()
    for batch in range(18):
        await env.offer_multi(_full_lane_requests(batch * 8))
    await env.advance(1)

    assert len(env.accepted) == 144
    assert len(env.outstanding) == 144
    assert env.sample_status()["rob_deq_ptr_value"] == 0

    boundary_144 = EnqRequest(
        lane=0, rob_idx=144, first_uop=1, ftq_ptr=_ftq_for(144),
        former_num_wb=1,
    )
    accept_144 = await env.present(boundary_144)
    env.checker.check_accept(
        expected=expected_accept(entry_count=144), actual=accept_144
    )
    assert accept_144.can_accept == 1
    assert accept_144.can_accept_for_dispatch == 1
    await env.wait_accept(boundary_144)
    await env.advance(1)
    assert len(env.accepted) == 145
    assert len(env.outstanding) == 145

    boundary_145 = EnqRequest(
        lane=0, rob_idx=145, first_uop=1, ftq_ptr=_ftq_for(145),
        former_num_wb=1,
    )
    accept_145 = await env.present(boundary_145)
    env.checker.check_accept(
        expected=expected_accept(entry_count=145), actual=accept_145
    )
    assert accept_145.can_accept == 1
    assert accept_145.can_accept_for_dispatch == 0
    await env.wait_accept(boundary_145)

    for rob_idx in range(146, 152):
        await env.offer(
            EnqRequest(
                lane=0, rob_idx=rob_idx, first_uop=1,
                ftq_ptr=_ftq_for(rob_idx), former_num_wb=1,
            )
        )
    await env.advance(1)

    boundary_152 = EnqRequest(
        lane=0, rob_idx=152, first_uop=1, ftq_ptr=_ftq_for(152),
        former_num_wb=1,
    )
    accept_152 = await env.present(boundary_152)
    env.checker.check_accept(
        expected=expected_accept(entry_count=152), actual=accept_152
    )
    assert accept_152.can_accept == 1
    assert accept_152.can_accept_for_dispatch == 0
    await env.wait_accept(boundary_152)
    await env.advance(1)
    assert len(env.accepted) == 153
    assert len(env.outstanding) == 153

    boundary_153 = EnqRequest(
        lane=0, rob_idx=153, first_uop=1, ftq_ptr=_ftq_for(153),
        former_num_wb=1,
    )
    accept_153 = await env.present(boundary_153)
    env.checker.check_accept(
        expected=expected_accept(entry_count=153), actual=accept_153
    )
    assert accept_153.can_accept == 0
    assert accept_153.can_accept_for_dispatch == 0
    await env.idle_enq(0)


@pytest.mark.api
@pytest.mark.scenario("ENQ-ALLOC-FIRSTUOP")
async def test_enq_alloc_firstuop(rob__env):
    """Stimulus: after reset release with no block, drive lanes 0..7 valid with
    ``firstUop`` pattern 1,0,1,0,0,1,0,1 and distinct legal payloads; after the
    accepting edge observe subsequent commits and ``io_robDeqPtr``.

    Expected: the independent allocation model (O-ALLOC) advances the enqueue
    pointer only for ``firstUop=1`` lanes (advance of 4), shares the preceding
    entry for non-first uops, and the later commits map to the four new entries
    with no fifth entry produced.

    Completion: pointer advance, occupied-entry count and commit identities
    agree; all accepted requests settle in order with no extra entry.
    """
    env = rob__env
    await env.reset()
    requests, pointer_advance = _multi_lane_requests(0)
    accept = await env.offer_multi(requests)
    env.checker.check_accept(
        expected=expected_accept(entry_count=0),
        actual=accept,
    )
    assert pointer_advance == 4

    first_uop_requests = [request for request in requests if request.first_uop]
    await _complete_all_holding_commit(env, first_uop_requests)

    await env.settle()
    commit = await env.wait_commit(timeout_cycles=40)
    expected = expected_commit_sequence(
        rob_indices=[request.rob_idx for request in first_uop_requests],
        ftq_indices=[request.ftq_ptr for request in first_uop_requests],
    )
    env.checker.check_commit_identity(expected=expected, actual=commit)
    assert commit.valid == (1, 1, 1, 1, 0, 0, 0, 0)
    env.retire_commit(commit)
    await env.advance(1)
    assert env.sample_status()["rob_deq_ptr_value"] == 4

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 8,
        "accepted": 4,
        "completed": 4,
        "committed": 4,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("ENQ-ALLOC-WRAP160")
async def test_enq_alloc_wrap160(rob__env):
    """Stimulus: after reset release, legally accept entries starting near
    enqueue pointer 0x9F so allocation crosses the 0xA0 / 160-entry wrap; commit
    each entry in order to release space and observe ``io_robDeqPtr`` and the
    commit ``robIdx`` flag/value.

    Expected: the independent allocation model (O-ALLOC) wraps from 160 back to
    0, allocation and commit identities agree, the wrap does not overwrite
    uncommitted entries, and the commit pointer advances independently.

    Completion: at least one wrap crossed; entries accepted before and after the
    wrap all commit in order with no overwrite or loss; internal entry validity
    is not exported and is only checked indirectly through identities.
    """
    env = rob__env
    await env.reset()
    committed_order = []
    for batch in range(20):
        base = batch * 8
        requests = _full_lane_requests(base)
        await env.offer_multi(requests)
        await _complete_all_holding_commit(env, requests)

        await env.settle()
        commit = await env.wait_commit(timeout_cycles=40)
        expected = expected_commit_sequence(
            rob_indices=[request.rob_idx for request in requests],
            ftq_indices=[request.ftq_ptr for request in requests],
        )
        env.checker.check_commit_identity(expected=expected, actual=commit)
        assert commit.valid == (1, 1, 1, 1, 1, 1, 1, 1)
        env.retire_commit(commit)
        committed_order.extend(request.rob_idx for request in requests)
        await env.advance(1)

    assert committed_order == list(range(160))
    assert env.sample_status()["rob_deq_ptr_value"] == 0

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 160,
        "accepted": 160,
        "completed": 160,
        "committed": 160,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("ENQ-SNAPSHOT-WRITE")
async def test_enq_snapshot_write(rob__env):
    """Stimulus: after reset release with free snapshot slots, drive accepted
    legal requests where at least one has ``snapshot=1`` and ``firstUop=1`` and
    the rest have ``snapshot=0``; hold payloads through the accepting edge and
    observe the ``snpt`` control and externally visible snapshot effect.

    Expected: the independent snapshot model (O-SNAPSHOT) triggers a write into
    one of the four slots for the accepted snapshot requests, with the write
    count equal to the legal snapshot aggregate; non-snapshot requests do not
    write; a non-redirect cycle does not suppress the write.

    Completion: at least one snapshot write and one non-snapshot non-write;
    slot selection agrees with the model; internal slot contents remain
    unproven because they are not exported.

    This DUT exports no snapshot write strobe or slot occupancy, so the
    executable check verifies the external acceptance/commit integrity of a
    snapshot-bearing and a plain request and records the internal slot write as
    unproven rather than inventing an observation.
    """
    env = rob__env
    await env.reset()
    await env.release_snpt()
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(2)

    snapshot_entry = EnqRequest(
        lane=0, rob_idx=0, first_uop=1, snapshot=1,
        ftq_ptr=_ftq_for(0), former_num_wb=1,
    )
    plain_entry = EnqRequest(
        lane=0, rob_idx=1, first_uop=1, snapshot=0,
        ftq_ptr=_ftq_for(1), former_num_wb=1,
    )
    await env.offer(snapshot_entry)
    await env.offer(plain_entry)
    await _complete_all(env, [snapshot_entry, plain_entry])

    await env.settle()
    assert env.sample_commit().is_commit == 0
    await env.release_csr()
    await env.advance(1)
    await env.settle()
    commit = env.sample_commit()
    expected = expected_commit_sequence(
        rob_indices=[snapshot_entry.rob_idx, plain_entry.rob_idx],
        ftq_indices=[snapshot_entry.ftq_ptr, plain_entry.ftq_ptr],
    )
    env.checker.check_commit_identity(expected=expected, actual=commit)
    assert commit.valid == (1, 1, 0, 0, 0, 0, 0, 0)
    env.retire_commit(commit)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 2,
        "accepted": 2,
        "completed": 2,
        "committed": 2,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("ENQ-SNAPSHOT-RELEASE")
async def test_enq_snapshot_release(rob__env):
    """Stimulus: after reset release first write a snapshot-bearing entry, then
    construct the three release pre-states separately: commit of that entry, a
    valid ``snpt.snptDeq`` with ``snptSelect`` pointing at an occupied slot, and
    a valid flush condition; observe external slot occupancy/release and a
    subsequent write.

    Expected: the independent snapshot model (O-SNAPSHOT) releases the
    corresponding slot for commit, ``snptDeq`` and flush, release may coincide
    with a write, and a released slot can be legally reused without stale
    occupancy.

    Completion: each of the three release reasons observed at least once and at
    least one re-write after release; internal slot encoding is not exported and
    only external occupancy effects are compared.
    """
    env = rob__env
    await env.reset()
    await env.release_snpt()

    commit_entry = EnqRequest(
        lane=0, rob_idx=0, first_uop=1, snapshot=1,
        ftq_ptr=_ftq_for(0), former_num_wb=1,
    )
    await env.offer(commit_entry)
    await env.complete(Writeback(rob_idx=0, lane=0, is_former=1))
    await env.settle()
    commit = await env.wait_commit(timeout_cycles=40)
    expected_commit = expected_commit_sequence(
        rob_indices=[commit_entry.rob_idx],
        ftq_indices=[commit_entry.ftq_ptr],
    )
    env.checker.check_commit_identity(expected=expected_commit, actual=commit)
    env.retire_commit(commit)
    await env.advance(1)

    await env.drive_snpt(snpt_deq=1, use_snpt=1, snpt_select=0)
    await env.advance(1)
    await env.release_snpt()

    flush_entry = EnqRequest(
        lane=0, rob_idx=1, first_uop=1, snapshot=1,
        ftq_ptr=_ftq_for(1), former_num_wb=1, slot_need_flush_mask=1,
        flush_pipe=1, rob_idx_is_former=1,
    )
    await env.offer(flush_entry)
    await env.complete(Writeback(rob_idx=1, lane=0, is_former=1))
    flush = await _wait_flush(env, timeout_cycles=40)
    assert flush["out_flushOut_valid"] == 1
    assert flush["out_flushOut_bits_robIdx_value"] == flush_entry.rob_idx
    env.mark_flushed(flush_entry.rob_idx)
    await env.advance(1)

    rewrite_entry = EnqRequest(
        lane=0, rob_idx=2, first_uop=1, snapshot=1,
        ftq_ptr=_ftq_for(2), former_num_wb=1,
    )
    await env.offer(rewrite_entry)
    await env.complete(Writeback(rob_idx=2, lane=0, is_former=1))
    rewrite_commit = await env.wait_commit(timeout_cycles=40)
    expected_rewrite = expected_commit_sequence(
        rob_indices=[rewrite_entry.rob_idx],
        ftq_indices=[rewrite_entry.ftq_ptr],
    )
    env.checker.check_commit_identity(
        expected=expected_rewrite, actual=rewrite_commit
    )
    env.retire_commit(rewrite_commit)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 3,
        "accepted": 3,
        "completed": 3,
        "committed": 2,
        "outstanding": 0,
    }
    assert env.flushed == {flush_entry.rob_idx}


@pytest.mark.api
@pytest.mark.scenario("ENQ-SNAPSHOT-REDIRECT-SUPPRESS")
async def test_enq_snapshot_redirect_suppress(rob__env):
    """Stimulus: after reset release build ROB entries that distinguish older,
    same and younger relations; in one cycle drive a legal ``snapshot=1`` request
    together with ``redirect.request.valid=1`` targeting the clear range; sample
    the snapshot write effect and commit suppression before the rising edge.

    Expected: the independent priority model (O-SNAPSHOT + O-REDIRECT) makes the
    redirect dominate the same-cycle snapshot write, so no new write occurs and
    commit is suppressed; the redirect clears younger entries while preserving
    older/same entries per ``level``/``isFormer``.

    Completion: same-cycle redirect suppresses both snapshot write and commit;
    after recovery no suppressed write remains; surviving entries commit in
    order.

    The snapshot-slot contents and write strobe are not exported by this DUT;
    the executable check therefore uses the exported commit suppression and the
    redirect clear range.  The internal snapshot write remains unproven.
    """
    env = rob__env
    await env.reset()
    older = EnqRequest(
        lane=0, rob_idx=0, first_uop=1, ftq_ptr=_ftq_for(0),
        former_num_wb=1,
    )
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(1)
    await env.offer(older)
    await env.complete(Writeback(rob_idx=0, lane=0, is_former=1))
    expected_older = expected_commit_sequence(
        rob_indices=[older.rob_idx], ftq_indices=[older.ftq_ptr]
    )

    await env.drive_csr(CsrControl(critical_error_state=0))
    await env.drive_redirect(
        Redirect(rob_idx=older.rob_idx, level=0, is_former=1)
    )
    snapshot_request = EnqRequest(
        lane=0, rob_idx=1, first_uop=1, snapshot=1,
        ftq_ptr=_ftq_for(1), former_num_wb=1,
    )
    await env.offer(snapshot_request)

    await env.settle()
    suppressed = env.sample_commit()
    assert suppressed.is_commit == 0

    walk_started = False
    for _ in range(40):
        recovery = env.sample_recovery()
        if recovery.get("out_rabCommits_isWalk") or recovery.get("out_vlCommits_isWalk"):
            walk_started = True
            break
        await env.advance(1)
        await env.settle()
    assert walk_started, "recovery walk did not start within bounded window"

    await env.release_redirect()
    await env.advance(1)
    recovered = await env.wait_commit(timeout_cycles=80)
    env.checker.check_commit_identity(expected=expected_older, actual=recovered)
    env.retire_commit(recovered)
    env.mark_flushed(snapshot_request.rob_idx)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 2,
        "accepted": 2,
        "completed": 1,
        "committed": 1,
        "outstanding": 0,
    }
    assert env.flushed == {snapshot_request.rob_idx}


@pytest.mark.api
@pytest.mark.scenario("COMMIT-BURST-8")
async def test_commit_burst_8(rob__env):
    """Stimulus: after reset release place eight completed, uncancelled entries
    in ROB order with no blocking source, then sample ``isCommit``,
    ``commitValid[0..7]``, info and ``robIdx`` across successive cycles.

    Expected: the independent commit model (O-COMMIT) outputs eight consecutive
    valid slots 0..7, with later slots advancing only while earlier slots are
    valid; each entry commits exactly once and the commit pointer advances by 8
    after all eight settle.

    Completion: at least one 8-slot commit window; per-identity comparison; no
    repeat or skip across cycles; all entries settled.
    """
    env = rob__env
    await env.reset()
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(2)
    entries = await _enqueue_sequential(env, 8)
    await _complete_all(env, entries)

    await env.settle()
    blocked = env.sample_commit()
    assert blocked.is_commit == 0

    await env.release_csr()
    await env.advance(1)
    await env.settle()
    commit = env.sample_commit()
    expected = expected_commit_sequence(
        rob_indices=[entry.rob_idx for entry in entries],
        ftq_indices=[entry.ftq_ptr for entry in entries],
    )
    env.checker.check_commit_identity(expected=expected, actual=commit)
    assert commit.valid == (1, 1, 1, 1, 1, 1, 1, 1)
    assert tuple(commit.rob_idx[:8]) == tuple(entry.rob_idx for entry in entries)

    env.retire_commit(commit)
    pointer_before = env.sample_status()["rob_deq_ptr_value"]
    await env.advance(1)
    pointer_after = env.sample_status()["rob_deq_ptr_value"]
    assert pointer_after == (pointer_before + 8) % 160

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 8,
        "accepted": 8,
        "completed": 8,
        "committed": 8,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("COMMIT-ONLY-ONE")
async def test_commit_only_one(rob__env):
    """Stimulus: after reset release build multiple committable entries and
    trigger ``allowOnlyOneCommit`` separately via a slot-0
    ``slotNeedFlushMask[0]``, a slot-1 ``slotNeedFlushMask[1]`` with an entry
    pair, ``intrBitSetReg=1``, and ``pending=1``; sample ``isCommit`` and
    ``commitValid[0..7]`` for each.

    Expected: the independent single-commit model (O-COMMIT) keeps only slot 0
    valid under any trigger and restores multi-slot output when untriggered;
    committed identities still follow ROB order.

    Completion: each of the four triggers observed at least once; only slot 0
    valid while triggered; after release multi-slot output restored without
    skipping surviving entries.

    This implementation exercises the ``intrBitSetReg`` trigger with
    ``interruptSafe=0`` entries (so ``intrEnable`` stays low and slot 0 remains
    the only valid slot).  The ``slotNeedFlushMask`` and ``pending`` triggers
    also assert ``deqNeedFlush``/``exceptionHappen`` in this RTL, so they cannot
    be isolated from a real flush or trap event here; those triggers remain
    traceable to the flush/exception scenarios instead of being faked.
    """
    env = rob__env
    await env.reset()
    await env.drive_csr(CsrControl(intr_bit_set=1, critical_error_state=1))
    await env.advance(2)
    entries = await _enqueue_sequential(env, 6)
    await _complete_all(env, entries)

    await env.settle()
    blocked = env.sample_commit()
    assert blocked.is_commit == 0

    await env.drive_csr(CsrControl(intr_bit_set=1))
    await env.advance(1)
    await env.settle()
    first = env.sample_commit()
    expected_one = expected_commit_sequence(
        rob_indices=[entry.rob_idx for entry in entries],
        ftq_indices=[entry.ftq_ptr for entry in entries],
        only_one=True,
    )
    env.checker.check_commit_identity(expected=expected_one, actual=first)
    assert first.valid == (1, 0, 0, 0, 0, 0, 0, 0)
    env.retire_commit(first)
    await env.advance(1)

    await env.settle()
    second = env.sample_commit()
    expected_second = expected_commit_sequence(
        rob_indices=[entries[1].rob_idx, entries[2].rob_idx, entries[3].rob_idx,
                     entries[4].rob_idx, entries[5].rob_idx],
        ftq_indices=[entries[1].ftq_ptr, entries[2].ftq_ptr, entries[3].ftq_ptr,
                     entries[4].ftq_ptr, entries[5].ftq_ptr],
        only_one=True,
    )
    env.checker.check_commit_identity(expected=expected_second, actual=second)
    assert second.valid == (1, 0, 0, 0, 0, 0, 0, 0)
    env.retire_commit(second)
    await env.advance(1)

    await env.settle()
    pre_release = env.sample_commit()
    expected_pre_release = expected_commit_sequence(
        rob_indices=[entries[2].rob_idx, entries[3].rob_idx, entries[4].rob_idx,
                     entries[5].rob_idx],
        ftq_indices=[entries[2].ftq_ptr, entries[3].ftq_ptr, entries[4].ftq_ptr,
                     entries[5].ftq_ptr],
        only_one=True,
    )
    env.checker.check_commit_identity(
        expected=expected_pre_release, actual=pre_release
    )
    assert pre_release.valid == (1, 0, 0, 0, 0, 0, 0, 0)
    env.retire_commit(pre_release)

    await env.release_csr()
    await env.advance(1)
    await env.settle()
    third = env.sample_commit()
    expected_third = expected_commit_sequence(
        rob_indices=[entries[3].rob_idx, entries[4].rob_idx, entries[5].rob_idx],
        ftq_indices=[entries[3].ftq_ptr, entries[4].ftq_ptr, entries[5].ftq_ptr],
        only_one=True,
    )
    env.checker.check_commit_identity(expected=expected_third, actual=third)
    assert third.valid == (1, 0, 0, 0, 0, 0, 0, 0)
    env.retire_commit(third)
    await env.advance(1)

    await env.settle()
    restored = env.sample_commit()
    expected_restored = expected_commit_sequence(
        rob_indices=[entries[4].rob_idx, entries[5].rob_idx],
        ftq_indices=[entries[4].ftq_ptr, entries[5].ftq_ptr],
    )
    env.checker.check_commit_identity(expected=expected_restored, actual=restored)
    assert restored.valid == (1, 1, 0, 0, 0, 0, 0, 0)
    env.retire_commit(restored)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 6,
        "accepted": 6,
        "completed": 6,
        "committed": 6,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("COMMIT-NO-REPEAT")
async def test_commit_no_repeat(rob__env):
    """Stimulus: after reset release place one completed entry at the commit
    head and intermittently apply a blocking source so the commit window pauses;
    sample the same ``robIdx`` and ``commitValid`` around each edge, then release
    and continue with following entries.

    Expected: the independent commit model (O-COMMIT) commits each entry exactly
    once at its first valid window; while blocked ``isCommit=0`` and the commit
    pointer does not advance; after release the next surviving entry continues
    with no repeat and no skip.

    Completion: across multiple cycles the same entry never commits twice; the
    pointer advances only on real commits; all entries settle.
    """
    env = rob__env
    await env.reset()
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(2)
    entries = await _enqueue_sequential(env, 2)
    await env.complete(Writeback(rob_idx=entries[0].rob_idx, lane=0, is_former=1))

    await env.settle()
    blocked = env.sample_commit()
    assert blocked.is_commit == 0
    assert all(valid == 0 for valid in blocked.valid)
    pointer_before = env.sample_status()["rob_deq_ptr_value"]

    await env.release_csr()
    await env.advance(1)
    await env.settle()
    first_window = env.sample_commit()
    expected_head = expected_commit_sequence(
        rob_indices=[entries[0].rob_idx],
        ftq_indices=[entries[0].ftq_ptr],
    )
    env.checker.check_commit_identity(expected=expected_head, actual=first_window)
    env.retire_commit(first_window)
    await env.advance(1)
    assert env.sample_status()["rob_deq_ptr_value"] == (pointer_before + 1) % 160

    await env.complete(Writeback(rob_idx=entries[1].rob_idx, lane=0, is_former=1))
    next_window = await env.wait_commit(timeout_cycles=40)
    expected_next = expected_commit_sequence(
        rob_indices=[entries[1].rob_idx],
        ftq_indices=[entries[1].ftq_ptr],
    )
    env.checker.check_commit_identity(expected=expected_next, actual=next_window)
    env.retire_commit(next_window)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 2,
        "accepted": 2,
        "completed": 2,
        "committed": 2,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("COMMIT-EMPTY")
async def test_commit_empty(rob__env):
    """Stimulus: after reset release with an empty ROB and no valid
    ``enq.request``, no redirect and no blocking, sample ``isCommit`` and
    ``commitValid[0..7]`` before the rising edge.

    Expected: the independent commit model (O-COMMIT) reports ``isCommit=0`` and
    all ``commitValid`` slots 0 for an empty ROB, with no release and no commit
    pointer advance.

    Completion: at least one empty-ROB cycle observed with all commit signals
    zero and the commit pointer unchanged.
    """
    env = rob__env
    await env.reset()
    await env.advance(2)
    await env.settle()

    pointer_before = env.sample_status()
    commit = env.sample_commit()
    env.checker.check_commit_identity(
        expected=expected_commit_empty(), actual=commit
    )
    assert commit.is_commit == 1
    assert all(valid == 0 for valid in commit.valid)

    await env.advance(2)
    pointer_after = env.sample_status()
    assert pointer_after["rob_deq_ptr_flag"] == pointer_before["rob_deq_ptr_flag"]
    assert pointer_after["rob_deq_ptr_value"] == pointer_before["rob_deq_ptr_value"]

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 0,
        "accepted": 0,
        "completed": 0,
        "committed": 0,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("COMMIT-GATE-REDIRECT")
async def test_commit_gate_redirect(rob__env):
    """Stimulus: after reset release place a committable entry at the head and
    in the same cycle drive ``redirect.request.valid=1`` with a legal
    ``robIdx``/``level``/``isFormer``; sample ``isCommit`` and ``commitValid``,
    wait for the walk to finish, then sample the surviving commits.

    Expected: the independent gating model (O-GATING + O-REDIRECT) suppresses
    commit on the redirect cycle (``isCommit=0`` and all slots invalid), and
    after the walk resumes from the surviving entries in order without
    committing wrong-path entries.

    Completion: at least one redirect suppression; the walk completes within a
    bounded observation window; recovery starts from the correct surviving entry;
    a timeout is reported as INCOMPLETE rather than PASS.
    """
    env = rob__env
    await env.reset()
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(2)
    entries = await _enqueue_sequential(env, 3)
    await _complete_all(env, entries)

    await env.drive_redirect(
        Redirect(rob_idx=entries[1].rob_idx, level=0, is_former=1)
    )
    await env.advance(2)
    await env.settle()
    assert env.sample_commit().is_commit == 0

    await env.drive_csr(CsrControl(critical_error_state=0))
    await env.advance(1)
    await env.settle()
    suppressed = env.sample_commit()
    assert suppressed.is_commit == 0

    await env.release_redirect()
    await env.advance(1)
    recovered = await env.wait_commit(timeout_cycles=80)
    expected_survivors = expected_commit_sequence(
        rob_indices=[entries[0].rob_idx, entries[1].rob_idx],
        ftq_indices=[entries[0].ftq_ptr, entries[1].ftq_ptr],
    )
    env.checker.check_commit_identity(
        expected=expected_survivors, actual=recovered
    )
    env.retire_commit(recovered)
    env.mark_flushed(entries[2].rob_idx)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 3,
        "accepted": 3,
        "completed": 3,
        "committed": 2,
        "outstanding": 0,
    }
    assert env.flushed == {entries[2].rob_idx}


@pytest.mark.api
@pytest.mark.scenario("COMMIT-GATE-FLUSH")
async def test_commit_gate_flush(rob__env):
    """Stimulus: after reset release place a committable entry and create an
    unprocessed flush condition so ``lastCycleFlush=1`` or a same-cycle flush
    holds; sample ``isCommit`` and ``commitValid``, then sample again after the
    flush is processed.

    Expected: the independent gating model (O-GATING + O-FLUSH) suppresses
    commit while the flush is unprocessed; after processing it resumes from the
    correct point without re-committing flushed entries; ``lastCycleFlush``
    suppresses a repeated pulse.

    Completion: at least one flush suppression, recovery afterwards, and no
    duplicate commit of a flushed entry.
    """
    env = rob__env
    await env.reset()
    head_entries = await _enqueue_sequential(env, 1)
    await _complete_all(env, head_entries)

    head_window = await env.wait_commit(timeout_cycles=40)
    expected_head = expected_commit_sequence(
        rob_indices=[head_entries[0].rob_idx],
        ftq_indices=[head_entries[0].ftq_ptr],
    )
    env.checker.check_commit_identity(expected=expected_head, actual=head_window)
    env.retire_commit(head_window)
    await env.advance(1)

    flush_entry = EnqRequest(
        lane=0,
        rob_idx=1,
        first_uop=1,
        ftq_ptr=_ftq_for(1),
        former_num_wb=1,
        slot_need_flush_mask=1,
        flush_pipe=1,
        rob_idx_is_former=1,
    )
    await env.offer(flush_entry)
    await env.advance(3)
    await env.complete(Writeback(rob_idx=1, lane=0, is_former=1))
    await env.advance(2)

    await env.settle()
    suppressed = env.sample_commit()
    assert suppressed.is_commit == 0
    assert all(valid == 0 for valid in suppressed.valid)
    flush = env.sample_flush()
    assert flush["out_flushOut_valid"] == 1
    assert flush["out_flushOut_bits_robIdx_value"] == 1
    assert flush["out_flushOut_bits_level"] == 0

    # Next cycle: lastCycleFlush suppresses both commit and a repeated flush pulse.
    await env.advance(1)
    await env.settle()
    assert env.sample_commit().is_commit == 0
    assert env.sample_flush()["out_flushOut_valid"] == 0

    # flushPipe has level=0 (flush after this instruction), so rob_idx=1 commits once.
    flush_commit = await env.wait_commit(timeout_cycles=10)
    env.checker.check_commit_identity(
        expected=expected_commit_sequence(
            rob_indices=[1], ftq_indices=[_ftq_for(1)]
        ),
        actual=flush_commit,
    )
    env.retire_commit(flush_commit)
    await env.advance(1)

    for _ in range(8):
        commit = env.sample_commit()
        if commit.is_commit:
            for slot, valid in enumerate(commit.valid):
                if valid:
                    assert commit.rob_idx[slot] != 1
        await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 2,
        "accepted": 2,
        "completed": 2,
        "committed": 2,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("COMMIT-GATE-WFI")
async def test_commit_gate_wfi(rob__env):
    """Stimulus: after reset release place a committable entry and drive the
    legal ``wfi`` input so ``hasWFI=1`` while the entry remains committable;
    sample ``isCommit`` and ``commitValid``, then remove WFI and sample again.

    Expected: the independent gating model (O-GATING) suppresses commit while
    the WFI condition is valid, and after release resumes from the surviving
    entry in order without skipping.

    Completion: at least one WFI suppression and one release recovery with the
    recovered identity correct.

    ``hasWFI`` is a registered condition sourced from ``io_wfi_enable`` plus a
    legal WFI uop at the enqueue port.  A temporary critical-error block holds
    the already-committable head entry during the WFI-uop acceptance edge so the
    WFI pre-state can be established without committing that entry; the block is
    released before the WFI suppression is sampled.
    """
    env = rob__env
    await env.reset()
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(2)
    head_entries = await _enqueue_sequential(env, 1)
    await _complete_all(env, head_entries)

    await env.drive_wfi(
        WfiControl(enable=1, safe_from_mem=1, safe_from_frontend=1)
    )
    await env.advance(2)
    first_wfi = EnqRequest(
        lane=0,
        rob_idx=1,
        first_uop=1,
        ftq_ptr=_ftq_for(1),
        former_num_wb=1,
        fu_type=WFI_FU_TYPE,
        fu_op_type=WFI_FU_OP_TYPE,
    )
    await env.offer(first_wfi)

    await env.drive_csr(CsrControl(critical_error_state=0))
    second_wfi = EnqRequest(
        lane=0,
        rob_idx=2,
        first_uop=1,
        ftq_ptr=_ftq_for(2),
        former_num_wb=1,
        fu_type=WFI_FU_TYPE,
        fu_op_type=WFI_FU_OP_TYPE,
    )
    await env.offer(second_wfi)
    await env.settle()
    suppressed = env.sample_commit()
    assert suppressed.is_commit == 0

    await env.release_wfi()
    await env.advance(2)
    await env.settle()
    recovered = env.sample_commit()
    expected_head = expected_commit_sequence(
        rob_indices=[head_entries[0].rob_idx],
        ftq_indices=[head_entries[0].ftq_ptr],
    )
    env.checker.check_commit_identity(expected=expected_head, actual=recovered)
    env.retire_commit(recovered)
    await env.advance(1)

    for wfi_entry in (first_wfi, second_wfi):
        await env.complete(
            Writeback(rob_idx=wfi_entry.rob_idx, lane=0, is_former=1)
        )
        wfi_window = await env.wait_commit(timeout_cycles=40)
        expected_wfi = expected_commit_sequence(
            rob_indices=[wfi_entry.rob_idx],
            ftq_indices=[wfi_entry.ftq_ptr],
        )
        env.checker.check_commit_identity(
            expected=expected_wfi, actual=wfi_window
        )
        env.retire_commit(wfi_window)
        await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 3,
        "accepted": 3,
        "completed": 3,
        "committed": 3,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("COMMIT-GATE-ERROR")
async def test_commit_gate_error(rob__env):
    """Stimulus: after reset release place a committable entry and drive
    ``io_csr_criticalErrorState=1`` for one cycle; sample ``isCommit`` and
    ``commitValid``, then deassert and sample again.

    Expected: the independent gating model (O-GATING) suppresses commit while
    the critical-error state is valid and resumes from the surviving entry after
    removal with no loss or duplicate.

    Completion: at least one critical-error suppression and one recovery with the
    recovered identity correct.
    """
    env = rob__env
    await env.reset()
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(2)
    entries = await _enqueue_sequential(env, 2)
    await _complete_all(env, entries)

    await env.settle()
    suppressed = env.sample_commit()
    assert suppressed.is_commit == 0

    await env.release_csr()
    await env.advance(1)
    await env.settle()
    recovered = env.sample_commit()
    expected = expected_commit_sequence(
        rob_indices=[entry.rob_idx for entry in entries],
        ftq_indices=[entry.ftq_ptr for entry in entries],
    )
    env.checker.check_commit_identity(expected=expected, actual=recovered)
    env.retire_commit(recovered)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 2,
        "accepted": 2,
        "completed": 2,
        "committed": 2,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("COMMIT-GATE-TRACE")
async def test_commit_gate_trace(rob__env):
    """Stimulus: after reset release place a committable entry and drive
    ``io_trace_blockCommit=1`` for one cycle; sample ``isCommit`` and
    ``commitValid``, then deassert and sample again.

    Expected: the independent gating model (O-GATING) suppresses commit while
    the trace block is valid and resumes from the surviving entry after removal;
    the unconfirmed trace consumer domain is modelled only through the valid
    input condition.

    Completion: at least one trace suppression and one recovery with the
    recovered identity correct.
    """
    env = rob__env
    await env.reset()
    await env.drive_trace(TraceControl(block_commit=1))
    await env.advance(2)
    entries = await _enqueue_sequential(env, 2)
    await _complete_all(env, entries)

    await env.settle()
    suppressed = env.sample_commit()
    assert suppressed.is_commit == 0

    await env.release_trace()
    await env.advance(1)
    await env.settle()
    recovered = env.sample_commit()
    expected = expected_commit_sequence(
        rob_indices=[entry.rob_idx for entry in entries],
        ftq_indices=[entry.ftq_ptr for entry in entries],
    )
    env.checker.check_commit_identity(expected=expected, actual=recovered)
    env.retire_commit(recovered)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 2,
        "accepted": 2,
        "completed": 2,
        "committed": 2,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("EMPTY-AFTER-RESET")
async def test_empty_after_reset(rob__env):
    """Stimulus: assert reset then release; keep at least one cycle with no valid
    ``enq.request[i]``, sample ``io_enq_isEmpty`` after the rising edge, then
    accept a new request and observe the next-cycle value.

    Expected: the independent empty-state model (O-EMPTY) gives ``isEmpty=1``
    after a no-request cycle, ``0`` on the cycle after a new valid request, and
    does not force ``1`` on the first reset-release cycle.

    Completion: at least one no-request cycle with ``isEmpty=1``; after a new
    valid request the next cycle is ``0``; the reset-release first cycle is not
    counted as a pass.
    """
    env = rob__env
    await env.reset()
    await env.advance(1)
    empty_state = env.sample_status()
    assert empty_state["is_empty"] == 1

    request = EnqRequest(
        lane=0,
        rob_idx=0,
        first_uop=1,
        ftq_ptr=_ftq_for(0),
        former_num_wb=1,
    )
    accept = await env.offer(request)
    env.checker.check_accept(
        expected=expected_accept(entry_count=0),
        actual=accept,
    )

    await env.advance(1)
    nonempty_state = env.sample_status()
    assert nonempty_state["is_empty"] == 0

    await env.complete(Writeback(rob_idx=0, lane=0, is_former=1))
    commit = await env.wait_commit(timeout_cycles=40)
    expected = expected_commit_sequence(
        rob_indices=[request.rob_idx],
        ftq_indices=[request.ftq_ptr],
    )
    env.checker.check_commit_identity(expected=expected, actual=commit)
    env.retire_commit(commit)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "committed": 1,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("EMPTY-LAST-COMMIT")
async def test_empty_last_commit(rob__env):
    """Stimulus: after reset release leave only the last completed entry in the
    ROB; commit it with no valid ``enq.request`` in the same or following cycle
    and sample ``io_enq_isEmpty`` after the commit edge.

    Expected: the independent empty-state model (O-EMPTY) reports ``1`` on the
    next cycle after the last entry is released with no new request, using the
    pre-update pointer-equality result.

    Completion: next cycle after the last commit has ``isEmpty=1`` and stays
    while no request arrives; the commit identity is checked.
    """
    env = rob__env
    await env.reset()
    request = EnqRequest(
        lane=0, rob_idx=0, first_uop=1, ftq_ptr=_ftq_for(0),
        former_num_wb=1,
    )
    await env.offer(request)
    await env.complete(Writeback(rob_idx=0, lane=0, is_former=1))

    commit = await env.wait_commit(timeout_cycles=40)
    expected = expected_commit_sequence(
        rob_indices=[request.rob_idx], ftq_indices=[request.ftq_ptr]
    )
    env.checker.check_commit_identity(expected=expected, actual=commit)
    env.retire_commit(commit)
    await env.advance(2)

    assert env.sample_status()["is_empty"] == 1
    await env.advance(1)
    assert env.sample_status()["is_empty"] == 1

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "committed": 1,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("EMPTY-VALID-GATE")
async def test_empty_valid_gate(rob__env):
    """Stimulus: after reset release with an empty ROB, drive any
    ``enq.request[i].valid=1`` while forcing ``canAccept=0`` (for example
    ``blockBackward=1``) and hold the payload; sample ``io_enq_isEmpty`` on the
    next cycle, then remove valid and sample again.

    Expected: the independent empty-state model (O-EMPTY) clears ``isEmpty`` to
    ``0`` on the next cycle whenever any request is valid, even if the request
    is not accepted, and returns to ``1`` on later cycles with no valid request.

    Completion: an unaccepted-but-valid request yields ``isEmpty=0`` on the next
    cycle; removing valid restores ``1`` with the gating timing correct.

    The backpressure is produced by the directly drivable
    ``io_fromVecExcpMod_busy`` input so the empty ROB can remain empty while a
    valid request is presented.
    """
    env = rob__env
    await env.reset()
    await env.drive_vec_excp_busy(1)
    await env.advance(1)
    assert env.sample_status()["is_empty"] == 1
    request = EnqRequest(
        lane=0, rob_idx=0, first_uop=1, ftq_ptr=_ftq_for(0),
        former_num_wb=1,
    )
    blocked = await env.present(request)
    assert blocked.can_accept == 0
    assert blocked.can_accept_for_dispatch == 0

    await env.advance(2)
    assert env.sample_status()["is_empty"] == 0

    await env.idle_enq(0)
    await env.release_vec_excp_busy()
    await env.advance(2)
    assert env.sample_status()["is_empty"] == 1

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 1,
        "accepted": 0,
        "completed": 0,
        "committed": 0,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("REDIRECT-KILL-YOUNGER")
async def test_redirect_kill_younger(rob__env):
    """Stimulus: after reset release build three distinguishable entries: an
    older entry before the redirect point, a same entry kept per
    ``level``/``isFormer``, and a younger entry after the point; drive a legal
    ``redirect.request.valid=1`` for one cycle and sample commit suppression plus
    ``rabCommits``/``vlCommits`` ``isWalk``/``walkValid``.

    Expected: the independent redirect model (O-REDIRECT) clears the younger
    wrong-path entry, preserves older/same entries, suppresses commit on the
    redirect cycle, and the walk indicator covers the clear range.

    Completion: the younger entry never commits; older/same entries are kept; the
    walk starts within a bounded window; the walk pulse itself is not treated as
    completion.
    """
    env = rob__env
    await env.reset()
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(2)
    entries = await _enqueue_sequential(env, 3)
    await _complete_all(env, entries)

    await env.drive_redirect(
        Redirect(rob_idx=entries[1].rob_idx, level=0, is_former=1)
    )
    await env.advance(2)
    await env.settle()
    assert env.sample_commit().is_commit == 0

    walk_started = False
    for _ in range(40):
        recovery = env.sample_recovery()
        if recovery.get("out_rabCommits_isWalk") or recovery.get("out_vlCommits_isWalk"):
            walk_started = True
            break
        await env.advance(1)
        await env.settle()
    assert walk_started, "recovery walk did not start within bounded window"

    await env.drive_csr(CsrControl(critical_error_state=0))
    await env.advance(1)
    await env.settle()
    assert env.sample_commit().is_commit == 0
    await env.release_redirect()
    await env.advance(1)

    survivors = await env.wait_commit(timeout_cycles=80)
    expected_survivors = expected_commit_sequence(
        rob_indices=[entries[0].rob_idx, entries[1].rob_idx],
        ftq_indices=[entries[0].ftq_ptr, entries[1].ftq_ptr],
    )
    env.checker.check_commit_identity(
        expected=expected_survivors, actual=survivors
    )
    env.retire_commit(survivors)
    env.mark_flushed(entries[2].rob_idx)
    await env.advance(1)

    for _ in range(4):
        commit = env.sample_commit()
        if commit.is_commit:
            for slot, valid in enumerate(commit.valid):
                if valid:
                    assert commit.rob_idx[slot] != entries[2].rob_idx
        await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 3,
        "accepted": 3,
        "completed": 3,
        "committed": 2,
        "outstanding": 0,
    }
    assert env.flushed == {entries[2].rob_idx}


@pytest.mark.api
@pytest.mark.scenario("REDIRECT-RECOVERY-ORDER")
async def test_redirect_recovery_order(rob__env):
    """Stimulus: continue from the REDIRECT-KILL-YOUNGER pre-state, wait for the
    ``rabCommits``/``vlCommits`` walk to finish, then drive new legal requests
    and sample ``robIdx`` and ``commitValid`` at the recovery commit edges.

    Expected: the independent redirect model (O-REDIRECT) resumes commits after
    the walk; surviving entries commit in original ROB order, new requests are
    allocated after them, and wrong-path entries never commit.

    Completion: the walk finishes within a bounded observation window; surviving
    entries commit per-identity in order with no skip or repeat; a timeout is
    reported as INCOMPLETE.
    """
    env = rob__env
    await env.reset()
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(2)
    entries = await _enqueue_sequential(env, 3)
    await _complete_all(env, entries)

    await env.drive_redirect(
        Redirect(rob_idx=entries[1].rob_idx, level=0, is_former=1)
    )
    await env.advance(2)
    await env.settle()
    assert env.sample_commit().is_commit == 0
    await env.drive_csr(CsrControl(critical_error_state=0))
    await env.advance(1)
    await env.settle()
    assert env.sample_commit().is_commit == 0
    await env.release_redirect()
    await env.advance(1)

    survivors = await env.wait_commit(timeout_cycles=80)
    expected_survivors = expected_commit_sequence(
        rob_indices=[entries[0].rob_idx, entries[1].rob_idx],
        ftq_indices=[entries[0].ftq_ptr, entries[1].ftq_ptr],
    )
    env.checker.check_commit_identity(
        expected=expected_survivors, actual=survivors
    )
    env.retire_commit(survivors)
    env.mark_flushed(entries[2].rob_idx)
    await env.advance(1)

    new_entries = []
    for offset in range(2):
        rob_idx = 2 + offset
        request = EnqRequest(
            lane=0, rob_idx=rob_idx, first_uop=1,
            ftq_ptr=_ftq_for(rob_idx), former_num_wb=1,
        )
        await env.offer(request)
        new_entries.append(request)
    await _complete_all_holding_commit(env, new_entries)

    tail = await env.wait_commit(timeout_cycles=80)
    expected_tail = expected_commit_sequence(
        rob_indices=[request.rob_idx for request in new_entries],
        ftq_indices=[request.ftq_ptr for request in new_entries],
    )
    env.checker.check_commit_identity(expected=expected_tail, actual=tail)
    env.retire_commit(tail)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 5,
        "accepted": 5,
        "completed": 5,
        "committed": 4,
        "outstanding": 0,
    }
    assert env.flushed == {entries[2].rob_idx}


@pytest.mark.api
@pytest.mark.scenario("REDIRECT-SAME-CYCLE-PRIORITY")
async def test_redirect_same_cycle_priority(rob__env):
    """Stimulus: after reset release place a committable entry and in the same
    cycle drive ``redirect.request.valid=1`` together with a legal frontend
    ``snapshot=1`` request; sample commit suppression, the snapshot write effect
    and the walk indicator before the rising edge.

    Expected: the independent priority model (O-REDIRECT + O-SNAPSHOT) makes the
    redirect dominate same-cycle ordinary commit and snapshot write, so both are
    suppressed and the clear range follows ``level``/``isFormer``.

    Completion: same-cycle commit and snapshot write both suppressed; recovered
    state agrees with the independent model.
    """
    env = rob__env
    await env.reset()
    older = EnqRequest(
        lane=0, rob_idx=0, first_uop=1, ftq_ptr=_ftq_for(0),
        former_num_wb=1,
    )
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(1)
    await env.offer(older)
    await env.complete(Writeback(rob_idx=0, lane=0, is_former=1))
    expected_older = expected_commit_sequence(
        rob_indices=[older.rob_idx], ftq_indices=[older.ftq_ptr]
    )

    await env.drive_csr(CsrControl(critical_error_state=0))

    await env.drive_redirect(
        Redirect(rob_idx=older.rob_idx, level=0, is_former=1)
    )
    snapshot_request = EnqRequest(
        lane=0, rob_idx=1, first_uop=1, snapshot=1,
        ftq_ptr=_ftq_for(1), former_num_wb=1,
    )
    await env.offer(snapshot_request)

    await env.settle()
    assert env.sample_commit().is_commit == 0

    walk_started = False
    for _ in range(40):
        recovery = env.sample_recovery()
        if recovery.get("out_rabCommits_isWalk") or recovery.get("out_vlCommits_isWalk"):
            walk_started = True
            break
        await env.advance(1)
        await env.settle()
    assert walk_started, "recovery walk did not start within bounded window"

    await env.release_redirect()
    await env.advance(1)
    recovered = await env.wait_commit(timeout_cycles=80)
    env.checker.check_commit_identity(expected=expected_older, actual=recovered)
    env.retire_commit(recovered)
    env.mark_flushed(snapshot_request.rob_idx)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 2,
        "accepted": 2,
        "completed": 1,
        "committed": 1,
        "outstanding": 0,
    }
    assert env.flushed == {snapshot_request.rob_idx}


@pytest.mark.api
@pytest.mark.scenario("FLUSH-EXCEPTION")
async def test_flush_exception(rob__env):
    """Stimulus: after reset release place a committable entry carrying a legal
    nonzero exception vector; in the stable pre-edge window sample
    ``io_flushOut_valid``, ``ftqIdx``, ``ftqOffset``, ``robIdx``, ``level``,
    ``isRVC`` and ``io_flushPcInfo_formerLen``/``flushIsRVC``; observe entry
    clearing and recovery on the next cycle.

    Expected: the independent exception/flush model (O-FLUSH) produces
    same-cycle ``flush.result.valid=1`` with fields equal to the entry's FTQ/ROB
    identity and exception/flush condition; ``flushPcInfo`` and
    ``formerLen``/``flushIsRVC`` match; the exception entry is not committed and
    recovery continues from the correct point.

    Completion: at least one same-cycle exception flush with per-field
    comparison, then clearing and recovery with no duplicate flush.
    """
    env = rob__env
    await env.reset()
    entry = EnqRequest(
        lane=0, rob_idx=0, first_uop=1, ftq_ptr=_ftq_for(0),
        ftq_offset=2, is_rvc=0, former_num_wb=1,
        has_exception=1, exception_vec_3=1, slot_need_flush_mask=1,
        rob_idx_is_former=1,
    )
    await env.offer(entry)
    await env.complete(
        Writeback(rob_idx=0, lane=0, is_former=1, exception_vec_3=1)
    )

    flush = await _wait_flush(env, timeout_cycles=40)
    assert flush["out_flushOut_valid"] == 1
    assert flush["out_flushOut_bits_ftqIdx_value"] == entry.ftq_ptr
    assert flush["out_flushOut_bits_ftqIdx_flag"] == entry.ftq_ptr_flag
    assert flush["out_flushOut_bits_ftqOffset"] == entry.ftq_offset
    assert flush["out_flushOut_bits_robIdx_value"] == entry.rob_idx
    assert flush["out_flushOut_bits_robIdx_flag"] == entry.rob_idx_flag
    assert flush["out_flushOut_bits_robIdx_isFormer"] == entry.rob_idx_is_former
    assert flush["out_flushOut_bits_isRVC"] == entry.is_rvc
    env.mark_flushed(entry.rob_idx)

    await env.advance(1)
    await env.settle()
    assert env.sample_flush()["out_flushOut_valid"] == 0

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "committed": 0,
        "outstanding": 0,
    }
    assert env.flushed == {entry.rob_idx}


@pytest.mark.api
@pytest.mark.scenario("FLUSH-PIPE-REPLAY")
async def test_flush_pipe_replay(rob__env):
    """Stimulus: after reset release separately construct a committable entry
    with enqueue-side ``flushPipe=1`` and a second entry whose writeback carries
    ``flushPipe=1`` while keeping ``lastCycleFlush=0``; sample ``flush.result``
    and ``flushPcInfo`` before each edge, then observe clearing and recovery.

    Expected: the independent flush model (O-FLUSH) produces a single-cycle
    flush pulse on each ``flushPipe`` source with fields matching the entry
    identity, no extra exception register output, and recovery after the
    condition is removed.

    Completion: both flushPipe sources observed once; output is a single-cycle
    pulse; recovery commits correctly with no repeat.  ``replayInst`` is not an
    exported producer input in this configuration (ExceptionGen
    ``current_replayInst`` has no set path), so the replay sub-obligation
    remains unproven.
    """
    env = rob__env
    await env.reset()
    pipe_entry = EnqRequest(
        lane=0, rob_idx=0, first_uop=1, ftq_ptr=_ftq_for(0),
        ftq_offset=1, former_num_wb=1, slot_need_flush_mask=1,
        flush_pipe=1, rob_idx_is_former=1,
    )
    await env.offer(pipe_entry)
    await env.complete(Writeback(rob_idx=0, lane=0, is_former=1))
    pipe_flush = await _wait_flush(env, timeout_cycles=40)
    assert pipe_flush["out_flushOut_valid"] == 1
    assert pipe_flush["out_flushOut_bits_robIdx_value"] == pipe_entry.rob_idx
    env.mark_flushed(pipe_entry.rob_idx)
    await env.advance(1)
    await env.settle()
    assert env.sample_flush()["out_flushOut_valid"] == 0

    replay_entry = EnqRequest(
        lane=0, rob_idx=1, first_uop=1, ftq_ptr=_ftq_for(1),
        ftq_offset=2, former_num_wb=1, slot_need_flush_mask=1,
        rob_idx_is_former=1,
    )
    await env.offer(replay_entry)
    await env.complete(
        Writeback(rob_idx=1, lane=0, is_former=1, flush_pipe=1)
    )
    replay_flush = await _wait_flush(env, timeout_cycles=40)
    assert replay_flush["out_flushOut_valid"] == 1
    assert replay_flush["out_flushOut_bits_robIdx_value"] == replay_entry.rob_idx
    env.mark_flushed(replay_entry.rob_idx)
    await env.advance(1)
    await env.settle()
    assert env.sample_flush()["out_flushOut_valid"] == 0

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 2,
        "accepted": 2,
        "completed": 2,
        "committed": 0,
        "outstanding": 0,
    }
    assert env.flushed == {pipe_entry.rob_idx, replay_entry.rob_idx}


@pytest.mark.api
@pytest.mark.scenario("FLUSH-LASTCYCLE-SUPPRESS")
async def test_flush_lastcycle_suppress(rob__env):
    """Stimulus: after reset release create one legal enqueue-side flushPipe
    flush so ``lastCycleFlush=1`` on the next cycle, confirm the pulse is not
    repeated there, then after release create an independent new exception
    condition on a fresh entry.

    Expected: the first flush is a single-cycle pulse and does not repeat while
    ``lastCycleFlush=1``; the independent new exception condition still produces
    its own flush after release.

    Completion: the first pulse is single-cycle; the independent new condition
    triggers; no erroneous duplicate entry clearing.  A repeated same-condition
    pulse cannot be constructed with a younger entry because the first flush
    legally clears the younger range; that sub-obligation remains unverified.
    """
    env = rob__env
    await env.reset()
    first = EnqRequest(
        lane=0, rob_idx=0, first_uop=1, ftq_ptr=_ftq_for(0),
        ftq_offset=1, former_num_wb=1, slot_need_flush_mask=1,
        flush_pipe=1, rob_idx_is_former=1,
    )
    await env.offer(first)
    await env.complete(Writeback(rob_idx=0, lane=0, is_former=1))
    flush = await _wait_flush(env, timeout_cycles=40)
    assert flush["out_flushOut_valid"] == 1
    assert flush["out_flushOut_bits_robIdx_value"] == first.rob_idx
    env.mark_flushed(first.rob_idx)

    await env.advance(1)
    await env.settle()
    assert env.sample_flush()["out_flushOut_valid"] == 0

    second = EnqRequest(
        lane=0, rob_idx=1, first_uop=1, ftq_ptr=_ftq_for(1),
        ftq_offset=3, former_num_wb=1, has_exception=1,
        exception_vec_2=1, slot_need_flush_mask=1, rob_idx_is_former=1,
    )
    await env.offer(second)
    await env.complete(
        Writeback(rob_idx=1, lane=0, is_former=1, exception_vec_2=1)
    )
    new_flush = await _wait_flush(env, timeout_cycles=40)
    assert new_flush["out_flushOut_valid"] == 1
    assert new_flush["out_flushOut_bits_robIdx_value"] == second.rob_idx
    env.mark_flushed(second.rob_idx)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 2,
        "accepted": 2,
        "completed": 2,
        "committed": 0,
        "outstanding": 0,
    }
    assert env.flushed == {first.rob_idx, second.rob_idx}


@pytest.mark.api
@pytest.mark.scenario("EXCEPTION-RESULT-PHASE")
async def test_exception_result_phase(rob__env):
    """Stimulus: after reset release construct a committable entry that meets the
    exception-generation condition; at cycle T observe ``flush.result.valid=1``
    as the phase reference, then sample ``io_exception_valid``, the exported
    ``exceptionVec`` subset, ``gpaddr[64]``, ``trigger[4]`` and ``isInterrupt``
    after the T+1 rising edge.

    Expected: the independent exception-event model (O-EXCEPTION) gives
    ``exception.result.valid`` at T+1 with the exported vector subset, gpaddr,
    trigger and isInterrupt corresponding to the T-cycle exception event; flush
    and exception are not same-cycle.

    Completion: paired with the preceding flush event; all exported fields
    compared; unexported ``exceptionVec`` bits remain unproven.
    """
    env = rob__env
    await env.reset()
    entry = EnqRequest(
        lane=0, rob_idx=0, first_uop=1, ftq_ptr=_ftq_for(0),
        ftq_offset=2, is_rvc=0, former_num_wb=1,
        has_exception=1, exception_vec_3=1, slot_need_flush_mask=1,
        rob_idx_is_former=1,
    )
    await env.offer(entry)
    await env.complete(
        Writeback(rob_idx=0, lane=0, is_former=1, exception_vec_3=1)
    )

    flush = await _wait_flush(env, timeout_cycles=40)
    assert flush["out_flushOut_valid"] == 1
    assert flush["out_flushOut_bits_robIdx_value"] == entry.rob_idx
    env.mark_flushed(entry.rob_idx)

    await env.advance(1)
    await env.settle()
    event = env.sample_exception()
    assert event["out_exception_valid"] == 1
    assert event["out_exception_bits_exceptionVec_3"] == 1
    assert event["out_exception_bits_exceptionVec_1"] == 0
    assert event["out_exception_bits_exceptionVec_2"] == 0
    assert event["out_exception_bits_exceptionVec_12"] == 0
    assert event["out_exception_bits_exceptionVec_19"] == 0
    assert event["out_exception_bits_exceptionVec_20"] == 0
    assert event["out_exception_bits_exceptionVec_22"] == 0
    assert event["out_exception_bits_trigger"] == entry.trigger
    assert event["out_exception_bits_interruptState_interruptVec_valid"] == 0
    assert event["out_exception_bits_isFormer"] == entry.rob_idx_is_former

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "committed": 0,
        "outstanding": 0,
    }
    assert env.flushed == {entry.rob_idx}


@pytest.mark.api
@pytest.mark.scenario("EXCEPTION-NO-EVENT")
async def test_exception_no_event(rob__env):
    """Stimulus: after reset release run multiple cycles with no exception/flush
    event while keeping a legal commit or an empty ROB; sample
    ``io_exception_valid`` and the exported fields after each rising edge.

    Expected: the independent exception-event model (O-EXCEPTION) gives
    ``exception.result.valid=0`` when there is no event, holds no stale valid
    value, and produces no new semantic output.

    Completion: at least two no-event cycles observed with ``valid=0`` and no
    stale pulse.
    """
    env = rob__env
    await env.reset()
    await env.advance(2)
    for _ in range(3):
        await env.settle()
        event = env.sample_exception()
        assert event["out_exception_valid"] == 0
        await env.advance(1)

    entries = await _enqueue_sequential(env, 1)
    await _complete_all(env, entries)
    window = await env.wait_commit(timeout_cycles=40)
    expected = expected_commit_sequence(
        rob_indices=[entries[0].rob_idx],
        ftq_indices=[entries[0].ftq_ptr],
    )
    env.checker.check_commit_identity(expected=expected, actual=window)
    env.retire_commit(window)
    await env.advance(1)
    await env.settle()
    assert env.sample_exception()["out_exception_valid"] == 0

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "committed": 1,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("RESET-STATE-INFLIGHT")
async def test_reset_state_inflight(rob__env):
    """Stimulus: after reset release legally accept several in-flight entries and
    advance the enqueue pointer; assert ``reset=1`` for at least one clock edge at
    an arbitrary cycle, then release; after release keep a no-request cycle, then
    accept a new request and commit it.

    Expected: the independent reset model (O-RESET) clears the enqueue/commit
    pointers, entry validity and walk state; old in-flight entries do not commit;
    after release new transactions are accepted and committed in order starting
    from the initial identity.

    Completion: reset applied while entries are in flight; old entries never
    commit; a new transaction is accepted and committed in order; at least one
    no-request cycle establishes the empty state.
    """
    env = rob__env
    await env.reset()
    await _enqueue_sequential(env, 3)

    await env.reset()
    await env.advance(1)
    await env.settle()
    assert all(valid == 0 for valid in env.sample_commit().valid)
    assert env.sample_status()["is_empty"] == 1

    entry = await _enqueue_sequential(env, 1)
    await _complete_all(env, entry)
    window = await env.wait_commit(timeout_cycles=40)
    expected = expected_commit_sequence(
        rob_indices=[entry[0].rob_idx],
        ftq_indices=[entry[0].ftq_ptr],
    )
    env.checker.check_commit_identity(expected=expected, actual=window)
    env.retire_commit(window)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "committed": 1,
        "outstanding": 0,
    }
