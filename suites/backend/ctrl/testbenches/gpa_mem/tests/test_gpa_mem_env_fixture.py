#coding=utf8
"""8.7 environment facility self-checks: legal controls and single-error controls.

Every test here is marked both selftest and envcheck.  The legal controls show
that the real-DUT chain accepts traffic, resolves the first response on the
declared edge, compares it against the independent model and conserves the
ledger.  Each single-error control injects exactly one fault and proves that
the intended checkpoint detects it, instead of a setup or teardown error
masking the primary failure.

These are facility self-checks only.  They are not a DUT functional scenario
PASS, claim no SC-* credit and are not coverage evidence.
"""

import pytest
from toffee import ScoreboardMismatch

import suites.backend.ctrl.testbenches.gpa_mem.coverage as coverage_defs

from suites.backend.ctrl.testbenches.gpa_mem.env import (
    EnvironmentProtocolError,
    GPAMemChecker,
    IncompleteTransactionError,
    ReadObservation,
    ReadRequest,
    STATUS_ACCEPTED,
    STATUS_CANCELLED,
    STATUS_COMMITTED,
    STATUS_COMPLETED,
    STATUS_OFFERED,
    STATUS_OPEN,
    TransactionLedger,
    WriteRequest,
)

pytestmark = [pytest.mark.envcheck, pytest.mark.selftest]

# 56-bit legal payloads; the top nibble of each constant is below bit 56.
LEGAL_DATA = 0x0123456789ABCD
BYPASS_DATA = 0xA5A55A5A0F0F01
RESET_OLD_DATA = 0x11112222333344
RESET_NEW_DATA = 0x55556666777788


def _read(uid, ptr, offset=0, is_rvc=1):
    """Build a read request whose offset/isRVC pair contributes offset 0."""

    return ReadRequest(uid, ptr, offset, is_rvc)


# ---------------------------------------------------------------------------
# legal controls
# ---------------------------------------------------------------------------
async def test_legal_write_then_read_matches_independent_model(gpa_mem__gpamem_env):
    gpamem_env = gpa_mem__gpamem_env
    env = gpamem_env
    write = await env.write(WriteRequest("legal-w0", 0x05, LEGAL_DATA, 0))
    assert write.status == STATUS_COMMITTED

    read = await env.read(_read("legal-r0", 0x05))
    assert read.status == STATUS_COMPLETED
    assert read.expected == ReadObservation(LEGAL_DATA, 0)
    assert read.observed == read.expected
    # The first valid response belongs to the read accepted one edge earlier.
    assert read.completed_cycle == read.accepted_cycle + 1
    assert env.checker.checked == 1
    assert env.checker.passed == 1
    assert env.model.peek(0x05) == (LEGAL_DATA, 0)

    summary = await env.finish(timeout_cycles=4, observe_cycles=1)
    assert summary["counts"]["outstanding"] == 0
    assert summary["counts"]["committed"] == 1
    assert summary["counts"]["completed"] == 1


async def test_legal_same_edge_write_and_read_observe_bypass_then_commit(gpa_mem__gpamem_env):
    gpamem_env = gpa_mem__gpamem_env
    env = gpamem_env
    write, read = await env.write_read(
        WriteRequest("bypass-w", 0x12, BYPASS_DATA, 1),
        _read("bypass-r", 0x12),
    )
    assert write.accepted_cycle == read.accepted_cycle
    assert write.status == STATUS_COMMITTED
    assert read.status == STATUS_COMPLETED
    # The T+1 response is the held write data served by the bypass path.
    assert read.observed == ReadObservation(BYPASS_DATA, 1)

    committed = await env.read(_read("bypass-r2", 0x12))
    assert committed.status == STATUS_COMPLETED
    assert committed.observed == ReadObservation(BYPASS_DATA, 1)
    assert committed.observed == committed.expected


async def test_legal_reset_cancels_commit_and_preserves_array(gpa_mem__gpamem_env):
    gpamem_env = gpa_mem__gpamem_env
    env = gpamem_env
    first = await env.write(WriteRequest("reset-w0", 0x21, RESET_OLD_DATA, 0))
    assert first.status == STATUS_COMMITTED

    held = await env.offer_write(
        WriteRequest("reset-w1", 0x22, RESET_NEW_DATA, 1)
    )
    assert held.status == STATUS_ACCEPTED
    outcome = await env.reset(cycles=2)
    assert outcome["reset_edges"] == 2
    assert held.status == STATUS_CANCELLED
    assert "reset" in held.note

    read = await env.read(_read("reset-r0", 0x21))
    assert read.status == STATUS_COMPLETED
    assert read.observed == ReadObservation(RESET_OLD_DATA, 0)
    assert read.observed == read.expected


async def test_legal_never_written_read_stays_open(gpa_mem__gpamem_env):
    gpamem_env = gpa_mem__gpamem_env
    env = gpamem_env
    read = await env.read(_read("open-r", 0x3F))
    # O-RESET-01: an undefined stored entry is observed, never invented.
    assert read.status == STATUS_OPEN
    assert read.expected is None
    assert read.observed is not None
    assert "O-RESET-01" in read.note
    assert env.checker.checked == 0


async def test_legal_snapshot_and_coverage_chain_is_single_consumer(gpa_mem__gpamem_env):
    gpamem_env = gpa_mem__gpamem_env
    env = gpamem_env
    write = await env.write(WriteRequest("snap-w", 0x08, LEGAL_DATA, 1))
    assert write.status == STATUS_COMMITTED
    read = await env.read(_read("snap-r", 0x08))
    assert read.status == STATUS_COMPLETED
    assert read.observed == ReadObservation(LEGAL_DATA, 1)

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    # One consumer drained every captured edge; no capture is left pending.
    assert summary["monitor_captures"] == summary["processed_cycle"] + 1
    assert summary["counts"]["outstanding"] == 0
    assert summary["checker"]["checked"] >= 1
    assert summary["coverage_groups"] == list(coverage_defs.FORMAL_GROUP_NAMES)


# ---------------------------------------------------------------------------
# single-error controls: each must fail at the named checkpoint
# ---------------------------------------------------------------------------
def test_error_wrong_field_is_rejected_at_comparison_checkpoint():
    checker = GPAMemChecker()
    request = _read("wrong-field-r", 0x00)
    with pytest.raises(
        ScoreboardMismatch, match="gpamem_read_response mismatch"
    ) as caught:
        checker.check_read(
            expected=ReadObservation(0x10, 1),
            observed=ReadObservation(0x11, 1),
            request=request,
        )
    error = caught.value
    assert error.context.request is request
    assert "expected:" in str(error)
    assert "actual:" in str(error)
    assert checker.failed == 1
    assert checker.passed == 0


async def test_error_wrong_model_value_is_rejected_at_read_response(gpa_mem__gpamem_env):
    gpamem_env = gpa_mem__gpamem_env
    env = gpamem_env
    write = await env.write(WriteRequest("wrong-model-w", 0x31, LEGAL_DATA, 0))
    assert write.status == STATUS_COMMITTED
    read = await env.offer_read(_read("wrong-model-r", 0x31))
    assert read.status == STATUS_ACCEPTED

    # Exactly one fault: the independent model is corrupted after the read was
    # accepted but before its T+1 response edge.  The real DUT remains legal.
    env.model.array[0x31 >> 4][0x31 & 0xF] = LEGAL_DATA ^ 0x1
    with pytest.raises(
        ScoreboardMismatch, match="gpamem_read_response mismatch"
    ) as caught:
        await env.idle(1)
    error = caught.value
    assert error.context.request.uid == "wrong-model-r"
    assert error.expected.gpaddr != error.actual.gpaddr
    assert env.ledger.failure_records() == []


def test_error_wrong_identity_cannot_be_reused():
    ledger = TransactionLedger()
    first = ledger.offer_write(WriteRequest("same-uid", 0x02, 0x1, 0), 0)
    assert first.status == STATUS_OFFERED
    with pytest.raises(ValueError, match="duplicate transaction uid"):
        ledger.offer_write(WriteRequest("same-uid", 0x03, 0x2, 0), 1)


async def test_error_accepted_not_completed_blocks_finish(gpa_mem__gpamem_env):
    gpamem_env = gpa_mem__gpamem_env
    env = gpamem_env
    read = await env.offer_read(_read("accepted-only-r", 0x0A))
    assert read.status == STATUS_ACCEPTED
    with pytest.raises(
        IncompleteTransactionError, match="accepted-only-r"
    ) as caught:
        await env.finish(timeout_cycles=0, observe_cycles=0)
    assert "unresolved transactions" in str(caught.value)
    assert env.ledger.counts()["outstanding"] == 1


async def test_error_lost_response_is_reported_not_invented(gpa_mem__gpamem_env):
    gpamem_env = gpa_mem__gpamem_env
    env = gpamem_env
    # Synchronize first so no capture is left pending from environment start.
    await env.idle(1)
    record = env.ledger.offer_read(
        _read("lost-r", 0x0B), env.monitor.capture_count
    )
    env.ledger.mark_accepted(record, env.monitor.capture_count)
    assert env.ledger.counts()["outstanding"] == 1
    with pytest.raises(IncompleteTransactionError, match="lost-r"):
        await env.finish(timeout_cycles=0, observe_cycles=0)


async def test_error_duplicate_response_is_rejected(gpa_mem__gpamem_env):
    gpamem_env = gpa_mem__gpamem_env
    env = gpamem_env
    first = env.ledger.offer_read(_read("dup-r1", 0x0C), 0)
    env.ledger.mark_accepted(first, 0)
    second = env.ledger.offer_read(_read("dup-r2", 0x0D), 0)
    env.ledger.mark_accepted(second, 0)
    with pytest.raises(
        EnvironmentProtocolError, match="more than one accepted read"
    ):
        await env.idle(1)


async def test_error_unexpected_acceptance_without_offer_is_rejected(gpa_mem__gpamem_env):
    gpamem_env = gpa_mem__gpamem_env
    env = gpamem_env
    handle = env.write_driver.send(WriteRequest("ghost-w", 0x01, 0x1234, 0))
    await handle
    with pytest.raises(
        EnvironmentProtocolError, match="without an offered write"
    ):
        await env.idle(1)


async def test_error_zero_acceptance_stays_unaccepted(gpa_mem__gpamem_env):
    gpamem_env = gpa_mem__gpamem_env
    env = gpamem_env
    await env.idle(1)
    record = env.ledger.offer_read(
        _read("never-accepted-r", 0x0E), env.monitor.capture_count
    )
    # Legal idle edges never turn an offered request into an accepted one.
    await env.idle(2)
    assert record.status == STATUS_OFFERED
    assert env.ledger.counts()["outstanding"] == 1
    with pytest.raises(IncompleteTransactionError, match="never-accepted-r"):
        await env.finish(timeout_cycles=0, observe_cycles=0)
