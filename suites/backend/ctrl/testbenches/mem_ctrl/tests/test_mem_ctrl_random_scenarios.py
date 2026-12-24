"""Constrained-random MemCtrl scenarios on the real native DUT.

Each case draws its stimulus (10-bit addresses, 6-bit ssids, sqIdx triples,
clear/redirect choices) from the `rng` fixture, which is seeded by the same
runner value that is applied to the native simulator in `conftest.py`.  A
recorded `RunToffee(seed=...)` therefore actually changes the stimulus, not
just a comment.

Expected values come only from the documented rules centralised in
`env/model.py` (`SsitShadow`, `LfstModel`, `folded_pc_ssid`,
`dispatch_hit`/`dispatch_miss`) and from the accepted input history.  No case
reads a DUT array or a DUT output back into its oracle, and no random case
replaces a missing independent judgement: every comparison below is the same
field-level contract already used by the deterministic scenarios.

Domain limits kept from the reviewed specification:

* SSIT writes never read an unscrubbed address; reads only target addresses
  written in this case after the confirmed 1024-edge scrub.
* Both-miss SSIT updates use an alias pair with the same folded ssid, because
  the provided document does not define which folded PC wins otherwise.
* `lvpred_timeout` is held at 0 (its legal domain is still open); the three
  boolean dispatch trims are held at their untrimmed value so the random
  workload does not silently turn into an unconfirmed config class.
"""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.model import (
    LfstModel,
    SsitShadow,
    folded_pc_ssid,
)


def _sampled_image(receipt):
    driven = {name: value for name, value in receipt.issue.image.items() if value}
    assert driven, "an issued transaction must drive at least one non-idle pin"
    sampled = {name: receipt.accept.snapshot.pin(name) for name in driven}
    assert sampled == driven


async def _zero_csr(env):
    await env.set_csr(
        lvpred_disable=0,
        no_spec_load=0,
        storeset_wait_store=0,
        lvpred_timeout=0,
    )


def _alias(address):
    """Return a different 10-bit address with the same folded ssid."""

    other = address ^ (1 << 9) ^ (1 << 3)
    assert 1 <= other < 1024
    assert other != address
    assert folded_pc_ssid(other) == folded_pc_ssid(address)
    return other


def _unique_triples(rng, count):
    triples = set()
    while len(triples) < count:
        triples.add((rng.randrange(2), rng.randrange(2), rng.randrange(64)))
    return list(triples)


async def _allocate(env, ssid, sqidx, lane=0):
    first, second, value = sqidx
    return await env.dispatch(
        lane=lane,
        valid=1,
        isstore=1,
        ssid=ssid,
        first_flag=first,
        second_flag=second,
        value=value,
    )


async def _dispatch_query(env, ssid, lane=0):
    return await env.dispatch(
        lane=lane,
        valid=1,
        isstore=0,
        ssid=ssid,
        first_flag=0,
        second_flag=0,
        value=0,
    )


def _check_lfst_query(receipt, model, ssid):
    """Compare one non-store response with the input-history model."""

    assert receipt.response is not None
    assert receipt.response.latency_edges == 0
    actual = receipt.response.results[0]
    valid_items = model.valid_items(ssid)
    assert actual["should_wait"] == (1 if valid_items else 0)
    assert actual["strict_should_wait"] == (1 if valid_items >= 2 else 0)
    if valid_items:
        newest = model.newest(ssid)
        assert (
            actual["first_flag"],
            actual["second_flag"],
            actual["value"],
        ) == newest


@pytest.mark.random
@pytest.mark.scenario("S-SSIT-READ-HIT")
async def test_random_ssit_read_hit_addresses(env, mem_ctrl__rng):
    """Random written addresses and lane order expand the T1 hit search."""

    rng = mem_ctrl__rng
    await env.reset(cycles=2)
    await env.advance(1024)  # confirmed post-reset valid scrub
    await _zero_csr(env)
    await env.advance(1)

    shadow = SsitShadow()
    addresses = []
    while len(addresses) < 8:
        address = rng.randrange(1, 1024)
        if address in addresses:
            continue
        addresses.append(address)
        await env.update(valid=1, ldpc=address, stpc=address)
        shadow.update(address, address)
        await env.advance(5)

    for round_index in range(2):
        lanes = [
            addresses[(round_index + lane) % len(addresses)]
            for lane in range(8)
        ]
        ops = [
            {"lane": lane, "ren": 1, "raddr": address}
            for lane, address in enumerate(lanes)
        ]
        batch = await env.read_many(ops)
        _sampled_image(batch)
        assert batch.response is not None
        assert batch.response.latency_edges == 1
        for lane, address in enumerate(lanes):
            result = batch.response.results[lane]
            assert result["valid"] == 1
            assert result["ssid"] == shadow.ssid(address)
            assert result["strict"] == 0

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0


@pytest.mark.random
@pytest.mark.scenario("S-SSIT-UPDATE-MERGE")
async def test_random_ssit_update_merge_history(env, mem_ctrl__rng):
    """Random update orders exercise min-merge and single-port propagation."""

    rng = mem_ctrl__rng
    await env.reset(cycles=2)
    await env.advance(1024)
    await _zero_csr(env)
    await env.advance(1)

    shadow = SsitShadow()
    working = []
    while len(working) < 6:
        address = rng.randrange(1, 1024)
        if address not in working:
            working.append(address)

    # Give every working address its own ssid first, so the random merge
    # history starts from a defined, independently modelled state.
    for address in working:
        await env.update(valid=1, ldpc=address, stpc=address)
        shadow.update(address, address)
        await env.advance(5)

    for _ in range(12):
        load = rng.choice(working)
        store = rng.choice(working)
        if shadow.ssid(load) is None and shadow.ssid(store) is None:
            # Should not happen after seeding, but keep the alias rule explicit.
            store = _alias(load)
        await env.update(valid=1, ldpc=load, stpc=store)
        shadow.update(load, store)
        await env.advance(5)

    for round_index in range(2):
        lanes = [
            working[(round_index + lane) % len(working)]
            for lane in range(8)
        ]
        ops = [
            {"lane": lane, "ren": 1, "raddr": address}
            for lane, address in enumerate(lanes)
        ]
        batch = await env.read_many(ops)
        _sampled_image(batch)
        assert batch.response is not None
        assert batch.response.latency_edges == 1
        for lane, address in enumerate(lanes):
            result = batch.response.results[lane]
            expected = shadow.ssid(address)
            assert result["valid"] == (1 if expected is not None else 0)
            if expected is not None:
                # R-SSIT-STRICT is a separate scenario: a both-hit equal-fold
                # update can set strict, so this merge oracle deliberately
                # scores only valid/ssid, as the deterministic merge case does.
                assert result["ssid"] == expected

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0


@pytest.mark.random
@pytest.mark.scenario("S-LFST-ALLOC-2WAY")
async def test_random_lfst_two_way_allocation(env, mem_ctrl__rng):
    """Random ssid/way history exercises the oldest-way overwrite rule."""

    rng = mem_ctrl__rng
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    model = LfstModel()
    triples = _unique_triples(rng, 24)
    for triple in triples:
        ssid = rng.randrange(64)
        await _allocate(env, ssid, triple)
        model.allocate(ssid, triple)
        await env.advance(1)
        query = await _dispatch_query(env, ssid)
        _sampled_image(query)
        _check_lfst_query(query, model, ssid)

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


@pytest.mark.random
@pytest.mark.scenario("S-DISPATCH-HIT")
async def test_random_dispatch_hit_queries(env, mem_ctrl__rng):
    """Random query order after a random state selects the newest identity."""

    rng = mem_ctrl__rng
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    model = LfstModel()
    triples = _unique_triples(rng, 18)
    populated = []
    for triple in triples:
        ssid = rng.randrange(64)
        await _allocate(env, ssid, triple)
        model.allocate(ssid, triple)
        await env.advance(1)
        if ssid not in populated and model.valid_items(ssid):
            populated.append(ssid)

    rng.shuffle(populated)
    for ssid in populated[:12]:
        query = await _dispatch_query(env, ssid)
        _sampled_image(query)
        _check_lfst_query(query, model, ssid)

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


@pytest.mark.random
@pytest.mark.scenario("S-STORE-CLEAR-HIT")
async def test_random_store_clear_hits(env, mem_ctrl__rng):
    """Random matching clears remove exactly the input-history item."""

    rng = mem_ctrl__rng
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    model = LfstModel()
    triples = _unique_triples(rng, 16)
    touched = []
    for triple in triples:
        ssid = rng.randrange(64)
        await _allocate(env, ssid, triple)
        model.allocate(ssid, triple)
        await env.advance(1)
        if ssid not in touched:
            touched.append(ssid)

    # Clear a random subset, always with the item identity that history says
    # is present and storeSetHit=1 (the hit arm of S-STORE-CLEAR-HIT).
    clear_targets = []
    for ssid in touched:
        if model.valid_items(ssid) and rng.random() < 0.6:
            clear_targets.append((ssid, model.newest(ssid)))

    for ssid, sqidx in clear_targets:
        first, second, value = sqidx
        clear = await env.store(
            lane=0,
            valid=1,
            ssid=ssid,
            first_flag=first,
            second_flag=second,
            value=value,
            store_set_hit=1,
        )
        assert clear.response is None
        model.clear(ssid, sqidx)
        await env.advance(2)

    for ssid in touched:
        query = await _dispatch_query(env, ssid)
        _sampled_image(query)
        _check_lfst_query(query, model, ssid)

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


@pytest.mark.random
@pytest.mark.scenario("S-REDIRECT-CLEAR")
async def test_random_redirect_clear(env, mem_ctrl__rng):
    """Random held items and pointer positions exercise the ring rule."""

    rng = mem_ctrl__rng
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    model = LfstModel()
    triples = _unique_triples(rng, 20)
    touched = []
    for triple in triples:
        ssid = rng.randrange(64)
        await _allocate(env, ssid, triple)
        model.allocate(ssid, triple)
        await env.advance(1)
        if ssid not in touched:
            touched.append(ssid)

    pointer = (rng.randrange(2), rng.randrange(2), rng.randrange(64))
    redirect = await env.redirect(
        valid=1,
        first_flag=pointer[0],
        second_flag=pointer[1],
        value=pointer[2],
    )
    assert redirect.response is None
    await env.advance(1)
    model.redirect(pointer)

    for ssid in touched:
        query = await _dispatch_query(env, ssid)
        _sampled_image(query)
        _check_lfst_query(query, model, ssid)

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
