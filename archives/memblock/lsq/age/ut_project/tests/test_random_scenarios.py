"""Constrained-random real-DUT scenarios for AgeDetector_36.

Every case is classified `@pytest.mark.random` and linked to a declared
verification scenario through `@pytest.mark.scenario(...)`.  Stimulus is
generated deterministically from the requested ToffeeUT seed
(`--toffee-ut-seed`), driven only through the `env` transaction API, and
checked against the independent arrival-order model both inside the checker
and with local explicit expectations.  Illegal ready, stale-ready post-edge
comparisons and 40-entry slots are never generated.
"""

from __future__ import annotations

import random

import pytest

from transactions import BeatRequest, TransactionPhase, bitmask, onehot

ALL_IDS = tuple(range(12))


def _req(ports=(0, 0, 0), deq=0, ready=0, reset=0):
    return BeatRequest(enq_ports=tuple(ports), deq=deq, ready=ready, reset=reset)


def _seed(request):
    """Read the same requested seed the root fixture wires into the native DUT."""
    return int(request.config.getoption("--toffee-ut-seed"))


def _oldest(ready, order):
    for uid in order:
        if ready & (1 << uid):
            return 1 << uid
    return 0


def _alive_mask(order):
    mask = 0
    for uid in order:
        mask |= 1 << uid
    return mask


def _apply_order(order, ports, deq, reset=0):
    if reset:
        return []
    remaining = [uid for uid in order if not (deq & (1 << uid))]
    for mask in ports:
        if mask:
            uid = mask.bit_length() - 1
            if deq & (1 << uid):
                continue  # same-cycle same-id delete priority
            remaining.append(uid)
    return remaining


def _random_subset(rng, mask):
    ids = [uid for uid in ALL_IDS if mask & (1 << uid)]
    if not ids:
        return 0
    count = rng.randint(0, len(ids))
    chosen = rng.sample(ids, count)
    return bitmask(*chosen) if chosen else 0


def _ports_for(rng, ids):
    ports = [0, 0, 0]
    chosen_ports = rng.sample(range(3), len(ids))
    for port, uid in zip(chosen_ports, ids):
        ports[port] = onehot(uid)
    return tuple(ports)


async def _beat_and_check(env, order, request, scenario):
    """Drive one beat and verify lifecycle, independent expected and local model."""
    before = tuple(order)
    txn = await env.transact(request, scenario=scenario)
    assert txn.phase is TransactionPhase.COMPLETED
    assert txn.launched is True
    assert txn.accepted is True
    assert txn.completed is True
    assert txn.pre_snapshot is not None
    assert txn.post_snapshot is not None
    assert env.outstanding == 0
    obs = txn.observation
    assert obs.pre_order == before
    assert obs.pre_io_out == _oldest(request.ready, before)
    after = _apply_order(before, request.enq_ports, request.deq, request.reset)
    assert obs.post_order == tuple(after)
    post_alive = _alive_mask(after)
    post_legal = (request.ready & ~post_alive) == 0
    assert obs.post_legal is post_legal
    if post_legal:
        assert obs.post_compared is True
        assert obs.post_io_out == _oldest(request.ready, after)
    else:
        assert obs.post_compared is False
    order[:] = after
    return obs


async def _finish(env):
    summary = await env.finish()
    assert summary["failures"] == 0
    assert summary["scoreboard_failed"] == 0
    assert summary["failed_beats"] == 0
    assert summary["rejected_requests"] == 0
    assert summary["outstanding"] == 0
    assert summary["conservation_ok"] is True
    assert summary["completed_beats"] == summary["offered_beats"]
    assert summary["pre_compared"] == summary["compared_beats"]
    assert (
        summary["post_compared"] + summary["post_out_of_domain"]
        == summary["compared_beats"]
    )
    return summary


async def _reset(env, order, scenario):
    await _beat_and_check(env, order, BeatRequest.reset_beat(), scenario)
    await _beat_and_check(env, order, BeatRequest.idle(), scenario)


@pytest.mark.random
@pytest.mark.scenario("S-RESET-ACTIVE")
async def test_random_reset_active_arbitrary_history(env, request):
    """Random prior pools and post-reset rebuild orders cancel old lifecycles."""
    rng = random.Random(_seed(request))
    scenario = "S-RESET-ACTIVE"
    order = []
    for _round in range(4):
        await _reset(env, order, scenario)
        pool_ids = rng.sample(ALL_IDS, rng.randint(2, 9))
        idx = 0
        while idx < len(pool_ids):
            n = rng.randint(1, 3)
            ids = pool_ids[idx:idx + n]
            idx += n
            alive = _alive_mask(order)
            await _beat_and_check(
                env, order,
                _req(_ports_for(rng, ids), ready=_random_subset(rng, alive)),
                scenario,
            )
        alive = _alive_mask(order)
        for _q in range(3):
            await _beat_and_check(
                env, order, BeatRequest.idle(ready=_random_subset(rng, alive)), scenario
            )
        reset_obs = await _beat_and_check(
            env, order, BeatRequest.reset_beat(), scenario
        )
        assert reset_obs.pre_alive == alive
        assert reset_obs.post_alive == 0
        assert order == []
        await _beat_and_check(env, order, BeatRequest.idle(), scenario)
        rebuild = rng.sample(ALL_IDS, rng.randint(2, 8))
        for uid in rebuild:
            port = rng.randrange(3)
            ports = [0, 0, 0]
            ports[port] = onehot(uid)
            alive = _alive_mask(order)
            await _beat_and_check(
                env, order,
                _req(tuple(ports), ready=_random_subset(rng, alive)),
                scenario,
            )
            await _beat_and_check(
                env, order,
                BeatRequest.idle(ready=_random_subset(rng, _alive_mask(order))),
                scenario,
            )
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-ORDER-SINGLE")
async def test_random_order_single_permutations(env, request):
    """Random single-port arrival permutations and delete/re-enqueue order."""
    rng = random.Random(_seed(request))
    scenario = "S-ORDER-SINGLE"
    order = []
    await _reset(env, order, scenario)
    for uid in rng.sample(ALL_IDS, len(ALL_IDS)):
        port = rng.randrange(3)
        ports = [0, 0, 0]
        ports[port] = onehot(uid)
        alive = _alive_mask(order)
        await _beat_and_check(
            env, order,
            _req(tuple(ports), ready=_random_subset(rng, alive)),
            scenario,
        )
        if rng.random() < 0.7:
            await _beat_and_check(
                env, order,
                BeatRequest.idle(ready=_random_subset(rng, _alive_mask(order))),
                scenario,
            )
    await _beat_and_check(
        env, order, BeatRequest.idle(ready=_alive_mask(order)), scenario
    )
    for _ in range(18):
        alive = _alive_mask(order)
        if order and rng.random() < 0.5:
            uid = rng.choice(order)
            survivors = alive & ~onehot(uid)
            await _beat_and_check(
                env, order,
                _req(deq=onehot(uid), ready=_random_subset(rng, survivors)),
                scenario,
            )
        else:
            candidates = [u for u in ALL_IDS if not (alive & (1 << u))]
            if candidates:
                uid = rng.choice(candidates)
                port = rng.randrange(3)
                ports = [0, 0, 0]
                ports[port] = onehot(uid)
                await _beat_and_check(
                    env, order,
                    _req(tuple(ports), ready=_random_subset(rng, alive)),
                    scenario,
                )
        if order and rng.random() < 0.5:
            subset_ids = rng.sample(order, min(2, len(order)))
            await _beat_and_check(
                env, order, BeatRequest.idle(ready=bitmask(*subset_ids)), scenario
            )
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-ORDER-MULTI")
async def test_random_order_multi_sparse_ports(env, request):
    """Random multi-port/sparse-port enqueue combinations keep port 0->1->2 age."""
    rng = random.Random(_seed(request))
    scenario = "S-ORDER-MULTI"
    order = []
    await _reset(env, order, scenario)
    for _ in range(40):
        alive = _alive_mask(order)
        candidates = [u for u in ALL_IDS if not (alive & (1 << u))]
        if not candidates:
            del_ids = rng.sample(order, rng.randint(1, min(3, len(order))))
            survivors = alive & ~bitmask(*del_ids)
            await _beat_and_check(
                env, order,
                _req(deq=bitmask(*del_ids), ready=_random_subset(rng, survivors)),
                scenario,
            )
            continue
        n = min(rng.randint(1, 3), len(candidates))
        ids = rng.sample(candidates, n)
        ports = _ports_for(rng, ids)
        await _beat_and_check(
            env, order,
            _req(ports, ready=_random_subset(rng, alive)),
            scenario,
        )
        if n >= 2:
            subset_ids = rng.sample(ids, 2)
            await _beat_and_check(
                env, order, BeatRequest.idle(ready=bitmask(*subset_ids)), scenario
            )
        if alive and rng.random() < 0.35:
            del_ids = rng.sample(order, rng.randint(1, min(2, len(order))))
            survivors = _alive_mask(order) & ~bitmask(*del_ids)
            await _beat_and_check(
                env, order,
                _req(deq=bitmask(*del_ids), ready=_random_subset(rng, survivors)),
                scenario,
            )
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-READY-DOMAINS")
async def test_random_ready_subset_domains(env, request):
    """Random ready subsets over random alive pools select oldest eligible."""
    rng = random.Random(_seed(request))
    scenario = "S-READY-DOMAINS"
    order = []
    await _reset(env, order, scenario)
    for _round in range(3):
        alive = _alive_mask(order)
        if alive:
            await _beat_and_check(
                env, order, _req(deq=alive, ready=0), scenario
            )
        pool = rng.sample(ALL_IDS, rng.randint(4, 12))
        idx = 0
        while idx < len(pool):
            n = rng.randint(1, 3)
            ids = pool[idx:idx + n]
            idx += n
            alive = _alive_mask(order)
            await _beat_and_check(
                env, order,
                _req(_ports_for(rng, ids), ready=_random_subset(rng, alive)),
                scenario,
            )
        alive = _alive_mask(order)
        ready_list = [0, alive]
        if order:
            ready_list.append(onehot(order[0]))
            ready_list.append(alive & ~onehot(order[0]))
            ready_list.append(onehot(order[-1]))
        for _ in range(15):
            ready_list.append(_random_subset(rng, alive))
        for ready in ready_list:
            await _beat_and_check(
                env, order, BeatRequest.idle(ready=ready), scenario
            )
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-REMOVE-SINGLE-MULTI")
async def test_random_remove_multi_idempotent(env, request):
    """Random single/multi/all/idempotent deq bitmaps and legal post queries."""
    rng = random.Random(_seed(request))
    scenario = "S-REMOVE-SINGLE-MULTI"
    order = []
    await _reset(env, order, scenario)
    for _ in range(60):
        alive = _alive_mask(order)
        if rng.random() < 0.4:
            candidates = [u for u in ALL_IDS if not (alive & (1 << u))]
            if candidates:
                n = min(rng.randint(1, 3), len(candidates))
                ids = rng.sample(candidates, n)
                await _beat_and_check(
                    env, order,
                    _req(_ports_for(rng, ids), ready=_random_subset(rng, alive)),
                    scenario,
                )
                alive = _alive_mask(order)
        deq = 0
        if alive:
            mode = rng.choice(["single", "multi", "all", "non_alive", "mixed"])
            if mode == "single":
                deq = onehot(rng.choice(order))
            elif mode == "multi":
                deq = bitmask(*rng.sample(order, rng.randint(1, len(order))))
            elif mode == "all":
                deq = alive
            elif mode == "non_alive":
                non = [u for u in ALL_IDS if not (alive & (1 << u))]
                if non:
                    deq = onehot(rng.choice(non))
            else:
                count = rng.randint(0, len(order))
                chosen = rng.sample(order, count)
                deq = bitmask(*chosen) if chosen else 0
        if rng.random() < 0.5:
            ready = _random_subset(rng, alive)
        else:
            ready = _random_subset(rng, alive & ~deq)
        await _beat_and_check(
            env, order, _req(deq=deq, ready=ready), scenario
        )
        if rng.random() < 0.5:
            await _beat_and_check(
                env, order,
                BeatRequest.idle(ready=_random_subset(rng, _alive_mask(order))),
                scenario,
            )
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-OVERLAP-DIFF")
async def test_random_overlap_diff_delete_and_enq(env, request):
    """Random same-cycle delete-old + enqueue-new atomic combinations."""
    rng = random.Random(_seed(request))
    scenario = "S-OVERLAP-DIFF"
    order = []
    await _reset(env, order, scenario)
    for _ in range(50):
        alive = _alive_mask(order)
        if not order:
            ids = rng.sample(ALL_IDS, rng.randint(1, 3))
            await _beat_and_check(
                env, order, _req(_ports_for(rng, ids)), scenario
            )
            continue
        n_del = rng.randint(1, min(2, len(order)))
        del_ids = rng.sample(order, n_del)
        deq = bitmask(*del_ids)
        survivors = alive & ~deq
        candidates = [
            u for u in ALL_IDS
            if not (survivors & (1 << u)) and u not in del_ids
        ]
        if not candidates:
            await _beat_and_check(
                env, order,
                _req(deq=deq, ready=_random_subset(rng, survivors)),
                scenario,
            )
            continue
        n_enq = min(rng.randint(1, 2), len(candidates))
        new_ids = rng.sample(candidates, n_enq)
        ports = _ports_for(rng, new_ids)
        if rng.random() < 0.7:
            ready = _random_subset(rng, survivors)
        else:
            ready = _random_subset(rng, alive)
        await _beat_and_check(
            env, order, _req(ports, deq=deq, ready=ready), scenario
        )
        if order:
            subset_ids = rng.sample(order, min(2, len(order)))
            await _beat_and_check(
                env, order, BeatRequest.idle(ready=bitmask(*subset_ids)), scenario
            )
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-OVERLAP-SAME")
async def test_random_overlap_same_delete_priority(env, request):
    """Random same-id enq+deq delete priority and independent rebuild."""
    rng = random.Random(_seed(request))
    scenario = "S-OVERLAP-SAME"
    order = []
    await _reset(env, order, scenario)
    initial = rng.sample(ALL_IDS, rng.randint(2, 8))
    await _beat_and_check(
        env, order, _req(_ports_for(rng, initial[:min(3, len(initial))])), scenario
    )
    for uid in initial[3:]:
        port = rng.randrange(3)
        ports = [0, 0, 0]
        ports[port] = onehot(uid)
        await _beat_and_check(
            env, order, _req(tuple(ports)), scenario
        )
    for _ in range(40):
        alive = _alive_mask(order)
        if order and rng.random() < 0.8:
            target = rng.choice(order)
        else:
            non = [u for u in ALL_IDS if not (alive & (1 << u))]
            target = rng.choice(non) if non else rng.choice(order)
        port = rng.randrange(3)
        ports = [0, 0, 0]
        ports[port] = onehot(target)
        survivors = alive & ~onehot(target)
        if rng.random() < 0.7:
            ready = _random_subset(rng, survivors)
        else:
            ready = _random_subset(rng, alive)
        obs = await _beat_and_check(
            env, order,
            _req(tuple(ports), deq=onehot(target), ready=ready),
            scenario,
        )
        assert (obs.post_alive & onehot(target)) == 0
        port2 = rng.randrange(3)
        ports2 = [0, 0, 0]
        ports2[port2] = onehot(target)
        await _beat_and_check(
            env, order,
            _req(tuple(ports2), ready=_random_subset(rng, _alive_mask(order))),
            scenario,
        )
        await _beat_and_check(
            env, order, BeatRequest.idle(ready=onehot(target)), scenario
        )
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-REUSE-ROUNDS")
async def test_random_reuse_rounds_twelve_slots(env, request):
    """Random 12-slot fill order and multi-round delete/re-enqueue reuse."""
    rng = random.Random(_seed(request))
    scenario = "S-REUSE-ROUNDS"
    order = []
    await _reset(env, order, scenario)
    perm = rng.sample(ALL_IDS, len(ALL_IDS))
    idx = 0
    while idx < len(perm):
        n = min(rng.randint(1, 3), len(perm) - idx)
        ids = perm[idx:idx + n]
        idx += n
        await _beat_and_check(
            env, order,
            _req(_ports_for(rng, ids), ready=_random_subset(rng, _alive_mask(order))),
            scenario,
        )
    for _round in range(6):
        alive = _alive_mask(order)
        del_ids = rng.sample(order, min(rng.randint(1, 3), len(order)))
        deq = bitmask(*del_ids)
        await _beat_and_check(
            env, order,
            _req(deq=deq, ready=_random_subset(rng, alive & ~deq)),
            scenario,
        )
        for uid in rng.sample(del_ids, len(del_ids)):
            port = rng.randrange(3)
            ports = [0, 0, 0]
            ports[port] = onehot(uid)
            await _beat_and_check(
                env, order,
                _req(tuple(ports), ready=_random_subset(rng, _alive_mask(order))),
                scenario,
            )
            await _beat_and_check(
                env, order, BeatRequest.idle(ready=onehot(uid)), scenario
            )
        await _beat_and_check(
            env, order, BeatRequest.idle(ready=_alive_mask(order)), scenario
        )
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-TIMING-PRE-POST")
async def test_random_timing_pre_post_delete_oldest(env, request):
    """Random ready-oldest deletions with stale pre ready and legal successor."""
    rng = random.Random(_seed(request))
    scenario = "S-TIMING-PRE-POST"
    order = []
    await _reset(env, order, scenario)
    for _ in range(30):
        alive = _alive_mask(order)
        if len(order) < 2:
            candidates = [u for u in ALL_IDS if not (alive & (1 << u))]
            n = min(rng.randint(2, 3), len(candidates))
            ids = rng.sample(candidates, n)
            await _beat_and_check(
                env, order,
                _req(_ports_for(rng, ids), ready=_random_subset(rng, alive)),
                scenario,
            )
            continue
        ready_pre = _random_subset(rng, alive)
        if ready_pre == 0:
            ready_pre = alive
        oldest = _oldest(ready_pre, order).bit_length() - 1
        deq = onehot(oldest)
        obs = await _beat_and_check(
            env, order,
            _req(deq=deq, ready=ready_pre),
            scenario,
        )
        assert obs.post_legal is False and obs.post_compared is False
        alive_next = _alive_mask(order)
        await _beat_and_check(
            env, order,
            BeatRequest.idle(ready=_random_subset(rng, alive_next)),
            scenario,
        )
        candidates = [u for u in ALL_IDS if not (alive_next & (1 << u))]
        if candidates and alive_next:
            uid = rng.choice(candidates)
            port = rng.randrange(3)
            ports = [0, 0, 0]
            ports[port] = onehot(uid)
            await _beat_and_check(
                env, order,
                _req(tuple(ports), ready=_random_subset(rng, alive_next)),
                scenario,
            )
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-POOL-RTL12")
async def test_random_pool_12_slots_permutations(env, request):
    """Random full-pool permutations, endpoint queries and reuse on 12 slots."""
    rng = random.Random(_seed(request))
    scenario = "S-POOL-RTL12"
    order = []
    await _reset(env, order, scenario)
    for _round in range(3):
        alive = _alive_mask(order)
        if alive:
            await _beat_and_check(env, order, _req(deq=alive, ready=0), scenario)
        perm = rng.sample(ALL_IDS, len(ALL_IDS))
        idx = 0
        while idx < len(perm):
            n = min(rng.randint(1, 3), len(perm) - idx)
            ids = perm[idx:idx + n]
            idx += n
            await _beat_and_check(
                env, order,
                _req(_ports_for(rng, ids), ready=_random_subset(rng, _alive_mask(order))),
                scenario,
            )
        alive = _alive_mask(order)
        assert alive == (1 << 12) - 1
        for ready in [
            alive,
            bitmask(0, 11),
            onehot(0),
            onehot(11),
            alive & ~onehot(0),
            alive & ~onehot(11),
        ]:
            await _beat_and_check(
                env, order, BeatRequest.idle(ready=ready), scenario
            )
        for uid in rng.sample(ALL_IDS, len(ALL_IDS)):
            await _beat_and_check(
                env, order, BeatRequest.idle(ready=onehot(uid)), scenario
            )
        for _ in range(10):
            await _beat_and_check(
                env, order,
                BeatRequest.idle(ready=_random_subset(rng, alive)),
                scenario,
            )
        del_ids = rng.sample(ALL_IDS, rng.randint(1, 4))
        deq = bitmask(*del_ids)
        await _beat_and_check(
            env, order,
            _req(deq=deq, ready=_random_subset(rng, alive & ~deq)),
            scenario,
        )
        for uid in rng.sample(del_ids, len(del_ids)):
            port = rng.randrange(3)
            ports = [0, 0, 0]
            ports[port] = onehot(uid)
            await _beat_and_check(
                env, order,
                _req(tuple(ports), ready=_random_subset(rng, _alive_mask(order))),
                scenario,
            )
            await _beat_and_check(
                env, order, BeatRequest.idle(ready=onehot(uid)), scenario
            )
    await _finish(env)
