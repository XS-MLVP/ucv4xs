"""Check the first Queue transaction after an idle start and explicit reset."""

import pytest

from suites.cache.l2.testbenches.queue.transactions import Offer


@pytest.mark.parametrize(
    "queue_native_dut",
    [pytest.param(True, id="idle-before-reset")],
    indirect=True,
)
@pytest.mark.scenario("S-Q-RESET", "S-Q-EMPTY")
async def test_first_transaction_after_startup_reset(queue_env):
    offer = Offer(1, (0x81234567, 0x205, 1, 0xA3, 0x9000000001F))

    async with queue_env:
        idle = await queue_env.step(ready=True)
        assert (idle.before, idle.after, idle.transfer) == (None, None, None)

        first = await queue_env.step(offer, ready=True)
        assert (first.before, first.after, first.transfer) == (None, offer.payload, None)
        delivered, = await queue_env.drain(limit=1)
        assert (delivered.transfer, delivered.delivered_uid, delivered.after) == (
            offer.payload, offer.uid, None,
        )
        assert queue_env.checker.delivered == [offer.uid]

        tail = await queue_env.step(ready=True)
        assert (tail.before, tail.after, tail.transfer) == (None, None, None)
        queue_env.finish()
