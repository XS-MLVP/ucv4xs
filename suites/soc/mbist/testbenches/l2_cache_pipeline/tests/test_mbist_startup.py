"""Conditional leaf startup and a separate asynchronous reset control."""

import os

import pytest

from ._fixture_lifecycle_6_2 import _native_seed
from ..transactions import Expectation, IDLE, PortsExpected


INIT_ZERO = Expectation(
    PortsExpected((IDLE,) * 5, 0, None),
    "Inferred CK-INIT conditional output vector from S-INIT-ISOLATE",
)
ASYNC_ZERO = Expectation(
    PortsExpected((IDLE,) * 5, 0, None),
    "CK-RESET asserted with the clock held low and quiescent peers",
)


@pytest.fixture
def startup_env(env, native_dut, record_property):
    seed = _native_seed(native_dut)
    assert seed == int(os.environ.get("UCV_SEED", "1"))
    record_property("toffee_ut_seed", seed)
    return env


@pytest.mark.scenario("S-INIT-ISOLATE")
@pytest.mark.parametrize(
    ("startup_reset", "late_reset"),
    [(1, False), (0, False), (0, True)],
    indirect=["startup_reset"],
    ids=["high-first", "low-first", "low-then-async"],
)
async def test_leaf_startup(startup_env, startup_reset, late_reset, record_property):
    expectation = INIT_ZERO if startup_reset else None
    async with startup_env(capture=False, startup_expect=expectation) as agent:
        first = agent.startup_boundary()
        assert (first.sequence, first.tick, first.uid) == (0, 0, None)
        record = first.snapshot
        assert (record.clock, record.reset, record.ack) == (0, startup_reset, 0)
        if startup_reset:
            assert first.startup_ingress == (0,) * 9
        else:
            # Require a distinct simulator-initialized control at the same tick.
            assert any(first.startup_ingress)
            assert record.lanes != (IDLE,) * 5
        record_property("startup_first", {
            "tick": first.tick, "reset": record.reset, "ingress": first.startup_ingress,
            "ack": record.ack, "commands": record.lanes,
        })
        if late_reset:
            after = await agent.reset(1, ASYNC_ZERO)
            assert (after.sequence, after.tick, after.uid, after.phase) == (1, 0, None, "assert")
            assert after.startup_ingress == (0,) * 9
            record_property("startup_async", {
                "tick": after.tick, "reset": after.snapshot.reset, "ingress": after.startup_ingress,
                "ack": after.snapshot.ack, "commands": after.snapshot.lanes,
            })
