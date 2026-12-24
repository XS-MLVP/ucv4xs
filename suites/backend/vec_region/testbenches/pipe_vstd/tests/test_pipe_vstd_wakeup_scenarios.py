"""Real-DUT scenarios for R-WAKEUP (vector wakeup candidate family).

``vp.wakeup`` is a combinational output: the entry stage contributes a latency-0
candidate and the second stage a latency-1 candidate; ``wen`` is their OR,
``pdest`` the low-seven-bit OR of the selected targets and ``delay`` is constant
zero.  ``S-WAKEUP-EXCLUDED`` and ``S-WAKEUP-MULTITARGET`` are the documented
characterization/gap cases (inferred exclusion encoding / OPEN-WAKEUP-01) and are
marked uncertain.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd.tests.scenario_support import legal_request


def _wakeup(env):
    return env.monitor.channel("vp_wakeup")


@pytest.mark.scenario("S-WAKEUP-D0")
async def test_wakeup_from_entry_delay0_candidate(pipe_vstd__env):
    """R-WAKEUP: entry-level latency-0 candidate drives the wakeup bus."""
    env = pipe_vstd__env
    request = legal_request(
        111, vpWen=1, latency=0, fuType=0x00020000, pdest=0x4D
    )
    acceptance = await env.send(request)
    assert acceptance.accepted is True
    await env.idle(1)
    wakeup = _wakeup(env)
    assert int(wakeup["wen"]) == 1
    assert int(wakeup["pdest"]) == (request.pdest & 0x7F)
    assert int(wakeup["delay"]) == 0

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-WAKEUP-D1")
async def test_wakeup_from_second_stage_delay1_candidate(pipe_vstd__env):
    """R-WAKEUP: second-stage latency-1 candidate drives the wakeup bus."""
    env = pipe_vstd__env
    request = legal_request(
        112, vpWen=1, latency=1, fuType=0x00020000, pdest=0x55
    )
    acceptance = await env.send(request)
    assert acceptance.accepted is True
    await env.idle(2)
    wakeup = _wakeup(env)
    assert int(wakeup["wen"]) == 1
    assert int(wakeup["pdest"]) == (request.pdest & 0x7F)
    assert int(wakeup["delay"]) == 0

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-WAKEUP-EMPTY")
async def test_wakeup_no_candidate_is_empty(pipe_vstd__env):
    """R-WAKEUP: no candidate produces an empty wakeup (wen/pdest/delay zero)."""
    env = pipe_vstd__env
    await env.idle(1)
    wakeup = _wakeup(env)
    assert int(wakeup["wen"]) == 0
    assert int(wakeup["pdest"]) == 0
    assert int(wakeup["delay"]) == 0

    summary = await env.finish(timeout_cycles=20, observe_cycles=1)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-WAKEUP-EXCLUDED")
@pytest.mark.uncertain(
    reason="the excluded fuType bit encoding (bit23/bit25) is RTL-inferred; only the"
    " observable consistency is recorded, not protocol correctness",
    reference="docs/spec/verification/IssuePipeVstd.md#S-WAKEUP-EXCLUDED",
)
async def test_wakeup_excluded_fu_type_not_candidate(pipe_vstd__env):
    """R-WAKEUP (characterization): an excluded fuType forms no candidate."""
    env = pipe_vstd__env
    request = legal_request(
        113, vpWen=1, latency=0, fuType=0x00820000, pdest=0x3C
    )
    acceptance = await env.send(request)
    assert acceptance.accepted is True
    await env.idle(1)
    wakeup = _wakeup(env)
    assert int(wakeup["wen"]) == 0, "inferred excluded fuType must not wake up"
    assert int(wakeup["delay"]) == 0

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-WAKEUP-MULTITARGET")
@pytest.mark.uncertain(
    reason="OPEN-WAKEUP-01: same-cycle entry/second-stage targets are bitwise-OR"
    " combined; two independent wakeups cannot be expressed, only the OR is recorded",
    reference="docs/spec/verification/IssuePipeVstd.md#S-WAKEUP-MULTITARGET",
)
async def test_wakeup_same_cycle_targets_or_combined(pipe_vstd__env):
    """R-WAKEUP (OPEN-WAKEUP-01): same-cycle targets are OR-combined."""
    env = pipe_vstd__env
    second = legal_request(
        114, vpWen=1, latency=1, fuType=0x00020000, pdest=0x45, robIdx_value=0x45
    )
    entry = legal_request(
        115, vpWen=1, latency=0, fuType=0x00020000, pdest=0x22, robIdx_value=0x46
    )
    await env.send(second)
    await env.send(entry)
    await env.idle(1)

    wakeup = _wakeup(env)
    combined = (second.pdest & 0x7F) | (entry.pdest & 0x7F)
    assert int(wakeup["wen"]) == 1
    assert int(wakeup["pdest"]) == combined
    assert int(wakeup["delay"]) == 0

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["outstanding"] == 0
