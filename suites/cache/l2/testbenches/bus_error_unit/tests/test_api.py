"""Native, read-only API samples from the index 25 verification contract.

Pin images below are fixed from P-LINK/P-SELECT/P-RESET and the explicit
history, not derived from Request.payload, State, or a prior response.
"""

import asyncio
from dataclasses import replace

import pytest

from ..checker import CheckFailure
from ..transactions import Event, Frame, Offer, Progress, Request, Slot


CAUSE_PROBE = (4, 3, 0, 0x00, 0xFF, 0)
ENABLE_PROBE = (4, 3, 0, 0x10, 0xFF, 0)
ENABLE_GET_7 = (4, 3, 7, 0x10, 0xFF, 0)
ENABLE_GET_31 = (4, 3, 31, 0x10, 0xFF, 0)
ENABLE_DEFAULT = 0x0000_0000_0000_000F
QUIET = ((0, 0),) * 4


def _expect_snapshot(snap, *, phase, epoch, edge, request, reset, a, d,
                     valid=0, ready=0, fire=False, reports=QUIET):
    context = f"{phase} epoch={epoch} edge={edge} request={request}"
    assert (snap.phase.value, snap.epoch, snap.edge, snap.request) == (
        phase, epoch, edge, request
    ), context
    assert snap.reset == reset, context
    assert snap.a.payload == a, f"{context}: sampled A payload"
    assert (snap.a.valid, snap.a.ready) == (valid, ready), f"{context}: A controls"
    assert (snap.d.valid, snap.d.ready) == (valid, ready), f"{context}: D controls"
    assert (snap.d.opcode, snap.d.size, snap.d.source) == d[:3], f"{context}: D header"
    assert snap.d.data == d[3], f"{context}: D.data {snap.d.data:#018x} != {d[3]:#018x}"
    assert snap.accept is fire, f"{context}: actual A acceptance"
    assert snap.consume is fire, f"{context}: actual D consumption"
    assert snap.uid == ((epoch, edge, request) if fire else None), context
    assert tuple((r.valid, r.bits) for r in snap.reports) == reports, context
    assert (snap.irq_global, snap.irq_local) == (0, 0), context


async def _cycle(bench, frame, *, a, d, request=None, ready=0, reset=0,
                 reports=QUIET, after_d=None):
    """Check the first E- once; E+ checks state only, never another delivery."""
    before = bench.progress()
    edge = before.edge + 1
    epoch = before.epoch
    valid = int(request is not None)
    fire = bool(valid and ready)
    trace = await bench.cycle(frame)
    _expect_snapshot(trace.target, phase="E-", epoch=epoch, edge=edge, request=request,
                     reset=reset, a=a, d=d, valid=valid, ready=ready, fire=fire, reports=reports)
    _expect_snapshot(trace.after, phase="E+", epoch=epoch, edge=edge, request=request,
                     reset=reset, a=a, d=d if after_d is None else after_d,
                     valid=valid, ready=ready, reports=reports)
    assert trace.target.tick < trace.after.tick
    assert trace.readbacks == ()

    expected = replace(before, edge=edge, half_tick=before.half_tick + 2)
    if request is not None and not before.outstanding:
        expected = replace(expected, offered=before.offered + (Offer(epoch, request, a),),
                           outstanding=(request,))
    if fire:
        uid = (epoch, edge, request)
        expected = replace(expected, accepted=before.accepted + (uid,),
                           consumed=before.consumed + (uid,), outstanding=())
    assert bench.progress() == expected


async def _reset(bench, asserted):
    before = bench.progress()
    trace = await bench.reset_level(asserted, select=Slot.ENABLE)
    epoch = before.epoch + int(asserted)
    image = dict(edge=before.edge, request=None, a=ENABLE_PROBE, d=(1, 3, 0, ENABLE_DEFAULT))
    _expect_snapshot(trace.target, phase="comb", epoch=before.epoch, reset=int(not asserted), **image)
    _expect_snapshot(trace.after, phase="no-edge", epoch=epoch, reset=int(asserted), **image)
    assert trace.target.tick < trace.after.tick
    assert trace.readbacks == ()
    assert bench.progress() == replace(before, epoch=epoch)


async def _quiet_reset_and_first_edge(bench):
    initial = bench.progress()
    assert initial == Progress(0, 0, initial.half_tick, False, (), (), (), ())
    await _reset(bench, True)
    await _cycle(bench, Frame(reset=True, select=Slot.ENABLE), a=ENABLE_PROBE,
                 d=(1, 3, 0, ENABLE_DEFAULT), reset=1)
    await _reset(bench, False)
    await _cycle(bench, Frame(select=Slot.ENABLE), a=ENABLE_PROBE, d=(1, 3, 0, ENABLE_DEFAULT))


async def _tail_and_finish(bench, *, offers, deliveries, cause=0):
    for _ in range(2):
        await _cycle(bench, Frame(), a=CAUSE_PROBE, d=(1, 3, 0, cause))
    before = bench.progress()
    assert before.offered == offers
    assert before.accepted == deliveries
    assert before.consumed == deliveries
    assert before.outstanding == () and not before.finished
    finished = replace(before, finished=True)
    assert bench.finish() == finished
    assert bench.finish() == finished
    assert bench.progress() == finished


def _reject(bench, error, reason, call):
    before = bench.progress()
    with pytest.raises(error, match=reason) as observed:
        call()
    assert bench.progress() == before
    return observed.value


async def _reject_async(bench, error, reason, call):
    before = bench.progress()
    with pytest.raises(error, match=reason):
        await call()
    assert bench.progress() == before


@pytest.mark.api
@pytest.mark.scenario("S-RESET-RESUME", "S-READ-SLOTS", "S-LINK-FLOW")
async def test_enable_read_after_quiet_release(bus_error_env):
    """The first business edge follows a separately observed quiet first edge."""
    async def scenario(bench):
        await _quiet_reset_and_first_edge(bench)
        await _cycle(bench, Frame(Request(Slot.ENABLE, source=7), ready=True),
                     a=ENABLE_GET_7, d=(1, 3, 7, ENABLE_DEFAULT), request=1, ready=1)
        await _tail_and_finish(bench, offers=(Offer(1, 1, ENABLE_GET_7),), deliveries=((1, 3, 1),))

    await bus_error_env.run(scenario)


@pytest.mark.api
@pytest.mark.scenario("S-WAIT-HOLD", "S-LINK-FLOW")
@pytest.mark.parametrize("held_edges", [1, 3], ids=["wait-1", "wait-3"])
async def test_held_enable_read_first_release(bus_error_env, held_edges):
    """Read-only hold sub-sample; does not check write suppression or cancellation."""
    async def scenario(bench):
        await _quiet_reset_and_first_edge(bench)
        req = Request(Slot.ENABLE, source=7)
        response = (1, 3, 7, ENABLE_DEFAULT)
        for _ in range(held_edges):
            await _cycle(bench, Frame(req), a=ENABLE_GET_7, d=response, request=1)

        failure = _reject(bench, CheckFailure, r"^unaccepted_offer accept request=1$", bench.finish)
        assert (failure.code, failure.field, failure.snapshot) == ("unaccepted_offer", "accept", None)
        await _reject_async(bench, ValueError, "held request payload", lambda: bench.cycle(Frame()))
        await _reject_async(bench, ValueError, "held request payload", lambda: bench.cycle(
            Frame(Request(Slot.ENABLE, source=31), ready=True)))
        await _reject_async(bench, ValueError, "reset cannot cancel", lambda: bench.reset_level(True))
        await _reject_async(bench, ValueError, "readbacks require", lambda: bench.cycle(
            Frame(req), readbacks=(Slot.ENABLE,)))

        await _cycle(bench, Frame(req, ready=True), a=ENABLE_GET_7, d=response, request=1, ready=1)
        await _tail_and_finish(bench, offers=(Offer(1, 1, ENABLE_GET_7),),
                               deliveries=((1, 3 + held_edges, 1),))

    await bus_error_env.run(scenario)


@pytest.mark.api
@pytest.mark.scenario("S-LINK-FLOW")
async def test_admission_rejections_preserve_native_read_path(bus_error_env):
    """Guard checks earn no RTL credit; the ensuing native Gets must really fire."""
    async def scenario(bench):
        await _quiet_reset_and_first_edge(bench)
        for error, reason, call in (
            (TypeError, "slot", lambda: Request()),
            (TypeError, "bits", lambda: Event("dcache")),
            (TypeError, "ready", lambda: bench.cycle(ready=True)),
            (TypeError, "mask", lambda: Request(Slot.ENABLE, mask=0)),
            (ValueError, "named local slot", lambda: Request(0x10)),
            (ValueError, "unsigned 5-bit", lambda: Request(Slot.ENABLE, source=True)),
            (ValueError, "unsigned 5-bit", lambda: Request(Slot.ENABLE, source=32)),
            (ValueError, "unsigned 48-bit", lambda: Event("dcache", 1 << 48)),
            (ValueError, "invalid selection or control", lambda: Frame(ready=1)),
            (ValueError, "reset window", lambda: Frame(Request(Slot.ENABLE), reset=True)),
        ):
            _reject(bench, error, reason, call)

        for error, reason, call in (
            (TypeError, "requires a Frame", lambda: bench.cycle(None)),
            (ValueError, "physical write requires", lambda: bench.cycle(
                Frame(Request(Slot.ENABLE, write_data=0), ready=True))),
            (ValueError, "distinct named slots", lambda: bench.cycle(
                Frame(Request(Slot.ENABLE), ready=True), readbacks=(Slot.ENABLE, Slot.ENABLE))),
            (ValueError, "use reset_level", lambda: bench.cycle(Frame(reset=True))),
            (RuntimeError, "parallel or reentrant", lambda: asyncio.create_task(bench.cycle())),
        ):
            await _reject_async(bench, error, reason, call)

        await _cycle(bench, Frame(Request(Slot.ENABLE), ready=True), a=ENABLE_PROBE,
                     d=(1, 3, 0, ENABLE_DEFAULT), request=1, ready=1)

        # One admitted report establishes the intervening-quiet-edge guard.
        # Candidate D-cache cause changes from 0 to 1 (P-CAPTURE); no A/D fire.
        report = 0x3456_789A_BCDE
        await _cycle(bench, Frame(event=Event("dcache", report)), a=CAUSE_PROBE,
                     d=(1, 3, 0, 0), after_d=(1, 3, 0, 1),
                     reports=((0, 0), (1, report), (0, 0), (0, 0)))
        await _reject_async(bench, ValueError, "intervening quiet edge", lambda: bench.cycle(
            Frame(event=Event("dcache", 0x1234_5678_9ABC))))
        await _cycle(bench, Frame(Request(Slot.ENABLE, source=31), ready=True),
                     a=ENABLE_GET_31, d=(1, 3, 31, ENABLE_DEFAULT), request=2, ready=1)
        await _tail_and_finish(bench, offers=(Offer(1, 1, ENABLE_PROBE), Offer(1, 2, ENABLE_GET_31)),
                               deliveries=((1, 3, 1), (1, 5, 2)), cause=1)

    await bus_error_env.run(scenario)
