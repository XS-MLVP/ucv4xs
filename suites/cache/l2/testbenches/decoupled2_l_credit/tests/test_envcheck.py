"""Native environment controls for phase, comparison and end-of-plan checks."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import CycleStimulus, Request, WindowExpectation


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

RESET = WindowExpectation(False, False, False)
WAIT = WindowExpectation(False, True, False)
REQUEST = Request(
    uid=17,
    fields=(5, 0, 0, 0, 0, 0, 0, 0, 0, (1 << 47) | 1) + (0,) * 18 + (9,),
)
# Design port table: qos [3:0], address [119:72], rsvdc [161:158].
FLIT = (9 << 158) | (1 << 119) | (1 << 72) | 5
SEND = WindowExpectation(True, True, True, FLIT)


async def reset_window(env):
    asserted = await env.set_reset(True, expected=RESET)
    assert asserted.before.reset is False and asserted.after.reset is True
    held = await env.cycle(CycleStimulus(), expected=RESET)
    released = await env.set_reset(False, expected=RESET)
    assert released.edge == held.edge
    assert released.before.reset is True and released.after.reset is False


async def grant_first_credit(env):
    waiting = await env.cycle(CycleStimulus(state=2, request=REQUEST), expected=WAIT)
    first = await env.cycle(CycleStimulus(state=2, credit=True, request=REQUEST), expected=WAIT)
    assert first.edge == waiting.edge + 1 and first.same_request(waiting)
    assert not first.before.ready and first.after.ready and not first.after.flitv
    return first


async def test_env_phase_and_completion(decoupled2_l_credit_env):
    async with decoupled2_l_credit_env:
        await reset_window(decoupled2_l_credit_env)
        first = await grant_first_credit(decoupled2_l_credit_env)
        sent = await decoupled2_l_credit_env.cycle(CycleStimulus(state=2, request=REQUEST), expected=SEND)
        assert sent.edge == first.edge + 1 and sent.same_request(first)
        assert sent.accepted and sent.after.flitv and not sent.after.ready
        assert sent.request_uid == REQUEST.uid and sent.after.flit == FLIT
        quiet = await decoupled2_l_credit_env.cycle(CycleStimulus(state=2), expected=replace(WAIT, flit=FLIT))
        assert not quiet.accepted and not quiet.after.flitv
        assert sent.after.flitv
        decoupled2_l_credit_env.finish()


async def test_env_rejects_wrong_flit(decoupled2_l_credit_env):
    with pytest.raises(AssertionError, match="flit"):
        async with decoupled2_l_credit_env:
            await reset_window(decoupled2_l_credit_env)
            await grant_first_credit(decoupled2_l_credit_env)
            await decoupled2_l_credit_env.cycle(
                CycleStimulus(state=2, request=REQUEST),
                expected=replace(SEND, flit=FLIT ^ (1 << 158)),
            )


async def test_env_rejects_unfinished_uid(decoupled2_l_credit_env):
    with pytest.raises(AssertionError, match=r"unfinished request UIDs: \[17\]"):
        async with decoupled2_l_credit_env:
            await reset_window(decoupled2_l_credit_env)
            observed = await decoupled2_l_credit_env.cycle(CycleStimulus(state=2, request=REQUEST), expected=WAIT)
            assert not observed.accepted and observed.request_uid == REQUEST.uid
            decoupled2_l_credit_env.finish()
