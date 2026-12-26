"""Targeted dynamic observation experiments for static-review candidates.

These minimal legal experiments distinguish the static candidate hypotheses in
`docs/reviews/LoadQueueRAW-static-review.md` against the real native
LoadQueueRAW DUT.  Expectations are derived from the supplied input history
and the candidate rules recorded in the verification specification; they do not
read DUT internals or outputs to form the expected value.  Where the
independent upstream contract is still open the check records the measured
candidate behaviour as an observation, not a confirmed requirement.
"""

import asyncio

import pytest

from scenario_helpers import (
    check_planned_rollbacks,
    fill_slots_sequential,
    make_load_query,
    reset_env,
    rollback_response_tick,
)
from transactions import (
    FtqPtr,
    RedirectRequest,
    RobIdx,
    SqPtr,
    minimal_query,
    minimal_store,
)


async def test_static_revoke_inflight_observation(env):
    """S-REVOKE-INFLIGHT: 1/2-cycle revoke after the matching store sample.

    Legal history: a load is accepted on the same rising edge as an older
    matching store; the lane then legally revokes that just-accepted load with
    revokeLastCycle one cycle later (or revokeLastLastCycle two cycles later)
    via an accepted non-allocating carrier query.  Candidate hypothesis: the
    load already entered the selection pipeline, so the sampled rollback still
    outputs after the revoke.  A no-revoke same-cycle control is included.
    """
    expected_rollbacks = 0

    async def run_branch(paddr, robot_value, revoke_kind):
        nonlocal expected_rollbacks
        await reset_env(env)
        load = minimal_query(
            rob_idx=RobIdx(0, robot_value, 0),
            paddr=paddr,
            sq_idx=SqPtr(0, 0, 1),
            mask=0x000F,
            is_rvc=1,
            ftq_ptr=FtqPtr(1, 7),
            ftq_offset=5,
        )
        store = minimal_store(
            rob_idx=RobIdx(0, 1, 0),
            paddr=paddr,
            mask=0x000F,
            ftq_ptr=FtqPtr(1, 9),
            ftq_offset=6,
            is_rvc=0,
        )
        start = len(env.history)
        offer, emission = await asyncio.gather(
            env.offer_query(0, load), env.send_store(0, store)
        )
        assert offer.accepted is True
        assert emission.emitted_tick == offer.accepted_tick
        carrier_kwargs = {
            "rob_idx": RobIdx(0, 200, 0),
            "paddr": 0x8000,
            "sq_idx": SqPtr(0, 0, 0),
            "mask": 0x000F,
            "ftq_ptr": FtqPtr(1, 40),
            "ftq_offset": 11,
            "is_rvc": 1,
        }
        if revoke_kind == "last":
            carrier_kwargs["revoke_last_cycle"] = 1
            carrier = minimal_query(**carrier_kwargs)
            car = await env.offer_query(0, carrier)
            assert car.accepted is True
            assert car.accepted_tick == offer.accepted_tick + 2
            snap = next(s for s in env.history if s.tick == car.accepted_tick)
            assert snap.query[0].revoke_last_cycle == 1
        elif revoke_kind == "last_last":
            await env.wait_cycles(1)
            carrier_kwargs["revoke_last_last_cycle"] = 1
            carrier = minimal_query(**carrier_kwargs)
            car = await env.offer_query(0, carrier)
            assert car.accepted is True
            assert car.accepted_tick == offer.accepted_tick + 4
            snap = next(s for s in env.history if s.tick == car.accepted_tick)
            assert snap.query[0].revoke_last_last_cycle == 1
        response_tick = rollback_response_tick(emission.emitted_tick)
        while env.latest_snapshot().tick < response_tick:
            await env.wait_cycles(1)
        observed = [s for s in env.history[start:] if s.tick >= emission.emitted_tick]
        if revoke_kind == "last":
            # A legal next-cycle revoke of the accepted load suppresses the
            # sampled rollback in this measured configuration.
            plan = {}
        else:
            # Both the no-revoke control and the legal 2-cycle (last-last)
            # revoke still emit the sampled rollback with the input load/store
            # identity (measured candidate; independent revoke contract open).
            plan = {response_tick: {0: (load, store)}}
            expected_rollbacks += 1
        check_planned_rollbacks(env, observed, plan)

    await run_branch(0x7000, 10, "none")
    await run_branch(0x7100, 11, "last")
    await run_branch(0x7200, 12, "last_last")

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == expected_rollbacks
    assert completion.checked_rollbacks == expected_rollbacks
    assert completion.observed_mdp_train == expected_rollbacks
    assert completion.checked_mdp_train == expected_rollbacks
    assert completion.scoreboard.failed == 0


async def test_static_freelist_recovery_observation(env):
    """S-FREELIST-RECOVERY: per-cycle lqFull after a bulk 56-slot release.

    Legal stimulus: fill the 56-slot pool through legal query handshakes, then
    release every record in one cycle with a legal redirect older than all
    loads.  The observation records io_lqFull on every rising-edge snapshot so
    the candidate claim of multi-cycle lqFull persistence can be checked.
    """
    await reset_env(env)
    await fill_slots_sequential(env, 56, make_load_query)
    assert env.latest_snapshot().lq_full == 1

    start = len(env.history)
    emission = await env.send_redirect(RedirectRequest(level=0, rob_idx=RobIdx(0, 0, 0)))
    base = emission.emitted_tick
    await env.wait_cycles(14)
    observed = [s for s in env.history[start:] if s.tick >= base]
    series = [(s.tick - base, s.lq_full) for s in observed]
    print("FREELIST_LQ_SERIES", series)

    check_planned_rollbacks(env, observed, {})
    high_count = sum(1 for _off, lq in series if lq == 1)
    low_count = sum(1 for _off, lq in series if lq == 0)
    # Observed candidate: after the bulk release lqFull stays high on the
    # redirect edge plus the next two rising-edge snapshots and clears on the
    # third (offsets 0, 2, 4 in snapshot ticks).
    assert high_count == 3, f"FREELIST_LQ_SERIES={series}"
    assert [off for off, lq in series if lq == 1] == [0, 2, 4], series
    assert low_count >= 1
    assert series[0][1] == 1
    assert series[-1][1] == 0

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 0
    assert completion.checked_rollbacks == 0
    assert completion.observed_mdp_train == 0
    assert completion.checked_mdp_train == 0
    assert completion.scoreboard.failed == 0
