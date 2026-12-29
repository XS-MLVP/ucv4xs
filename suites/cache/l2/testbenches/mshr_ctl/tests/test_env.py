"""Facility controls on the registered real MSHRCtl."""

from dataclasses import FrozenInstanceError, replace

import pytest

from suites.cache.l2.testbenches.mshr_ctl.checker import QuietChecker
from suites.cache.l2.testbenches.mshr_ctl.transactions import (
    ALL_READY, ConsumerReady, InvalidRXDAT, InvalidRXRSP,
    InvalidSinkC, LineAddress, QuietCycle,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


async def test_native_phase_and_quiet_completion(mshr_ctl_env):
    first, second = await mshr_ctl_env.reset()
    assert (first.pre.cycle, first.post.cycle, second.pre.cycle, second.post.cycle) == (1, 1, 2, 2)
    assert first.pre.reset and second.post.reset
    assert second.post.perf is None

    quiet = await mshr_ctl_env.cycle(QuietCycle(ready=ALL_READY))
    perturbed = await mshr_ctl_env.cycle(QuietCycle(
        ready=ConsumerReady(tx_rsp=True, probe=True),
        rxrsp=InvalidRXRSP(mshr_id=0x87, dbid=0x923, opcode=0x43),
        rxdat=InvalidRXDAT(mshr_id=0x42, dbid=0x847, opcode=0x61, last=True),
        sinkc=InvalidSinkC(LineAddress(17, 231), last=True),
        nested_address=LineAddress(23, 451),
    ))
    assert not quiet.pre.reset
    assert quiet.post.perf is None
    assert perturbed.pre.perf is None
    assert perturbed.post.perf == (0, 0, 0)
    assert tuple(send.ready for send in quiet.pre.sends) == ALL_READY
    assert tuple(send.ready for send in perturbed.pre.sends) == (False, True, False, True)
    assert tuple(send.ready for send in perturbed.post.sends) == (False, True, False, True)
    assert quiet.accepted_sends == perturbed.accepted_sends == ()
    assert all(not send.valid and not send.payload for send in perturbed.pre.sends)
    with pytest.raises(FrozenInstanceError):
        quiet.pre.reset = True
    await mshr_ctl_env.finish(observe_cycles=4)


@pytest.mark.parametrize("fault,checkpoint", [
    ("slot", "CK-RESET active slots"),
    ("ready-as-valid", "CK-ARB/CK-WAIT tx.rsp valid"),
    ("refill", "CK-REFILL refill"),
    ("query", "CK-RETRY credit queries"),
    ("index", "CK-NESTED index notification"),
    ("last-as-event", "CK-TELEMETRY perf"),
    ("masked-valid-perf", "CK-TELEMETRY perf"),
    ("dropped-edge", "CK-SAMPLE paired cycle"),
    ("unfinished", "CK-SAMPLE all offered cycles checked"),
])
async def test_quiet_checker_rejects_single_fault(mshr_ctl_env, fault, checkpoint):
    # Both controls start with the same actual two-edge history and exercise
    # the same public checker. Faults alter observations only.
    first = await mshr_ctl_env.cycle(QuietCycle(ready=ALL_READY))
    second = await mshr_ctl_env.cycle(QuietCycle(ready=ALL_READY, rxdat=InvalidRXDAT(last=True)))
    good = QuietChecker()
    good.advance(first, reset=False)
    good.advance(second, reset=False)
    good.finish(2)

    bad = QuietChecker()
    bad.advance(first, reset=False)
    if fault == "unfinished":
        with pytest.raises(AssertionError, match=checkpoint):
            bad.finish(2)
    else:
        pre, post = second.pre, second.post
        if fault == "slot":
            post = replace(post, active_slots=(7,))
        elif fault == "ready-as-valid":
            send = replace(pre.sends[1], valid=True)
            pre = replace(pre, sends=(pre.sends[0], send, *pre.sends[2:]))
            assert replace(second, pre=pre).accepted_sends == (send,)
            assert replace(second, post=pre).accepted_sends == ()
        elif fault == "refill":
            pre = replace(pre, refill_latency=1)
        elif fault == "query":
            post = replace(post, credit_queries=(2,))
        elif fault == "index":
            post = replace(post, nested_index=0)
        elif fault == "last-as-event":
            post = replace(post, perf=(0, 1, 0))
        elif fault == "masked-valid-perf":
            post = replace(post, perf=None)
        else:
            post = replace(post, cycle=post.cycle + 1)
        with pytest.raises(AssertionError, match=checkpoint):
            bad.advance(replace(second, pre=pre, post=post), reset=False)
    await mshr_ctl_env.finish()


def test_native_bundle_claims(mshr_ctl_native_session):
    from suites.cache.l2.testbenches.mshr_ctl.env.bundle import DRIVE_FIELDS, PORT_SCHEMA

    _, bundle = mshr_ctl_native_session
    field = DRIVE_FIELDS[0]
    owner = object()
    bundle.claim(owner, [field])
    try:
        with pytest.raises(ValueError, match="drive claim conflict"):
            bundle.claim(object(), [field])
        with pytest.raises(ValueError, match="does not fit unsigned"):
            bundle.drive(owner, {field: 1 << PORT_SCHEMA[field][1]})
    finally:
        bundle.release(owner)


async def test_wrong_input_cannot_establish_q_history(mshr_ctl_env):
    with pytest.raises(ValueError, match="InvalidRXRSP.mshr_id"):
        InvalidRXRSP(mshr_id=256)
    with pytest.raises(TypeError, match="unexpected keyword argument 'valid'"):
        InvalidRXRSP(valid=True)
    with pytest.raises(TypeError, match="QuietCycle.rxrsp requires InvalidRXRSP"):
        QuietCycle(rxrsp=None)
    with pytest.raises(TypeError, match="Only QuietCycle"):
        await mshr_ctl_env.cycle(ConsumerReady(tx_req=True))
    with pytest.raises(ValueError, match="nonnegative integer"):
        await mshr_ctl_env.finish(observe_cycles=-1)

    first = await mshr_ctl_env.cycle(QuietCycle(rxrsp=InvalidRXRSP(mshr_id=255)))
    assert first.pre.cycle == 1
    assert first.accepted_sends == ()
    await mshr_ctl_env.finish()
    with pytest.raises(RuntimeError, match="requires active, exclusive, verified Q history"):
        await mshr_ctl_env.cycle()


async def test_driver_rejects_bad_vector_before_write(mshr_ctl_env, monkeypatch):
    from suites.cache.l2.testbenches.mshr_ctl.env.bundle import MSHRCtlBundle
    from suites.cache.l2.testbenches.mshr_ctl.env.driver import QuietDriver

    encode = QuietDriver.encode

    def bad_encode(request, *, reset):
        vector = encode(request, reset=reset)
        vector.pop(next(iter(vector)))
        vector["unexpected"] = 0
        return vector

    writes = []
    monkeypatch.setattr(QuietDriver, "encode", staticmethod(bad_encode))
    monkeypatch.setattr(MSHRCtlBundle, "drive", lambda *args: writes.append(args))
    with pytest.raises(ValueError, match=r"missing=\['[^']+'\], unexpected=\['unexpected'\]"):
        await mshr_ctl_env.cycle()
    assert writes == []
