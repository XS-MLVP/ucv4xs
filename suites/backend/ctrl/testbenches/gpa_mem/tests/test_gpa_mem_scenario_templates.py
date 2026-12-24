#coding=utf8
"""Real implementations for the nine active scenarios of the batch phase.

Phase 12 implemented and associated 11 of the 20 active scenarios in
``tests/test_basic_api.py``.  Its signed run receipt
``results/20261204T052010Z-eedfdd67/cases.json`` lists exactly those 11 SC-*
tags across 10 passing tests:

    SC-WRITE-ACCEPT-BOUNDARY, SC-WRITE-COMMIT-LEDGER,
    SC-WRITE-ORDER-OVERWRITE, SC-READ-ACCEPT-PTR-BOUNDARY,
    SC-READ-SINGLE-BACKTOBACK, SC-OFFSET-FORMULA-MATRIX,
    SC-OFFSET-UNDERFLOW-WRAP, SC-BANK-ENTRY-BOUNDARY,
    SC-IDLE-LENGTHS, SC-RESET-CANCEL-UNCOMMITTED,
    SC-RESET-PRESERVE-COMMITTED

This module adds exactly one template entry for each of the remaining nine
active scenarios declared in ``docs/spec/verification/GPAMem.md`` section 9:

    SC-WRITE-NO-RESPONSE
    SC-BYPASS-HIT-SAME-ADDR
    SC-BYPASS-MISS-SAME-BANK
    SC-BYPASS-MISS-DIFF-BANK
    SC-BYPASS-RESET-SUPPRESS
    SC-BANK-PARALLEL-RW
    SC-IDLE-WRITE-HOLD
    SC-RESET-WEN-HOLD-COMMIT
    SC-RESET-WEN-REVOKE-NOCOMMIT

Each function carries its real ``SC-*`` identifier in a
``@pytest.mark.scenario`` marker and a docstring that states the legal
stimulus (precondition, event validity condition and timing), the independent
expected source (fixed payload, recorded write history, independent shadow
array or specification arithmetic, never read back from the actual output) and
the completion obligation (per-identity reconciliation, bounded finish, no
extra response).  Each body drives the real DUT through the transaction API,
compares an independent expectation and settles its ledger obligations, so a
collected scenario is real execution evidence rather than a template.

The deferred and out-of-domain identifiers (SC-OFFSET-ENCODING-DEFERRED,
SC-RESET-UNDEFINED-DEFERRED, SC-ENTRY-LIFECYCLE-DEFERRED,
SC-RESET-WEN-RELOAD-DEFERRED, SC-RESET-EDGE-RACE-OOD) deliberately have no
entry here.

Collection and self-check of this module are not themselves DUT functional
evidence.  Each test earns credit only by executing the real DUT stimulus,
comparing against the independent expectation and settling its completion
obligations in this run; a scenario label alone is not a PASS and not coverage
credit.
"""

import pytest

from suites.backend.ctrl.testbenches.gpa_mem.env import (
    STATUS_ACCEPTED,
    STATUS_CANCELLED,
    STATUS_COMMITTED,
    STATUS_COMPLETED,
    STATUS_OPEN,
    ReadObservation,
)


#: 56-bit gpaddr mask used by the independent arithmetic.
MASK56 = (1 << 56) - 1
DATA_ZERO = 0
DATA_ONE = MASK56
DATA_A = 0x0123456789ABCD
DATA_B = 0xA5A55A5A0F0F01
DATA_C = 0x00112233445566
DATA_D = 0x80000000000000


def _signed_offset(offset, is_rvc):
    """Independent 7-bit signed offset 2*ftqOffset - 2*(~isRVC)."""

    raw = 2 * offset - 2 * (1 - is_rvc)
    raw &= 0x7F
    if raw & 0x40:
        raw -= 0x80
    return raw


def _expected(stored, flag, offset, is_rvc):
    """Independent expected read observation for a known stored entry."""

    gpaddr = stored & MASK56 if flag else (stored + _signed_offset(offset, is_rvc)) & MASK56
    return ReadObservation(gpaddr, flag)


async def _finish_and_check(agent, *, writes, reads, open_reads=0):
    """Bounded finish plus per-identity conservation."""

    report = await agent.finish(timeout_cycles=8, observe_cycles=1)
    assert report.outstanding == 0
    assert report.failure_uids == ()
    counts = report.counts
    assert counts["offered"] == 0
    assert counts["accepted"] == 0
    assert counts["failed"] == 0
    assert counts["committed"] + counts["cancelled"] == writes
    assert counts["completed"] + counts["open"] + counts["failed"] == reads
    assert counts["open"] == open_reads
    records = agent.records
    assert len(records) == writes + reads
    uids = [record.uid for record in records]
    assert len(set(uids)) == len(uids)
    return report


async def _write_and_commit(agent, uid, addr, data, flag):
    """Offer, accept and settle one normal write, expecting a T+1 commit."""

    record = await agent.issue_write(uid=uid, addr=addr, data=data, flag=flag)
    await agent.accept_write(record)
    await agent.write_completion(record)
    assert record.status == STATUS_COMMITTED
    assert record.completed_cycle == record.accepted_cycle + 1
    return record


async def _read_and_observe(agent, uid, ptr, offset, is_rvc):
    """Accept one read and settle its first response edge, whatever its class."""

    record = await agent.issue_read(uid=uid, ptr=ptr, offset=offset, is_rvc=is_rvc)
    await agent.accept_read(record)
    await agent.read_response(record)
    assert record.completed_cycle == record.accepted_cycle + 1
    return record


async def _read_and_settle(agent, uid, ptr, offset, is_rvc):
    """Accept one read of a known entry and require a completed response."""

    record = await _read_and_observe(agent, uid, ptr, offset, is_rvc)
    assert record.status == STATUS_COMPLETED
    return record


# ---------------------------------------------------------------------------
# SC-WRITE-NO-RESPONSE - write side has no completion/error/busy/status
# response; a T+2 read-back is the only proof that the write took effect.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-WRITE-NO-RESPONSE")
async def test_write_has_no_response_channel(gpa_mem__gpamem_agent):
    """SC-WRITE-NO-RESPONSE template.

    Stimulus: after reset release with reset=0, the IFU write side drives one
    legal io_fromIFU_gpAddrMem_wen=1 with a fixed 6-bit waddr, 56-bit wdata and
    flag at rising edge T, then a second consecutive legal write on T+1.  The
    exception-read side keeps io_exceptionReadAddr_valid=0 across T, T+1, T+2
    and several further edges.  All 12 declared top-level pins are snapshotted
    at each of those edges; no read is issued until after T+2.  The write side
    has no ready, so the producer may not wait for an accept or completion
    signal.

    Independent expected: the 12-port list of the design contract (10 inputs,
    2 outputs) states that there is no write-completion, error, busy, status or
    any other new response channel; the expected absence of such a channel is
    taken from that static interface list, not inferred from observed silence.
    The only positive expectation is that a normal read from T+2 returns the
    fixed wdata payload, built from the write history / independent shadow
    array.  The write-completion semantics itself stays an explicit gap
    (OB-WDATA) with no independent expected value.

    Completion: one single write and one consecutive write are each read back
    once; the write-side response-channel check is performed once; the
    unobservable completion obligation is retained as the OB-WDATA gap and is
    never treated as PASS from port silence alone; finish is bounded and every
    offered/accepted write identity is reconciled with no extra response.
    """

    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent

    contract = agent.interface_contract()
    assert contract["input_count"] == 10
    assert contract["output_count"] == 2
    assert len(contract["pins"]) == 12
    assert set(contract["outputs"]) == {
        "io_exceptionReadData_gpaddr",
        "io_exceptionReadData_isForVSnonLeafPTE",
    }
    assert contract["write_completion_channel"] is None
    assert contract["write_completion_gap"] == "OB-WDATA"
    for name in contract["outputs"]:
        assert "ready" not in name
        assert "busy" not in name
        assert "done" not in name
        assert "status" not in name

    # Single write, then observe T/T+1/T+2 with the read side idle.
    single_addr = 0x0A
    single = await _write_and_commit(
        agent, "noresp-w-single", single_addr, DATA_A, 1
    )
    t0 = single.accepted_cycle
    await agent.idle(1)
    snapshots = tuple(agent.sample_at(t0 + delta) for delta in (0, 1, 2))
    assert [sample.cycle for sample in snapshots] == [t0, t0 + 1, t0 + 2]
    assert all(sample.reset == 0 for sample in snapshots)
    assert snapshots[0].wen == 1
    assert snapshots[1].wen == 0
    assert snapshots[2].wen == 0

    single_read = await _read_and_settle(
        agent, "noresp-r-single", single_addr, 1, 0
    )
    assert single_read.accepted_cycle >= t0 + 2
    single_expected = _expected(DATA_A, 1, 1, 0)
    assert single_read.expected == single_expected
    assert single_read.observed == single_expected

    # Consecutive pair accepted on adjacent rising edges.
    b_addr, c_addr = 0x0B, 0x0C
    wb = await agent.issue_write(uid="noresp-w-b", addr=b_addr, data=DATA_B, flag=0)
    await agent.accept_write(wb)
    wc = await agent.issue_write(uid="noresp-w-c", addr=c_addr, data=DATA_C, flag=1)
    await agent.accept_write(wc)
    assert wc.accepted_cycle == wb.accepted_cycle + 1
    await agent.write_completion(wc)
    assert wb.status == STATUS_COMMITTED
    assert wc.status == STATUS_COMMITTED

    for uid, addr, data, flag in (
        ("noresp-r-b", b_addr, DATA_B, 0),
        ("noresp-r-c", c_addr, DATA_C, 1),
    ):
        record = await _read_and_settle(agent, uid, addr, 1, 0)
        expected = _expected(data, flag, 1, 0)
        assert record.expected == expected
        assert record.observed == expected

    await _finish_and_check(agent, writes=3, reads=3)


# ---------------------------------------------------------------------------
# SC-BYPASS-HIT-SAME-ADDR - a same-edge write and read to the same full
# 6-bit address returns the held write data at T+1, then commits at T+2.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-BYPASS-HIT-SAME-ADDR")
async def test_bypass_hit_same_address(gpa_mem__gpamem_agent):
    """SC-BYPASS-HIT-SAME-ADDR template.

    Stimulus: precondition is that entry W already holds oldData/oldFlag from
    an earlier committed write, reset=0.  At rising edge T the IFU write side
    drives wen=1, waddr=W and fixed wdata=newData/newFlag while the
    exception-read side drives valid=1, ftqPtr=W, ftqOffset=1 and isRVC=0
    (offset 0) on the same edge.  Edge T accepts the write capture and the read
    latch together.  At T+1 the held commit enable is valid and the bank
    matches, so the low-4-bit address comparison is equal.  The T+1
    io_exceptionReadData_gpaddr / _isForVSnonLeafPTE are sampled, then one
    normal read of W is issued from T+2.

    Independent expected: the shadow array plus a same-address paired control.
    The T+1 bypass expectation is the fixed same-edge wdata/newFlag, not
    oldData and not anything read from the actual output.  The T+2 normal read
    expectation is the committed value from the write history.

    Completion: at least one same-address hit; the T+1 hit is compared exactly
    once; the T+2 normal read confirms the commit exactly once; hit and normal
    read are judged separately; finish is bounded, every accepted read has
    exactly one comparison and no extra response is produced.
    """

    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent
    w_addr = 0x12
    old_data, old_flag = DATA_A, 0
    new_data, new_flag = DATA_B, 1

    await _write_and_commit(agent, "byhit-w-old", w_addr, old_data, old_flag)

    write_record, read_record = await agent.write_read(
        {"uid": "byhit-w-new", "addr": w_addr, "data": new_data, "flag": new_flag},
        {"uid": "byhit-r-t1", "ptr": w_addr, "offset": 1, "is_rvc": 0},
    )
    t = read_record.accepted_cycle
    assert write_record.accepted_cycle == t
    assert write_record.status == STATUS_COMMITTED
    assert write_record.completed_cycle == t + 1
    assert read_record.status == STATUS_COMPLETED
    assert read_record.completed_cycle == t + 1

    hit = _expected(new_data, new_flag, 1, 0)
    old = _expected(old_data, old_flag, 1, 0)
    assert read_record.expected == hit
    assert read_record.observed == hit
    assert read_record.observed != old

    readback = await _read_and_settle(agent, "byhit-r-t2", w_addr, 1, 0)
    assert readback.accepted_cycle >= t + 2
    assert readback.expected == hit
    assert readback.observed == hit

    await _finish_and_check(agent, writes=2, reads=2)


# ---------------------------------------------------------------------------
# SC-BYPASS-MISS-SAME-BANK - same bank, different bank-internal entry is a
# miss, so T+1 must return the old stored value of the read entry.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-BYPASS-MISS-SAME-BANK")
async def test_bypass_miss_same_bank(gpa_mem__gpamem_agent):
    """SC-BYPASS-MISS-SAME-BANK template.

    Stimulus: precondition is that read entry R and write entry W share the
    same bank (same high 2 address bits) but differ in the low 4 bits, with R
    holding oldData/oldFlag, reset=0.  At rising edge T the IFU write side
    drives wen=1, waddr=W and fixed wdata=newData while the exception-read
    side drives valid=1, ftqPtr=R, ftqOffset=1 and isRVC=0 on the same edge.
    The T+1 read output is sampled, then W and R are each read back normally
    from T+2.

    Independent expected: the shadow array indexes entries by the low 4 bits as
    well as the bank.  The T+1 miss expectation is R's old stored value, never
    newData; the T+2 expectations are newData for W and oldData for R, all from
    the write history rather than from actual output.

    Completion: at least one same-bank/different-entry control; the T+1
    non-hit is compared once; W and R are each read back once and reconciled;
    finish is bounded and no extra response is produced.
    """

    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent
    w_addr = 0x12  # bank 1, entry 2
    r_addr = 0x13  # bank 1, entry 3
    assert (w_addr >> 4) == (r_addr >> 4)
    assert (w_addr & 0xF) != (r_addr & 0xF)
    old_data, old_flag = DATA_A, 0
    new_data, new_flag = DATA_C, 1

    await _write_and_commit(agent, "bymsb-w-old", r_addr, old_data, old_flag)

    write_record, read_record = await agent.write_read(
        {"uid": "bymsb-w-new", "addr": w_addr, "data": new_data, "flag": new_flag},
        {"uid": "bymsb-r-t1", "ptr": r_addr, "offset": 1, "is_rvc": 0},
    )
    t = read_record.accepted_cycle
    old = _expected(old_data, old_flag, 1, 0)
    new = _expected(new_data, new_flag, 1, 0)
    assert read_record.status == STATUS_COMPLETED
    assert read_record.expected == old
    assert read_record.observed == old
    assert read_record.observed != new

    w_read = await _read_and_settle(agent, "bymsb-r-w", w_addr, 1, 0)
    r_read = await _read_and_settle(agent, "bymsb-r-r", r_addr, 1, 0)
    assert w_read.accepted_cycle >= t + 2
    assert w_read.expected == new
    assert w_read.observed == new
    assert r_read.expected == old
    assert r_read.observed == old

    await _finish_and_check(agent, writes=2, reads=3)


# ---------------------------------------------------------------------------
# SC-BYPASS-MISS-DIFF-BANK - different banks with equal low 4 bits must still
# miss; a low-4-bit-only comparison would wrongly report a hit.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-BYPASS-MISS-DIFF-BANK")
async def test_bypass_miss_diff_bank(gpa_mem__gpamem_agent):
    """SC-BYPASS-MISS-DIFF-BANK template.

    Stimulus: precondition is that read entry R and write entry W lie in
    different banks (different high 2 address bits) while their low 4 bits are
    equal, with R holding oldData/oldFlag, reset=0.  At rising edge T the IFU
    write side drives wen=1, waddr=W and fixed wdata=newData while the
    exception-read side drives valid=1, ftqPtr=R, ftqOffset=1 and isRVC=0 on
    the same edge.  The T+1 read output is sampled, then W and R are read back
    normally from T+2.

    Independent expected: the shadow array is grouped by the high 2 bank bits.
    The T+1 expectation is R's old stored value even though the low 4 bits
    match; the T+2 expectations are newData for W and oldData for R.  A model
    that compares only the low 4 bits would predict newData at T+1 and must be
    rejected by this sample.

    Completion: at least one different-bank/equal-low-4-bit control; the T+1
    non-hit is compared once; W and R are each read back once; finish is
    bounded and no extra response is produced.
    """

    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent
    w_addr = 0x02  # bank 0, entry 2
    r_addr = 0x12  # bank 1, entry 2
    assert (w_addr >> 4) != (r_addr >> 4)
    assert (w_addr & 0xF) == (r_addr & 0xF)
    old_data, old_flag = DATA_A, 0
    new_data, new_flag = DATA_D, 1

    await _write_and_commit(agent, "bymdb-w-old", r_addr, old_data, old_flag)

    write_record, read_record = await agent.write_read(
        {"uid": "bymdb-w-new", "addr": w_addr, "data": new_data, "flag": new_flag},
        {"uid": "bymdb-r-t1", "ptr": r_addr, "offset": 1, "is_rvc": 0},
    )
    t = read_record.accepted_cycle
    old = _expected(old_data, old_flag, 1, 0)
    new = _expected(new_data, new_flag, 1, 0)
    assert read_record.status == STATUS_COMPLETED
    assert read_record.expected == old
    assert read_record.observed == old
    assert read_record.observed != new

    w_read = await _read_and_settle(agent, "bymdb-r-w", w_addr, 1, 0)
    r_read = await _read_and_settle(agent, "bymdb-r-r", r_addr, 1, 0)
    assert w_read.accepted_cycle >= t + 2
    assert w_read.expected == new
    assert w_read.observed == new
    assert r_read.expected == old
    assert r_read.observed == old

    await _finish_and_check(agent, writes=2, reads=3)


# ---------------------------------------------------------------------------
# SC-BYPASS-RESET-SUPPRESS - raising reset between capture and array write
# clears the commit enable, so the same-address bypass is suppressed.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-BYPASS-RESET-SUPPRESS")
async def test_bypass_reset_suppression(gpa_mem__gpamem_agent):
    """SC-BYPASS-RESET-SUPPRESS template.

    Stimulus: precondition is that entry E holds oldData/oldFlag, reset=0.  At
    rising edge T the IFU write side captures W=E and fixed newData with
    wen=1.  After the capture and before the array write edge T+1, reset is
    raised to 1 while the exception-read side drives valid=1, ftqPtr=E and
    offset 0; reset is held for at least one sampled edge so the write commit
    enable is asynchronously cleared, and wen is kept 0 before release.  The
    output is sampled at T+1 inside the reset window, then E is read back
    normally from T+2 after release.

    Independent expected: the shadow array keeps the pre-cancel state; the
    contract says reset only clears the write commit enable.  The T+1 expected
    value is therefore E's old stored value (bypass suppressed, newData must
    not appear), and the post-release read is still oldData.  This sample is
    recorded separately and does not count toward normal bypass hits.

    Completion: at least one suppression window; the T+1 old-value observation
    once; the post-release E read-back still oldData once; the sample is kept
    apart from the normal-hit judgment; finish is bounded and no extra response
    is produced.
    """

    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent
    e_addr = 0x24
    old_data, old_flag = DATA_A, 0
    new_data, new_flag = DATA_B, 1

    await _write_and_commit(agent, "byrst-w-old", e_addr, old_data, old_flag)

    write_record, read_record = await agent.write_read(
        {"uid": "byrst-w-new", "addr": e_addr, "data": new_data, "flag": new_flag},
        {"uid": "byrst-r-t1", "ptr": e_addr, "offset": 1, "is_rvc": 0},
        settle=False,
    )
    t = read_record.accepted_cycle
    assert write_record.status == STATUS_ACCEPTED
    assert read_record.status == STATUS_ACCEPTED

    # Raise reset between the capture edge T and the array-write edge T+1.
    agent.set_reset_level(1)
    await agent.read_response(read_record)
    assert read_record.status == STATUS_COMPLETED
    assert read_record.completed_cycle == t + 1
    suppressed = _expected(old_data, old_flag, 1, 0)
    assert read_record.expected == suppressed
    assert read_record.observed == suppressed
    assert read_record.observed != _expected(new_data, new_flag, 1, 0)
    assert write_record.status == STATUS_CANCELLED

    # Release reset, then read E back normally.
    agent.set_reset_level(0)
    after = await _read_and_settle(agent, "byrst-r-after", e_addr, 1, 0)
    assert after.accepted_cycle >= t + 2
    assert after.expected == suppressed
    assert after.observed == suppressed

    await _finish_and_check(agent, writes=2, reads=2)


# ---------------------------------------------------------------------------
# SC-BANK-PARALLEL-RW - a write to one bank and a read of a different bank on
# the same edge must not corrupt either bank, in both directions.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-BANK-PARALLEL-RW")
async def test_bank_parallel_read_write(gpa_mem__gpamem_agent):
    """SC-BANK-PARALLEL-RW template.

    Stimulus: precondition is that all four banks hold distinguishable data,
    reset=0.  Direction one accepts a write to bank A and a read of bank B
    (A != B) on the same rising edge T; the read output is sampled at T+1 and
    both entries are read back normally from T+2.  Direction two swaps the two
    banks' roles and repeats with a fixed distinguishable payload for each
    bank.

    Independent expected: the shadow array grouped per bank and bank-internal
    entry.  The T+1 expectation is the read bank's old stored value; the write
    bank's fixed new value appears only in its T+2 read-back; unselected banks
    keep their prior values.  Bank selection comes from the high 2 bits and the
    entry from the low 4 bits.

    Completion: read-A/write-B and read-B/write-A each at least once; after
    each parallel event both entries are read back once; one unselected-bank
    read-back is kept as hold control; finish is bounded and every accepted
    read/write identity is reconciled with no extra response.
    """

    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent
    a0, a1, a2, a3 = 0x00, 0x10, 0x20, 0x30
    seeds = (
        (a0, DATA_A, 0),
        (a1, DATA_B, 1),
        (a2, DATA_C, 0),
        (a3, DATA_D, 1),
    )
    for addr, data, flag in seeds:
        await _write_and_commit(agent, "bankw-seed-%d" % addr, addr, data, flag)

    n0 = 0x11111111111111
    n1 = 0x22222222222222

    write1, read1 = await agent.write_read(
        {"uid": "bankw-dir1-w", "addr": a0, "data": n0, "flag": 0},
        {"uid": "bankw-dir1-r", "ptr": a1, "offset": 1, "is_rvc": 0},
    )
    t1 = read1.accepted_cycle
    assert read1.status == STATUS_COMPLETED
    assert read1.expected == _expected(DATA_B, 1, 1, 0)
    assert read1.observed == _expected(DATA_B, 1, 1, 0)
    assert read1.observed != _expected(n0, 0, 1, 0)

    a0_after1 = await _read_and_settle(agent, "bankw-r-dir1-a0", a0, 1, 0)
    a1_after1 = await _read_and_settle(agent, "bankw-r-dir1-a1", a1, 1, 0)
    assert a0_after1.accepted_cycle >= t1 + 2
    assert a0_after1.expected == _expected(n0, 0, 1, 0)
    assert a0_after1.observed == _expected(n0, 0, 1, 0)
    assert a1_after1.expected == _expected(DATA_B, 1, 1, 0)
    assert a1_after1.observed == _expected(DATA_B, 1, 1, 0)

    write2, read2 = await agent.write_read(
        {"uid": "bankw-dir2-w", "addr": a1, "data": n1, "flag": 1},
        {"uid": "bankw-dir2-r", "ptr": a0, "offset": 1, "is_rvc": 0},
    )
    t2 = read2.accepted_cycle
    assert read2.status == STATUS_COMPLETED
    assert read2.expected == _expected(n0, 0, 1, 0)
    assert read2.observed == _expected(n0, 0, 1, 0)
    assert read2.observed != _expected(n1, 1, 1, 0)

    a1_after2 = await _read_and_settle(agent, "bankw-r-dir2-a1", a1, 1, 0)
    a0_after2 = await _read_and_settle(agent, "bankw-r-dir2-a0", a0, 1, 0)
    assert a1_after2.accepted_cycle >= t2 + 2
    assert a1_after2.expected == _expected(n1, 1, 1, 0)
    assert a1_after2.observed == _expected(n1, 1, 1, 0)
    assert a0_after2.expected == _expected(n0, 0, 1, 0)
    assert a0_after2.observed == _expected(n0, 0, 1, 0)

    hold2 = await _read_and_settle(agent, "bankw-hold-a2", a2, 1, 0)
    hold3 = await _read_and_settle(agent, "bankw-hold-a3", a3, 1, 0)
    assert hold2.expected == _expected(DATA_C, 0, 1, 0)
    assert hold2.observed == _expected(DATA_C, 0, 1, 0)
    assert hold3.expected == _expected(DATA_D, 1, 1, 0)
    assert hold3.observed == _expected(DATA_D, 1, 1, 0)

    await _finish_and_check(agent, writes=6, reads=8)


# ---------------------------------------------------------------------------
# SC-IDLE-WRITE-HOLD - a same-address write during valid=0 changes the held
# output, but that change is not a new read transaction.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-IDLE-WRITE-HOLD")
async def test_idle_write_changes_held_output(gpa_mem__gpamem_agent):
    """SC-IDLE-WRITE-HOLD template.

    Stimulus: precondition is that entry H holds oldData/oldFlag.  One valid
    read of H with offset 0 is accepted first so the read address context is
    held.  Then, on a valid=0 idle edge T, the IFU write side drives wen=1,
    waddr=H and fixed wdata=newData/newFlag.  The io_exceptionReadData outputs
    are snapshotted on the idle edge and on T+1/T+2 as the bypass and then the
    array update propagate.  A subsequent valid read of H is then accepted.

    Independent expected: the shadow array records the write.  Only accepted
    valid reads create expectations; the idle output change may flip to
    newData, but it is logged as an observation and never used as a PASS/FAIL
    criterion.  The following valid read returns per its own fixed one-edge
    latency from the write history.

    Completion: at least one same-address write during an idle edge; the output
    change is recorded once; the following first valid read is compared once;
    it is confirmed once that idle output was not admitted as a transaction;
    finish is bounded and no extra transaction is created.
    """

    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent
    h_addr = 0x2E
    old_data, old_flag = DATA_A, 0
    new_data, new_flag = DATA_C, 1

    await _write_and_commit(agent, "idlehold-w-old", h_addr, old_data, old_flag)
    first = await _read_and_settle(agent, "idlehold-r-first", h_addr, 1, 0)
    assert first.expected == _expected(old_data, old_flag, 1, 0)
    assert first.observed == _expected(old_data, old_flag, 1, 0)

    reads_before = tuple(
        record.uid for record in agent.records if record.kind == "read"
    )

    write = await agent.issue_write(
        uid="idlehold-w-new", addr=h_addr, data=new_data, flag=new_flag
    )
    await agent.accept_write(write)
    t = write.accepted_cycle
    await agent.idle(2)
    assert write.status == STATUS_COMMITTED
    assert write.completed_cycle == t + 1

    # Observation only: the idle output may flip to the new held value, but
    # that change is never a PASS/FAIL expectation and never a new read.
    idle_output = {
        "t": (agent.sample_at(t).read_gpaddr, agent.sample_at(t).read_flag),
        "t1": (
            agent.sample_at(t + 1).read_gpaddr,
            agent.sample_at(t + 1).read_flag,
        ),
        "t2": (
            agent.sample_at(t + 2).read_gpaddr,
            agent.sample_at(t + 2).read_flag,
        ),
    }
    assert sorted(idle_output) == ["t", "t1", "t2"]

    reads_after = tuple(
        record.uid for record in agent.records if record.kind == "read"
    )
    assert reads_after == reads_before

    final = await _read_and_settle(agent, "idlehold-r-final", h_addr, 1, 0)
    assert final.accepted_cycle >= t + 2
    assert final.expected == _expected(new_data, new_flag, 1, 0)
    assert final.observed == _expected(new_data, new_flag, 1, 0)

    await _finish_and_check(agent, writes=2, reads=2)


# ---------------------------------------------------------------------------
# SC-RESET-WEN-HOLD-COMMIT - wen held stable across the reset release edge
# commits the captured payload exactly once.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-RESET-WEN-HOLD-COMMIT")
async def test_reset_wen_hold_commits_once(gpa_mem__gpamem_agent):
    """SC-RESET-WEN-HOLD-COMMIT template.

    Stimulus: precondition is that entry E is unwritten.  During the reset
    window wen=1 has captured a fixed waddr=E and wdata=fixed.  The write side
    then keeps wen=1, waddr=E and wdata=fixed stable through the period before
    release and across the release rising edge; release is synchronized to the
    clock.  After release wen is driven back to 0, and E is read back normally
    from T+2.

    Independent expected: the contract says the first sampled edge after
    release re-loads the commit enable and commits the stable payload exactly
    once.  The expectation is the fixed payload from the write history; the
    payload must not change across release, otherwise an old and a current
    value could not be distinguished.  The shadow array records exactly one
    commit for E.

    Completion: one stable-wen release sample; the T+2 read of E equals the
    fixed payload once; exactly one commit is confirmed; finish is bounded and
    no extra response or duplicate commit is produced.
    """

    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent
    e_addr = 0x35
    fixed = DATA_D
    fixed_flag = 1

    result = await agent.hold_write_through_reset(
        uid="holdcommit-w",
        addr=e_addr,
        data=fixed,
        flag=fixed_flag,
        reset_edges=2,
        revoke=False,
    )
    assert len(result["reset_records"]) == 2
    assert len(result["cancelled"]) == 2
    assert len(result["committed"]) == 1
    committed = result["committed"][0]
    assert committed is result["release_record"]
    assert committed.status == STATUS_COMMITTED
    for record in result["reset_records"]:
        assert record.status == STATUS_CANCELLED

    back = await _read_and_settle(agent, "holdcommit-r", e_addr, 1, 0)
    expected = _expected(fixed, fixed_flag, 1, 0)
    assert back.expected == expected
    assert back.observed == expected
    assert back.observed != _expected(fixed ^ 1, fixed_flag, 1, 0)

    report = await _finish_and_check(agent, writes=3, reads=1)
    assert report.counts["committed"] == 1


# ---------------------------------------------------------------------------
# SC-RESET-WEN-REVOKE-NOCOMMIT - revoking wen before the release edge must not
# commit the payload captured earlier in the reset window.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-RESET-WEN-REVOKE-NOCOMMIT")
async def test_reset_wen_revoke_does_not_commit(gpa_mem__gpamem_agent):
    """SC-RESET-WEN-REVOKE-NOCOMMIT template.

    Stimulus: precondition is that entry E is unwritten.  During the reset
    window wen=1 has captured waddr=E and wdata=trial.  Before the release
    rising edge, io_fromIFU_gpAddrMem_wen is driven back to 0 while waddr and
    wdata may stay; release is synchronized to the clock.  E is read back
    normally from T+2.

    Independent expected: with wen=0 on the release edge the commit enable
    stays 0, so the captured trial is not committed.  The contract only
    re-loads the commit on a wen=1 release.  The shadow array records no write
    for E.  Because E was never written, its stored value is undefined under
    O-RESET-01: the read-back is an observation/control, not a confirmed data
    value.  The decisive check is that the fixed trial payload never appears
    and no commit is recorded.

    Completion: one revoked-wen release sample; the T+2 read shows no trial
    once; the sample is paired with the HOLD-COMMIT control; the undefined
    read-back stays OPEN rather than being claimed as PASS; finish is bounded
    and no extra response is produced.
    """

    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent
    e_addr = 0x36
    trial = DATA_A
    trial_flag = 0

    result = await agent.hold_write_through_reset(
        uid="revoke-w",
        addr=e_addr,
        data=trial,
        flag=trial_flag,
        reset_edges=2,
        revoke=True,
    )
    assert result["release_record"] is None
    assert result["committed"] == ()
    assert len(result["cancelled"]) == 2
    for record in result["reset_records"]:
        assert record.status == STATUS_CANCELLED

    observed = await _read_and_observe(agent, "revoke-r", e_addr, 1, 0)
    assert observed.status == STATUS_OPEN
    assert observed.expected is None
    assert observed.observed is not None
    assert "O-RESET-01" in observed.note
    assert observed.observed.gpaddr != trial

    report = await _finish_and_check(agent, writes=2, reads=1, open_reads=1)
    assert report.counts["committed"] == 0
    assert report.counts["cancelled"] == 2
