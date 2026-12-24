"""Environment facility self-checks for the VlRegFile Toffee UT.

These nodes validate the interaction and comparison chain (reset/write/read/debug
through the unique driver and sampling monitor, plus the independent checker) on
a small legal control, and that a single wrong value is rejected by the
comparator at the promised point. They are environment self-checks: they do not
implement or credit the full functional scenario set and do not claim the DUT
hardware passed.
"""

import pytest

from suites.backend.vec_region.testbenches.vl_reg_file.checker import VlRegFileChecker
from suites.backend.vec_region.testbenches.vl_reg_file.env import (
    DRIVER_OWNERS,
    INPUT_DRIVEN_FIELDS,
    MONITOR_OWNERS,
    PORT_SPECS_BY_NAME,
    BundleError,
)
from toffee.scoreboard import ScoreboardMismatch


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_legal_transaction_and_comparison_chain(vl_reg_file__env):
    env = vl_reg_file__env
    checker = VlRegFileChecker()

    env.set_reset(1)
    await env.commit(2)
    checker.note_reset()
    env.set_reset(0)
    await env.commit(2)

    values = {0: 0x00, 1: 0xFF, 3: 0x5A, 16: 0xAA, 31: 0x55}
    for addr, value in values.items():
        await env.write(addr, value)
        checker.note_write(addr, value)

    for addr, value in values.items():
        port = addr % 4
        read_value = await env.read_port(port, addr)
        checker.check_read(port, addr, read_value)
        assert read_value == value
        debug_value = await env.debug(addr)
        checker.check_debug(addr, debug_value)
        assert debug_value == value

    sample = await env.next_sample()
    assert len(sample) == 15
    assert env.monitor is not None


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_checker_rejects_single_wrong_value(vl_reg_file__env):
    env = vl_reg_file__env
    checker = VlRegFileChecker()

    env.set_reset(1)
    await env.commit(2)
    checker.note_reset()
    env.set_reset(0)
    await env.commit(2)

    await env.write(5, 0x3C)
    checker.note_write(5, 0x3C)

    read_value = await env.read_port(2, 5)
    checker.check_read(2, 5, read_value)
    assert read_value == 0x3C

    wrong_actual = (read_value ^ 0xFF) & 0xFF
    with pytest.raises(ScoreboardMismatch):
        checker.check_read(2, 5, wrong_actual)

    with pytest.raises(ScoreboardMismatch):
        checker.scoreboard.check(
            expected=("sentinel", 5, 0x00),
            actual=("sentinel", 5, 0x01),
        )

    with pytest.raises(BundleError):
        env.bundle.write_input("io_readPorts_0_data", "read_port_0", 1)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_environment_ownership_is_unique():
    assert set(DRIVER_OWNERS) == set(INPUT_DRIVEN_FIELDS)
    assert not (set(DRIVER_OWNERS) & set(MONITOR_OWNERS))
    for name in DRIVER_OWNERS:
        assert PORT_SPECS_BY_NAME[name].direction == "in"
    for name in MONITOR_OWNERS:
        assert PORT_SPECS_BY_NAME[name].direction == "out"
    assert "clock" not in DRIVER_OWNERS
