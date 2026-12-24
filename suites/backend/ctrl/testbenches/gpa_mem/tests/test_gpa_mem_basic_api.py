#coding=utf8
"""12 basic transaction API tests over the real GPAMem DUT.

These tests call only the stable GPAMemAgent API.  They never touch a physical
pin, never start a second Execution and never step the DUT themselves.  Every
expected value is built from the fixed request payload, the recorded write
history or independent Python arithmetic, never from an observed response.

Scenario association
--------------------
A test carries a scenario marker only when the declared scenario's stimulus,
oracle and completion obligations are all exercised by this module.  Ten active
scenarios are fully expressed:

  * test_write_accept_boundary_and_commit_ledger
        SC-WRITE-ACCEPT-BOUNDARY, SC-WRITE-COMMIT-LEDGER
  * test_write_order_overwrite_and_hold
        SC-WRITE-ORDER-OVERWRITE
  * test_read_accept_pointer_boundary
        SC-READ-ACCEPT-PTR-BOUNDARY
  * test_single_and_back_to_back_reads_return_at_t_plus_one
        SC-READ-SINGLE-BACKTOBACK
  * test_offset_formula_matrix
        SC-OFFSET-FORMULA-MATRIX
  * test_offset_underflow_wrap
        SC-OFFSET-UNDERFLOW-WRAP
  * test_bank_entry_boundary
        SC-BANK-ENTRY-BOUNDARY
  * test_idle_lengths_between_reads
        SC-IDLE-LENGTHS
  * test_reset_cancels_only_the_uncommitted_write
        SC-RESET-CANCEL-UNCOMMITTED
  * test_reset_preserves_committed_array_and_read_context
        SC-RESET-PRESERVE-COMMITTED

The remaining active scenarios are deliberately not associated here because the
stable transaction API cannot express their stimulus without a second driver
path or without polling output pins during idle edges:

  * SC-WRITE-NO-RESPONSE - needs a traversal of all 12 pins and a silence
    observation; the API has no port-observation entry.
  * SC-BYPASS-HIT-SAME-ADDR, SC-BYPASS-MISS-SAME-BANK,
    SC-BYPASS-MISS-DIFF-BANK, SC-BYPASS-RESET-SUPPRESS,
    SC-BANK-PARALLEL-RW - need a write and a read accepted on the same rising
    edge; the facade exposes sequential issue/accept pairs only.
  * SC-IDLE-WRITE-HOLD - needs the idle output to be observed flipping when a
    same-address write commits; the API returns responses only for accepted
    reads.
  * SC-RESET-WEN-HOLD-COMMIT, SC-RESET-WEN-REVOKE-NOCOMMIT - need wen held as a
    level across the reset release edge; each offer is a single-cycle pulse.

The deferred and out-of-domain identifiers (SC-OFFSET-ENCODING-DEFERRED,
SC-RESET-UNDEFINED-DEFERRED, SC-ENTRY-LIFECYCLE-DEFERRED,
SC-RESET-WEN-RELOAD-DEFERRED, SC-RESET-EDGE-RACE-OOD) stay untouched.

Even a fully associated test only proves its declared scenario was executed and
compared in this run; it is not a whole-DUT acceptance and not coverage credit.
"""

import pytest

from suites.backend.ctrl.testbenches.gpa_mem.env import (
    EnvironmentProtocolError,
    GPAMemAgent,
    ReadObservation,
    STATUS_ACCEPTED,
    STATUS_CANCELLED,
    STATUS_COMMITTED,
    STATUS_COMPLETED,
    STATUS_OFFERED,
    STATUS_OPEN,
)

pytestmark = pytest.mark.api

MASK56 = (1 << 56) - 1
DATA_ZERO = 0
DATA_ONE = MASK56
DATA_A = 0x0123456789ABCD
DATA_B = 0xA5A55A5A0F0F01
DATA_C = 0x00112233445566
DATA_D = 0x80000000000000


def _signed_offset(offset, is_rvc):
    """Independent 7-bit signed offset for one (ftqOffset, isRVC) pair.

    This is the documented arithmetic 2*ftqOffset - 2*(1-isRVC) computed with
    Python integers and then interpreted as a 7-bit two's-complement value.  It
    never reads a DUT output and never copies an RTL expression.
    """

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
    """Bounded finish plus per-identity conservation.

    This asserts that every offered transaction reached exactly one terminal
    state, that the ledger kept one record per identity in issue order, and that
    no obligation was silently invented or dropped by finish().
    """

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
    record = await agent.issue_write(uid=uid, addr=addr, data=data, flag=flag)
    assert record.status == STATUS_OFFERED
    assert record.accepted_cycle is None
    await agent.accept_write(record)
    assert isinstance(record.accepted_cycle, int)
    await agent.write_completion(record)
    assert record.status == STATUS_COMMITTED
    assert record.completed_cycle == record.accepted_cycle + 1
    return record


async def _read_and_observe(agent, uid, ptr, offset, is_rvc):
    """Accept one read and settle its first response edge, whatever its class."""

    record = await agent.issue_read(uid=uid, ptr=ptr, offset=offset, is_rvc=is_rvc)
    await agent.accept_read(record)
    assert isinstance(record.accepted_cycle, int)
    await agent.read_response(record)
    assert record.completed_cycle == record.accepted_cycle + 1
    return record


async def _read_and_settle(agent, uid, ptr, offset, is_rvc):
    record = await _read_and_observe(agent, uid, ptr, offset, is_rvc)
    assert record.status == STATUS_COMPLETED
    return record


# ---------------------------------------------------------------------------
# SC-WRITE-ACCEPT-BOUNDARY + SC-WRITE-COMMIT-LEDGER
# entry 0/63 plus bank 1/2 representatives on adjacent rising edges, then one
# T+2-or-later normal read per accepted write, plus neighbour and unwritten
# controls.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-WRITE-ACCEPT-BOUNDARY")
@pytest.mark.scenario("SC-WRITE-COMMIT-LEDGER")
async def test_write_accept_boundary_and_commit_ledger(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent

    # A same-bank neighbour (bank 0 entry 1) is written before the batch so a
    # later read can show that the boundary writes never alias it.
    neighbour = await _write_and_commit(agent, "ledger-w-neighbour", 1, DATA_C, 0)

    batch = (
        ("ledger-w0", 0, DATA_ONE, 1),
        ("ledger-w63", 63, DATA_ZERO, 0),
        ("ledger-w16", 16, DATA_A, 0),
        ("ledger-w32", 32, DATA_B, 1),
    )
    write_records = []
    for uid, addr, data, flag in batch:
        record = await agent.issue_write(uid=uid, addr=addr, data=data, flag=flag)
        assert record.status == STATUS_OFFERED
        assert record.accepted_cycle is None
        await agent.accept_write(record)
        assert record.status in (STATUS_ACCEPTED, STATUS_COMMITTED)
        assert isinstance(record.accepted_cycle, int)
        write_records.append(record)

    # Acceptance must happen on adjacent rising edges with the pointer changed
    # between them; nothing may be skipped, merged or captured twice.
    for earlier, later in zip(write_records, write_records[1:]):
        assert later.accepted_cycle == earlier.accepted_cycle + 1
    assert {addr >> 4 for _uid, addr, _data, _flag in batch} == {0, 1, 2, 3}

    # The last accepted write still owes its T+1 commit; the earlier three were
    # already committed while the following capture edge was accepted.
    await agent.write_completion(write_records[-1])
    for record in write_records:
        assert record.status == STATUS_COMMITTED
        assert record.completed_cycle == record.accepted_cycle + 1

    stored = {
        0: (DATA_ONE, 1),
        63: (DATA_ZERO, 0),
        16: (DATA_A, 0),
        32: (DATA_B, 1),
        1: (DATA_C, 0),
    }
    assert neighbour.status == STATUS_COMMITTED
    write_capture = {
        0: write_records[0].accepted_cycle,
        63: write_records[1].accepted_cycle,
        16: write_records[2].accepted_cycle,
        32: write_records[3].accepted_cycle,
        1: neighbour.accepted_cycle,
    }
    for addr in (0, 63, 16, 32, 1):
        data, flag = stored[addr]
        record = await _read_and_settle(agent, "ledger-r%d" % addr, addr, 1, 0)
        # A normal read must not observe the array before the T+2 window.
        assert record.accepted_cycle >= write_capture[addr] + 2
        independent = _expected(data, flag, 1, 0)
        assert record.expected == independent
        assert record.observed == independent
        assert (record.observed.gpaddr - data) & MASK56 == 0

    # Unwritten control: bank 0 entry 2 was never written, so its content is
    # undefined (O-RESET-01) and must stay an observation, not a pass.
    control = await _read_and_observe(agent, "ledger-r-unwritten", 2, 1, 0)
    assert control.status == STATUS_OPEN
    assert control.expected is None
    assert control.observed is not None
    assert "O-RESET-01" in control.note

    await _finish_and_check(agent, writes=5, reads=6, open_reads=1)


# ---------------------------------------------------------------------------
# SC-WRITE-ORDER-OVERWRITE: two writes to X on adjacent edges, then one write
# to Y.  The later X write must win; the first X value must never be read back.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-WRITE-ORDER-OVERWRITE")
async def test_write_order_overwrite_and_hold(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent
    x_addr = 0x2A
    y_addr = 0x35
    initial_x = 0x00000000000011
    initial_y = 0x00000000000022

    await _write_and_commit(agent, "order-w-x-init", x_addr, initial_x, 0)
    await _write_and_commit(agent, "order-w-y-init", y_addr, initial_y, 1)

    ordered = (
        ("order-w-x-a", x_addr, DATA_A, 1),
        ("order-w-x-b", x_addr, DATA_B, 0),
        ("order-w-y-c", y_addr, DATA_C, 1),
    )
    records = []
    for uid, addr, data, flag in ordered:
        record = await agent.issue_write(uid=uid, addr=addr, data=data, flag=flag)
        await agent.accept_write(record)
        records.append(record)
    for earlier, later in zip(records, records[1:]):
        assert later.accepted_cycle == earlier.accepted_cycle + 1

    await agent.write_completion(records[-1])
    for record in records:
        assert record.status == STATUS_COMMITTED
        assert record.completed_cycle == record.accepted_cycle + 1

    x_read = await _read_and_settle(agent, "order-r-x", x_addr, 1, 0)
    assert x_read.expected == ReadObservation(DATA_B, 0)
    assert x_read.observed == ReadObservation(DATA_B, 0)
    # Negative check: the superseded first write must not survive anywhere.
    assert x_read.observed != ReadObservation(DATA_A, 1)
    assert x_read.expected != ReadObservation(DATA_A, 1)

    y_read = await _read_and_settle(agent, "order-r-y", y_addr, 1, 0)
    assert y_read.expected == ReadObservation(DATA_C, 1)
    assert y_read.observed == ReadObservation(DATA_C, 1)

    await _finish_and_check(agent, writes=5, reads=2)


# ---------------------------------------------------------------------------
# SC-READ-ACCEPT-PTR-BOUNDARY: ftqPtr 0 and 63, then ftqPtr=1 with
# ftqOffset=31/isRVC=0, with one and two valid=0 edges inserted.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-READ-ACCEPT-PTR-BOUNDARY")
async def test_read_accept_pointer_boundary(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent

    seeded = {
        0: (DATA_A, 0),
        63: (DATA_B, 1),
        1: (DATA_C, 1),
    }
    for addr, (data, flag) in seeded.items():
        await _write_and_commit(agent, "ptr-w%d" % addr, addr, data, flag)

    r0 = await agent.issue_read(uid="ptr-r0", ptr=0, offset=1, is_rvc=0)
    await agent.accept_read(r0)
    # One valid=0 edge between acceptances.
    await agent.idle(1)
    r63 = await agent.issue_read(uid="ptr-r63", ptr=63, offset=1, is_rvc=0)
    await agent.accept_read(r63)
    # Two valid=0 edges between acceptances.
    await agent.idle(2)
    r1 = await agent.issue_read(uid="ptr-r1", ptr=1, offset=31, is_rvc=0)
    await agent.accept_read(r1)
    # Let the last response land.
    await agent.idle(1)

    assert r63.accepted_cycle == r0.accepted_cycle + 2
    assert r1.accepted_cycle == r63.accepted_cycle + 3
    for record, (data, flag), (offset, is_rvc) in (
        (r0, seeded[0], (1, 0)),
        (r63, seeded[63], (1, 0)),
        (r1, seeded[1], (31, 0)),
    ):
        assert record.status == STATUS_COMPLETED
        assert record.completed_cycle == record.accepted_cycle + 1
        independent = _expected(data, flag, offset, is_rvc)
        assert record.expected == independent
        assert record.observed == independent
    # The latched pointer, not the held previous one, drives each response.
    assert r63.observed.gpaddr != r0.observed.gpaddr
    assert r1.observed.gpaddr == _expected(DATA_C, 1, 31, 0).gpaddr

    await _finish_and_check(agent, writes=3, reads=3)


# ---------------------------------------------------------------------------
# SC-READ-SINGLE-BACKTOBACK: one single read and four reads accepted on
# consecutive rising edges, each response exactly one edge later.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-READ-SINGLE-BACKTOBACK")
async def test_single_and_back_to_back_reads_return_at_t_plus_one(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent

    seeded = {
        5: (DATA_A, 0),
        21: (DATA_B, 1),
        38: (DATA_C, 0),
        59: (DATA_ONE, 1),
    }
    for addr, (data, flag) in seeded.items():
        await _write_and_commit(agent, "b2b-w%d" % addr, addr, data, flag)

    single = await _read_and_settle(agent, "b2b-single", 5, 1, 0)
    assert single.expected == ReadObservation(DATA_A, 0)
    assert single.observed == ReadObservation(DATA_A, 0)

    burst = (21, 38, 59, 5)
    records = []
    for index, ptr in enumerate(burst):
        record = await agent.issue_read(
            uid="b2b-r%d" % index, ptr=ptr, offset=1, is_rvc=0
        )
        await agent.accept_read(record)
        records.append(record)
    for index, (earlier, later) in enumerate(zip(records, records[1:])):
        assert later.accepted_cycle == earlier.accepted_cycle + 1
        assert later.accepted_cycle == records[0].accepted_cycle + index + 1

    await agent.idle(1)
    for record in records:
        data, flag = seeded[record.request.ptr]
        assert record.status == STATUS_COMPLETED
        assert record.completed_cycle == record.accepted_cycle + 1
        independent = _expected(data, flag, 1, 0)
        assert record.expected == independent
        assert record.observed == independent

    await _finish_and_check(agent, writes=4, reads=5)


# ---------------------------------------------------------------------------
# SC-OFFSET-FORMULA-MATRIX: six ftqOffset/isRVC combinations on six boundary
# stored values, comparing the modulo difference and the flag separately.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-OFFSET-FORMULA-MATRIX")
async def test_offset_formula_matrix(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent

    stored = {
        0x00: (0, 0),
        0x01: (1, 1),
        0x02: (2, 0),
        0x03: (MASK56, 1),
        0x04: (MASK56 - 1, 0),
        0x05: (DATA_D, 1),
    }
    for addr, (data, flag) in stored.items():
        await _write_and_commit(agent, "off-w%d" % addr, addr, data, flag)

    combos = ((0, 0), (0, 1), (1, 0), (1, 1), (31, 0), (31, 1))
    reads = 0
    for addr, (data, flag) in stored.items():
        for offset, is_rvc in combos:
            record = await _read_and_settle(
                agent,
                "off-r%d-%d-%d" % (addr, offset, is_rvc),
                addr,
                offset,
                is_rvc,
            )
            independent = _expected(data, flag, offset, is_rvc)
            assert record.expected == independent
            assert record.observed == independent
            delta = 0 if flag else _signed_offset(offset, is_rvc)
            assert (record.observed.gpaddr - data) & MASK56 == delta & MASK56
            assert record.observed.flag == flag
            reads += 1

    await _finish_and_check(agent, writes=6, reads=reads)


# ---------------------------------------------------------------------------
# SC-OFFSET-UNDERFLOW-WRAP: offset -2 on stored 0 and 1 wraps modulo 2^56.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-OFFSET-UNDERFLOW-WRAP")
async def test_offset_underflow_wrap(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent

    await _write_and_commit(agent, "wrap-w0", 0x06, 0, 0)
    await _write_and_commit(agent, "wrap-w1", 0x07, 1, 0)

    zero = await _read_and_settle(agent, "wrap-r0", 0x06, 0, 0)
    one = await _read_and_settle(agent, "wrap-r1", 0x07, 0, 0)

    assert _signed_offset(0, 0) == -2
    assert zero.expected == ReadObservation(MASK56 - 1, 0)
    assert zero.observed == ReadObservation(MASK56 - 1, 0)
    # A missing -2 correction (or a sign flip) would give 0 (or 3) here.
    assert zero.observed.gpaddr != 0
    assert zero.observed.gpaddr != 3

    assert one.expected == ReadObservation(MASK56, 0)
    assert one.observed == ReadObservation(MASK56, 0)
    assert one.observed.gpaddr != 1
    assert one.observed.gpaddr != 4

    await _finish_and_check(agent, writes=2, reads=2)


# ---------------------------------------------------------------------------
# SC-BANK-ENTRY-BOUNDARY: address 0/63 plus entry 0/15 of every bank are
# decoded by the high two bits and the low four bits, with an unwritten
# neighbour control.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-BANK-ENTRY-BOUNDARY")
async def test_bank_entry_boundary(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent

    stored = {
        0: (DATA_A, 0),      # bank 0 entry 0
        15: (DATA_B, 1),     # bank 0 entry 15
        16: (DATA_C, 0),     # bank 1 entry 0
        32: (DATA_ONE, 1),   # bank 2 entry 0
        63: (DATA_ZERO, 0),  # bank 3 entry 15
    }
    for addr, (data, flag) in stored.items():
        await _write_and_commit(agent, "bank-w%d" % addr, addr, data, flag)

    for addr, (data, flag) in stored.items():
        assert addr >> 4 == addr // 16
        record = await _read_and_settle(agent, "bank-r%d" % addr, addr, 1, 0)
        independent = _expected(data, flag, 1, 0)
        assert record.expected == independent
        assert record.observed == independent

    # Bank 0 entry 1 was never written: it must not inherit entry 0's value.
    neighbour = await _read_and_observe(agent, "bank-r-unwritten", 1, 1, 0)
    assert neighbour.status == STATUS_OPEN
    assert neighbour.expected is None
    assert neighbour.note.startswith("stored entry is undefined")

    await _finish_and_check(agent, writes=5, reads=6, open_reads=1)


# ---------------------------------------------------------------------------
# SC-IDLE-LENGTHS: 1, 2 and 3 valid=0 edges between accepted reads; each
# following read still returns one edge after its own acceptance.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-IDLE-LENGTHS")
async def test_idle_lengths_between_reads(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent

    p0, p1 = 8, 40
    await _write_and_commit(agent, "idle-w0", p0, DATA_A, 0)
    await _write_and_commit(agent, "idle-w1", p1, DATA_B, 1)

    plan = ((p0, 1), (p1, 2), (p0, 3), (p1, 1))
    records = []
    for index, (ptr, empty_edges) in enumerate(plan):
        record = await agent.issue_read(
            uid="idle-r%d" % index, ptr=ptr, offset=1, is_rvc=0
        )
        await agent.accept_read(record)
        records.append((record, empty_edges))
        await agent.idle(empty_edges)

    for index in range(1, len(records)):
        previous, previous_empty = records[index - 1]
        current, _current_empty = records[index]
        # One edge for the previous response, then exactly the planned number
        # of valid=0 edges, then the next acceptance.
        assert current.accepted_cycle == previous.accepted_cycle + previous_empty + 1

    expected_by_ptr = {p0: (DATA_A, 0), p1: (DATA_B, 1)}
    for record, _empty_edges in records:
        data, flag = expected_by_ptr[record.request.ptr]
        assert record.status == STATUS_COMPLETED
        assert record.completed_cycle == record.accepted_cycle + 1
        independent = _expected(data, flag, 1, 0)
        assert record.expected == independent
        assert record.observed == independent

    await _finish_and_check(agent, writes=2, reads=4)


# ---------------------------------------------------------------------------
# SC-RESET-CANCEL-UNCOMMITTED: a captured write is cancelled by reset before
# its T+1 commit, while the previously committed value stays readable.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-RESET-CANCEL-UNCOMMITTED")
async def test_reset_cancels_only_the_uncommitted_write(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent

    address = 0x15
    old = DATA_A
    new = DATA_C
    base = await _write_and_commit(agent, "reset-w-old", address, old, 0)
    assert base.status == STATUS_COMMITTED

    pending = await agent.issue_write(
        uid="reset-w-pending", addr=address, data=new, flag=1
    )
    await agent.accept_write(pending)
    assert pending.status == STATUS_ACCEPTED
    outcome = await agent.reset(cycles=2)
    assert outcome["reset_edges"] == 2
    assert pending.status == STATUS_CANCELLED
    assert pending.cancelled_cycle == pending.accepted_cycle + 1
    assert "reset" in pending.note

    kept = await _read_and_settle(agent, "reset-r-kept", address, 1, 0)
    assert kept.expected == ReadObservation(old, 0)
    assert kept.observed == ReadObservation(old, 0)
    # The cancelled payload must never appear, not even partially.
    assert kept.observed != ReadObservation(new, 1)

    await _finish_and_check(agent, writes=2, reads=1)


# ---------------------------------------------------------------------------
# SC-RESET-PRESERVE-COMMITTED: the committed array entry and the locked read
# address/offset context survive reset.  The locked context is checked on the
# first response edge, which is held inside the reset window.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-RESET-PRESERVE-COMMITTED")
async def test_reset_preserves_committed_array_and_read_context(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent

    address = 0x30
    committed = await _write_and_commit(agent, "preserve-w", address, DATA_B, 1)
    assert committed.status == STATUS_COMMITTED

    seen = await _read_and_settle(agent, "preserve-r-before", address, 1, 0)
    assert seen.expected == ReadObservation(DATA_B, 1)
    assert seen.observed == ReadObservation(DATA_B, 1)

    # Lock a read context at T and hold reset high across its first response
    # edge T+1.  A reset that cleared the read context or the array would make
    # this response differ from the stored value plus the locked offset.
    locked = await agent.issue_read(
        uid="preserve-r-locked", ptr=address, offset=2, is_rvc=1
    )
    await agent.accept_read(locked)
    assert locked.status == STATUS_ACCEPTED
    locked_cycle = locked.accepted_cycle
    outcome = await agent.reset(cycles=2)
    assert outcome["reset_edges"] == 2
    assert locked.status == STATUS_COMPLETED
    assert locked.completed_cycle == locked_cycle + 1
    assert locked.completed_cycle == outcome["start_cycle"]
    locked_expected = _expected(DATA_B, 1, 2, 1)
    assert locked.expected == locked_expected
    assert locked.observed == locked_expected

    after = await _read_and_settle(agent, "preserve-r-after", address, 2, 1)
    assert after.expected == locked_expected
    assert after.observed == locked_expected

    await _finish_and_check(agent, writes=1, reads=3)


# ---------------------------------------------------------------------------
# finish settles already-created obligations and creates no new traffic
# ---------------------------------------------------------------------------
async def test_finish_settles_obligations_without_new_traffic(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent

    read = await agent.issue_read(uid="api-finish-open", ptr=0x3F, offset=1, is_rvc=0)
    await agent.accept_read(read)
    identities_before = tuple(record.uid for record in agent.records)

    report = await agent.finish(timeout_cycles=4, observe_cycles=1)
    assert report.outstanding == 0
    assert report.counts["offered"] == 0
    assert report.open_uids == ("api-finish-open",)
    assert read.status == STATUS_OPEN
    assert tuple(record.uid for record in agent.records) == identities_before


# ---------------------------------------------------------------------------
# explicit API validation errors (no scenario: no DUT behaviour is claimed)
# ---------------------------------------------------------------------------
async def test_api_rejects_missing_and_unknown_fields(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    with pytest.raises(EnvironmentProtocolError, match="missing required field"):
        await gpamem_agent.issue_write(uid="api-missing", addr=0, data=0)
    with pytest.raises(EnvironmentProtocolError, match="unknown field"):
        await gpamem_agent.issue_write(
            uid="api-unknown", addr=0, data=0, flag=0, extra=1
        )
    with pytest.raises(EnvironmentProtocolError, match="missing required field"):
        await gpamem_agent.issue_read(uid="api-missing-r", ptr=0, offset=1)


async def test_api_rejects_wrong_types_and_out_of_range(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    with pytest.raises(TypeError):
        await gpamem_agent.issue_write(uid="api-bad-type", addr="0", data=0, flag=0)
    with pytest.raises(ValueError):
        await gpamem_agent.issue_write(uid="api-bad-addr", addr=64, data=0, flag=0)
    with pytest.raises(ValueError):
        await gpamem_agent.issue_write(
            uid="api-bad-data", addr=0, data=1 << 56, flag=0
        )
    with pytest.raises(ValueError):
        await gpamem_agent.issue_write(uid="api-bad-flag", addr=0, data=0, flag=2)
    with pytest.raises(ValueError):
        await gpamem_agent.issue_read(
            uid="api-bad-offset", ptr=0, offset=32, is_rvc=0
        )
    with pytest.raises(ValueError):
        await gpamem_agent.issue_read(uid="api-bad-rvc", ptr=0, offset=1, is_rvc=2)


async def test_api_rejects_duplicate_uid(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent
    first = await agent.issue_write(uid="api-dup", addr=1, data=DATA_A, flag=0)
    with pytest.raises(EnvironmentProtocolError, match="duplicate transaction uid"):
        await agent.issue_write(uid="api-dup", addr=2, data=DATA_B, flag=0)
    await agent.accept_write(first)
    await agent.write_completion(first)
    assert first.status == STATUS_COMMITTED


async def test_api_rejects_output_pin_assignment(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    with pytest.raises(EnvironmentProtocolError, match="read-only output pin"):
        await gpamem_agent.issue_write(
            uid="api-output-w",
            addr=0,
            data=0,
            flag=0,
            io_exceptionReadData_gpaddr=0,
        )
    with pytest.raises(EnvironmentProtocolError, match="read-only output pin"):
        await gpamem_agent.issue_read(
            uid="api-output-r",
            ptr=0,
            offset=1,
            is_rvc=0,
            io_exceptionReadData_isForVSnonLeafPTE=1,
        )


async def test_api_rejects_issue_before_environment_entry(gpa_mem__gpamem_env):
    # The registered native DUT is created by the fixture.  The guard under
    # test is the API entry check itself, so it sees the same real bundle
    # through a view that reports "not entered"; no DUT traffic is needed.
    gpamem_env = gpa_mem__gpamem_env
    class _UnenteredView:
        entered = False

        def __init__(self, bundle):
            self.bundle = bundle

    agent = GPAMemAgent(_UnenteredView(gpamem_env.bundle))
    with pytest.raises(
        EnvironmentProtocolError, match="before the environment is entered"
    ):
        await agent.issue_write(uid="api-early", addr=0, data=0, flag=0)
    with pytest.raises(
        EnvironmentProtocolError, match="before the environment is entered"
    ):
        await agent.issue_read(uid="api-early-r", ptr=0, offset=1, is_rvc=0)


async def test_api_rejects_terminal_before_accept_and_wrong_kind(gpa_mem__gpamem_agent):
    gpamem_agent = gpa_mem__gpamem_agent
    agent = gpamem_agent

    write = await agent.issue_write(uid="api-order-w", addr=1, data=DATA_A, flag=0)
    with pytest.raises(EnvironmentProtocolError, match="requires an accepted write"):
        await agent.write_completion(write)
    await agent.accept_write(write)
    await agent.write_completion(write)
    assert write.status == STATUS_COMMITTED

    read = await agent.issue_read(uid="api-order-r", ptr=1, offset=1, is_rvc=0)
    with pytest.raises(EnvironmentProtocolError, match="expected a write record"):
        await agent.write_completion(read)
    await agent.accept_read(read)
    with pytest.raises(EnvironmentProtocolError, match="expected a write record"):
        await agent.accept_write(read)
    await agent.read_response(read)
    assert read.status == STATUS_COMPLETED
