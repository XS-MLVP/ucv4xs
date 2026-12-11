import os
"""Bounded seed-driven characterization of the settled arbiter leaf."""

from random import Random

import pytest

from suites.cache.l2.testbenches.arbiter.tests.test_arbiter_scenarios import PAYLOADS, history_sample, idle_tail, replace_lane, set_field
from suites.cache.l2.testbenches.arbiter.transactions import FIELD_INDEX, FIELD_WIDTHS, LANES, Transfer


# The middle column contains only new arrivals. The last column is the
# hand-entered visible lane, independently of whether the consumer is ready.
FIXED_PREFIX = (
    (0, (15,), 15),
    (0, (7, 12), 7),
    (0, (9,), 7),
    (0, (0,), 0),
    (1, (), 0),
    (0, (0, 14), 0),
    (1, (), 0),
    (1, (), 7),
    (0, (8, 10), 8),
)
RANDOM_SAMPLES = 48
TXN_IDS = (0, 1, 0x800, 0xFFF)


def random_payload(rng):
    return tuple(rng.getrandbits(width) for _, width in FIELD_WIDTHS)


def plan_multilane_history(rng):
    """Build the issue and ready schedule without any native observations."""
    plan = []
    pending = set()

    def add_sample(ready, lanes):
        arrivals = []
        fixed_sample = len(plan) < len(FIXED_PREFIX)
        for lane in lanes:
            # Reuse the lane-0 and lane-15 txnID in the fixed prefix. The
            # subsequent small ID domain also permits coincident field values.
            txn_id = 0xFFF if fixed_sample and lane in (0, 15) else rng.choice(TXN_IDS)
            payload = set_field(random_payload(rng), "txnID", txn_id)
            arrivals.append(Transfer(lane, f"{len(plan)}/{lane}", payload))
        pending.update(lanes)
        winner = min(pending, default=None)
        plan.append((ready, tuple(arrivals), winner))
        if ready and winner is not None:
            pending.remove(winner)

    for ready, lanes, fixed_winner in FIXED_PREFIX:
        assert pending.isdisjoint(lanes)
        add_sample(ready, lanes)
        assert plan[-1][2] == fixed_winner
    for _ in range(RANDOM_SAMPLES):
        free = [lane for lane in LANES if lane not in pending]
        lanes = rng.sample(free, rng.randint(0, min(3, len(free))))
        add_sample(rng.randrange(2), lanes)
    # The number of planned drain samples is fixed before the DUT is driven.
    for _ in range(len(pending)):
        add_sample(1, ())
    assert not pending
    return plan


async def replay_history(arbiter, plan, background, *, series):
    """Retain each occurrence in its lane until a checked shared acceptance."""
    pending = {}
    issued = set()
    delivered = set()
    for ready, arrivals, winner in plan:
        for offer in arrivals:
            assert offer.lane not in pending and offer.uid not in issued
            pending[offer.lane] = offer
            issued.add(offer.uid)
        payloads = tuple(pending[lane].payload if lane in pending else background[lane]
                         for lane in LANES)
        offers = {lane: offer.uid for lane, offer in pending.items()}
        checked = await history_sample(
            arbiter, offers, ready, winner, series=series, payloads=payloads,
        )
        # history_sample compares both actual predicates and all pins against
        # the plan. accepted_uid comes from the observed shared event.
        if checked.accepted_uid is not None:
            accepted = pending.pop(winner)
            assert checked.accepted_uid == accepted.uid and accepted.uid not in delivered
            delivered.add(accepted.uid)
    assert not pending and delivered == issued
    await idle_tail(arbiter, series=series, payloads=background)
    return len(delivered)


@pytest.mark.random
@pytest.mark.scenario("S-CONTEND", "S-PREEMPT", "S-NONPREEMPT", "S-REPLENISH", "S-ENV-HOLD")
async def test_random_multilane_history(arbiter_env, pytestconfig):
    """Check staggered arrivals, stalls, releases and txnID reuse under ENV-001/002/004."""
    seed = int(os.environ.get("UCV_SEED", "1"))
    assert type(seed) is int and seed > 0
    plan = plan_multilane_history(Random(seed))
    async with arbiter_env(sample_budget=len(plan) + 2) as arbiter:
        deliveries = await replay_history(arbiter, plan, PAYLOADS, series=0)
    print(f"seed={seed} samples={len(plan) + 2} checked_deliveries={deliveries}")


@pytest.mark.random
@pytest.mark.scenario("S-PAYLOAD")
async def test_random_full_width_payload(arbiter_env, pytestconfig):
    """Cross independent full-width raw DAT fields under stall and shared accept."""
    seed = int(os.environ.get("UCV_SEED", "1"))
    assert type(seed) is int and seed > 0
    rng = Random(seed)
    trials = []
    for disabled_bytes in (False, True):
        for winner in LANES:
            payloads = tuple(random_payload(rng) for _ in LANES)
            if disabled_bytes:
                # Explicit upper-bit and disabled-byte controls on every lane.
                marked = set_field(payloads[winner], "be", 0)
                data = marked[FIELD_INDEX["data"]] | (1 << 255) | 1
                data_check = marked[FIELD_INDEX["dataCheck"]] | (1 << 31)
                marked = set_field(marked, "data", data)
                marked = set_field(marked, "dataCheck", data_check)
                payloads = replace_lane(payloads, winner, marked)
            lanes = (winner,)
            if winner < LANES[-1]:
                lanes += (rng.randrange(winner + 1, len(LANES)),)
            trials.append((lanes, payloads))

    budget = sum(1 + len(lanes) + 2 for lanes, _ in trials)
    async with arbiter_env(sample_budget=budget) as arbiter:
        for series, (lanes, payloads) in enumerate(trials):
            arrivals = tuple(Transfer(lane, f"{series}/{lane}", payloads[lane]) for lane in lanes)
            plan = [(0, arrivals, lanes[0])]
            plan.extend((1, (), lane) for lane in lanes)
            await replay_history(arbiter, plan, payloads, series=series)
    print(f"seed={seed} payload_histories={len(trials)} samples={budget}")
