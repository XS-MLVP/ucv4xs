"""Finite leaf scenarios for asynchronous reset and credit recovery."""

import pytest

from .scenario_windows import Windows, controls, packet, run_windows


CLEARED = (False, False, False)


def credited_setup(history, uid):
    history.preload(2)
    known = packet(uid, qos=5, addr=(1 << 47) | uid, rsvdc=9)
    history.send(known, after_ready=True)
    # Withdraw valid and lcrdv with state 2 unchanged. The next async window
    # starts with ready high and flitv already low.
    history.cycle(ready=True, raw=known[1], after_ready=True)
    return known[1]


def reset_and_release(history, before, *, raw=None):
    history.reset(True, before=before, raw=raw)
    history.cycle(pending=False, before=CLEARED, raw=raw, after_ready=False)
    history.reset(False, before=CLEARED, raw=raw)


def async_windows():
    history = Windows()
    history.start()
    history.cycle(after_ready=False)
    reset_and_release(history, (False, True, False))
    history.cycle()

    history.start()
    word = credited_setup(history, 500)
    reset_and_release(history, (True, True, False), raw=word)
    history.cycle(raw=word, after_ready=False)
    return history.freeze()


@pytest.mark.scenario("SC-RESET-ASYNC")
@pytest.mark.reference_windows(async_windows())
async def test_async_reset_clears_controls_in_idle_and_credited_histories(decoupled2_l_credit_planned_env):
    """Compare separate assertion, held edge and release windows in both histories."""
    await run_windows(decoupled2_l_credit_planned_env)


def recovery_windows():
    history = Windows()
    for reset_again in (True, False):
        uid = 510 if reset_again else 512
        history.start()
        old_word = credited_setup(history, uid)
        fresh = packet(uid + 1, qos=6, addr=uid + 1, rsvdc=6)
        if reset_again:
            reset_and_release(history, (True, True, False), raw=old_word)
            history.cycle(request=fresh[0], before=CLEARED, after_ready=False)
            history.cycle(credit=True, request=fresh[0], after_ready=True)
        history.send(fresh, after_ready=False)
        history.cycle()
        history.cycle()
    return history.freeze()


@pytest.mark.scenario("SC-RESET-RECOVER")
@pytest.mark.reference_windows(recovery_windows())
async def test_reset_recovery_waits_for_new_credit_before_registering_new_uid(decoupled2_l_credit_planned_env):
    """Compare new-credit recovery with the same prehistory without a second reset."""
    await run_windows(decoupled2_l_credit_planned_env)


def reset_ingress_windows():
    history = Windows()
    for pulse in (False, True):
        history.reset(True)
        history.cycle(credit=pulse, pending=False, before=CLEARED, after_ready=False)
        history.cycle(pending=False, before=CLEARED, after_ready=False)
        history.reset(False, before=CLEARED)

        probe, _ = packet(520 + int(pulse), qos=3, addr=0x201)
        history.cycle(request=probe, before=CLEARED, after_ready=False)
        history.cycle(request=probe, after_ready=False)
        history.cycle(request=probe, after_ready=False)
        history.reset(True, before=(False, True, False), cancel=probe.uid)
        history.cycle(pending=False, before=CLEARED, after_ready=False)
        history.reset(False, before=CLEARED)
        history.cycle()
    return history.freeze()


@pytest.mark.scenario("SC-RESET-INGRESS-DIAGNOSTIC")
@pytest.mark.reference_windows(reset_ingress_windows())
async def test_credit_pulse_while_reset_is_held_does_not_fund_a_send(decoupled2_l_credit_planned_env):
    """Sample a reset-held ingress pulse and compare blocked probes to its control."""
    await run_windows(decoupled2_l_credit_planned_env)


def restart_windows():
    history = Windows()
    for uid in (530, 531):
        history.start()
        request = packet(uid, qos=5, addr=0x120)
        history.preload(1)
        history.send(request, after_ready=False)
        history.cycle(raw=request[1], after_ready=False)
        history.cycle(raw=request[1], after_ready=False)
        if uid == 530:
            # Leave a credit and pending high before the second reset.
            history.cycle(credit=True, raw=request[1], after_ready=True)
    return history.freeze()


@pytest.mark.cold_start
@pytest.mark.scenario("SC-RESET-ASYNC")
@pytest.mark.reference_windows(restart_windows())
async def test_explicit_reset_recovers_same_leaf_behavior_from_cold_and_credited_histories(decoupled2_l_credit_planned_env):
    """Compare stable post-reset controls and registration across both histories."""
    observations = await run_windows(decoupled2_l_credit_planned_env, observe_startup=True)
    released = [index for index, item in enumerate(observations) if item.phase == "release"]

    def post_reset_trace(start):
        return tuple(
            (item.send, controls(item.before), controls(item.after),
             item.after.flit if item.registered else None)
            for item in observations[start:start + 5]
        )

    assert observations[0].before.reset is False
    assert post_reset_trace(released[0]) == post_reset_trace(released[1])
