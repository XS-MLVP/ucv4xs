#coding=utf8
"""Targeted dynamic experiment for static candidate S-BYPASS-OFFSET.

Stage 16 (static_bug_validation) adds this single test file.  It does not
rerun the published full selection and does not replace the signed full run
``results/20261204T053430Z-dc13bc23``.  It only covers one exact node:

    tests/test_static_candidates.py::test_static_bypass_offset_nonzero_same_address

The experiment asks one bounded, falsifiable question that the existing
SC-BYPASS-HIT-SAME-ADDR sample cannot answer: when a same-cycle same-address
write bypasses the array and the accepted read also latches a non-zero
ftqOffset/isRVC offset, does the final io_exceptionReadData_gpaddr carry the
offset on top of the bypassed write data?

Legality: the same-edge write/read pair reuses the already-used
SC-BYPASS-HIT-SAME-ADDR stimulus shape (reset=0, entry previously written by a
committed write, wen=1 and valid=1 on the same rising edge, same full 6-bit
address).  Only the read's ftqOffset/isRVC fields change to the already-exercised
ftqOffset=1, isRVC=1 point of SC-OFFSET-FORMULA-MATRIX.  No reset edge, no
non-clock-synchronous pin change and no new driver path is introduced.

What is and is not asserted:
* control: the offset-0 hit must return exactly the same-cycle write data
  (confirmed SC-BYPASS-HIT-SAME-ADDR semantics);
* experiment: the T+1 output must reflect the same-cycle write source (its flag
  equals the same-cycle flag and gpaddr is neither the old stored value nor the
  old stored value plus the offset), and must be one of
  {same-cycle data + 2, same-cycle data}.  The test records which one;
* T+2: a normal offset-0 read of the same entry must return the committed
  same-cycle data.

The final output semantics of the non-zero-offset bypass is deliberately not
declared PASS or FAIL as a candidate verdict: P-BYPASS / the confirmed C-BYPASS
sample do not define an independent expected for that combination.  A green
node therefore only proves the bounded properties above.  See
docs/reviews/GPAMem-static-review.md, candidate S-BYPASS-OFFSET.
"""

from suites.backend.ctrl.testbenches.gpa_mem.env import STATUS_COMMITTED, STATUS_COMPLETED, ReadObservation

#: 56-bit gpaddr mask, matching the documented modulo-2**56 arithmetic.
MASK56 = (1 << 56) - 1

DATA_OLD = 0x0123456789ABCD
DATA_CONTROL = 0xA5A55A5A0F0F01
DATA_EXPERIMENT = 0x00112233445566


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


async def _write_and_commit(agent, uid, addr, data, flag):
    """Offer, accept and settle one normal write with a T+1 commit."""

    record = await agent.issue_write(uid=uid, addr=addr, data=data, flag=flag)
    await agent.accept_write(record)
    await agent.write_completion(record)
    assert record.status == STATUS_COMMITTED
    assert record.completed_cycle == record.accepted_cycle + 1
    return record


async def _read_and_settle(agent, uid, ptr, offset, is_rvc):
    """Accept one read of a known entry and require a completed response."""

    record = await agent.issue_read(
        uid=uid, ptr=ptr, offset=offset, is_rvc=is_rvc
    )
    await agent.accept_read(record)
    await agent.read_response(record)
    assert record.status == STATUS_COMPLETED
    assert record.completed_cycle == record.accepted_cycle + 1
    return record


async def test_static_bypass_offset_nonzero_same_address(gpa_mem__gpamem_agent):
    """S-BYPASS-OFFSET bounded experiment over the real GPAMem DUT.

    Precondition: entry W holds DATA_OLD/flag 0 from a committed write,
    reset=0.  At rising edge T0 the write side captures controlData/flag 1 into
    W while the read side accepts ftqPtr=W, ftqOffset=1, isRVC=0 (offset 0).
    T0+1 must return exactly controlData and the write must commit at T0+1.

    At rising edge T1 the write side captures experimentData/flag 0 into W
    while the read side accepts ftqPtr=W, ftqOffset=1, isRVC=1 (offset +2).
    T1+1 is the distinguishing observation: it must come from the same-cycle
    write source and must not be the old stored value with or without the
    offset; its gpaddr is recorded as one of experimentData+2 or
    experimentData.  A T+2 normal offset-0 read must return experimentData,
    proving the commit.

    Completion: one offset-0 control hit, one non-zero-offset hit, one T+2
    read-back; every accepted write/read settles exactly once and no extra
    response is produced.
    """

    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent
    w_addr = 0x1D  # bank 1, entry 13
    control_flag = 1
    experiment_flag = 0

    await _write_and_commit(
        agent, "static-offset-w-old", w_addr, DATA_OLD, 0
    )

    # Control: the original offset-0 hit must still return the write data.
    control_write, control_read = await agent.write_read(
        {
            "uid": "static-offset-w-control",
            "addr": w_addr,
            "data": DATA_CONTROL,
            "flag": control_flag,
        },
        {
            "uid": "static-offset-r-control",
            "ptr": w_addr,
            "offset": 1,
            "is_rvc": 0,
        },
    )
    t0 = control_read.accepted_cycle
    assert control_write.accepted_cycle == t0
    assert control_write.status == STATUS_COMMITTED
    assert control_write.completed_cycle == t0 + 1
    assert control_read.status == STATUS_COMPLETED
    assert control_read.completed_cycle == t0 + 1
    control_hit = _expected(DATA_CONTROL, control_flag, 1, 0)
    assert control_read.observed == control_hit

    # Experiment: same-address bypass with ftqOffset=1, isRVC=1 (offset +2).
    experiment_write, experiment_read = await agent.write_read(
        {
            "uid": "static-offset-w-experiment",
            "addr": w_addr,
            "data": DATA_EXPERIMENT,
            "flag": experiment_flag,
        },
        {
            "uid": "static-offset-r-experiment",
            "ptr": w_addr,
            "offset": 1,
            "is_rvc": 1,
        },
    )
    t1 = experiment_read.accepted_cycle
    assert experiment_write.accepted_cycle == t1
    assert experiment_write.status == STATUS_COMMITTED
    assert experiment_write.completed_cycle == t1 + 1
    assert experiment_read.completed_cycle == t1 + 1

    observed = experiment_read.observed
    assert observed is not None
    offset_applied = (DATA_EXPERIMENT + 2) & MASK56
    bank_source_only = DATA_EXPERIMENT & MASK56
    stale_with_offset = (DATA_CONTROL + 2) & MASK56

    # The flag comes from the same-cycle write source, not from the old entry.
    assert observed.flag == experiment_flag
    assert observed.flag != control_flag
    # The value must reflect the same-cycle write, never the stale entry.
    assert observed.gpaddr != DATA_CONTROL
    assert observed.gpaddr != stale_with_offset
    # Record exactly which candidate the DUT produced.
    assert observed.gpaddr in (offset_applied, bank_source_only)
    outcome = (
        "same_cycle_data_plus_offset_2"
        if observed.gpaddr == offset_applied
        else "same_cycle_data_only"
    )
    print(
        "S-BYPASS-OFFSET node=test_static_candidates.py::"
        "test_static_bypass_offset_nonzero_same_address"
        " run_addr=0x%02X t=%d observed_gpaddr=0x%014X observed_flag=%d"
        " candidate_offset_applied=0x%014X candidate_bank_source=0x%014X"
        " outcome=%s"
        % (
            w_addr,
            t1,
            observed.gpaddr,
            observed.flag,
            offset_applied,
            bank_source_only,
            outcome,
        )
    )

    # T+2 normal read-back with offset 0 proves the array commit.
    readback = await _read_and_settle(
        agent, "static-offset-r-readback", w_addr, 1, 0
    )
    assert readback.accepted_cycle >= t1 + 2
    assert readback.observed == _expected(
        DATA_EXPERIMENT, experiment_flag, 1, 0
    )

    report = await agent.finish(timeout_cycles=8, observe_cycles=1)
    assert report.outstanding == 0
    assert report.failure_uids == ()
    counts = report.counts
    assert counts["offered"] == 0
    assert counts["accepted"] == 0
    assert counts["committed"] + counts["cancelled"] == 3
    assert counts["completed"] + counts["open"] + counts["failed"] == 3
    assert counts["open"] == 0
    assert counts["failed"] == 0
