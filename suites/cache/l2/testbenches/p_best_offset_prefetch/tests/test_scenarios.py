"""Phase-checked scenarios on the registered native PBestOffsetPrefetch."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.p_best_offset_prefetch.checker import BankHitChecker, HistoryRrtChecker, StudentWindowChecker, TeacherPhaseChecker
from suites.cache.l2.testbenches.p_best_offset_prefetch.model import (
    StudentSlot, decode_student_confidence, student_phase_update, student_rank, translated_request,
)
from suites.cache.l2.testbenches.p_best_offset_prefetch.transactions import BoreReturn, Control, DftAccess, RequestExpectation, Train, TrainOffer


RRT_ROWS = 256
TRAIN_BUDGET = RRT_ROWS + 4
# One candidate visit per accepted TRAIN, up to 50 rounds, plus one round
# for phase setup. This is a test history budget, not a hardware deadline.
TRAIN_HISTORY_BUDGET = 37 * 51
FULL_STUDENT_MASK = (1 << 64) - 1
SEND = Control(enable=True, delay=1, feedback=1)
SILENT = replace(SEND, enable=False)
RRT = "rrTable.rrTable"
STUDENT = "student.filterTable"


def _observe_requests(p_best_offset_prefetch_env):
    p_best_offset_prefetch_env.observe(
        offset="issueOffset", student="student.io_selectedEnable",
        disabled="scoreTable.io_prefetchDisable", confidence="issueGate_conf",
        candidate="s1_req_valid", stored="reqSkidBuffer.maybe_full",
        enq_ready="reqSkidBuffer.io_enq_ready",
        candidate_tag="s1_req_tag", candidate_set="s1_req_set",
        candidate_need_t="s1_req_needT", candidate_source="s1_req_source",
        teacher_offset="scoreTable.io_prefetchOffset",
        student_offset="student.io_selectedOffset",
    )


def _observe_sweep(p_best_offset_prefetch_env, *, students=False):
    p_best_offset_prefetch_env.observe(
        sweep=f"{RRT}._resetState", row=f"{RRT}._resetSet",
        ram_en=f"{RRT}.array.RW0_en", ram_write=f"{RRT}.array.RW0_wmode",
        ram_row=f"{RRT}.array.RW0_addr", ram_data=f"{RRT}.array.RW0_wdata",
    )
    if students:
        p_best_offset_prefetch_env.observe(**{
            f"student_write_{bank}": f"{STUDENT}.table_{bank}.array.RW0_wmode"
            for bank in range(8)
        })


async def _idle(p_best_offset_prefetch_env, count, **drive):
    samples = []
    for _ in range(count):
        sample = await p_best_offset_prefetch_env.step(**drive)
        assert not sample.before.edge.train_valid
        assert not sample.before.edge.req_valid and not sample.after.edge.req_valid
        samples.append(sample)
    return samples


def _offset(snapshot):
    bits = snapshot.probes["offset"]
    return bits - 128 if bits >= 64 else bits


def _qualified(snapshot, displacement):
    probes = snapshot.probes
    return (_offset(snapshot) == displacement and probes["confidence"] < 14
            and (probes["student"] or not probes["disabled"]))


async def _learn_displacement(p_best_offset_prefetch_env, displacement):
    """Use actual TRAIN to populate a predecessor and repeatedly query its neighbor."""
    released = await p_best_offset_prefetch_env.reset()
    await _idle(p_best_offset_prefetch_env, RRT_ROWS, control=SILENT, req_ready=True)
    anchor = Train(0x12345, 0x220, False, 0x11)
    predecessor = replace(anchor, set=anchor.set - displacement)
    seed = await p_best_offset_prefetch_env.accept(TrainOffer("predecessor", predecessor, None), within=TRAIN_BUDGET)
    assert seed.before.edge.train_fire and seed.before.train == predecessor
    await _idle(p_best_offset_prefetch_env, 4)

    for index in range(TRAIN_HISTORY_BUDGET):
        cycle = await p_best_offset_prefetch_env.accept(TrainOffer(f"learn-{index}", anchor, None), within=TRAIN_BUDGET)
        assert cycle.before.edge.train_fire and cycle.before.train == anchor
        tail = await _idle(p_best_offset_prefetch_env, 4)
        if _qualified(tail[-1].after, displacement):
            assert not tail[-1].after.probes["candidate"]
            assert not tail[-1].after.probes["stored"]
            await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
            return released.edge.epoch
    pytest.fail(f"signed displacement {displacement:+} never qualified in the bounded TRAIN history")


async def _probe_train(p_best_offset_prefetch_env, uid, train, displacement, *, visible=True, budget=12):
    payload = translated_request(train, displacement, vaddr=0, pf_source=9, cdp_pf_depth=0)
    response = RequestExpectation(payload, budget) if visible and payload is not None else None
    hit = await p_best_offset_prefetch_env.accept(TrainOffer(uid, train, response), within=TRAIN_BUDGET)
    assert hit.before.train == train and hit.before.edge.train_fire
    assert _qualified(hit.before, displacement), f"{uid}: unqualified pre-edge {hit.before.probes}"
    return hit, payload


def _retired(p_best_offset_prefetch_env, epoch, uid, train_edge, transfer):
    progress = p_best_offset_prefetch_env.train_progress((epoch, uid))
    assert progress.accepted == train_edge
    assert progress.issued is not None and progress.issued.cycle <= train_edge.cycle
    assert progress.retired == transfer and transfer.req_fire
    assert not progress.cancelled
    return progress


@pytest.mark.scenario("S-GEN-PAGE")
async def test_generation_at_page_boundary(p_best_offset_prefetch_env):
    _observe_requests(p_best_offset_prefetch_env)
    for displacement, same_page, cross_page, wrap in ((2, 61, 62, 1022), (-2, 2, 1, 1)):
        epoch = await _learn_displacement(p_best_offset_prefetch_env, displacement)
        await p_best_offset_prefetch_env.step(control=SEND, req_ready=True)
        wrap_tag = 0xFFFFFFFF if displacement > 0 else 0
        for name, tag, index, intended in (
            ("inside", 0x81234567, 0x380 + same_page, True),
            ("outside", 0x81234567, 0x380 + cross_page, False),
            ("domain-wrap", wrap_tag, wrap, False),
        ):
            uid = f"{displacement:+}-{name}"
            hit, payload = await _probe_train(p_best_offset_prefetch_env, uid, Train(tag, index, True, 0xA7), displacement)
            assert not hit.before.probes["candidate"] and not hit.before.probes["stored"]
            assert (payload is not None) == intended
            assert bool(hit.after.probes["candidate"]) == intended
            assert hit.after.edge.req_valid == intended
            if intended:
                assert hit.after.edge.req_payload == payload
            window = [await p_best_offset_prefetch_env.step() for _ in range(3)]
            assert [cycle.before.edge.req_fire for cycle in window] == [intended, False, False]
            if intended:
                _retired(p_best_offset_prefetch_env, epoch, uid, hit.before.edge, window[0].before.edge)
            else:
                progress = p_best_offset_prefetch_env.train_progress((epoch, uid))
                assert progress.accepted == hit.before.edge
                assert progress.first_req is None and progress.retired is None
            await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
            p_best_offset_prefetch_env.coverage.sample_generated(
                hit.before.edge, offset=_offset(hit.before), new_valid=bool(hit.after.probes["candidate"]),
            )


async def _empty_path(p_best_offset_prefetch_env, epoch, uid, train):
    await p_best_offset_prefetch_env.step(control=SEND, req_ready=True)
    hit, payload = await _probe_train(p_best_offset_prefetch_env, uid, train, 2)
    assert not hit.before.probes["candidate"] and not hit.before.probes["stored"]
    assert hit.after.probes["candidate"] and not hit.after.probes["stored"]
    assert hit.after.edge.req_valid and hit.after.edge.req_payload == payload
    transfer = await p_best_offset_prefetch_env.step()
    assert not transfer.before.probes["stored"] and not transfer.after.probes["stored"]
    progress = _retired(p_best_offset_prefetch_env, epoch, uid, hit.before.edge, transfer.before.edge)
    assert progress.first_req == progress.retired
    assert progress.retired.cycle == progress.accepted.cycle + 1
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=2)
    p_best_offset_prefetch_env.coverage.sample_request(progress.accepted, progress.retired)


async def _pending_pair(p_best_offset_prefetch_env):
    await p_best_offset_prefetch_env.step(control=SEND, req_ready=False)
    a, payload_a = await _probe_train(p_best_offset_prefetch_env, "a", Train(0x81234567, 0x3B0, False, 0x85), 2)
    assert not a.before.probes["stored"] and a.after.probes["candidate"]
    first_wait = await p_best_offset_prefetch_env.step()
    assert not first_wait.before.probes["stored"] and first_wait.after.probes["stored"]
    assert first_wait.before.edge.req_valid and not first_wait.before.edge.req_ready
    assert first_wait.before.edge.req_payload == payload_a
    b, payload_b = await _probe_train(p_best_offset_prefetch_env, "b", Train(0xC0219ABC, 0x11F, True, 0xE2), 2)
    assert payload_a != payload_b
    assert b.before.probes["stored"] and b.after.probes["candidate"]
    last_wait = await p_best_offset_prefetch_env.step()
    assert last_wait.before.probes["stored"] and last_wait.before.probes["candidate"]
    assert last_wait.before.edge.req_valid and not last_wait.before.edge.req_ready
    assert last_wait.before.edge.req_payload == payload_a
    return a, b, first_wait.before.edge, last_wait.before.edge


@pytest.mark.scenario("S-REQ-SLOT")
async def test_request_slot_waits_and_drains_in_order(p_best_offset_prefetch_env):
    _observe_requests(p_best_offset_prefetch_env)
    epoch = await _learn_displacement(p_best_offset_prefetch_env, 2)
    await _empty_path(p_best_offset_prefetch_env, epoch, "empty", Train(0xA1245678, 0x26D, True, 0x91))
    a, b, first_wait, last_wait = await _pending_pair(p_best_offset_prefetch_env)
    transfer_a = await p_best_offset_prefetch_env.step(req_ready=True)
    transfer_b = await p_best_offset_prefetch_env.step()
    empty = await p_best_offset_prefetch_env.step()
    assert transfer_a.before.probes["stored"] and transfer_a.before.probes["candidate"]
    assert not transfer_a.after.probes["stored"] and transfer_a.after.probes["candidate"]
    assert not transfer_b.before.probes["stored"] and transfer_b.before.probes["candidate"]
    assert not transfer_b.after.probes["stored"] and not transfer_b.after.probes["candidate"]
    assert not empty.before.edge.req_valid and not empty.after.edge.req_valid

    progress_a = _retired(p_best_offset_prefetch_env, epoch, "a", a.before.edge, transfer_a.before.edge)
    progress_b = _retired(p_best_offset_prefetch_env, epoch, "b", b.before.edge, transfer_b.before.edge)
    assert progress_a.first_req == first_wait
    assert last_wait.cycle + 1 == progress_a.retired.cycle
    assert progress_a.retired.cycle - first_wait.cycle >= 2
    assert progress_b.first_req == progress_b.retired
    assert progress_b.retired.cycle == progress_a.retired.cycle + 1
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=2)
    p_best_offset_prefetch_env.coverage.sample_ordered_drain(((a.before.edge, progress_a.retired),
                                       (b.before.edge, progress_b.retired)))
    p_best_offset_prefetch_env.coverage.sample_full_slot_release(transfer_a, transfer_b.before)


@pytest.mark.scenario("S-REQ-FIELDS")
async def test_request_fields_on_empty_and_stored_paths(p_best_offset_prefetch_env):
    _observe_requests(p_best_offset_prefetch_env)
    epoch = await _learn_displacement(p_best_offset_prefetch_env, 2)
    for need_t in (False, True):
        train = Train(0x81234567 + (int(need_t) << 29), 0x3B0, need_t, 0x8D + int(need_t))
        await _empty_path(p_best_offset_prefetch_env, epoch, f"empty-{need_t}", train)

        await p_best_offset_prefetch_env.step(req_ready=False)
        uid = f"stored-{need_t}"
        stored_train = replace(train, tag=train.tag ^ 0x10203141, set=0x11C, source=0xE5 - int(need_t))
        hit, expected = await _probe_train(p_best_offset_prefetch_env, uid, stored_train, 2)
        waiting = [await p_best_offset_prefetch_env.step() for _ in range(2)]
        assert not waiting[0].before.probes["stored"] and waiting[0].after.probes["stored"]
        assert waiting[1].before.probes["stored"]
        for cycle in waiting:
            assert cycle.before.edge.req_valid and not cycle.before.edge.req_ready
            assert cycle.before.edge.req_payload == expected
        transfer = await p_best_offset_prefetch_env.step(req_ready=True)
        assert transfer.before.probes["stored"] and not transfer.after.probes["stored"]
        progress = _retired(p_best_offset_prefetch_env, epoch, uid, hit.before.edge, transfer.before.edge)
        assert progress.first_req == waiting[0].before.edge
        await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=2)
        p_best_offset_prefetch_env.coverage.sample_request(progress.accepted, progress.retired,
                                    waiting=tuple(cycle.before.edge for cycle in waiting))


@pytest.mark.scenario("S-CTRL-SEND", "S-TRAIN-ACCEPT")
async def test_send_control_feedback_matrix(p_best_offset_prefetch_env):
    _observe_requests(p_best_offset_prefetch_env)
    p_best_offset_prefetch_env.observe(
        history_in=HistoryRrtChecker.PROBES["history_in"],
        teacher_send=HistoryRrtChecker.PROBES["teacher_send"],
        query=HistoryRrtChecker.PROBES["query"],
        query_ready=HistoryRrtChecker.PROBES["query_ready"],
    )
    epoch = await _learn_displacement(p_best_offset_prefetch_env, 2)
    offered = Train(0x87654321, 0x232, True, 0xA7)
    for enable, feedback in ((False, 1), (True, 0), (True, 1), (True, 2), (True, 3)):
        await p_best_offset_prefetch_env.step(control=replace(SEND, enable=enable, feedback=feedback), req_ready=True)
        uid = f"control-{enable}-{feedback}"
        visible = enable and feedback != 0
        hit, _ = await _probe_train(p_best_offset_prefetch_env, uid, offered, 2, visible=visible)
        assert not hit.before.probes["candidate"] and not hit.before.probes["stored"]
        assert bool(hit.after.probes["candidate"]) == enable
        assert all(hit.before.probes[key] for key in ("history_in", "teacher_send", "query", "query_ready"))
        window = [(await p_best_offset_prefetch_env.step()).before.edge for _ in range(3)]
        assert [edge.req_fire for edge in window] == [visible, False, False]
        progress = p_best_offset_prefetch_env.train_progress((epoch, uid))
        if visible:
            _retired(p_best_offset_prefetch_env, epoch, uid, hit.before.edge, window[0])
        else:
            assert progress.accepted == hit.before.edge
            assert progress.first_req is None and progress.retired is None
        await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
        p_best_offset_prefetch_env.coverage.sample_send_control(hit.before.edge, window)


@pytest.mark.scenario("S-RESET-EPOCH")
async def test_reset_revokes_two_pending_requests(p_best_offset_prefetch_env):
    _observe_requests(p_best_offset_prefetch_env)
    epoch = await _learn_displacement(p_best_offset_prefetch_env, 2)
    await _pending_pair(p_best_offset_prefetch_env)
    cancelled = ((epoch, "a"), (epoch, "b"))
    released = await p_best_offset_prefetch_env.reset(cancel=cancelled)
    assertion = p_best_offset_prefetch_env.reset_edge.before
    assert assertion.reset and assertion.edge.enable and assertion.edge.feedback == 1
    assert not assertion.edge.req_valid
    assert not assertion.probes["candidate"] and not assertion.probes["stored"]
    assert assertion.probes["confidence"] == 0 and _offset(assertion) == 2
    assert not assertion.probes["student"] and not assertion.probes["disabled"]
    assert released.edge.epoch == epoch + 1 and not released.reset and not released.clocks
    await _idle(p_best_offset_prefetch_env, RRT_ROWS, control=SEND, req_ready=True)
    quiet = await _idle(p_best_offset_prefetch_env, 3)
    await p_best_offset_prefetch_env.step(control=SILENT)
    fresh = Train(0xD2345678, 0x104, True, 0xA5)
    hit = await p_best_offset_prefetch_env.accept(TrainOffer("a", fresh, None), within=TRAIN_BUDGET)
    assert hit.before.edge.train_fire and hit.before.train == fresh
    assert hit.before.edge.epoch == epoch + 1
    for identity in cancelled:
        progress = p_best_offset_prefetch_env.train_progress(identity)
        assert progress.cancelled and progress.retired is None
    assert not p_best_offset_prefetch_env.train_progress((epoch + 1, "a")).cancelled
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=3)
    p_best_offset_prefetch_env.coverage.sample_reset_qualifiers(assertion)
    p_best_offset_prefetch_env.coverage.sample_reset_recovery(
        released.edge.epoch, released.edge.cycle, [cycle.before.edge for cycle in quiet],
        first_new=hit.before.edge,
    )


def _write_access(bank, row, word, **kwargs):
    defaults = {"mask": FULL_STUDENT_MASK, "selected_oh": True} if bank else {}
    return DftAccess(bank, row, row, write=True, word=word, **(defaults | kwargs))


def _read_access(bank, row, **kwargs):
    addr = kwargs.pop("addr", row)
    return DftAccess(bank, row, addr, read=True, **kwargs)


async def _write_then_verify(p_best_offset_prefetch_env, words):
    for (bank, row), word in words.items():
        await p_best_offset_prefetch_env.step(dft=_write_access(bank, row, word))
        observed = await p_best_offset_prefetch_env.read_dft(_read_access(bank, row))
        assert observed.after_e1 == observed.after_e2 == word


async def _read_words(p_best_offset_prefetch_env, expected):
    observed = {}
    for (bank, row), word in expected.items():
        readback = await p_best_offset_prefetch_env.read_dft(_read_access(bank, row), expected_after_reset=word)
        assert readback.after_e1 == readback.after_e2 == word
        observed[bank, row] = readback.after_e1
    return observed


def _check_sweep_write(snapshot, row, *, write):
    p = snapshot.probes
    assert p["sweep"] == (row is not None), f"unexpected sweep state on edge {snapshot.edge.cycle}"
    assert (p["ram_en"], p["ram_write"]) == (write, write), (
        f"wrong RW0 operation at edge {snapshot.edge.cycle}: {p}"
    )
    if row is not None:
        assert p["row"] == row
    if write:
        assert (p["ram_row"], p["ram_data"]) == (row, 0)


async def _sweep_from_preloaded(p_best_offset_prefetch_env, *, hold_edge=None, students=False):
    released = await p_best_offset_prefetch_env.reset()
    asserted = p_best_offset_prefetch_env.reset_edge
    assert asserted.before.reset and asserted.after.reset
    _check_sweep_write(asserted.before, 0, write=True)
    _check_sweep_write(asserted.after, 0, write=True)
    if students:
        assert not any(asserted.before.probes[f"student_write_{bank}"] for bank in range(8))

    sweep_edges = []
    held_edges = []
    skipped = None
    for edge_number in range(1, RRT_ROWS + 1):
        hold = edge_number == hold_edge
        access = DftAccess(0, 0, 0, selected=False, hold=True) if hold else None
        cycle = await p_best_offset_prefetch_env.step(dft=access)
        before, after = cycle.before, cycle.after
        assert not before.reset and not before.edge.train_valid and not before.edge.req_valid
        assert not any(cmd.selected or cmd.read or cmd.write for cmd in before.banks)
        assert before.banks[0].hold == hold
        if before.banks[0].hold:
            held_edges.append(edge_number)
            skipped = cycle
        sweep_edges.append(before)
        _check_sweep_write(before, edge_number - 1, write=not hold)
        assert after.probes["row"] == edge_number % RRT_ROWS
        assert after.probes["sweep"] == (edge_number < RRT_ROWS)
        if students:
            assert not any(before.probes[f"student_write_{bank}"] for bank in range(8))
    idle = (await _idle(p_best_offset_prefetch_env, 1))[0]
    _check_sweep_write(idle.before, None, write=False)
    return released, held_edges, (sweep_edges[0], sweep_edges[-1], skipped)


@pytest.mark.scenario("S-RESET-SWEEP")
async def test_reset_sweeps_rrt_and_preserves_student_words(p_best_offset_prefetch_env):
    _observe_sweep(p_best_offset_prefetch_env, students=True)
    await p_best_offset_prefetch_env.reset()
    await _idle(p_best_offset_prefetch_env, RRT_ROWS)
    student_words = {(bank, 5 + bank): (1 << (63 - bank)) | (0x329 + bank) for bank in range(1, 9)}
    await _write_then_verify(p_best_offset_prefetch_env, {(0, 0): 0x1681, (0, 109): 0x18B2, (0, 255): 0x1BC3} | student_words)
    released, held, (first, last, skipped) = await _sweep_from_preloaded(p_best_offset_prefetch_env, students=True)
    assert not held
    readback = await _read_words(p_best_offset_prefetch_env, {(0, row): 0 for row in range(RRT_ROWS)} | student_words)
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=2)
    p_best_offset_prefetch_env.coverage.sample_physical_sweep(first, last, skipped=skipped)
    p_best_offset_prefetch_env.coverage.sample_reset_sweep(
        released.edge.epoch, released.edge.cycle,
        rrt_rows={row: readback[0, row] for row in range(RRT_ROWS)},
        student_before=student_words, student_after={key: readback[key] for key in student_words},
    )


@pytest.mark.scenario("S-RESET-HOLD")
async def test_one_reset_sweep_hold_preserves_only_target_row(p_best_offset_prefetch_env):
    _observe_sweep(p_best_offset_prefetch_env)
    await p_best_offset_prefetch_env.reset()
    await _idle(p_best_offset_prefetch_env, RRT_ROWS)
    initial = {(0, 127): 0x113, (0, 128): 0x1357, (0, 129): 0x357}
    outcomes = []
    for held_edge, target in ((None, 0), (129, initial[0, 128])):
        await _write_then_verify(p_best_offset_prefetch_env, initial)
        released, held_edges, (first, last, skipped) = await _sweep_from_preloaded(p_best_offset_prefetch_env, hold_edge=held_edge)
        assert held_edges == ([] if held_edge is None else [held_edge])
        actual = await _read_words(p_best_offset_prefetch_env, {(0, 127): 0, (0, 128): target, (0, 129): 0})
        outcomes.append(tuple(actual[key] for key in initial))
        await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=2)
        p_best_offset_prefetch_env.coverage.sample_physical_sweep(first, last, skipped=skipped)
    p_best_offset_prefetch_env.coverage.sample_reset_hold(
        released.edge.epoch, released.edge.cycle, held_edges=held_edges,
        before=tuple(initial.values()), control=outcomes[0], held=outcomes[1],
    )


async def _bore_window(p_best_offset_prefetch_env, command, prior, target):
    """Check all banks at every phase with independently preloaded return words."""
    trigger = await p_best_offset_prefetch_env.step(dft=command)
    response = await p_best_offset_prefetch_env.step()
    tail = await p_best_offset_prefetch_env.step()
    actual = trigger.before.banks[command.bank]
    assert (actual.selected, actual.read, actual.write, actual.hold, actual.addr_rd, actual.addr) == (
        command.selected, command.read, command.write, command.hold, command.addr_rd, command.addr,
    )
    after = prior | ({command.bank: target} if target is not None else {})
    for sample, expected in (
        (trigger.before, prior), (trigger.after, prior), (response.before, prior),
        (response.after, after), (tail.before, after), (tail.after, after),
    ):
        assert not sample.edge.train_valid and not sample.edge.req_valid
        assert {bank: sample.read_data[bank] for bank in expected} == expected
    bank = command.bank
    observed = BoreReturn(actual, trigger.before.read_data[bank], trigger.after.read_data[bank],
                          response.after.read_data[bank], tail.after.read_data[bank])
    return observed, trigger.before


async def _rrt_functional_read_after_deselection(p_best_offset_prefetch_env, old, target):
    # No previous TRAIN in this epoch. The default first query uses -32.
    # For block 3, predecessor block 35 hashes to row 0x23.
    accepted = await p_best_offset_prefetch_env.accept_after_isolated_dft(
        TrainOffer("first-functional-read", Train(0, 3, False, 0x17), None), within=TRAIN_BUDGET,
    )
    before, after = accepted.before, accepted.after
    assert before.edge.train_fire and before.edge.train_block == 3
    assert not any(command.selected or command.read or command.write for command in before.banks)
    p = before.probes
    assert p["query_offset"] == (-32 & 0x7F) and p["read_trigger"]
    assert (p["ram_en"], p["ram_write"], p["ram_row"]) == (1, 0, 0x23)
    e1, e2 = await _idle(p_best_offset_prefetch_env, 2)
    assert before.read_data[0] == after.read_data[0] == e1.before.read_data[0] == old
    assert e1.after.read_data[0] == e2.before.read_data[0] == e2.after.read_data[0] == target
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=2)
    p_best_offset_prefetch_env.coverage.sample_functional_bore_read(accepted, e1, e2)


@pytest.mark.scenario("S-DFT-SELECT", "S-DFT-READ")
async def test_bore_select_and_read_address_across_nine_groups(p_best_offset_prefetch_env):
    p_best_offset_prefetch_env.observe(
        query_offset="rrTable.io_r_req_bits_testOffset", read_trigger=f"{RRT}.rckEn",
        ram_en=f"{RRT}.array.RW0_en", ram_write=f"{RRT}.array.RW0_wmode", ram_row=f"{RRT}.array.RW0_addr",
    )
    await p_best_offset_prefetch_env.reset()
    await _idle(p_best_offset_prefetch_env, RRT_ROWS)
    targets, neighbors, rows = {}, {}, {}
    words = {}
    for bank in range(9):
        row = 0x23 if bank == 0 else 0x13
        rows[bank] = row
        targets[bank] = (0x1251 if bank == 0 else 1 << (63 - bank)) | (bank << 8)
        neighbors[bank] = 0xA6 + bank
        words[bank, row] = targets[bank]
        words[bank, row + 1] = neighbors[bank]
    await _write_then_verify(p_best_offset_prefetch_env, words)
    # Every group ended with its independently known neighbor in rdata.
    returns = neighbors.copy()
    for bank, row in rows.items():
        low = _read_access(bank, row, addr=row + 1)
        unselected, _ = await _bore_window(p_best_offset_prefetch_env, replace(low, selected=False), returns, None)
        selected, _ = await _bore_window(p_best_offset_prefetch_env, low, returns, targets[bank])
        returns[bank] = targets[bank]
        await _bore_window(p_best_offset_prefetch_env, _read_access(bank, row + 1), returns, neighbors[bank])
        returns[bank] = neighbors[bank]
        # The extra address bit is a leaf-port alias probe. Platform admission
        # of this encoding remains OPEN-DFT.
        alias_bit = 1 << (8 if bank == 0 else 5)
        await _bore_window(p_best_offset_prefetch_env, replace(low, addr_rd=row | alias_bit), returns, targets[bank])
        returns[bank] = targets[bank]
        p_best_offset_prefetch_env.coverage.sample_bore_selection(
            (selected, unselected), addr_word=neighbors[bank], addr_rd_word=targets[bank],
        )
        p_best_offset_prefetch_env.coverage.sample_bore_return(selected)
    await _bore_window(p_best_offset_prefetch_env, _read_access(0, rows[0] + 1), returns, neighbors[0])
    await _rrt_functional_read_after_deselection(p_best_offset_prefetch_env, neighbors[0], targets[0])


def _check_bore_physical_write(snapshot, write):
    p = snapshot.probes
    other = "student" if write.bank == 0 else "rrt"
    assert not p[f"{other}_en"] and not p[f"{other}_write"]
    array = "rrt" if write.bank == 0 else "student"
    assert (p[f"{array}_en"], p[f"{array}_write"]) == (not write.hold, not write.hold)
    assert p[f"{array}_row"] == write.addr_rd and p[f"{array}_data"] == write.word
    if write.bank:
        assert p["student_mask"] == (write.mask if write.selected_oh else 0)


@pytest.mark.scenario("S-DFT-WRITE", "S-DFT-READ")
async def test_bore_write_guards_and_read_with_hold(p_best_offset_prefetch_env):
    p_best_offset_prefetch_env.observe(**{
        f"{kind}_{key}": f"{path}.array.RW0_{signal}"
        for kind, path in (("rrt", RRT), ("student", f"{STUDENT}.table_0"))
        for key, signal in (("en", "en"), ("write", "wmode"), ("row", "addr"), ("data", "wdata"))
    })
    p_best_offset_prefetch_env.observe(student_mask=f"{STUDENT}.table_0.array.RW0_wmask")
    await p_best_offset_prefetch_env.reset()
    await _idle(p_best_offset_prefetch_env, RRT_ROWS)
    for bank, old, neighbor, updated in ((0, 0x1357, 0x113, 0xA6C), (1, 0x800000000000005A, 0xB4, 0x8000000000000053)):
        row, next_row = 7, 8
        await _write_then_verify(p_best_offset_prefetch_env, {(bank, next_row): neighbor, (bank, row): old})
        if bank == 0:
            changes = ((_write_access(bank, row, updated), updated),)
        else:
            changes = (
                (_write_access(bank, row, 0xC3, mask=0), old),
                (_write_access(bank, row, 0xC3, mask=0x0F, selected_oh=False), old),
                (_write_access(bank, row, 0xC3, mask=0x0F, hold=True), old),
                (_write_access(bank, row, 0xC3, mask=0x0F), updated),
            )
        for write, expected in changes:
            prior = {bank: old}
            observed, physical = await _bore_window(p_best_offset_prefetch_env, write, prior, None)
            _check_bore_physical_write(physical, write)
            held_read, _ = await _bore_window(p_best_offset_prefetch_env, _read_access(bank, next_row, hold=True), prior, neighbor)
            target, _ = await _bore_window(p_best_offset_prefetch_env, _read_access(bank, row, addr=next_row), {bank: neighbor}, expected)
            p_best_offset_prefetch_env.coverage.sample_bore_write(observed.command, before_word=old, after_word=target.after_e1)
            if expected != old:
                p_best_offset_prefetch_env.coverage.sample_physical_bore_write(physical)
            p_best_offset_prefetch_env.coverage.sample_bore_return(observed)
            p_best_offset_prefetch_env.coverage.sample_bore_return(held_read)
            old = expected
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=2)


async def _checked_idle(p_best_offset_prefetch_env, checker, count, **drive):
    for _ in range(count):
        checker.check(await p_best_offset_prefetch_env.step(**drive))


async def _checked_train(p_best_offset_prefetch_env, checker, uid, block, **drive):
    tag, index = divmod(block, 1024)
    train = Train(tag, index, False, 0x11)
    identity = p_best_offset_prefetch_env.offer(TrainOffer(uid, train, None))
    for _ in range(TRAIN_BUDGET):
        cycle = await p_best_offset_prefetch_env.step(**drive)
        checker.check(cycle)
        if cycle.before.edge.train_fire:
            assert p_best_offset_prefetch_env.train_progress(identity).accepted == cycle.before.edge
            return cycle
    pytest.fail(f"TRAIN {uid} never accepted in the bounded leaf history")


@pytest.mark.scenario("S-TRAIN-FANOUT")
@pytest.mark.scenario("S-CTRL-DELAY")
@pytest.mark.scenario("S-HIST-FIFO")
@pytest.mark.scenario("S-HIST-MATURE")
@pytest.mark.scenario("S-RRT-ARB")
async def test_history_delay_and_full_fifo(p_best_offset_prefetch_env):
    p_best_offset_prefetch_env.observe(**HistoryRrtChecker.PROBES)
    checker = HistoryRrtChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_train(p_best_offset_prefetch_env, checker, "long-head", 0x12000,
                         control=replace(SILENT, delay=1023), req_ready=True)
    for index in range(17):
        await _checked_train(p_best_offset_prefetch_env, checker, f"short-{index}", 0x12100 + index, control=SILENT)
    await _checked_idle(p_best_offset_prefetch_env, checker, 1041)
    await _checked_train(p_best_offset_prefetch_env, checker, "default-delay", 0x12300, control=replace(SILENT, delay=0))
    await _checked_idle(p_best_offset_prefetch_env, checker, 304)
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    checker.finish()

    checker = HistoryRrtChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_train(p_best_offset_prefetch_env, checker, "early-ready-head", 0x12110, control=SILENT, req_ready=True)
    await _checked_idle(p_best_offset_prefetch_env, checker, 258)
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    checker.finish()


@pytest.mark.scenario("S-RRT-MATCH")
@pytest.mark.scenario("S-RRT-ARB")
@pytest.mark.scenario("S-TEACH-ROUND")
async def test_rrt_word_identity_and_conflict(p_best_offset_prefetch_env):
    p_best_offset_prefetch_env.observe(**HistoryRrtChecker.PROBES)
    checker = HistoryRrtChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_idle(p_best_offset_prefetch_env, checker, RRT_ROWS, control=replace(SILENT, delay=1023), req_ready=True)
    seed = 0x12340
    await _checked_train(p_best_offset_prefetch_env, checker, "known-word", seed, control=replace(SILENT, delay=1))
    await _checked_idle(p_best_offset_prefetch_env, checker, 2)
    # For pointers 1, 2 and 3 the documented candidate displacement is -30,
    # -27 and -25. The pair changes one comparison axis at a time.
    cases = (
        ("exact", seed - 30),
        ("different-tag", (seed ^ 0x101) - 27),
        ("cut-high-bit", (seed ^ (1 << 20)) - 25),
    )
    reads = []
    for uid, block in cases:
        reads.append(await _checked_train(
            p_best_offset_prefetch_env, checker, uid, block, control=replace(SILENT, delay=1023),
        ))
        await _checked_idle(p_best_offset_prefetch_env, checker, 3)
    # The first of those entries becomes mature exactly on the conflict read.
    elapsed = reads[-1].before.edge.cycle - reads[0].before.edge.cycle + 4
    await _checked_idle(p_best_offset_prefetch_env, checker, 1024 - elapsed)
    conflict = await _checked_train(p_best_offset_prefetch_env, checker, "conflict-read", 0x34540, control=SILENT)
    assert conflict.before.edge.cycle == reads[0].before.edge.cycle + 1024
    assert conflict.before.probes["history_valid"] and not conflict.before.probes["history_ready"]
    await _checked_idle(p_best_offset_prefetch_env, checker, 12)
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    checker.finish()


def _candidate_attrs(snapshot):
    return tuple(snapshot.probes[f"candidate_{field}"] for field in ("tag", "set", "need_t", "source"))


def _request_attrs(payload):
    return payload.tag, payload.set, payload.need_t, payload.source


@pytest.mark.scenario("S-GEN-OWN")
@pytest.mark.scenario("S-GEN-GATE")
async def test_generation_ownership_on_wait_and_replacement(p_best_offset_prefetch_env):
    _observe_requests(p_best_offset_prefetch_env)
    epoch = await _learn_displacement(p_best_offset_prefetch_env, 2)
    first, second, _, _ = await _pending_pair(p_best_offset_prefetch_env)
    second_payload = translated_request(second.before.train, 2, vaddr=0, pf_source=9, cdp_pf_depth=0)
    blocked = await p_best_offset_prefetch_env.step()
    assert not blocked.before.probes["enq_ready"] and not blocked.before.edge.train_valid
    assert _candidate_attrs(blocked.before) == _candidate_attrs(blocked.after) == _request_attrs(second_payload)
    release = await p_best_offset_prefetch_env.step(req_ready=True)
    _retired(p_best_offset_prefetch_env, epoch, "a", first.before.edge, release.before.edge)
    assert not release.before.probes["enq_ready"] and release.after.probes["candidate"]

    third, third_payload = await _probe_train(p_best_offset_prefetch_env, "c", Train(0xC0221111, 0x151, False, 0xAB), 2)
    assert third.before.edge.cycle == release.before.edge.cycle + 1
    assert third.before.probes["enq_ready"] and third.before.probes["candidate"]
    assert _candidate_attrs(third.before) == _request_attrs(second_payload)
    assert third.after.probes["candidate"] and _candidate_attrs(third.after) == _request_attrs(third_payload)
    _retired(p_best_offset_prefetch_env, epoch, "b", second.before.edge, third.before.edge)
    drain = await p_best_offset_prefetch_env.step()
    assert drain.before.probes["enq_ready"] and drain.before.probes["candidate"]
    assert not drain.before.edge.train_valid and not drain.after.probes["candidate"]
    _retired(p_best_offset_prefetch_env, epoch, "c", third.before.edge, drain.before.edge)
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=2)
    p_best_offset_prefetch_env.coverage.sample_generation_ownership((blocked, release, third, drain))
    p_best_offset_prefetch_env.coverage.sample_generation_selection(third)


@pytest.mark.scenario("S-TEACH-ROUND")
@pytest.mark.scenario("S-TEACH-SCORE")
@pytest.mark.scenario("S-TEACH-PUBLISH")
@pytest.mark.scenario("S-RRT-PHASE")
@pytest.mark.scenario("S-STUD-SELECT")
@pytest.mark.parametrize("score_hits", [False, True], ids=["no-hits", "last-hit-new-winner"])
async def test_teacher_commits_then_publishes(p_best_offset_prefetch_env, score_hits):
    p_best_offset_prefetch_env.observe(**TeacherPhaseChecker.PROBES)
    checker = TeacherPhaseChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_idle(p_best_offset_prefetch_env, checker, RRT_ROWS, control=SILENT, req_ready=True)
    anchor = 0x12340
    miss = 0x70080
    await _checked_train(p_best_offset_prefetch_env, checker, "seed", anchor)
    await _checked_idle(p_best_offset_prefetch_env, checker, 3)

    # The pair ties until the last round, when A deliberately misses and B
    # reaches the high limit. Repeating the same unmatched block in the other
    # case leaves every candidate at zero through the round limit.
    for visit in range(1, 37 * 50):
        round_number, ptr = divmod(visit, 37)
        block = miss
        if score_hits and ((ptr == 1 and round_number < 30) or ptr == 2):
            block = anchor + TeacherPhaseChecker.CANDIDATES[ptr]
        elif not score_hits and visit == 37 * 50 - 1:
            # This hit returns on the publication edge, after the score-free
            # commit. It must not turn that commit into a scored phase.
            block = anchor + TeacherPhaseChecker.CANDIDATES[ptr]
        await _checked_train(p_best_offset_prefetch_env, checker, f"visit-{visit}", block)
        await _checked_idle(p_best_offset_prefetch_env, checker, 4)
        if checker.closed_phase:
            break
    assert checker.closed_phase
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    checker.finish()


async def _check_student_windows(p_best_offset_prefetch_env, checker, addresses):
    identities = []
    accepted = []
    for index, block in enumerate(addresses):
        train = Train(0, block, False, 0x11)
        offer = TrainOffer(f"bank-zero-{index}", train, None)
        if index == 0:
            start = await p_best_offset_prefetch_env.accept(offer, within=TRAIN_BUDGET)
        else:
            identity = p_best_offset_prefetch_env.offer(offer)
            identities.append(identity)
            blocked = await p_best_offset_prefetch_env.step()
            assert blocked.before.train == train and not blocked.before.edge.train_fire
            checker.check(start, consume, blocked)
            start = await p_best_offset_prefetch_env.step()
            assert start.before.edge.train_fire and start.before.train == train
        accepted.append(start)
        consume = await p_best_offset_prefetch_env.step()
    checker.check(start, consume, await p_best_offset_prefetch_env.step())
    for identity, sample in zip(identities, accepted[1:], strict=True):
        assert p_best_offset_prefetch_env.train_progress(identity).accepted == sample.before.edge
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=2)
    return accepted


@pytest.mark.scenario("S-STUD-QUERY")
@pytest.mark.scenario("S-STUD-UPDATE")
async def test_student_query_updates_and_empty_busy(p_best_offset_prefetch_env):
    _observe_requests(p_best_offset_prefetch_env)
    p_best_offset_prefetch_env.observe(**StudentWindowChecker.PROBES)
    await p_best_offset_prefetch_env.reset()
    await _idle(p_best_offset_prefetch_env, RRT_ROWS, control=SILENT, req_ready=True)
    stale_bit = 55
    stale_word = (1 << stale_bit) | (1 << 20)
    preload = DftAccess(1, 0, 1, write=True, word=stale_word,
                        mask=FULL_STUDENT_MASK, selected_oh=True)
    await p_best_offset_prefetch_env.step(dft=preload)
    read = replace(preload, read=True, write=False)
    assert (await p_best_offset_prefetch_env.read_dft(read)).after_e1 == stale_word
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)

    await p_best_offset_prefetch_env.reset()
    await _idle(p_best_offset_prefetch_env, RRT_ROWS, control=SILENT, req_ready=True)
    no_candidate = StudentWindowChecker(p_best_offset_prefetch_env.coverage, displacement=None, stale_rows={0: stale_word})
    await _check_student_windows(p_best_offset_prefetch_env, no_candidate, (20, 21))
    no_candidate.finish()

    await _learn_displacement(p_best_offset_prefetch_env, 2)
    bank = StudentWindowChecker(p_best_offset_prefetch_env.coverage, displacement=2, stale_rows={0: stale_word})
    samples = await _check_student_windows(p_best_offset_prefetch_env, bank, (10, 11, 62, 12, 13, stale_bit))
    bank.confirm_word(samples[3:], first_bit=12, later_bit=13, stale_bit=stale_bit)
    bank.finish()


@pytest.mark.scenario("S-RRT-PHASE")
async def test_reset_filters_an_accepted_rrt_read(p_best_offset_prefetch_env):
    p_best_offset_prefetch_env.observe(**HistoryRrtChecker.PROBES)
    checker = HistoryRrtChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_idle(p_best_offset_prefetch_env, checker, RRT_ROWS, control=SILENT, req_ready=True)
    read = await _checked_train(p_best_offset_prefetch_env, checker, "pre-reset-read", 0x12340)
    assert read.after.probes["read_stage"] and not read.after.probes["result"]
    # Reset before E+1, the edge on which the independent RRT ledger requires
    # this accepted read to publish.  The pre-reset epoch is explicitly ended.
    cancelled_read = read.before
    released = await p_best_offset_prefetch_env.reset()
    assert read.before.edge.epoch + 1 == released.edge.epoch
    assert not p_best_offset_prefetch_env.reset_edge.before.probes["read_stage"] and not p_best_offset_prefetch_env.reset_edge.before.probes["result"]
    assert not p_best_offset_prefetch_env.reset_edge.after.probes["read_stage"] and not p_best_offset_prefetch_env.reset_edge.after.probes["result"]
    new_epoch = HistoryRrtChecker(p_best_offset_prefetch_env.coverage, released)
    await _checked_idle(p_best_offset_prefetch_env, new_epoch, RRT_ROWS, control=SILENT, req_ready=True)
    await _checked_train(p_best_offset_prefetch_env, new_epoch, "post-reset-read", 0x23440)
    await _checked_idle(p_best_offset_prefetch_env, new_epoch, 4)
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=2)
    new_epoch.finish()
    p_best_offset_prefetch_env.coverage.sample_checked_events((("rrt", "rrt_return", "reset_filters_return", cancelled_read.edge),))


async def _teach_one_offset(p_best_offset_prefetch_env, checker, anchor, displacement, phase, *, boost_offset=None):
    checker.begin_phase()
    hit_pointer = checker.CANDIDATES.index(displacement)
    boost = {} if boost_offset is None else {0: 80, 3: 80 + boost_offset, 4: 142, 6: 142 + boost_offset}
    assert hit_pointer not in boost
    for visit in range(37 * 32):
        pointer = visit % 37
        block = anchor + displacement if pointer == hit_pointer else boost.get(pointer, 0x70080)
        await _checked_train(p_best_offset_prefetch_env, checker, f"phase-{phase}-visit-{visit}", block)
        await _checked_idle(p_best_offset_prefetch_env, checker, 4)
        if checker.closed_phase:
            break
    assert checker.closed_phase and checker.published_offset == displacement


async def _fill_student_pool(p_best_offset_prefetch_env, checker, anchor, offsets):
    await _checked_train(p_best_offset_prefetch_env, checker, "pool-anchor", anchor)
    await _checked_idle(p_best_offset_prefetch_env, checker, 4)
    first = checker.CANDIDATES.index(offsets[0])
    for visit in range(1, 37 * 32):
        block = anchor + offsets[0] if visit % 37 == first else 0x70080
        await _checked_train(p_best_offset_prefetch_env, checker, f"first-slot-{visit}", block)
        await _checked_idle(p_best_offset_prefetch_env, checker, 4)
        if checker.closed_phase:
            break
    assert checker.closed_phase and checker.pool == offsets[:1]
    for phase, displacement in enumerate(offsets[1:], 1):
        await _teach_one_offset(p_best_offset_prefetch_env, checker, anchor, displacement, phase)
    assert checker.pool == offsets


@pytest.mark.scenario("S-STUD-QUERY")
@pytest.mark.scenario("S-STUD-RANK")
@pytest.mark.scenario("S-STUD-SELECT")
@pytest.mark.scenario("S-GEN-GATE")
async def test_student_full_pool_and_each_bank_query(p_best_offset_prefetch_env):
    _observe_requests(p_best_offset_prefetch_env)
    p_best_offset_prefetch_env.observe(**(TeacherPhaseChecker.PROBES | BankHitChecker.PROBES))
    checker = TeacherPhaseChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_idle(p_best_offset_prefetch_env, checker, RRT_ROWS, control=SILENT, req_ready=True)
    # The anchor lies in a separate physical RRT row from the per-candidate
    # addresses and from the repeated miss. The first phase writes the anchor
    # while visiting pointer zero, then targets pointer 19.
    anchor = 0x12340
    offsets = [1, 2, 3, 4, 5, 6, 8, 9]
    await _fill_student_pool(p_best_offset_prefetch_env, checker, anchor, offsets)

    banks = BankHitChecker(p_best_offset_prefetch_env.coverage, tuple(offsets))
    # Descending queries ensure a later positive update cannot manufacture an
    # earlier hit. Each original bit is attributable to the single seed.
    probes = (10, *(10 + offset for offset in reversed(offsets)))
    for index in probes:
        accepted = await _checked_train(p_best_offset_prefetch_env, checker, f"all-banks-{index}", index)
        consumed = await p_best_offset_prefetch_env.step()
        updated = await p_best_offset_prefetch_env.step()
        checker.check(consumed)
        checker.check(updated)
        banks.check(accepted, consumed, updated)
    await _checked_idle(p_best_offset_prefetch_env, checker, 4)
    banks.finish()

    # Revisit an existing offset without allocating a new slot, then train a
    # ninth with a different displacement to force the independently ranked
    # victim. Align the deterministic hit at the current scan pointer.
    checker.begin_phase()
    boost_offset = offsets[0]
    repeated = offsets[-1]
    start = len(probes)
    boosts = {0: 80, 3: 80 + boost_offset, 4: 142, 6: 142 + boost_offset}
    for visit in range(start, 37 * 32):
        pointer = visit % 37
        block = (anchor + repeated if pointer == checker.CANDIDATES.index(repeated)
                 else boosts.get(pointer, 0x70080))
        await _checked_train(p_best_offset_prefetch_env, checker, f"repeat-slot-{visit}", block)
        await _checked_idle(p_best_offset_prefetch_env, checker, 4)
        if checker.closed_phase:
            break
    assert checker.closed_phase and checker.pool == offsets
    assert checker.published_offset == repeated and checker.selected_offset == boost_offset

    await _teach_one_offset(p_best_offset_prefetch_env, checker, anchor, 10, "ninth", boost_offset=boost_offset)
    assert 10 in checker.pool and len(set(checker.pool)) == 8
    assert checker.selected_offset == boost_offset and checker.published_offset != boost_offset
    await _checked_idle(p_best_offset_prefetch_env, checker, 1, control=SEND)
    hit, payload = await _probe_train(p_best_offset_prefetch_env, "student-priority", Train(0, 0x209, True, 0x79), boost_offset)
    checker.check(hit)
    assert hit.before.probes["student"] and hit.before.probes["student_offset"] == boost_offset
    assert hit.before.probes["teacher_offset"] == 10
    assert hit.after.probes["candidate"] and _candidate_attrs(hit.after) == _request_attrs(payload)
    retired = await p_best_offset_prefetch_env.step()
    checker.check(retired)
    _retired(p_best_offset_prefetch_env, hit.before.edge.epoch, "student-priority", hit.before.edge, retired.before.edge)
    await _checked_idle(p_best_offset_prefetch_env, checker, 3)
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    p_best_offset_prefetch_env.coverage.sample_generation_selection(hit)

    # Seed a different bank only in the last round. The last scored TRAIN
    # reads the seed's predicted bit, so the final consumer changes the rank
    # after the sorting pipeline's older operand snapshot.
    await _checked_idle(p_best_offset_prefetch_env, checker, 1, control=SILENT)
    checker.begin_phase()
    desired = next(offset for offset in reversed(checker.pool) if offset not in (boost_offset, 10))
    desired_bank = checker.pool.index(desired)
    late_target = anchor + 10
    teacher_pointer = checker.CANDIDATES.index(10)
    for visit in range(1, 37 * 32):
        round_number, pointer = divmod(visit, 37)
        if pointer == teacher_pointer:
            block = late_target
        elif round_number == 30 and pointer == 1:
            block = late_target - desired
        else:
            block = 0x70080
        sample = await _checked_train(p_best_offset_prefetch_env, checker, f"late-rank-{visit}", block)
        if round_number == 30 and pointer == teacher_pointer:
            assert sample.after.probes[f"hit_{desired_bank}"]
        await _checked_idle(p_best_offset_prefetch_env, checker, 4)
        if checker.closed_phase:
            break
    assert checker.closed_phase and checker.published_offset == 10
    assert checker.last_response_changed_rank
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    checker.finish()


@pytest.mark.scenario("S-GEN-GATE")
async def test_generation_confidence_boundary(p_best_offset_prefetch_env):
    _observe_requests(p_best_offset_prefetch_env)
    p_best_offset_prefetch_env.observe(**TeacherPhaseChecker.PROBES)
    checker = TeacherPhaseChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_idle(p_best_offset_prefetch_env, checker, RRT_ROWS, control=SILENT, req_ready=True)
    miss = 0x70080
    anchor = 0x12340
    displacement = 2

    # Fill seven zero-score phases and leave their learned gating untouched.
    # No round can get a hit from the repeated block's distinct offset.
    for phase in range(7):
        checker.begin_phase()
        for visit in range(37 * 50):
            block = anchor if (phase, visit) == (0, 0) else miss
            await _checked_train(p_best_offset_prefetch_env, checker, f"zero-{phase}-{visit}", block)
            await _checked_idle(p_best_offset_prefetch_env, checker, 4)
        assert checker.closed_phase and checker.published_offset is None

    await _teach_one_offset(p_best_offset_prefetch_env, checker, anchor, displacement, "enable")
    await _teach_one_offset(p_best_offset_prefetch_env, checker, anchor, displacement, "fourteen")

    async def probe(confidence, *, should_retire):
        await _checked_idle(p_best_offset_prefetch_env, checker, 1, control=SEND)
        train = Train(0x123, 0x209, True, 0x61)
        payload = translated_request(train, displacement, vaddr=0, pf_source=9, cdp_pf_depth=0)
        uid = f"confidence-{confidence}"
        response = RequestExpectation(payload, 5) if should_retire else None
        accepted = await p_best_offset_prefetch_env.accept(TrainOffer(uid, train, response), within=TRAIN_BUDGET)
        checker.check(accepted)
        p, q = accepted.before.probes, accepted.after.probes
        assert p["confidence"] == confidence
        assert p["offset"] == displacement and (p["student"] or not p["disabled"])
        assert not p["candidate"] and not p["stored"]
        assert q["candidate"] == should_retire and accepted.after.edge.req_valid == should_retire
        if should_retire:
            assert _candidate_attrs(accepted.after) == _request_attrs(payload)
        transfer = await p_best_offset_prefetch_env.step()
        checker.check(transfer)
        assert transfer.before.edge.req_fire == should_retire
        if should_retire:
            _retired(p_best_offset_prefetch_env, accepted.before.edge.epoch, uid, accepted.before.edge, transfer.before.edge)
        await _checked_idle(p_best_offset_prefetch_env, checker, 3)
        await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
        p_best_offset_prefetch_env.coverage.sample_generation_confidence(accepted)

    await probe(14, should_retire=False)
    await _checked_idle(p_best_offset_prefetch_env, checker, 1, control=SILENT)
    checker.begin_phase()
    for visit in range(1, 37 * 32):
        pointer = visit % 37
        block = anchor + displacement if pointer == checker.CANDIDATES.index(displacement) else miss
        await _checked_train(p_best_offset_prefetch_env, checker, f"thirteen-{visit}", block)
        await _checked_idle(p_best_offset_prefetch_env, checker, 4)
        if checker.closed_phase:
            break
    assert checker.closed_phase and checker.published_offset == displacement
    await probe(13, should_retire=True)
    checker.finish()

# Native coverage histories use the same transaction and oracle paths as the
# corresponding functional cases above.


@pytest.mark.scenario("S-TEACH-SCORE", "S-TEACH-PUBLISH", "S-STUD-SELECT")
@pytest.mark.parametrize("idle_rounds", [1, 2], ids=["early-count", "late-count"])
async def test_teacher_all_candidate_scores_and_student_denominator(p_best_offset_prefetch_env, idle_rounds):
    p_best_offset_prefetch_env.observe(**TeacherPhaseChecker.PROBES)
    checker = TeacherPhaseChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_idle(p_best_offset_prefetch_env, checker, RRT_ROWS, control=SILENT, req_ready=True)
    anchor = 0x12360
    await _checked_train(p_best_offset_prefetch_env, checker, "seed", anchor)
    await _checked_idle(p_best_offset_prefetch_env, checker, 4)

    # The seed and every candidate probe are within one 4 KiB page. The
    # unmatched block has a different RRT row and cannot replace the seed.
    # After 30 complete scoring rounds, the first candidate reaches 31.
    candidates = checker.CANDIDATES
    period = len(candidates)
    expected_visits = (idle_rounds + 30) * period + 1
    for visit in range(1, expected_visits):
        round_number, pointer = divmod(visit, period)
        block = anchor + candidates[pointer] if round_number >= idle_rounds else 0x70080
        await _checked_train(p_best_offset_prefetch_env, checker, f"all-candidates-{visit}", block)
        for _ in range(4):
            sample = await p_best_offset_prefetch_env.step()
            checker.check(sample)
            if sample.before.probes["commit"]:
                assert sample.after.probes["student_end_count"] == visit + 1
            if sample.before.probes["student_capture"]:
                assert sample.after.probes["student_train_count"] == 0
        assert checker.closed_phase == (visit + 1 == expected_visits)

    assert checker.published_offset == candidates[0]
    assert bool(expected_visits & 128) == (idle_rounds == 2)
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    checker.finish()


@pytest.mark.scenario("S-CTRL-DELAY", "S-HIST-FIFO", "S-HIST-MATURE", "S-RRT-ARB")
async def test_history_writes_complementary_addresses_at_each_slot(p_best_offset_prefetch_env):
    p_best_offset_prefetch_env.observe(**HistoryRrtChecker.PROBES)
    checker = HistoryRrtChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_idle(p_best_offset_prefetch_env, checker, RRT_ROWS, control=SILENT, req_ready=True)
    block_mask = (1 << 42) - 1
    for burst, delay in enumerate((1023, 341)):
        for slot in range(16):
            block = 0x15555555400 | (slot << 6)
            if burst:
                block ^= block_mask
            accepted = await _checked_train(
                p_best_offset_prefetch_env, checker, f"burst-{burst}-slot-{slot}", block,
                control=replace(SILENT, delay=delay),
            )
            assert accepted.before.probes["tail"] == slot
        await _checked_idle(p_best_offset_prefetch_env, checker, delay + 32)
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    checker.finish()


@pytest.mark.scenario("S-REQ-FIELDS", "S-REQ-SLOT")
async def test_request_complementary_fields_through_stored_slot(p_best_offset_prefetch_env):
    _observe_requests(p_best_offset_prefetch_env)
    epoch = await _learn_displacement(p_best_offset_prefetch_env, 2)
    for index, (tag, source) in enumerate(((0xAA55AA55, 0xA5), (0x55AA55AA, 0x5A))):
        train = Train(tag, 0x1A0, bool(index), source)
        await _empty_path(p_best_offset_prefetch_env, epoch, f"complement-empty-{index}", train)
        await p_best_offset_prefetch_env.step(req_ready=False)
        uid = f"complement-stored-{index}"
        accepted, expected = await _probe_train(p_best_offset_prefetch_env, uid, train, 2)
        waiting = [await p_best_offset_prefetch_env.step() for _ in range(2)]
        assert waiting[0].after.probes["stored"] and waiting[1].before.probes["stored"]
        for cycle in waiting:
            assert cycle.before.edge.req_valid and not cycle.before.edge.req_ready
            assert cycle.before.edge.req_payload == expected
        transfer = await p_best_offset_prefetch_env.step(req_ready=True)
        assert transfer.before.probes["stored"] and not transfer.after.probes["stored"]
        progress = _retired(p_best_offset_prefetch_env, epoch, uid, accepted.before.edge, transfer.before.edge)
        assert progress.first_req == waiting[0].before.edge
        await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=2)
        p_best_offset_prefetch_env.coverage.sample_request(progress.accepted, progress.retired,
                                    waiting=tuple(cycle.before.edge for cycle in waiting))


@pytest.mark.scenario("S-DFT-SELECT", "S-DFT-WRITE", "S-DFT-READ")
async def test_bore_complementary_data_hold_and_auxiliary_fields(p_best_offset_prefetch_env):
    banks = range(9)
    paths = (RRT, *(f"{STUDENT}.table_{index}" for index in range(8)))
    p_best_offset_prefetch_env.observe(**{
        f"bore_{bank}_{key}": f"{path}.array.RW0_{port}"
        for bank, path in enumerate(paths)
        for key, port in (("enable", "en"), ("write", "wmode"), ("row", "addr"), ("data", "wdata"))
    })
    await p_best_offset_prefetch_env.reset()
    await _idle(p_best_offset_prefetch_env, RRT_ROWS)
    row, neighbor = 7, 8
    words = {}
    for bank in banks:
        width = 13 if bank == 0 else 64
        word_mask = (1 << width) - 1
        # Opposite values at the same bit exercise both toggle directions.
        old = 0xAAAAAAAAAAAAAAAA & word_mask
        words[bank, row] = old
        words[bank, neighbor] = 0x3C3C3C3C3C3C3C3C & word_mask
    await _write_then_verify(p_best_offset_prefetch_env, words)
    returns = {bank: words[bank, neighbor] for bank in banks}

    for bank, array_width in enumerate((1, 1, 2, 2, 3, 3, 3, 3, 4)):
        addr_width = 9 if bank == 0 else 6
        old = words[bank, row]
        updated = old ^ ((1 << (13 if bank == 0 else 64)) - 1)
        differing_addr = ((1 << addr_width) - 1) ^ row
        auxiliary = (1 << array_width) - 1
        write = replace(_write_access(bank, row, updated), addr=differing_addr, array=auxiliary)
        if bank == 0:
            write = replace(write, mask=1, selected_oh=True)
        for hold in (True, False):
            observed, physical = await _bore_window(p_best_offset_prefetch_env, replace(write, hold=hold), returns, None)
            for other in banks:
                p = physical.probes
                if other == bank and not hold:
                    assert (p[f"bore_{other}_enable"], p[f"bore_{other}_write"],
                            p[f"bore_{other}_row"], p[f"bore_{other}_data"]) == (1, 1, row, updated)
                else:
                    assert not p[f"bore_{other}_write"]
            expected = old if hold else updated
            read = _read_access(bank, row, addr=differing_addr, array=auxiliary, hold=hold)
            returned, _ = await _bore_window(p_best_offset_prefetch_env, read, returns, expected)
            assert returned.after_e1 == expected
            p_best_offset_prefetch_env.coverage.sample_bore_write(observed.command, before_word=old, after_word=expected)
            p_best_offset_prefetch_env.coverage.sample_bore_return(returned)
            returns[bank] = expected
        await _bore_window(p_best_offset_prefetch_env, _read_access(bank, neighbor), returns, words[bank, neighbor])
        returns[bank] = words[bank, neighbor]
    await _read_words(p_best_offset_prefetch_env, {(bank, neighbor): word for (bank, index), word in words.items() if index == neighbor})
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=2)


@pytest.mark.scenario("S-STUD-QUERY", "S-STUD-UPDATE", "S-STUD-RANK", "S-STUD-SELECT")
@pytest.mark.parametrize("offsets", [
    [1, 2, 3, 4, -1, -2, -3, -4],
    [-1, -2, -3, -4, 1, 2, 3, 4],
], ids=["positive-first", "negative-first"])
async def test_student_all_rows_and_signed_bit_writes(p_best_offset_prefetch_env, offsets):
    p_best_offset_prefetch_env.observe(**(TeacherPhaseChecker.PROBES | BankHitChecker.PROBES))
    teacher = TeacherPhaseChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_idle(p_best_offset_prefetch_env, teacher, RRT_ROWS, control=SILENT, req_ready=True)
    anchor = 0x12360
    await _fill_student_pool(p_best_offset_prefetch_env, teacher, anchor, offsets)
    teacher.begin_phase()
    banks = BankHitChecker(p_best_offset_prefetch_env.coverage, offsets)

    # Every row starts invalid. A single write in an otherwise untouched row
    # makes the query one block later hit the +1 bank and miss the others.
    # The high-page probes keep the signed prediction and row hash observable.
    row_probes = [row * 64 + bit for row in range(32) for bit in (20, 21)]
    high_page = (1 << 41) | (1 << 28)
    bit_probes = [high_page + bit for bit in reversed(range(64))]
    winner = offsets[0]
    winner_pointer = teacher.CANDIDATES.index(winner)
    for visit in range(37 * 37):
        if visit < len(row_probes):
            block = row_probes[visit]
        elif visit < len(row_probes) + len(bit_probes):
            block = bit_probes[visit - len(row_probes)]
        elif visit % 37 == winner_pointer:
            block = anchor + winner
        else:
            block = 0x70080
        accepted = await _checked_train(p_best_offset_prefetch_env, teacher, f"signed-bank-{visit}", block)
        consumed = await p_best_offset_prefetch_env.step()
        updated = await p_best_offset_prefetch_env.step()
        banks.check(accepted, consumed, updated)
        teacher.check(consumed)
        teacher.check(updated)
        await _checked_idle(p_best_offset_prefetch_env, teacher, 2)
        if teacher.closed_phase:
            break

    assert teacher.closed_phase and teacher.published_offset == winner
    assert teacher.pool == offsets
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    banks.finish()
    teacher.finish()


@pytest.mark.scenario("S-STUD-QUERY", "S-STUD-RANK", "S-STUD-SELECT")
async def test_student_rank_uses_wide_covered_counts(p_best_offset_prefetch_env):
    p_best_offset_prefetch_env.observe(**(TeacherPhaseChecker.PROBES | BankHitChecker.PROBES))
    teacher = TeacherPhaseChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_idle(p_best_offset_prefetch_env, teacher, RRT_ROWS, control=SILENT, req_ready=True)
    anchor = 0x12360
    offsets = [4, 25, 8, 27, -16, -32, 18, -30]
    await _fill_student_pool(p_best_offset_prefetch_env, teacher, anchor, offsets)
    teacher.begin_phase()
    banks = BankHitChecker(p_best_offset_prefetch_env.coverage, offsets)
    probe = 0x6001F
    predecessors = [probe - offset for offset in offsets]
    threshold = 1024

    # Seed one known predecessor per bank in the same page. A repeated probe
    # then has one independently predicted hit per bank on every query.
    for visit in range(TRAIN_HISTORY_BUDGET):
        block = predecessors[visit] if visit < len(predecessors) else probe
        accepted = await _checked_train(p_best_offset_prefetch_env, teacher, f"wide-count-{visit}", block)
        consumed = await p_best_offset_prefetch_env.step()
        updated = await p_best_offset_prefetch_env.step()
        banks.check(accepted, consumed, updated)
        teacher.check(consumed)
        teacher.check(updated)
        if visit == len(predecessors) + threshold - 1:
            assert all(consumed.after.probes[f"bank_count_{bank}"] >= threshold for bank in range(8))
        capture = await p_best_offset_prefetch_env.step()
        teacher.check(capture)
        cleanup = await p_best_offset_prefetch_env.step()
        teacher.check(cleanup)
        if teacher.closed_phase:
            assert visit >= len(predecessors) + threshold - 1
            state = cleanup.after.probes
            for bank, offset in enumerate(offsets):
                carried = cleanup.before.probes[f"bank_count_{bank}"] if teacher.pool[bank] == offset else 0
                assert state[f"previous_cov_{bank}"] == carried
                assert state[f"bank_count_{bank}"] == 0
                assert state[f"bank_rows_{bank}"] == 0
            break

    assert teacher.closed_phase
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    banks.finish()
    teacher.finish()


BANK_PAGES = (0, 2, 4, 6, 8, 10, 12, 18)
CONFIDENCE_OFFSETS = (4, 25, 8, 27, -16, -32, 18, -30)
NORMALIZATION = (20, 18, 80, 16, 14, 1, 12, 10)


async def _bank_history_phase(p_best_offset_prefetch_env, teacher, anchor, winner, counts, phase, *, reset_at_capture=False):
    old_pool = tuple(teacher.pool)
    banks = BankHitChecker(p_best_offset_prefetch_env.coverage, old_pool)
    teacher.begin_phase(bank_history=banks)

    inputs = []
    for page, offset, hits in zip(BANK_PAGES, old_pool, counts, strict=True):
        probe = 0x60000 + 64 * page + (31 if offset < 0 else 32)
        predecessor = probe - offset
        assert probe // 64 == predecessor // 64
        inputs.append((predecessor, offset))
        inputs.extend([(probe, offset)] * hits)

    miss = 0x70400
    accepted_prefix = 0
    for visit in range(TRAIN_HISTORY_BUDGET):
        candidate = teacher.CANDIDATES[visit % len(teacher.CANDIDATES)]
        block = miss
        sending_history = False
        if accepted_prefix < len(inputs):
            pending, excluded = inputs[accepted_prefix]
            if candidate != excluded:
                block = pending
                sending_history = True
        elif candidate == winner:
            block = anchor + winner

        accepted = await _checked_train(p_best_offset_prefetch_env, teacher, f"{phase}-visit-{visit}", block)
        assert accepted.before.edge.train_block == block
        if sending_history:
            accepted_prefix += 1

        consumed = await p_best_offset_prefetch_env.step()
        teacher.check(consumed)
        written = await p_best_offset_prefetch_env.step()
        commit_during_consume = teacher.committed
        if commit_during_consume:
            assert block == miss and accepted_prefix == len(inputs)
        # The independent teacher accumulator decides whether E+2 falls on
        # the clear edge. Bank data, masks, hits and enables are compared separately.
        banks.check(accepted, consumed, written, terminal_clear=commit_during_consume)
        teacher.check(written)
        if reset_at_capture and teacher.committed:
            capture = written
            if not commit_during_consume:
                capture = await p_best_offset_prefetch_env.step()
                teacher.check(capture)
            assert capture.after.probes["student_capture"]
            await _check_student_reset(p_best_offset_prefetch_env, teacher)
            return None
        following = await p_best_offset_prefetch_env.step()
        teacher.check(following)
        idle_tail = await p_best_offset_prefetch_env.step()
        teacher.check(idle_tail)
        if teacher.closed_phase:
            capture, cleanup = (written, following) if commit_during_consume else (following, idle_tail)
            break

    assert teacher.closed_phase and teacher.published_offset == winner
    assert accepted_prefix == len(inputs)
    assert tuple(banks.counts) == counts
    assert capture.after.probes["student_end_count"] == banks.train_count == visit + 1
    assert cleanup.before.edge.cycle == capture.before.edge.cycle + 1
    ranks = tuple(capture.after.probes[f"rank_{name}"] for name in teacher.ORDERS)
    assert counts[ranks[0]] == max(counts) and counts[ranks[1]] == min(counts)
    assert tuple(cleanup.before.probes[f"bank_count_{bank}"] for bank in range(8)) == counts
    for bank, count in enumerate(counts):
        assert not cleanup.before.probes[f"bank_{bank}_write"]
        carried = count if old_pool[bank] == teacher.pool[bank] else 0
        assert cleanup.after.probes[f"previous_cov_{bank}"] == carried
        assert cleanup.after.probes[f"bank_count_{bank}"] == 0
        assert cleanup.after.probes[f"bank_rows_{bank}"] == 0
    assert not cleanup.after.probes["query_valid"]
    await _checked_idle(p_best_offset_prefetch_env, teacher, 2)
    banks.finish()
    return ranks, cleanup.after


async def _check_student_reset(p_best_offset_prefetch_env, teacher):
    released = await p_best_offset_prefetch_env.reset()
    teacher.check_reset(p_best_offset_prefetch_env.reset_edge.before)
    teacher.check_reset(p_best_offset_prefetch_env.reset_edge.after)
    teacher.check_reset(released)
    fresh = TeacherPhaseChecker(p_best_offset_prefetch_env.coverage, released)
    for _ in range(3):
        sample = await p_best_offset_prefetch_env.step(control=SILENT, req_ready=True)
        fresh.check(sample)
        p = sample.after.probes
        assert not p["query_valid"] and not p["student_enable"] and not p["student_capture"]
        assert not any(p[f"bank_{bank}_write"] or p[f"bank_rows_{bank}"] for bank in range(8))


@pytest.mark.scenario("S-STUD-QUERY", "S-STUD-RANK", "S-STUD-SELECT")
@pytest.mark.parametrize(("offsets", "lengths"), [
    (CONFIDENCE_OFFSETS, (640, 7, 13, 128, 17, 256, 25, 29)),
    ((8, 25, 4, 27, -16, -30, 18, -32), (5, 512, 256, 11, 15, 19, 512, 3)),
], ids=["left", "right"])
async def test_student_rank_distinguishes_bank_histories(p_best_offset_prefetch_env, offsets, lengths):
    p_best_offset_prefetch_env.observe(**(TeacherPhaseChecker.PROBES | BankHitChecker.PROBES))
    teacher = TeacherPhaseChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_idle(p_best_offset_prefetch_env, teacher, RRT_ROWS, control=SILENT, req_ready=True)
    anchor = 0x12360
    await _fill_student_pool(p_best_offset_prefetch_env, teacher, anchor, list(offsets))
    p_best_offset_prefetch_env.observe(**TeacherPhaseChecker.SELECTOR_PROBES)

    await _bank_history_phase(p_best_offset_prefetch_env, teacher, anchor, 25, lengths, "bank-history-match")
    assert tuple(teacher.pool) == offsets
    ranks, cleanup = await _bank_history_phase(p_best_offset_prefetch_env, teacher, anchor, 10, tuple(range(1, 9)),
                                              "bank-history-replacement")
    assert teacher.pool[ranks[2]] == 10 and len(set(teacher.pool)) == 8
    if offsets[-1] == -32:
        assert ranks[0] == ranks[2] == 7
        assert cleanup.probes["selected_offset"] == (-32 % 128)
        assert cleanup.probes["pool_conf_7"] == cleanup.probes["previous_cov_7"] == 0
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    teacher.finish()


@pytest.mark.scenario("S-STUD-QUERY", "S-STUD-RANK", "S-STUD-SELECT")
@pytest.mark.parametrize(("loser", "counts"), [
    (0, (1, 80, 50, 40, 30, 20, 10, 5)),
    (3, (50, 80, 40, 1, 30, 20, 10, 5)),
    (4, (50, 80, 40, 30, 1, 20, 10, 5)),
    (6, (50, 80, 40, 30, 20, 10, 1, 5)),
    (7, (50, 80, 40, 30, 20, 10, 5, 1)),
], ids=["V0", "V3", "V4", "V6", "V7"])
async def test_student_confidence_phase(p_best_offset_prefetch_env, loser, counts):
    p_best_offset_prefetch_env.observe(**(TeacherPhaseChecker.PROBES | BankHitChecker.PROBES))
    teacher = TeacherPhaseChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_idle(p_best_offset_prefetch_env, teacher, RRT_ROWS, control=SILENT, req_ready=True)
    anchor = 0x12360
    await _fill_student_pool(p_best_offset_prefetch_env, teacher, anchor, list(CONFIDENCE_OFFSETS))
    p_best_offset_prefetch_env.observe(**TeacherPhaseChecker.SELECTOR_PROBES)

    normalization_ranks, normalized = await _bank_history_phase(
        p_best_offset_prefetch_env, teacher, anchor, 25, NORMALIZATION, "confidence-normalize",
    )
    assert normalization_ranks[:2] == (2, 5)
    assert tuple(normalized.probes[f"pool_conf_{bank}"] for bank in range(8)) == (0, 0, 1, 0, 0, 3, 0, 0)
    ranks, selected = await _bank_history_phase(p_best_offset_prefetch_env, teacher, anchor, 25, counts, "confidence-target")
    assert ranks == (1, loser, 5)
    assert tuple(teacher.pool) == CONFIDENCE_OFFSETS
    wanted = tuple(3 if bank == loser else int(bank == 1) for bank in range(8))
    assert tuple(selected.probes[f"pool_conf_{bank}"] for bank in range(8)) == wanted
    assert selected.probes["selected_offset"] == 25 and selected.probes["student_enable"]
    teacher.finish()

    if loser == 0:
        with pytest.raises(ValueError, match="reserved student confidence"):
            decode_student_confidence(0b10)
        accepted = await _checked_train(p_best_offset_prefetch_env, teacher, "reset-training-query", anchor)
        assert accepted.after.probes["query_valid"]
        await _check_student_reset(p_best_offset_prefetch_env, teacher)
    elif loser == 3:
        # With a warm pool, reset after T+1 capture and before the T+2 write.
        await _bank_history_phase(
            p_best_offset_prefetch_env, teacher, anchor, 25, (0,) * 8, "reset-pending-phase", reset_at_capture=True,
        )

    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)


@pytest.mark.scenario("S-STUD-QUERY", "S-STUD-RANK", "S-STUD-SELECT")
async def test_student_confidence_transport(p_best_offset_prefetch_env):
    v3_counts = (50, 80, 40, 1, 30, 20, 10, 5)
    transport_counts = (50, 40, 30, 80, 20, 10, 5, 1)
    normalized_confidence = (0, 0, 1, 0, 0, -1, 0, 0)
    v3_operands = tuple(
        StudentSlot(offset, confidence, current, previous)
        for offset, confidence, current, previous in zip(
            CONFIDENCE_OFFSETS, normalized_confidence, v3_counts, NORMALIZATION, strict=True,
        )
    )
    v3_ranks = tuple(student_rank(v3_operands, order) for order in TeacherPhaseChecker.ORDERS)
    old_pool = student_phase_update(v3_operands, v3_ranks, teacher_offset=25)
    operands = tuple(
        replace(slot, current=count)
        for slot, count in zip(old_pool, transport_counts, strict=True)
    )
    pair_winner = student_rank(operands, "best", (2, 3))
    left_winner = student_rank(operands, "best", range(4))
    expected_ranks = tuple(student_rank(operands, order) for order in TeacherPhaseChecker.ORDERS)
    new_pool = student_phase_update(operands, expected_ranks, teacher_offset=25)
    assert v3_ranks == (1, 3, 5)
    assert student_rank(v3_operands, "best", (2, 3)) == 2
    assert operands[3].confidence == -1 < operands[2].confidence
    assert operands[3].current > operands[2].current
    assert pair_winner == left_winner == 3 and expected_ranks == (3, 7, 3)

    p_best_offset_prefetch_env.observe(**(TeacherPhaseChecker.PROBES | BankHitChecker.PROBES))
    teacher = TeacherPhaseChecker(p_best_offset_prefetch_env.coverage, await p_best_offset_prefetch_env.reset())
    await _checked_idle(p_best_offset_prefetch_env, teacher, RRT_ROWS, control=SILENT, req_ready=True)
    anchor = 0x12360
    await _fill_student_pool(p_best_offset_prefetch_env, teacher, anchor, list(CONFIDENCE_OFFSETS))
    p_best_offset_prefetch_env.observe(**TeacherPhaseChecker.SELECTOR_PROBES)

    ranks, normalized = await _bank_history_phase(
        p_best_offset_prefetch_env, teacher, anchor, 25, NORMALIZATION, "transport-normalize",
    )
    assert ranks[:2] == (2, 5)
    assert tuple(
        decode_student_confidence(normalized.probes[f"pool_conf_{bank}"]) for bank in range(8)
    ) == normalized_confidence

    ranks, control = await _bank_history_phase(p_best_offset_prefetch_env, teacher, anchor, 25, v3_counts, "transport-v3")
    assert ranks == v3_ranks
    assert (control.probes["best_4_index"], control.probes["best_4_conf"]) == (2, 1)
    assert decode_student_confidence(control.probes["pool_conf_3"]) == old_pool[3].confidence

    ranks, cleanup = await _bank_history_phase(
        p_best_offset_prefetch_env, teacher, anchor, 25, transport_counts, "transport-next-phase",
    )
    assert ranks == expected_ranks
    assert tuple(teacher.pool) == CONFIDENCE_OFFSETS
    probes = cleanup.probes
    # At T+2 both tree levels still carry the ranking generation from before
    # the overwrite. The checker also tracks the separate T+3 and T+4 updates.
    for index, winner in ((4, pair_winner), (13, left_winner)):
        assert (
            probes[f"best_{index}_index"],
            decode_student_confidence(probes[f"best_{index}_conf"]),
            probes[f"best_{index}_cov"],
        ) == (winner, operands[winner].confidence, operands[winner].current)
    assert tuple(
        decode_student_confidence(probes[f"pool_conf_{bank}"]) for bank in range(8)
    ) == tuple(slot.confidence for slot in new_pool)
    assert probes["selected_offset"] == new_pool[pair_winner].offset and probes["student_enable"]

    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=0)
    teacher.finish()
