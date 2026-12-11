"""Smoke the public TXDAT API with the predeclared direct-path answer."""

from .test_transaction_api import _DIRECT_BLOCK, _DIRECT_FIELDS, _HIGH, _LOW
from ..transactions import Offer


async def test_smoke(txdat_env):
    offer = Offer.local("smoke", _DIRECT_BLOCK, **_DIRECT_FIELDS)
    async with txdat_env as agent:
        loaded = await agent.cycle(offer, ready=True)
        assert loaded.a and not loaded.f
        assert loaded.after.dat == _LOW
        low = await agent.cycle(ready=True)
        assert low.f and low.previous_uid == offer.uid
        assert low.before.dat == _LOW and low.after.dat == _HIGH
        high = await agent.cycle(ready=True)
        assert high.f and high.previous_uid == offer.uid
        assert high.before.dat == _HIGH and not high.after.out_valid
        await agent.drain()
        terminals = agent.finish(min_accepted=1)
        assert [(item.uid, item.consumed) for item in terminals] == [("smoke", (0, 2))]
