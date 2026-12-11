"""Public transaction smoke for the integrated Queue testbench."""

from suites.cache.l2.testbenches.queue.transactions import Offer


async def test_smoke(queue_env):
    item = Offer(1, (0x81234567, 0x205, 1, 0xA3, 0x9000000001F))
    async with queue_env:
        launch = await queue_env.step(item, ready=True)
        assert (launch.before, launch.after, launch.transfer) == (None, item.payload, None)
        delivered, = await queue_env.drain(limit=1)
        assert (delivered.transfer, delivered.delivered_uid, delivered.after) == (
            item.payload,
            item.uid,
            None,
        )
        queue_env.finish()
