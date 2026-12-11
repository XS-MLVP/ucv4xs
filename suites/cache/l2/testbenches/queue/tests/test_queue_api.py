"""Check fixed leaf-level Queue API trajectories on the registered RTL."""

import pytest

from suites.cache.l2.testbenches.queue.transactions import Offer


A = (0x101, 0x21, 1, 0x41, 0x801)
B = (0x102, 0x22, 0, 0x42, 0x802)
C = (0x80000103, 0x203, 1, 0x83, 0x80000000803)
D = (0x104, 0x24, 0, 0x44, 0x804)
X = (0x105, 0x25, 1, 0x45, 0x805)
N = (0x10D, 0x2D, 1, 0x4D, 0x80D)


def assert_proposal(edge, offer, *, accepted):
    assert (edge.enq, edge.extras, edge.offered_uid) == (offer.payload, offer.extras, offer.uid)
    expected = (offer.uid, None) if accepted else (None, offer.uid)
    assert (edge.expected_accepted_uid, edge.expected_rejected_uid) == expected


def assert_idle(edge):
    assert edge.ready and not edge.reset
    assert (edge.enq, edge.offered_uid) == (None, None)
    assert (edge.before, edge.after, edge.transfer, edge.delivered_uid) == (None,) * 4


@pytest.mark.api
@pytest.mark.scenario("S-Q-SAMPLE", "S-Q-EMPTY")
async def test_empty_offer_wait_and_delivery(queue_env):
    async with queue_env:
        invalid_payload = (A[0], 0, 0, 0, 0)
        idle = await queue_env.step(ready=True, idle_payload=invalid_payload)
        assert_idle(idle)
        assert idle.idle_payload == invalid_payload

        offer = Offer(10, A)
        launch = await queue_env.step(offer, ready=True)
        assert_proposal(launch, offer, accepted=True)
        assert launch.ready and not launch.reset
        assert (launch.before, launch.after, launch.transfer, launch.delivered_uid) == (
            None, A, None, None,
        )

        wait = await queue_env.step(ready=False)
        assert not wait.ready and wait.enq is None
        assert (wait.before, wait.after, wait.transfer, wait.delivered_uid) == (A, A, None, None)

        received, = await queue_env.drain(limit=1)
        assert received.cycle == wait.cycle + 1
        assert (received.transfer, received.delivered_uid, received.after) == (A, 10, None)
        assert_idle(await queue_env.step(ready=True))
        queue_env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-Q-MIDDLE")
async def test_same_edge_offer_delivers_old_head(queue_env):
    async with queue_env:
        old = Offer(10, A)
        first = await queue_env.step(old, ready=False)
        assert_proposal(first, old, accepted=True)
        assert (first.before, first.after, first.transfer, first.delivered_uid) == (
            None, A, None, None,
        )

        new = Offer(11, B)
        swap = await queue_env.step(new, ready=True)
        assert_proposal(swap, new, accepted=True)
        assert (swap.before, swap.transfer, swap.delivered_uid, swap.after) == (A, A, 10, B)

        received, = await queue_env.drain(limit=1)
        assert received.cycle == swap.cycle + 1
        assert (received.transfer, received.delivered_uid, received.after) == (B, 11, None)
        assert_idle(await queue_env.step(ready=True))
        queue_env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-Q-RESET")
async def test_async_reset_cancels_old_uid_and_delivers_new_uid(queue_env):
    async with queue_env:
        old = Offer(10, A)
        first = await queue_env.step(old, ready=False)
        assert_proposal(first, old, accepted=True)
        assert (first.before, first.after, first.transfer, first.delivered_uid) == (
            None, A, None, None,
        )

        assertion = await queue_env.set_reset(True)
        assert assertion.before_cycle == assertion.after_cycle == first.cycle
        assert not assertion.reset_before and assertion.reset_after
        assert (assertion.before, assertion.after, assertion.cancelled_uids) == (A, None, (10,))

        held = await queue_env.step()
        assert held.reset and not held.ready and held.enq is None
        assert (held.before, held.after, held.transfer, held.delivered_uid) == (None,) * 4

        release = await queue_env.set_reset(False)
        assert release.before_cycle == release.after_cycle == held.cycle
        assert release.reset_before and not release.reset_after
        assert (release.before, release.after, release.cancelled_uids) == (None, None, ())
        assert_idle(await queue_env.step(ready=True))

        new = Offer(19, N)
        launch = await queue_env.step(new, ready=True)
        assert_proposal(launch, new, accepted=True)
        assert (launch.before, launch.after, launch.transfer, launch.delivered_uid) == (
            None, N, None, None,
        )
        received, = await queue_env.drain(limit=1)
        assert received.cycle == launch.cycle + 1
        assert (received.transfer, received.delivered_uid, received.after) == (N, 19, None)
        assert queue_env.checker.cancelled == {10}
        assert queue_env.checker.delivered == [19]
        assert_idle(await queue_env.step(ready=True))
        queue_env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-Q-FULL")
async def test_capacity_control_accepts_and_drains_one(queue_env):
    async with queue_env:
        offer = Offer(10, A)
        launch = await queue_env.step(offer, ready=False)
        assert_proposal(launch, offer, accepted=True)
        assert (launch.before, launch.after, launch.transfer, launch.delivered_uid) == (
            None, A, None, None,
        )
        received, = await queue_env.drain(limit=1)
        assert received.cycle == launch.cycle + 1
        assert (received.transfer, received.delivered_uid, received.after) == (A, 10, None)
        assert_idle(await queue_env.step(ready=True))
        queue_env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-Q-FULL")
async def test_full_rejects_offer_even_on_dequeue_edge(queue_env):
    async with queue_env:
        # The full-state offer is a leaf-port pressure stimulus.
        fill = ((10, A, None), (11, B, A), (12, C, A), (13, D, A))
        for uid, payload, before in fill:
            offer = Offer(uid, payload)
            edge = await queue_env.step(offer, ready=False)
            assert_proposal(edge, offer, accepted=True)
            assert (edge.before, edge.after, edge.transfer, edge.delivered_uid) == (
                before, A, None, None,
            )

        blocked = Offer(14, X)
        swap = await queue_env.step(blocked, ready=True)
        assert_proposal(swap, blocked, accepted=False)
        assert (swap.before, swap.transfer, swap.delivered_uid, swap.after) == (A, A, 10, B)

        drained = await queue_env.drain(limit=3)
        assert [(edge.cycle, edge.transfer, edge.delivered_uid, edge.after) for edge in drained] == [
            (swap.cycle + 1, B, 11, C),
            (swap.cycle + 2, C, 12, D),
            (swap.cycle + 3, D, 13, None),
        ]
        assert queue_env.checker.rejected == {14}
        assert queue_env.checker.delivered == [10, 11, 12, 13]
        assert_idle(await queue_env.step(ready=True))
        queue_env.finish()
