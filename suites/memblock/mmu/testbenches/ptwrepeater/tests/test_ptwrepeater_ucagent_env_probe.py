"""Port width and direction self-check for the PTWRepeaterNB environment."""

import pytest


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_output_widths_match_spec(uca_ptwrepeater_env, ut_check):
    """Every sampled output field must match its confirmed specification width."""
    env = uca_ptwrepeater_env
    await env.reset()
    gaps = env.width_gaps()
    ut_check("M-REQ-SINGLE", expected={}, actual=gaps)
