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


async def reset_window(decoupled2_l_credit_env):
    asserted = await decoupled2_l_credit_env.set_reset(True, expected=RESET)
    assert asserted.before.reset is False and asserted.after.reset is True
    held = await decoupled2_l_credit_env.cycle(CycleStimulus(), expected=RESET)
    released = await decoupled2_l_credit_env.set_reset(False, expected=RESET)
    assert released.edge == held.edge
    assert released.before.reset is True and released.after.reset is False


async def grant_first_credit(decoupled2_l_credit_env):
    waiting = await decoupled2_l_credit_env.cycle(CycleStimulus(state=2, request=REQUEST), expected=WAIT)
    first = await decoupled2_l_credit_env.cycle(CycleStimulus(state=2, credit=True, request=REQUEST), expected=WAIT)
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


async def test_env_rejects_wrong_ready_control(decoupled2_l_credit_env):
    with pytest.raises(AssertionError, match="ready"):
        async with decoupled2_l_credit_env:
            await reset_window(decoupled2_l_credit_env)
            await grant_first_credit(decoupled2_l_credit_env)
            await decoupled2_l_credit_env.cycle(
                CycleStimulus(state=2, request=REQUEST),
                expected=replace(SEND, ready=False),
            )


async def test_env_rejects_wrong_flitv_control(decoupled2_l_credit_env):
    with pytest.raises(AssertionError, match="flitv"):
        async with decoupled2_l_credit_env:
            await reset_window(decoupled2_l_credit_env)
            await grant_first_credit(decoupled2_l_credit_env)
            await decoupled2_l_credit_env.cycle(
                CycleStimulus(state=2, request=REQUEST),
                expected=replace(SEND, valid=False),
            )


async def test_env_rejects_wrong_flit(decoupled2_l_credit_env):
    with pytest.raises(AssertionError, match="flit"):
        async with decoupled2_l_credit_env:
            await reset_window(decoupled2_l_credit_env)
            await grant_first_credit(decoupled2_l_credit_env)
            await decoupled2_l_credit_env.cycle(
                CycleStimulus(state=2, request=REQUEST),
                expected=replace(SEND, flit=FLIT ^ (1 << 158)),
            )


async def test_env_rejects_duplicate_uid(decoupled2_l_credit_env):
    with pytest.raises(ValueError, match=r"request UID 17 was already offered"):
        async with decoupled2_l_credit_env:
            await reset_window(decoupled2_l_credit_env)
            await grant_first_credit(decoupled2_l_credit_env)
            await decoupled2_l_credit_env.cycle(CycleStimulus(state=2, request=REQUEST), expected=SEND)
            await decoupled2_l_credit_env.cycle(CycleStimulus(state=2, request=REQUEST), expected=WAIT)


async def test_env_rejects_changed_held_request(decoupled2_l_credit_env):
    changed = replace(REQUEST, fields=(6,) + REQUEST.fields[1:])
    with pytest.raises(ValueError, match=r"held request UID 17 changed"):
        async with decoupled2_l_credit_env:
            await reset_window(decoupled2_l_credit_env)
            await decoupled2_l_credit_env.cycle(CycleStimulus(state=2, request=REQUEST), expected=WAIT)
            await decoupled2_l_credit_env.cycle(CycleStimulus(state=2, request=changed), expected=WAIT)


async def test_env_rejects_unfinished_uid(decoupled2_l_credit_env):
    with pytest.raises(AssertionError, match=r"unfinished request UIDs: \[17\]"):
        async with decoupled2_l_credit_env:
            await reset_window(decoupled2_l_credit_env)
            observed = await decoupled2_l_credit_env.cycle(CycleStimulus(state=2, request=REQUEST), expected=WAIT)
            assert not observed.accepted and observed.request_uid == REQUEST.uid
            decoupled2_l_credit_env.finish()


async def test_env_finish_is_terminal_without_driving(decoupled2_l_credit_env):
    async with decoupled2_l_credit_env:
        await reset_window(decoupled2_l_credit_env)
        await grant_first_credit(decoupled2_l_credit_env)
        await decoupled2_l_credit_env.cycle(CycleStimulus(state=2, request=REQUEST), expected=SEND)
        ledger = decoupled2_l_credit_env.finish()
        assert ledger.offered == ledger.accepted == ledger.completed == {REQUEST.uid}
        with pytest.raises(RuntimeError, match="open CreditAgent context"):
            await decoupled2_l_credit_env.cycle(CycleStimulus(state=2), expected=WAIT)
