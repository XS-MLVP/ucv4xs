"""Environment positive and single-error self-checks for the Trace DUT.

These exercise the real sampling/comparison/completion chain and the
independent ledger.  Every negative control injects exactly one error and is
expected to be recognised at its declared checkpoint (field comparison,
identity reconciliation, or bounded finish), so the test suite itself passes.
Self-check results do not count as DUT functional coverage.
"""

import pytest
from toffee import ScoreboardMismatch

from suites.backend.ctrl.testbenches.trace.env.checker import TraceChecker, TraceCheckerError, TraceIncompleteError
from suites.backend.ctrl.testbenches.trace.env.transactions import ExpectedCycle, OutputCycle, TraceGroup, valid_block

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _pc(valid=0, ftqIdx=0):
    return {"valid": valid, "ftqIdx": ftqIdx}


def _enc(valid=0, ftqOffset=0, itype=0, iretire=0, ilastsize=0):
    return {
        "valid": valid,
        "ftqOffset": ftqOffset,
        "itype": itype,
        "iretire": iretire,
        "ilastsize": ilastsize,
    }


def _expected(tick=2, pc=None, enc=None, commit=0, pc_groups=None, enc_groups=None):
    pc = tuple(pc) if pc is not None else (_pc(), _pc(), _pc())
    enc = tuple(enc) if enc is not None else (_enc(), _enc(), _enc())
    pc_groups = tuple(pc_groups) if pc_groups is not None else (None, None, None)
    enc_groups = tuple(enc_groups) if enc_groups is not None else (None, None, None)
    return ExpectedCycle(
        tick=tick,
        pcMem=pc,
        encoder=enc,
        commit=commit,
        pc_groups=pc_groups,
        enc_groups=enc_groups,
    )


def _actual(tick=2, pc=None, enc=None, commit=0, reset=0):
    pc = tuple(pc) if pc is not None else (_pc(), _pc(), _pc())
    enc = tuple(enc) if enc is not None else (_enc(), _enc(), _enc())
    return OutputCycle(tick=tick, reset=reset, pcMem=pc, encoder=enc, commit=commit)


def _group(group_id=0):
    return TraceGroup(
        group_id=group_id,
        ftqIdx=3,
        ftqOffset=2,
        itype=1,
        iretire=5,
        ilastsize=1,
    )


@pytest.mark.asyncio
async def test_envcheck_legal_single_block(trace__env):
    env = trace__env
    await env.offer_block(
        ftqIdx=3, ftqOffset=2, itype=1, iretire=5, ilastsize=1
    )
    for _ in range(6):
        await env.idle()
    await env.finish()

    assert env.checker.ledger.offered_blocks == 1
    assert env.checker.ledger.completed_ids() == {0}
    assert env.checker.ledger.outstanding_ids() == set()
    assert env.checker.cycles_checked > 0


@pytest.mark.asyncio
async def test_envcheck_legal_merged_group(trace__env):
    env = trace__env
    blocks = (
        valid_block(ftqIdx=1, ftqOffset=0, itype=0, iretire=3, ilastsize=0),
        valid_block(ftqIdx=2, ftqOffset=1, itype=1, iretire=4, ilastsize=1),
    )
    await env.offer_blocks(blocks)
    for _ in range(6):
        await env.idle()
    await env.finish()

    accepted = env.model.accepted_groups
    assert len(accepted) == 1
    group = accepted[0]
    assert group.ftqIdx == 1
    assert group.ftqOffset == 0
    assert group.itype == 1
    assert group.iretire == 7
    assert group.ilastsize == 1
    assert env.checker.ledger.completed_ids() == {group.group_id}


@pytest.mark.asyncio
async def test_envcheck_idle_no_group(trace__env):
    env = trace__env
    await env.finish()
    assert env.model.accepted_groups == []
    assert env.checker.ledger.offered_blocks == 0
    assert env.checker.ledger.outstanding_ids() == set()


@pytest.mark.asyncio
async def test_envcheck_finish_timeout_keeps_obligation(trace__env):
    env = trace__env
    await env.offer_block(
        ftqIdx=4, ftqOffset=1, itype=2, iretire=6, ilastsize=0
    )
    with pytest.raises(TraceIncompleteError, match="finish timeout"):
        await env.finish(timeout_cycles=1, observe_cycles=0)
    assert env.outstanding_ids
    assert env.checker.ledger.completed_ids() != env.outstanding_ids


def test_checker_rejects_wrong_field():
    checker = TraceChecker()
    checker.ledger.record_accepted([_group()])
    expected = _expected(
        pc=(_pc(1, 3), _pc(), _pc()),
        enc=(_enc(), _enc(), _enc()),
        pc_groups=(0, None, None),
    )
    actual = _actual(
        pc=(_pc(1, 4), _pc(), _pc()),
        enc=(_enc(), _enc(), _enc()),
    )
    with pytest.raises(ScoreboardMismatch):
        checker.check_cycle(expected, actual)


def test_checker_rejects_dropped_response():
    checker = TraceChecker()
    checker.ledger.record_accepted([_group()])
    expected = _expected(
        pc=(_pc(1, 3), _pc(), _pc()),
        pc_groups=(0, None, None),
    )
    actual = _actual(pc=(_pc(), _pc(), _pc()))
    with pytest.raises(ScoreboardMismatch):
        checker.check_cycle(expected, actual)


def test_checker_rejects_duplicate_response():
    checker = TraceChecker()
    expected = _expected()
    actual = _actual(pc=(_pc(1, 3), _pc(), _pc()))
    with pytest.raises(ScoreboardMismatch):
        checker.check_cycle(expected, actual)


def test_checker_rejects_wrong_commit():
    checker = TraceChecker()
    expected = _expected(commit=1)
    actual = _actual(commit=0)
    with pytest.raises(ScoreboardMismatch):
        checker.check_cycle(expected, actual)


def test_checker_rejects_unknown_identity():
    checker = TraceChecker()
    checker.ledger.record_accepted([_group(0)])
    expected = _expected(
        pc=(_pc(1, 3), _pc(), _pc()),
        pc_groups=(1, None, None),
    )
    actual = _actual(pc=(_pc(1, 3), _pc(), _pc()))
    with pytest.raises(TraceCheckerError, match="unknown group identity 1"):
        checker.check_cycle(expected, actual)


def test_checker_rejects_tick_mismatch():
    checker = TraceChecker()
    expected = _expected(tick=2)
    actual = _actual(tick=4)
    with pytest.raises(TraceCheckerError, match="snapshot tick mismatch"):
        checker.check_cycle(expected, actual)


def test_ledger_rejects_duplicate_identity():
    checker = TraceChecker()
    checker.ledger.record_accepted([_group(0)])
    with pytest.raises(TraceCheckerError, match="duplicate accepted group identity"):
        checker.ledger.record_accepted([_group(0)])


def test_ledger_finish_rejects_incomplete():
    checker = TraceChecker()
    checker.ledger.record_accepted([_group(0)])
    checker.ledger.mark_pc([0])
    assert checker.ledger.outstanding_ids() == {0}
    with pytest.raises(TraceIncompleteError, match="not completed"):
        checker.ledger.finish_check()


def test_ledger_cancel_clears_outstanding():
    checker = TraceChecker()
    checker.ledger.record_accepted([_group(0)])
    checker.ledger.mark_pc([0])
    checker.ledger.cancel_outstanding()
    assert checker.ledger.outstanding_ids() == set()
    assert checker.ledger.cancelled == {0}
    checker.ledger.finish_check()
