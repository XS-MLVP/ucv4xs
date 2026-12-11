"""Compare feedback A/B/A on both toggle directions of the repository build."""

import pytest

from .test_mbist_scenarios import _Scenario, _command, _ports, _with_ack


@pytest.mark.scenario('S-RETURN-OLD')
async def test_feedback_all_bits_return_to_zero(env, reference_model):
    """Use five known old lanes and full-width high/zero/high/zero inputs.

    L2MB-RETURN supplies the inferred conditional relation. Expected return
    values use the predeclared lane history and peer vectors; every boundary
    also compares all downstream command fields and local UID completion.
    This extends the local port experiment without claiming system responses.
    """
    widths = (256, 148, 148, 148, 148)
    codes = (0x10, 0x22, 0x34, 0x46, 0x58)
    previous_lane = 0
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-RETURN', '199-213, 281-283')
        for lane, code in enumerate(codes):
            command = _command(code, lane + 1)
            for high in (True, False, True, False):
                peers = _with_ack(tuple((1 << width) - 1 if high else 0 for width in widths))
                expected = reference_model(previous_lane=previous_lane, feedback=peers)
                await scenario.cycle(command, _ports(command, (lane,), expected), feedback=peers)
                previous_lane = lane
        scenario.finish(20)
