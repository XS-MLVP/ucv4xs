"""Environment facility self-checks (positive controls and single-error controls).

Injection layer for the negative controls:
* Snapshot-injection controls feed an immutable `CycleSnapshot` that differs
  from the independent oracle expectation in exactly one field/channel into the
  real `UnalignQueueChecker.process_snapshot` path.  They verify that the
  promised comparison point (control / head payload / forward slot / paddr
  low12 / legal-domain ledger) raises instead of being masked by a setup
  error.  They do not modify the DUT or the RTL and do not count as DUT
  functional coverage.
* Real-DUT controls use the normal `env` fixture and public transaction API for
  bounded zero-accept, accepted-but-not-completed, cancellation witness and
  stale-identity side effects.

All tests are marked `@pytest.mark.selftest` and `@pytest.mark.envcheck`; the
env fixture disables managed functional coverage for these nodes.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef

from env.checker import UnalignQueueChecker
from env.transactions import (
    CycleSnapshot,
    EnvTimeoutError,
    IllegalStimulusError,
    LaneSample,
    SqPtr,
    ZERO_SQ,
)


def _sq(code: int) -> SqPtr:
    code &= 0xFF
    return SqPtr((code >> 7) & 1, (code >> 6) & 1, code & 0x3F)


def _base_snapshot(
    *,
    seq: int,
    reset: int = 0,
    redirect_valid: int = 0,
    redirect_sq: SqPtr = ZERO_SQ,
    lane0: LaneSample = LaneSample(),
    lane1: LaneSample = LaneSample(),
    addr_ptr: SqPtr = ZERO_SQ,
    deq_ready: int = 0,
) -> CycleSnapshot:
    return CycleSnapshot(
        tick=seq * 2,
        reset=reset,
        redirect_valid=redirect_valid,
        redirect_sq=redirect_sq,
        lane0=lane0,
        lane1=lane1,
        addr_ready_ptr=addr_ptr,
        deq_ready=deq_ready,
        fromStaS1_0_ready=0,
        fromStaS1_1_ready=0,
        toDeqModule_valid=0,
        toDeqModule_paddr=0,
        toDeqModule_sq=ZERO_SQ,
        forwardValid_0=0,
        forwardValid_1=0,
        forwardEntries_0_paddr=0,
        forwardEntries_0_sq=ZERO_SQ,
        forwardEntries_1_paddr=0,
        forwardEntries_1_sq=ZERO_SQ,
        seq=seq,
    )


def _with_expected(model, snapshot: CycleSnapshot) -> CycleSnapshot:
    expected = model.expected_outputs(snapshot)
    return replace(
        snapshot,
        fromStaS1_0_ready=expected.fromStaS1_0_ready,
        fromStaS1_1_ready=expected.fromStaS1_1_ready,
        toDeqModule_valid=expected.toDeqModule_valid,
        toDeqModule_paddr=(
            expected.toDeqModule_paddr
            if expected.toDeqModule_paddr is not None
            else 0
        ),
        toDeqModule_sq=(
            expected.toDeqModule_sq
            if expected.toDeqModule_sq is not None
            else ZERO_SQ
        ),
        forwardValid_0=expected.forwardValid_0,
        forwardValid_1=expected.forwardValid_1,
        forwardEntries_0_paddr=(
            expected.forwardEntries_0_paddr
            if expected.forwardEntries_0_paddr is not None
            else 0
        ),
        forwardEntries_0_sq=(
            expected.forwardEntries_0_sq
            if expected.forwardEntries_0_sq is not None
            else ZERO_SQ
        ),
        forwardEntries_1_paddr=(
            expected.forwardEntries_1_paddr
            if expected.forwardEntries_1_paddr is not None
            else 0
        ),
        forwardEntries_1_sq=(
            expected.forwardEntries_1_sq
            if expected.forwardEntries_1_sq is not None
            else ZERO_SQ
        ),
    )


def _accept_snapshot(
    checker: UnalignQueueChecker,
    *,
    seq: int,
    uid: int,
    lane: int,
    sq: SqPtr,
    paddr: int,
    addr_ptr: SqPtr,
    deq_ready: int = 0,
) -> CycleSnapshot:
    lane_drive = LaneSample(1, sq, paddr, uid)
    snapshot = _base_snapshot(
        seq=seq,
        lane0=lane_drive if lane == 0 else LaneSample(),
        lane1=lane_drive if lane == 1 else LaneSample(),
        addr_ptr=addr_ptr,
        deq_ready=deq_ready,
    )
    snapshot = _with_expected(checker.model, snapshot)
    checker.process_snapshot(snapshot)
    return snapshot


def _idle_snapshot(
    checker: UnalignQueueChecker,
    *,
    seq: int,
    deq_ready: int = 0,
    addr_ptr: SqPtr = ZERO_SQ,
) -> CycleSnapshot:
    snapshot = _base_snapshot(
        seq=seq, addr_ptr=addr_ptr, deq_ready=deq_ready
    )
    return _with_expected(checker.model, snapshot)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_checker_positive_snapshot_path():
    """Legal control: accept -> head consume through the checker path."""
    checker = UnalignQueueChecker()
    checker.process_snapshot(_idle_snapshot(checker, seq=1))
    _accept_snapshot(
        checker,
        seq=2,
        uid=1,
        lane=0,
        sq=_sq(5),
        paddr=0x12345ABC,
        addr_ptr=_sq(5),
        deq_ready=0,
    )
    assert checker.model.active_uids == (1,)
    consume_snapshot = _idle_snapshot(checker, seq=3, deq_ready=1)
    assert consume_snapshot.toDeqModule_valid == 1
    assert consume_snapshot.toDeqModule_paddr == 0x12345000
    assert consume_snapshot.toDeqModule_sq == _sq(5)
    checker.process_snapshot(consume_snapshot)
    assert checker.model.consumed_count == 1
    assert checker.model.all_settled()
    assert len(checker.consume_queue) == 1
    assert checker.consume_queue[0].uid == 1


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_checker_rejects_wrong_field_identity_and_low12():
    """Single-error controls: wrong head field, wrong SQ identity, offset leak."""
    checker = UnalignQueueChecker()
    _accept_snapshot(
        checker,
        seq=1,
        uid=1,
        lane=0,
        sq=_sq(5),
        paddr=0x12345ABC,
        addr_ptr=_sq(5),
        deq_ready=0,
    )
    good = _idle_snapshot(checker, seq=2, deq_ready=1)

    wrong_paddr = replace(good, toDeqModule_paddr=good.toDeqModule_paddr ^ (1 << 20))
    with pytest.raises(AssertionError) as error:
        checker.process_snapshot(wrong_paddr)
    message = str(error.value)
    assert "unalignqueue_head" in message and "paddr" in message
    assert checker.model.active_uids == (1,)  # failed compare does not mutate ledger

    wrong_sq = replace(
        good,
        toDeqModule_sq=SqPtr(
            good.toDeqModule_sq.first_flag ^ 1,
            good.toDeqModule_sq.second_flag,
            good.toDeqModule_sq.value,
        ),
    )
    with pytest.raises(AssertionError) as error:
        checker.process_snapshot(wrong_sq)
    message = str(error.value)
    assert "unalignqueue_head" in message and "sq" in message
    assert checker.model.active_uids == (1,)

    leaked_offset = replace(
        good, toDeqModule_paddr=good.toDeqModule_paddr | 0x2A5
    )
    with pytest.raises(AssertionError) as error:
        checker.process_snapshot(leaked_offset)
    message = str(error.value)
    assert "unalignqueue_paddr_low12" in message
    assert checker.model.active_uids == (1,)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_checker_rejects_dropped_duplicate_zero_accept_and_missing_forward_channel():
    # Dropped response: expected head valid but actual head valid is 0.
    checker = UnalignQueueChecker()
    _accept_snapshot(
        checker, seq=1, uid=1, lane=0, sq=_sq(5), paddr=0x1000, addr_ptr=_sq(5)
    )
    good_head = _idle_snapshot(checker, seq=2, deq_ready=1)
    dropped = replace(good_head, toDeqModule_valid=0)
    with pytest.raises(AssertionError) as error:
        checker.process_snapshot(dropped)
    message = str(error.value)
    assert "toDeqModule_valid" in message and "expected 1" in message

    # Duplicate/late response after the model consumed the only entry.
    checker.process_snapshot(good_head)
    assert checker.model.consumed_count == 1
    empty = _idle_snapshot(checker, seq=3, deq_ready=1)
    assert empty.toDeqModule_valid == 0
    duplicate = replace(
        empty,
        toDeqModule_valid=1,
        toDeqModule_paddr=good_head.toDeqModule_paddr,
        toDeqModule_sq=good_head.toDeqModule_sq,
    )
    with pytest.raises(AssertionError) as error:
        checker.process_snapshot(duplicate)
    message = str(error.value)
    assert "toDeqModule_valid" in message and "actual 1" in message

    # Zero acceptance: expected ready=1 for full matching request, actual 0.
    zero_checker = UnalignQueueChecker()
    matching_request = _base_snapshot(
        seq=1,
        lane0=LaneSample(1, _sq(7), 0x2000, 20),
        addr_ptr=_sq(7),
    )
    matching_request = _with_expected(
        zero_checker.model, matching_request
    )
    assert matching_request.fromStaS1_0_ready == 1
    zero_accept = replace(matching_request, fromStaS1_0_ready=0)
    with pytest.raises(AssertionError) as error:
        zero_checker.process_snapshot(zero_accept)
    message = str(error.value)
    assert "fromStaS1_0_ready" in message

    # Same-cycle missing channel: slot1 forwardValid / payload dropped while
    # head and slot0 are correct.
    two_checker = UnalignQueueChecker()
    _accept_snapshot(
        two_checker, seq=1, uid=1, lane=0, sq=_sq(10), paddr=0x11000, addr_ptr=_sq(10)
    )
    _accept_snapshot(
        two_checker, seq=2, uid=2, lane=1, sq=_sq(11), paddr=0x22000, addr_ptr=_sq(11)
    )
    both = _idle_snapshot(two_checker, seq=3, deq_ready=0, addr_ptr=_sq(11))
    assert both.forwardValid_0 == 1 and both.forwardValid_1 == 1
    missing_valid = replace(both, forwardValid_1=0)
    with pytest.raises(AssertionError) as error:
        two_checker.process_snapshot(missing_valid)
    message = str(error.value)
    assert "forwardValid_1" in message
    wrong_forward_payload = replace(
        both,
        forwardEntries_1_sq=SqPtr(0, 0, 12),
        forwardEntries_1_paddr=0x23000,
    )
    with pytest.raises(AssertionError) as error:
        two_checker.process_snapshot(wrong_forward_payload)
    message = str(error.value)
    assert "unalignqueue_forward1" in message


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_checker_rejects_cancel_side_effect_and_domain_violation():
    checker = UnalignQueueChecker()
    _accept_snapshot(
        checker, seq=1, uid=1, lane=0, sq=_sq(30), paddr=0x11000, addr_ptr=_sq(30)
    )
    _accept_snapshot(
        checker, seq=2, uid=2, lane=1, sq=_sq(31), paddr=0x22000, addr_ptr=_sq(31)
    )
    redirect_snapshot = _base_snapshot(
        seq=3,
        redirect_valid=1,
        redirect_sq=_sq(31),
        addr_ptr=_sq(31),
        deq_ready=0,
    )
    redirect_snapshot = _with_expected(checker.model, redirect_snapshot)
    events = checker.process_snapshot(redirect_snapshot)
    assert tuple(item.uid for item in events.cancelled) == (2,)
    assert events.consumed == ()
    assert checker.model.consumed_count == 0
    assert checker.model.cancelled_count == 1
    assert checker.model.active_uids == (1,)
    assert checker.model.pending_witness_uids() == (2,)

    # Stale identity side effect: after cancel the slot must be invalid; a
    # snapshot re-publishing the old UID would be a prohibited side effect.
    after_cancel = _idle_snapshot(checker, seq=4, deq_ready=0, addr_ptr=_sq(31))
    assert after_cancel.forwardValid_0 == 1 and after_cancel.forwardValid_1 == 0
    stale_publish = replace(
        after_cancel,
        forwardValid_1=1,
        forwardEntries_1_paddr=0x22000,
        forwardEntries_1_sq=_sq(31),
    )
    with pytest.raises(AssertionError) as error:
        checker.process_snapshot(stale_publish)
    message = str(error.value)
    assert "forwardValid_1" in message

    # Committed-head cancellation / same-cycle consumed-head cancellation is
    # outside the legal input domain and must be rejected by the ledger.
    domain_checker = UnalignQueueChecker()
    _accept_snapshot(
        domain_checker,
        seq=1,
        uid=5,
        lane=0,
        sq=_sq(40),
        paddr=0x33000,
        addr_ptr=_sq(40),
    )
    bad_redirect = _base_snapshot(
        seq=2,
        redirect_valid=1,
        redirect_sq=_sq(40),
        addr_ptr=_sq(40),
        deq_ready=1,
    )
    bad_redirect = _with_expected(domain_checker.model, bad_redirect)
    with pytest.raises(IllegalStimulusError) as error:
        domain_checker.process_snapshot(bad_redirect)
    assert "committed head" in str(error.value)

    # Positive control: with an explicitly empty committed prefix both
    # speculative entries are legal to cancel (cancel_count=2).
    uncommitted_checker = UnalignQueueChecker()
    _accept_snapshot(
        uncommitted_checker, seq=1, uid=10, lane=0,
        sq=_sq(40), paddr=0x33000, addr_ptr=_sq(40),
    )
    _accept_snapshot(
        uncommitted_checker, seq=2, uid=11, lane=1,
        sq=_sq(41), paddr=0x44000, addr_ptr=_sq(41),
    )
    cancel_both = _base_snapshot(
        seq=3,
        redirect_valid=1,
        redirect_sq=_sq(40),
        addr_ptr=_sq(40),
        deq_ready=0,
    )
    cancel_both = replace(cancel_both, committed_prefix=0)
    cancel_both = _with_expected(uncommitted_checker.model, cancel_both)
    events = uncommitted_checker.process_snapshot(cancel_both)
    assert tuple(item.uid for item in events.cancelled) == (10, 11)
    assert events.consumed == ()
    assert uncommitted_checker.model.active_uids == ()
    assert uncommitted_checker.model.cancelled_count == 2
    assert set(uncommitted_checker.model.pending_witness_uids()) == {10, 11}


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_real_env_positive_backpressure_and_bounded_errors(env):
    """Real DUT legal path plus zero-accept / not-completed negative controls."""
    await env.reset()
    await env.set_deq_ready(False)
    await env.set_addr_ready_ptr(_sq(1))
    await env.offer(
        uid=1, lane=0, sq=_sq(1), paddr=0x12345ABC
    )
    await env.set_addr_ready_ptr(_sq(2))
    await env.offer(
        uid=2, lane=1, sq=_sq(2), paddr=0xABCDEFFF
    )
    # Backpressure hold for multiple cycles: checker compares stability per cycle.
    await env.step(3)
    await env.set_deq_ready(True)
    first = await env.wait_consume(timeout_cycles=10)
    second = await env.wait_consume(timeout_cycles=10)
    assert first.uid == 1 and first.sq == _sq(1)
    assert first.paddr == 0x12345000  # low 12 input offset dropped
    assert second.uid == 2 and second.sq == _sq(2)
    assert second.paddr == 0xABCDE000

    # Zero-accept control: mismatched matching-form request never accepted;
    # offer must fail at its bounded timeout instead of hanging/passing.
    await env.set_addr_ready_ptr(_sq(9))
    with pytest.raises(EnvTimeoutError) as error:
        await env.offer(
            uid=90, lane=0, sq=_sq(8), paddr=0x1000, timeout_cycles=3
        )
    assert "timeout" in str(error.value).lower()
    record = next(item for item in env.offer_records() if item.uid == 90)
    assert record.accepted_cycle is None
    assert record.status == "offered"

    # Accepted-but-not-completed control: finish must fail and keep the UID
    # outstanding; it must not reset or fabricate a consuming response.
    await env.set_deq_ready(False)
    await env.set_addr_ready_ptr(_sq(9))
    await env.offer(uid=100, lane=0, sq=_sq(9), paddr=0x9000)
    with pytest.raises(AssertionError) as error:
        await env.finish(timeout_cycles=4, observe_cycles=0)
    message = str(error.value)
    assert "finish did not settle" in message
    assert "100" in message
    assert env.model.active_uids == (100,)
    await env.set_deq_ready(True)
    third = await env.wait_consume(timeout_cycles=10)
    assert third.uid == 100
    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary.accepted == 3 and summary.consumed == 3


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_real_env_cancel_witness_and_reuse(env):
    """Real DUT cancel side-effect control and slot-reuse witness obligation."""
    await env.reset()
    await env.set_deq_ready(False)
    await env.set_addr_ready_ptr(_sq(30))
    await env.offer(uid=1, lane=0, sq=_sq(30), paddr=0x11000)
    await env.set_addr_ready_ptr(_sq(31))
    await env.offer(uid=2, lane=1, sq=_sq(31), paddr=0x22000)
    outcome = await env.redirect(_sq(31))
    assert outcome.cancel_uids == (2,)
    assert outcome.consumed_uids == ()
    assert outcome.cancel_count == 1
    assert env.model.consumed_count == 0
    assert env.model.cancelled_count == 1
    assert env.model.pending_witness_uids() == (2,)

    # Cancelled UID is not complete until same-slot new UID is consumed;
    # finish must expose the outstanding witness instead of clearing it.
    with pytest.raises(AssertionError) as error:
        await env.finish(timeout_cycles=3, observe_cycles=0)
    message = str(error.value)
    assert "pending_cancel" in message and "2" in message

    # Reuse the rolled-back slot with a new UID and consume both survivors.
    await env.set_addr_ready_ptr(_sq(32))
    await env.set_deq_ready(True)
    await env.offer(uid=3, lane=0, sq=_sq(32), paddr=0x22000)
    first = await env.wait_consume(timeout_cycles=10)
    second = await env.wait_consume(timeout_cycles=10)
    assert [first.uid, second.uid] == [1, 3]
    assert second.sq == _sq(32)
    assert second.paddr == 0x22000
    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary.cancelled == 1 and summary.consumed == 2
    assert summary.pending_cancel_uids == ()
    record2 = next(item for item in env.offer_records() if item.uid == 2)
    assert record2.status == "cancelled"
    assert record2.cancel_witnessed is True


_AUX_SELFTEST_GROUP = CoverGroupDef(
    "env_selftest_aux",
    (
        CoverPointDef(
            "marker",
            {"hit": Bin.values(1)},
            description="SELFTEST",
        ),
    ),
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_auxiliary_coverage_group_capture_disabled():
    """Auxiliary group uses capture=False and still permits local report()."""
    group = _AUX_SELFTEST_GROUP.instantiate(
        "env_selftest_aux", capture=False
    )
    group.sample({"marker": 1})
    report = group.report()
    assert report["samples"] == 1
    assert report["points"][0]["counts"]["hit"] == 1
    assert report["covered"] is True
