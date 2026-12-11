"""Finite leaf admission and credit accounting scenarios."""

import pytest

from .scenario_windows import Windows, packet, run_windows


def ready_windows():
    history = Windows()
    for old_credit in (False, True):
        for state in range(4):
            history.start()
            if old_credit:
                history.preload(1)
            uid = 100 + 4 * int(old_credit) + state
            offered = packet(uid, qos=state + 1, addr=uid)
            if old_credit and state in (2, 3):
                # Enter state 3 with the request already present.
                history.send(offered, state=state, after_ready=False)
            else:
                history.cycle(state=state, request=offered[0], after_ready=False)
                if not old_credit:
                    history.cycle(credit=True, request=offered[0], after_ready=True)
                history.send(offered, after_ready=False)
            history.cycle()
            history.cycle()
    return history.freeze()


@pytest.mark.scenario("SC-READY")
@pytest.mark.reference_windows(ready_windows())
async def test_ready_uses_old_credit_and_state_encoding(decoupled2_l_credit_planned_env):
    """Compare all four encodings at zero and one old credit with held offers."""
    await run_windows(decoupled2_l_credit_planned_env)


def exhaust(history, uid, drain_count):
    """Send a fixed count, then block and explicitly cancel one extra offer."""
    for index in range(drain_count):
        history.send(
            packet(uid + index, qos=index + 1, addr=uid + index),
            after_ready=index + 1 < drain_count,
        )
    probe, _ = packet(uid + drain_count, qos=15, addr=uid + drain_count)
    history.cycle(request=probe, after_ready=False)
    history.reset(True, before=(False, True, False), cancel=probe.uid)
    history.cycle(pending=False, after_ready=False)
    history.reset(False, before=(False, False, False))
    history.cycle()


def small_pool_windows():
    history = Windows()
    # Fixed diagnostic drain counts for no event, ingress only, send only,
    # and simultaneous ingress/send from identical one-credit preconditions.
    for arm, (ingress, send, drains) in enumerate((
        (False, False, 1), (True, False, 2), (False, True, 0), (True, True, 1),
    )):
        history.start()
        history.preload(1)
        uid = 200 + 10 * arm
        if send:
            history.send(packet(uid, qos=9, addr=uid), credit=ingress, after_ready=ingress)
        else:
            history.cycle(credit=ingress, ready=True, after_ready=True)
        exhaust(history, uid + 1, drains)

    for state in (0, 1):
        history.start()
        history.cycle(state=state, credit=True, after_ready=False)
        # At the next state-2 edge, the two matched histories predict 0/1 sends.
        exhaust(history, 250 + 10 * state, state)
    return history.freeze()


@pytest.mark.scenario("SC-POOL-NET-LAST")
@pytest.mark.reference_windows(small_pool_windows())
async def test_small_credit_pool_net_change_and_last_credit(decoupled2_l_credit_planned_env):
    """Check small net changes, the last debit and state 0/1 ingress masking."""
    await run_windows(decoupled2_l_credit_planned_env)


def wrap_windows():
    history = Windows()
    # The 15-pulse boundary and rollover permission are port diagnostics.
    history.start()
    history.preload(15)
    history.cycle(credit=True, ready=True, after_ready=False)
    # Keep the same probe through the blocked and first-credit edges.
    # The next edge must register it once, with no credit left afterward.
    recovery = packet(300, qos=15, addr=300)
    history.cycle(request=recovery[0], after_ready=False)
    history.cycle(credit=True, request=recovery[0], after_ready=True)
    history.send(recovery, after_ready=False)
    history.cycle()
    history.cycle()

    history.start()
    history.preload(15)
    history.send(packet(310, qos=9, addr=310), credit=True, after_ready=True)
    exhaust(history, 311, 15)
    return history.freeze()


@pytest.mark.scenario("SC-POOL-WRAP")
@pytest.mark.reference_windows(wrap_windows())
async def test_credit_pool_wrap_and_concurrent_send_diagnostic(decoupled2_l_credit_planned_env):
    """Discriminate wrapping, saturation and lost concurrent ingress by draining."""
    await run_windows(decoupled2_l_credit_planned_env)
