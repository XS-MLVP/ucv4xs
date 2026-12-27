"""RequestArb facility selfchecks; these are not functional scenario credit."""

import pytest

from suites.cache.l2.dut.request_arb import xspcomm
from suites.cache.l2.testbenches.request_arb.env.agent import _RequestArbClockBackend
from suites.cache.l2.testbenches.request_arb.env.bundle import INPUTS, OUTPUTS, RequestArbBundle
from suites.cache.l2.testbenches.request_arb.transactions import ExpectedCycle, Task


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_binding(request_arb_native_dut):
    bundle = RequestArbBundle(request_arb_native_dut)
    assert len(INPUTS) == 1044
    assert len(OUTPUTS) == 339
    assert len(bundle.snapshot()) == 1383
    owner = object()
    bundle.claim(owner, INPUTS)
    with pytest.raises(ValueError, match="already claimed"):
        bundle.claim(object(), INPUTS)
    with pytest.raises(RuntimeError, match="already bound"):
        RequestArbBundle(request_arb_native_dut)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_environment_idle(request_arb_env, monkeypatch):
    """Observe real native hit count, phase and order over two complete cycles."""
    convert = _RequestArbClockBackend._convert_native_result
    clock_hits = []
    rise = xspcomm.XHitKind_ClockRise
    fall = xspcomm.XHitKind_ClockFall

    def record_hits(backend, result):
        # Observe the native vector by index and delegate unchanged to the real converter.
        hits = result.hits
        for index in range(len(hits)):
            hit = hits[index]
            if hit.kind in (rise, fall):
                clock_hits.append((hit.kind, hit.phase, hit.tick))
        return convert(backend, result)

    monkeypatch.setattr(_RequestArbClockBackend, "_convert_native_result", record_hits)
    first = await request_arb_env.edge(ExpectedCycle())
    second = await request_arb_env.edge(ExpectedCycle())
    assert (first.cycle, second.cycle) == (1, 2)
    assert [(kind, phase) for kind, phase, _ in clock_hits] == [
        (rise, xspcomm.XPhase_RisingStable),
        (fall, xspcomm.XPhase_FallingStable),
        (rise, xspcomm.XPhase_RisingStable),
        (fall, xspcomm.XPhase_FallingStable),
    ]
    ticks = [tick for _, _, tick in clock_hits]
    assert all(later > earlier for earlier, later in zip(ticks, ticks[1:]))
    await request_arb_env.finish(observe_cycles=0)


async def accept_mshr(request_arb_env):
    """Exercise the CK-MSHR local capture relation on an empty slot."""
    task = Task.with_fields("envcheck-mshr", mshrTask=1, mshrId=3, set=2, tag=0x12)
    request_arb_env.offer("M", task)
    await request_arb_env.edge(ExpectedCycle(accepted={"M"}, directory_fire=False))
    return task


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_mshr_completion(request_arb_env):
    task = await accept_mshr(request_arb_env)
    emission = await request_arb_env.edge(ExpectedCycle(emitted=task.uid, directory_fire=False))
    assert request_arb_env.checker.completed == {task.uid: emission.cycle}
    await request_arb_env.finish(observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_reject_emitted_field_mismatch(request_arb_env, monkeypatch):
    task = await accept_mshr(request_arb_env)
    # Inject a single wrong expected tag after real capture. The observation
    # and the stimulus originally sent to the DUT retain the original tag.
    wrong = Task(task.uid, dict(task.fields) | {"tag": 0x13})
    monkeypatch.setitem(request_arb_env.checker.accepted, task.uid, ("M", wrong))
    with pytest.raises(AssertionError, match=r"^emitted payload:"):
        await request_arb_env.edge(ExpectedCycle(emitted=task.uid, directory_fire=False))


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_reject_emitted_uid_mismatch(request_arb_env):
    await accept_mshr(request_arb_env)
    with pytest.raises(AssertionError, match=r"^emission identity has no acceptance: 'wrong-uid'$"):
        await request_arb_env.edge(ExpectedCycle(emitted="wrong-uid", directory_fire=False))


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_reject_uncompleted_mshr(request_arb_env):
    task = await accept_mshr(request_arb_env)
    match = r"^uncompleted accepted UIDs: \['envcheck-mshr'\]$"
    with pytest.raises(AssertionError, match=match):
        await request_arb_env.finish(observe_cycles=2)
    assert request_arb_env.checker.last_cycle == 1
    await request_arb_env.edge(ExpectedCycle(emitted=task.uid, directory_fire=False))
    await request_arb_env.finish(observe_cycles=2)
