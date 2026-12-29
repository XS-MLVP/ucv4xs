"""Facility controls with a registered native RequestBuffer."""

from contextlib import nullcontext
from dataclasses import replace

import pytest
from toffee import Execution

from suites.cache.l2.testbenches.request_buffer.checker import Ledger
from suites.cache.l2.testbenches.request_buffer.env import RequestBufferEnvironment
from suites.cache.l2.testbenches.request_buffer.transactions import Expect, QUIET, Request, Window


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_binding(request_buffer_env):
    with pytest.raises(ValueError, match="illegal claim"):
        request_buffer_env.bundle.claim(object(), request_buffer_env.driver.names)
    assert all(request_buffer_env.bundle.owners[name] is request_buffer_env.driver for name in request_buffer_env.driver.names)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_idle_monitor_edge(request_buffer_env):
    edge = await request_buffer_env.cycle(Window(), Expect(accept=False, output=False))
    frame = request_buffer_env.history[0]
    assert frame.cycle == edge.cycle == 1
    assert frame.tick > 0
    assert not frame.target_presented_after
    assert not edge.merge_valid
    await request_buffer_env.finish(minimum=0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_native_window(request_buffer_env):
    """CP-FLOW: an empty, conflict-free Get transfers on its acceptance edge."""
    request = Request(set=0x19, tag=0x42, sourceId=7)
    uid = (0, request.sourceId, 0)
    window = Window(request)
    expected = Expect(accept=True, output=True, target=uid, metadata=(("channel", 1),))

    edge = await request_buffer_env.cycle(window, expected)
    assert edge.accepted == edge.transferred == request.task(uid)
    assert request_buffer_env.ledger.completed[uid] == ("transfer", 1)
    with pytest.raises(AssertionError, match=r"output\.channel: expected 2, observed 1"):
        Ledger().check(
            request_buffer_env.history[0], window, replace(expected, metadata=(("channel", 2),))
        )
    await request_buffer_env.finish(observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_backpressure_and_simultaneous_handoff(request_buffer_env):
    """CP-STORE: compare old and new identities on the same measured edge."""
    old = Request(set=0x21, tag=0x55, sourceId=11)
    new = Request(set=0x32, tag=0x63, sourceId=12)
    old_uid = (0, old.sourceId, 0)
    new_uid = (0, new.sourceId, 0)

    # CP-TARGET distinguishes presentation from transfer under backpressure.
    accepted = await request_buffer_env.cycle(Window(old, ready=False), Expect(accept=True))
    assert accepted.accepted == old.task(old_uid)
    assert accepted.transferred is None
    if accepted.target is not None:
        assert accepted.target == old.task(old_uid)
    selecting = await request_buffer_env.cycle(Window(ready=False), Expect(accept=False, output=False))
    assert selecting.target is None and request_buffer_env.history[-1].target_presented_after

    held = await request_buffer_env.cycle(
        Window(ready=False), Expect(accept=False, output=True, target=old_uid)
    )
    assert held.target == old.task(old_uid)
    assert held.transferred is None and not request_buffer_env.ledger.completed
    first_presentation = accepted if accepted.target is not None else held
    assert request_buffer_env.ledger.first_valid[old_uid] == first_presentation.cycle
    with pytest.raises(AssertionError, match=r"outstanding: .*\(0, 11, 0\)"):
        await request_buffer_env.finish(observe_cycles=1)
    assert len(request_buffer_env.history) == held.cycle

    handoff = await request_buffer_env.cycle(Window(new), Expect(accept=True, output=True, target=old_uid))
    assert handoff.accepted == new.task(new_uid)
    assert handoff.transferred == old.task(old_uid)
    assert handoff.mirror_address == (new.set, new.tag)
    assert not handoff.merge_valid

    idle = Window()
    for _ in range(3):
        edge = await request_buffer_env.cycle(idle, Expect(accept=False))
        if edge.transferred is not None:
            assert edge.transferred == new.task(new_uid)
            break
    else:
        pytest.fail("accepted second request did not transfer within the fixture window")

    with pytest.raises(AssertionError, match="orphan or ambiguous source 12"):
        request_buffer_env.ledger.check(request_buffer_env.history[-1], idle, Expect(output=True))
    await request_buffer_env.finish(minimum=2, observe_cycles=1)
    ticks = [frame.tick for frame in request_buffer_env.history]
    assert all(previous < following for previous, following in zip(ticks, ticks[1:]))


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_merge_notice_uses_feedback_index(request_buffer_env):
    """CP-MERGE leaf control using the accepted design's directory-miss case."""
    request = Request(set=0x33, tag=0x61, sourceId=18, opcode=6)
    target = 9
    feedback = [QUIET] * 16
    feedback[target] = replace(
        QUIET,
        valid=True,
        set=request.set,
        req_tag=request.tag,
        channel=1,
        acq_or_prefetch=True,
        prefetch=True,
        directory_hit=False,
    )
    window = Window(request, ready=False, feedback=tuple(feedback))
    expected = Expect(accept=True, output=False, merge_mask=1 << target)
    edge = await request_buffer_env.cycle(window, expected)
    uid = (0, request.sourceId, 0)
    assert edge.accepted == request.task(uid)
    assert edge.transferred is None and edge.merge_valid
    assert request_buffer_env.ledger.completed[uid] == ("merge", edge.cycle)

    with pytest.raises(AssertionError, match=r"merge\.mask: expected 256, observed 512"):
        Ledger().check(request_buffer_env.history[0], window, replace(expected, merge_mask=1 << (target - 1)))
    await request_buffer_env.finish(observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize("wrong_identity", [False, True], ids=["normal", "checker-error"])
async def test_environment_release(request_buffer_native_dut, wrong_identity):
    request = Request(set=0x19, tag=0x42, sourceId=7)
    uid = (0, request.sourceId, int(wrong_identity))
    expected = Expect(accept=True, output=True, target=uid)
    outcome = (
        pytest.raises(AssertionError, match=r"^identity: expected")
        if wrong_identity else nullcontext()
    )
    with outcome:
        async with RequestBufferEnvironment(request_buffer_native_dut, capture=False) as agent:
            with pytest.raises(RuntimeError, match="already has an active environment"):
                await RequestBufferEnvironment(request_buffer_native_dut, capture=False).__aenter__()
            await agent.cycle(Window(request), expected)
            await agent.finish(observe_cycles=1)

    assert agent.driver.closed
    assert agent.driver.names.isdisjoint(agent.bundle.owners)
    with pytest.raises(RuntimeError, match="driver is closed"):
        await agent.cycle()

    async with RequestBufferEnvironment(request_buffer_native_dut, capture=False) as reopened:
        await reopened.cycle(Window(), Expect(accept=False, output=False))
        await reopened.finish(minimum=0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_environment_partial_startup(request_buffer_native_dut, monkeypatch):
    start = Execution.__aenter__

    async def fail_after_start(execution):
        await start(execution)
        raise RuntimeError("injected failure during environment entry")

    with monkeypatch.context() as patch:
        patch.setattr(Execution, "__aenter__", fail_after_start)
        with pytest.raises(RuntimeError, match="injected failure during environment entry"):
            async with RequestBufferEnvironment(request_buffer_native_dut, capture=False):
                pytest.fail("failed entry reached the environment body")

    async with RequestBufferEnvironment(request_buffer_native_dut, capture=False) as reopened:
        await reopened.cycle(Window(), Expect(accept=False, output=False))
        await reopened.finish(minimum=0)
