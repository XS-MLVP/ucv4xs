"""Stage 10 hand vectors on the production model/checker, with no native DUT.

Synthetic observations below encode the independent fixed answers. Mutations
change one expected rule while replaying exactly the same observations.
"""

from dataclasses import replace
from types import MappingProxyType

import pytest

from suites.cache.l2.testbenches.sink_c.env.coverage_snapshot import PIN_WIDTHS, TASK_FIELDS, Edge, Pins
from suites.cache.l2.testbenches.sink_c.env.model import ReadExpectation
from suites.cache.l2.testbenches.sink_c.env.transactions import CBeat, MshrLevel, Offer, Refill, Task, mshr_pins

pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

_REL = CBeat(6, 1, 6, 0x2A, 0x48D5500, 0, 0)
_A = CBeat(7, 1, 6, 0x40, 0x48D5500, 0x12, 0)
_B = CBeat(7, 1, 6, 0x41, 0x48D5600, 0x34, 0)
_PACKED = (0xA5 << 256) | 0x12  # Fixed M10-PACK/PIPE A word, independent of model.
_RELEASE_DATA = "io_releaseBufWrite_bits_data_data"
_REFILL_DATA = "io_refillBufWrite_bits_data_data"


def _task_pins(*, opcode=6, source=0x2A, slot=0, set_index=0x155):
    # 86 zero sidebands and the 12 explicit values from stage 9 / CP-SC-FIELDS.
    payload = dict.fromkeys(TASK_FIELDS, 0) | dict(
        channel=4, tag=0x123, set=set_index, off=0, opcode=opcode, param=1,
        size=6, sourceId=source, bufIdx=slot, wayMask=255, corrupt=0, denied=0,
    )
    return {"io_task_valid": 1} | {f"io_task_bits_{key}": val for key, val in payload.items()}


def _pins(**values):
    # Deliberately nonzero residues when those buses are outside their window.
    return Pins(dict.fromkeys(PIN_WIDTHS, 0) | {
        "io_c_ready": 1,
        "io_task_bits_sourceId": 0xFF,
        _RELEASE_DATA: 0xDEAD,
        "io_refillBufWrite_bits_id": 0xFE,
        _REFILL_DATA: 0xBEEF,
        "io_bufResp_data_0": 0xC1,
        "io_bufResp_data_1": 0xC2,
    } | values)


def _vector(checker, cycle, *, offer=None, selected=None, ready=False, mshr=None,
            refill=None, pre=None, post=None, resample=None, accept_c=True):
    # Plans feed prepare before the fixed observation goes to observe.
    expected = checker.prepare(cycle, offer=offer, selected=selected,
                               task_ready=ready, mshr=mshr, refill=refill)
    driven = {"io_task_ready": int(ready)} | mshr_pins(mshr)
    if offer is not None:
        driven |= offer.beat.pins()
    before = _pins(**(driven | {"io_c_ready": int(accept_c)} | (pre or {})))
    after = _pins(**(dict(before.values) | {"clock": 1} | (post or {})))
    changed = None if resample is None else _pins(**(dict(after.values) | resample))
    return expected, Edge(cycle, before, after, changed)


def _play(checker, cycle, *, offer=None, selected=None, **vector):
    expected, edge = _vector(checker, cycle, offer=offer, selected=selected, **vector)
    checker.observe(edge, offer=offer, selected=selected, expected=expected)
    return expected


def _reject(checker, sample, rule, edge, wrong, label, uid, *, selected=None, offer=None):
    context = (label, edge.cycle, uid)
    board = checker._scoreboard
    before = board.status
    progress = {key: checker.progress(key[1], key[0]) for key in checker.records}
    with pytest.raises(AssertionError) as caught:
        checker.observe(edge, offer=offer, selected=selected, expected=wrong)
    error = caught.value
    assert tuple(error.expected) == tuple(error.actual) == (context,)
    assert error.expected[context] != error.actual[context]
    assert error.status.failed == before.failed + 1 == 1
    assert {key: checker.progress(key[1], key[0]) for key in checker.records} == progress
    details = getattr(error, "differences", ())
    return f"{sample} {rule}: {context!r}; {details!r}"


def _task_variant(expected, **changes):
    return replace(expected, task_payload=MappingProxyType(dict(expected.task_payload) | changes))


@pytest.mark.parametrize("rule", ["fixed", "source-is-slot", "live-C", "64-unit-set", "bit6-in-off"])
async def test_release_identity_and_coordinates(sink_c_reference_model, rule, record_property):
    checker = sink_c_reference_model
    assert checker.generation == 0 and not checker.records and checker._scoreboard.status.checked == 0
    assert checker._scoreboard.status.failed == 0
    # The bit-6 variant replays the same fixed projection for a fresh UID.
    first = replace(_REL, address=0x48D5540) if rule == "bit6-in-off" else _REL
    _play(checker, 1, offer=Offer("release-one", first, last=True))
    task = Task("release-one", 0, first)
    expected, edge = _vector(checker, 2, selected=task, ready=True, pre=_task_pins())
    assert len(expected.task_payload) == 98 and expected.next_read is None
    with pytest.raises(TypeError):
        expected.task_payload["sourceId"] = 0
    changes = {
        "source-is-slot": {"sourceId": 0},
        "live-C": {"opcode": 0, "param": 0, "size": 0, "sourceId": 0, "tag": 0, "set": 0},
        "64-unit-set": {"set": 0x154},
        "bit6-in-off": {"off": 0x40},
    }
    if rule in changes:
        sample = "M10-COORD" if rule in {"64-unit-set", "bit6-in-off"} else "M10-REL1"
        record_property("modelcheck_rejected", _reject(
            checker, sample, rule, edge, _task_variant(expected, **changes[rule]),
            "T.payload", (0, task.uid), selected=task,
        ))
    checker.observe(edge, offer=None, selected=task, expected=expected)
    assert checker.progress(task.uid, 0).accepted == (1,)
    assert checker.progress(task.uid, 0).task_accepted == 2
    assert checker.progress(task.uid, 0).completed
    _play(checker, 3, ready=True)  # M10-REL1 E3: no repeat, same ready.
    checker.finish(observe_cycles=1)


@pytest.mark.parametrize("rule", ["fixed", "source-dedup", "old-descriptor"])
async def test_slot_and_source_reuse(sink_c_reference_model, rule, record_property):
    checker = sink_c_reference_model
    first = Task("release-one", 0, _REL)
    later = Task("release-next", 0, replace(_REL, address=0x48D5600))
    _play(checker, 1, offer=Offer(first.uid, first.last_beat, True))
    _play(checker, 2, selected=first, ready=True, pre=_task_pins())
    _play(checker, 3, offer=Offer(later.uid, later.last_beat, True))
    expected, edge = _vector(checker, 4, selected=later, ready=True, pre=_task_pins(set_index=0x156))
    if rule != "fixed":
        wrong = (replace(expected, task_payload=None, task_accept=False) if rule == "source-dedup"
                 else _task_variant(expected, set=0x155))
        label = "T.valid" if rule == "source-dedup" else "T.payload"
        record_property("modelcheck_rejected", _reject(
            checker, "M10-REUSE", rule, edge, wrong, label, (0, later.uid), selected=later,
        ))
    checker.observe(edge, offer=None, selected=later, expected=expected)
    for uid, c, t in ((first.uid, 1, 2), (later.uid, 3, 4)):
        state = checker.progress(uid, 0)
        assert state.accepted == (c,) and state.task_accepted == t and state.completed
    _play(checker, 5, ready=True)
    checker.finish(observe_cycles=1)


@pytest.mark.parametrize("rule", ["adjacent", "bubble", "reverse-halves", "32-bit-span", "late-last"])
async def test_release_packing_and_probe_phase(sink_c_reference_model, rule, record_property):
    checker = sink_c_reference_model
    low = CBeat(5, 0, 6, 0x31, 0x48D5500, 0x12, 1)
    high = replace(low, data=0xA5)
    probe = dict(io_resp_valid=1, io_resp_set=0x155, io_resp_tag=0x123,
                 io_resp_respInfo_opcode=5, io_resp_respInfo_param=0, io_resp_respInfo_last=0,
                 io_resp_respInfo_denied=0, io_resp_respInfo_corrupt=1)
    # At E1 post, last/read residues can differ with no additional N- notice.
    _play(checker, 1, offer=Offer("pack", low, False), pre=probe,
          post={"io_resp_respInfo_last": 1})
    cycle = 2 if rule == "adjacent" else 3
    if cycle == 3:
        _play(checker, 2)
    offer = Offer("pack", high, True)
    expected, edge = _vector(checker, cycle, offer=offer, pre=probe | {
        "io_resp_respInfo_last": 1, "io_releaseBufWrite_valid": 1, _RELEASE_DATA: _PACKED,
    }, post={"io_resp_respInfo_last": 0, "io_releaseBufWrite_valid": 0})
    if rule in {"reverse-halves", "32-bit-span", "late-last"}:
        if rule == "late-last":
            wrong = replace(expected, probe=dict(expected.probe) | {"respInfo_last": 0})
            label = "probe.payload"
        else:
            word = (0x12 << 256) | 0xA5 if rule == "reverse-halves" else (0xA5 << 32) | 0x12
            wrong, label = replace(expected, release_word=word), "release.data"
        record_property("modelcheck_rejected", _reject(
            checker, "M10-PACK", rule, edge, wrong, label, (0, "pack"), offer=offer,
        ))
    checker.observe(edge, offer=offer, selected=None, expected=expected)
    state = checker.progress("pack", 0)
    assert state.accepted == state.probe_notices == (1, cycle)
    assert state.release_notice == cycle and state.task_accepted is None and state.completed
    _play(checker, cycle + 1)
    checker.finish(observe_cycles=1)


def _read(lo, hi):
    return {"io_bufResp_data_0": lo, "io_bufResp_data_1": hi}


def _two_beats(checker, start, uid, low, high_data, **competing):
    high = replace(low, data=high_data)
    _play(checker, start, offer=Offer(uid, low, False), **competing)
    _play(checker, start + 1, offer=Offer(uid, high, True), **competing)
    return high


def _assert_read(expected, fixed):
    assert expected.next_read == fixed, f"read schedule: {expected.next_read!r} != {fixed!r}"


@pytest.mark.parametrize("rule", ["fixed", "read-at-E", "read-current-task", "swap-read-halves",
                                  "missing-read", "missing-tail"])
async def test_pipelined_read_windows(sink_c_reference_model, rule, record_property):
    checker = sink_c_reference_model
    a = Task("A", 0, _two_beats(checker, 1, "A", _A, 0xA5))
    a_pins = _task_pins(opcode=7, source=0x40)
    b = Task("B", 1, _two_beats(checker, 3, "B", _B, 0xB6, selected=a, pre=a_pins))
    b_pins = _task_pins(opcode=7, source=0x41, slot=1, set_index=0x156)
    expected, edge = _vector(checker, 5, selected=a, ready=True, pre=a_pins)
    due_a = ReadExpectation((0, "A"), 6, (0x12, 0xA5))
    if rule == "read-at-E":
        with pytest.raises(AssertionError, match="read schedule") as caught:
            _assert_read(replace(expected, next_read=replace(due_a, cycle=5)), due_a)
        record_property("modelcheck_rejected", f"M10-PIPE E5 prepare schedules E6+: {caught.value}")
    _assert_read(expected, due_a)
    if rule in {"read-current-task", "swap-read-halves"}:
        # Replace the queued expected data at E5, then use the real E6 compare.
        wrong_halves = (0x34, 0xB6) if rule == "read-current-task" else (0xA5, 0x12)
        expected = replace(expected, next_read=replace(due_a, halves=wrong_halves))
    checker.observe(edge, offer=None, selected=a, expected=expected)
    assert checker.progress("A", 0).read_observed is None  # E5+ is outside the read window.
    expected, edge = _vector(checker, 6, selected=b, ready=True, pre=b_pins, post=_read(0x12, 0xA5))
    _assert_read(expected, ReadExpectation((0, "B"), 7, (0x34, 0xB6)))
    if rule in {"read-current-task", "swap-read-halves"}:
        record_property("modelcheck_rejected", _reject(
            checker, "M10-PIPE", rule, edge, expected, "read.E+1", (0, "A"), selected=b,
        ))
        assert checker.progress("B", 0).task_accepted is None
        return
    checker.observe(edge, offer=None, selected=b, expected=expected)
    assert checker.progress("A", 0).read_observed == 6
    if rule == "missing-read":
        with pytest.raises(AssertionError, match=r"reads=\{7: \(0, 'B'\)\}$") as caught:
            checker.finish(observe_cycles=1)
        record_property("modelcheck_rejected", f"M10-PIPE finish after E6: {caught.value}")
    _play(checker, 7, post=_read(0x34, 0xB6))
    for uid, accepted, task, read in (("A", (1, 2), 5, 6), ("B", (3, 4), 6, 7)):
        state = checker.progress(uid, 0)
        assert state.accepted == accepted and state.task_accepted == task
        assert state.read_observed == read and state.completed and not state.cancelled
    if rule == "missing-tail":
        with pytest.raises(AssertionError, match="SinkC quiet tail: expected 1 checked edges, observed 0") as caught:
            checker.finish(observe_cycles=1)
        record_property("modelcheck_rejected", f"M10-PIPE finish after E7: {caught.value}")
    _play(checker, 8)
    checker.finish(observe_cycles=1)


@pytest.mark.parametrize("rule", ["lane-zero", "block-miss", "write-on-wait", "cached-row",
                                  "zero-is-absent", "live-resample"])
async def test_refill_accept_and_resample(sink_c_reference_model, rule, record_property):
    checker = sink_c_reference_model
    task = Task("A", 0, _two_beats(checker, 1, "A", _A, 0xA5))
    task_pins = _task_pins(opcode=7, source=0x40)
    wait_row = MshrLevel(15, 1, 1, 0x155, 0x123)
    expected, edge = _vector(checker, 3, selected=task, mshr=wait_row, pre=task_pins)
    assert expected.next_read is None
    if rule == "write-on-wait":
        record_property("modelcheck_rejected", _reject(
            checker, "M10-M0", rule, edge, replace(expected, refill_lane=15, refill_word=_PACKED),
            "refill.valid", (0, "A"), selected=task,
        ))
    checker.observe(edge, offer=None, selected=task, expected=expected)
    assert checker.progress("A", 0).task_accepted is None

    block_refill = int(rule != "block-miss")
    accept_row = MshrLevel(0, 1, block_refill, 0x155, 0x123)
    live_row = MshrLevel(3, 1, 1, 0x155, 0x123)
    # Lane zero is a valid ID. On the miss, E+ retains deliberately dirty data/ID.
    refill = Refill("A", 0) if block_refill else None
    write = {"io_refillBufWrite_valid": 1, "io_refillBufWrite_bits_id": 0,
             _REFILL_DATA: _PACKED} if block_refill else {}
    expected, edge = _vector(checker, 4, selected=task, ready=True, mshr=accept_row,
                             refill=refill, pre=task_pins, post=write, resample=mshr_pins(live_row))
    assert edge.pre.mshr(0) == (1, block_refill, 0x155, 0x123)
    assert edge.post_mshr_change.mshr(3) == (1, 1, 0x155, 0x123)
    if rule in {"cached-row", "zero-is-absent"}:
        lane, label = (15, "refill.id") if rule == "cached-row" else (None, "refill.valid")
        record_property("modelcheck_rejected", _reject(
            checker, "M10-M0", rule, edge, replace(expected, refill_lane=lane),
            label, (0, "A"), selected=task,
        ))
    elif rule == "live-resample":
        # An E+ re-lookup can affect only the resample boundary, after E+ passes.
        live = _pins(**(dict(edge.post_mshr_change.values) | {"io_refillBufWrite_bits_id": 3}))
        record_property("modelcheck_rejected", _reject(
            checker, "M10-M0", rule, replace(edge, post_mshr_change=live), expected,
            "refill.resample.id", (0, "A"), selected=task,
        ))
    checker.observe(edge, offer=None, selected=task, expected=expected)
    assert checker.progress("A", 0).refill_notice == (4 if block_refill else None)
    _play(checker, 5, post=_read(0x12, 0xA5))
    assert checker.progress("A", 0).read_observed == 5
    _play(checker, 6)
    checker.finish(observe_cycles=1)


@pytest.mark.parametrize("rule", ["fixed", "cross-generation-read"])
async def test_reset_generation(sink_c_reference_model, rule, record_property):
    checker = sink_c_reference_model
    task_pins = _task_pins(opcode=7, source=0x40)
    old = Task("A", 0, _two_beats(checker, 1, "A", _A, 0xA5))
    handoff = _play(checker, 3, selected=old, ready=True, pre=task_pins)
    _assert_read(handoff, ReadExpectation((0, "A"), 4, (0x12, 0xA5)))
    # Quiet E4 reset covers both images, bypasses the due read, then cancels.
    checker.reset(_pins(reset=1), 4)
    checker.reset(_pins(reset=1, clock=1), 4)
    checker.cancel()
    old_progress = checker.progress("A", 0)
    assert checker.generation == 1
    assert old_progress.accepted == (1, 2) and old_progress.task_accepted == 3
    assert old_progress.cancelled and not old_progress.completed and old_progress.read_observed is None
    with pytest.raises(KeyError):
        checker.progress("A", 1)
    # A leaked due E4 obligation must block finish even after a checked quiet E5.
    _play(checker, 5)
    checker.finish(observe_cycles=1)

    new = Task("A", 0, _two_beats(checker, 6, "A", replace(_A, data=0x34), 0xB6))
    expected, edge = _vector(checker, 8, selected=new, ready=True, pre=task_pins)
    _assert_read(expected, ReadExpectation((1, "A"), 9, (0x34, 0xB6)))
    if rule == "cross-generation-read":
        # Frozen wrong rule: key the read cache by text UID and reuse A's old data.
        expected = replace(expected, next_read=replace(handoff.next_read, cycle=9))
    checker.observe(edge, offer=None, selected=new, expected=expected)
    expected, edge = _vector(checker, 9, post=_read(0x34, 0xB6))
    if rule == "cross-generation-read":
        record_property("modelcheck_rejected", _reject(
            checker, "M10-GEN", rule, edge, expected, "read.E+1", (0, "A"),
        ))
        assert checker.progress("A", 0) == old_progress
        assert checker.progress("A", 1).read_observed is None
        return
    checker.observe(edge, offer=None, selected=None, expected=expected)
    assert checker.progress("A", 0) == old_progress
    current = checker.progress("A", 1)
    assert current.accepted == (6, 7) and current.task_accepted == 8
    assert current.read_observed == 9 and current.completed and not current.cancelled
    _play(checker, 10)
    checker.finish(observe_cycles=1)


class _InjectedModelFailure(RuntimeError):
    pass


@pytest.mark.parametrize("failure", [False, True], ids=["normal", "exception"])
async def test_model_session_cleanup(sink_c_model_session, failure, record_property):
    async def exercise_session():
        nonlocal checker, scoreboard
        async with sink_c_model_session() as checker:
            scoreboard = checker._scoreboard
            task = Task("A", 0, _two_beats(checker, 1, "A", _A, 0xA5))
            _play(checker, 3, selected=task, ready=True, pre=_task_pins(opcode=7, source=0x40))
            if failure:
                assert checker._reads[4] == ReadExpectation((0, "A"), 4, (0x12, 0xA5))
                raise injected
            _play(checker, 4, post=_read(0x12, 0xA5))
            _play(checker, 5)
            checker.finish(observe_cycles=1)

    checker = scoreboard = None
    injected = _InjectedModelFailure("exception with E4 read outstanding")
    if failure:
        with pytest.raises(_InjectedModelFailure) as caught:
            await exercise_session()
        assert caught.value is injected
        assert not getattr(injected, "__notes__", ())
    else:
        await exercise_session()

    assert scoreboard._closed and scoreboard.status.checked > 0
    assert checker.generation == 1 and not checker.records and not checker._reads
    assert checker._held is checker._partial is None and checker._quiet_streak == 0
    async with sink_c_model_session() as fresh:
        assert fresh is not checker and fresh._scoreboard is not scoreboard
        assert fresh.generation == 0 and not fresh.records and not fresh._reads
        assert fresh._scoreboard.status.checked == fresh._scoreboard.status.failed == 0
    exit_path = "exception with due read" if failure else "normal finish"
    record_property("modelcheck_cleanup", f"{exit_path}, scoreboard closed, ledger cleared, fresh generation 0")
