"""Environment facility self-checks: legal control and single-error controls.

These exercise the real driver -> edge monitor -> independent checker path on the
native DUT.  They prove the interaction and comparison chain; they are *not* DUT
functional scenarios and are marked so they do not earn scenario coverage.  Each
negative control feeds one deliberately wrong value to the checker and must be
rejected at that comparison, not blocked by a setup error.
"""

import pytest

from suites.backend.vec_region.testbenches.iq_vialu_vidiv_vfmac_vfdiv.env.bundle import PortMapError
from suites.backend.vec_region.testbenches.iq_vialu_vidiv_vfmac_vfdiv.env.checker import CheckerError, issue_identity_from_entry

pytestmark = [
    pytest.mark.selftest,
    pytest.mark.envcheck,
    pytest.mark.toffee_functional_coverage(False),
]


def _ready_entry(env, **overrides):
    """Build a complete legal enqueue payload via the strict transaction API."""
    baseline = {
        "fuType": 0x0,
        "opcode": 0x21,
        "robIdx_value": 5,
        "uopIdx": 2,
        "psrc_0": 11,
        "psrc_1": 12,
        "psrc_2": 13,
        "pdest": 9,
        "pdestV0": 3,
        "latency": 1,
        "srcType_0": 1,
        "srcType_1": 2,
        "srcType_2": 4,
        "selImm": 7,
        "imm": 0x1F,
    }
    baseline.update(overrides)
    return env.make_entry(**baseline)


def _expected_issue(entry):
    return issue_identity_from_entry(entry)


async def _enqueue_and_get_issue(env, entry):
    await env.reset()
    observation = await env.enqueue(entry0=entry)
    for _ in range(8):
        if observation.issue_valid == 1:
            return observation
        observation = await env.idle()
    raise AssertionError("ready entry never reached out_deq_0_valid")


async def test_envcheck_legal_enqueue_issue_compare(iq_vialu_vidiv_vfmac_vfdiv__env):
    """Legal control: real enqueue, monitor snapshot and identity comparison."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    observation = await env.reset()
    env.checker.expect_reset_empty(observation)
    env.checker.expect_capacity_signals(observation, 0)

    entry = _ready_entry(env)
    issued = await _enqueue_and_get_issue(env, entry)
    env.checker.expect_issue_identity(issued, _expected_issue(entry))
    env.checker.expect_capacity_signals(issued, 1)
    env.checker.expect_busy(
        issued, write_enable=0, fu_type=entry["fuType"], latency=entry["latency"]
    )
    assert env.checker.checks >= 4


async def test_envcheck_single_error_controls(iq_vialu_vidiv_vfmac_vfdiv__env):
    """Single-error controls fail exactly at the comparison they attack."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    entry = _ready_entry(env)
    issued = await _enqueue_and_get_issue(env, entry)

    with pytest.raises(CheckerError):
        env.checker.expect_issue_identity(
            issued, {"pdest": entry["pdest"] + 1}
        )
    with pytest.raises(CheckerError):
        env.checker.expect_no_issue(issued)
    with pytest.raises(CheckerError):
        env.checker.expect_capacity(issued, stash_valid=5, fast_valid=0)
    with pytest.raises(PortMapError):
        env.entry_request(0, {"not_a_real_field": 1})
    with pytest.raises(PortMapError):
        env.port("no_such_channel")

    # The same wrong expectation is caught by the same checker on the legal
    # observation later, proving it is not a one-off setup failure.
    with pytest.raises(CheckerError):
        env.checker.expect_issue_identity(
            issued, _expected_issue(_ready_entry(env, pdest=entry["pdest"] + 1))
        )


async def test_envcheck_missing_response_keeps_entry(iq_vialu_vidiv_vfmac_vfdiv__env):
    """A missing response must not time out or re-issue the entry."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    entry = _ready_entry(env)
    await _enqueue_and_get_issue(env, entry)

    quiet = None
    for _ in range(4):
        quiet = await env.idle()
        env.checker.expect_no_issue(quiet)
        env.checker.expect_capacity_signals(quiet, 1)

    # Negative: claiming the entry was released here must fail the comparison.
    with pytest.raises(CheckerError):
        env.checker.expect_capacity_signals(quiet, 0)


async def test_envcheck_is0_success_completion(iq_vialu_vidiv_vfmac_vfdiv__env):
    """is0 success on the next edge releases the previously issued entry."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    entry = _ready_entry(env)
    await _enqueue_and_get_issue(env, entry)

    cleared = await env.respond(is0_success=1)
    env.checker.expect_capacity_signals(cleared, 0)
    env.checker.expect_no_issue(cleared)
    for _ in range(2):
        cleared = await env.idle()
        env.checker.expect_capacity_signals(cleared, 0)
        env.checker.expect_no_issue(cleared)

    # Negative: the removed entry must not be claimed as still issued.
    with pytest.raises(CheckerError):
        env.checker.expect_issue_identity(
            cleared, {"robIdx_value": entry["robIdx_value"]}
        )
