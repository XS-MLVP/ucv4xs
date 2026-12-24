#coding=utf8
"""Native line/branch/toggle coverage closure for GPAMem entry storage.

Stage 18 (line_coverage_analysis_and_improvement) adds this node after the
native coverage review found that the current signed run never wrote or read
every bank-internal entry of DataModule__16entry.  The uncovered physical
lines are the write arms for bank-internal entries 7, 11, 12 and 13
(DataModule__16entry.sv 121-123, 137-139, 141-143, 145-147); the uncovered
branches are the same four write arms; the toggle zeros are the 16 data
register pairs (data_0 .. data_15) and the addr_dec / waddr_dec decode wires.

Stimulus (real DUT, stable transaction API)
-------------------------------------------
Three full passes over all 64 logical addresses write every bank-internal entry
0..15 of every bank:

* pass 1: 56-bit all-ones payload, flag 1;
* pass 2: all-zero payload, flag 0;
* pass 3: all-ones payload, flag 1.

After each pass all 64 entries are read back with ftqOffset=1 and isRVC=0,
whose signed delta 2*offset - 2*(1-isRVC) is exactly 0, so the expected read
observation equals the stored payload and flag.

Independent expected
--------------------
A Python shadow array addr -> (value, flag) is built from the fixed pass
payload, never from a DUT response.  Each read must match the shadow value and
flag.  The alternating all-ones / all-zero / all-ones sequence drives every
data-register bit through both a 0->1 and a 1->0 transition regardless of its
time-0 value, so the toggle counts are a real stimulus effect rather than an
assumption about the initial register contents.

Completion
----------
Every offered write commits at T+1 and every read completes at T+1.  Bounded
finish asserts per-identity conservation (committed == writes,
completed == reads), no outstanding/failed identity and uid uniqueness.
This is functional coverage stimulus over the same real DUT; it does not add a
verification-specification scenario, does not close any open semantic item and
does not claim full DUT acceptance or a coverage pass.
"""

import pytest

from suites.backend.ctrl.testbenches.gpa_mem.env import STATUS_COMMITTED, STATUS_COMPLETED, ReadObservation

pytestmark = pytest.mark.coverage

MASK56 = (1 << 56) - 1

#: The three full write passes; order matters for register-bit toggling.
PASSES = (
    ("ones-a", MASK56, 1),
    ("zeros", 0, 0),
    ("ones-b", MASK56, 1),
)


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
    """Offer, accept and settle one normal write, expecting a T+1 commit."""

    record = await agent.issue_write(uid=uid, addr=addr, data=data, flag=flag)
    await agent.accept_write(record)
    await agent.write_completion(record)
    assert record.status == STATUS_COMMITTED
    assert record.completed_cycle == record.accepted_cycle + 1
    return record


async def _read_and_settle(agent, uid, ptr, offset, is_rvc):
    """Accept one read of a known entry and require a completed response."""

    record = await agent.issue_read(uid=uid, ptr=ptr, offset=offset, is_rvc=is_rvc)
    await agent.accept_read(record)
    await agent.read_response(record)
    assert record.status == STATUS_COMPLETED
    assert record.completed_cycle == record.accepted_cycle + 1
    return record


async def _finish_and_check(agent, *, writes, reads):
    """Bounded finish plus per-identity conservation."""

    report = await agent.finish(timeout_cycles=8, observe_cycles=1)
    assert report.outstanding == 0
    assert report.failure_uids == ()
    counts = report.counts
    assert counts["offered"] == 0
    assert counts["accepted"] == 0
    assert counts["failed"] == 0
    assert counts["open"] == 0
    assert counts["committed"] + counts["cancelled"] == writes
    assert counts["completed"] + counts["open"] + counts["failed"] == reads
    records = agent.records
    assert len(records) == writes + reads
    uids = [record.uid for record in records]
    assert len(set(uids)) == len(uids)
    return report


@pytest.mark.scenario("SC-WRITE-ACCEPT-BOUNDARY")
@pytest.mark.scenario("SC-WRITE-COMMIT-LEDGER")
@pytest.mark.scenario("SC-BANK-ENTRY-BOUNDARY")
async def test_full_entry_matrix_toggle_and_readback(gpa_mem__gpamem_agent):
    """Write every bank-internal entry, toggle every data bit, read it back.

    This is the deterministic native-coverage stimulus for the storage array.
    It reuses three already-declared write/bank scenarios only as the legal
    stimulus contract; it does not claim a new scenario and its expected values
    come solely from the independent shadow array and the specification offset
    arithmetic.
    """

    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent
    shadow = {}
    writes = 0
    reads = 0

    for pass_index, (tag, value, flag) in enumerate(PASSES):
        # Write all 64 addresses: 4 banks x 16 bank-internal entries.
        for addr in range(64):
            shadow[addr] = (value, flag)
            await _write_and_commit(
                agent,
                "cov-%s-w%02d" % (tag, addr),
                addr,
                value,
                flag,
            )
            writes += 1

        # Read every entry back; ftqOffset=1, isRVC=0 makes the delta zero.
        for addr in range(64):
            record = await _read_and_settle(
                agent,
                "cov-%s-r%02d" % (tag, addr),
                addr,
                1,
                0,
            )
            stored, stored_flag = shadow[addr]
            expected = _expected(stored, stored_flag, 1, 0)
            assert record.expected == expected
            assert record.observed == expected
            reads += 1

    # Every address was written and read in each of the three passes.
    assert writes == 64 * len(PASSES)
    assert reads == 64 * len(PASSES)
    assert len(shadow) == 64

    await _finish_and_check(agent, writes=writes, reads=reads)
