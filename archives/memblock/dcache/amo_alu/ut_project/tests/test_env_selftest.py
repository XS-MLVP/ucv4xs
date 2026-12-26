"""Positive and negative self-checks for the AMOALU environment fixture.

These checks exercise the environment interaction and comparison chain only:
Bundle/driver claim, COMB_STABLE sampling, same-phase snapshot comparison,
coverage sampling after a successful comparison, and bounded completion.
They are marked `selftest` and `envcheck` and do not count as DUT functional
coverage credit; the managed runner pauses functional sampling for them.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch, XPhase

from checker import reference_amoalu
from env import AmoaluChecker, AmoaluEnv
from transactions import AmoaluRequest

MASK64 = (1 << 64) - 1


def _load_coverage():
    from env import _load_project_coverage

    return _load_project_coverage()


def _local_groups():
    cov = _load_coverage()
    return cov.instantiate_amoalu_groups(capture=False)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.toffee_functional_coverage(False)
async def test_env_legal_transactions_pass_with_same_phase_snapshot_and_finish(env):
    """Legal controls across command families must pass the full chain."""

    cases = [
        # (mask, cmd, lhs, rhs, hand-computed expected io_out)
        (0xFF, 0x9, 0x0F0F0F0F0F0F0F0F, 0xF0F0F0F0F0F0F0F0, 0xFFFFFFFFFFFFFFFF),  # XOR
        (0xFF, 0xA, 1, 2, 3),  # OR
        (0xF0, 0xB, 0xAAAAAAAAAAAAAAAA, 0xFFFFFFFF00000000, 0xAAAAAAAAAAAAAAAA),  # AND
        (0x01, 0x8, 0x00000000000000FF, 0x0000000000000001, 0x0000000000000000),  # ADD byte lane wrap
        (0xFF, 0x8, 0xFFFFFFFF, 1, 0x100000000),  # ADD wide mask[3]=1 carry
        (0xF7, 0x8, 0xFFFFFFFF, 1, 0x00000000FF000000),  # ADD wide mask[3]=0 cut
        (0x01, 0xC, 0x80, 0x7F, 0x80),  # MIN signed: -128 < 127 -> lhs
        (0x01, 0xE, 0x80, 0x7F, 0x7F),  # MIN unsigned: 128 > 127 -> rhs
        (0xF0, 0xC, 0x8000000000000000, 0x7FFFFFFFFFFFFFFF, 0x8000000000000000),  # MIN wide64
        (0xF0, 0x3, 0x1122334455667788, 0x99AABBCCDDEEFF00, 0x99AABBCC55667788),  # default -> rhs
    ]
    for mask, cmd, lhs, rhs, expected in cases:
        request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
        assert reference_amoalu(mask, cmd, lhs, rhs) == expected
        observation = await env.apply(request)
        assert observation.io_mask == mask
        assert observation.io_cmd == cmd
        assert observation.io_lhs == lhs
        assert observation.io_rhs == rhs
        assert observation.io_out == expected
        assert observation.phase is XPhase.COMB_STABLE

    # Repeating the same vector must produce the same combinational result.
    repeated = AmoaluRequest(
        mask=0xFF, cmd=0x9, lhs=0x0F0F0F0F0F0F0F0F, rhs=0xF0F0F0F0F0F0F0F0
    )
    first = await env.transact(repeated)
    second = await env.transact(repeated)
    assert first.io_out == second.io_out == 0xFFFFFFFFFFFFFFFF
    summary = await env.finish()
    assert summary == {
        "offered": len(cases) + 2,
        "drive_completed": len(cases) + 2,
        "observed": len(cases) + 2,
        "checked": len(cases) + 2,
        "sampled": len(cases) + 2,
        "pending": 0,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.toffee_functional_coverage(False)
async def test_env_coverage_sampling_uses_same_compared_snapshot(native_dut):
    """Formal coverage is sampled only in the checked consumption path."""

    groups = _local_groups()
    async with AmoaluEnv(native_dut, coverage_groups=groups) as local_env:
        request = AmoaluRequest(
            mask=0xFF, cmd=0x9, lhs=0x0F0F0F0F0F0F0F0F, rhs=0xF0F0F0F0F0F0F0F0
        )
        observation = await local_env.apply(request)
        assert observation.io_out == 0xFFFFFFFFFFFFFFFF
        await local_env.finish()
    iface = groups["amoalu_interface_mask"].report()
    assert iface["samples"] == 1
    cmd_point = next(p for p in iface["points"] if p["name"] == "cmd_code")
    assert cmd_point["counts"]["xor"] == 1
    logic = groups["amoalu_logic"].report()
    logic_cmd = next(p for p in logic["points"] if p["name"] == "logic_cmd")
    assert logic_cmd["counts"]["xor"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.toffee_functional_coverage(False)
async def test_env_checker_rejects_single_field_errors(env):
    """Single-error controls must be detected at the checker comparison point."""

    request = AmoaluRequest(
        mask=0xFF, cmd=0x9, lhs=0x0F0F0F0F0F0F0F0F, rhs=0xF0F0F0F0F0F0F0F0
    )
    observation = await env.apply(request)
    assert observation.io_out == 0xFFFFFFFFFFFFFFFF

    # Use a fresh checker for the negative controls so the env checker stays clean.
    negative_checker = AmoaluChecker("amoalu_checker_negative")
    with pytest.raises(ScoreboardMismatch) as out_mismatch:
        negative_checker.check(request, replace(observation, io_out=observation.io_out ^ 1))
    assert "io_out" in str(out_mismatch.value)

    with pytest.raises(ScoreboardMismatch) as echo_mismatch:
        negative_checker.check(request, replace(observation, io_mask=0x00))
    assert "io_mask" in str(echo_mismatch.value)

    with pytest.raises(ScoreboardMismatch) as phase_mismatch:
        negative_checker.check(request, replace(observation, phase=XPhase.RISING_STABLE))
    assert "event_phase" in str(phase_mismatch.value)

    # The legal control in this env remains balanced and finishes cleanly.
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.toffee_functional_coverage(False)
async def test_env_wrong_expected_is_rejected_without_coverage_credit(native_dut):
    """A wrong expected answer must fail before coverage is sampled."""

    groups = _local_groups()
    request = AmoaluRequest(
        mask=0xFF, cmd=0x9, lhs=0x0F0F0F0F0F0F0F0F, rhs=0xF0F0F0F0F0F0F0F0
    )
    async with AmoaluEnv(native_dut, coverage_groups=groups) as local_env:
        local_env.checker.expected_output = lambda req: (
            reference_amoalu(req.mask, req.cmd, req.lhs, req.rhs) ^ 1
        )
        with pytest.raises(ScoreboardMismatch) as mismatch:
            await local_env.apply(request)
        assert "io_out" in str(mismatch.value)
        assert local_env._observed == 1
        assert local_env._checked == 0
        assert local_env._sampled == 0
    for group in groups.values():
        assert group.report()["samples"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.toffee_functional_coverage(False)
async def test_env_finish_does_not_clear_outstanding_observation_debt(native_dut):
    """finish()/reset() must not silently consume or fabricate observations."""

    groups = _local_groups()
    request = AmoaluRequest(
        mask=0xFF, cmd=0x9, lhs=0x0F0F0F0F0F0F0F0F, rhs=0xF0F0F0F0F0F0F0F0
    )
    async with AmoaluEnv(native_dut, coverage_groups=groups) as local_env:
        await local_env.driver.send(request)
        for _ in range(20):
            if local_env.monitor.pending_count:
                break
            await asyncio.sleep(0)
        assert local_env.monitor.captured == 1
        assert local_env.monitor.pending_count == 1
        with pytest.raises(AssertionError) as finish_error:
            await local_env.finish()
        assert "unconsumed monitor observations" in str(finish_error.value)
        assert local_env.monitor.pending_count == 1
        with pytest.raises(RuntimeError):
            await local_env.reset()
        assert local_env.monitor.pending_count == 1
