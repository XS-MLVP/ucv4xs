"""First-evaluation reset scenario through the startup environment."""

import pytest

from .test_scenario_templates import Scenario, _registers
from ..transactions import Slot


@pytest.mark.scenario("S-RESET-DEFAULT", "S-RESET-UNKNOWN", "S-RESET-RESUME")
async def test_quiet_reset_at_first_explicit_eval(bus_error_startup_env):
    defaults = _registers(0, 0, 0)

    async def scenario(bench):
        history = Scenario(bench)
        start = history.ledger.edge
        await history.edge(Slot.VALUE, 0, known=0)
        for slot, expected in defaults.items():
            # VALUE has no establishing byte history and its startup read is
            # not admitted. The inactive probes above check padding only.
            if slot != Slot.VALUE:
                await history.edge(slot, expected, bus="read", source=7, known=0)
        await history.finish(start=start, known=0)
        assert len(history.ledger.accepted) == len(defaults) - 1

    with bus_error_startup_env(defaults) as bench:
        await bench.run(scenario)
