"""Exercise fixed leaf-level Queue API trajectories on the registered RTL."""

import pytest

from suites.cache.l2.testbenches.queue.transactions import Offer, ZERO_EXTRAS


A = Offer(10, (0x101, 0x21, 1, 0x41, 0x801), ZERO_EXTRAS)
B = Offer(11, (0x102, 0x22, 0, 0x42, 0x802), ZERO_EXTRAS)
C = Offer(
    12,
    (0x80000103, 0x203, 1, 0x83, 0x80000000803),
    ZERO_EXTRAS,
)
D = Offer(13, (0x104, 0x24, 0, 0x44, 0x804), ZERO_EXTRAS)
X = Offer(14, (0x105, 0x25, 1, 0x45, 0x805), ZERO_EXTRAS)
Y = Offer(15, (0x106, 0x26, 0, 0x46, 0x806), ZERO_EXTRAS)
Z = Offer(16, (0x107, 0x27, 1, 0x47, 0x807), ZERO_EXTRAS)
N = Offer(19, (0x10D, 0x2D, 1, 0x4D, 0x80D), ZERO_EXTRAS)


def assert_proposal(edge, offer, *, accepted):
    """Check the actual pre-edge proposal and independent admission class."""
    assert (edge.enq, edge.extras, edge.offered_uid) == (
        offer.payload,
        offer.extras,
        offer.uid,
    )
    expected = (offer.uid, None) if accepted else (None, offer.uid)
    assert (edge.expected_accepted_uid, edge.expected_rejected_uid) == expected


def assert_idle(edge):
    """Check one settled ready edge with no proposal or public transfer."""
    assert edge.ready and not edge.reset
    assert (edge.enq, edge.offered_uid) == (None, None)
    assert (edge.before, edge.after, edge.transfer, edge.delivered_uid) == (
        None,
        None,
        None,
        None,
    )


@pytest.mark.api
@pytest.mark.scenario("S-Q-SAMPLE")
async def test_sample_wait_and_delivery(queue_env):
    """Observe an empty ready edge, no-bypass offer, wait, transfer, and tail."""
    async with queue_env:
        invalid_payload = (A.payload[0], 0, 0, 0, 0)
        idle = await queue_env.step(ready=True, idle_payload=invalid_payload)
        assert_idle(idle)
        assert idle.occupancy == 0
        assert idle.idle_payload == invalid_payload

        launch = await queue_env.step(A, ready=True)
        assert_proposal(launch, A, accepted=True)
        assert launch.occupancy == 0
        assert (launch.before, launch.after, launch.transfer, launch.delivered_uid) == (
            None,
            A.payload,
            None,
            None,
        )

        wait = await queue_env.step(ready=False)
        assert not wait.ready and not wait.reset
        assert wait.occupancy == 1
        assert (wait.enq, wait.offered_uid) == (None, None)
        assert (wait.before, wait.after, wait.transfer, wait.delivered_uid) == (
            A.payload,
            A.payload,
            None,
            None,
        )

        received, = await queue_env.drain(limit=1)
        assert received.cycle == wait.cycle + 1
        assert received.occupancy == 1
        assert (
            received.before,
            received.after,
            received.transfer,
            received.delivered_uid,
        ) == (A.payload, None, A.payload, A.uid)

        tail = await queue_env.step(ready=True)
        assert tail.cycle == received.cycle + 1
        assert_idle(tail)

        queue_env.finish()
        assert queue_env.checker.completed == (A.uid,)
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == 1


@pytest.mark.api
@pytest.mark.scenario("S-Q-EMPTY")
async def test_after_reset_empty_window(queue_env):
    """Check no same-edge bypass and the trailing empty edge after reset."""
    async with queue_env:
        idle = await queue_env.step(ready=True)
        assert_idle(idle)

        launch = await queue_env.step(A, ready=True)
        assert_proposal(launch, A, accepted=True)
        assert (launch.before, launch.after, launch.transfer, launch.delivered_uid) == (
            None,
            A.payload,
            None,
            None,
        )

        received, = await queue_env.drain(limit=1)
        assert (
            received.before,
            received.after,
            received.transfer,
            received.delivered_uid,
        ) == (A.payload, None, A.payload, A.uid)

        tail = await queue_env.step(ready=True)
        assert_idle(tail)
        assert (
            queue_env.coverage.sample_empty(
                (idle, launch, received, tail),
                origin="after_reset",
            )
            == "after_reset"
        )

        queue_env.finish()
        assert queue_env.checker.completed == (A.uid,)
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == 1


@pytest.mark.api
@pytest.mark.scenario("S-Q-MIDDLE")
async def test_same_edge_offer_delivers_old_head(queue_env):
    """Check one occupied push/pop edge preserves FIFO order for the new tail."""
    async with queue_env:
        first = await queue_env.step(A, ready=False)
        assert_proposal(first, A, accepted=True)
        assert first.occupancy == 0
        assert (
            first.before,
            first.after,
            first.transfer,
            first.delivered_uid,
        ) == (None, A.payload, None, None)

        swap = await queue_env.step(B, ready=True)
        assert_proposal(swap, B, accepted=True)
        assert swap.occupancy == 1
        assert (
            swap.before,
            swap.after,
            swap.transfer,
            swap.delivered_uid,
        ) == (A.payload, B.payload, A.payload, A.uid)

        received, = await queue_env.drain(limit=1)
        assert received.cycle == swap.cycle + 1
        assert received.occupancy == 1
        assert (
            received.before,
            received.after,
            received.transfer,
            received.delivered_uid,
        ) == (B.payload, None, B.payload, B.uid)

        tail = await queue_env.step(ready=True)
        assert_idle(tail)
        queue_env.finish()
        assert queue_env.checker.completed == (A.uid, B.uid)
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == 2


@pytest.mark.api
@pytest.mark.scenario("S-Q-FULL")
async def test_full_rejects_offer_while_dequeue_and_reuses_next_edge(queue_env):
    """Check blocked-full, dequeue-while-full, and next-edge capacity reuse."""
    async with queue_env:
        fill = (
            (A, 0, None),
            (B, 1, A.payload),
            (C, 2, A.payload),
            (D, 3, A.payload),
        )
        for item, occupancy, before in fill:
            edge = await queue_env.step(item, ready=False)
            assert_proposal(edge, item, accepted=True)
            assert edge.occupancy == occupancy
            assert (
                edge.before,
                edge.after,
                edge.transfer,
                edge.delivered_uid,
            ) == (before, A.payload, None, None)

        blocked = await queue_env.step(X, ready=False)
        assert_proposal(blocked, X, accepted=False)
        assert blocked.occupancy == 4
        assert (
            blocked.before,
            blocked.after,
            blocked.transfer,
            blocked.delivered_uid,
        ) == (A.payload, A.payload, None, None)

        dequeue_while_full = await queue_env.step(Y, ready=True)
        assert_proposal(dequeue_while_full, Y, accepted=False)
        assert dequeue_while_full.occupancy == 4
        assert (
            dequeue_while_full.before,
            dequeue_while_full.after,
            dequeue_while_full.transfer,
            dequeue_while_full.delivered_uid,
        ) == (A.payload, B.payload, A.payload, A.uid)

        reuse_next_edge = await queue_env.step(Z, ready=True)
        assert_proposal(reuse_next_edge, Z, accepted=True)
        assert reuse_next_edge.occupancy == 3
        assert (
            reuse_next_edge.before,
            reuse_next_edge.after,
            reuse_next_edge.transfer,
            reuse_next_edge.delivered_uid,
        ) == (B.payload, C.payload, B.payload, B.uid)

        drained = await queue_env.drain(limit=3)
        assert [
            (
                edge.cycle,
                edge.occupancy,
                edge.before,
                edge.after,
                edge.transfer,
                edge.delivered_uid,
            )
            for edge in drained
        ] == [
            (
                reuse_next_edge.cycle + 1,
                3,
                C.payload,
                D.payload,
                C.payload,
                C.uid,
            ),
            (
                reuse_next_edge.cycle + 2,
                2,
                D.payload,
                Z.payload,
                D.payload,
                D.uid,
            ),
            (
                reuse_next_edge.cycle + 3,
                1,
                Z.payload,
                None,
                Z.payload,
                Z.uid,
            ),
        ]

        tail = await queue_env.step(ready=True)
        assert_idle(tail)
        queue_env.finish()
        assert queue_env.checker.rejected == {X.uid, Y.uid}
        assert queue_env.checker.completed == (A.uid, B.uid, C.uid, D.uid, Z.uid)
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == 5


@pytest.mark.api
@pytest.mark.scenario("S-Q-RESET")
async def test_reset_cancels_pending_and_recovers_new_epoch(queue_env):
    """Check logical cancellation, held reset, release, and new-epoch delivery."""
    async with queue_env:
        first = await queue_env.step(A, ready=False)
        assert_proposal(first, A, accepted=True)
        assert (first.before, first.after, first.transfer, first.delivered_uid) == (
            None,
            A.payload,
            None,
            None,
        )

        assertion = await queue_env.set_reset(True)
        assert assertion.before_cycle == assertion.after_cycle == first.cycle
        assert assertion.epoch == 0
        assert assertion.occupancy == 1
        assert not assertion.reset_before and assertion.reset_after
        assert (assertion.before, assertion.after, assertion.cancelled_uids) == (
            A.payload,
            None,
            (A.uid,),
        )

        held = await queue_env.step()
        assert held.epoch == 1
        assert held.reset and not held.ready and held.enq is None
        assert (held.before, held.after, held.transfer, held.delivered_uid) == (
            None,
            None,
            None,
            None,
        )

        release = await queue_env.set_reset(False)
        assert release.before_cycle == release.after_cycle == held.cycle
        assert release.epoch == 1
        assert release.occupancy == 0
        assert release.reset_before and not release.reset_after
        assert (release.before, release.after, release.cancelled_uids) == (
            None,
            None,
            (),
        )

        idle = await queue_env.step(ready=True)
        assert_idle(idle)

        launch = await queue_env.step(N, ready=True)
        assert_proposal(launch, N, accepted=True)
        assert launch.epoch == 1
        assert launch.occupancy == 0
        assert (launch.before, launch.after, launch.transfer, launch.delivered_uid) == (
            None,
            N.payload,
            None,
            None,
        )

        received, = await queue_env.drain(limit=1)
        assert received.epoch == 1
        assert (
            received.before,
            received.after,
            received.transfer,
            received.delivered_uid,
        ) == (N.payload, None, N.payload, N.uid)

        tail = await queue_env.step(ready=True)
        assert_idle(tail)
        queue_env.finish()
        assert queue_env.checker.cancelled == {A.uid}
        assert queue_env.checker.completed == (N.uid,)
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == 1


@pytest.mark.api
@pytest.mark.scenario("S-Q-EMPTY")
async def test_after_drain_empty_window(queue_env):
    """Check the same no-bypass empty window from an after-drain origin."""
    async with queue_env:
        seed = await queue_env.step(B, ready=False)
        assert_proposal(seed, B, accepted=True)

        drained, = await queue_env.drain(limit=1)
        assert (
            drained.before,
            drained.after,
            drained.transfer,
            drained.delivered_uid,
        ) == (B.payload, None, B.payload, B.uid)

        idle = await queue_env.step(ready=True)
        assert_idle(idle)

        launch = await queue_env.step(A, ready=True)
        assert_proposal(launch, A, accepted=True)
        assert (launch.before, launch.after, launch.transfer, launch.delivered_uid) == (
            None,
            A.payload,
            None,
            None,
        )

        received, = await queue_env.drain(limit=1)
        assert (
            received.before,
            received.after,
            received.transfer,
            received.delivered_uid,
        ) == (A.payload, None, A.payload, A.uid)

        tail = await queue_env.step(ready=True)
        assert_idle(tail)
        assert (
            queue_env.coverage.sample_empty(
                (idle, launch, received, tail),
                origin="after_drain",
            )
            == "after_drain"
        )

        queue_env.finish()
        assert queue_env.checker.completed == (B.uid, A.uid)
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == 2
