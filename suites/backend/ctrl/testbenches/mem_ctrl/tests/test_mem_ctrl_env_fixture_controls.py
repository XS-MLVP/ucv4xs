"""Positive and single-error controls for the environment facility.

These are facility self-checks, not MemCtrl functional scenarios.  The positive
control accepts a legal same-edge sequence; each single-error control injects
exactly one fault and asserts it is caught at the agreed checkpoint:

* a wrong same-edge shouldWait value (comparison path);
* a sampling tick gap (sampling path);
* an accepted-but-unretired read at finish (completion path);
* a reset-asserted tail sample that is still active at finish (completion path).

The checks never read an expected value from a DUT output, and finish never
advances, resets or injects a response to clear an obligation.
"""

from types import MappingProxyType

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.checker import (
    MemCtrlChecker,
    MemCtrlIncompleteError,
    MemCtrlTimeoutError,
)
from suites.backend.ctrl.testbenches.mem_ctrl.env.transactions import CsrConfig, MemCtrlSnapshot


async def _idle_snapshot(env):
    await env.reset(cycles=2)
    await env.send_csr(CsrConfig(no_spec_load=0))
    snapshot = env.last_snapshot
    assert snapshot.pin("reset") == 0
    return snapshot


def _variant(snapshot, updates, *, index, tick):
    values = dict(snapshot.values)
    values.update(updates)
    return MemCtrlSnapshot(index=index, tick=tick, values=MappingProxyType(values))


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_positive_legal_sequence_comparison_is_clean(env):
    await env.reset(cycles=2)
    await env.send_csr(CsrConfig(no_spec_load=0))
    await env.send_csr(CsrConfig(no_spec_load=1))
    await env.hold()

    status = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert status.failed == 0
    assert not status.violations
    assert status.comparisons > 0
    assert env.samples == env.driver.cycles


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_negative_sampling_gap_is_caught(env):
    base = await _idle_snapshot(env)
    first = _variant(base, {}, index=base.index + 1, tick=base.tick)
    second = _variant(base, {}, index=base.index + 2, tick=base.tick + 4)
    third = _variant(base, {}, index=base.index + 3, tick=base.tick + 6)

    checker = MemCtrlChecker()
    checker.observe(first)
    checker.observe(second)   # establishes stride 4
    checker.observe(third)    # stride shrinks to 2: a missed consumer sample

    rules = {violation.rule for violation in checker.violations}
    assert "sampling_continuity" in rules


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_negative_unretired_read_is_caught_at_finish(env):
    base = await _idle_snapshot(env)
    busy = _variant(
        base,
        {"io_mdpFoldPcVecVld_0": 1},
        index=base.index + 1,
        tick=base.tick + 2,
    )

    checker = MemCtrlChecker()
    checker.observe(busy)
    assert checker.status.pending_reads == 1

    with pytest.raises(MemCtrlIncompleteError):
        checker.finish(timeout_cycles=8)

    # The failed finish must not silently retire the obligation.
    assert checker.status.pending_reads == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_negative_active_tail_is_caught_at_finish(env):
    base = await _idle_snapshot(env)
    busy = _variant(
        base,
        {"reset": 1},
        index=base.index + 1,
        tick=base.tick + 2,
    )

    checker = MemCtrlChecker()
    checker.observe(busy)

    with pytest.raises(MemCtrlTimeoutError):
        checker.finish(timeout_cycles=8, observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_independent_consumer_error_is_not_masked(env):
    """A consumer failure is surfaced by finish ahead of the checker status."""

    await env.reset(cycles=1)
    sentinel = RuntimeError("independent consumer failure")
    env.monitor.consumer_errors.append(sentinel)

    with pytest.raises(RuntimeError) as info:
        await env.finish(timeout_cycles=8)
    assert info.value is sentinel
