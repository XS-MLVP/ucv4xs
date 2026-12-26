"""Real-DUT basic transaction API functional scenarios for AgeDetector_36.

Each case is marked `@pytest.mark.api` and links to a declared verification
scenario id through `@pytest.mark.scenario(...)`.  Cases drive legal held
input levels only through the `env` transaction API (never raw pins), assert
the launch/accept/observe/complete lifecycle on real DUT beats, check the
first applicable contract response against the independent arrival-order
formula, and finish with the bounded conservation summary.
"""

from __future__ import annotations

import pytest

from transactions import BeatRequest, TransactionPhase, bitmask, onehot


def _req(ports=(0, 0, 0), deq=0, ready=0, reset=0):
    return BeatRequest(enq_ports=tuple(ports), deq=deq, ready=ready, reset=reset)


def _oldest(ready, order):
    """Independent contract formula: oldest alive id inside ready."""
    for uid in order:
        if ready & (1 << uid):
            return 1 << uid
    return 0


async def _beat(env, request, scenario):
    """Run one full transaction and verify the real lifecycle points."""
    txn = await env.transact(request, scenario=scenario)
    assert txn.phase is TransactionPhase.COMPLETED
    assert txn.launched is True
    assert txn.accepted is True
    assert txn.completed is True
    assert txn.pre_snapshot is not None
    assert txn.post_snapshot is not None
    assert env.outstanding == 0
    return txn.observation


async def _finish(env):
    """Bounded completion: no outstanding beats, no failures, conserved counts."""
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


@pytest.mark.api
@pytest.mark.scenario("S-RESET-INIT")
async def test_reset_init_rebuild_order(env):
    """S-RESET-INIT: reset clears state; release and rebuild follow new order."""
    reset_obs, release_obs = await env.reset(scenario="S-RESET-INIT")
    assert reset_obs.reset == 1
    assert reset_obs.pre_io_out == 0 and reset_obs.post_io_out == 0
    assert release_obs.pre_io_out == 0 and release_obs.post_io_out == 0
    assert release_obs.post_alive == 0

    obs = await _beat(
        env, _req(ports=(onehot(7), onehot(2), 0)), "S-RESET-INIT"
    )
    assert obs.post_order == (7, 2)
    order = (7, 2)

    obs = await _beat(env, BeatRequest.idle(ready=0), "S-RESET-INIT")
    assert obs.pre_io_out == 0 and obs.post_io_out == 0

    # Non-empty ready selects the new-order oldest (port 0 id 7), not min id 2.
    obs = await _beat(env, BeatRequest.idle(ready=bitmask(7, 2)), "S-RESET-INIT")
    assert obs.pre_io_out == onehot(7) and obs.post_io_out == onehot(7)
    assert obs.pre_io_out == _oldest(bitmask(7, 2), order)

    obs = await _beat(env, BeatRequest.idle(ready=onehot(2)), "S-RESET-INIT")
    assert obs.pre_io_out == onehot(2) and obs.post_io_out == onehot(2)

    summary = await _finish(env)
    assert summary["cancelled_lifecycles"] == 0
    assert summary["model_order"] == order


@pytest.mark.api
@pytest.mark.scenario("S-RESET-ACTIVE")
async def test_active_reset_clears_and_rebuilds_reverse_order(env):
    """S-RESET-ACTIVE: reset cancels old lifecycles; rebuild in reverse order."""
    await env.reset(scenario="S-RESET-ACTIVE")
    obs = await _beat(
        env, _req(ports=(onehot(1), onehot(4), 0)), "S-RESET-ACTIVE"
    )
    assert obs.post_order == (1, 4)

    obs = await _beat(env, BeatRequest.idle(ready=bitmask(1, 4)), "S-RESET-ACTIVE")
    assert obs.pre_io_out == onehot(1) and obs.post_io_out == onehot(1)

    reset_obs = await _beat(env, BeatRequest.reset_beat(), "S-RESET-ACTIVE")
    assert reset_obs.pre_alive == bitmask(1, 4)
    # Reset-time zero output is only a legal-domain phenomenon (ready=0).
    assert reset_obs.pre_io_out == 0 and reset_obs.post_io_out == 0
    assert reset_obs.post_alive == 0

    release_obs = await _beat(env, BeatRequest.idle(ready=0), "S-RESET-ACTIVE")
    assert release_obs.pre_io_out == 0 and release_obs.post_io_out == 0

    # Rebuild against old order: old [1, 4] -> new [4, 1].
    obs = await _beat(
        env, _req(ports=(onehot(4), onehot(1), 0)), "S-RESET-ACTIVE"
    )
    assert obs.post_order == (4, 1)
    obs = await _beat(env, BeatRequest.idle(ready=bitmask(4, 1)), "S-RESET-ACTIVE")
    assert obs.pre_io_out == onehot(4) and obs.post_io_out == onehot(4)
    obs = await _beat(env, BeatRequest.idle(ready=onehot(1)), "S-RESET-ACTIVE")
    assert obs.pre_io_out == onehot(1) and obs.post_io_out == onehot(1)

    summary = await _finish(env)
    assert summary["cancelled_lifecycles"] == 2
    assert summary["model_order"] == (4, 1)


@pytest.mark.api
@pytest.mark.scenario("S-ORDER-SINGLE")
async def test_order_single_arrival_not_numeric(env):
    """S-ORDER-SINGLE: single-port arrivals keep arrival order, not numeric."""
    await env.reset(scenario="S-ORDER-SINGLE")
    obs = await _beat(env, _req(ports=(onehot(9), 0, 0)), "S-ORDER-SINGLE")
    assert obs.post_order == (9,)
    obs = await _beat(env, _req(ports=(0, onehot(3), 0)), "S-ORDER-SINGLE")
    assert obs.post_order == (9, 3)
    obs = await _beat(env, _req(ports=(0, 0, onehot(6))), "S-ORDER-SINGLE")
    assert obs.post_order == (9, 3, 6)
    order = (9, 3, 6)

    # First applicable contract response: full ready selects oldest arrival 9.
    obs = await _beat(env, BeatRequest.idle(ready=bitmask(9, 3, 6)), "S-ORDER-SINGLE")
    assert obs.pre_io_out == onehot(9) and obs.post_io_out == onehot(9)
    assert obs.pre_io_out == _oldest(bitmask(9, 3, 6), order)

    obs = await _beat(env, BeatRequest.idle(ready=bitmask(3, 6)), "S-ORDER-SINGLE")
    assert obs.pre_io_out == onehot(3) and obs.post_io_out == onehot(3)
    obs = await _beat(env, BeatRequest.idle(ready=onehot(6)), "S-ORDER-SINGLE")
    assert obs.pre_io_out == onehot(6) and obs.post_io_out == onehot(6)
    obs = await _beat(env, BeatRequest.idle(ready=0), "S-ORDER-SINGLE")
    assert obs.pre_io_out == 0 and obs.post_io_out == 0

    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("S-ORDER-MULTI")
async def test_order_multi_port_order_and_sparse_ports(env):
    """S-ORDER-MULTI: same-cycle enq follows port 0 -> 1 -> 2, not id order."""
    await env.reset(scenario="S-ORDER-MULTI")
    obs = await _beat(
        env, _req(ports=(onehot(7), onehot(4), onehot(2))), "S-ORDER-MULTI"
    )
    assert obs.post_order == (7, 4, 2)
    obs = await _beat(
        env, _req(ports=(onehot(8), 0, onehot(5))), "S-ORDER-MULTI"
    )
    assert obs.post_order == (7, 4, 2, 8, 5)
    obs = await _beat(
        env, _req(ports=(0, onehot(10), onehot(11))), "S-ORDER-MULTI"
    )
    assert obs.post_order == (7, 4, 2, 8, 5, 10, 11)
    await _beat(env, _req(ports=(0, onehot(0), 0)), "S-ORDER-MULTI")
    obs = await _beat(env, _req(ports=(0, 0, onehot(1))), "S-ORDER-MULTI")
    order = (7, 4, 2, 8, 5, 10, 11, 0, 1)
    assert obs.post_order == order

    checks = [
        (bitmask(7, 4), onehot(7)),
        (bitmask(4, 2), onehot(4)),
        (bitmask(8, 5), onehot(8)),
        (bitmask(10, 11), onehot(10)),
        (bitmask(0, 1), onehot(0)),
        (bitmask(*order), onehot(7)),
        (onehot(2), onehot(2)),
        (onehot(5), onehot(5)),
        (onehot(11), onehot(11)),
        (onehot(1), onehot(1)),
    ]
    for ready, expected in checks:
        obs = await _beat(env, BeatRequest.idle(ready=ready), "S-ORDER-MULTI")
        assert obs.pre_io_out == expected and obs.post_io_out == expected
        assert obs.pre_io_out == _oldest(ready, order)

    # Enqueue beats with a live pre-existing ready subset: legal multi-port,
    # sparse-port and descending-id combinations are compared at pre/post edges
    # while io_out keeps selecting the existing oldest eligible item.
    await env.reset(scenario="S-ORDER-MULTI")
    obs = await _beat(env, _req(ports=(onehot(5), 0, 0)), "S-ORDER-MULTI")
    assert obs.post_order == (5,)

    obs = await _beat(
        env,
        _req(ports=(onehot(2), onehot(3), 0), ready=onehot(5)),
        "S-ORDER-MULTI",
    )
    assert obs.pre_io_out == onehot(5) and obs.post_io_out == onehot(5)
    assert obs.post_order == (5, 2, 3)

    obs = await _beat(
        env,
        _req(ports=(0, onehot(1), onehot(4)), ready=onehot(5)),
        "S-ORDER-MULTI",
    )
    assert obs.pre_io_out == onehot(5) and obs.post_io_out == onehot(5)
    assert obs.post_order == (5, 2, 3, 1, 4)

    obs = await _beat(
        env,
        _req(ports=(onehot(9), onehot(6), onehot(0)), ready=onehot(5)),
        "S-ORDER-MULTI",
    )
    assert obs.pre_io_out == onehot(5) and obs.post_io_out == onehot(5)
    assert obs.post_order == (5, 2, 3, 1, 4, 9, 6, 0)

    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("S-READY-DOMAINS")
async def test_ready_subset_domains_and_rewrites(env):
    """S-READY-DOMAINS: empty/single/all/masked/rewritten ready subsets."""
    await env.reset(scenario="S-READY-DOMAINS")
    obs = await _beat(
        env, _req(ports=(onehot(5), onehot(2), onehot(8))), "S-READY-DOMAINS"
    )
    order = (5, 2, 8)
    assert obs.post_order == order

    checks = [
        (0, 0),
        (onehot(5), onehot(5)),
        (onehot(2), onehot(2)),
        (onehot(8), onehot(8)),
        (bitmask(5, 2, 8), onehot(5)),
        (bitmask(2, 8), onehot(2)),  # mask global oldest
        (bitmask(5, 8), onehot(5)),  # alternating subset
        (bitmask(2, 8), onehot(2)),  # repeated subset
        (bitmask(5, 2, 8), onehot(5)),  # restore all
        (bitmask(5, 2, 8), onehot(5)),  # repeated same ready
    ]
    for ready, expected in checks:
        obs = await _beat(env, BeatRequest.idle(ready=ready), "S-READY-DOMAINS")
        assert obs.pre_io_out == expected and obs.post_io_out == expected
        assert obs.pre_io_out == _oldest(ready, order)
        assert obs.post_order == order

    # Four-item pool: a multi-item subset that excludes the global oldest (but
    # is not exactly all-minus-oldest) must still select the next oldest.
    obs = await _beat(env, _req(ports=(onehot(1), 0, 0)), "S-READY-DOMAINS")
    extended = (5, 2, 8, 1)
    assert obs.post_order == extended
    checks_extended = [
        (bitmask(2, 1), onehot(2)),     # subset excludes global oldest 5
        (bitmask(5, 1), onehot(5)),     # subset includes global oldest 5
        (bitmask(2, 8, 1), onehot(2)),  # mask global oldest over four items
    ]
    for ready, expected in checks_extended:
        obs = await _beat(env, BeatRequest.idle(ready=ready), "S-READY-DOMAINS")
        assert obs.pre_io_out == expected and obs.post_io_out == expected
        assert obs.pre_io_out == _oldest(ready, extended)
        assert obs.post_order == extended

    summary = await _finish(env)
    assert summary["model_order"] == extended


@pytest.mark.api
@pytest.mark.scenario("S-REMOVE-SINGLE-MULTI")
async def test_remove_single_multi_and_idempotent(env):
    """S-REMOVE-SINGLE-MULTI: oldest/non-oldest/multi/all/idempotent deq."""
    await env.reset(scenario="S-REMOVE-SINGLE-MULTI")
    obs = await _beat(
        env, _req(ports=(onehot(6), onehot(1), onehot(9))), "S-REMOVE-SINGLE-MULTI"
    )
    assert obs.post_order == (6, 1, 9)
    obs = await _beat(env, _req(ports=(onehot(3), 0, 0)), "S-REMOVE-SINGLE-MULTI")
    assert obs.post_order == (6, 1, 9, 3)

    # Delete oldest with stale ready: pre compared, post out-of-domain.
    obs = await _beat(
        env,
        _req(deq=onehot(6), ready=bitmask(6, 1, 9, 3)),
        "S-REMOVE-SINGLE-MULTI",
    )
    assert obs.pre_io_out == onehot(6)
    assert obs.post_legal is False and obs.post_compared is False
    assert obs.post_order == (1, 9, 3)
    obs = await _beat(
        env, BeatRequest.idle(ready=bitmask(1, 9, 3)), "S-REMOVE-SINGLE-MULTI"
    )
    assert obs.pre_io_out == onehot(1) and obs.post_io_out == onehot(1)

    # Delete non-oldest.
    obs = await _beat(
        env, _req(deq=onehot(9), ready=bitmask(1, 9, 3)), "S-REMOVE-SINGLE-MULTI"
    )
    assert obs.pre_io_out == onehot(1)
    assert obs.post_legal is False and obs.post_order == (1, 3)
    obs = await _beat(
        env, BeatRequest.idle(ready=bitmask(1, 3)), "S-REMOVE-SINGLE-MULTI"
    )
    assert obs.pre_io_out == onehot(1) and obs.post_io_out == onehot(1)

    # Multi partial delete.
    obs = await _beat(
        env, _req(deq=bitmask(1, 3), ready=bitmask(1, 3)), "S-REMOVE-SINGLE-MULTI"
    )
    assert obs.pre_io_out == onehot(1)
    assert obs.post_legal is False and obs.post_order == ()
    obs = await _beat(env, BeatRequest.idle(ready=0), "S-REMOVE-SINGLE-MULTI")
    assert obs.pre_io_out == 0 and obs.post_io_out == 0
    assert obs.post_alive == 0

    # Rebuild then delete a non-alive id: idempotent cleanup, no new item.
    obs = await _beat(
        env, _req(ports=(onehot(2), onehot(4), 0)), "S-REMOVE-SINGLE-MULTI"
    )
    assert obs.post_order == (2, 4)
    obs = await _beat(
        env, _req(deq=onehot(9), ready=bitmask(2, 4)), "S-REMOVE-SINGLE-MULTI"
    )
    assert obs.pre_io_out == onehot(2) and obs.post_io_out == onehot(2)
    assert obs.post_legal is True and obs.post_order == (2, 4)

    # Delete all alive.
    obs = await _beat(
        env, _req(deq=bitmask(2, 4), ready=bitmask(2, 4)), "S-REMOVE-SINGLE-MULTI"
    )
    assert obs.pre_io_out == onehot(2)
    assert obs.post_legal is False and obs.post_order == ()
    obs = await _beat(env, BeatRequest.idle(ready=0), "S-REMOVE-SINGLE-MULTI")
    assert obs.pre_io_out == 0 and obs.post_io_out == 0

    # Rebuild after removal and select.
    obs = await _beat(
        env, _req(ports=(0, onehot(11), 0)), "S-REMOVE-SINGLE-MULTI"
    )
    assert obs.post_order == (11,)
    obs = await _beat(env, BeatRequest.idle(ready=onehot(11)), "S-REMOVE-SINGLE-MULTI")
    assert obs.pre_io_out == onehot(11) and obs.post_io_out == onehot(11)

    # Multi-partial delete: remove two of four alive items while ready stays a
    # legal subset of the surviving pool; remaining order must be preserved.
    await env.reset(scenario="S-REMOVE-SINGLE-MULTI")
    obs = await _beat(
        env, _req(ports=(onehot(5), onehot(2), onehot(8))), "S-REMOVE-SINGLE-MULTI"
    )
    assert obs.post_order == (5, 2, 8)
    obs = await _beat(env, _req(ports=(onehot(1), 0, 0)), "S-REMOVE-SINGLE-MULTI")
    assert obs.post_order == (5, 2, 8, 1)

    obs = await _beat(
        env,
        _req(deq=bitmask(2, 8), ready=bitmask(5, 1)),
        "S-REMOVE-SINGLE-MULTI",
    )
    assert obs.pre_io_out == onehot(5)
    assert obs.post_legal is True and obs.post_compared is True
    assert obs.post_io_out == onehot(5)
    assert obs.post_order == (5, 1)

    obs = await _beat(
        env, BeatRequest.idle(ready=bitmask(5, 1)), "S-REMOVE-SINGLE-MULTI"
    )
    assert obs.pre_io_out == onehot(5) and obs.post_io_out == onehot(5)

    # Delete the remaining oldest with a legal post ready subset, then rebuild
    # the deleted id and select it later to settle the removed lifecycle.
    obs = await _beat(
        env, _req(deq=onehot(5), ready=onehot(1)), "S-REMOVE-SINGLE-MULTI"
    )
    assert obs.pre_io_out == onehot(1) and obs.post_io_out == onehot(1)
    assert obs.post_legal is True and obs.post_compared is True
    assert obs.post_order == (1,)

    obs = await _beat(env, BeatRequest.idle(ready=onehot(1)), "S-REMOVE-SINGLE-MULTI")
    assert obs.pre_io_out == onehot(1) and obs.post_io_out == onehot(1)

    obs = await _beat(
        env, _req(ports=(0, onehot(5), 0), ready=onehot(1)), "S-REMOVE-SINGLE-MULTI"
    )
    assert obs.pre_io_out == onehot(1) and obs.post_io_out == onehot(1)
    assert obs.post_order == (1, 5)

    obs = await _beat(env, BeatRequest.idle(ready=onehot(5)), "S-REMOVE-SINGLE-MULTI")
    assert obs.pre_io_out == onehot(5) and obs.post_io_out == onehot(5)

    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("S-OVERLAP-DIFF")
async def test_overlap_different_id_delete_and_enqueue_atomic(env):
    """S-OVERLAP-DIFF: same-cycle delete old id + enqueue new id is atomic."""
    await env.reset(scenario="S-OVERLAP-DIFF")
    obs = await _beat(
        env, _req(ports=(onehot(1), onehot(5), 0)), "S-OVERLAP-DIFF"
    )
    assert obs.post_order == (1, 5)

    obs = await _beat(
        env,
        _req(ports=(onehot(8), 0, 0), deq=onehot(1), ready=bitmask(1, 5)),
        "S-OVERLAP-DIFF",
    )
    assert obs.pre_io_out == onehot(1)  # pre-edge old state
    assert obs.post_legal is False
    assert obs.post_order == (5, 8)  # new id appended after survivor

    obs = await _beat(env, BeatRequest.idle(ready=bitmask(5, 8)), "S-OVERLAP-DIFF")
    assert obs.pre_io_out == onehot(5) and obs.post_io_out == onehot(5)
    obs = await _beat(env, BeatRequest.idle(ready=onehot(8)), "S-OVERLAP-DIFF")
    assert obs.pre_io_out == onehot(8) and obs.post_io_out == onehot(8)

    # Legal post-edge comparison: ready excludes the deleted id so the
    # post-edge state is in-domain and the new id is observed as younger.
    await env.reset(scenario="S-OVERLAP-DIFF")
    obs = await _beat(
        env, _req(ports=(onehot(1), onehot(5), 0)), "S-OVERLAP-DIFF"
    )
    assert obs.post_order == (1, 5)

    obs = await _beat(
        env,
        _req(ports=(onehot(8), 0, 0), deq=onehot(1), ready=onehot(5)),
        "S-OVERLAP-DIFF",
    )
    assert obs.pre_io_out == onehot(5) and obs.post_io_out == onehot(5)
    assert obs.post_legal is True and obs.post_compared is True
    assert obs.post_order == (5, 8)

    obs = await _beat(env, BeatRequest.idle(ready=bitmask(5, 8)), "S-OVERLAP-DIFF")
    assert obs.pre_io_out == onehot(5) and obs.post_io_out == onehot(5)
    obs = await _beat(env, BeatRequest.idle(ready=onehot(8)), "S-OVERLAP-DIFF")
    assert obs.pre_io_out == onehot(8) and obs.post_io_out == onehot(8)

    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("S-OVERLAP-SAME")
@pytest.mark.parametrize("port", [0, 1, 2])
async def test_overlap_same_id_delete_wins_then_independent_enqueue(env, port):
    """S-OVERLAP-SAME: same-id delete wins; later independent enq rebuilds."""
    await env.reset(scenario="S-OVERLAP-SAME")
    obs = await _beat(
        env, _req(ports=(onehot(1), onehot(5), 0)), "S-OVERLAP-SAME"
    )
    assert obs.post_order == (1, 5)

    ports = [0, 0, 0]
    ports[port] = onehot(1)
    obs = await _beat(
        env,
        _req(ports=tuple(ports), deq=onehot(1), ready=bitmask(1, 5)),
        "S-OVERLAP-SAME",
    )
    assert obs.pre_io_out == onehot(1)
    assert obs.post_legal is False
    # Delete priority: the same-cycle enqueue of 1 establishes no lifecycle.
    assert obs.post_order == (5,)

    obs = await _beat(env, BeatRequest.idle(ready=onehot(5)), "S-OVERLAP-SAME")
    assert obs.pre_io_out == onehot(5) and obs.post_io_out == onehot(5)
    assert obs.post_alive == onehot(5)

    # Next independent beat enqueues 1 on the same port as a new youngest item.
    obs = await _beat(env, _req(ports=tuple(ports)), "S-OVERLAP-SAME")
    assert obs.post_order == (5, 1)
    obs = await _beat(env, BeatRequest.idle(ready=bitmask(5, 1)), "S-OVERLAP-SAME")
    assert obs.pre_io_out == onehot(5) and obs.post_io_out == onehot(5)
    obs = await _beat(env, BeatRequest.idle(ready=onehot(1)), "S-OVERLAP-SAME")
    assert obs.pre_io_out == onehot(1) and obs.post_io_out == onehot(1)

    # Legal post-edge comparison for same-id delete priority: ready excludes
    # the same-cycle id so the post-edge is in-domain and shows no new life.
    await env.reset(scenario="S-OVERLAP-SAME")
    obs = await _beat(
        env, _req(ports=(onehot(1), onehot(5), 0)), "S-OVERLAP-SAME"
    )
    assert obs.post_order == (1, 5)

    obs = await _beat(
        env,
        _req(ports=tuple(ports), deq=onehot(1), ready=onehot(5)),
        "S-OVERLAP-SAME",
    )
    assert obs.pre_io_out == onehot(5) and obs.post_io_out == onehot(5)
    assert obs.post_legal is True and obs.post_compared is True
    assert obs.post_order == (5,)

    obs = await _beat(env, BeatRequest.idle(ready=onehot(5)), "S-OVERLAP-SAME")
    assert obs.pre_io_out == onehot(5) and obs.post_io_out == onehot(5)

    obs = await _beat(env, _req(ports=tuple(ports)), "S-OVERLAP-SAME")
    assert obs.post_order == (5, 1)
    obs = await _beat(env, BeatRequest.idle(ready=onehot(1)), "S-OVERLAP-SAME")
    assert obs.pre_io_out == onehot(1) and obs.post_io_out == onehot(1)

    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("S-REUSE-ROUNDS")
async def test_reuse_rounds_and_twelve_slot_cycle(env):
    """S-REUSE-ROUNDS: reused ids are youngest; 12-slot disorder cycle reuse."""
    await env.reset(scenario="S-REUSE-ROUNDS")
    fill = [(11, 3, 7), (0, 9, 5), (2, 10, 4), (8, 1, 6)]
    order = []
    for ids in fill:
        obs = await _beat(
            env,
            _req(ports=tuple(onehot(u) for u in ids)),
            "S-REUSE-ROUNDS",
        )
        order.extend(ids)
        assert obs.post_order == tuple(order)
    assert len(order) == 12
    all_alive = bitmask(*order)

    obs = await _beat(env, BeatRequest.idle(ready=all_alive), "S-REUSE-ROUNDS")
    assert obs.pre_io_out == onehot(order[0]) and obs.post_io_out == onehot(order[0])

    # Multi-round: delete current oldest, verify successor, re-enqueue as youngest.
    for _ in range(3):
        old_oldest = order.pop(0)
        obs = await _beat(
            env, _req(deq=onehot(old_oldest), ready=all_alive), "S-REUSE-ROUNDS"
        )
        assert obs.pre_io_out == onehot(old_oldest)
        assert obs.post_legal is False
        assert obs.post_order == tuple(order)

        obs = await _beat(
            env, BeatRequest.idle(ready=bitmask(*order)), "S-REUSE-ROUNDS"
        )
        assert obs.pre_io_out == onehot(order[0]) and obs.post_io_out == onehot(order[0])

        obs = await _beat(
            env, _req(ports=(onehot(old_oldest), 0, 0)), "S-REUSE-ROUNDS"
        )
        order.append(old_oldest)
        assert obs.post_order == tuple(order)

        obs = await _beat(
            env, BeatRequest.idle(ready=bitmask(*order)), "S-REUSE-ROUNDS"
        )
        assert obs.pre_io_out == onehot(order[0]) and obs.post_io_out == onehot(order[0])
        obs = await _beat(
            env, BeatRequest.idle(ready=onehot(old_oldest)), "S-REUSE-ROUNDS"
        )
        assert obs.pre_io_out == onehot(old_oldest)
        assert obs.post_io_out == onehot(old_oldest)

    # 12-slot cycle: delete and independently re-enqueue every slot once.
    for uid in list(order):
        obs = await _beat(
            env, _req(deq=onehot(uid), ready=bitmask(*order)), "S-REUSE-ROUNDS"
        )
        assert obs.pre_io_out == onehot(order[0])
        assert obs.post_legal is False
        order.remove(uid)
        assert obs.post_order == tuple(order)

        obs = await _beat(
            env, BeatRequest.idle(ready=bitmask(*order)), "S-REUSE-ROUNDS"
        )
        assert obs.pre_io_out == onehot(order[0]) and obs.post_io_out == onehot(order[0])

        obs = await _beat(
            env, _req(ports=(0, onehot(uid), 0)), "S-REUSE-ROUNDS"
        )
        order.append(uid)
        assert obs.post_order == tuple(order)

        obs = await _beat(
            env, BeatRequest.idle(ready=onehot(uid)), "S-REUSE-ROUNDS"
        )
        assert obs.pre_io_out == onehot(uid) and obs.post_io_out == onehot(uid)

    summary = await _finish(env)
    assert len(summary["model_order"]) == 12


@pytest.mark.api
@pytest.mark.scenario("S-TIMING-PRE-POST")
async def test_timing_registered_age_pre_post(env):
    """S-TIMING-PRE-POST: regOut=true uses current registered age pre/post."""
    await env.reset(scenario="S-TIMING-PRE-POST")
    obs = await _beat(
        env, _req(ports=(onehot(4), onehot(7), onehot(1))), "S-TIMING-PRE-POST"
    )
    assert obs.post_order == (4, 7, 1)

    # Beat T: delete oldest while stale ready still includes it. Pre must use
    # the old registered age, not the current beat next-age successor.
    obs = await _beat(
        env,
        _req(deq=onehot(4), ready=bitmask(4, 7, 1)),
        "S-TIMING-PRE-POST",
    )
    assert obs.pre_io_out == onehot(4)
    assert obs.post_legal is False and obs.post_compared is False
    assert obs.post_order == (7, 1)

    # Beat T+1: legal ready after retracting deleted id selects successor.
    obs = await _beat(env, BeatRequest.idle(ready=bitmask(7, 1)), "S-TIMING-PRE-POST")
    assert obs.pre_io_out == onehot(7) and obs.post_io_out == onehot(7)

    # Enqueue beat with ready: pre/post both use old registered age for selection.
    obs = await _beat(
        env,
        _req(ports=(onehot(9), 0, 0), ready=bitmask(7, 1)),
        "S-TIMING-PRE-POST",
    )
    assert obs.pre_io_out == onehot(7) and obs.post_io_out == onehot(7)
    assert obs.post_order == (7, 1, 9)

    obs = await _beat(
        env, BeatRequest.idle(ready=bitmask(7, 1, 9)), "S-TIMING-PRE-POST"
    )
    assert obs.pre_io_out == onehot(7) and obs.post_io_out == onehot(7)

    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("S-HOLD-IDLE-READY")
async def test_hold_idle_and_ready_only_changes(env):
    """S-HOLD-IDLE-READY: idle beats hold order; ready-only changes keep age."""
    await env.reset(scenario="S-HOLD-IDLE-READY")
    obs = await _beat(
        env, _req(ports=(onehot(3), onehot(8), 0)), "S-HOLD-IDLE-READY"
    )
    order = (3, 8)
    assert obs.post_order == order

    obs1 = await _beat(env, BeatRequest.idle(ready=bitmask(3, 8)), "S-HOLD-IDLE-READY")
    assert obs1.pre_io_out == onehot(3) and obs1.post_io_out == onehot(3)
    obs2 = await _beat(env, BeatRequest.idle(ready=bitmask(3, 8)), "S-HOLD-IDLE-READY")
    assert obs2.pre_io_out == onehot(3) and obs2.post_io_out == onehot(3)
    assert obs2.post_order == order

    obs = await _beat(env, BeatRequest.idle(ready=0), "S-HOLD-IDLE-READY")
    assert obs.pre_io_out == 0 and obs.post_io_out == 0
    obs = await _beat(env, BeatRequest.idle(ready=onehot(8)), "S-HOLD-IDLE-READY")
    assert obs.pre_io_out == onehot(8) and obs.post_io_out == onehot(8)
    obs = await _beat(env, BeatRequest.idle(ready=bitmask(3, 8)), "S-HOLD-IDLE-READY")
    assert obs.pre_io_out == onehot(3) and obs.post_io_out == onehot(3)
    assert obs.post_order == order

    summary = await _finish(env)
    assert summary["model_order"] == order


@pytest.mark.api
@pytest.mark.scenario("S-POOL-RTL12")
async def test_pool_12_slots_reverse_fill_and_endpoints(env):
    """S-POOL-RTL12: all 12 exported slots participate; endpoints 0/11 distinct."""
    await env.reset(scenario="S-POOL-RTL12")
    order = [11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0]
    for start in range(0, 12, 3):
        ids = order[start:start + 3]
        obs = await _beat(
            env,
            _req(ports=tuple(onehot(u) for u in ids)),
            "S-POOL-RTL12",
        )
        assert obs.post_order == tuple(order[:start + 3])
    all_alive = bitmask(*order)
    assert all_alive == (1 << 12) - 1

    obs = await _beat(env, BeatRequest.idle(ready=all_alive), "S-POOL-RTL12")
    assert obs.pre_io_out == onehot(11) and obs.post_io_out == onehot(11)
    obs = await _beat(env, BeatRequest.idle(ready=bitmask(0, 11)), "S-POOL-RTL12")
    assert obs.pre_io_out == onehot(11) and obs.post_io_out == onehot(11)
    obs = await _beat(env, BeatRequest.idle(ready=onehot(0)), "S-POOL-RTL12")
    assert obs.pre_io_out == onehot(0) and obs.post_io_out == onehot(0)
    obs = await _beat(env, BeatRequest.idle(ready=onehot(11)), "S-POOL-RTL12")
    assert obs.pre_io_out == onehot(11) and obs.post_io_out == onehot(11)
    obs = await _beat(
        env, BeatRequest.idle(ready=all_alive & ~onehot(11)), "S-POOL-RTL12"
    )
    assert obs.pre_io_out == onehot(10) and obs.post_io_out == onehot(10)

    # Every exported slot 0..11 is actually selected and compared at least once.
    for uid in range(12):
        obs = await _beat(env, BeatRequest.idle(ready=onehot(uid)), "S-POOL-RTL12")
        assert obs.pre_io_out == onehot(uid) and obs.post_io_out == onehot(uid)

    # Delete high endpoint, select successor, then reuse it as youngest.
    obs = await _beat(
        env, _req(deq=onehot(11), ready=all_alive), "S-POOL-RTL12"
    )
    assert obs.pre_io_out == onehot(11)
    assert obs.post_legal is False
    order.remove(11)
    assert obs.post_order == tuple(order)
    obs = await _beat(
        env, BeatRequest.idle(ready=bitmask(*order)), "S-POOL-RTL12"
    )
    assert obs.pre_io_out == onehot(10) and obs.post_io_out == onehot(10)
    obs = await _beat(env, _req(ports=(0, 0, onehot(11))), "S-POOL-RTL12")
    order.append(11)
    assert obs.post_order == tuple(order)
    obs = await _beat(env, BeatRequest.idle(ready=all_alive), "S-POOL-RTL12")
    assert obs.pre_io_out == onehot(10) and obs.post_io_out == onehot(10)
    obs = await _beat(env, BeatRequest.idle(ready=onehot(11)), "S-POOL-RTL12")
    assert obs.pre_io_out == onehot(11) and obs.post_io_out == onehot(11)

    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("S-ORDER-SINGLE")
async def test_api_lifecycle_and_first_contract_response(env):
    """Explicit launch/accept/observe/complete phases and first response."""
    await env.reset(scenario="S-ORDER-SINGLE")

    req = BeatRequest.enqueue((5,), ready=0)
    txn = await env.launch(req, scenario="S-ORDER-SINGLE")
    assert txn.phase is TransactionPhase.LAUNCHED
    assert txn.launched is True
    assert txn.accepted is False
    assert txn.completed is False
    assert txn.pre_snapshot is not None and txn.post_snapshot is None
    assert env.outstanding == 1

    await env.accept(txn)
    assert txn.phase is TransactionPhase.ACCEPTED
    assert txn.accepted is True and txn.post_snapshot is None

    obs = await env.observe(txn)
    assert txn.phase is TransactionPhase.OBSERVED
    assert obs.pre_io_out == 0 and obs.post_io_out == 0
    assert obs.post_order == (5,)
    assert obs.pre_compared is True and obs.post_compared is True

    completed = await env.complete(txn)
    assert completed is txn
    assert txn.phase is TransactionPhase.COMPLETED
    assert txn.completed is True and env.outstanding == 0

    # First applicable contract response: ready subset selects alive entry 5.
    txn2 = await env.launch(BeatRequest.idle(ready=onehot(5)), scenario="S-ORDER-SINGLE")
    await env.accept(txn2)
    obs2 = await env.observe(txn2)
    assert obs2.pre_io_out == onehot(5) and obs2.post_io_out == onehot(5)
    assert obs2.pre_alive == onehot(5) and obs2.post_alive == onehot(5)
    await env.complete(txn2)

    summary = await _finish(env)
    assert summary["offered_beats"] == 4
    assert summary["completed_beats"] == 4
