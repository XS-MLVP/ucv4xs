"""Seeded leaf-level Queue histories on the registered native DUT."""

from random import Random

import pytest

from suites.cache.l2.testbenches.queue.transactions import Offer, ZERO_EXTRAS


@pytest.fixture
def queue_rng(queue_seed, record_property):
    record_property("queue_python_seed", queue_seed)
    return Random(queue_seed)


def _offers(rng):
    """Yield unique synthetic offers; producer-domain legality remains open."""
    for uid in range(1, 256):
        yield Offer(
            uid,
            (
                (rng.getrandbits(24) << 8) | uid,
                rng.getrandbits(10),
                rng.getrandbits(1),
                rng.getrandbits(8),
                rng.getrandbits(44),
            ),
            ZERO_EXTRAS,
        )


@pytest.mark.random
@pytest.mark.scenario(
    "S-Q-FIELDS",
    "S-Q-FULL",
    "S-Q-MIDDLE",
    "S-Q-STALL",
    "S-Q-FIFO",
)
async def test_random_fifo_history(queue_env, queue_rng, record_property):
    """Cross long stalls, full pressure, and occupied exchanges."""
    initial_count = queue_rng.randint(1, 3)
    wait_edges = queue_rng.randint(5, 10)
    append_edges = sorted(
        queue_rng.sample(range(wait_edges), 4 - initial_count)
    )
    exchange_lengths = [queue_rng.randint(5, 8) for _ in range(3)]
    record_property(
        "queue_history",
        (
            f"{initial_count=}, {wait_edges=}, "
            f"{append_edges=}, {exchange_lengths=}"
        ),
    )
    offers = _offers(queue_rng)

    async with queue_env:
        accepted = [next(offers) for _ in range(initial_count)]
        for index, offer in enumerate(accepted):
            edge = await queue_env.step(offer)
            assert edge.occupancy == index
            assert edge.expected_accepted_uid == offer.uid
            assert edge.before == (None if index == 0 else accepted[0].payload)
            assert edge.after == accepted[0].payload
            assert edge.transfer is None
        head = accepted[0].payload

        for index in range(wait_edges):
            offer = None
            if index in append_edges:
                offer = next(offers)
                accepted.append(offer)
            edge = await queue_env.step(offer)
            if offer is None:
                assert edge.enq is None
            else:
                assert edge.expected_accepted_uid == offer.uid
            assert (edge.before, edge.after, edge.transfer) == (
                head,
                head,
                None,
            )

        blocked = next(offers)
        edge = await queue_env.step(blocked)
        assert edge.occupancy == 4
        assert edge.expected_rejected_uid == blocked.uid
        assert (edge.before, edge.after, edge.transfer) == (
            head,
            head,
            None,
        )

        competing = next(offers)
        edge = await queue_env.step(competing, ready=True)
        assert edge.occupancy == 4
        assert edge.expected_rejected_uid == competing.uid
        assert (edge.transfer, edge.after) == (
            head,
            accepted[1].payload,
        )
        transfers = [edge.transfer]

        for occupancy, length in zip(
            (3, 2, 1), exchange_lengths, strict=True
        ):
            for _ in range(length):
                offer = next(offers)
                edge = await queue_env.step(offer, ready=True)
                assert edge.occupancy == occupancy
                assert edge.expected_accepted_uid == offer.uid
                accepted.append(offer)
                transfers.append(edge.transfer)
            if occupancy > 1:
                pop = await queue_env.step(ready=True)
                assert pop.enq is None
                transfers.append(pop.transfer)

        drained, = await queue_env.drain(limit=1)
        transfers.append(drained.transfer)
        assert transfers == [offer.payload for offer in accepted]

        tail = await queue_env.step(ready=True)
        assert (tail.before, tail.after, tail.transfer) == (
            None,
            None,
            None,
        )
        queue_env.finish()
        assert queue_env.checker.completed == tuple(
            offer.uid for offer in accepted
        )
        assert queue_env.checker.rejected == {blocked.uid, competing.uid}
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == len(accepted)


@pytest.mark.random
@pytest.mark.scenario("S-Q-RESET")
async def test_random_reset_after_partial_delivery(
    queue_env, queue_rng, record_property
):
    """Cancel only pending UIDs after slot reuse and recover new epochs."""
    histories = [
        (
            pending,
            queue_rng.randint(5, 8),
            queue_rng.randint(1, 4),
        )
        for pending in queue_rng.sample(range(1, 5), 2)
    ]
    record_property("queue_reset_histories", str(histories))
    offers = _offers(queue_rng)

    async with queue_env:
        delivered = []
        cancelled = set()
        for pending_count, exchange_count, held_edges in histories:
            issued = [
                next(offers)
                for _ in range(exchange_count + pending_count)
            ]
            for index, offer in enumerate(issued):
                edge = await queue_env.step(
                    offer,
                    ready=index <= exchange_count,
                )
                expected_transfer = (
                    issued[index - 1].payload
                    if 0 < index <= exchange_count
                    else None
                )
                assert edge.transfer == expected_transfer

            earlier = issued[:exchange_count]
            pending = issued[exchange_count:]
            delivered.extend(offer.uid for offer in earlier)
            assert queue_env.checker.completed == tuple(delivered)

            quiet = await queue_env.step()
            assert (
                quiet.before,
                quiet.after,
                quiet.transfer,
            ) == (pending[0].payload, pending[0].payload, None)

            reset = await queue_env.set_reset(True)
            assert reset.before_cycle == reset.after_cycle == quiet.cycle
            assert (reset.before, reset.after) == (
                pending[0].payload,
                None,
            )
            assert reset.cancelled_uids == tuple(
                offer.uid for offer in pending
            )
            cancelled.update(reset.cancelled_uids)

            for _ in range(held_edges):
                held = await queue_env.step()
                assert held.reset
                assert (
                    held.before,
                    held.after,
                    held.transfer,
                ) == (None, None, None)

            release = await queue_env.set_reset(False)
            assert release.before_cycle == release.after_cycle == held.cycle
            assert release.cancelled_uids == ()

            idle = await queue_env.step(ready=True)
            assert (idle.before, idle.after, idle.transfer) == (
                None,
                None,
                None,
            )

            new = next(offers)
            launch = await queue_env.step(new, ready=True)
            assert (launch.before, launch.after, launch.transfer) == (
                None,
                new.payload,
                None,
            )
            drained, = await queue_env.drain(limit=1)
            assert (
                drained.transfer,
                drained.delivered_uid,
                drained.after,
            ) == (new.payload, new.uid, None)
            delivered.append(new.uid)

            tail = await queue_env.step(ready=True)
            assert (tail.before, tail.after, tail.transfer) == (
                None,
                None,
                None,
            )

        queue_env.finish()
        assert queue_env.checker.completed == tuple(delivered)
        assert queue_env.checker.cancelled == cancelled
        assert queue_env.checker.rejected == set()
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == len(delivered)
