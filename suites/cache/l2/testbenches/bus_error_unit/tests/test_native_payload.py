"""Check report payload fidelity through the admitted Get path."""

import pytest

from .test_scenario_templates import OLD, Scenario, _registers
from ..transactions import Slot


@pytest.mark.scenario("S-CAP-SINGLE", "S-CAP-HISTORY", "S-WAIT-EVENT", "S-LINK-FLOW")
@pytest.mark.parametrize(
    ("reporter", "cause", "raw_bit", "payload"),
    (
        pytest.param("icache", 0, 0x1, 0x91_6a_c7_3d_b2_58, id="icache"),
        pytest.param("dcache", 1, 0x2, 0x6a_c7_3d_b2_58_91, id="dcache"),
        pytest.param("uncache", 2, 0x4, 0xc7_3d_b2_58_91_6a, id="uncache"),
        pytest.param("l2", 3, 0x8, 0x3d_b2_58_91_6a_c7, id="l2"),
    ),
)
async def test_report_payload_through_held_get(bus_error_env, reporter, cause, raw_bit, payload):
    """Exercise each byte and both bit polarities with a quiet and a locked control."""
    # P-LINK/SELECT/CAPTURE/IRQ/RESET and the input plan determine these
    # expectations before the first edge. Each byte has a distinct label.
    opposite = payload ^ 0xffff_ffff_ffff
    assert len(set(payload.to_bytes(6, "big"))) == 6
    assert all(len({old, first, second}) == 3 for old, first, second in zip(
        OLD.to_bytes(6, "big"), payload.to_bytes(6, "big"), opposite.to_bytes(6, "big"), strict=True,
    ))
    accrued = 0x1 | raw_bit
    second_value = payload if cause else opposite

    async def scenario(bench):
        history = Scenario(bench)
        await history.prestate(value=OLD, event_source="icache", cause=0, accrued=0x1)
        start = history.ledger.edge
        await history.edge(Slot.VALUE, OLD, bus="wait", source=0x15)
        await history.edge(Slot.VALUE, OLD, after=payload, bus="wait", source=0x15,
                           event=(reporter, payload))
        await history.edge(Slot.VALUE, payload, bus="wait", source=0x15)
        await history.edge(Slot.VALUE, payload, bus="read", source=0x15,
                           readbacks=_registers(cause, payload, accrued))
        await history.check_quiet_tail(start=start, first=(Slot.VALUE, payload), second=(Slot.ACCRUED, accrued))

        start = history.ledger.edge
        await history.edge(Slot.VALUE, payload, after=second_value, bus="read", source=0x05,
                           event=(reporter, opposite), readbacks=_registers(cause, second_value, accrued))
        if cause:
            await history.check_quiet_tail(start=start, first=(Slot.VALUE, payload), second=(Slot.ACCRUED, accrued))
            # Quiet reset restores a fresh capture opportunity. The already
            # known VALUE is compared at all reset phases and survives reset.
            await history.reset(Slot.VALUE, before=payload, after=payload, known=0x3f)
            start = history.ledger.edge
            await history.edge(Slot.VALUE, payload, after=opposite, bus="read", source=0x15,
                               event=(reporter, opposite), readbacks=_registers(cause, opposite, raw_bit))
        await history.finish(start=start, cause=cause)

    await bus_error_env.run(scenario)
