"""Positive and single-error controls for the VfRegFile environment.

These tests prove the interaction and comparison chain, not DUT functional
correctness.  Each negative control catches the expected failure at the
declared checkpoint, so the selftest itself stays green while the control is
shown to be discriminating.
"""

import pytest
from toffee import ScoreboardMismatch

from suites.backend.vec_region.testbenches.vf_reg_file.env import (
    CheckError,
    CycleLedger,
    CycleRequest,
    ObservationError,
    TransactionError,
    VfRegFileEnv,
    WritePort,
)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_legal_write_read(vf_reg_file__env):
    env = vf_reg_file__env
    await env.reset()
    data = 0x0123456789ABCDEF0123456789ABCDEF
    write_obs = await env.write(0, 0x40, data)
    read_obs = await env.read(0, 0x40)
    env.checker.check_debug(0x40, data, write_obs.snapshot(0x40))
    env.checker.check_read(0, data, read_obs.read(0))
    env.checker.check_debug(0x40, data, read_obs.snapshot(0x40))
    assert env.checker.checks == 3
    assert env.finish() == 3


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_wrong_payload_rejected(vf_reg_file__env):
    env = vf_reg_file__env
    await env.reset()
    data = 0xAAAABBBBCCCCDDDDEEEEFFFF00001111
    await env.write(0, 0x21, data)
    observation = await env.read(0, 0x21)
    with pytest.raises(ScoreboardMismatch):
        env.checker.check_read(0, data ^ 1, observation.read(0))
    env.checker.check_read(0, data, observation.read(0))
    env.checker.check_debug(0x21, data, observation.snapshot(0x21))
    assert env.checker.checks == 2
    assert env.finish() == 3


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_wrong_identity_rejected(vf_reg_file__env):
    env = vf_reg_file__env
    await env.reset()
    first, second = 0x11112222333344445555666677778888, 0x9999AAAABBBBCCCCDDDDEEEEFFFF0000
    await env.write(0, 0x01, first)
    await env.write(0, 0x02, second)
    observation = await env.read_all([0x01, 0x02] + [0] * 12)
    assert observation.read(0) == first
    assert observation.read(1) == second
    with pytest.raises(ScoreboardMismatch):
        env.checker.check_read(0, first, observation.read(1))
    with pytest.raises(CheckError):
        env.checker.check_read(14, first, observation.read(0))
    env.checker.check_read(0, first, observation.read(0))
    env.checker.check_read(1, second, observation.read(1))
    assert env.checker.checks == 2
    assert env.finish() == 4


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_missing_and_duplicate_observation(vf_reg_file__env):
    env = vf_reg_file__env
    await env.reset()
    observation = await env.write(0, 0x30, 0xDEADBEEF)
    ledger = CycleLedger()
    ledger.record(observation)
    with pytest.raises(ObservationError):
        ledger.record(observation)
    with pytest.raises(ObservationError):
        CycleLedger().finish(expected=1)
    assert ledger.finish(expected=1) == 1
    assert env.finish() == 2


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_idle_write_not_accepted(vf_reg_file__env):
    env = vf_reg_file__env
    await env.reset()
    data = 0x0123456789ABCDEF
    await env.write(0, 0x05, data)
    idle = await env.cycle(CycleRequest.idle())
    env.checker.check_debug(0x05, data, idle.snapshot(0x05))
    assert env.checker.checks == 1
    assert env.finish() == 3


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_out_of_domain_transaction_rejected():
    with pytest.raises(TransactionError):
        CycleRequest.build(read_addrs=[128] + [0] * 13)
    with pytest.raises(TransactionError):
        WritePort(1, 0, 1 << 128)
    with pytest.raises(TransactionError):
        CycleRequest.build(writes=[WritePort(1, 0, 0)] * 8)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_cleanup_after_body_error(vf_reg_file__native_dut):
    native_dut = vf_reg_file__native_dut
    environment = VfRegFileEnv(native_dut)
    with pytest.raises(RuntimeError, match="injected body failure"):
        async with environment:
            raise RuntimeError("injected body failure")
    assert environment._entered is False
