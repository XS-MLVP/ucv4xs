"""Native controls for the SinkC observation and comparison chain."""

from types import SimpleNamespace

import pytest

from suites.cache.l2.testbenches.sink_c.env import SinkCEnvironment
from suites.cache.l2.testbenches.sink_c.env.clock_backend import SinkCClockBackend
from suites.cache.l2.testbenches.sink_c.env.coverage_snapshot import Pins
from suites.cache.l2.testbenches.sink_c.env.transactions import CBeat, MshrLevel, Offer, Refill, Task

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


async def test_quiet_edge(sink_c_env):
    edge = await sink_c_env.cycle()
    assert edge.cycle == 1
    assert len(edge.pre.values) == len(edge.post.values) == 190
    sink_c_env.finish()


_TASK_LOW = (1 << 255) | 0x1234
_TASK_HIGH = (1 << 197) | 0x5678
_RELEASE_LOW = (1 << 230) | 0x9ABC
_RELEASE_HIGH = (1 << 254) | 0xDEF0
_REFILL_ID = "io_refillBufWrite_bits_id"
_REFILL_DATA = "io_refillBufWrite_bits_data_data"


async def _before_overlap(sink_c_env):
    # O1/O2/O3 from the verification spec. One pending task means slot 0
    # needs no arbiter model. The two messages are stable and noninterleaved.
    task_low = CBeat(7, 0, 6, 0x30, (0xA5 << 18) | (0x155 << 8), _TASK_LOW, 0)
    task_high = CBeat(7, 0, 6, 0x30, task_low.address, _TASK_HIGH, 0)
    release_low = CBeat(5, 0, 6, 0x41, 0x24 << 18, _RELEASE_LOW, 0)
    release_high = CBeat(5, 0, 6, 0x41, release_low.address, _RELEASE_HIGH, 0)
    task = Task("refill", 0, task_high)
    await sink_c_env.cycle(offer=Offer(task.uid, task_low, last=False))
    first = sink_c_env.progress(task.uid)
    assert first.offered == first.accepted == (1,)
    assert first.task_accepted is None and not first.completed
    await sink_c_env.cycle(offer=Offer(task.uid, task_high, last=True))
    assert first.accepted == (1,)  # A snapshot, not a mutable ledger view.
    hit = MshrLevel(9, 1, 1, 0x155, 0xA5)
    waiting = await sink_c_env.cycle(offer=Offer("release", release_low, last=False), selected=task, mshr=hit)
    assert waiting.cycle == 3
    assert waiting.pre.accepts_c and waiting.pre["io_task_valid"] and not waiting.pre.accepts_task
    assert waiting.pre["io_resp_valid"] == 1 and waiting.pre["io_releaseBufWrite_valid"] == 0
    assert waiting.post["io_refillBufWrite_valid"] == 0
    return dict(offer=Offer("release", release_high, last=True), task_ready=True, selected=task,
                mshr=hit, refill=Refill(task.uid, 9), post_mshr=MshrLevel(3, 1, 1, 0x155, 0xA5))


async def _overlap(sink_c_env, plan):
    edge = await sink_c_env.cycle(**plan)
    assert edge.cycle == 4
    assert (edge.pre["clock"], edge.post["clock"], edge.post_mshr_change["clock"]) == (0, 1, 1)
    assert edge.pre.accepts_c and edge.pre.accepts_task
    assert edge.pre["io_resp_valid"] == edge.pre["io_releaseBufWrite_valid"] == 1
    assert edge.pre["io_releaseBufWrite_bits_data_data"] == (_RELEASE_HIGH << 256) | _RELEASE_LOW
    assert edge.pre.mshr(9) == (1, 1, 0x155, 0xA5) and edge.pre.mshr(3) == (0, 0, 0, 0)
    assert edge.pre["io_refillBufWrite_valid"] == 0
    assert edge.post["io_refillBufWrite_valid"] == 1
    assert edge.post[_REFILL_ID] == 9
    assert edge.post[_REFILL_DATA] == (_TASK_HIGH << 256) | _TASK_LOW
    assert edge.post_mshr_change.mshr(9) == (0, 0, 0, 0)
    assert edge.post_mshr_change.mshr(3) == (1, 1, 0x155, 0xA5)
    assert edge.post_mshr_change["io_refillBufWrite_valid"] == 1
    assert edge.post_mshr_change[_REFILL_ID] == 9
    task = sink_c_env.progress("refill")
    assert task.accepted == (1, 2) and task.task_accepted == task.refill_notice == 4
    assert task.read_observed is None and not task.completed
    release = sink_c_env.progress("release")
    assert release.offered == release.accepted == release.probe_notices == (3, 4)
    assert release.release_notice == 4 and release.task_accepted is None and release.completed


async def _read_tail(sink_c_env):
    due = await sink_c_env.cycle()
    assert due.cycle == 5 and due.post.read_halves == (_TASK_LOW, _TASK_HIGH)
    assert due.post["io_refillBufWrite_valid"] == 0
    task = sink_c_env.progress("refill")
    assert task.read_observed == 5 and task.completed and not task.cancelled
    quiet = await sink_c_env.cycle()
    assert quiet.cycle == 6 and not quiet.pre.accepts_c and not quiet.pre.accepts_task
    assert quiet.pre["io_resp_valid"] == quiet.pre["io_releaseBufWrite_valid"] == 0
    assert quiet.post["io_refillBufWrite_valid"] == 0


async def test_overlap_and_completion(sink_c_env, sink_c_native_dut, record_property):
    plan = await _before_overlap(sink_c_env)
    await _overlap(sink_c_env, plan)
    await _read_tail(sink_c_env)
    clock = sink_c_native_dut.GetXClock()
    before_finish = clock.clk
    sink_c_env.finish()
    assert clock.clk == before_finish
    record_property("envcheck_checkpoint", "E4 N-/N+ and M resample, E5 read.E+1, E6 quiet, finish")


@pytest.mark.parametrize("fault", ["stale-sample", "refill-id", "missing-read", "missing-tail"])
async def test_overlap_rejects_one_error(sink_c_native_dut, monkeypatch, fault, record_property):
    sink_c_env = SinkCEnvironment(sink_c_native_dut)
    clock = sink_c_native_dut.GetXClock()
    reached = []
    injected = []
    with pytest.raises(AssertionError) as caught:
        async with sink_c_env.session(capture=False):
            plan = await _before_overlap(sink_c_env)
            reached.append("E3 waiting")
            if fault == "stale-sample":
                recv = sink_c_env._monitor.recv

                async def stale_sample():
                    transfer = await recv()
                    event = transfer.event
                    injected.append((event.tick, event.tick - 1))
                    return SimpleNamespace(
                        event=SimpleNamespace(tick=event.tick - 1, phase=event.phase),
                        value=transfer.value,
                    )

                monkeypatch.setattr(sink_c_env._monitor, "recv", stale_sample)
                await sink_c_env.cycle(**plan)
            elif fault == "refill-id":
                settled = sink_c_env._monitor.settled

                async def wrong_refill_id():
                    event, pins, slot2 = await settled()
                    if pins["clock"] == 1:
                        actual = pins[_REFILL_ID]
                        injected.append((actual, actual ^ 1))
                        pins = Pins(dict(pins.values) | {_REFILL_ID: actual ^ 1})
                    return event, pins, slot2

                monkeypatch.setattr(sink_c_env._monitor, "settled", wrong_refill_id)
                await sink_c_env.cycle(**plan)
            else:
                await _overlap(sink_c_env, plan)
                reached.append("E4 handoff")
                injected.append(clock.clk)
                if fault == "missing-tail":
                    await sink_c_env.cycle()  # Compare E5 read, but omit E6 quiet.
                    assert sink_c_env.progress("refill").completed
                    reached.append("E5 read")
                    injected[-1] = clock.clk
                # The session epilogue must reject the omitted check without stepping.
    error = caught.value
    assert reached[0] == "E3 waiting"
    assert error is sink_c_env._failure
    if fault == "stale-sample":
        assert len(injected) == 1 and injected[0][0] == injected[0][1] + 1
        assert str(error).startswith("edge 4: phase mismatch")
        checkpoint = "SinkCMonitor.edge E4"
    elif fault == "refill-id":
        assert injected == [(9, 8)]
        assert "refill.resample.id" in str(error) and "refill" in str(error)
        checkpoint = "SinkCChecker.observe refill.resample.id E4 UID (0, refill)"
    elif fault == "missing-read":
        assert reached == ["E3 waiting", "E4 handoff"] and injected == [clock.clk]
        assert str(error) == ("outstanding SinkC obligations: {"
                              "(0, 'refill'): {'offered': 2, 'accepted': 2, 'handoff': 4, 'read_due': 5}"
                              "}, reads={5: (0, 'refill')}")
        checkpoint = "SinkCChecker.finish E4 with read due E5"
    else:
        assert reached == ["E3 waiting", "E4 handoff", "E5 read"] and injected == [clock.clk]
        assert str(error) == "SinkC quiet tail: expected 1 checked edges, observed 0"
        checkpoint = "SinkCChecker.finish E5 without E6 quiet"
    assert not sink_c_env._active
    assert not getattr(error, "__notes__", [])
    record_property("envcheck_checkpoint", checkpoint)
    record_property("envcheck_first_error", str(error))
    record_property("envcheck_cleanup", "session closed with no secondary error")


class InjectedCloseError(RuntimeError):
    """An independent error reported after real backend cleanup."""


@pytest.mark.parametrize("fail_close", [False, True], ids=["clean-close", "close-error"])
async def test_reported_body_failure_survives_teardown(sink_c_native_dut, monkeypatch, fail_close, record_property):
    sink_c_env = SinkCEnvironment(sink_c_native_dut)
    real_close = SinkCClockBackend.close
    closed = []
    cleanup_error = InjectedCloseError("selftest backend close after native release")

    def close(backend):
        real_close(backend)
        closed.append(backend)
        if fail_close:
            raise cleanup_error

    monkeypatch.setattr(SinkCClockBackend, "close", close)
    session = sink_c_env.session(capture=False)
    await session.__aenter__()
    # Exercise the async fixture handoff. Pytest reports the body failure,
    # then resumes the yield fixture without injecting that exception.
    try:
        plan = await _before_overlap(sink_c_env)
        await _overlap(sink_c_env, plan)
        with pytest.raises(AssertionError, match=r"outstanding SinkC obligations") as first:
            sink_c_env.finish()
        sink_c_env.record_body_failure(first.value)
        assert first.value is sink_c_env._failure
    finally:
        if fail_close:
            with pytest.raises(InjectedCloseError, match=r"after native release") as cleanup:
                await session.__aexit__(None, None, None)
            assert cleanup.value is cleanup_error
        else:
            await session.__aexit__(None, None, None)
    assert len(closed) == 1 and sink_c_env._failure is first.value
    record_property("envcheck_first_error", str(first.value))
    record_property("envcheck_cleanup", str(cleanup_error) if fail_close else "backend closed once without error")


async def test_transaction_admission_before_drive(sink_c_env, sink_c_native_dut, record_property):
    clock = sink_c_native_dut.GetXClock()
    start = clock.clk
    fields = dict(opcode=7, param=1, size=6, source=0x2A, address=0x48D5500, data=1, corrupt=0)
    low = CBeat(**fields)
    with pytest.raises(TypeError, match="unexpected keyword argument 'mask'"):
        CBeat(**fields, mask=0)
    with pytest.raises(TypeError, match="missing .* 'corrupt'"):
        CBeat(**{key: value for key, value in fields.items() if key != "corrupt"})
    with pytest.raises(ValueError, match="unsigned 256-bit integer"):
        CBeat(**(fields | {"data": 1 << 256}))
    with pytest.raises(TypeError, match="unexpected keyword argument 'ready'"):
        await sink_c_env.cycle(ready=True)
    with pytest.raises(TypeError, match="cycle plan expected Offer"):
        await sink_c_env.cycle(offer=fields)
    with pytest.raises(ValueError, match="invalid first/last"):
        await sink_c_env.cycle(offer=Offer("short", CBeat(**(fields | {"size": 5})), last=True))
    with pytest.raises(ValueError, match="no matching pending input UID"):
        await sink_c_env.cycle(offer=Offer("early", low, last=False), selected=Task("early", 0, low))
    with pytest.raises(KeyError, match="early"):
        sink_c_env.progress("early")
    assert clock.clk == start

    first = await sink_c_env.cycle(offer=Offer("paired", low, last=False))
    assert first.cycle == 1 and first.pre.accepts_c
    start = clock.clk
    with pytest.raises(ValueError, match="interleaved C transaction"):
        await sink_c_env.cycle(offer=Offer("other", low, last=False))
    with pytest.raises(ValueError, match="controls changed"):
        await sink_c_env.cycle(offer=Offer("paired", CBeat(**(fields | {"source": 0x2B})), last=True))
    assert clock.clk == start
    assert sink_c_env.progress("paired").accepted == (1,)

    # No cancellation credit: close with the original UID, valid second beat and read.
    high = CBeat(**(fields | {"data": 1 << 255}))
    await sink_c_env.cycle(offer=Offer("paired", high, last=True))
    task = Task("paired", 0, high)
    start = clock.clk
    with pytest.raises(ValueError, match="refill plan must match"):
        await sink_c_env.cycle(task_ready=True, selected=task, refill=Refill("paired", 1))
    assert clock.clk == start
    await sink_c_env.cycle(task_ready=True, selected=task)
    await sink_c_env.cycle()
    await sink_c_env.cycle()
    outcome = sink_c_env.progress("paired")
    assert outcome.offered == outcome.accepted == (1, 2)
    assert outcome.task_accepted == 3 and outcome.read_observed == 4
    assert outcome.refill_notice is None and outcome.completed and not outcome.cancelled
    sink_c_env.finish()
    record_property("envcheck_admission", "rejected plans did not advance clock; original UID accepted at E1,E2")
    record_property("envcheck_progress", "paired C=(1,2), T=3, read=4, quiet=5")


async def test_blocked_offer_progress(sink_c_env, record_property):
    # Leaf-only pressure control. Fill all four slots with C handshakes while
    # holding T ready low. The expected selections are fixed by the documented
    # reset preference and round-robin history, independent of sampled output.
    tasks = tuple(Task(f"fill-{slot}", slot, CBeat(6, 1, 6, 0x10 + slot,
                       0x48D5500 + slot * 64, 0, 0)) for slot in range(4))
    waiting_slots = (None, 0, 0, 2)
    for task, selected_slot in zip(tasks, waiting_slots, strict=True):
        await sink_c_env.cycle(offer=Offer(task.uid, task.last_beat, last=True),
                        selected=None if selected_slot is None else tasks[selected_slot])

    new = Task("held", 2, CBeat(6, 1, 6, 0x2A, 0x48D5600, 0, 0))
    blocked = await sink_c_env.cycle(offer=Offer(new.uid, new.last_beat, last=True, accepted=False),
                              selected=tasks[2], task_ready=True)
    before = sink_c_env.progress(new.uid)
    assert blocked.pre["io_c_valid"] == 1 and not blocked.pre.accepts_c
    assert before.offered == (5,) and before.accepted == () and not before.completed
    assert sink_c_env.progress(tasks[2].uid).task_accepted == 5
    with pytest.raises(ValueError, match="blocked offer held must hold the entire beat"):
        await sink_c_env.cycle(selected=tasks[0])

    accepted = await sink_c_env.cycle(offer=Offer(new.uid, new.last_beat, last=True), selected=tasks[0])
    assert accepted.cycle == 6 and accepted.pre.accepts_c
    assert before.accepted == ()
    after = sink_c_env.progress(new.uid)
    assert after.offered == (5, 6) and after.accepted == (6,) and after.task_accepted is None
    for task in (tasks[0], tasks[3], tasks[1], new):
        await sink_c_env.cycle(selected=task, task_ready=True)
    await sink_c_env.cycle(task_ready=True)
    sink_c_env.finish()
    result = sink_c_env.progress(new.uid)
    assert result.accepted == (6,) and result.task_accepted == 10 and result.completed
    assert result.probe_notices == () and result.refill_notice is result.read_observed is None
    assert result.release_notice is None and not result.cancelled
    record_property("envcheck_progress", "held offered=(5,6), C accepted=(6,), T=10, quiet=11")
