"""Unique driver ownership and monitor phase self-checks."""

import pytest
from toffee import RisingEdge

from suites.backend.ctrl.testbenches.fusion_decoder.env import FusionDecoderDriver


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_unique_driver_claim_and_monitor_phase(fusion_decoder__env):
    env = fusion_decoder__env
    assert isinstance(env.monitor.trigger, RisingEdge)
    assert env.driver.name == "fusiondecoder.input"
    second_driver = FusionDecoderDriver(env.driver.bundle)
    with pytest.raises(RuntimeError, match="already have a driver"):
        await second_driver.__aenter__()
