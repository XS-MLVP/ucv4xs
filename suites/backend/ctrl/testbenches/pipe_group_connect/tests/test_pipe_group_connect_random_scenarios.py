"""Constrained-random real-native scenarios for PipeGroupConnect.

Stage 17 (generate_random_test_cases) adds seed-controlled random cases for the
scenarios whose payload identity, lane subsets and legal multi-cycle histories
form a space too large for directed enumeration.  The random source is the
``resolved_seed`` parameter, which conftest binds from the same
``requested_seed`` resolver used by the native fixture; the resolved value is
part of every node id so a run receipt can be reconciled against the executed
case.  The native constructor still receives that same seed through
``native_argv`` (ut_project/conftest.py).

Every case drives the real DUT only through the single-promoter environment API
(env.reset / offer / set_ready / set_flush / set_all_fire / step /
assert_reset_between_edges / run_until_idle).  Expected values come from the
offered input history plus ``env.model``, never from an observed DUT output.
Randomness here only widens legal input/history combinations; it does not
replace the directed boundary masks and control-order cases, which stay in the
existing modules.
"""
from __future__ import annotations

import os
import random

import pytest

from suites.backend.ctrl.testbenches.pipe_group_connect.env.model import expected_can_acc


LANES = 8
ALL_READY = 0xFF


pytestmark = [pytest.mark.api, pytest.mark.random]


# ---------------------------------------------------------------------------
# Shared helpers: deterministic generator, legal payloads, comparison
# ---------------------------------------------------------------------------
def _rng(resolved_seed, name):
    """Per-case generator derived from the one resolved run seed."""
    return random.Random(f"{int(resolved_seed)}:{name}")


def _random_lanes(rng, count):
    """A legal, unordered lane subset of the requested size."""
    return rng.sample(range(LANES), count)


def _random_payload(rng, env, lane, *, snapshot=None):
    """A legal payload for one lane, every field inside its declared width.

    Field names and widths come from the real bound interface, so lane 0 gets
    its own ``snapshot`` field while lanes 1-7 never do.
    """
    payload = {}
    for field, width in env.lane_widths[lane].items():
        width = int(width)
        if field == "snapshot" and snapshot is not None:
            payload[field] = int(snapshot) % (1 << width) if width else 0
        else:
            payload[field] = rng.randrange(1 << width) if width else 0
    return payload


def _distinct_payloads(rng, env, lanes, *, snapshot0=None):
    """Mutually distinct random payloads for the given lanes."""
    payloads = {}
    seen = set()
    for lane in lanes:
        while True:
            payload = _random_payload(
                rng, env, lane, snapshot=snapshot0 if lane == 0 else None
            )
            key = tuple(sorted(payload.items()))
            if key not in seen:
                seen.add(key)
                payloads[lane] = payload
                break
    return payloads


def _payload_not_equal(rng, env, lane, old):
    """A random payload that differs from a discarded identity."""
    while True:
        payload = _random_payload(rng, env, lane)
        if payload != old:
            return payload


def _lane_view(bits, lane, fields):
    return {name: int(bits[lane][name]) for name in fields[lane]}


def _assert_lane_matches(edge, lane, payload, fields):
    assert edge.out_valid[lane] == 1, "lane %d must be valid" % lane
    assert _lane_view(edge.out_bits, lane, fields) == {
        name: int(payload[name]) for name in fields[lane]
    }, "lane %d payload mismatch" % lane


def _assert_egress_matches(edge, payloads, fields):
    for lane in range(LANES):
        if lane in payloads:
            _assert_lane_matches(edge, lane, payloads[lane], fields)
        else:
            assert edge.out_valid[lane] == 0, "lane %d must stay empty" % lane


def _assert_model_matches(env, payloads):
    expected = env.model.snapshot()
    fields = env.egress_fields
    for lane in range(LANES):
        if lane in payloads:
            assert expected.valid[lane] == 1, "model lane %d must be valid" % lane
            assert _lane_view(expected.bits, lane, fields) == {
                name: int(payloads[lane][name]) for name in fields[lane]
            }, "model lane %d payload" % lane
        else:
            assert expected.valid[lane] == 0, "model lane %d must be empty" % lane


def _assert_ready_is_can_acc(edge):
    expected = expected_can_acc(edge.out_all_fire, edge.out_valid_mask)
    assert edge.in_ready == tuple(expected for _ in range(LANES))


def _assert_no_identity(edge, old_payloads):
    for lane in range(LANES):
        if edge.out_valid[lane]:
            for old in old_payloads.values():
                assert edge.out_bits[lane] != old, (
                    "old identity reappeared on lane %d" % lane
                )


def _fill(env, payloads, ready=0x00):
    """Offer the payloads, accept them on one edge, return the handles."""
    handles = {lane: env.offer(lane, payload) for lane, payload in payloads.items()}
    env.set_ready(ready)
    edge = env.step()
    return handles, edge


def _mask_of(lanes):
    return sum(1 << lane for lane in lanes)


@pytest.fixture(autouse=True)
def _record_seed_wiring(request):
    """Retain the resolved seed and the invocation source on each case."""
    callspec = getattr(request.node, "callspec", None)
    resolved = None if callspec is None else callspec.params.get("resolved_seed")
    seed_env = {key: value for key, value in os.environ.items() if "SEED" in key.upper()}
    print(
        "[random-seed-wiring] node=%s resolved=%r args=%r env=%r"
        % (request.node.nodeid, resolved, request.config.invocation_params.args, seed_env)
    )
    yield


# ---------------------------------------------------------------------------
# Payload / history randomisation, one case per tested scenario
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-LATCH-SINGLE")
def test_random_single_lane_latch(pipe_group_connect__env, resolved_seed):
    """One random lane and a width-legal payload appear one cycle later."""
    env = pipe_group_connect__env
    rng = _rng(resolved_seed, "latch-single")
    env.reset()
    assert env.is_idle

    lane = rng.randrange(LANES)
    payload = _random_payload(rng, env, lane)
    handle = env.offer(lane, payload)
    env.set_ready(0x00)
    edge = env.step()

    assert env.accepted == (handle,)
    assert edge.out_valid_mask == 1 << lane
    _assert_egress_matches(edge, {lane: payload}, env.egress_fields)
    _assert_model_matches(env, {lane: payload})
    _assert_ready_is_can_acc(edge)

    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    ledger = env.ledger()
    assert ledger["offered"] == 1
    assert ledger["accepted"] == 1
    assert ledger["cancelled"] == 0


@pytest.mark.scenario("SC-LATCH-MULTI")
def test_random_multi_lane_latch_keeps_identity(pipe_group_connect__env, resolved_seed):
    """A random non-full lane subset is latched with per-lane identity."""
    env = pipe_group_connect__env
    rng = _rng(resolved_seed, "latch-multi")
    env.reset()
    assert env.is_idle

    lanes = _random_lanes(rng, rng.randint(2, LANES - 1))
    payloads = _distinct_payloads(rng, env, lanes)
    handles, edge = _fill(env, payloads)

    accepted = {record.lane: record for record in env.accepted}
    assert set(accepted) == set(lanes)
    for lane in lanes:
        assert accepted[lane] == handles[lane]
    assert edge.out_valid_mask == _mask_of(lanes)
    _assert_egress_matches(edge, payloads, env.egress_fields)
    _assert_model_matches(env, payloads)
    _assert_ready_is_can_acc(edge)

    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    assert env.outstanding == ()
    ledger = env.ledger()
    assert ledger["offered"] == len(lanes)
    assert ledger["accepted"] == len(lanes)
    assert ledger["cancelled"] == 0


@pytest.mark.scenario("SC-LANE-ISO-ALL8")
def test_random_all8_isolation_and_snapshot(pipe_group_connect__env, resolved_seed):
    """All eight lanes keep distinct identities; snapshot lives only on lane 0."""
    env = pipe_group_connect__env
    rng = _rng(resolved_seed, "lane-iso-all8")
    env.reset()
    assert env.is_idle

    snapshot = rng.randint(0, 1)
    lanes = list(range(LANES))
    payloads = _distinct_payloads(rng, env, lanes, snapshot0=snapshot)
    handles, edge = _fill(env, payloads)

    assert env.accepted == tuple(handles[lane] for lane in lanes)
    assert edge.out_valid_mask == ALL_READY
    _assert_egress_matches(edge, payloads, env.egress_fields)
    _assert_model_matches(env, payloads)
    assert edge.out_bits[0]["snapshot"] == snapshot
    for lane in range(1, LANES):
        assert "snapshot" not in edge.out_bits[lane]
    for left in range(LANES):
        for right in range(left + 1, LANES):
            assert edge.out_bits[left] != edge.out_bits[right]

    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    ledger = env.ledger()
    assert ledger["offered"] == LANES
    assert ledger["accepted"] == LANES
    assert ledger["cancelled"] == 0


@pytest.mark.scenario("SC-DRAIN-HOLD")
def test_random_backpressure_holds_then_clears(pipe_group_connect__env, resolved_seed):
    """Random held entries survive backpressure unchanged, then clear on ready."""
    env = pipe_group_connect__env
    rng = _rng(resolved_seed, "drain-hold")
    env.reset()
    assert env.is_idle

    lanes = _random_lanes(rng, rng.randint(1, LANES))
    payloads = _distinct_payloads(rng, env, lanes)
    mask = _mask_of(lanes)
    _, filled = _fill(env, payloads)
    assert filled.out_valid_mask == mask
    assert filled.out_all_fire == 0

    # Two or more backpressure edges: every held lane keeps valid and payload.
    for _ in range(rng.randint(2, 4)):
        edge = env.step()
        assert edge.out_valid_mask == mask
        for lane in lanes:
            assert edge.out_bits[lane] == payloads[lane]
        _assert_model_matches(env, payloads)
        _assert_ready_is_can_acc(edge)
        assert edge.in_ready == (0,) * LANES

    # Release a random non-empty subset; the others must keep holding.
    release = _random_lanes(rng, rng.randint(1, len(lanes)))
    held = [lane for lane in lanes if lane not in release]
    env.set_ready(_mask_of(release))
    edge = env.step()
    assert edge.out_valid_mask == _mask_of(held)
    for lane in held:
        _assert_lane_matches(edge, lane, payloads[lane], env.egress_fields)
    for lane in release:
        assert edge.out_valid[lane] == 0
    _assert_model_matches(env, {lane: payloads[lane] for lane in held})
    _assert_ready_is_can_acc(edge)

    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    ledger = env.ledger()
    assert ledger["offered"] == len(lanes)
    assert ledger["accepted"] == len(lanes)
    assert ledger["cancelled"] == 0


@pytest.mark.scenario("SC-PARTIAL-CLEAR")
def test_random_ready_mask_partial_clear(pipe_group_connect__env, resolved_seed):
    """A random mixed ready mask clears only the ready-high valid lanes."""
    env = pipe_group_connect__env
    rng = _rng(resolved_seed, "partial-clear")
    env.reset()
    assert env.is_idle

    lanes = list(range(LANES))
    payloads = _distinct_payloads(rng, env, lanes)
    _, filled = _fill(env, payloads)
    assert filled.out_valid_mask == ALL_READY

    clear_lanes = _random_lanes(rng, rng.randint(1, LANES - 1))
    mask = _mask_of(clear_lanes)
    held_lanes = [lane for lane in lanes if lane not in clear_lanes]
    env.set_ready(mask)
    edge = env.step()

    assert edge.out_valid_mask == _mask_of(held_lanes)
    for lane in clear_lanes:
        assert edge.out_valid[lane] == 0
    for lane in held_lanes:
        _assert_lane_matches(edge, lane, payloads[lane], env.egress_fields)
    held_payloads = {lane: payloads[lane] for lane in held_lanes}
    _assert_model_matches(env, held_payloads)
    _assert_ready_is_can_acc(edge)
    assert edge.in_ready == (0,) * LANES

    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    ledger = env.ledger()
    assert ledger["offered"] == LANES
    assert ledger["accepted"] == LANES
    assert ledger["cancelled"] == 0


@pytest.mark.scenario("SC-BYPASS-REPLACE")
def test_random_new_valid_mask_replaces_old(pipe_group_connect__env, resolved_seed):
    """A legal all-fire replaces a random new-valid subset; no old identity stays."""
    env = pipe_group_connect__env
    rng = _rng(resolved_seed, "bypass-replace")
    env.reset()
    assert env.is_idle

    old = {lane: _random_payload(rng, env, lane) for lane in range(LANES)}
    _fill(env, old, ready=ALL_READY)
    premise = env.snapshot
    assert premise.out_valid_mask == ALL_READY
    assert premise.out_ready_mask == ALL_READY

    new_lanes = _random_lanes(rng, rng.randint(0, LANES))
    new = {
        lane: _payload_not_equal(rng, env, lane, old[lane]) for lane in new_lanes
    }
    for lane, payload in new.items():
        env.offer(lane, payload)
    env.set_all_fire(1)
    fired = env.step()

    assert fired.out_all_fire == 1
    assert fired.out_valid_mask == _mask_of(new_lanes)
    _assert_egress_matches(fired, new, env.egress_fields)
    _assert_model_matches(env, new)
    _assert_ready_is_can_acc(fired)
    for lane in new_lanes:
        assert fired.out_bits[lane] != old[lane]

    env.set_all_fire(0)
    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    ledger = env.ledger()
    assert ledger["offered"] == LANES + len(new_lanes)
    assert ledger["accepted"] == LANES + len(new_lanes)
    assert ledger["cancelled"] == 0


@pytest.mark.scenario("SC-FLUSH-DISCARD")
def test_random_flush_discards_and_ready_stays_can_acc(pipe_group_connect__env, resolved_seed):
    """A random flush edge clears a random valid subset without gating ready."""
    env = pipe_group_connect__env
    rng = _rng(resolved_seed, "flush-discard")
    env.reset()
    assert env.is_idle

    lanes = _random_lanes(rng, rng.randint(1, LANES))
    olds = _distinct_payloads(rng, env, lanes)
    _, filled = _fill(env, olds)
    assert filled.out_valid_mask == _mask_of(lanes)

    env.set_flush(1)
    env.set_ready(rng.randrange(1 << LANES))
    flushed = env.step()
    assert flushed.flush == 1
    assert flushed.out_valid_mask == 0
    _assert_ready_is_can_acc(flushed)
    _assert_no_identity(flushed, olds)

    env.set_flush(0)
    fresh_lane = rng.randrange(LANES)
    fresh = _random_payload(rng, env, fresh_lane)
    env.offer(fresh_lane, fresh)
    env.set_ready(0x00)
    accepted = env.step()
    assert accepted.out_valid_mask == (1 << fresh_lane)
    _assert_lane_matches(accepted, fresh_lane, fresh, env.egress_fields)
    _assert_no_identity(accepted, olds)

    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    ledger = env.ledger()
    assert ledger["offered"] == len(lanes) + 1
    assert ledger["accepted"] == len(lanes) + 1
    assert ledger["cancelled"] == 0


@pytest.mark.scenario("SC-RESET-ASYNC")
def test_random_async_reset_between_edges(pipe_group_connect__env, resolved_seed):
    """Reset asserted between edges clears a random valid subset immediately."""
    env = pipe_group_connect__env
    rng = _rng(resolved_seed, "reset-async")
    env.reset()
    assert env.is_idle

    lanes = _random_lanes(rng, rng.randint(1, LANES))
    olds = _distinct_payloads(rng, env, lanes)
    _, filled = _fill(env, olds)
    assert filled.out_valid_mask == _mask_of(lanes)

    between = env.assert_reset_between_edges()
    assert between.reset == 1
    assert between.out_valid_mask == 0

    held = env.step(reset=1)
    assert held.reset == 1
    assert held.out_valid_mask == 0

    env.release_reset_between_edges()
    fresh_lane = rng.randrange(LANES)
    fresh = _random_payload(rng, env, fresh_lane)
    env.offer(fresh_lane, fresh)
    env.set_ready(0x00)
    accepted = env.step()
    assert accepted.reset == 0
    assert accepted.out_valid_mask == (1 << fresh_lane)
    _assert_lane_matches(accepted, fresh_lane, fresh, env.egress_fields)
    _assert_no_identity(accepted, olds)

    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    assert len(env.reset_ready_observed) >= 1
    ledger = env.ledger()
    assert ledger["offered"] == len(lanes) + 1
    assert ledger["accepted"] == len(lanes) + 1
    assert ledger["cancelled"] == 0


@pytest.mark.scenario("SC-RECOVERY-REACCEPT")
def test_random_recovery_reaccepts_fresh_identity(pipe_group_connect__env, resolved_seed):
    """Flush- and reset-origin recovery both accept a fresh random identity."""
    env = pipe_group_connect__env
    rng = _rng(resolved_seed, "recovery-reaccept")

    def _recovery_round(clear_kind, tag_offset):
        env.reset()
        assert env.is_idle
        lanes = _random_lanes(rng, rng.randint(1, LANES))
        olds = _distinct_payloads(rng, env, lanes)
        _, filled = _fill(env, olds)
        assert filled.out_valid_mask == _mask_of(lanes)

        if clear_kind == "flush":
            env.set_flush(1)
            env.set_ready(ALL_READY)
            cleared = env.step()
            assert cleared.flush == 1
            assert cleared.out_valid_mask == 0
            env.set_flush(0)
        else:
            between = env.assert_reset_between_edges()
            assert between.out_valid_mask == 0
            env.step(reset=1)
            assert env.snapshot.out_valid_mask == 0
            env.release_reset_between_edges()

        new_lanes = _random_lanes(rng, rng.randint(1, LANES))
        fresh = {}
        for lane in new_lanes:
            payload = _random_payload(rng, env, lane)
            old = olds.get(lane)
            while old is not None and payload == old:
                payload = _random_payload(rng, env, lane)
            fresh[lane] = payload
        for lane, payload in fresh.items():
            env.offer(lane, payload)
        env.set_ready(0x00)
        accepted = env.step()
        assert accepted.out_valid_mask == _mask_of(new_lanes)
        _assert_egress_matches(accepted, fresh, env.egress_fields)
        _assert_model_matches(env, fresh)
        _assert_no_identity(accepted, olds)

        env.set_ready(ALL_READY)
        env.run_until_idle()
        assert env.is_idle
        assert env.outstanding == ()
        return len(lanes) + len(new_lanes)

    total = _recovery_round("flush", 0)
    total += _recovery_round("reset", 1)
    ledger = env.ledger()
    assert ledger["cancelled"] == 0
    assert ledger["outstanding"] == 0
    assert ledger["offered"] == total
    assert ledger["accepted"] == total
